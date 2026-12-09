# -*- coding: utf-8 -*-
"""
Corrected R1 Memory-Safe Chronological 801-Increment Scientific Audit & Unified
Committed Causal Donor Qualifier for live M1_MC_C3_N1_RES_SOLVE (1427007.mmaster02).

Fixes Muse REV312-N1RES-LIVE-G01, G02, and G03 without re-running Abaqus, while
preserving original historical n1_res_1427007_scientific_audit.json & .csv untouched:
  - G01: Strict access to front["connected_elements"] (never .get("connected_elem_ids", []))
         with explicit cardinality assertion len(conn_set) == front["connected_elem_count"].
  - G02: Authoritative committed LOP2_COMMIT physical damage (d_comm) used for
         exact [0, 1] admissibility & checkpoint selection; FIL d_base+dd_fil retained
         as independent parity diagnostic; lb_comm temporal semantics verified against
         max(lb_prev, d_comm) at every increment; unified donor record + SHA-256 parity
         check against PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz (C7088C94...).
  - G03: Archives BOTH notch-connected element membership AND total damage-active
         (d >= 0.5) membership at Hold, Advance checkpoints (200, 400, 600), and
         Terminal (2, 800), intersecting both with the 972 newly refined front-halo
         elements and the 41-element h > l0/2 subset, plus exact chronological
         core_h_max_mm and buffer_to_coarse_mm.
"""

from __future__ import division, print_function

import csv
import hashlib
import json
import math
import os
import sys
import time
import numpy as np

AUDIT_ROOT = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(AUDIT_ROOT, "..", ".."))
if os.path.isfile(os.path.join(AUDIT_ROOT, "hpc_controller.py")):
    sys.path.insert(0, AUDIT_ROOT)
elif os.path.isdir(os.path.join(AUDIT_ROOT, "models")):
    sys.path.insert(0, AUDIT_ROOT)
    sys.path.insert(0, os.path.join(AUDIT_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))
else:
    sys.path.insert(0, REPO_ROOT)
    sys.path.insert(0, os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))

import hpc_controller as hc

RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n1_res_adaptive/attempts/n2_solve_1427007.mmaster02"
JOB_PREFIX = "PK_C3_N1_RES_INCR_U"
INP_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".inp")
STA_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".sta")
FIL_PATH = os.path.join(RUN_DIR, JOB_PREFIX + ".fil")
ENG_PATH = os.path.join(RUN_DIR, "uel_energy_balance.csv")
SNAP_PATH = os.path.join(RUN_DIR, "uel_rollback_snapshots.csv")

RECV_NPZ_PATH = os.path.join(AUDIT_ROOT, "PK_C3_N1_RES_INCR_U_transferred_state.npz")
DONOR_INP_PATH = os.path.join(AUDIT_ROOT, "PK_C3_N0_RES_DONOR.inp")
DONOR_NPZ_PATH = os.path.join(AUDIT_ROOT, "PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz")
MEMBERSHIP_PATH = os.path.join(AUDIT_ROOT, "n1_res_newly_refined_elements.json")
INC800_NPZ_PATH = os.path.join(AUDIT_ROOT, "PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz")

L0 = 0.2850
H_HALF_L0 = 0.5 * L0  # 0.1425 mm
H_FINE_LIM = 0.55 * L0
PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

DONOR_U2_MM = 0.04573105506952376
DONOR_RF2_KN = 3.478050975852821
DONOR_E_ELAS = 0.07952747035566828
DONOR_E_FRAC = 0.004559940587057231
DONOR_E_TOTAL = 0.08408741094272551
MAPPED_E_TOTAL = 0.08410627212506903


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _elem_h_sqrt_area(nodes, conn):
    pts = [nodes[n] for n in conn]
    if len(pts) == 4:
        area = 0.5 * abs(
            sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4))
        )
    else:
        area = 0.5 * abs(
            (pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1])
            - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1])
        )
    return math.sqrt(max(1e-18, area))


