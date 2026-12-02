# -*- coding: utf-8 -*-
"""
Read-only cluster audit for:
  - Task 2: Exact .odb inventory on /scratchtemp/pr21vyci (path, size, steps, frames)
  - Task 3: Exact abort & lock-state forensics for Case 3 Jobs 1425098, 1425066, 1425269, 1425070
"""
from __future__ import print_function
import os
import json
import re
import glob

try:
    import odbAccess
    HAS_ODB = True
except ImportError:
    HAS_ODB = False


def inspect_odb(path):
    info = {
        "path": path,
        "exists": os.path.isfile(path),
        "size_bytes": os.path.getsize(path) if os.path.isfile(path) else 0,
        "steps": {},
        "total_frames": 0,
        "has_sdv1": False,
        "has_u": False
    }
    if not info["exists"] or not HAS_ODB:
        return info
    try:
        odb = odbAccess.openOdb(path, readOnly=True)
        total = 0
        for sname, step in odb.steps.items():
            nf = len(step.frames)
            info["steps"][sname] = nf
            total += nf
        info["total_frames"] = total
        last_step = list(odb.steps.values())[-1]
        if len(last_step.frames) > 0:
            lf = last_step.frames[-1]
            info["has_sdv1"] = ("SDV1" in lf.fieldOutputs)
            info["has_u"] = ("U" in lf.fieldOutputs)
        odb.close()
    except Exception as e:
        info["error"] = str(e)
    return info


def parse_sta_summary(sta_path):
    if not os.path.isfile(sta_path):
        return {"exists": False}
    step_conv = {}
    step_cutbacks = {}
    last_conv = None
    last_unconv = None
    neg_lpf_count = 0
    prev_lpf = None
    lpf_reversals = 0
    with open(sta_path, "r") as f:
        for line in f:
            s = line.strip().split()
            if len(s) >= 8:
                try:
                    st = int(s[0])
                    inc = int(s[1])
                    att_s = s[2].upper()
                    unconv = ("U" in att_s)
                    is_riks = (s[-1].upper() == "R")
                    lpf = float(s[6]) if is_riks else float(s[7])
                    dlpf = float(s[7]) if is_riks else float(s[8])
                    if unconv:
                        step_cutbacks[st] = step_cutbacks.get(st, 0) + 1
                        last_unconv = {"step": st, "inc": inc, "att": att_s, "lpf": lpf, "dlpf": dlpf, "riks": is_riks}
                    else:
                        step_conv[st] = step_conv.get(st, 0) + 1
                        last_conv = {"step": st, "inc": inc, "att": att_s, "lpf": lpf, "dlpf": dlpf, "riks": is_riks}
                        if is_riks:
                            if dlpf < 0:
                                neg_lpf_count += 1
                            if prev_lpf is not None and lpf < prev_lpf:
                                lpf_reversals += 1
                            prev_lpf = lpf
                except Exception:
                    pass
    return {
        "exists": True,
        "converged_by_step": step_conv,
        "cutbacks_by_step": step_cutbacks,
        "total_converged": sum(step_conv.values()),
        "total_cutbacks_sta": sum(step_cutbacks.values()),
        "last_converged": last_conv,
        "last_unconverged": last_unconv,
        "riks_neg_dlpf_count": neg_lpf_count,
        "riks_lpf_reversals": lpf_reversals
    }


def parse_dat_rf(dat_path):
    if not os.path.isfile(dat_path):
        return {"exists": False}
    pts = []
    with open(dat_path, "r") as f:
        for line in f:
            s = line.strip().split()
            if len(s) >= 3 and s[0] == "999999":
                try:
                    pts.append((float(s[1]), float(s[2])))
                except Exception:
                    pass
    if not pts:
        return {"exists": True, "count": 0}
    peak_idx = max(range(len(pts)), key=lambda i: abs(pts[i][1]))
    du_reversals = sum(1 for i in range(1, len(pts)) if pts[i][0] < pts[i-1][0])
    return {
        "exists": True,
        "count": len(pts),
        "first": {"u2": pts[0][0], "rf2": pts[0][1]},
        "peak": {"idx": peak_idx, "u2": pts[peak_idx][0], "rf2": pts[peak_idx][1]},
        "terminal": {"u2": pts[-1][0], "rf2": pts[-1][1]},
        "u2_reversals_snapback_count": du_reversals,
        "last_10": [{"u2": u, "rf2": r} for u, r in pts[-10:]]
    }


