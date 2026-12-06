# -*- coding: utf-8 -*-
"""
Read-only extraction of per-displacement SDV1 damage fields from regenerated ODBs in:
  /scratch/pr21vyci/runs/damage_odb_regen/
for Mode-I Cases 1, 2, and 5 (paired normal vs. incremental adaptive).

Outputs compact gzipped JSON files matching the Case 3 ODB comparison schema
(element centroids + element-averaged sparse SDV1 + u2/rf2 + full DAT RF curves)
for publication figure generation without fabricating or altering any ODB.
"""
from __future__ import print_function
import os
import sys
import re
import time
import json
import gzip
import argparse
import numpy as np
import odbAccess


ROOT = "/scratch/pr21vyci/runs/damage_odb_regen"

CASE_SPECS = {
    1: {
        "case": 1,
        "title": "Case 1 (Mode-I Single-Edge-Notched Plate)",
        "normal_tag": "case1_normal",
        "normal_job": "1425932.mmaster02",
        "normal_odb": "PK_COST_CASE1_NORMAL.odb",
        "normal_dat": "PK_COST_CASE1_NORMAL.dat",
        "normal_type": "Area-Refined Normal (1425932, 30,056 el, *STATIC)",
        "adaptive_tag": "case1_adaptive",
        "adaptive_job": "1425933.mmaster02",
        "adaptive_type": "Incremental Adaptive Final-Band (1425933, 2,906 -> 9,721 el)",
        "adaptive_summary": "METHOD_C_CASE1_FULL_RUN_SUMMARY.json",
        "extra_match_u2": [0.005800, 0.006817, 0.007819, 0.008401, 0.008837, 0.010519],
    },
    2: {
        "case": 2,
        "title": "Case 2 (Edge-Notched Plate with Off-Axis Hole)",
        "normal_tag": "case2_normal",
        "normal_job": "1425934.mmaster02",
        "normal_odb": "PK_COST_CASE2_NORMAL.odb",
        "normal_dat": "PK_COST_CASE2_NORMAL.dat",
        "normal_type": "Area-Refined Normal (1425934, 33,085 el, *STATIC locked at dt_min)",
        "adaptive_tag": "case2_adaptive",
        "adaptive_job": "1426087.mmaster02",
        "adaptive_type": "Incremental Adaptive Final-Band (1426087, 2,906 -> 11,990 el)",
        "adaptive_summary": "METHOD_C_CASE2_FULL_RUN_SUMMARY.json",
        "extra_match_u2": [0.005000, 0.006039, 0.007071, 0.007550, 0.008107, 0.009404],
    },
    5: {
        "case": 5,
        "title": "Case 5 (Seven-Hole Plate)",
        "normal_tag": "case5_normal_riks",
        "normal_job": "1425936.mmaster02",
        "normal_odb": "PK_NORM_CASE5_RIKS.odb",
        "normal_dat": "PK_NORM_CASE5_RIKS.dat",
        "normal_type": "Area-Refined Normal RIKS (1425936, 155,054 el, *STATIC, RIKS)",
        "adaptive_tag": "case5_adaptive",
        "adaptive_job": "1425937.mmaster02",
        "adaptive_type": "Incremental Adaptive (1425937, 2,566 -> 15,708 el)",
        "adaptive_summary": "METHOD_C_CASE5_FULL_RUN_SUMMARY.json",
        "extra_match_u2": [0.005000, 0.005512, 0.006023, 0.006525, 0.007047, 0.007588, 0.010156],
    },
}

STEP_INC_RE = re.compile(r"STEP\s+(\d+)\s+INCREMENT\s+(\d+)")
INC_SUM_RE = re.compile(r"INCREMENT\s+(\d+)\s+SUMMARY")


def log(msg):
    print(msg)
    sys.stdout.flush()


def parse_dat_step_inc_rf(dat_path):
    """Parse chronological Step-1 / Step-2 (inc, u2, rf2) lists and full curve from .dat."""
    by_step_list = {1: [], 2: []}
    by_step_inc = {}
    curve = []
    if not os.path.isfile(dat_path):
        return by_step_list, by_step_inc, curve
    cur_step = 1
    cur_inc = 0
    with open(dat_path, "r") as f:
        for line in f:
            m = STEP_INC_RE.search(line)
            if m:
                cur_step = int(m.group(1))
                cur_inc = int(m.group(2))
                continue
            m2 = INC_SUM_RE.search(line)
            if m2:
                cur_inc = int(m2.group(1))
                continue
            s = line.strip().split()
            if len(s) >= 3 and s[0] == "999999":
                try:
                    u2 = abs(float(s[1]))
                    rf2 = abs(float(s[2]))
                    by_step_inc[(cur_step, cur_inc)] = (u2, rf2)
                    by_step_list.setdefault(cur_step, []).append((cur_inc, u2, rf2))
                    curve.append([round(u2, 7), round(rf2, 7)])
                except Exception:
                    pass
    return by_step_list, by_step_inc, curve