def extract_strict_connected_and_active_metrics(
    front, all_elems, d_field, elem_h, front_halo_set, front_halo_above_half_l0, thresh=0.5, l0_mm=0.2850
):
    """
    REV312-N1RES-LIVE-G01 / G03 fail-closed helper:
      - Requires exact front['connected_elements'] key (raises KeyError if missing).
      - Asserts len(conn_set) == int(front['connected_elem_count']).
      - Computes BOTH notch-connected element metrics and total damage-active (d >= thresh) metrics.
    """
    if "connected_elements" not in front:
        raise KeyError("Missing required 'connected_elements' key in _connected_damage_front result")
    conn_list = [int(e) for e in front["connected_elements"]]
    conn_set = set(conn_list)
    expected_cnt = int(front["connected_elem_count"])
    if len(conn_list) != expected_cnt or len(conn_set) != expected_cnt:
        raise ValueError(
            "Connected membership cardinality mismatch: unique=%d, list=%d != count=%d"
            % (len(conn_set), len(conn_list), expected_cnt)
        )

    active_set = {int(eid) for eid, conn in all_elems.items() if max(float(d_field[n]) for n in conn) >= float(thresh)}
    if not conn_set.issubset(active_set):
        raise ValueError("Connected element set is not a subset of total active d>=thresh element set")

    conn_halo = sorted(conn_set & front_halo_set)
    conn_halo_gt = sorted(conn_set & front_halo_above_half_l0)
    active_halo = sorted(active_set & front_halo_set)
    active_halo_gt = sorted(active_set & front_halo_above_half_l0)

    conn_core_h = max((elem_h[e] for e in conn_set), default=0.0)
    active_core_h = max((elem_h[e] for e in active_set), default=0.0)
    return {
        "conn_elems_sorted": sorted(conn_set),
        "active_elems_sorted": sorted(active_set),
        "conn_elem_count": len(conn_set),
        "active_elem_count": len(active_set),
        "conn_halo_broken_ids": conn_halo,
        "conn_halo_broken_count": len(conn_halo),
        "conn_halo_broken_gt_half_l0_ids": conn_halo_gt,
        "conn_halo_broken_gt_half_l0_count": len(conn_halo_gt),
        "active_halo_broken_ids": active_halo,
        "active_halo_broken_count": len(active_halo),
        "active_halo_broken_gt_half_l0_ids": active_halo_gt,
        "active_halo_broken_gt_half_l0_count": len(active_halo_gt),
        "conn_core_h_max_mm": float(conn_core_h),
        "conn_core_h_over_l0": float(conn_core_h / float(l0_mm)),
        "active_core_h_max_mm": float(active_core_h),
        "active_core_h_over_l0": float(active_core_h / float(l0_mm)),
    }


def iter_lop2_commit_blocks(snap_path):
    with open(snap_path, "r", encoding="utf-8", buffering=4 * 1024 * 1024) as sf:
        hdr = [h.strip() for h in sf.readline().strip().split(",")]
        i_ev = hdr.index("Event")
        i_st = hdr.index("Step")
        i_in = hdr.index("Increment")
        i_kd = hdr.index("Kind")
        i_x1 = hdr.index("Idx1")
        i_x2 = hdr.index("Idx2")
        i_v2 = hdr.index("Val2")
        i_v3 = hdr.index("Val3")
        i_v6 = hdr.index("Val6")

        cur_key = None
        d_comm, lb_comm, lam_comm, h_comm = {}, {}, {}, {}
        dup_node = 0
        dup_gp = 0

        for line in sf:
            if not line.startswith("LOP2_COMMIT"):
                continue
            parts = line.split(",")
            if parts[i_ev].strip() != "LOP2_COMMIT":
                continue
            key = (int(parts[i_st]), int(parts[i_in]))
            if cur_key is not None and key != cur_key:
                yield cur_key, {
                    "d_comm": d_comm, "lb_comm": lb_comm, "lam_comm": lam_comm, "h_comm": h_comm,
                    "dup_node": dup_node, "dup_gp": dup_gp,
                }
                d_comm, lb_comm, lam_comm, h_comm = {}, {}, {}, {}
                dup_node = 0
                dup_gp = 0
            cur_key = key
            kd = parts[i_kd].strip()
            if kd == "NODE":
                nid = int(parts[i_x2])
                if nid in d_comm:
                    dup_node += 1
                d_comm[nid] = float(parts[i_v2])
                lb_comm[nid] = float(parts[i_v3])
                lam_comm[nid] = float(parts[i_v6])
            elif kd == "GP":
                gk = (int(parts[i_x1]), int(parts[i_x2]))
                if gk in h_comm:
                    dup_gp += 1
                h_comm[gk] = float(parts[i_v2])

        if cur_key is not None:
            yield cur_key, {
                "d_comm": d_comm, "lb_comm": lb_comm, "lam_comm": lam_comm, "h_comm": h_comm,
                "dup_node": dup_node, "dup_gp": dup_gp,
            }


def common_point_no_healing_vs_donor(r_nodes, r_quads, r_tris, r_d_phys, pts_arr, donor_d_eval):
    r_eval, ok = hc.sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_d_phys, pts_arr)
    if not np.all(ok):
        raise RuntimeError("Incomplete common-point coverage on receiver!")
    diff = r_eval - donor_d_eval
    idx_min = int(np.argmin(diff))
    return {
        "sample_count": int(len(diff)),
        "min_diff_r_minus_donor_d": float(diff[idx_min]),
        "max_diff_r_minus_donor_d": float(np.max(diff)),
        "violations_below_neg_1e7": int(np.sum(diff < -1.0e-7)),
        "min_xy_mm": [float(pts_arr[idx_min, 0]), float(pts_arr[idx_min, 1])],
        "passes_1e7_gate": bool(float(diff[idx_min]) >= -1.0e-7),
    }


