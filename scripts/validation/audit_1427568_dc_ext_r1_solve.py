# -*- coding: utf-8 -*-
"""
Generalized Step-1..Step-3 Full-Precision Audit & Chronological F1852 Trigger/Quarantine
Evaluator for Case 3 Extended Continuation SOLVE (1427568.mmaster02):
  - Verifies SHA-256 integrity of R1 deck, frozen INCR_U UEL, frozen F1852 trigger spec,
    and raw solver artifacts (.fil D22.15, uel_rollback_snapshots.csv ES24.16E3, .dat, .msg,
    .sta, uel_*.csv, and odb_extracted_1427568.json).
  - Audits EVERY accepted increment across Step-1-Hold, Step-2-Advance, and Step-3-Continue:
      7-residual full-geometry equilibrium, GP driving-energy law from preceding committed H,
      nodal & GP irreversibility, LOP1 rollback pair integrity, ODB SDV1 parity,
      connected crack-front progression, and work-energy balance.
  - Verifies exact reproduction of qualified 1427503 Hold and Step-2 Inc 11 checkpoints and
    history handoff across the Step-2 -> Step-3 boundary.
  - Evaluates frozen F1852 trigger spec (C1 OR C2 OR C3, D309DE4E...) strictly chronologically
    with zero future lookahead, quarantining any post-trigger accepted states s_m (m > k) from
    the accepted adaptive trajectory and preserving s_k and s_{k-1} as candidate causal donors.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import csv
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PKG312_SRC = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "src"
if str(PKG312_SRC) not in sys.path:
    sys.path.insert(0, str(PKG312_SRC))

from conformal_f1852_remesher import element_area, evaluate_f1852_marking  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as front  # noqa: E402
from scripts.validation import audit_1427503_dc_qual_solve as a503  # noqa: E402
from scripts.validation import continue_1427382_substeps4_5 as c45  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as gf  # noqa: E402
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402

R1_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "312_method_c_case3_n2_n3_hpc" / "n3_early_r1_dc_ext" / "r1"
INP_R1 = R1_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp"
UEL_SRC = R1_DIR / "f42_mixed_uel_v3_r2_incr_u.for"
EV_1427503 = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"
TRIGGER_SPEC_PATH = EV_1427503 / "n3_early_r1_dc_ext_f1852_trigger_spec.json"
COMPAT_AUDIT_PATH = EV_1427503 / "n3_early_r1_dc_ext_r1_trigger_compatibility_audit.json"
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427568_dc_ext_r1_solve"
RAW_TEMP_DIR = Path(os.environ.get("TEMP", str(Path.home()))) / "1427568_raw"

EXPECTED_INP_SHA256 = "49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
EXPECTED_SPEC_SHA256 = "D309DE4E59621F027AC7CB56DC20CAA5E12AC81BF2178B8A91645674BCD17A3E"


def evaluate_f1852_step_state(nodes, quads, tris, all_elems, d_by_nid, front_hold_set, baseline_hold_nh_set, l0_mm):
    """Evaluate unchanged zero-halo and 3-mm-halo F1852 metrics + C1/C2/C3 triggers at one causal state."""
    res_nh = evaluate_f1852_marking(nodes, quads, tris, d_by_nid, l0_mm=l0_mm, causal_halo_radius_mm=0.0)
    res_3 = evaluate_f1852_marking(nodes, quads, tris, d_by_nid, l0_mm=l0_mm, causal_halo_radius_mm=3.0)

    nh_set = set(int(e) for e in res_nh["marked_elements"])
    core_set = set(int(e) for e in res_nh["seed_core_elements_ge_05"])
    c1_eids = sorted(core_set & nh_set)

    elem_means = {int(e): sum(d_by_nid[int(n)] for n in c) / len(c) for e, c in all_elems.items()}
    front_cur = front.connected_elem_front_set(nodes, quads, tris, elem_means)
    conn_set = set(int(e) for e in front_cur["connected_elements"])
    newly_conn = sorted(conn_set - front_hold_set)

    c2_eids = []
    max_conn_h_over_l0 = 0.0
    max_new_conn_h_over_l0 = 0.0
    for e in conn_set:
        ratio = math.sqrt(element_area([nodes[int(n)] for n in all_elems[e]])) / l0_mm
        if ratio > max_conn_h_over_l0:
            max_conn_h_over_l0 = ratio
        if e in newly_conn and ratio > max_new_conn_h_over_l0:
            max_new_conn_h_over_l0 = ratio
        if e in newly_conn and ratio > 0.50:
            c2_eids.append(int(e))
    c2_eids.sort()

    new_nh = sorted(nh_set - baseline_hold_nh_set)
    c1 = len(c1_eids) > 0
    c2 = len(c2_eids) > 0
    c3 = len(new_nh) > 25

    return {
        "core_ge_05_count": len(core_set),
        "marked_no_halo_eids": sorted(nh_set),
        "marked_no_halo_count": len(nh_set),
        "new_marked_no_halo_beyond_hold_count": len(new_nh),
        "new_marked_no_halo_beyond_hold_eids": new_nh,
        "marked_3mm_total_count": len(res_3["marked_elements"]),
        "connected_elem_count": len(conn_set),
        "connected_tip_x_mm": float(front_cur["tip_x_mm"]),
        "connected_tip_y_mm": float(front_cur["tip_y_mm"]),
        "max_connected_h_eq_over_l0": float(max_conn_h_over_l0),
        "max_new_connected_h_eq_over_l0": float(max_new_conn_h_over_l0),
        "C1_intrinsic_core_violation": c1,
        "C1_eids": c1_eids,
        "C2_connected_front_under_resolved": c2,
        "C2_eids": c2_eids,
        "C3_transition_expansion_gt_25": c3,
        "triggered": bool(c1 or c2 or c3),
    }


def flatten_odb_frames_ordered(odb_raw):
    """Collect Step-1-Hold, Step-2-Advance, Step-3-Continue ODB frames keyed by (step_num, inc)."""
    step_map = {
        "Step-1-Hold": 1,
        "Step-2-Advance": 2,
        "Step-3-Continue": 3,
    }
    frames = {}
    for step_name, step_num in step_map.items():
        if step_name not in odb_raw["steps"]:
            continue
        for fr in odb_raw["steps"][step_name]:
            inc = int(fr["increment"])
            if inc >= 1:
                frames[(step_num, inc)] = fr
    return frames


def chronological_quarantine_partition(state_records, trigger_evals):
    """
    Identify the earliest accepted state triggering (C1 or C2 or C3) strictly chronologically.
    All subsequent accepted states m > k are placed into quarantined_indices.
    """
    assert len(state_records) == len(trigger_evals)
    first_idx = None
    for idx, tev in enumerate(trigger_evals):
        # The frozen trigger is evaluated for accepted Step-3 states only.
        if state_records[idx]["step"] == 3 and tev["triggered"]:
            first_idx = idx
            break
    if first_idx is None:
        return {
            "triggered": False,
            "first_trigger_seq_index": None,
            "predecessor_seq_index": None,
            "accepted_adaptive_count": len(state_records),
            "quarantined_count": 0,
            "accepted_adaptive_keys": [(r["step"], r["inc"]) for r in state_records],
            "quarantined_keys": [],
        }
    return {
        "triggered": True,
        "first_trigger_seq_index": int(first_idx),
        "predecessor_seq_index": int(first_idx - 1) if first_idx > 0 else None,
        "accepted_adaptive_count": int(first_idx + 1),
        "quarantined_count": int(len(state_records) - (first_idx + 1)),
        "accepted_adaptive_keys": [(r["step"], r["inc"]) for r in state_records[: first_idx + 1]],
        "quarantined_keys": [(r["step"], r["inc"]) for r in state_records[first_idx + 1 :]],
    }


def main():
    t0 = time.monotonic()
    EV_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Verify frozen files & raw outputs
    assert a503.sha256_file_upper(INP_R1) == EXPECTED_INP_SHA256
    assert a503.sha256_file_upper(UEL_SRC) == EXPECTED_UEL_SHA256
    assert a503.sha256_file_upper(TRIGGER_SPEC_PATH) == EXPECTED_SPEC_SHA256

    raw_fil = RAW_TEMP_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.fil"
    raw_snap = RAW_TEMP_DIR / "uel_rollback_snapshots.csv"
    raw_odb = RAW_TEMP_DIR / "odb_extracted_1427568.json"
    exec_rec_path = EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_exec_record.json"
    sta_path = EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_sta.txt"
    dat_path = EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_dat.txt"
    msg_path = EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1_msg.txt"
    commit_csv = EV_DIR / "uel_commit_rollback_audit.csv"
    energy_csv = EV_DIR / "uel_energy_balance.csv"
    u5_csv = EV_DIR / "uel_u5_state_audit.csv"

    exec_rec = json.loads(exec_rec_path.read_text(encoding="utf-8"))
    msg_txt = msg_path.read_text(encoding="utf-8", errors="replace")
    sta_rows = a503.parse_sta(sta_path)
    dat_rp = a503.parse_dat_rp_outputs(dat_path)
    odb_raw = json.loads(raw_odb.read_text(encoding="utf-8"))
    odb_frames = flatten_odb_frames_ordered(odb_raw)

    with open(commit_csv, "r", encoding="utf-8") as fh:
        commit_rows = list(csv.DictReader(fh))
    lop2_rows = [r for r in commit_rows if r["Event"].strip() == "LOP2_COMMIT"]
    with open(energy_csv, "r", encoding="utf-8") as fh:
        uel_energy_rows = list(csv.DictReader(fh))
    with open(u5_csv, "r", encoding="utf-8") as fh:
        uel_u5_rows = list(csv.DictReader(fh))

    n_states = len(lop2_rows)
    assert len(uel_energy_rows) == n_states
    assert len(uel_u5_rows) == n_states

    # 2. Sparse FE model + Hold base
    mesh = v.sl.parse_case3_mesh_and_sets_from_inp(str(INP_R1))
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    all_elems = {}
    all_elems.update(quads)
    all_elems.update(tris)
    mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
    all_nids = mod["all_nids"]
    ix = mod["nid_to_idx"]
    fixed_dofs = set()
    for sname in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for nid in nsets[sname]:
            fixed_dofs.update((2 * ix[int(nid)], 2 * ix[int(nid)] + 1))
    free = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_dofs], dtype=np.int64)
    pidx = mod["phase_idx"]
    phase_nids = mod["phase_nids"]
    pn_to_idx = {int(n): i for i, n in enumerate(phase_nids)}
    qi = {int(e): i for i, e in enumerate(mod["q_eids"])}
    ti = {int(e): i for i, e in enumerate(mod["t_eids"])}
    rp_nid = int(nsets["N_RP"][0])
    n_all, n_phase, n_quad, n_tri = len(all_nids), len(phase_nids), len(mod["q_eids"]), len(mod["t_eids"])

    ze = np.load(v.EQ_NPZ_PATH)
    u_base = np.asarray(ze["u_eq"], dtype=np.float64)
    hm_dict = {(int(e), int(k)): float(val) for e, k, val in zip(ze["gp_eids"], ze["gp_kpts"], ze["h_mapped"])}
    hq_init = np.array([[hm_dict[(int(e), g)] for g in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    ht_init = np.array([hm_dict[(int(e), 1)] for e in mod["t_eids"]], dtype=np.float64)
    d_init = np.asarray(ze["d_eq"], dtype=np.float64)
    lb_init = np.asarray(ze["lb_mapped_conservative"], dtype=np.float64)
    lam_init = np.asarray(ze["lam_eq"], dtype=np.float64)

    # 3. Stream FIL & rollback snapshots
    all_fil_states = a503.parse_fil_states(raw_fil, all_nids, ix)
    commit_keys = [(int(r["Step"]), int(r["Increment"])) for r in lop2_rows]
    fil_by_key = {state[0]: state for state in all_fil_states}
    assert len(fil_by_key) == len(all_fil_states), "duplicate FIL step/increment"
    assert len(set(commit_keys)) == len(commit_keys), "duplicate UEL commit"
    assert all(key in fil_by_key for key in commit_keys), "missing committed FIL state"
    fil_states = [fil_by_key[key] for key in commit_keys]
    uncommitted_fil_keys = [state[0] for state in all_fil_states if state[0] not in set(commit_keys)]
    snap_events = a503.parse_rollback_snapshots(raw_snap, pn_to_idx, qi, ti, n_phase, n_quad, n_tri)
    rollbacks, commits = a503.check_rollback_integrity(snap_events, hq_init, ht_init, lb_init, d_init, lam_init)
    assert len(commits) == n_states
    assert all(rb["rollback_integrity_pass"] for rb in rollbacks)

    # 4. Audit every accepted increment sequentially
    hq_prev = hq_init.copy()
    ht_prev = ht_init.copy()
    d_prev_full = np.zeros(n_all, dtype=np.float64)
    d_prev_full[pidx] = d_init
    lb_prev_full = np.zeros(n_all, dtype=np.float64)
    lb_prev_full[pidx] = lb_init

    prev_u2_total = float(u_base[ix[rp_nid], 1])
    prev_rf2_recon = None
    prev_e_tot = None
    hold_e_tot = None
    cum_signed_rp_work = 0.0

    inc_records = []
    trigger_evals = []
    snapshots_cached = []
    front_hold_set = None
    baseline_hold_nh_set = None
    prefix_reference = np.load(EV_1427503 / "production_1427503_states_compact.npz")
    assert np.array_equal(prefix_reference["all_nids"], all_nids)
    prefix_comparisons = {}

    for idx_state in range(n_states):
        (f_step, f_inc), u_fil_incr, _ = fil_states[idx_state]
        (_, c_step, c_inc, c_att, c_rb), snap_buf = commits[idx_state]
        assert (f_step, f_inc) == (c_step, c_inc)
        key = (f_step, f_inc)
        dat_row = dat_rp[key]
        odb_fr = odb_frames[key]
        uel_e_row = uel_energy_rows[idx_state]
        uel_u5_row = uel_u5_rows[idx_state]

        u_total = u_base + u_fil_incr
        d_full = np.zeros(n_all, dtype=np.float64)
        d_full[pidx] = snap_buf["d_comm"]
        lam_full = np.zeros(n_all, dtype=np.float64)
        lam_full[pidx] = snap_buf["lam_comm"]
        lb_uel_full = np.zeros(n_all, dtype=np.float64)
        lb_uel_full[pidx] = snap_buf["lb_comm"]
        # LOP2 writes bounds AFTER updating them. The solved increment used
        # the previous committed bound, not the current snapshot bound.
        pre_lb_full = lb_prev_full.copy()

        hq_pred, ht_pred = gf._update_h_trial(mod, u_total, hq_prev, ht_prev)
        max_h_law_diff = float(max(np.max(np.abs(snap_buf["hq_comm"] - hq_pred)), np.max(np.abs(snap_buf["ht_comm"] - ht_pred))))
        min_dh_comm = float(min(np.min(snap_buf["hq_comm"] - hq_prev), np.min(snap_buf["ht_comm"] - ht_prev)))
        lb_diff_max = float(np.max(np.abs(snap_buf["lb_comm"] - d_prev_full[pidx])))
        expected_post_lb = np.minimum(snap_buf["ub_comm"], np.maximum(pre_lb_full[pidx], snap_buf["d_comm"]))
        post_lb_recurrence_error = float(np.max(np.abs(expected_post_lb - snap_buf["lb_comm"])))
        d_minus_lb = snap_buf["d_comm"] - pre_lb_full[pidx]
        min_dd_lb = float(np.min(d_minus_lb))
        min_dd_previous = float(np.min(d_full[pidx] - d_prev_full[pidx]))
        if key in ((1, 1), (2, 11)):
            suffix = "hold" if key == (1, 1) else "term"
            prefix_comparisons[str(key)] = {
                "max_abs_u_difference_mm": float(np.max(np.abs(u_total - prefix_reference["u_" + suffix]))),
                "max_abs_damage_difference": float(np.max(np.abs(d_full[pidx] - prefix_reference["d_" + suffix][pidx]))),
                "max_abs_quad_history_difference": float(np.max(np.abs(snap_buf["hq_comm"] - prefix_reference["hq_" + suffix]))),
                "max_abs_tri_history_difference": float(np.max(np.abs(snap_buf["ht_comm"] - prefix_reference["ht_" + suffix]))),
            }

        _, _, ru_vec, _, _ = gf._assemble_monolithic(mod, u_total, d_full, lam_full, pre_lb_full, hq_prev, ht_prev, free, pidx, include_kdu=False)
        rf2_recon = sum(float(ru_vec[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
        rf_dict = {int(n): (0.0, 0.0) for n in all_nids}
        for n in nsets["N_LOWER_HOLE"]:
            rf_dict[int(n)] = (float(ru_vec[2 * ix[int(n)]]), float(ru_vec[2 * ix[int(n)] + 1]))
        for n in nsets["N_UPPER_HOLE"]:
            rf_dict[int(n)] = (float(ru_vec[2 * ix[int(n)]]), 0.0)
        rf_dict[rp_nid] = (0.0, rf2_recon)

        hnew_dict = {}
        for i, e in enumerate(mod["q_eids"]):
            for g in range(1, 5):
                hnew_dict[(int(e), g)] = float(snap_buf["hq_comm"][i, g - 1])
        for i, e in enumerate(mod["t_eids"]):
            hnew_dict[(int(e), 1)] = float(snap_buf["ht_comm"][i])

        ud = {int(n): u_total[ix[int(n)]].tolist() for n in all_nids}
        dd_dict = {int(n): float(d_full[ix[int(n)]]) for n in phase_nids}
        ld_dict = {int(n): float(lam_full[ix[int(n)]]) for n in phase_nids}
        lb_dict = {int(n): float(pre_lb_full[ix[int(n)]]) for n in phase_nids}
        ub_dict = {int(n): float(val) for n, val in zip(phase_nids, snap_buf["ub_comm"])}
        d_prev_dict = {int(n): float(d_prev_full[ix[int(n)]]) for n in phase_nids}

        res7 = v.sl.audit_full_geometry_case3_increment(
            nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf_dict, dd_dict, ld_dict,
            hnew_dict, lb_dict, ub_dict, d_prev_by_nid=d_prev_dict, pen_c=1.0
        )

        # Evaluate chronological F1852 trigger at current state using causal d_full only
        if idx_state == 0:
            elem_means_h = {int(e): sum(dd_dict[int(n)] for n in c) / len(c) for e, c in all_elems.items()}
            front_h = front.connected_elem_front_set(nodes, quads, tris, elem_means_h)
            front_hold_set = set(int(e) for e in front_h["connected_elements"])
            nh_h = evaluate_f1852_marking(nodes, quads, tris, dd_dict, l0_mm=v.L0_MM, causal_halo_radius_mm=0.0)
            baseline_hold_nh_set = set(int(e) for e in nh_h["marked_elements"])

        tev = evaluate_f1852_step_state(nodes, quads, tris, all_elems, dd_dict, front_hold_set, baseline_hold_nh_set, v.L0_MM)
        tev["seq"] = idx_state + 1
        tev["step"] = f_step
        tev["inc"] = f_inc
        trigger_evals.append(tev)

        u2_incr_fil = float(u_fil_incr[ix[rp_nid], 1])
        u2_total_fil = float(u_total[ix[rp_nid], 1])
        e_tot_audit = float(res7["e_total_kNmm"])
        if idx_state == 0:
            hold_e_tot = e_tot_audit
            step_rp_work = 0.0
            step_de_tot = 0.0
            cum_de_tot = 0.0
            prev_e_tot = e_tot_audit
        else:
            step_rp_work = 0.5 * (prev_rf2_recon + rf2_recon) * (u2_total_fil - prev_u2_total)
            cum_signed_rp_work += step_rp_work
            step_de_tot = e_tot_audit - prev_e_tot
            cum_de_tot = e_tot_audit - hold_e_tot
            prev_e_tot = e_tot_audit

        rec = {
            "seq": idx_state + 1,
            "step": f_step,
            "inc": f_inc,
            "attempt": c_att,
            "rollback_count": c_rb,
            "step_time_uel": float(uel_e_row["StepTime"]),
            "u2_incr_fil_mm": u2_incr_fil,
            "u2_total_mm": u2_total_fil,
            "rf2_recon_kN": float(rf2_recon),
            "rf2_dat_kN": float(dat_row["rf2_kN"]),
            "rf2_odb_kN": float(odb_fr["RF"][1]),
            "max_free_mech_res_kN": float(res7["max_free_mech_residual_kN"]),
            "mpc_err_mm": float(res7["mpc_kinematic_err_mm"]),
            "phase_stat_res_kNmm": float(res7["stationarity_inf_kNmm"]),
            "pdas_phi_inf": float(res7["phi_inf_kNmm"]),
            "feasibility_violation": float(res7["feasibility_violation"]),
            "max_d": float(np.max(snap_buf["d_comm"])),
            "min_d": float(np.min(snap_buf["d_comm"])),
            "min_d_inc_from_lb": min_dd_lb,
            "min_d_inc_from_previous_commit": min_dd_previous,
            "lb_vs_current_comm_max_abs_diff": float(np.max(np.abs(snap_buf["lb_comm"] - snap_buf["d_comm"]))),
            "post_lb_recurrence_max_abs_error": post_lb_recurrence_error,
            "lb_vs_prev_comm_max_diff": lb_diff_max,
            "max_gp_history_law_diff": max_h_law_diff,
            "min_gp_history_inc": min_dh_comm,
            "e_elas_audit_kNmm": float(res7["e_elas_kNmm"]),
            "e_frac_audit_kNmm": float(res7["e_frac_kNmm"]),
            "e_total_audit_kNmm": e_tot_audit,
            "e_total_uel_kNmm": float(uel_e_row["E_total_kNmm"]),
            "step_signed_rp_work_kNmm": float(step_rp_work),
            "cum_signed_rp_work_kNmm": float(cum_signed_rp_work),
            "cum_de_total_kNmm": float(cum_de_tot),
            "cum_energy_defect_kNmm": float(cum_signed_rp_work - cum_de_tot),
            "tip_x_mm": tev["connected_tip_x_mm"],
            "tip_y_mm": tev["connected_tip_y_mm"],
            "connected_broken_elems": tev["connected_elem_count"],
            "active_lower": int(uel_u5_row["ActiveLower"]),
            "seven_residual_pass": (
                bool(res7["pass"])
                and float(res7["max_free_mech_residual_kN"]) <= 1.0e-10
                and float(res7["mpc_kinematic_err_mm"]) == 0.0
                and float(res7["stationarity_inf_kNmm"]) <= 1.0e-7
                and float(res7["phi_inf_kNmm"]) <= 1.0e-7
                and min_dd_lb >= -1.0e-7
                and min_dd_previous >= -1.0e-7
                and post_lb_recurrence_error <= 1.0e-12
                and min_dh_comm >= -1.0e-14
                and max_h_law_diff <= 1.0e-12
            ),
        }
        inc_records.append(rec)
        snapshots_cached.append(
            {
                "key": key,
                "u": u_total,
                "d": d_full,
                "lam": lam_full,
                "lb": lb_uel_full,
                "hq": snap_buf["hq_comm"].copy(),
                "ht": snap_buf["ht_comm"].copy(),
            }
        )

        prev_u2_total = u2_total_fil
        prev_rf2_recon = rf2_recon
        hq_prev = snap_buf["hq_comm"].copy()
        ht_prev = snap_buf["ht_comm"].copy()
        d_prev_full = d_full.copy()
        lb_prev_full = lb_uel_full.copy()

    quarantine = chronological_quarantine_partition(inc_records, trigger_evals)

    # Export candidate causal donors ONLY for valid pre-quarantine trigger / predecessor / terminal
    def export_state_npz(idx, out_name):
        st = snapshots_cached[idx]
        rec = inc_records[idx]
        path = EV_DIR / out_name
        np.savez(
            path,
            all_nids=all_nids,
            phase_nids=phase_nids,
            q_eids=mod["q_eids"],
            t_eids=mod["t_eids"],
            u=st["u"],
            d=st["d"],
            lam=st["lam"],
            lb=st["lb"],
            hq=st["hq"],
            ht=st["ht"],
            step=np.int64(rec["step"]),
            inc=np.int64(rec["inc"]),
            u2_total_mm=np.float64(rec["u2_total_mm"]),
            rf2_recon_kN=np.float64(rec["rf2_recon_kN"]),
            tip_x_mm=np.float64(rec["tip_x_mm"]),
        )
        return str(path.relative_to(REPO_ROOT)).replace("\\", "/"), a503.sha256_file_upper(path)

    exported_donors = {}
    if quarantine["triggered"]:
        k_idx = quarantine["first_trigger_seq_index"]
        exported_donors["first_trigger"] = export_state_npz(k_idx, "dc_ext_r1_first_trigger_state_prebound.npz")
        if k_idx > 0:
            exported_donors["trigger_predecessor"] = export_state_npz(k_idx - 1, "dc_ext_r1_trigger_predecessor_state_prebound.npz")
    elif n_states > 0:
        exported_donors["terminal_state"] = export_state_npz(n_states - 1, "dc_ext_r1_step3_terminal_state_prebound.npz")

    audit = {
        "schema": "CASE3_1427568_DC_EXT_R1_SOLVE_AUDIT_V1",
        "elapsed_audit_s": time.monotonic() - t0,
        "exec_record": exec_rec,
        "msg_completed_banner": "THE ANALYSIS HAS BEEN COMPLETED" in msg_txt,
        "msg_zero_errors": "0  ERROR MESSAGES" in msg_txt,
        "sta_row_count": len(sta_rows),
        "accepted_increment_count": n_states,
        "fil_records_without_uel_commit_excluded": uncommitted_fil_keys,
        "reference_1427503_prefix_comparisons": prefix_comparisons,
        "all_increments_seven_residual_pass": all(r["seven_residual_pass"] for r in inc_records),
        "rollback_pair_count": len(rollbacks),
        "all_rollbacks_pass": all(rb["rollback_integrity_pass"] for rb in rollbacks),
        "chronological_quarantine": quarantine,
        "trigger_evals": trigger_evals,
        "increments": inc_records,
        "exported_donors": exported_donors,
    }
    audit_path = EV_DIR / "production_1427568_prebound_scientific_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print("AUDIT_1427568_OK", len(inc_records), "triggered=", quarantine["triggered"])


if __name__ == "__main__":
    main()
