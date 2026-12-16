# -*- coding: utf-8 -*-
"""Fast read-only remote Abaqus Python harvester for Case 4 job 1429163 (PK_C4_COMMITTED_EXT_T1)."""
from __future__ import print_function
import glob
import json
import os
from odbAccess import openOdb


def main():
    attempt_dirs = sorted(glob.glob("/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext/attempts/*"))
    if not attempt_dirs:
        raise RuntimeError("No attempt directory found for Case 4")
    adir = attempt_dirs[-1]
    odb_path = os.path.join(adir, "PK_C4_COMMITTED_EXT_T1.odb")
    sta_path = os.path.join(adir, "PK_C4_COMMITTED_EXT_T1.sta")

    sta_lines = []
    if os.path.isfile(sta_path):
        with open(sta_path, "r") as sf:
            sta_lines = [ln.rstrip("\r\n") for ln in sf.readlines()[-25:]]

    odb = openOdb(path=odb_path, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_elems = len(inst.elements)
    n_phys = n_elems // 3
    offset_vis = 2 * n_phys

    rp_set = inst.nodeSets["N_RP"] if "N_RP" in inst.nodeSets else None
    rp_nid = int(rp_set.nodes[0].label) if (rp_set is not None and len(rp_set.nodes) > 0) else 999999
    bot_set = inst.nodeSets["N_BOTTOM"] if "N_BOTTOM" in inst.nodeSets else None
    umat_set = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else (
        inst.elementSets["umatelem"] if "umatelem" in inst.elementSets else None
    )

    curve = []
    snapshots = []
    min_delta_d = 0.0
    total_viols_1e7 = 0
    d_min_global = 1.0e9
    d_max_global = -1.0e9
    prev_gp_d = {}
    last_elem_d = {}
    last_elem_max_d = {}
    terminal_h_min = None
    terminal_h_max = None

    step_names = list(odb.steps.keys())
    for s_idx, sname in enumerate(step_names):
        step = odb.steps[sname]
        n_fr = len(step.frames)
        # Sample SDV1 on step boundaries, key u2 milestones, every 25th frame, and final 5 frames
        sdv_indices = set([0, n_fr - 1])
        if s_idx == len(step_names) - 1:
            for j in range(0, n_fr, 25):
                sdv_indices.add(j)
            for j in range(max(0, n_fr - 5), n_fr):
                sdv_indices.add(j)

        for idx, fr in enumerate(step.frames):
            u2_rp = None
            rf2_rp = None
            rf2_bot = 0.0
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

            pt = {
                "step": sname,
                "frame": idx,
                "frame_value": float(fr.frameValue),
                "u2_mm": u2_rp,
                "rf2_rp_kN": rf2_rp,
                "rf2_bottom_kN": rf2_bot,
            }
            curve.append(pt)

            if idx in sdv_indices:
                sdv1_fo = fr.fieldOutputs["SDV1"].getSubset(region=umat_set) if umat_set is not None else fr.fieldOutputs["SDV1"]
                elem_acc = {}
                cur_gp_d = {}
                f_dmin = 1.0e9
                f_dmax = -1.0e9
                for v in sdv1_fo.values:
                    el = int(v.elementLabel)
                    if el > offset_vis:
                        pe = el - offset_vis
                        dv = float(v.data)
                        cur_gp_d[(pe, int(v.integrationPoint))] = dv
                        elem_acc.setdefault(pe, []).append(dv)
                        if dv < f_dmin:
                            f_dmin = dv
                        if dv > f_dmax:
                            f_dmax = dv
                if f_dmin < d_min_global:
                    d_min_global = f_dmin
                if f_dmax > d_max_global:
                    d_max_global = f_dmax
                f_min_dd = 0.0
                f_viol = 0
                if prev_gp_d:
                    for k, dv in cur_gp_d.items():
                        dd = dv - prev_gp_d.get(k, dv)
                        if dd < f_min_dd:
                            f_min_dd = dd
                        if dd < min_delta_d:
                            min_delta_d = dd
                        if dd < -1.0e-7:
                            f_viol += 1
                            total_viols_1e7 += 1
                prev_gp_d = cur_gp_d
                snapshots.append({
                    "step": sname,
                    "frame": idx,
                    "u2_mm": u2_rp,
                    "rf2_rp_kN": rf2_rp,
                    "d_min": f_dmin if elem_acc else None,
                    "d_max": f_dmax if elem_acc else None,
                    "step_min_dd": f_min_dd,
                    "step_viol_1e7": f_viol,
                })
                if s_idx == len(step_names) - 1 and idx == n_fr - 1:
                    last_elem_d = {str(pe): (sum(vs) / len(vs)) for pe, vs in elem_acc.items()}
                    last_elem_max_d = {str(pe): max(vs) for pe, vs in elem_acc.items()}
                    sdv2_fo = fr.fieldOutputs["SDV2"].getSubset(region=umat_set) if umat_set is not None else fr.fieldOutputs["SDV2"]
                    h_vals = [float(v.data) for v in sdv2_fo.values if int(v.elementLabel) > offset_vis]
                    if h_vals:
                        terminal_h_min = min(h_vals)
                        terminal_h_max = max(h_vals)

    odb.close()
    peak_pt = max((pt for pt in curve if pt["rf2_rp_kN"] is not None), key=lambda x: x["rf2_rp_kN"])
    out = {
        "odb_path": odb_path,
        "step_names": step_names,
        "n_phys_elements": n_phys,
        "n_curve_frames": len(curve),
        "peak_rf2": peak_pt,
        "terminal": curve[-1] if curve else None,
        "sampled_sdv_snapshots": snapshots,
        "sampled_d_min": d_min_global,
        "sampled_d_max": d_max_global,
        "sampled_min_delta_d": min_delta_d,
        "sampled_gp_violations_gt_1e7": total_viols_1e7,
        "terminal_h_min": terminal_h_min,
        "terminal_h_max": terminal_h_max,
        "terminal_elem_mean_d": last_elem_d,
        "terminal_elem_max_d": last_elem_max_d,
        "curve": curve,
        "sta_tail": sta_lines,
    }
    out_path = "/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext/c4_1429163_harvest.json"
    with open(out_path, "w") as fh:
        json.dump(out, fh)
    print("OK", out_path, "frames=", len(curve), "term=", curve[-1], "peak=", peak_pt, "dmax=", d_max_global, "min_dd=", min_delta_d, "viols=", total_viols_1e7)


if __name__ == "__main__":
    main()