def find_rp_region(odb, inst):
    for ns_dict in (odb.rootAssembly.nodeSets, inst.nodeSets):
        for key in ("N_RP", "RP", "TOP_RP"):
            if key in ns_dict:
                return ns_dict[key]
    return None


def extract_mesh_centroids(odb):
    t0 = time.time()
    inst = list(odb.rootAssembly.instances.values())[0]
    node_xy = {}
    for n in inst.nodes:
        c = n.coordinates
        node_xy[n.label] = (float(c[0]), float(c[1]))
    num_elems = len(inst.elements)
    num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems
    cx = []
    cy = []
    eids = []

    elems_seq = inst.elements
    fast_slice = (
        num_phys > 0
        and len(elems_seq) >= num_phys
        and elems_seq[0].label == 1
        and elems_seq[num_phys - 1].label == num_phys
    )
    iter_elems = elems_seq[:num_phys] if fast_slice else elems_seq
    for el in iter_elems:
        if el.label <= num_phys:
            pts = [node_xy[nid] for nid in el.connectivity if nid in node_xy]
            if pts:
                eids.append(int(el.label))
                inv_n = 1.0 / float(len(pts))
                cx.append(round(sum(p[0] for p in pts) * inv_n, 5))
                cy.append(round(sum(p[1] for p in pts) * inv_n, 5))
    log("  mesh_centroids: %d phys elems in %.2fs (fast_slice=%s)" % (len(eids), time.time() - t0, fast_slice))
    return num_phys, eids, cx, cy


def extract_rp_u2_rf2(frame, rp_region):
    u2 = None
    rf2 = None
    if "U" in frame.fieldOutputs:
        fo_u = frame.fieldOutputs["U"]
        vals = fo_u.getSubset(region=rp_region).values if rp_region is not None else fo_u.values
        for v in vals:
            if v.nodeLabel == 999999:
                u2 = abs(float(v.data[1]))
                break
    if "RF" in frame.fieldOutputs:
        fo_rf = frame.fieldOutputs["RF"]
        vals = fo_rf.getSubset(region=rp_region).values if rp_region is not None else fo_rf.values
        for v in vals:
            if v.nodeLabel == 999999:
                rf2 = abs(float(v.data[1]))
                break
    return u2, rf2


def extract_frame_sdv1_fast(frame, num_phys, eids, rp_region, dat_u2_rf2=None, threshold=0.01):
    # Always read authoritative U2 and RF2 from the exact ODB frame; fallback to DAT only if missing
    u2, rf2 = extract_rp_u2_rf2(frame, rp_region)
    if u2 is None and dat_u2_rf2 is not None:
        u2 = dat_u2_rf2[0]
    if rf2 is None and dat_u2_rf2 is not None:
        rf2 = dat_u2_rf2[1]

    if "SDV1" in frame.fieldOutputs:
        sdv = frame.fieldOutputs["SDV1"]
        blocks = getattr(sdv, "bulkDataBlocks", None)
        if blocks:
            d_sum = np.zeros(num_phys, dtype=np.float64)
            d_cnt = np.zeros(num_phys, dtype=np.int32)
            for bk in blocks:
                el_labels = np.asarray(bk.elementLabels, dtype=np.int64)
                pe_idx = (el_labels - 1) % num_phys
                vals = np.asarray(bk.data, dtype=np.float64).reshape(-1)
                d_sum += np.bincount(pe_idx, weights=vals, minlength=num_phys)
                d_cnt += np.bincount(pe_idx, minlength=num_phys)
            mask = d_cnt > 0
            elem_avg = np.zeros(num_phys, dtype=np.float64)
            elem_avg[mask] = d_sum[mask] / d_cnt[mask]
        else:
            d_sum = {}
            d_cnt = {}
            for v in sdv.values:
                pe = (v.elementLabel - 1) % num_phys + 1
                val = float(v.data)
                d_sum[pe] = d_sum.get(pe, 0.0) + val
                d_cnt[pe] = d_cnt.get(pe, 0) + 1
            elem_avg = np.zeros(num_phys, dtype=np.float64)
            for i, eid in enumerate(eids):
                if eid in d_sum and d_cnt[eid] > 0:
                    elem_avg[i] = d_sum[eid] / float(d_cnt[eid])
    else:
        elem_avg = np.zeros(num_phys, dtype=np.float64)

    max_d = float(elem_avg.max()) if elem_avg.size > 0 else 0.0
    nz_idx = np.where(elem_avg >= threshold)[0]
    sparse_idx = [int(i) for i in nz_idx]
    sparse_d = [round(min(1.0, max(0.0, float(elem_avg[i]))), 4) for i in nz_idx]

    return {
        "u2": round(u2, 7) if u2 is not None else None,
        "rf2": round(rf2, 7) if rf2 is not None else None,
        "max_d": round(max_d, 5),
        "idx": sparse_idx,
        "d": sparse_d,
    }


