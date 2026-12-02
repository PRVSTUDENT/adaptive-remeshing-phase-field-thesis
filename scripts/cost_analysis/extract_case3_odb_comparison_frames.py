# -*- coding: utf-8 -*-
"""
Read-only extraction of matched SDV1 damage fields from existing /scratchtemp ODBs for Case 3:
  - Left:  Method C Adaptive (Job 1425070, /scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c/)
  - Right: Narrow-Band Pre-Refined Normal (Job 1425269, /scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.odb)
Outputs compact gzipped JSON of element centroids + element-averaged SDV1 + u2/RF2 for side-by-side 1080p video rendering.
Note: Area-refined normal Job 1425098 ODB is MISSING (purged); this script explicitly uses Job 1425269 (narrow-band normal).
"""
from __future__ import print_function
import os
import json
import gzip
import odbAccess


def extract_mesh_centroids(odb):
    inst = list(odb.rootAssembly.instances.values())[0]
    node_xy = {}
    for n in inst.nodes:
        node_xy[n.label] = (float(n.coordinates[0]), float(n.coordinates[1]))
    num_elems = len(inst.elements)
    num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems
    cx = []
    cy = []
    eids = []
    for el in inst.elements:
        if el.label <= num_phys:
            pts = [node_xy[nid] for nid in el.connectivity if nid in node_xy]
            if pts:
                eids.append(el.label)
                cx.append(round(sum(p[0] for p in pts) / float(len(pts)), 3))
                cy.append(round(sum(p[1] for p in pts) / float(len(pts)), 3))
    return num_phys, eids, cx, cy


def extract_frame_sdv1_and_rp(frame, num_phys, eids):
    # Extract RP U2, RF2 (node 999999)
    u2 = None
    rf2 = None
    if "U" in frame.fieldOutputs:
        for v in frame.fieldOutputs["U"].values:
            if v.nodeLabel == 999999:
                u2 = float(v.data[1])
                break
    if "RF" in frame.fieldOutputs:
        for v in frame.fieldOutputs["RF"].values:
            if v.nodeLabel == 999999:
                rf2 = float(v.data[1])
                break

    # Element-averaged SDV1 for physical elements
    d_sum = {}
    d_cnt = {}
    if "SDV1" in frame.fieldOutputs:
        for v in frame.fieldOutputs["SDV1"].values:
            pe = (v.elementLabel - 1) % num_phys + 1
            val = float(v.data)
            d_sum[pe] = d_sum.get(pe, 0.0) + val
            d_cnt[pe] = d_cnt.get(pe, 0) + 1

    # Store only damaged elements (d >= 0.02) as sparse [idx, d] to keep file super compact & fast to plot!
    sparse_idx = []
    sparse_d = []
    max_d = 0.0
    for i, eid in enumerate(eids):
        if eid in d_sum and d_cnt[eid] > 0:
            val = d_sum[eid] / float(d_cnt[eid])
            if val > max_d:
                max_d = val
            if val >= 0.02:
                sparse_idx.append(i)
                sparse_d.append(round(max(0.0, min(1.0, val)), 4))

    return {
        "u2": round(abs(u2), 6) if u2 is not None else None,
        "rf2": round(abs(rf2), 6) if rf2 is not None else None,
        "max_d": round(max_d, 5),
        "idx": sparse_idx,
        "d": sparse_d
    }


def parse_dat_rf(dat_path):
    pts = []
    if not os.path.isfile(dat_path):
        return pts
    with open(dat_path, "r") as f:
        for line in f:
            s = line.strip().split()
            if len(s) >= 3 and s[0] == "999999":
                try:
                    pts.append([round(abs(float(s[1])), 6), round(abs(float(s[2])), 6)])
                except Exception:
                    pass
    return pts