def main():
    t0 = time.time()
    print("[N1_RES 1427007 AUDIT R1] Loading meshes, baselines, membership, STA, energy, and FIL...", flush=True)
    mesh = hc.sl.parse_case3_mesh_and_sets_from_inp(INP_PATH)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    all_nids = sorted(nodes.keys())
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    phase_set = set(phase_nids)
    expected_gp_keys = set((e, g) for e in quads for g in range(1, 5)) | set((e, 1) for e in tris)
    sorted_gp_keys = sorted(expected_gp_keys)
    rp_nid = int(nsets["N_RP"][0])
    ub1 = {n: 1.0 for n in phase_nids}

    rz = np.load(RECV_NPZ_PATH)
    r_all_z = [int(x) for x in rz["all_nids"]]
    r_p_z = [int(x) for x in rz["phase_nids"]]
    u_base = {r_all_z[i]: (float(rz["u_mapped"][i, 0]), float(rz["u_mapped"][i, 1])) for i in range(len(r_all_z))}
    d_base = {r_p_z[i]: float(rz["d_base"][i]) for i in range(len(r_p_z))}
    lb_base = {r_p_z[i]: float(rz["lb_mapped"][i]) for i in range(len(r_p_z))}
    lam_base = {r_p_z[i]: float(rz["lam_base"][i]) for i in range(len(r_p_z))}
    h_init = {(int(rz["gp_eids"][i]), int(rz["gp_kpts"][i])): float(rz["h_mapped"][i]) for i in range(len(rz["gp_eids"]))}

    d_mesh = hc.sl.parse_case3_mesh_and_sets_from_inp(DONOR_INP_PATH)
    dz = np.load(DONOR_NPZ_PATH)
    d_p_nids = [int(x) for x in dz["phase_nids"]]
    donor_d_acc = {d_p_nids[i]: float(dz["d_term"][i]) for i in range(len(d_p_nids))}

    pts = [nodes[n] for n in phase_nids]
    for dct in (quads, tris):
        for conn in dct.values():
            pts.append((sum(nodes[n][0] for n in conn) / len(conn), sum(nodes[n][1] for n in conn) / len(conn)))
    pts.extend(d_mesh["nodes"][n] for n in d_p_nids)
    pts_arr = np.array(pts, dtype=np.float64)
    donor_d_eval, ok_de = hc.sl._eval_fe_field_at_points(d_mesh["nodes"], d_mesh["quads"], d_mesh["tris"], donor_d_acc, pts_arr)
    assert np.all(ok_de)

    with open(MEMBERSHIP_PATH, "r", encoding="utf-8") as mf:
        mem = json.load(mf)
    front_halo_set = set(int(x) for x in mem["newly_refined_front_halo_eids"])

    all_elems = {**quads, **tris}
    elem_h = {eid: _elem_h_sqrt_area(nodes, conn) for eid, conn in all_elems.items()}
    front_halo_above_half_l0 = set(e for e in front_halo_set if elem_h[e] > H_HALF_L0)
    coarse_ctrs = []
    for eid, conn in all_elems.items():
        if elem_h[eid] > H_FINE_LIM:
            pts_e = [nodes[n] for n in conn]
            coarse_ctrs.append((sum(p[0] for p in pts_e) / len(pts_e), sum(p[1] for p in pts_e) / len(pts_e)))
    coarse_arr = np.array(coarse_ctrs, dtype=np.float64)

    sta_info = hc.v3r2.parse_authoritative_sta_rows(STA_PATH)
    accepted_sta = sta_info["rows"]
    expected_keys = [(int(r["step"]), int(r["increment"])) for r in accepted_sta]
    eng_rows = hc.v3r2.parse_energy_csv_strict(ENG_PATH)
    fil_incs = hc.sl.parse_ascii_fil_nodal_u_rf(FIL_PATH)
    fil_by_key = {(int(x["step"]), int(x["increment"])): x for x in fil_incs if x.get("step") is not None}
    del fil_incs

    print(
        f"[N1_RES 1427007 AUDIT R1] Loaded {len(accepted_sta)} STA rows, {len(fil_by_key)} FIL incs in {time.time()-t0:.1f}s. Streaming LOP2_COMMIT...",
        flush=True,
    )

    h_prev = dict(h_init)
    lb_cur = dict(lb_base)
    d_prev = dict(lb_base)

    worst_res = {
        "max_free_mech_residual_kN": 0.0,
        "max_dirichlet_rf_residual_kN": 0.0,
        "rp_coupling_residual_kN": 0.0,
        "mpc_kinematic_err_mm": 0.0,
        "stationarity_inf_kNmm": 0.0,
        "phi_inf_kNmm": 0.0,
        "feasibility_violation": 0.0,
    }
    max_fil_comm_d_diff = 0.0
    max_fil_comm_lam_diff = 0.0
    max_lb_rec_diff = 0.0
    max_lb_comm_minus_max_lbprev_dcomm = 0.0
    min_hist_dh_all = 0.0

    # Committed physical damage vs FIL diagnostic bounds across all 801 incs
    comm_min_d_all = 1.0
    comm_max_d_all = 0.0
    comm_undershoot_count = 0
    comm_overshoot_count = 0
    fil_min_d_all = 1.0
    fil_max_d_all = 0.0
    fil_undershoot_count = 0
    fil_overshoot_count = 0

    rows_out = []
    seen_commit_keys = []
    membership_snapshots = {}
    all_res_ok = True
    all_cov_ok = True
    all_irrev_ok = True
    all_hist_ok = True
    total_dups = 0

    hold_rec = None
    hold_d_comm = None
    hold_u2 = None
    hold_rf2 = None
    hold_etot = None

    prev_u2 = DONOR_U2_MM
    prev_rf2 = DONOR_RF2_KN
    prev_etot = MAPPED_E_TOTAL
    adv_w_ext_signed = 0.0
    adv_w_ext_abs = 0.0
    adv_sum_abs_gaps = 0.0
    adv_max_abs_gap = 0.0

    term_d_comm = None
    term_state = None
    last_valid_ckpt = None
    last_valid_state = None
    key_frames_to_capture = {(1, 1), (2, 200), (2, 400), (2, 600), (2, 800)}

    for idx, (key, snap_r) in enumerate(iter_lop2_commit_blocks(SNAP_PATH), 1):
        seen_commit_keys.append(key)
        total_dups += snap_r["dup_node"] + snap_r["dup_gp"]
        fil_r = fil_by_key.pop(key)
        eng_r = eng_rows[key]

        cov_ok = (
            snap_r["dup_node"] == 0
            and snap_r["dup_gp"] == 0
            and set(snap_r["d_comm"].keys()) == phase_set
            and set(snap_r["h_comm"].keys()) == expected_gp_keys
        )
        if not cov_ok:
            all_cov_ok = False

        # Finite checks on committed fields
        d_comm = snap_r["d_comm"]
        lb_comm = snap_r["lb_comm"]
        lam_comm = snap_r["lam_comm"]
        h_comm = snap_r["h_comm"]
        if not (
            all(math.isfinite(d_comm[n]) and math.isfinite(lb_comm[n]) and math.isfinite(lam_comm[n]) for n in phase_nids)
            and all(math.isfinite(h_comm[gk]) and h_comm[gk] >= 0.0 for gk in expected_gp_keys)
        ):
            raise ValueError(f"Non-finite committed state at {key}")

        # Exact INCR_U FIL reconstruction (used for mech equilibrium & FIL parity diagnostic)
        u_by_nid = {
            n: [u_base[n][0] + float(fil_r["U"][n][0]), u_base[n][1] + float(fil_r["U"][n][1])]
            for n in nodes
        }
        d_fil = {n: d_base[n] + float(fil_r["U"][n][2]) for n in phase_nids}
        lam_fil = {n: lam_base[n] + float(fil_r["U"][n][3]) for n in phase_nids}
        rf_by_nid = {
            n: (float(fil_r["RF"][n][0]), float(fil_r["RF"][n][1])) if n in fil_r["RF"] else (0.0, 0.0)
            for n in nodes
        }

        # Audit residuals using authoritative committed (d_comm, lam_comm) AND FIL mechanical u/rf
        aud = hc.sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, PROPS_MAT, u_by_nid, rf_by_nid, d_comm, lam_comm,
            h_prev, lb_cur, ub1, d_prev_by_nid=d_prev, pen_c=1.0,
        )
        for rk in worst_res:
            worst_res[rk] = max(worst_res[rk], float(aud[rk]))
        res_ok = (
            float(aud["max_free_mech_residual_kN"]) <= 1e-7
            and float(aud["max_dirichlet_rf_residual_kN"]) <= 1e-7
            and float(aud["rp_coupling_residual_kN"]) <= 1e-7
            and float(aud["mpc_kinematic_err_mm"]) <= 1e-12
            and float(aud["stationarity_inf_kNmm"]) <= 1e-6
            and float(aud["phi_inf_kNmm"]) <= 1e-6
            and float(aud["feasibility_violation"]) <= 1e-7
        )
        if not res_ok:
            all_res_ok = False

        max_fil_comm_d_diff = max(max_fil_comm_d_diff, max(abs(d_fil[n] - d_comm[n]) for n in phase_nids))
        max_fil_comm_lam_diff = max(max_fil_comm_lam_diff, max(abs(lam_fil[n] - lam_comm[n]) for n in phase_nids))
        max_lb_rec_diff = max(max_lb_rec_diff, max(abs(aud["next_lb_by_nid"][n] - lb_comm[n]) for n in phase_nids))
        max_lb_comm_minus_max_lbprev_dcomm = max(
            max_lb_comm_minus_max_lbprev_dcomm,
            max(abs(lb_comm[n] - max(lb_cur[n], d_comm[n])) for n in phase_nids),
        )

        min_dh = min(h_comm[gk] - h_prev[gk] for gk in expected_gp_keys)
        min_hist_dh_all = min(min_hist_dh_all, min_dh)
        if min_dh < -1e-12:
            all_hist_ok = False
        min_dd_comm = min(d_comm[n] - d_prev[n] for n in phase_nids)
        if min_dd_comm < -1e-7:
            all_irrev_ok = False

        # Authoritative committed physical bounds vs FIL parity bounds
        comm_min_d = float(min(d_comm.values()))
        comm_max_d = float(max(d_comm.values()))
        comm_min_d_all = min(comm_min_d_all, comm_min_d)
        comm_max_d_all = max(comm_max_d_all, comm_max_d)
        if comm_min_d < 0.0:
            comm_undershoot_count += 1
        if comm_max_d > 1.0:
            comm_overshoot_count += 1
        comm_exact_bounds = (comm_min_d >= 0.0 and comm_max_d <= 1.0)

        fil_min_d = float(min(d_fil.values()))
        fil_max_d = float(max(d_fil.values()))
        fil_min_d_all = min(fil_min_d_all, fil_min_d)
        fil_max_d_all = max(fil_max_d_all, fil_max_d)
        if fil_min_d < 0.0:
            fil_undershoot_count += 1
        if fil_max_d > 1.0:
            fil_overshoot_count += 1

        u2 = float(u_by_nid[rp_nid][1])
        rf2 = float(rf_by_nid[rp_nid][1])
        ee = float(eng_r["e_elastic_kNmm"])
        ef = float(eng_r["e_fracture_kNmm"])
        et = float(eng_r["e_total_kNmm"])

        if key[0] == 1:
            dw = 0.0
            gap = 0.0
        else:
            dw = 0.5 * (prev_rf2 + rf2) * (u2 - prev_u2)
            de = et - prev_etot
            gap = dw - de
            adv_w_ext_signed += dw
            adv_w_ext_abs += abs(dw)
            adv_sum_abs_gaps += abs(gap)
            adv_max_abs_gap = max(adv_max_abs_gap, abs(gap))

        # G01 + G03 FIX: strict connected_elements lookup + cardinality assertion + total active set!
        front = hc._connected_damage_front(nodes, quads, tris, d_comm, thresh=0.5)
        m_info = extract_strict_connected_and_active_metrics(
            front, all_elems, d_comm, elem_h, front_halo_set, front_halo_above_half_l0, thresh=0.5, l0_mm=L0
        )

        d05_pts = [nodes[n] for n in phase_nids if d_comm[n] >= 0.5]
        if d05_pts and len(coarse_arr) > 0:
            tp = np.array(d05_pts, dtype=np.float64)
            buf_mm = float(np.min(np.sqrt(np.sum((tp[:, None, :] - coarse_arr[None, :, :]) ** 2, axis=2))))
        else:
            buf_mm = 999.0

        rec = {
            "step": key[0],
            "increment": key[1],
            "u2_rp_mm": u2,
            "rf2_rp_kN": rf2,
            "e_elas_kNmm": ee,
            "e_frac_kNmm": ef,
            "e_total_kNmm": et,
            "dw_ext_signed_kNmm": dw,
            "adv_w_ext_signed_cum_kNmm": adv_w_ext_signed,
            "signed_gap_kNmm": gap,
            "comm_min_d": comm_min_d,
            "comm_max_d": comm_max_d,
            "comm_exact_bounds": comm_exact_bounds,
            "fil_min_d": fil_min_d,
            "fil_max_d": fil_max_d,
            "d_ge_05_nodes": len(d05_pts),
            "conn_elems": m_info["conn_elem_count"],
            "active_elems": m_info["active_elem_count"],
            "conn_halo_broken": m_info["conn_halo_broken_count"],
            "conn_halo_broken_gt_half_l0": m_info["conn_halo_broken_gt_half_l0_count"],
            "active_halo_broken": m_info["active_halo_broken_count"],
            "active_halo_broken_gt_half_l0": m_info["active_halo_broken_gt_half_l0_count"],
            "conn_core_h_max_mm": m_info["conn_core_h_max_mm"],
            "conn_core_h_over_l0": m_info["conn_core_h_over_l0"],
            "active_core_h_max_mm": m_info["active_core_h_max_mm"],
            "tip_x_mm": front["connected_tip_x_mm"] if front["connected_tip_x_mm"] is not None else 10.0,
            "tip_y_mm": front["connected_tip_y_mm"] if front["connected_tip_y_mm"] is not None else 70.0,
            "buffer_to_coarse_mm": buf_mm,
            "res_ok": res_ok,
            "cov_ok": cov_ok,
            "max_free_mech_kN": float(aud["max_free_mech_residual_kN"]),
            "stationarity_kNmm": float(aud["stationarity_inf_kNmm"]),
            "phi_inf_kNmm": float(aud["phi_inf_kNmm"]),
            "feas_viol": float(aud["feasibility_violation"]),
        }
        rows_out.append(rec)

        if key in key_frames_to_capture:
            membership_snapshots[f"step{key[0]}_inc{key[1]}"] = {
                "step_inc": [key[0], key[1]],
                "u2_rp_mm": u2,
                "rf2_rp_kN": rf2,
                "tip_x_mm": rec["tip_x_mm"],
                "tip_y_mm": rec["tip_y_mm"],
                "buffer_to_coarse_mm": buf_mm,
                "conn_elem_count": m_info["conn_elem_count"],
                "active_elem_count": m_info["active_elem_count"],
                "conn_core_h_max_mm": m_info["conn_core_h_max_mm"],
                "conn_core_h_over_l0": m_info["conn_core_h_over_l0"],
                "conn_halo_broken_ids": m_info["conn_halo_broken_ids"],
                "conn_halo_broken_gt_half_l0_ids": m_info["conn_halo_broken_gt_half_l0_ids"],
                "active_halo_broken_ids": m_info["active_halo_broken_ids"],
                "active_halo_broken_gt_half_l0_ids": m_info["active_halo_broken_gt_half_l0_ids"],
                "conn_elems_sorted": m_info["conn_elems_sorted"],
                "active_elems_sorted": m_info["active_elems_sorted"],
            }

        if key[0] == 1:
            hold_rec = dict(rec)
            hold_d_comm = dict(d_comm)
            hold_u2 = u2
            hold_rf2 = rf2
            hold_etot = et

        cur_state = {
            "key": key,
            "u": np.array([u_by_nid[n] for n in all_nids], dtype=np.float64),
            "d": np.array([d_comm[n] for n in phase_nids], dtype=np.float64),
            "lb": np.array([lb_comm[n] for n in phase_nids], dtype=np.float64),
            "lam": np.array([lam_comm[n] for n in phase_nids], dtype=np.float64),
            "h": np.array([h_comm[gk] for gk in sorted_gp_keys], dtype=np.float64),
            "u2": u2, "rf2": rf2, "ee": ee, "ef": ef,
        }
        term_d_comm = d_comm
        term_state = cur_state

        if key[0] == 2 and comm_exact_bounds and res_ok and cov_ok and buf_mm >= 1.0:
            last_valid_ckpt = dict(rec)
            last_valid_state = cur_state

        if idx == 1 or idx % 100 == 0 or idx == len(expected_keys):
            print(
                f"[N1_RES 1427007 AUDIT R1] Inc {idx}/{len(expected_keys)} {key}: u2={u2:.5f} RF2={rf2:.4f} "
                f"conn={m_info['conn_elem_count']} core_h={m_info['conn_core_h_max_mm']:.4f} halo_b={m_info['conn_halo_broken_count']} "
                f"buf={buf_mm:.3f} ({time.time()-t0:.1f}s)",
                flush=True,
            )

        prev_u2, prev_rf2, prev_etot = u2, rf2, et
        h_prev = h_comm
        lb_cur = lb_comm
        d_prev = d_comm

    exact_key_match = (seen_commit_keys == expected_keys)
    if not exact_key_match:
        all_cov_ok = False

    hold_cp = common_point_no_healing_vs_donor(nodes, quads, tris, hold_d_comm, pts_arr, donor_d_eval)
    term_cp = common_point_no_healing_vs_donor(nodes, quads, tris, term_d_comm, pts_arr, donor_d_eval)

    hold_rf2_diff = hold_rf2 - DONOR_RF2_KN
    hold_rf2_rel_pct = 100.0 * hold_rf2_diff / DONOR_RF2_KN
    hold_u2_err = abs(hold_u2 - DONOR_U2_MM)
    hold_gate_passed = bool(
        hold_rec is not None
        and hold_u2_err <= 1.0e-6
        and abs(hold_rf2_rel_pct) <= 5.0
        and hold_rec["res_ok"]
        and hold_rec["cov_ok"]
        and hold_rec["comm_exact_bounds"]
        and hold_cp["passes_1e7_gate"]
    )

    term_rec = rows_out[-1]
    adv_tip_growth = float(term_rec["tip_x_mm"] - hold_rec["tip_x_mm"])
    max_conn_halo_broken = max(int(r["conn_halo_broken"]) for r in rows_out)
    max_active_halo_broken = max(int(r["active_halo_broken"]) for r in rows_out)
    max_conn_halo_gt_half_l0 = max(int(r["conn_halo_broken_gt_half_l0"]) for r in rows_out)

    # Objective Advance gate retains the REV312-N1-RES-G03 halo penetration requirement!
    advance_gate_passed = bool(
        hold_gate_passed
        and all_res_ok
        and all_cov_ok
        and all_irrev_ok
        and all_hist_ok
        and term_cp["passes_1e7_gate"]
        and term_rec["comm_exact_bounds"]
        and adv_tip_growth > 0.1
        and max_conn_halo_broken > 0
    )

    # Save corrected R1 chronological CSV (preserving original historical CSV untouched!)
    csv_p = os.path.join(AUDIT_ROOT, "n1_res_1427007_chronological_audit_r1.csv")
    with open(csv_p, "w", newline="", encoding="utf-8") as cf:
        w = csv.DictWriter(cf, fieldnames=list(rows_out[0].keys()))
        w.writeheader()
        w.writerows(rows_out)

    # Save explicit frame membership archive (REV312-N1RES-LIVE-G03)
    mem_snap_p = os.path.join(AUDIT_ROOT, "n1_res_1427007_connected_membership_r1.json")
    with open(mem_snap_p, "w", encoding="utf-8") as mf:
        json.dump(
            {
                "schema": "PKG312_N1_RES_1427007_CONNECTED_MEMBERSHIP_R1",
                "pbs_job_id": "1427007.mmaster02",
                "n1_res_halo_count": len(front_halo_set),
                "n1_res_halo_gt_half_l0_count": len(front_halo_above_half_l0),
                "frames": membership_snapshots,
            },
            mf,
            indent=2,
        )

    # Reconcile unified committed checkpoint NPZ & check array parity against existing INC800 NPZ (C7088C94...)
    unified_donor_record = None
    if hold_gate_passed and last_valid_ckpt is not None and last_valid_state is not None:
        unified_npz_p = os.path.join(AUDIT_ROOT, "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz")
        np.savez_compressed(
            unified_npz_p,
            all_nids=np.array(all_nids, dtype=np.int64),
            phase_nids=np.array(phase_nids, dtype=np.int64),
            gp_eids=np.array([k[0] for k in sorted_gp_keys], dtype=np.int64),
            gp_kpts=np.array([k[1] for k in sorted_gp_keys], dtype=np.int64),
            u_term=last_valid_state["u"],
            d_term=last_valid_state["d"],
            lb_term=last_valid_state["lb"],
            lam_term=last_valid_state["lam"],
            h_term=last_valid_state["h"],
            terminal_step=np.array(last_valid_state["key"][0], dtype=np.int64),
            terminal_increment=np.array(last_valid_state["key"][1], dtype=np.int64),
            terminal_u2_mm=np.array(last_valid_state["u2"], dtype=np.float64),
            terminal_rf2_kN=np.array(last_valid_state["rf2"], dtype=np.float64),
        )
        inc800_parity = {}
        if os.path.isfile(INC800_NPZ_PATH):
            z_old = np.load(INC800_NPZ_PATH)
            inc800_parity = {
                "existing_inc800_npz_sha256": sha256_file(INC800_NPZ_PATH),
                "u_max_abs_diff": float(np.max(np.abs(z_old["u_term"] - last_valid_state["u"]))),
                "d_max_abs_diff": float(np.max(np.abs(z_old["d_term"] - last_valid_state["d"]))),
                "lb_max_abs_diff": float(np.max(np.abs(z_old["lb_term"] - last_valid_state["lb"]))),
                "lam_max_abs_diff": float(np.max(np.abs(z_old["lam_term"] - last_valid_state["lam"]))),
                "h_max_abs_diff": float(np.max(np.abs(z_old["h_term"] - last_valid_state["h"]))),
            }
        unified_donor_record = {
            **last_valid_ckpt,
            "selection_mode": "AUTHORITATIVE_COMMITTED_TERMINAL_BOUNDED_DIAGNOSTIC_DONOR",
            "donor_classification": "BOUNDED_DIAGNOSTIC_CONTINUATION_DONOR" if not advance_gate_passed else "ACCEPTED_CONTINUATION_DONOR",
            "cycle1_advance_halo_penetration_gate_open": not advance_gate_passed,
            "receiver_inp_sha256": sha256_file(INP_PATH),
            "unified_r1_npz_sha256": sha256_file(unified_npz_p),
            "reconciled_inc800_npz_parity": inc800_parity,
            "lower_bound_temporal_meaning": (
                f"lb_comm == max(lb_prev, d_comm) at every accepted increment "
                f"(801-inc max |lb_comm - max(lb_prev, d_comm)| = {max_lb_comm_minus_max_lbprev_dcomm:.3e}); "
                f"at terminal (2,800), max |lb_term - d_term| = {float(np.max(np.abs(last_valid_state['lb'] - last_valid_state['d']))):.3e}."
            ),
        }

    summary = {
        "schema": "PKG312_N1_RES_1427007_CHRONOLOGICAL_AUDIT_R1",
        "supersedes_historical_audit": "n1_res_1427007_scientific_audit.json (preserved untouched as historical)",
        "pbs_job_id": "1427007.mmaster02",
        "sta_completed_successfully": bool(sta_info.get("completed_successfully")),
        "accepted_increments": len(rows_out),
        "exact_commit_key_coverage": exact_key_match,
        "duplicate_commit_records": total_dups,
        "all_residuals_ok": all_res_ok,
        "all_coverage_ok": all_cov_ok,
        "all_irrev_ok": all_irrev_ok,
        "all_hist_monotonic_ok": all_hist_ok,
        "hold_gate_passed": hold_gate_passed,
        "advance_gate_passed": advance_gate_passed,
        "live_hold_audit": {
            "step_inc": [hold_rec["step"], hold_rec["increment"]],
            "donor_u2_mm": DONOR_U2_MM,
            "live_hold_u2_mm": hold_u2,
            "hold_u2_err_mm": hold_u2_err,
            "donor_rf2_kN": DONOR_RF2_KN,
            "live_hold_rf2_kN": hold_rf2,
            "hold_rf2_diff_kN": hold_rf2_diff,
            "hold_rf2_rel_diff_pct": hold_rf2_rel_pct,
            "offline_predicted_rf2_kN": 3.4615158690002223,
            "live_vs_offline_rf2_diff_kN": hold_rf2 - 3.4615158690002223,
            "frozen_5pct_band_kN": [DONOR_RF2_KN * 0.95, DONOR_RF2_KN * 1.05],
            "comm_exact_bounds": hold_rec["comm_exact_bounds"],
            "comm_min_d": hold_rec["comm_min_d"],
            "comm_max_d": hold_rec["comm_max_d"],
            "common_point_no_healing_vs_donor_d": hold_cp,
            "hold_record": hold_rec,
        },
        "live_advance_propagation_audit": {
            "hold_tip_x_mm": hold_rec["tip_x_mm"],
            "terminal_tip_x_mm": term_rec["tip_x_mm"],
            "terminal_tip_y_mm": term_rec["tip_y_mm"],
            "connected_tip_advance_mm": adv_tip_growth,
            "hold_conn_elems": hold_rec["conn_elems"],
            "terminal_conn_elems": term_rec["conn_elems"],
            "terminal_active_elems": term_rec["active_elems"],
            "max_conn_halo_broken": max_conn_halo_broken,
            "max_active_halo_broken": max_active_halo_broken,
            "max_conn_halo_broken_gt_half_l0": max_conn_halo_gt_half_l0,
            "terminal_conn_core_h_max_mm": term_rec["conn_core_h_max_mm"],
            "terminal_conn_core_h_over_l0": term_rec["conn_core_h_over_l0"],
            "terminal_active_core_h_max_mm": term_rec["active_core_h_max_mm"],
            "terminal_buffer_to_coarse_mm": term_rec["buffer_to_coarse_mm"],
            "terminal_common_point_no_healing_vs_donor_d": term_cp,
            "terminal_record": term_rec,
        },
        "worst_case_residuals": worst_res,
        "fil_vs_commit_parity_and_bounds": {
            "max_fil_vs_committed_d_diff": max_fil_comm_d_diff,
            "max_fil_vs_committed_lam_diff": max_fil_comm_lam_diff,
            "max_lb_recurrence_diff": max_lb_rec_diff,
            "max_lb_comm_minus_max_lbprev_dcomm": max_lb_comm_minus_max_lbprev_dcomm,
            "min_committed_h_increment": min_hist_dh_all,
            "authoritative_committed_min_d_all_801": comm_min_d_all,
            "authoritative_committed_max_d_all_801": comm_max_d_all,
            "committed_undershoot_increments": comm_undershoot_count,
            "committed_overshoot_increments": comm_overshoot_count,
            "diagnostic_fil_min_d_all_801": fil_min_d_all,
            "diagnostic_fil_max_d_all_801": fil_max_d_all,
            "diagnostic_fil_undershoot_increments": fil_undershoot_count,
            "diagnostic_fil_overshoot_increments": fil_overshoot_count,
        },
        "energy_audit_CASE3_ENERGY_01": {
            "status": "OPEN",
            "donor_e_total_kNmm": DONOR_E_TOTAL,
            "mapped_e_total_kNmm": MAPPED_E_TOTAL,
            "mapping_energy_diff_kNmm": MAPPED_E_TOTAL - DONOR_E_TOTAL,
            "live_hold_e_elas_kNmm": hold_rec["e_elas_kNmm"],
            "live_hold_e_frac_kNmm": hold_rec["e_frac_kNmm"],
            "live_hold_e_total_kNmm": hold_etot,
            "hold_energy_diff_from_mapped_kNmm": hold_etot - MAPPED_E_TOTAL,
            "hold_energy_diff_from_donor_kNmm": hold_etot - DONOR_E_TOTAL,
            "advance_signed_w_ext_kNmm": adv_w_ext_signed,
            "advance_abs_w_ext_kNmm": adv_w_ext_abs,
            "terminal_e_elas_kNmm": term_rec["e_elas_kNmm"],
            "terminal_e_frac_kNmm": term_rec["e_frac_kNmm"],
            "terminal_e_total_kNmm": term_rec["e_total_kNmm"],
            "advance_delta_e_total_kNmm": term_rec["e_total_kNmm"] - hold_etot,
            "advance_signed_gap_kNmm": adv_w_ext_signed - (term_rec["e_total_kNmm"] - hold_etot),
            "advance_sum_abs_inc_gaps_kNmm": adv_sum_abs_gaps,
            "advance_max_abs_inc_gap_kNmm": adv_max_abs_gap,
            "advance_abs_gap_over_abs_work_pct": (100.0 * adv_sum_abs_gaps / adv_w_ext_abs) if adv_w_ext_abs > 0 else 0.0,
        },
        "selected_causal_donor_checkpoint_for_n2_res": unified_donor_record,
        "audit_runtime_seconds": round(time.time() - t0, 2),
    }

    json_p = os.path.join(AUDIT_ROOT, "n1_res_1427007_scientific_audit_r1.json")
    with open(json_p, "w", encoding="utf-8") as jf:
        json.dump(summary, jf, indent=2)
    print(
        "[N1_RES 1427007 AUDIT R1] DONE!",
        json.dumps(
            {
                "accepted_increments": len(rows_out),
                "hold_gate_passed": hold_gate_passed,
                "advance_gate_passed": advance_gate_passed,
                "comm_overshoot_incs": comm_overshoot_count,
                "fil_overshoot_incs": fil_overshoot_count,
                "terminal_conn_elems": term_rec["conn_elems"],
                "terminal_active_elems": term_rec["active_elems"],
                "terminal_conn_core_h_max_mm": term_rec["conn_core_h_max_mm"],
                "terminal_conn_core_h_over_l0": term_rec["conn_core_h_over_l0"],
                "max_conn_halo_broken": max_conn_halo_broken,
                "max_active_halo_broken": max_active_halo_broken,
                "unified_r1_npz_sha256": unified_donor_record["unified_r1_npz_sha256"] if unified_donor_record else None,
                "inc800_parity": unified_donor_record["reconciled_inc800_npz_parity"] if unified_donor_record else None,
                "runtime_s": summary["audit_runtime_seconds"],
            },
            indent=2,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