def select_frames_from_dat(odb, by_step_list, by_step_inc, target_u2s, is_adaptive=False, cyc=0):
    step_names = list(odb.steps.keys())
    selected = []

    if len(step_names) >= 2:
        s1_name = step_names[0]
        s1 = odb.steps[s1_name]
        if len(s1.frames) > 0:
            fr1 = s1.frames[-1]
            inc1 = int(fr1.incrementNumber)
            lbl1 = "Cycle %d %s End" % (cyc, s1_name) if is_adaptive else "%s End" % s1_name
            selected.append((1, s1_name, len(s1.frames) - 1, lbl1, by_step_inc.get((1, inc1))))

    last_step_num = len(step_names)
    s_last_name = step_names[-1]
    s_last = odb.steps[s_last_name]
    n_fr = len(s_last.frames)
    dat_rows = by_step_list.get(last_step_num, [])

    # Map frame indices to .dat rows without touching ODB frame field metadata for all 500+ frames:
    # Usually frame 0 is inc 0, and frame k (1..len(dat_rows)) corresponds to dat_rows[k-1].
    # Build frame_meta = [(fi, inc, u2, rf2)] using O(1) mapping when n_fr == len(dat_rows) + 1.
    frame_meta = []
    if len(dat_rows) > 0 and n_fr == len(dat_rows) + 1:
        frame_meta.append((0, 0, None, None))
        for k, (inc, u2, rf2) in enumerate(dat_rows):
            frame_meta.append((k + 1, inc, u2, rf2))
    elif len(dat_rows) > 0 and n_fr == len(dat_rows):
        for k, (inc, u2, rf2) in enumerate(dat_rows):
            frame_meta.append((k, inc, u2, rf2))
    else:
        # Fallback: only check evenly spaced indices + dat inc lookup if counts differ
        log("  note: frame count %d vs dat rows %d in step %d; sampling indices directly" % (n_fr, len(dat_rows), last_step_num))
        for fi in range(n_fr):
            inc = int(s_last.frames[fi].incrementNumber)
            pair = by_step_inc.get((last_step_num, inc))
            frame_meta.append((fi, inc, pair[0] if pair else None, pair[1] if pair else None))

    chosen = set()
    fracs = (0.0, 0.20, 0.40, 0.60, 0.80, 1.0) if is_adaptive else [k / 20.0 for k in range(21)]
    for frac in fracs:
        chosen.add(int(round(frac * (n_fr - 1))))

    valid_rf = [(fi, r) for fi, _, _, r in frame_meta if r is not None]
    if valid_rf:
        chosen.add(max(valid_rf, key=lambda t: t[1])[0])

    valid_u2 = [(fi, u) for fi, _, u, _ in frame_meta if u is not None]
    if valid_u2:
        u_min = min(u for _, u in valid_u2)
        u_max = max(u for _, u in valid_u2)
        for tu2 in target_u2s:
            if (not is_adaptive) or (u_min - 1e-4 <= tu2 <= u_max + 1e-4):
                best_fi = min(valid_u2, key=lambda t: abs(t[1] - tu2))[0]
                chosen.add(best_fi)

    for fi in sorted(chosen):
        fr = s_last.frames[fi]
        inc = int(fr.incrementNumber)
        pair = by_step_inc.get((last_step_num, inc))
        if is_adaptive:
            lbl = "Cycle %d Terminal" % cyc if fi == n_fr - 1 else "Cycle %d Inc %d" % (cyc, inc)
        else:
            lbl = "%s Inc %d" % (s_last_name, inc)
        selected.append((last_step_num, s_last_name, fi, lbl, pair))

    return selected