def main():
    # 1. Extract Narrow-Band Normal ODB (Job 1425269)
    norm_odb_path = "/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.odb"
    norm_dat_path = "/scratchtemp/pr21vyci/runs/case3_normal_narrow_band_odb/PK_COST_CASE3_NORMAL_SDV1.dat"
    print("Opening Narrow-Band Normal ODB:", norm_odb_path)
    nodb = odbAccess.openOdb(norm_odb_path, readOnly=True)
    n_phys, n_eids, n_cx, n_cy = extract_mesh_centroids(nodb)

    # Pick key frames across Step-1 & Step-2 up to lock (Frame 236)
    s1 = nodb.steps["Step-1"]
    s2 = nodb.steps["Step-2"]
    n_frames_out = []
    # Step-1 end (u2 = 0.050)
    f_info = extract_frame_sdv1_and_rp(s1.frames[-1], n_phys, n_eids)
    f_info["label"] = "Step-1 End"
    f_info["inc"] = int(s1.frames[-1].incrementNumber)
    n_frames_out.append(f_info)

    # Select 12 evenly/progressively spaced frames in Step-2 (indices from 0 to len-1)
    n_s2 = len(s2.frames)
    sel_s2 = sorted(list(set([
        int(round(frac * (n_s2 - 1)))
        for frac in [0.02, 0.05, 0.10, 0.18, 0.28, 0.40, 0.55, 0.70, 0.85, 0.95, 1.0]
    ])))
    for fi in sel_s2:
        fr = s2.frames[fi]
        f_info = extract_frame_sdv1_and_rp(fr, n_phys, n_eids)
        f_info["label"] = "Step-2 Inc %d" % int(fr.incrementNumber)
        f_info["inc"] = int(fr.incrementNumber)
        n_frames_out.append(f_info)
    nodb.close()
    print("Extracted %d frames from Job 1425269 (phys=%d)" % (len(n_frames_out), n_phys))

    # 2. Extract Method C Adaptive ODBs (Job 1425070)
    mc_dir = "/scratchtemp/pr21vyci/runs/cost_analysis_extended/case3_method_c"
    mc_cycles_to_extract = [
        ("COARSE_JOB1", 0, "multi"),  # extract multiple frames matching normal pre-lock
        ("CYCLE1", 1, "multi"),       # crosses u2 = 0.056 -> 0.060 (contains 0.0582 lock match!)
        ("CYCLE2", 2, "last"),
        ("CYCLE3", 3, "last"),
        ("CYCLE4", 4, "last"),
        ("CYCLE5", 5, "last"),
        ("CYCLE6", 6, "last"),
        ("CYCLE8", 8, "last"),
        ("CYCLE10", 10, "last"),
        ("CYCLE12", 12, "last"),
        ("CYCLE14", 14, "last"),
        ("CYCLE16", 16, "last"),
        ("CYCLE18", 18, "last"),
        ("CYCLE19", 19, "last"),
        ("CYCLE20", 20, "last"),
        ("CYCLE21", 21, "last"),
        ("CYCLE22", 22, "last"),
        ("CYCLE60", 60, "last"),
    ]

    mc_out = []
    for tag, cyc, mode in mc_cycles_to_extract:
        odb_p = os.path.join(mc_dir, "PK_METHOD_C_CASE3_%s.odb" % tag)
        dat_p = os.path.join(mc_dir, "PK_METHOD_C_CASE3_%s.dat" % tag)
        if not os.path.isfile(odb_p):
            continue
        odb = odbAccess.openOdb(odb_p, readOnly=True)
        m_phys, m_eids, m_cx, m_cy = extract_mesh_centroids(odb)
        s_keys = list(odb.steps.keys())
        last_step = odb.steps[s_keys[-1]]
        frames_list = []
        if mode == "multi":
            # Also include Step-1 end for COARSE_JOB1 (u2=0.050)
            if cyc == 0 and len(s_keys) >= 2:
                fr1 = odb.steps[s_keys[0]].frames[-1]
                fi1 = extract_frame_sdv1_and_rp(fr1, m_phys, m_eids)
                fi1["sublabel"] = "Cycle 0 Step-1 End"
                frames_list.append(fi1)
            nf = len(last_step.frames)
            idxs = sorted(list(set([int(round(frac * (nf - 1))) for frac in [0.25, 0.50, 0.75, 1.0]])))
            for idx in idxs:
                fr = last_step.frames[idx]
                fi = extract_frame_sdv1_and_rp(fr, m_phys, m_eids)
                fi["sublabel"] = "Cycle %d Inc %d" % (cyc, int(fr.incrementNumber))
                frames_list.append(fi)
        else:
            fr = last_step.frames[-1]
            fi = extract_frame_sdv1_and_rp(fr, m_phys, m_eids)
            fi["sublabel"] = "Cycle %d Terminal" % cyc
            frames_list.append(fi)
        odb.close()

        # Fallback u2/rf2 from DAT if missing in ODB frame
        dat_pts = parse_dat_rf(dat_p)
        if dat_pts and frames_list[-1]["u2"] is None:
            frames_list[-1]["u2"] = dat_pts[-1][0]
            frames_list[-1]["rf2"] = dat_pts[-1][1]

        mc_out.append({
            "cycle": cyc,
            "tag": tag,
            "num_phys_elements": m_phys,
            "cx": m_cx,
            "cy": m_cy,
            "frames": frames_list
        })
        print("Extracted MC Cycle %d (%d phys elems, %d frames)" % (cyc, m_phys, len(frames_list)))

    # Also build full RF curves from DATs (subsampled to ~300 pts)
    norm_rf = parse_dat_rf(norm_dat_path)
    mc_rf = []
    for cyc in range(0, 24):
        tag = "COARSE_JOB1" if cyc == 0 else ("CYCLE%d" % cyc)
        pts = parse_dat_rf(os.path.join(mc_dir, "PK_METHOD_C_CASE3_%s.dat" % tag))
        if pts:
            step = max(1, len(pts) // 25)
            mc_rf.extend(pts[::step])
            mc_rf.append(pts[-1])

    payload = {
        "normal_job": "1425269.mmaster02",
        "normal_type": "Narrow-Band Pre-Refined Normal (26,431 el, h_ref=0.140 mm; area-refined Job 1425098 ODB purged/missing)",
        "normal_mesh": {"num_phys_elements": n_phys, "cx": n_cx, "cy": n_cy},
        "normal_frames": n_frames_out,
        "normal_rf_curve": norm_rf,
        "mc_job": "1425070.mmaster02",
        "mc_cycles": mc_out,
        "mc_rf_curve": mc_rf
    }
    out_gz = "/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_odb_comparison_data.json.gz"
    with gzip.open(out_gz, "wb") as f:
        f.write(json.dumps(payload).encode("utf-8"))
    print("WROTE:", out_gz, "SIZE_BYTES:", os.path.getsize(out_gz))


if __name__ == "__main__":
    main()
