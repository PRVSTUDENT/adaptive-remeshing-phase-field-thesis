# -*- coding: utf-8 -*-
"""
Bounded sequential offline continuation for Case 3 (1427382) Substeps 4 and 5
with matched-endpoint branch comparison against the earlier single-step equilibrium.

Authorized by HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001 (APPROVE / CONTINUE / OPEN).
Zero PBS submissions; isolated outputs in results/validation/evidence_stage_n3_1427382_substeps4_5/.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import scipy.sparse.linalg as spla

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation import analyze_1427313_r3_solve as front
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v

PRIOR_EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
OUT_EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
REVIEW_PATH = (
    REPO_ROOT
    / "project_coordination"
    / "bridge_thesis_review"
    / "HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001.validated-response.txt"
)

EXPECTED_REVIEW_SHA256 = "7BF0161766F5025F6AF7856B6985273B7654597175DEEC596853D6FE6D5FC838"
EXPECTED_STEP3_SHA256 = "967D57F85ABBC8EC963F46E5FB4708927817217AE502ED6B24C85C80CB5FDD79"
EXPECTED_STEP2_SHA256 = "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F"
EXPECTED_STEP3_DIAG_SHA256 = "475AE7405ABD728A28B0096514E76C96BC7D877B4544AB39DEE3BA19657F8D7E"
EXPECTED_INP_SHA256 = "7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
EXPECTED_SINGLE_STEP_SHA256 = "2200688FE59C222326CEBB9323231741CDDFC2E1F265B75AE15523CD15FB8390"
EXPECTED_PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

EXPECTED_STEP3_U2_MM = 0.045436140991636376
EXPECTED_STEP3_RF2_KN = 3.039035229674233
EXPECTED_STEP3_TIP_X_MM = 14.500032175
EXPECTED_STEP3_E_ELAS_KNMM = 0.06904101658701202
EXPECTED_STEP3_E_FRAC_KNMM = 0.014191580820716258
EXPECTED_STEP3_E_TOTAL_KNMM = 0.08323259740772827

HOLD_U2_MM = 0.045136140991636375
HOLD_RF2_KN = 3.0367920504152033
HOLD_E_ELAS_KNMM = 0.06853453707491125
HOLD_E_FRAC_KNMM = 0.013774044825678573
HOLD_E_TOTAL_KNMM = 0.08230858190058982
HOLD_TIP_X_MM = 14.359099375

SUBSTEP_4_U2_MM = 0.045536140991636376
SUBSTEP_5_U2_MM = 0.045636140991636376
MAX_CORRECTIONS_PER_STEP = 60
MAX_BACKTRACK_HALVINGS = 8
RESIDUAL_TOL = 1.0e-12
MAX_WALLTIME_PER_STEP_S = 15.0 * 60.0
MAX_TOTAL_WALLTIME_S = 30.0 * 60.0

STATE_NAMES = {0: "fixed", 1: "lower", 2: "upper", 3: "free"}


def _sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def _sha256_arrays(arrays):
    h = hashlib.sha256()
    for name, arr in arrays:
        a = np.ascontiguousarray(arr)
        h.update(name.encode("ascii"))
        h.update(str(a.shape).encode("ascii"))
        h.update(str(a.dtype).encode("ascii"))
        h.update(a.tobytes())
    return h.hexdigest().upper()


def _active_codes(dd, ll, lb_arr, pidx):
    dp = dd[pidx]
    lp = ll[pidx]
    low = lb_arr[pidx]
    fixed = np.abs(1.0 - low) <= 1.0e-14
    zv = dp + lp
    return np.where(fixed, 0, np.where(zv < low, 1, np.where(zv > 1.0, 2, 3)))


def _active_counts(av):
    return {
        "fixed": int(np.sum(av == 0)),
        "lower": int(np.sum(av == 1)),
        "upper": int(np.sum(av == 2)),
        "free": int(np.sum(av == 3)),
    }


def _transition_breakdown(prev_av, curr_av, phase_nids):
    if prev_av is None:
        return {}, []
    diff_idx = np.nonzero(prev_av != curr_av)[0]
    counts = {}
    nodes_list = []
    for idx in diff_idx:
        p_code = int(prev_av[idx])
        c_code = int(curr_av[idx])
        key = "%s_to_%s" % (STATE_NAMES[p_code], STATE_NAMES[c_code])
        counts[key] = counts.get(key, 0) + 1
        nodes_list.append((int(phase_nids[idx]), p_code, c_code))
    return counts, nodes_list


def _compute_tip(arr, ix, nodes, quads, tris):
    means = {e: sum(float(arr[ix[n]]) for n in c) / len(c) for dct in (quads, tris) for e, c in dct.items()}
    return front.connected_elem_front_set(nodes, quads, tris, means)


def _compute_gp_damage_and_weights(mod, d_arr, nodes, quads, tris, xlim=(11.0, 17.0), ylim=(68.0, 72.0)):
    """Return full-domain and crack-tip-window GP weights and interpolated damage."""
    q_weights = []
    q_d = []
    q_in_win = []
    qc = mod["q_conn"]
    if len(mod["q_eids"]) > 0:
        d_q_nodes = d_arr[qc]
        xy = np.array([nodes[n] for n in mod["all_nids"]], dtype=np.float64)
        q_xy = xy[qc]
        for _, nv, _, _, detj, _ in mod["q_data"]:
            gp_xy = np.einsum("a,eaj->ej", nv, q_xy)
            q_weights.append(detj)
            q_d.append(d_q_nodes @ nv)
            q_in_win.append(
                (gp_xy[:, 0] >= xlim[0])
                & (gp_xy[:, 0] <= xlim[1])
                & (gp_xy[:, 1] >= ylim[0])
                & (gp_xy[:, 1] <= ylim[1])
            )
    t_weights = np.zeros(0, dtype=np.float64)
    t_d = np.zeros(0, dtype=np.float64)
    t_in_win = np.zeros(0, dtype=bool)
    if mod["t_data"] is not None:
        tc = mod["t_conn"]
        xy = np.array([nodes[n] for n in mod["all_nids"]], dtype=np.float64)
        t_xy = xy[tc]
        nv_t = np.array([1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0], dtype=np.float64)
        gp_txy = np.einsum("a,eaj->ej", nv_t, t_xy)
        t_weights = mod["t_data"][3]
        t_d = d_arr[tc] @ nv_t
        t_in_win = (
            (gp_txy[:, 0] >= xlim[0])
            & (gp_txy[:, 0] <= xlim[1])
            & (gp_txy[:, 1] >= ylim[0])
            & (gp_txy[:, 1] <= ylim[1])
        )
    w_q_all = np.concatenate(q_weights) if q_weights else np.zeros(0, dtype=np.float64)
    d_q_all = np.concatenate(q_d) if q_d else np.zeros(0, dtype=np.float64)
    win_q_all = np.concatenate(q_in_win) if q_in_win else np.zeros(0, dtype=bool)
    w_all = np.concatenate([w_q_all, t_weights])
    d_all = np.concatenate([d_q_all, t_d])
    win_all = np.concatenate([win_q_all, t_in_win])
    return w_all, d_all, win_all, w_q_all, t_weights


def _element_diameters(nodes, elems):
    diams = {}
    for eid, conn in elems.items():
        pts = [nodes[n] for n in conn]
        m = len(pts)
        dmax = 0.0
        for i in range(m):
            for j in range(i + 1, m):
                dist = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
                if dist > dmax:
                    dmax = dist
        diams[int(eid)] = dmax
    return diams


def _solve_substep(
    step_num,
    target_u2_mm,
    u_comm,
    d_comm,
    lam_comm,
    hq_comm,
    ht_comm,
    prev_rf2_kN,
    prev_u2_mm,
    prev_e_elas,
    prev_e_frac,
    prev_e_total,
    cum_work_before,
    mod,
    nodes,
    quads,
    tris,
    nsets,
    free,
    pidx,
    run_start_monotonic,
    save_callback,
):
    nids = mod["all_nids"]
    ix = mod["nid_to_idx"]
    phase_nids = np.array(mod["phase_nids"], dtype=np.int64)
    nf = len(free)
    npd = len(pidx)
    rp_nid = int(nsets["N_RP"][0])

    lb_comm = d_comm.copy()
    committed_hash_before = _sha256_arrays([
        ("u_comm", u_comm),
        ("d_comm", d_comm),
        ("lam_comm", lam_comm),
        ("lb_comm", lb_comm),
        ("hq_comm", hq_comm),
        ("ht_comm", ht_comm),
    ])

    u = u_comm.copy()
    d = d_comm.copy()
    lam = lam_comm.copy()
    for n in nsets["N_UPPER_HOLE"]:
        u[ix[n], 1] = target_u2_mm
    u[ix[rp_nid], 1] = target_u2_mm

    start_active_av = _active_codes(d_comm, lam_comm, lb_comm, pidx)
    start_active_counts = _active_counts(start_active_av)

    step_rec = {
        "step": step_num,
        "donor_u2_mm": prev_u2_mm,
        "target_u2_mm": target_u2_mm,
        "delta_u2_mm": target_u2_mm - prev_u2_mm,
        "committed_snapshot_arrays_sha256_before": committed_hash_before,
        "iterations": [],
        "status": "RUNNING",
        "outcome_classification": None,
        "rollback_checks": 0,
        "rejected_trial_count": 0,
        "rejected_working_state_mutation_failures": 0,
        "committed_state_immutability_failures": 0,
    }
    pdas_step = {
        "step": step_num,
        "starting_active_counts": start_active_counts,
        "evaluations": [],
        "switching_nodes_detail": [],
    }

    def assemble(uu, dd, ll, jac):
        return gf._assemble_monolithic(mod, uu, dd, ll, lb_comm, hq_comm, ht_comm, free, pidx, include_kdu=jac)

    step_start = time.monotonic()
    prev_av = None

    for corrections in range(MAX_CORRECTIONS_PER_STEP + 1):
        now = time.monotonic()
        if (now - step_start) > MAX_WALLTIME_PER_STEP_S or (now - run_start_monotonic) > MAX_TOTAL_WALLTIME_S:
            step_rec["status"] = "FAIL_WALLTIME_LIMIT"
            break

        r, J, ru, rd, phi = assemble(u, d, lam, True)
        norm = float(np.max(np.abs(r)))
        mech_inf = float(np.max(np.abs(r[:nf])))
        phase_inf = float(np.max(np.abs(r[nf : nf + npd])))
        comp_inf = float(np.max(np.abs(r[nf + npd :])))

        av = _active_codes(d, lam, lb_comm, pidx)
        counts = _active_counts(av)
        trans_counts, trans_nodes = _transition_breakdown(prev_av, av, phase_nids)

        hq_ro, ht_ro = gf._update_h_trial(mod, u, hq_comm, ht_comm)
        gp_act_q = int(np.sum(hq_ro > hq_comm))
        gp_act_t = int(np.sum(ht_ro > ht_comm))

        row = {
            "evaluation": corrections + 1,
            "accepted_corrections": corrections,
            "residual_inf": norm,
            "mechanical_residual_inf": mech_inf,
            "phase_residual_inf": phase_inf,
            "complementarity_residual_inf": comp_inf,
            "active_fixed": counts["fixed"],
            "active_lower": counts["lower"],
            "active_upper": counts["upper"],
            "active_free": counts["free"],
            "active_changes_since_previous": 0 if prev_av is None else int(np.sum(av != prev_av)),
            "active_transition_counts": trans_counts,
            "gp_history_trial_activated_count": gp_act_q + gp_act_t,
            "gp_history_trial_activated_quad": gp_act_q,
            "gp_history_trial_activated_tri": gp_act_t,
            "trials": [],
        }
        step_rec["iterations"].append(row)
        pdas_step["evaluations"].append({
            "evaluation": corrections + 1,
            "accepted_corrections": corrections,
            "active_counts": counts,
            "changes_since_previous": row["active_changes_since_previous"],
            "transition_counts": trans_counts,
            "gp_history_trial_activated_count": gp_act_q + gp_act_t,
        })
        if trans_nodes and (corrections >= 25 or len(trans_nodes) <= 100):
            pdas_step["switching_nodes_detail"].append({
                "evaluation": corrections + 1,
                "accepted_corrections": corrections,
                "transitions": [
                    {"nid": nid, "from": STATE_NAMES[fc], "to": STATE_NAMES[tc]}
                    for nid, fc, tc in trans_nodes
                ],
            })
        prev_av = av
        save_callback()

        print(
            "STEP %d EVAL %2d (corr=%2d) RES=%0.6e MECH=%0.3e PHASE=%0.3e COMP=%0.3e"
            % (step_num, corrections + 1, corrections, norm, mech_inf, phase_inf, comp_inf),
            flush=True,
        )

        if not np.isfinite(norm):
            step_rec["status"] = "FAIL_NONFINITE_RESIDUAL"
            break
        if norm < RESIDUAL_TOL:
            step_rec["status"] = "CONVERGED"
            break
        if corrections == MAX_CORRECTIONS_PER_STEP:
            step_rec["status"] = "FAIL_CORRECTION_LIMIT"
            break

        delta = spla.spsolve(J, -r)
        if not np.all(np.isfinite(delta)):
            step_rec["status"] = "FAIL_NONFINITE_NEWTON_STEP"
            break

        row["newton_step_inf"] = float(np.max(np.abs(delta)))
        row["newton_step_l2"] = float(np.linalg.norm(delta))

        working_before_ls_hash = _sha256_arrays([("u", u), ("d", d), ("lam", lam)])
        accepted = False
        for halves in range(MAX_BACKTRACK_HALVINGS + 1):
            alpha = 2.0 ** (-halves)
            ut = u.copy()
            dt = d.copy()
            lt = lam.copy()
            ut.ravel()[free] += alpha * delta[:nf]
            dt[pidx] += alpha * delta[nf : nf + npd]
            lt[pidx] += alpha * delta[nf + npd :]
            rt, _, _, _, _ = assemble(ut, dt, lt, False)
            trial = float(np.max(np.abs(rt)))

            comm_hash_now = _sha256_arrays([
                ("u_comm", u_comm),
                ("d_comm", d_comm),
                ("lam_comm", lam_comm),
                ("lb_comm", lb_comm),
                ("hq_comm", hq_comm),
                ("ht_comm", ht_comm),
            ])
            if comm_hash_now != committed_hash_before:
                step_rec["committed_state_immutability_failures"] += 1
                raise AssertionError("Committed state mutated during line search!")

            step_rec["rollback_checks"] += 1
            is_accept = bool(np.isfinite(trial) and (trial < norm or trial < RESIDUAL_TOL))
            if not is_accept:
                step_rec["rejected_trial_count"] += 1
                if _sha256_arrays([("u", u), ("d", d), ("lam", lam)]) != working_before_ls_hash:
                    step_rec["rejected_working_state_mutation_failures"] += 1
                    raise AssertionError("Working state mutated on rejected trial!")

            row["trials"].append({
                "halvings": halves,
                "alpha": alpha,
                "residual_inf": trial if np.isfinite(trial) else None,
                "accepted": is_accept,
            })
            if is_accept:
                u, d, lam = ut, dt, lt
                row["accepted_alpha"] = alpha
                row["line_search_trial_count"] = len(row["trials"])
                row["accepted_correction_inf"] = float(alpha * row["newton_step_inf"])
                row["accepted_correction_l2"] = float(alpha * row["newton_step_l2"])
                accepted = True
                break

        save_callback()
        if not accepted:
            step_rec["status"] = "FAIL_LINE_SEARCH_NO_DECREASE"
            break

    step_rec["total_accepted_corrections"] = sum("accepted_alpha" in x for x in step_rec["iterations"])
    step_rec["elapsed_seconds"] = time.monotonic() - step_start
    committed_hash_after = _sha256_arrays([
        ("u_comm", u_comm),
        ("d_comm", d_comm),
        ("lam_comm", lam_comm),
        ("lb_comm", lb_comm),
        ("hq_comm", hq_comm),
        ("ht_comm", ht_comm),
    ])
    step_rec["committed_snapshot_arrays_sha256_after"] = committed_hash_after
    assert committed_hash_after == committed_hash_before

    if step_rec["status"] != "CONVERGED":
        step_rec["outcome_classification"] = "OUTCOME_D"
        u_restored = u_comm.copy()
        d_restored = d_comm.copy()
        lam_restored = lam_comm.copy()
        step_rec["working_state_restored_sha256"] = _sha256_arrays([
            ("u", u_restored),
            ("d", d_restored),
            ("lam", lam_restored),
        ])
        return step_rec, pdas_step, None

    r, _, ru, rd, phi = assemble(u, d, lam, False)
    rf = {int(n): (0.0, 0.0) for n in nids}
    for n in nsets["N_LOWER_HOLE"]:
        rf[n] = (float(ru[2 * ix[n]]), float(ru[2 * ix[n] + 1]))
    for n in nsets["N_UPPER_HOLE"]:
        rf[n] = (float(ru[2 * ix[n]]), 0.0)
    rf2 = sum(float(ru[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
    rf[rp_nid] = (0.0, rf2)

    q_new, t_new = gf._update_h_trial(mod, u, hq_comm, ht_comm)
    hnew = {}
    for i, e in enumerate(mod["q_eids"]):
        for g in range(1, 5):
            hnew[(int(e), g)] = float(q_new[i, g - 1])
    for i, e in enumerate(mod["t_eids"]):
        hnew[(int(e), 1)] = float(t_new[i])

    ud = {int(n): u[ix[n]].tolist() for n in nids}
    dd = {int(n): float(d[ix[n]]) for n in mod["phase_nids"]}
    ld = {int(n): float(lam[ix[n]]) for n in mod["phase_nids"]}
    lbmap = {int(n): float(lb_comm[ix[n]]) for n in mod["phase_nids"]}
    upper = {int(n): 1.0 for n in mod["phase_nids"]}

    audit = v.sl.audit_full_geometry_case3_increment(
        nodes, quads, tris, nsets, v.pr.PROPS_MAT, ud, rf, dd, ld, hnew, lbmap, upper,
        d_prev_by_nid=lbmap, pen_c=1.0
    )

    growth = d[pidx] - lb_comm[pidx]
    max_idx = int(np.argmax(growth))
    max_nid = int(phase_nids[max_idx])
    min_idx = int(np.argmin(growth))
    min_nid = int(phase_nids[min_idx])

    before_tip_info = _compute_tip(lb_comm, ix, nodes, quads, tris)
    after_tip_info = _compute_tip(d, ix, nodes, quads, tris)
    before_tip = float(before_tip_info["tip_x_mm"])
    after_tip = float(after_tip_info["tip_x_mm"])

    dq_h = q_new - hq_comm
    dt_h = t_new - ht_comm
    hist_min = float(min(np.min(dq_h), np.min(dt_h)))
    hist_max = float(max(np.max(dq_h), np.max(dt_h)))
    gp_act_q_final = int(np.sum(dq_h > 0.0))
    gp_act_t_final = int(np.sum(dt_h > 0.0))

    e_elas = float(audit["e_elas_kNmm"])
    e_frac = float(audit["e_frac_kNmm"])
    e_tot = float(audit["e_total_kNmm"])
    de_elas = e_elas - prev_e_elas
    de_frac = e_frac - prev_e_frac
    de_tot = e_tot - prev_e_total
    rp_work = 0.5 * (prev_rf2_kN + rf2) * (target_u2_mm - prev_u2_mm)
    defect = rp_work - de_tot

    cum_work = cum_work_before + rp_work
    cum_de_elas = e_elas - HOLD_E_ELAS_KNMM
    cum_de_frac = e_frac - HOLD_E_FRAC_KNMM
    cum_de_tot = e_tot - HOLD_E_TOTAL_KNMM
    cum_defect = cum_work - cum_de_tot

    cand_av = _active_codes(d, lam, lb_comm, pidx)
    cand_active_counts = _active_counts(cand_av)
    trans_start_to_end, trans_nodes_end = _transition_breakdown(start_active_av, cand_av, phase_nids)

    u2_rp_err = abs(float(u[ix[rp_nid], 1]) - target_u2_mm)
    u2_upper_err = max(abs(float(u[ix[n], 1]) - target_u2_mm) for n in nsets["N_UPPER_HOLE"])
    positive_rf2 = rf2 > 0.0

    mandatory_ok = bool(
        audit["pass"]
        and float(np.min(growth)) >= -1.0e-7
        and hist_min >= -1.0e-7
        and u2_rp_err <= 1.0e-15
        and u2_upper_err <= 1.0e-15
        and positive_rf2
        and step_rec["committed_state_immutability_failures"] == 0
        and step_rec["rejected_working_state_mutation_failures"] == 0
    )
    jump_flag = bool(float(np.max(growth)) > 0.1 or (after_tip - before_tip) > 0.1)

    step_rec.update(
        seven_residuals=qa.compact_7res(audit),
        audit_pass=bool(audit["pass"]),
        all_mandatory_gates_pass=mandatory_ok,
        target_u2_rp_err_mm=u2_rp_err,
        target_u2_upper_err_mm=u2_upper_err,
        rf2_kN=rf2,
        rf2_change_kN=rf2 - prev_rf2_kN,
        min_damage_change=float(np.min(growth)),
        min_damage_change_node_id=min_nid,
        max_damage_change=float(np.max(growth)),
        max_damage_change_node_id=max_nid,
        max_damage_change_coords_mm=[float(nodes[max_nid][0]), float(nodes[max_nid][1])],
        front_before_mm=before_tip,
        front_after_mm=after_tip,
        front_advance_mm=after_tip - before_tip,
        connected_elements_before=int(len(before_tip_info["connected_elements"])),
        connected_elements_after=int(len(after_tip_info["connected_elements"])),
        history_min_change=hist_min,
        history_max_change=hist_max,
        gp_history_activated_count=gp_act_q_final + gp_act_t_final,
        gp_history_activated_quad=gp_act_q_final,
        gp_history_activated_tri=gp_act_t_final,
        starting_active_set=start_active_counts,
        ending_active_set=cand_active_counts,
        start_to_end_active_transitions=trans_start_to_end,
        start_to_end_switching_node_count=len(trans_nodes_end),
        e_elas_kNmm=e_elas,
        e_frac_kNmm=e_frac,
        e_total_kNmm=e_tot,
        elastic_energy_change_kNmm=de_elas,
        fracture_energy_change_kNmm=de_frac,
        energy_change_kNmm=de_tot,
        signed_rp_work_kNmm=float(rp_work),
        energy_defect_kNmm=float(defect),
        relative_energy_defect_vs_work_pct=float(100.0 * defect / rp_work) if rp_work != 0.0 else None,
        relative_energy_defect_vs_de_pct=float(100.0 * defect / de_tot) if de_tot != 0.0 else None,
        cumulative_from_hold={
            "cumulative_signed_rp_work_kNmm": float(cum_work),
            "cumulative_elastic_energy_change_kNmm": float(cum_de_elas),
            "cumulative_fracture_energy_change_kNmm": float(cum_de_frac),
            "cumulative_total_energy_change_kNmm": float(cum_de_tot),
            "cumulative_energy_defect_kNmm": float(cum_defect),
            "cumulative_relative_energy_defect_vs_work_pct": float(100.0 * cum_defect / cum_work),
            "cumulative_relative_energy_defect_vs_de_pct": float(100.0 * cum_defect / cum_de_tot),
        },
        jump_flag=jump_flag,
        jump_flag_thresholds={"max_nodal_damage_increment": 0.1, "connected_front_advance_mm": 0.1},
    )

    pdas_step["start_to_end_switching_nodes"] = [
        {"nid": nid, "from": STATE_NAMES[fc], "to": STATE_NAMES[tc]}
        for nid, fc, tc in trans_nodes_end
    ]

    if not mandatory_ok:
        step_rec["status"] = "FAIL_MANDATORY_AUDIT"
        step_rec["outcome_classification"] = "OUTCOME_E"
        return step_rec, pdas_step, None

    if jump_flag:
        flagged_path = OUT_EV_DIR / ("substep%d_1427382_flagged_candidate.npz" % step_num)
        np.savez_compressed(flagged_path, all_nids=np.array(nids), u=u, d=d, lam=lam, hq=q_new, ht=t_new)
        step_rec["flagged_candidate_archive"] = str(flagged_path.relative_to(REPO_ROOT)).replace("\\", "/")
        step_rec["flagged_candidate_sha256"] = _sha256_file(flagged_path)
        step_rec["status"] = "CONVERGED_CONTINUITY_FLAG_STOPPED"
        step_rec["outcome_classification"] = "OUTCOME_C"
        return step_rec, pdas_step, None

    acc_path = OUT_EV_DIR / ("substep%d_1427382_accepted.npz" % step_num)
    np.savez_compressed(acc_path, all_nids=np.array(nids), u=u, d=d, lam=lam, hq=q_new, ht=t_new)
    step_rec["accepted_archive"] = str(acc_path.relative_to(REPO_ROOT)).replace("\\", "/")
    step_rec["accepted_archive_sha256"] = _sha256_file(acc_path)
    step_rec["status"] = "CONVERGED_ACCEPTED_DIAGNOSTIC"
    step_rec["outcome_classification"] = "PASS"
    return step_rec, pdas_step, {
        "u": u,
        "d": d,
        "lam": lam,
        "hq": q_new,
        "ht": t_new,
        "rf2_kN": rf2,
        "e_elas": e_elas,
        "e_frac": e_frac,
        "e_total": e_tot,
        "cum_work": cum_work,
    }


def _endpoint_comparison(
    step5_state,
    step5_rec,
    d_step4_comm,
    mod,
    nodes,
    quads,
    tris,
    nsets,
    free,
    pidx,
):
    single_path = PRIOR_EV_DIR / "damped_monolithic_1427382_candidate.npz"
    single_sha = _sha256_file(single_path)
    assert single_sha == EXPECTED_SINGLE_STEP_SHA256
    zs = np.load(single_path)
    assert np.array_equal(zs["all_nids"], mod["all_nids"])

    raw_hold = (PRIOR_EV_DIR / "hold_committed_snapshot_raw.txt").read_text(encoding="utf-8-sig")
    snap_hold = json.loads(raw_hold.split("JSON_BEGIN", 1)[1].split("JSON_END", 1)[0])
    ix = mod["nid_to_idx"]
    d_hold = np.zeros(len(mod["all_nids"]), dtype=np.float64)
    lam_hold = np.zeros(len(mod["all_nids"]), dtype=np.float64)
    for n, vals in snap_hold["nodes"].items():
        j = ix[int(n)]
        d_hold[j] = float(vals[1])
        lam_hold[j] = float(vals[5])

    # Recompute single-step reaction and residual directly from its archive
    hq_hold_dict = {(int(x[0]), int(x[1])): float(x[3]) for x in snap_hold["gps"]}
    hq_hold = np.array([[hq_hold_dict[(int(e), g)] for g in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    ht_hold = np.array([hq_hold_dict[(int(e), 1)] for e in mod["t_eids"]], dtype=np.float64)

    u_1 = zs["u"].astype(np.float64)
    d_1 = zs["d"].astype(np.float64)
    lam_1 = zs["lam"].astype(np.float64)
    if "hq" in zs.files and "ht" in zs.files:
        hq_1 = zs["hq"].astype(np.float64)
        ht_1 = zs["ht"].astype(np.float64)
    else:
        h1_map = {(int(e), int(k)): float(val) for e, k, val in zip(zs["gp_eids"], zs["gp_kpts"], zs["h"])}
        assert len(h1_map) == 42410
        hq_1 = np.array([[h1_map[(int(e), g)] for g in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
        ht_1 = np.array([h1_map[(int(e), 1)] for e in mod["t_eids"]], dtype=np.float64)

    r_1, _, ru_1, _, _ = gf._assemble_monolithic(mod, u_1, d_1, lam_1, d_hold, hq_hold, ht_hold, free, pidx, include_kdu=False)
    rf2_1 = sum(float(ru_1[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
    single_feas = json.loads((PRIOR_EV_DIR / "damped_monolithic_1427382_feasibility.json").read_text(encoding="utf-8"))

    u_5 = step5_state["u"]
    d_5 = step5_state["d"]
    lam_5 = step5_state["lam"]
    hq_5 = step5_state["hq"]
    ht_5 = step5_state["ht"]
    rf2_5 = step5_state["rf2_kN"]

    # Verify moving boundary work channel completeness: u1 == 0 on N_UPPER_HOLE, u == 0 on N_LOWER_HOLE
    upper_u1_max = max(abs(float(u_5[ix[n], 0])) for n in nsets["N_UPPER_HOLE"])
    lower_u_max = max(max(abs(float(u_5[ix[n], 0])), abs(float(u_5[ix[n], 1]))) for n in nsets["N_LOWER_HOLE"])
    assert upper_u1_max == 0.0 and lower_u_max == 0.0

    du_vec = u_5 - u_1
    u_ref_l2 = float(np.linalg.norm(u_1))
    du_l2 = float(np.linalg.norm(du_vec))
    du_inf = float(np.max(np.abs(du_vec)))

    dd_p = d_5[pidx] - d_1[pidx]
    max_abs_dd = float(np.max(np.abs(dd_p)))
    max_abs_dd_idx = int(np.argmax(np.abs(dd_p)))
    max_abs_dd_nid = int(mod["phase_nids"][max_abs_dd_idx])

    w_all, d5_gp, win_all, w_q, w_t = _compute_gp_damage_and_weights(mod, d_5, nodes, quads, tris)
    _, d1_gp, _, _, _ = _compute_gp_damage_and_weights(mod, d_1, nodes, quads, tris)
    dd_gp = d5_gp - d1_gp
    vol_rms_d_full = float(math.sqrt(np.sum(w_all * (dd_gp ** 2)) / np.sum(w_all)))
    vol_rms_d_win = float(math.sqrt(np.sum(w_all[win_all] * (dd_gp[win_all] ** 2)) / np.sum(w_all[win_all])))

    hq_diff = hq_5 - hq_1
    ht_diff = ht_5 - ht_1
    max_abs_dh = float(max(np.max(np.abs(hq_diff)), np.max(np.abs(ht_diff))))
    h_diff_all = np.concatenate([hq_diff.T.ravel(), ht_diff.ravel()])
    vol_rms_h_full = float(math.sqrt(np.sum(w_all * (h_diff_all ** 2)) / np.sum(w_all)))

    growth_5_from_hold = float(np.max(d_5[pidx] - d_hold[pidx]))
    growth_1_from_hold = float(np.max(d_1[pidx] - d_hold[pidx]))

    tip5 = _compute_tip(d_5, ix, nodes, quads, tris)
    tip1 = _compute_tip(d_1, ix, nodes, quads, tris)
    tip_diff_mm = float(tip5["tip_x_mm"] - tip1["tip_x_mm"])
    elems = dict(quads)
    elems.update(tris)
    diams = _element_diameters(nodes, elems)
    conn5 = set(int(e) for e in tip5["connected_elements"])
    conn1 = set(int(e) for e in tip1["connected_elements"])
    tip_elems = [e for e in (conn5 | conn1) if nodes[elems[e][0]][0] >= 14.0]
    local_tip_diam_mm = max(diams[e] for e in tip_elems) if tip_elems else max(diams[e] for e in conn5)
    min_local_tip_diam_mm = min(diams[e] for e in tip_elems) if tip_elems else min(diams[e] for e in conn5)

    e_el_1 = float(single_feas["seven_residuals"]["e_elas_kNmm"])
    e_fr_1 = float(single_feas["seven_residuals"]["e_frac_kNmm"])
    e_tot_1 = float(single_feas["seven_residuals"]["e_total_kNmm"])
    w_1 = float(single_feas["signed_work_since_hold_kNmm"])
    def_1 = float(single_feas["energy_defect_kNmm"])

    e_el_5 = step5_state["e_elas"]
    e_fr_5 = step5_state["e_frac"]
    e_tot_5 = step5_state["e_total"]
    w_5 = step5_state["cum_work"]
    def_5 = w_5 - (e_tot_5 - HOLD_E_TOTAL_KNMM)

    rel_rf2_pct = float(100.0 * (rf2_5 - rf2_1) / rf2_1)
    rel_etot_pct = float(100.0 * (e_tot_5 - e_tot_1) / e_tot_1)

    av_5_vs_step4 = _active_codes(d_5, lam_5, d_step4_comm, pidx)
    av_5_vs_hold = _active_codes(d_5, lam_5, d_hold, pidx)
    av_1_vs_hold = _active_codes(d_1, lam_1, d_hold, pidx)

    screens = {
        "rel_rf2_diff_le_1pct": abs(rel_rf2_pct) <= 1.0,
        "max_nodal_d_diff_le_0p02": max_abs_dd <= 0.02,
        "vol_rms_d_full_le_0p005": vol_rms_d_full <= 0.005,
        "vol_rms_d_window_le_0p005": vol_rms_d_win <= 0.005,
        "rel_total_energy_diff_le_1pct": abs(rel_etot_pct) <= 1.0,
        "tip_diff_le_max_local_elem_diam": abs(tip_diff_mm) <= local_tip_diam_mm,
        "tip_diff_le_min_local_elem_diam": abs(tip_diff_mm) <= min_local_tip_diam_mm,
    }

    return {
        "single_step_archive": str(single_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "single_step_sha256": single_sha,
        "single_step_recomputed_residual_inf": float(np.max(np.abs(r_1))),
        "u2_mm": SUBSTEP_5_U2_MM,
        "displacement": {
            "max_abs_diff_mm": du_inf,
            "l2_diff_mm": du_l2,
            "normalized_l2_diff": float(du_l2 / u_ref_l2) if u_ref_l2 > 0.0 else 0.0,
        },
        "reaction": {
            "five_step_rf2_kN": rf2_5,
            "single_step_rf2_kN": rf2_1,
            "abs_diff_kN": rf2_5 - rf2_1,
            "rel_diff_pct": rel_rf2_pct,
        },
        "damage": {
            "max_abs_nodal_diff": max_abs_dd,
            "max_abs_nodal_diff_node_id": max_abs_dd_nid,
            "max_abs_nodal_diff_coords_mm": [float(nodes[max_abs_dd_nid][0]), float(nodes[max_abs_dd_nid][1])],
            "vol_weighted_rms_diff_full_domain": vol_rms_d_full,
            "vol_weighted_rms_diff_crack_window_11_17_68_72": vol_rms_d_win,
            "cumulative_max_growth_from_hold_5step": growth_5_from_hold,
            "cumulative_max_growth_from_hold_1step": growth_1_from_hold,
        },
        "gp_history": {
            "max_abs_diff": max_abs_dh,
            "vol_weighted_rms_diff_full_domain": vol_rms_h_full,
        },
        "connected_front": {
            "five_step_tip_x_mm": float(tip5["tip_x_mm"]),
            "single_step_tip_x_mm": float(tip1["tip_x_mm"]),
            "tip_diff_mm": tip_diff_mm,
            "five_step_connected_count": len(conn5),
            "single_step_connected_count": len(conn1),
            "common_connected_count": len(conn5 & conn1),
            "only_in_5step_count": len(conn5 - conn1),
            "only_in_1step_count": len(conn1 - conn5),
            "local_tip_elem_max_diameter_mm": local_tip_diam_mm,
            "local_tip_elem_min_diameter_mm": min_local_tip_diam_mm,
        },
        "energy": {
            "five_step_e_elas_kNmm": e_el_5,
            "single_step_e_elas_kNmm": e_el_1,
            "e_elas_diff_kNmm": e_el_5 - e_el_1,
            "five_step_e_frac_kNmm": e_fr_5,
            "single_step_e_frac_kNmm": e_fr_1,
            "e_frac_diff_kNmm": e_fr_5 - e_fr_1,
            "five_step_e_total_kNmm": e_tot_5,
            "single_step_e_total_kNmm": e_tot_1,
            "e_total_diff_kNmm": e_tot_5 - e_tot_1,
            "rel_e_total_diff_pct": rel_etot_pct,
            "five_step_cum_rp_work_kNmm": w_5,
            "single_step_rp_work_kNmm": w_1,
            "work_diff_kNmm": w_5 - w_1,
            "five_step_cum_defect_kNmm": def_5,
            "single_step_defect_kNmm": def_1,
            "five_step_cum_defect_vs_work_pct": float(100.0 * def_5 / w_5),
            "single_step_defect_vs_work_pct": float(100.0 * def_1 / w_1),
            "five_step_cum_defect_vs_de_pct": float(100.0 * def_5 / (e_tot_5 - HOLD_E_TOTAL_KNMM)),
            "single_step_defect_vs_de_pct": float(100.0 * def_1 / (e_tot_1 - HOLD_E_TOTAL_KNMM)),
            "moving_boundary_work_channel_check": {
                "upper_hole_max_abs_u1_mm": upper_u1_max,
                "lower_hole_max_abs_u_mm": lower_u_max,
                "rp_captures_all_dirichlet_work": bool(upper_u1_max == 0.0 and lower_u_max == 0.0),
            },
        },
        "pdas_active_sets": {
            "note": "5-step terminal active set depends on its own step-4 lower bound d_4; also reported under common Hold lower bound d_0 for like-for-like comparison.",
            "five_step_under_step4_lb": _active_counts(av_5_vs_step4),
            "five_step_under_hold_lb": _active_counts(av_5_vs_hold),
            "single_step_under_hold_lb": _active_counts(av_1_vs_hold),
            "nodes_differing_under_hold_lb": int(np.sum(av_5_vs_hold != av_1_vs_hold)),
        },
        "diagnostic_screening_thresholds": screens,
        "all_screens_pass": all(screens.values()),
    }


def main():
    OUT_EV_DIR.mkdir(parents=True, exist_ok=True)
    prov_path = OUT_EV_DIR / "substeps4_5_1427382_provenance.json"
    trace_path = OUT_EV_DIR / "substeps4_5_1427382_continuation.json"
    pdas_path = OUT_EV_DIR / "substeps4_5_1427382_pdas_and_gp_diagnostics.json"
    cmp_path = OUT_EV_DIR / "endpoint_comparison_1427382.json"

    # 1. Authenticate review, step-3 donor, step-2 predecessor, deck, UEL, and single-step ref
    assert _sha256_file(REVIEW_PATH) == EXPECTED_REVIEW_SHA256
    step3_path = STEP3_EV_DIR / "substep3_budget_1427382_candidate.npz"
    step2_path = PRIOR_EV_DIR / "continuity_1427382_step_02.npz"
    step3_diag_path = STEP3_EV_DIR / "substep3_budget_1427382_diagnostic.json"
    single_path = PRIOR_EV_DIR / "damped_monolithic_1427382_candidate.npz"

    assert _sha256_file(step3_path) == EXPECTED_STEP3_SHA256
    assert _sha256_file(step2_path) == EXPECTED_STEP2_SHA256
    assert _sha256_file(step3_diag_path) == EXPECTED_STEP3_DIAG_SHA256
    assert _sha256_file(v.INP_PATH) == EXPECTED_INP_SHA256
    assert _sha256_file(v.UEL_PATH) == EXPECTED_UEL_SHA256
    assert _sha256_file(single_path) == EXPECTED_SINGLE_STEP_SHA256
    assert tuple(float(x) for x in v.pr.PROPS_MAT) == EXPECTED_PROPS_MAT

    m = v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
    nids, ix, pidx = mod["all_nids"], mod["nid_to_idx"], mod["phase_idx"]

    z2 = np.load(step2_path)
    z3 = np.load(step3_path)
    assert np.array_equal(z2["all_nids"], nids) and np.array_equal(z3["all_nids"], nids)

    u3 = z3["u"].astype(np.float64).copy()
    d3 = z3["d"].astype(np.float64).copy()
    lam3 = z3["lam"].astype(np.float64).copy()
    hq3 = z3["hq"].astype(np.float64).copy()
    ht3 = z3["ht"].astype(np.float64).copy()
    assert all(np.all(np.isfinite(a)) for a in (u3, d3, lam3, hq3, ht3))

    d2 = z2["d"].astype(np.float64).copy()
    hq2 = z2["hq"].astype(np.float64).copy()
    ht2 = z2["ht"].astype(np.float64).copy()

    fixed_dofs = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets[s]:
            fixed_dofs.update((2 * ix[n], 2 * ix[n] + 1))
    free = np.array([k for k in range(2 * len(nids)) if k not in fixed_dofs], dtype=np.int64)

    # Reconstruct step-3 equilibrium against step-2 lower bound & committed GP history
    r_s3, _, ru_s3, _, _ = gf._assemble_monolithic(mod, u3, d3, lam3, d2, hq2, ht2, free, pidx, include_kdu=False)
    s3_res_inf = float(np.max(np.abs(r_s3)))
    rp_nid = int(nsets["N_RP"][0])
    s3_u2 = float(u3[ix[rp_nid], 1])
    s3_rf2 = sum(float(ru_s3[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
    s3_tip = float(_compute_tip(d3, ix, nodes, quads, tris)["tip_x_mm"])
    hq3_check, ht3_check = gf._update_h_trial(mod, u3, hq2, ht2)
    h3_diff = float(max(np.max(np.abs(hq3 - hq3_check)), np.max(np.abs(ht3 - ht3_check))))
    assert s3_res_inf < RESIDUAL_TOL
    assert h3_diff == 0.0
    assert abs(s3_u2 - EXPECTED_STEP3_U2_MM) < 1.0e-15
    assert abs(s3_rf2 - EXPECTED_STEP3_RF2_KN) < 1.0e-12
    assert abs(s3_tip - EXPECTED_STEP3_TIP_X_MM) < 1.0e-12
    assert np.min(d3[pidx] - d2[pidx]) >= -1.0e-7

    step3_diag = json.loads(step3_diag_path.read_text(encoding="utf-8"))
    cum_work_through_step3 = float(step3_diag["cumulative_hold_to_substep3"]["cumulative_signed_rp_work_kNmm"])

    prov = {
        "handoff_id": "HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001",
        "validated_review_sha256": EXPECTED_REVIEW_SHA256,
        "step3_donor_archive": str(step3_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "step3_donor_sha256": EXPECTED_STEP3_SHA256,
        "step2_predecessor_archive": str(step2_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "step2_predecessor_sha256": EXPECTED_STEP2_SHA256,
        "mesh_input_path": str(Path(v.INP_PATH).relative_to(REPO_ROOT)).replace("\\", "/"),
        "mesh_input_sha256": EXPECTED_INP_SHA256,
        "uel_source_path": str(Path(v.UEL_PATH).relative_to(REPO_ROOT)).replace("\\", "/"),
        "uel_source_sha256": EXPECTED_UEL_SHA256,
        "single_step_reference_sha256": EXPECTED_SINGLE_STEP_SHA256,
        "props_mat": list(EXPECTED_PROPS_MAT),
        "reconstructed_step3_residual_inf": s3_res_inf,
        "reconstructed_step3_history_max_diff": h3_diff,
        "reconstructed_step3_u2_mm": s3_u2,
        "reconstructed_step3_rf2_kN": s3_rf2,
        "reconstructed_step3_tip_x_mm": s3_tip,
        "step3_e_total_kNmm": EXPECTED_STEP3_E_TOTAL_KNMM,
        "cumulative_work_through_step3_kNmm": cum_work_through_step3,
        "pbs_submissions_consumed": 0,
        "cumulative_pbs_submissions": 133,
    }
    prov_path.write_text(json.dumps(prov, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    out = {
        "handoff_id": "HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001",
        "script": "scripts/validation/continue_1427382_substeps4_5.py",
        "evidence_directory": str(OUT_EV_DIR.relative_to(REPO_ROOT)).replace("\\", "/"),
        "pbs_submissions": 0,
        "cumulative_pbs_submissions": 133,
        "steps": [],
        "status": "RUNNING",
        "outcome_classification": None,
    }
    pdas_all = {"steps": []}

    def save_all():
        trace_path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        pdas_path.write_text(json.dumps(pdas_all, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    run_start = time.monotonic()
    try:
        # Substep 4
        s4_rec, s4_pdas, s4_state = _solve_substep(
            4, SUBSTEP_4_U2_MM, u3, d3, lam3, hq3, ht3,
            s3_rf2, s3_u2, EXPECTED_STEP3_E_ELAS_KNMM, EXPECTED_STEP3_E_FRAC_KNMM, EXPECTED_STEP3_E_TOTAL_KNMM,
            cum_work_through_step3, mod, nodes, quads, tris, nsets, free, pidx, run_start, save_all
        )
        out["steps"].append(s4_rec)
        pdas_all["steps"].append(s4_pdas)
        save_all()

        if s4_state is None:
            out["status"] = s4_rec["status"]
            out["outcome_classification"] = s4_rec["outcome_classification"]
        else:
            # Substep 5
            s5_rec, s5_pdas, s5_state = _solve_substep(
                5, SUBSTEP_5_U2_MM,
                s4_state["u"], s4_state["d"], s4_state["lam"], s4_state["hq"], s4_state["ht"],
                s4_state["rf2_kN"], SUBSTEP_4_U2_MM,
                s4_state["e_elas"], s4_state["e_frac"], s4_state["e_total"],
                s4_state["cum_work"], mod, nodes, quads, tris, nsets, free, pidx, run_start, save_all
            )
            out["steps"].append(s5_rec)
            pdas_all["steps"].append(s5_pdas)
            save_all()

            if s5_state is None:
                out["status"] = s5_rec["status"]
                out["outcome_classification"] = s5_rec["outcome_classification"]
            else:
                cmp_res = _endpoint_comparison(
                    s5_state, s5_rec, s4_state["d"], mod, nodes, quads, tris, nsets, free, pidx
                )
                cmp_path.write_text(json.dumps(cmp_res, indent=2, allow_nan=False) + "\n", encoding="utf-8")
                out["endpoint_comparison_file"] = str(cmp_path.relative_to(REPO_ROOT)).replace("\\", "/")
                out["endpoint_comparison_summary"] = {
                    "rf2_diff_kN": cmp_res["reaction"]["abs_diff_kN"],
                    "rf2_rel_diff_pct": cmp_res["reaction"]["rel_diff_pct"],
                    "max_abs_nodal_damage_diff": cmp_res["damage"]["max_abs_nodal_diff"],
                    "vol_weighted_rms_damage_diff_full": cmp_res["damage"]["vol_weighted_rms_diff_full_domain"],
                    "vol_weighted_rms_damage_diff_window": cmp_res["damage"]["vol_weighted_rms_diff_crack_window_11_17_68_72"],
                    "tip_diff_mm": cmp_res["connected_front"]["tip_diff_mm"],
                    "e_total_rel_diff_pct": cmp_res["energy"]["rel_e_total_diff_pct"],
                    "all_screens_pass": cmp_res["all_screens_pass"],
                }
                if cmp_res["all_screens_pass"]:
                    out["status"] = "FIVE_SUBSTEPS_COMPLETE_ENDPOINT_CONSISTENT_PENDING_REVIEW"
                    out["outcome_classification"] = "OUTCOME_A"
                else:
                    out["status"] = "FIVE_SUBSTEPS_COMPLETE_ENDPOINT_DIFFERS_PENDING_REVIEW"
                    out["outcome_classification"] = "OUTCOME_B"
    except Exception as exc:
        out["status"] = "EXCEPTION"
        out["error"] = repr(exc)
        raise
    finally:
        out["total_elapsed_seconds"] = time.monotonic() - run_start
        save_all()
        print("FINAL_RESULT", out["status"], "OUTCOME", out.get("outcome_classification"), "ELAPSED", round(out["total_elapsed_seconds"], 2), flush=True)


if __name__ == "__main__":
    main()
