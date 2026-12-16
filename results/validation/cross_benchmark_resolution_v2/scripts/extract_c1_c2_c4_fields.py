# -*- coding: utf-8 -*-
"""Cluster deep forensic extractor for Case 1 (1429164/1429176), Case 2 (1429165/1429179), Case 4 (1429163)."""
from __future__ import print_function
import csv
import gzip
import json
import os
from odbAccess import openOdb

OUT_DIR = "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2"


def ensure_dir(p):
    if not os.path.isdir(p):
        os.makedirs(p)


def read_ueb(odb_path):
    ueb_p = os.path.join(os.path.dirname(odb_path), "uel_energy_balance.csv")
    if not os.path.isfile(ueb_p):
        return []
    rows = []
    with open(ueb_p, "r") as f:
        for r in csv.DictReader(f):
            rows.append({
                "Step": int(r["Step"]),
                "Increment": int(r["Increment"]),
                "TotalTime": float(r["TotalTime"]),
                "StepTime": float(r["StepTime"]),
                "E_elastic_kNmm": float(r["E_elastic_kNmm"]),
                "E_fracture_kNmm": float(r["E_fracture_kNmm"]),
                "E_total_kNmm": float(r["E_total_kNmm"]),
            })
    return rows


def match_ueb(rows, step_idx, fv, tol=5e-4):
    best = None
    best_dt = 1e9
    for r in rows:
        if r["Step"] == step_idx:
            dt = abs(r["StepTime"] - fv)
            if dt < best_dt:
                best_dt = dt
                best = r
    if best is not None and best_dt <= tol:
        return best
    return None


def extract_mesh_geom(inst):
    n_phys = len(inst.elements) // 3
    nodes = {}
    for nd in inst.nodes:
        nodes[int(nd.label)] = [float(nd.coordinates[0]), float(nd.coordinates[1])]
    quads = {}
    tris = {}
    for el in inst.elements:
        eid = int(el.label)
        if eid <= n_phys:
            conn = [int(n) for n in el.connectivity]
            if len(conn) == 4:
                quads[str(eid)] = conn
            else:
                tris[str(eid)] = conn
    return n_phys, nodes, quads, tris


