# -*- coding: utf-8 -*-
"""Read-only remote Abaqus Python harvester for PK_C1_L1_C01_REMESH_T1 (1429176) and PK_C2_L1_C01_REMESH_T1 (1429179)."""
from __future__ import print_function
import csv
import glob
import json
import math
import os
from odbAccess import openOdb


JOBS = [
    {
        "key": "case1_l1_c01",
        "job_id": "PK_C1_L1_C01_REMESH_T1",
        "pbs_id": "1429176.mmaster02",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh",
        "donor_u2_mm": 0.008999999612569809,
        "donor_rf2_kN": 1.0387061834335327,
        "x_notch_end": 0.5,
        "plate_x_max": 1.0,
    },
    {
        "key": "case2_l1_c01",
        "job_id": "PK_C2_L1_C01_REMESH_T1",
        "pbs_id": "1429179.mmaster02",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_case2_l1_c01_remesh",
        "donor_u2_mm": 0.007350000087171793,
        "donor_rf2_kN": 0.7034741044044495,
        "x_notch_end": 0.5,
        "plate_x_max": 1.0,
    },
]


def harvest_one(spec):
    adir = os.path.join(spec["run_dir"], "attempts", spec["job_id"].lower() + "_" + spec["pbs_id"])
    if not os.path.isdir(adir):
        cand = sorted(glob.glob(os.path.join(spec["run_dir"], "attempts", "*")))
        adir = cand[-1]
    odb_path = os.path.join(adir, spec["job_id"] + ".odb")
    sta_path = os.path.join(adir, spec["job_id"] + ".sta")
    ueb_path = os.path.join(adir, "uel_energy_balance.csv")

    sta_tail = []
    if os.path.isfile(sta_path):
        with open(sta_path, "r") as sf:
            sta_tail = [ln.rstrip("\r\n") for ln in sf.readlines()[-20:]]

    ueb_rows = []
    if os.path.isfile(ueb_path):
        with open(ueb_path, "r") as uf:
            ueb_rows = list(csv.DictReader(uf))

    odb = openOdb(path=odb_path, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_elems = len(inst.elements)
    n_phys = n_elems // 3
    offset_vis = 2 * n_phys

    # Compute physical element centroids from instance nodes/elements
    node_xy = {}
    for nd in inst.nodes:
        node_xy[int(nd.label)] = (float(nd.coordinates[0]), float(nd.coordinates[1]))
    elem_xy = {}
    for el in inst.elements:
        lb = int(el.label)
        if lb <= n_phys:
            conn = el.connectivity
            xs = [node_xy[int(n)][0] for n in conn]
            ys = [node_xy[int(n)][1] for n in conn]
            elem_xy[lb] = (sum(xs) / float(len(xs)), sum(ys) / float(len(ys)))

    rp_set = inst.nodeSets["N_RP"] if "N_RP" in inst.nodeSets else None
    rp_nid = int(rp_set.nodes[0].label) if (rp_set is not None and len(rp_set.nodes) > 0) else 999999
    bot_set = inst.nodeSets["N_BOTTOM"] if "N_BOTTOM" in inst.nodeSets else None
    top_set = inst.nodeSets["N_TOP"] if "N_TOP" in inst.nodeSets else None
    umat_set = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else (
        inst.elementSets["umatelem"] if "umatelem" in inst.elementSets else None
    )

    curve = []
    snapshots = []
    d_min_all = 1.0e9
    d_max_all = -1.0e9
    min_delta_d = 0.0
    gp_viol_1e7 = 0
    prev_gp_d = {}
    last_elem_max_d = {}
    term_h_min = None
    term_h_max = None

    for s_idx, sname in enumerate(odb.steps.keys()):
        step = odb.steps[sname]
        n_fr = len(step.frames)
        # History output energies if available
        hist_energies = {}
        try:
            reg = list(step.historyRegions.values())[0]
            for hkey in ("ALLSE", "ALLWK", "ETOTAL", "ALLIE"):
                if hkey in reg.historyOutputs:
                    hist_energies[hkey] = [(float(t), float(v)) for t, v in reg.historyOutputs[hkey].data]
        except Exception:
            pass

        for idx, fr in enumerate(step.frames):
            u2_rp = None
            rf2_rp = None
            rf2_bot = 0.0
            rf2_top = 0.0
            u_fo = fr.fieldOutputs["U"].getSubset(region=rp_set) if rp_set is not None else fr.fieldOutputs["U"]
            for v in u_fo.values:
                if int(v.nodeLabel) == rp_nid:
                    u2_rp = float(v.data[1])
                    break
            rf_rp_fo = fr.fieldOutputs["RF"].getSubset(region=rp_set) if rp_set is not None else fr.fieldOutputs["RF"]
            for v in rf_rp_fo.values:
                if int(v.nodeLabel) == rp_nid:
                    rf2_rp = float(v.data[1])
                    break
            if bot_set is not None:
                for v in fr.fieldOutputs["RF"].getSubset(region=bot_set).values:
                    rf2_bot += float(v.data[1])
            if top_set is not None:
                for v in fr.fieldOutputs["RF"].getSubset(region=top_set).values:
                    rf2_top += float(v.data[1])

            sdv1_fo = fr.fieldOutputs["SDV1"].getSubset(region=umat_set) if umat_set is not None else fr.fieldOutputs["SDV1"]
            f_dmin = 1.0e9
            f_dmax = -1.0e9
            f_min_dd = 0.0
            f_viol = 0
            elem_max = {}
            for v in sdv1_fo.values:
                el = int(v.elementLabel)
                if el > offset_vis:
                    pe = el - offset_vis
                    dv = float(v.data)
                    if dv < f_dmin:
                        f_dmin = dv
                    if dv > f_dmax:
                        f_dmax = dv
                    if dv > elem_max.get(pe, -1.0e9):
                        elem_max[pe] = dv
                    key = (pe, int(v.integrationPoint))
                    if key in prev_gp_d:
                        dd = dv - prev_gp_d[key]
                        if dd < f_min_dd:
                            f_min_dd = dd
                        if dd < min_delta_d:
                            min_delta_d = dd
                        if dd < -1.0e-7:
                            f_viol += 1
                            gp_viol_1e7 += 1
                    prev_gp_d[key] = dv

            if f_dmin < d_min_all:
                d_min_all = f_dmin
            if f_dmax > d_max_all:
                d_max_all = f_dmax

            n_cracked_08 = sum(1 for val in elem_max.values() if val >= 0.8)
            n_cracked_095 = sum(1 for val in elem_max.values() if val >= 0.95)
            max_crack_x_08 = max([elem_xy[pe][0] for pe, val in elem_max.items() if val >= 0.8 and pe in elem_xy] or [spec["x_notch_end"]])
            max_crack_x_095 = max([elem_xy[pe][0] for pe, val in elem_max.items() if val >= 0.95 and pe in elem_xy] or [spec["x_notch_end"]])

            pt = {
                "step": sname,
                "frame": idx,
                "frame_value": float(fr.frameValue),
                "u2_mm": u2_rp,
                "rf2_rp_kN": rf2_rp,
                "rf2_bottom_kN": rf2_bot,
                "rf2_top_kN": rf2_top,
                "d_min": f_dmin,
                "d_max": f_dmax,
                "step_min_dd": f_min_dd,
                "step_viol_1e7": f_viol,
                "n_elem_d_ge_08": n_cracked_08,
                "n_elem_d_ge_095": n_cracked_095,
                "max_crack_x_d_ge_08": max_crack_x_08,
                "max_crack_x_d_ge_095": max_crack_x_095,
            }
            curve.append(pt)
            if idx == 0 or idx == n_fr - 1 or idx % 5 == 0 or s_idx == 0:
                snapshots.append(pt)

            last_elem_max_d = elem_max
            if s_idx == len(odb.steps) - 1 and idx == n_fr - 1 and "SDV2" in fr.fieldOutputs:
                hvals = [float(v.data) for v in (fr.fieldOutputs["SDV2"].getSubset(region=umat_set) if umat_set is not None else fr.fieldOutputs["SDV2"]).values]
                if hvals:
                    term_h_min = min(hvals)
                    term_h_max = max(hvals)

    odb.close()

    hold_pts = [p for p in curve if p["step"] == "Step-1-Hold"]
    adv_pts = [p for p in curve if p["step"] == "Step-2-Advance"]
    hold_end = hold_pts[-1] if hold_pts else None
    hold_start = hold_pts[0] if hold_pts else None
    peak_pt = max(curve, key=lambda p: (p["rf2_rp_kN"] if p["rf2_rp_kN"] is not None else -1.0e9))
    term_pt = curve[-1]

    donor_rf2 = spec["donor_rf2_kN"]
    hold_rf2_delta_pct = (
        100.0 * (hold_end["rf2_rp_kN"] - donor_rf2) / donor_rf2
        if (hold_end and hold_end["rf2_rp_kN"] is not None and donor_rf2)
        else None
    )
    hold_start_rf2_delta_pct = (
        100.0 * (hold_start["rf2_rp_kN"] - donor_rf2) / donor_rf2
        if (hold_start and hold_start["rf2_rp_kN"] is not None and donor_rf2)
        else None
    )
    force_drop_pct_vs_peak = (
        100.0 * (1.0 - (term_pt["rf2_rp_kN"] / peak_pt["rf2_rp_kN"]))
        if peak_pt["rf2_rp_kN"]
        else None
    )
    cracked_pts_xy = [
        {"x": elem_xy[pe][0], "y": elem_xy[pe][1], "d": val}
        for pe, val in last_elem_max_d.items()
        if val >= 0.8 and pe in elem_xy
    ]

    return {
        "job_id": spec["job_id"],
        "pbs_id": spec["pbs_id"],
        "attempt_dir": adir,
        "n_phys_elements": n_phys,
        "n_curve_frames": len(curve),
        "donor_reference": {
            "u2_mm": spec["donor_u2_mm"],
            "rf2_kN": donor_rf2,
        },
        "hold_start": hold_start,
        "hold_end": hold_end,
        "hold_start_rf2_delta_pct_vs_donor": hold_start_rf2_delta_pct,
        "hold_end_rf2_delta_pct_vs_donor": hold_rf2_delta_pct,
        "peak_point": peak_pt,
        "terminal_point": term_pt,
        "force_drop_pct_vs_peak": force_drop_pct_vs_peak,
        "d_min_all_frames": d_min_all,
        "d_max_all_frames": d_max_all,
        "min_gp_delta_d": min_delta_d,
        "gp_violations_gt_1e7": gp_viol_1e7,
        "terminal_h_min": term_h_min,
        "terminal_h_max": term_h_max,
        "uel_energy_balance_rows": len(ueb_rows),
        "uel_energy_balance_last": ueb_rows[-1] if ueb_rows else None,
        "sta_tail": sta_tail,
        "cracked_elements_d_ge_08_count": len(cracked_pts_xy),
        "cracked_elements_sample": sorted(cracked_pts_xy, key=lambda r: r["x"])[-10:],
        "snapshots": snapshots,
        "curve": curve,
    }


def main():
    out = {}
    for spec in JOBS:
        out[spec["key"]] = harvest_one(spec)
    out_path = "/scratchtemp/pr21vyci/c1_c2_l1_c01_harvest_summary.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    # Print concise audit summary
    summary = {}
    for k, v in out.items():
        summary[k] = {kk: vv for kk, vv in v.items() if kk not in ("curve", "snapshots", "cracked_elements_sample")}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