def parse_msg_summary(msg_path):
    if not os.path.isfile(msg_path):
        return {"exists": False}
    summary_lines = []
    arc_lengths_last = []
    errors = []
    with open(msg_path, "r") as f:
        for line in f:
            if "ARC LENGTH" in line.upper() or "INCREMENT" in line and "STARTS." in line:
                arc_lengths_last.append(line.strip())
                if len(arc_lengths_last) > 25:
                    arc_lengths_last.pop(0)
            if "***ERROR" in line or "***WARNING" in line or "ANALYSIS SUMMARY" in line:
                if "***ERROR" in line:
                    errors.append(line.strip())
    # Grab last 35 lines for analysis summary
    with open(msg_path, "r") as f:
        tail = f.readlines()[-40:]
    summary_lines = [l.rstrip() for l in tail]
    return {
        "exists": True,
        "errors": errors[-10:],
        "last_increment_headers": arc_lengths_last[-15:],
        "tail_summary": summary_lines
    }


def inspect_case3_lock_odb(odb_path):
    if not (HAS_ODB and os.path.isfile(odb_path)):
        return {"exists": False}
    odb = odbAccess.openOdb(odb_path, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    node_xy = {}
    for n in inst.nodes:
        node_xy[n.label] = (float(n.coordinates[0]), float(n.coordinates[1]))
    num_elems = len(inst.elements)
    num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems
    elem_cent = {}
    for el in inst.elements:
        if el.label <= num_phys:
            xs = [node_xy[nid][0] for nid in el.connectivity if nid in node_xy]
            ys = [node_xy[nid][1] for nid in el.connectivity if nid in node_xy]
            if xs:
                elem_cent[el.label] = (sum(xs)/len(xs), sum(ys)/len(ys))

    s_keys = list(odb.steps.keys())
    lf = odb.steps[s_keys[-1]].frames[-1]
    max_d = 0.0
    max_d_pos = None
    d_ge_05 = 0
    d_ge_09 = 0
    d_ge_095 = 0
    tip_x_09 = 0.0
    tip_y_09 = 0.0
    tip_x_05 = 0.0
    tip_y_05 = 0.0
    if "SDV1" in lf.fieldOutputs:
        el_max_d = {}
        for v in lf.fieldOutputs["SDV1"].values:
            pe = (v.elementLabel - 1) % num_phys + 1
            val = float(v.data)
            if pe not in el_max_d or val > el_max_d[pe]:
                el_max_d[pe] = val
        for pe, val in el_max_d.items():
            cx, cy = elem_cent.get(pe, (0.0, 0.0))
            if val > max_d:
                max_d = val
                max_d_pos = (cx, cy)
            if val >= 0.5:
                d_ge_05 += 1
                if cx > tip_x_05:
                    tip_x_05, tip_y_05 = cx, cy
            if val >= 0.9:
                d_ge_09 += 1
                if cx > tip_x_09:
                    tip_x_09, tip_y_09 = cx, cy
            if val >= 0.95:
                d_ge_095 += 1

    max_u_mag = 0.0
    max_u_node = None
    if "U" in lf.fieldOutputs:
        for v in lf.fieldOutputs["U"].values:
            u1, u2 = float(v.data[0]), float(v.data[1])
            mag = (u1*u1 + u2*u2)**0.5
            if mag > max_u_mag:
                max_u_mag = mag
                max_u_node = (v.nodeLabel, u1, u2)
    last_inc_num = int(lf.incrementNumber)
    last_frame_val = float(lf.frameValue)
    odb.close()
    return {
        "exists": True,
        "num_phys_elements": num_phys,
        "last_step": s_keys[-1],
        "last_inc_num": last_inc_num,
        "last_frame_value": round(last_frame_val, 6),
        "max_sdv1": round(max_d, 6),
        "max_sdv1_centroid": [round(max_d_pos[0], 4), round(max_d_pos[1], 4)] if max_d_pos else None,
        "elements_d_ge_05": d_ge_05,
        "elements_d_ge_09": d_ge_09,
        "elements_d_ge_095": d_ge_095,
        "furthest_d05_tip": [round(tip_x_05, 4), round(tip_y_05, 4)],
        "furthest_d09_tip": [round(tip_x_09, 4), round(tip_y_09, 4)],
        "max_u_mag_mm": round(max_u_mag, 6),
        "max_u_node": max_u_node
    }


def main():
    # 1. Task 2 ODB Inventory
    odb_inv = {
        "case1_adaptive_1425061": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis/case1_method_c/PK_METHOD_C_CASE1_CYCLE4.odb"),
        "case1_area_normal_1425082": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case1_normal/PK_COST_CASE1_NORMAL.odb"),
        "case2_adaptive_1425064": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis/case2_method_c/PK_METHOD_C_CASE2_CYCLE4.odb"),
        "case2_area_normal_1425097": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case2_normal/PK_COST_CASE2_NORMAL.odb"),
        "case3_area_normal_1425098": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal/PK_COST_CASE3_NORMAL.odb"),
        "case3_narrow_normal_1425066": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis/case3_normal/PK_COST_CASE3_NORMAL.odb"),
        "case3_narrow_normal_rerun_1425269": inspect_odb("/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.odb"),
        "case5_adaptive_1425158": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_method_c/PK_METHOD_C_CASE5_CYCLE4.odb"),
        "case5_area_normal_1425228": inspect_odb("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case5_normal/PK_COST_CASE5_NORMAL.odb"),
    }

    # Inventory all 61 Case 3 Method C (Job 1425070) ODBs
    c3_mc_odbs = sorted(glob.glob("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c/*.odb"))
    c3_mc_list = []
    c3_mc_total_frames = 0
    c3_mc_total_bytes = 0
    for p in c3_mc_odbs:
        res = inspect_odb(p)
        c3_mc_list.append({
            "file": os.path.basename(p),
            "size_bytes": res["size_bytes"],
            "total_frames": res["total_frames"],
            "has_sdv1": res["has_sdv1"],
            "has_u": res["has_u"]
        })
        c3_mc_total_frames += res["total_frames"]
        c3_mc_total_bytes += res["size_bytes"]

    odb_inv["case3_adaptive_1425070"] = {
        "dir": "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c",
        "odb_count": len(c3_mc_list),
        "total_bytes": c3_mc_total_bytes,
        "total_frames": c3_mc_total_frames,
        "sample_first_5": c3_mc_list[:5],
        "sample_last_5": c3_mc_list[-5:]
    }

    # 2. Task 3 Case 3 Abort Forensics
    task3 = {
        "job_1425098_area_normal": {
            "sta": parse_sta_summary("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal/PK_COST_CASE3_NORMAL.sta"),
            "dat": parse_dat_rf("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal/PK_COST_CASE3_NORMAL.dat"),
            "msg": parse_msg_summary("/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_normal/PK_COST_CASE3_NORMAL.msg"),
        },
        "job_1425066_narrow_normal": {
            "sta": parse_sta_summary("/scratchtemp/pr21vyci/runs/cost_analysis/case3_normal/PK_COST_CASE3_NORMAL.sta"),
            "dat": parse_dat_rf("/scratchtemp/pr21vyci/runs/cost_analysis/case3_normal/PK_COST_CASE3_NORMAL.dat"),
            "msg": parse_msg_summary("/scratchtemp/pr21vyci/runs/cost_analysis/case3_normal/PK_COST_CASE3_NORMAL.msg"),
        },
        "job_1425269_narrow_normal_odb": {
            "sta": parse_sta_summary("/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.sta"),
            "dat": parse_dat_rf("/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.dat"),
            "lock_odb_state": inspect_case3_lock_odb("/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.odb"),
        }
    }

    out = {"task2_odb_inventory": odb_inv, "task3_case3_abort_forensics": task3}
    out_path = "/scratchtemp/pr21vyci/runs/post_meeting_dec2/task2_task3_cluster_audit.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    print("WROTE:", out_path)
    print("TASK2_SUMMARY:")
    for k, v in odb_inv.items():
        if k == "case3_adaptive_1425070":
            print("  %s: %d ODBs, %.2f GB, %d total frames" % (k, v["odb_count"], v["total_bytes"]/1e9, v["total_frames"]))
        else:
            print("  %s: exists=%s size=%.2f MB frames=%s sdv1=%s" % (k, v["exists"], v["size_bytes"]/1e6, v["total_frames"], v["has_sdv1"]))
    print("TASK3_LOCK_ODB_1425269:", json.dumps(task3["job_1425269_narrow_normal_odb"]["lock_odb_state"]))
    print("TASK3_1425098_STA:", json.dumps(task3["job_1425098_area_normal"]["sta"]))
    print("TASK3_1425098_DAT_PEAK_TERM:", json.dumps({
        "peak": task3["job_1425098_area_normal"]["dat"].get("peak"),
        "terminal": task3["job_1425098_area_normal"]["dat"].get("terminal"),
        "snapback_u2_reversals": task3["job_1425098_area_normal"]["dat"].get("u2_reversals_snapback_count")
    }))
    print("TASK3_1425066_STA:", json.dumps(task3["job_1425066_narrow_normal"]["sta"]))
    print("TASK3_1425066_DAT_PEAK_TERM:", json.dumps({
        "peak": task3["job_1425066_narrow_normal"]["dat"].get("peak"),
        "terminal": task3["job_1425066_narrow_normal"]["dat"].get("terminal"),
        "snapback_u2_reversals": task3["job_1425066_narrow_normal"]["dat"].get("u2_reversals_snapback_count")
    }))

if __name__ == "__main__":
    main()