def extract_frame_fields(fr, inst, offset_vis):
    umat = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else inst.elementSets["umatelem"]
    rp_set = inst.nodeSets["N_RP"]
    rp_nid = int(rp_set.nodes[0].label)
    u2_rp = [float(v.data[1]) for v in fr.fieldOutputs["U"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
    rf2_rp = [float(v.data[1]) for v in fr.fieldOutputs["RF"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]

    u_all = {}
    for v in fr.fieldOutputs["U"].values:
        u_all[str(int(v.nodeLabel))] = [float(v.data[0]), float(v.data[1])]

    sdv1 = []
    sdv2 = []
    eids = []
    for v1, v2 in zip(fr.fieldOutputs["SDV1"].getSubset(region=umat).values,
                       fr.fieldOutputs["SDV2"].getSubset(region=umat).values):
        el = int(v1.elementLabel) - offset_vis
        if el > 0:
            eids.append(el)
            sdv1.append(float(v1.data))
            sdv2.append(float(v2.data))

    s_vals = []
    mises_vals = []
    for v in fr.fieldOutputs["S"].getSubset(region=umat).values:
        el = int(v.elementLabel) - offset_vis
        if el > 0:
            s_vals.append([float(x) for x in v.data[:4]])
            mises_vals.append(float(v.mises))

    evol = {}
    for v in fr.fieldOutputs["EVOL"].getSubset(region=umat).values:
        el = int(v.elementLabel) - offset_vis
        if el > 0:
            evol[str(el)] = float(v.data)

    return {
        "frameValue": float(fr.frameValue),
        "desc": str(fr.description),
        "u2_rp": u2_rp,
        "rf2_rp": rf2_rp,
        "u_nodes": u_all,
        "gp_eids": eids,
        "gp_sdv1": sdv1,
        "gp_sdv2": sdv2,
        "gp_s": s_vals,
        "gp_mises": mises_vals,
        "evol": evol,
    }


def scan_healing_history(odb_path, step_names, stride=1):
    odb = openOdb(path=odb_path, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys = len(inst.elements) // 3
    offset_vis = 2 * n_phys
    umat = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else inst.elementSets["umatelem"]
    rp_set = inst.nodeSets["N_RP"]
    rp_nid = int(rp_set.nodes[0].label)
    ueb_rows = read_ueb(odb_path)

    hist_rows = []
    prev_sdv1 = None
    first_heal = None
    for s_idx, sname in enumerate(step_names, start=1):
        step = odb.steps[sname]
        n_fr = len(step.frames)
        for idx in range(0, n_fr, stride):
            fr = step.frames[idx]
            fv = float(fr.frameValue)
            u2 = [float(v.data[1]) for v in fr.fieldOutputs["U"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
            rf2 = [float(v.data[1]) for v in fr.fieldOutputs["RF"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
            cur_sdv1 = [float(v.data) for v in fr.fieldOutputs["SDV1"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis]
            d_min = min(cur_sdv1)
            d_max = max(cur_sdv1)
            min_dd = 0.0
            n_viol = 0
            if prev_sdv1 is not None and len(cur_sdv1) == len(prev_sdv1):
                diffs = [c - p for c, p in zip(cur_sdv1, prev_sdv1)]
                min_dd = min(diffs)
                n_viol = sum(1 for df in diffs if df < -1.0e-7)
            ueb_r = match_ueb(ueb_rows, s_idx, fv)
            rec = {
                "step": sname,
                "step_num": s_idx,
                "frame": idx,
                "frameValue": fv,
                "u2_mm": u2,
                "rf2_kN": rf2,
                "d_min": d_min,
                "d_max": d_max,
                "min_dd": min_dd,
                "n_viol_1e7": n_viol,
                "ueb": ueb_r,
            }
            hist_rows.append(rec)
            if first_heal is None and n_viol > 0:
                first_heal = rec
            prev_sdv1 = cur_sdv1
    odb.close()
    return {"history": hist_rows, "first_healing": first_heal, "ueb_count": len(ueb_rows)}


def dump_case1():
    d_odb = "/scratchtemp/pr21vyci/runs/mode1_case1_c00_donor/attempts/pk_c1_c00_donor_t1_1429164.mmaster02/PK_C1_C00_DONOR_T1.odb"
    r_odb = "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/attempts/pk_c1_l1_c01_remesh_t1_1429176.mmaster02/PK_C1_L1_C01_REMESH_T1.odb"

    d_scan = scan_healing_history(d_odb, ["Step-1", "Step-2"], stride=1)
    r_scan = scan_healing_history(r_odb, ["Step-1-Hold", "Step-2-Advance"], stride=1)

    odb = openOdb(path=d_odb, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys_d, d_nodes, d_quads, d_tris = extract_mesh_geom(inst)
    d_fr80 = extract_frame_fields(odb.steps["Step-2"].frames[80], inst, 2 * n_phys_d)
    d_ueb_fr80 = match_ueb(read_ueb(d_odb), 2, float(odb.steps["Step-2"].frames[80].frameValue))
    odb.close()

    odb = openOdb(path=r_odb, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys_r, r_nodes, r_quads, r_tris = extract_mesh_geom(inst)
    r_hold1 = extract_frame_fields(odb.steps["Step-1-Hold"].frames[1], inst, 2 * n_phys_r)
    r_fwd1 = extract_frame_fields(odb.steps["Step-2-Advance"].frames[1], inst, 2 * n_phys_r)
    r_last = extract_frame_fields(odb.steps["Step-2-Advance"].frames[-1], inst, 2 * n_phys_r)
    odb.close()

    bundle = {
        "donor_1429164": {
            "n_phys": n_phys_d,
            "nodes": d_nodes,
            "quads": d_quads,
            "tris": d_tris,
            "ueb_fr80": d_ueb_fr80,
            "fr80_fields": d_fr80,
            "scan": d_scan,
        },
        "recv_1429176": {
            "n_phys": n_phys_r,
            "nodes": r_nodes,
            "quads": r_quads,
            "tris": r_tris,
            "hold_fr1_fields": r_hold1,
            "fwd_fr1_fields": r_fwd1,
            "fwd_last_fields": r_last,
            "scan": r_scan,
        },
    }
    with gzip.open(os.path.join(OUT_DIR, "case1_bundle.json.gz"), "wb") as gz:
        gz.write(json.dumps(bundle))


def dump_case2():
    d_odb = "/scratchtemp/pr21vyci/runs/mode1_case2_c00_donor/attempts/pk_c2_c00_donor_t1_1429165.mmaster02/PK_C2_C00_DONOR_T1.odb"
    r_odb = "/scratchtemp/pr21vyci/runs/mode1_case2_l1_c01_remesh/attempts/pk_c2_l1_c01_remesh_t1_1429179.mmaster02/PK_C2_L1_C01_REMESH_T1.odb"

    d_scan = scan_healing_history(d_odb, ["Step-1", "Step-2"], stride=1)
    r_scan = scan_healing_history(r_odb, ["Step-1-Hold", "Step-2-Advance"], stride=1)

    odb = openOdb(path=d_odb, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys_d, d_nodes, d_quads, d_tris = extract_mesh_geom(inst)
    d_fr47 = extract_frame_fields(odb.steps["Step-2"].frames[47], inst, 2 * n_phys_d)
    d_ueb_fr47 = match_ueb(read_ueb(d_odb), 2, float(odb.steps["Step-2"].frames[47].frameValue))
    odb.close()

    odb = openOdb(path=r_odb, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys_r, r_nodes, r_quads, r_tris = extract_mesh_geom(inst)
    r_hold1 = extract_frame_fields(odb.steps["Step-1-Hold"].frames[1], inst, 2 * n_phys_r)
    r_last = extract_frame_fields(odb.steps["Step-2-Advance"].frames[-1], inst, 2 * n_phys_r)
    odb.close()

    bundle = {
        "donor_1429165": {
            "n_phys": n_phys_d,
            "nodes": d_nodes,
            "quads": d_quads,
            "tris": d_tris,
            "ueb_fr47": d_ueb_fr47,
            "fr47_fields": d_fr47,
            "scan": d_scan,
        },
        "recv_1429179": {
            "n_phys": n_phys_r,
            "nodes": r_nodes,
            "quads": r_quads,
            "tris": r_tris,
            "hold_fr1_fields": r_hold1,
            "fwd_last_fields": r_last,
            "scan": r_scan,
        },
    }
    with gzip.open(os.path.join(OUT_DIR, "case2_bundle.json.gz"), "wb") as gz:
        gz.write(json.dumps(bundle))


def dump_case4():
    odb_p = "/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext/attempts/pk_c4_committed_ext_t1_1429163.mmaster02/PK_C4_COMMITTED_EXT_T1.odb"
    msg_p = os.path.join(os.path.dirname(odb_p), "PK_C4_COMMITTED_EXT_T1.msg")
    ueb_rows = read_ueb(odb_p)

    # Fine-grained scan of Step-2 fr 100..160 to pinpoint exact healing onset
    odb = openOdb(path=odb_p, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys, nodes, quads, tris = extract_mesh_geom(inst)
    offset_vis = 2 * n_phys
    umat = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else inst.elementSets["umatelem"]
    rp_set = inst.nodeSets["N_RP"]
    rp_nid = int(rp_set.nodes[0].label)

    s2 = odb.steps["Step-2"]
    heal_onset = []
    prev_sdv1 = None
    first_heal = None
    for idx in range(100, 165):
        fr = s2.frames[idx]
        cur = [float(v.data) for v in fr.fieldOutputs["SDV1"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis]
        eids = [int(v.elementLabel) - offset_vis for v in fr.fieldOutputs["SDV1"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis]
        min_dd = 0.0
        n_viol = 0
        worst_eid = None
        if prev_sdv1 is not None:
            diffs = [c - p for c, p in zip(cur, prev_sdv1)]
            min_dd = min(diffs)
            n_viol = sum(1 for d in diffs if d < -1e-7)
            if n_viol > 0 and first_heal is None:
                wi = diffs.index(min_dd)
                worst_eid = eids[wi]
                first_heal = {"frame": idx, "frameValue": float(fr.frameValue), "min_dd": min_dd, "n_viol_1e7": n_viol, "worst_eid": worst_eid}
        heal_onset.append({"frame": idx, "fv": float(fr.frameValue), "d_max": max(cur), "min_dd": min_dd, "n_viol_1e7": n_viol})
        prev_sdv1 = cur

    frames_out = {}
    for idx in (100, 211, 371, 372, 373):
        fr = s2.frames[idx]
        fdat = extract_frame_fields(fr, inst, offset_vis)
        fdat["ueb"] = match_ueb(ueb_rows, 2, float(fr.frameValue))
        frames_out[str(idx)] = fdat

    # Compare exact diffs 372 vs 373
    f372 = frames_out["372"]
    f373 = frames_out["373"]
    diff_372_373 = {
        "max_abs_sdv1": max(abs(a - b) for a, b in zip(f373["gp_sdv1"], f372["gp_sdv1"])),
        "max_abs_sdv2": max(abs(a - b) for a, b in zip(f373["gp_sdv2"], f372["gp_sdv2"])),
        "max_abs_s": max(max(abs(x - y) for x, y in zip(sa, sb)) for sa, sb in zip(f373["gp_s"], f372["gp_s"])),
        "max_abs_u": max(max(abs(u3[k] - u2[k]) for k in (0, 1)) for nid, u3 in f373["u_nodes"].items() for u2 in [f372["u_nodes"][nid]]),
        "rf2_372_kN": f372["rf2_rp"],
        "rf2_373_kN": f373["rf2_rp"],
    }
    odb.close()

    # Check MSG lines around first cutback (inc 274) and inc 367 and tail 373
    with open(msg_p, "r") as mf:
        mlines = mf.readlines()
    inc_markers = []
    for i, ln in enumerate(mlines):
        if "INCREMENT   274" in ln or "INCREMENT   367" in ln or "INCREMENT   373" in ln or "DISCONTINUITIES" in ln or "ATTEMPT" in ln and i > len(mlines) - 350:
            inc_markers.append((i + 1, ln.rstrip("\r\n")))

    bundle = {
        "n_phys": n_phys,
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "first_healing_100_165": first_heal,
        "heal_onset_scan": heal_onset,
        "diff_372_373": diff_372_373,
        "frames": frames_out,
        "ueb_tail_20": ueb_rows[-20:],
        "msg_markers_tail": inc_markers[-80:],
    }
    with gzip.open(os.path.join(OUT_DIR, "case4_bundle.json.gz"), "wb") as gz:
        gz.write(json.dumps(bundle))


def main():
    ensure_dir(OUT_DIR)
    dump_case1()
    dump_case2()
    dump_case4()
    sizes = {fn: os.path.getsize(os.path.join(OUT_DIR, fn)) for fn in sorted(os.listdir(OUT_DIR))}
    print(json.dumps({"out_dir": OUT_DIR, "sizes": sizes}, indent=2))


if __name__ == "__main__":
    main()