def extract_case(spec, out_dir):
    cnum = spec["case"]
    t_case = time.time()
    log("=== Extracting Case %d ===" % cnum)

    # 1. Normal ODB
    norm_dir = os.path.join(ROOT, spec["normal_tag"])
    norm_odb_p = os.path.join(norm_dir, spec["normal_odb"])
    norm_dat_p = os.path.join(norm_dir, spec["normal_dat"])
    norm_by_list, norm_by_si, norm_rf = parse_dat_step_inc_rf(norm_dat_p)
    log("Opening normal ODB: %s (DAT pts=%d)" % (norm_odb_p, len(norm_rf)))
    t_open = time.time()
    nodb = odbAccess.openOdb(norm_odb_p, readOnly=True)
    log("  openOdb took %.2fs" % (time.time() - t_open))
    n_inst = list(nodb.rootAssembly.instances.values())[0]
    n_rp = find_rp_region(nodb, n_inst)
    n_phys, n_eids, n_cx, n_cy = extract_mesh_centroids(nodb)
    n_sel = select_frames_from_dat(nodb, norm_by_list, norm_by_si, spec["extra_match_u2"], is_adaptive=False)
    log("  selected %d normal frames; extracting SDV1..." % len(n_sel))

    t_f = time.time()
    n_frames_out = []
    for idx_sel, (_, sname, fi, lbl, pair) in enumerate(n_sel):
        fr = nodb.steps[sname].frames[fi]
        info = extract_frame_sdv1_fast(fr, n_phys, n_eids, n_rp, dat_u2_rf2=pair)
        info["label"] = lbl
        info["step"] = sname
        info["inc"] = int(fr.incrementNumber)
        n_frames_out.append(info)
        if (idx_sel + 1) % 5 == 0 or idx_sel == len(n_sel) - 1:
            log("    normal frame %d/%d (%.2fs)" % (idx_sel + 1, len(n_sel), time.time() - t_f))
    nodb.close()
    log("Normal extracted %d frames in %.2fs" % (len(n_frames_out), time.time() - t_f))

    # 2. Adaptive Cycle ODBs
    mc_dir = os.path.join(ROOT, spec["adaptive_tag"])
    sum_p = os.path.join(mc_dir, spec["adaptive_summary"])
    mc_summary = json.load(open(sum_p, "r"))
    mc_out = []
    mc_rf = []

    for cyc_entry in mc_summary["cycles"]:
        cyc = int(cyc_entry["cycle"])
        jname = str(cyc_entry["job_name"])
        odb_p = str(os.path.join(mc_dir, jname + ".odb"))
        dat_p = str(os.path.join(mc_dir, jname + ".dat"))
        cyc_by_list, cyc_by_si, cyc_rf = parse_dat_step_inc_rf(dat_p)
        if cyc_rf:
            mc_rf.extend(cyc_rf)

        odb = odbAccess.openOdb(odb_p, readOnly=True)
        inst = list(odb.rootAssembly.instances.values())[0]
        rp = find_rp_region(odb, inst)
        m_phys, m_eids, m_cx, m_cy = extract_mesh_centroids(odb)
        m_sel = select_frames_from_dat(odb, cyc_by_list, cyc_by_si, spec["extra_match_u2"], is_adaptive=True, cyc=cyc)
        frames_list = []
        for _, sname, fi, lbl, pair in m_sel:
            fr = odb.steps[sname].frames[fi]
            info = extract_frame_sdv1_fast(fr, m_phys, m_eids, rp, dat_u2_rf2=pair)
            info["sublabel"] = lbl
            info["step"] = sname
            info["inc"] = int(fr.incrementNumber)
            frames_list.append(info)
        odb.close()

        mc_out.append({
            "cycle": cyc,
            "job_name": jname,
            "odb_path": odb_p,
            "odb_bytes": int(os.path.getsize(odb_p)),
            "num_phys_elements": int(m_phys),
            "cx": m_cx,
            "cy": m_cy,
            "frames": frames_list,
        })
        log("Adaptive Cycle %d extracted %d frames (%d phys elems)" % (cyc, len(frames_list), m_phys))

    payload = {
        "case": cnum,
        "title": spec["title"],
        "normal_job": spec["normal_job"],
        "normal_type": spec["normal_type"],
        "normal_odb_path": norm_odb_p,
        "normal_odb_bytes": int(os.path.getsize(norm_odb_p)),
        "normal_mesh": {"num_phys_elements": int(n_phys), "cx": n_cx, "cy": n_cy},
        "normal_frames": n_frames_out,
        "normal_rf_curve": norm_rf,
        "mc_job": spec["adaptive_job"],
        "mc_type": spec["adaptive_type"],
        "mc_summary": mc_summary,
        "mc_cycles": mc_out,
        "mc_rf_curve": mc_rf,
    }

    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    out_gz = os.path.join(out_dir, "case%d_odb_damage_data.json.gz" % cnum)
    with gzip.open(out_gz, "wb") as f:
        f.write(json.dumps(payload).encode("utf-8"))
    log("WROTE: %s SIZE_BYTES: %d TOTAL_TIME_S: %.2f" % (out_gz, os.path.getsize(out_gz), time.time() - t_case))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", choices=["1", "2", "5", "all"], default="all")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "extracted_damage"))
    args = ap.parse_args()

    cases = [1, 2, 5] if args.case == "all" else [int(args.case)]
    for c in cases:
        extract_case(CASE_SPECS[c], args.out_dir)


if __name__ == "__main__":
    main()
