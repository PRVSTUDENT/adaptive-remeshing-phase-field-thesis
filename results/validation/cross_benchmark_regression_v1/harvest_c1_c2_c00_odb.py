# -*- coding: utf-8 -*-
"""Read-only cluster ODB harvester for Case 1 and Case 2 fresh C00 full-field donors."""
from __future__ import print_function
import json
import os
import sys
from odbAccess import openOdb


def harvest(odb_path, out_prefix):
    odb = openOdb(path=odb_path, readOnly=True)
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

    rp_nid = None
    if "N_RP" in inst.nodeSets:
        rp_nodes = [int(n.label) for n in inst.nodeSets["N_RP"].nodes]
        if rp_nodes:
            rp_nid = rp_nodes[0]
    if rp_nid is None:
        rp_nid = 999999

    bottom_set = set()
    if "N_BOTTOM" in inst.nodeSets:
        bottom_set = set(int(n.label) for n in inst.nodeSets["N_BOTTOM"].nodes)

    curve = []
    prev_gp_d = None
    worst_dd_overall = 0.0
    worst_viol_overall = 0
    trigger_frame = None
    chosen_frame = None

    for sname in ("Step-1", "Step-2"):
        if sname not in odb.steps:
            continue
        st = odb.steps[sname]
        for idx, fr in enumerate(st.frames):
            u_vals = fr.fieldOutputs["U"].values if "U" in fr.fieldOutputs else []
            rf_vals = fr.fieldOutputs["RF"].values if "RF" in fr.fieldOutputs else []
            sdv1 = fr.fieldOutputs["SDV1"].values if "SDV1" in fr.fieldOutputs else []
            if len(u_vals) < 100 or len(sdv1) == 0:
                continue
            u2_rp = None
            for v in u_vals:
                if int(v.nodeLabel) == rp_nid:
                    u2_rp = float(v.data[1])
                    break
            rf2_rp = None
            rf_bot = 0.0
            for v in rf_vals:
                nl = int(v.nodeLabel)
                if nl == rp_nid:
                    rf2_rp = float(v.data[1])
                elif nl in bottom_set:
                    rf_bot += float(v.data[1])

            cur_gp_d = {}
            for v in sdv1:
                el = int(v.elementLabel)
                if el > offset_vis:
                    cur_gp_d["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)

            d_max = max(cur_gp_d.values()) if cur_gp_d else 0.0
            d_min = min(cur_gp_d.values()) if cur_gp_d else 0.0
            step_dd = 0.0
            step_viol = 0
            if prev_gp_d is not None:
                for k, dv in cur_gp_d.items():
                    dd = dv - prev_gp_d.get(k, dv)
                    if dd < step_dd:
                        step_dd = dd
                    if dd < -1.0e-7:
                        step_viol += 1
            if step_dd < worst_dd_overall:
                worst_dd_overall = step_dd
            worst_viol_overall += step_viol
            prev_gp_d = cur_gp_d

            rec = {
                "step": sname,
                "frame_idx": idx,
                "frame_value": float(fr.frameValue),
                "n_u": len(u_vals),
                "u2_mm": u2_rp,
                "rf2_kN": rf2_rp,
                "rf_bottom_sum_y_kN": rf_bot,
                "d_min": d_min,
                "d_max": d_max,
                "min_dd_from_prev_saved": step_dd,
                "violations_gt_1e7": step_viol,
            }
            curve.append(rec)
            if sname == "Step-2":
                if trigger_frame is None and d_max >= 0.50:
                    trigger_frame = (sname, idx, d_max, u2_rp)
                if chosen_frame is None and d_max >= 0.80:
                    chosen_frame = (sname, idx, d_max, u2_rp)

    if chosen_frame is None and trigger_frame is not None:
        chosen_frame = trigger_frame
    if chosen_frame is None and curve:
        chosen_frame = (curve[-1]["step"], curve[-1]["frame_idx"], curve[-1]["d_max"], curve[-1]["u2_mm"])

    # Extract full chosen causal donor frame
    cs_name, cs_idx, _, _ = chosen_frame
    fr = odb.steps[cs_name].frames[cs_idx]
    u_nodal = {}
    for v in fr.fieldOutputs["U"].values:
        nl = int(v.nodeLabel)
        if str(nl) in phys_nodes:
            u_nodal[str(nl)] = [float(v.data[0]), float(v.data[1])]
    rf2_rp = None
    rf_bot = 0.0
    for v in fr.fieldOutputs["RF"].values:
        nl = int(v.nodeLabel)
        if nl == rp_nid:
            rf2_rp = float(v.data[1])
        elif nl in bottom_set:
            rf_bot += float(v.data[1])
    u2_rp = None
    for v in fr.fieldOutputs["U"].values:
        if int(v.nodeLabel) == rp_nid:
            u2_rp = float(v.data[1])
            break

    gp_d = {}
    gp_h = {}
    gp_miseseri = {}
    for v in fr.fieldOutputs["SDV1"].values:
        el = int(v.elementLabel)
        if el > offset_vis:
            gp_d["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)
    for v in fr.fieldOutputs["SDV2"].values:
        el = int(v.elementLabel)
        if el > offset_vis:
            gp_h["%d_%d" % (el - offset_vis, int(v.integrationPoint))] = float(v.data)
    if "MISESERI" in fr.fieldOutputs:
        for v in fr.fieldOutputs["MISESERI"].values:
            el = int(v.elementLabel)
            if el > offset_vis:
                pe_s = str(el - offset_vis)
                if pe_s not in gp_miseseri:
                    gp_miseseri[pe_s] = float(v.data)

    donor_out = {
        "odb_path": odb_path,
        "chosen_step": cs_name,
        "chosen_frame_idx": cs_idx,
        "frame_value": float(fr.frameValue),
        "first_d_ge_0p5_frame": trigger_frame,
        "n_phys_elements": n_phys,
        "n_phys_nodes": len(phys_nodes),
        "n_u_nodal_extracted": len(u_nodal),
        "terminal_u2_mm": u2_rp,
        "terminal_rf2_kN": rf2_rp,
        "rf_bottom_sum_y_kN": rf_bot,
        "d_min": min(gp_d.values()),
        "d_max": max(gp_d.values()),
        "h_min": min(gp_h.values()),
        "h_max": max(gp_h.values()),
        "overall_saved_min_delta_d": worst_dd_overall,
        "overall_saved_violations_gt_1e7": worst_viol_overall,
        "curve": curve,
        "nodes": phys_nodes,
        "quads": quads,
        "tris": tris,
        "u_nodal": u_nodal,
        "gp_d": gp_d,
        "gp_h": gp_h,
        "gp_miseseri": gp_miseseri,
    }
    json_path = out_prefix + ".json"
    with open(json_path, "w") as fh:
        json.dump(donor_out, fh)
    print(
        "HARVEST_OK",
        out_prefix,
        "u_nodes=", len(u_nodal),
        "chosen=", cs_name, cs_idx,
        "u2=", u2_rp,
        "rf2=", rf2_rp,
        "d_max=", donor_out["d_max"],
        "d_min=", donor_out["d_min"],
        "worst_dd=", worst_dd_overall,
        "viol=", worst_viol_overall,
    )
    odb.close()


if __name__ == "__main__":
    harvest(sys.argv[1], sys.argv[2])
