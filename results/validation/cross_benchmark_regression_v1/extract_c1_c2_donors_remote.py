# -*- coding: utf-8 -*-
"""Read-only remote Abaqus Python extractor for Case 1 and Case 2 authentic donors."""
from __future__ import print_function
import json
import os
from odbAccess import openOdb


def extract_case(odb_path, out_json, target_step="Step-2", target_frame=400):
    odb = openOdb(path=odb_path, readOnly=True)
    step = odb.steps[target_step]
    inst = list(odb.rootAssembly.instances.values())[0]

    nodes = {}
    for n in inst.nodes:
        nodes[str(int(n.label))] = [float(n.coordinates[0]), float(n.coordinates[1])]

    n_elems = len(inst.elements)
    n_phys = n_elems // 3
    offset_vis = 2 * n_phys

    quads = {}
    tris = {}
    used_nids = set()
    for el in inst.elements:
        lbl = int(el.label)
        if lbl > offset_vis:
            pe = lbl - offset_vis
            conn = [int(nl) for nl in el.connectivity]
            used_nids.update(conn)
            if len(conn) == 4:
                quads[str(pe)] = conn
            elif len(conn) == 3:
                tris[str(pe)] = conn

    phys_nodes = {str(k): nodes[str(k)] for k in used_nids if str(k) in nodes}

    chosen_idx = min(int(target_frame), len(step.frames) - 1)
    fr = step.frames[chosen_idx]
    prev_fr = step.frames[max(0, chosen_idx - 1)]

    u_nodal = {}
    max_top_u2 = 0.0
    for v in fr.fieldOutputs["U"].values:
        d0 = float(v.data[0])
        d1 = float(v.data[1])
        u_nodal[str(int(v.nodeLabel))] = [d0, d1]
        if d1 > max_top_u2:
            max_top_u2 = d1

    bottom_set = set()
    if "N_BOTTOM" in inst.nodeSets:
        bottom_set = set(int(n.label) for n in inst.nodeSets["N_BOTTOM"].nodes)

    rf_rp_y = None
    rf_bottom_sum = 0.0
    for v in fr.fieldOutputs["RF"].values:
        lbl = int(v.nodeLabel)
        val = float(v.data[1])
        if lbl == 999999:
            rf_rp_y = val
        elif lbl in bottom_set:
            rf_bottom_sum += val

    gp_d = {}
    gp_h = {}
    gp_d_prev = {}
    for v in fr.fieldOutputs["SDV1"].values:
        el = int(v.elementLabel)
        if el > offset_vis:
            gp_d["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)
    for v in fr.fieldOutputs["SDV2"].values:
        el = int(v.elementLabel)
        if el > offset_vis:
            gp_h["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)
    for v in prev_fr.fieldOutputs["SDV1"].values:
        el = int(v.elementLabel)
        if el > offset_vis:
            gp_d_prev["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)

    gp_miseseri = {}
    if "MISESERI" in fr.fieldOutputs:
        for v in fr.fieldOutputs["MISESERI"].values:
            el = int(v.elementLabel)
            if el > offset_vis:
                pe_s = str(el - offset_vis)
                if pe_s not in gp_miseseri:
                    gp_miseseri[pe_s] = float(v.data)

    d_vals = list(gp_d.values())
    h_vals = list(gp_h.values())
    min_dd = 0.0
    n_viol = 0
    for k, dv in gp_d.items():
        if k in gp_d_prev:
            dd = dv - gp_d_prev[k]
            if dd < min_dd:
                min_dd = dd
            if dd < -1.0e-7:
                n_viol += 1

    out = {
        "odb_path": odb_path,
        "step": target_step,
        "n_frames_step": len(step.frames),
        "chosen_frame_idx": chosen_idx,
        "frame_value": float(fr.frameValue),
        "n_phys_elements": n_phys,
        "terminal_u2_mm": float(max_top_u2),
        "terminal_rf2_kN": float(rf_rp_y) if rf_rp_y is not None else None,
        "rf_bottom_sum_y_kN": float(rf_bottom_sum),
        "d_min": float(min(d_vals)) if d_vals else None,
        "d_max": float(max(d_vals)) if d_vals else None,
        "h_min": float(min(h_vals)) if h_vals else None,
        "h_max": float(max(h_vals)) if h_vals else None,
        "temporal_prev_to_chosen_min_delta_d": float(min_dd),
        "temporal_violations_gt_1e7": int(n_viol),
        "nodes": phys_nodes,
        "quads": quads,
        "tris": tris,
        "u_nodal": u_nodal,
        "gp_d": gp_d,
        "gp_h": gp_h,
        "gp_miseseri": gp_miseseri,
    }
    odb.close()
    with open(out_json, "w") as fh:
        json.dump(out, fh)
    print("OK", out_json, "n_phys=", n_phys, "frame=", chosen_idx, "u2=", max_top_u2, "rf2=", rf_rp_y, "d_max=", out["d_max"], "min_dd=", min_dd, "viol=", n_viol)


if __name__ == "__main__":
    extract_case(
        "/scratch9/pr21vyci/runs/mode1_pk_f1768_case1_donor_prep/PK_F1769_C1_DONOR.odb",
        "/scratchtemp/pr21vyci/runs/mode1_crossbench_extract/c1_f1769_donor_extracted.json",
        target_step="Step-2",
        target_frame=400,
    )
    extract_case(
        "/scratch9/pr21vyci/runs/f1735_case2_adapted_fracture/PK_F1735_CASE_2_FRAC.odb",
        "/scratchtemp/pr21vyci/runs/mode1_crossbench_extract/c2_f1735_donor_extracted.json",
        target_step="Step-2",
        target_frame=190,
    )
