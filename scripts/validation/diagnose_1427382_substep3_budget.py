# -*- coding: utf-8 -*-
"""
Bounded zero-PBS third-substep Newton-budget diagnostic (HND-METHODC-CASE3-1427382-SUBSTEP-20261210-001).

Replays substep 3 (target U2 = 0.045436140991636376 mm) exclusively from the
authenticated substep-2 archive continuity_1427382_step_02.npz (U2 = 0.045336140991636376 mm),
preserving identical constitutive equations, PDAS complementarity, strict residual-decrease
backtracking (alpha = 1 .. 1/256), and 1e-12 coupled residual tolerance while extending the
maximum accepted Newton corrections from 40 to 60 with explicit convergence evaluation after
the final allowed correction.

Outputs are isolated in results/validation/evidence_stage_n3_1427382_substep3_budget_diag/.
Never modifies the original five-substep evidence, production deck, or frozen UEL.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
import json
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
DIAG_EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"

EXPECTED_STEP2_SHA256 = "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F"
EXPECTED_STEP1_SHA256 = "0AF0C90ADF18C9A6E213C6EEE509FE8B21ACD10132A82AE236897BE40FD653AB"
EXPECTED_INP_SHA256 = "7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
EXPECTED_PRIOR_JSON_SHA256 = "037F25393229094709B226800496EAA262DA8764BE8A80A67547D8FF4B8750D7"
EXPECTED_PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)

EXPECTED_DONOR_U2_MM = 0.045336140991636376
EXPECTED_DONOR_RF2_KN = 3.042129867042863
EXPECTED_DONOR_TIP_X_MM = 14.43252325
TARGET_U2_MM = 0.045436140991636376
DELTA_U2_MM = 0.0001
MAX_ACCEPTED_CORRECTIONS = 60
MAX_BACKTRACK_HALVINGS = 8
RESIDUAL_TOL = 1.0e-12
MAX_WALLTIME_SECONDS = 15.0 * 60.0

HOLD_U2_MM = 0.045136140991636375
HOLD_RF2_KN = 3.0367920504152033
HOLD_E_ELAS_KNMM = 0.06853453707491125
HOLD_E_FRAC_KNMM = 0.013774044825678573
HOLD_E_TOTAL_KNMM = 0.08230858190058982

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


def main():
    DIAG_EV_DIR.mkdir(parents=True, exist_ok=True)
    diag_path = DIAG_EV_DIR / "substep3_budget_1427382_diagnostic.json"
    prov_path = DIAG_EV_DIR / "substep3_budget_1427382_provenance.json"
    pdas_path = DIAG_EV_DIR / "substep3_budget_1427382_pdas_and_gp_diagnostics.json"
    cand_path = DIAG_EV_DIR / "substep3_budget_1427382_candidate.npz"

    donor_path = PRIOR_EV_DIR / "continuity_1427382_step_02.npz"
    step1_path = PRIOR_EV_DIR / "continuity_1427382_step_01.npz"
    prior_json_path = PRIOR_EV_DIR / "continuity_1427382_five_substeps.json"

    # 1. Authenticate input files & prior evidence before any solve
    actual_step2_sha = _sha256_file(donor_path)
    actual_step1_sha = _sha256_file(step1_path)
    actual_inp_sha = _sha256_file(v.INP_PATH)
    actual_uel_sha = _sha256_file(v.UEL_PATH)
    actual_prior_sha = _sha256_file(prior_json_path)

    assert actual_step2_sha == EXPECTED_STEP2_SHA256, "step_02 SHA mismatch: %s" % actual_step2_sha
    assert actual_step1_sha == EXPECTED_STEP1_SHA256, "step_01 SHA mismatch: %s" % actual_step1_sha
    assert actual_inp_sha == EXPECTED_INP_SHA256, "INP SHA mismatch: %s" % actual_inp_sha
    assert actual_uel_sha == EXPECTED_UEL_SHA256, "UEL SHA mismatch: %s" % actual_uel_sha
    assert actual_prior_sha == EXPECTED_PRIOR_JSON_SHA256, "prior JSON SHA mismatch: %s" % actual_prior_sha
    assert tuple(float(x) for x in v.pr.PROPS_MAT) == EXPECTED_PROPS_MAT

    prior = json.loads(prior_json_path.read_text(encoding="utf-8"))
    assert prior["status"] == "FAIL_NEWTON_ITERATION_LIMIT" and len(prior["steps"]) == 3
    old_iters = prior["steps"][2]["iterations"]
    assert len(old_iters) == 40 and all("accepted_alpha" in x for x in old_iters)

    m = v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
    nodes, quads, tris, nsets = m["nodes"], m["quads"], m["tris"], m["nsets"]
    mod = v.pr.build_sparse_model(nodes, quads, tris, nsets, v.pr.PROPS_MAT)
    nids, ix, pidx = mod["all_nids"], mod["nid_to_idx"], mod["phase_idx"]
    phase_nids = np.array(mod["phase_nids"], dtype=np.int64)

    z = np.load(donor_path)
    assert np.array_equal(z["all_nids"], nids)
    u_comm = z["u"].copy()
    d_comm = z["d"].copy()
    lam_comm = z["lam"].copy()
    hq_comm = z["hq"].copy()
    ht_comm = z["ht"].copy()
    lb_comm = d_comm.copy()

    assert u_comm.shape == (len(nids), 2) and d_comm.shape == lam_comm.shape == (len(nids),)
    assert hq_comm.shape == (len(mod["q_eids"]), 4) and ht_comm.shape == (len(mod["t_eids"]),)
    assert all(np.all(np.isfinite(a)) for a in (u_comm, d_comm, lam_comm, hq_comm, ht_comm))

    rp_nid = int(nsets["N_RP"][0])
    assert abs(float(u_comm[ix[rp_nid], 1]) - EXPECTED_DONOR_U2_MM) < 1.0e-15
    assert np.allclose(
        [u_comm[ix[n], 1] for n in nsets["N_UPPER_HOLE"]],
        EXPECTED_DONOR_U2_MM,
        rtol=0.0,
        atol=1.0e-15,
    )

    fixed_dofs = set()
    for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
        for n in nsets[s]:
            fixed_dofs.update((2 * ix[n], 2 * ix[n] + 1))
    free = np.array([k for k in range(2 * len(nids)) if k not in fixed_dofs], dtype=np.int64)
    nf = len(free)
    npd = len(pidx)

    # Verify starting equilibrium & physical observables of authenticated step-2 state
    z1 = np.load(step1_path)
    lb_step1 = z1["d"].copy()
    r_s2, _, ru_s2, _, _ = gf._assemble_monolithic(mod, u_comm, d_comm, lam_comm, lb_step1, hq_comm, ht_comm, free, pidx, include_kdu=False)
    s2_res_inf = float(np.max(np.abs(r_s2)))
    s2_rf2 = sum(float(ru_s2[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
    s2_tip_info = _compute_tip(d_comm, ix, nodes, quads, tris)
    s2_tip_x = float(s2_tip_info["tip_x_mm"])
    assert s2_res_inf < 1.0e-12, "step_02 residual not equilibrated: %g" % s2_res_inf
    assert abs(s2_rf2 - EXPECTED_DONOR_RF2_KN) < 1.0e-12, "step_02 RF2 mismatch: %g" % s2_rf2
    assert abs(s2_tip_x - EXPECTED_DONOR_TIP_X_MM) < 1.0e-12, "step_02 tip mismatch: %g" % s2_tip_x

    s2_active_av = _active_codes(d_comm, lam_comm, lb_comm, pidx)
    s2_active_counts = _active_counts(s2_active_av)

    committed_hash_before = _sha256_arrays([
        ("u_comm", u_comm),
        ("d_comm", d_comm),
        ("lam_comm", lam_comm),
        ("lb_comm", lb_comm),
        ("hq_comm", hq_comm),
        ("ht_comm", ht_comm),
    ])

    prov = {
        "handoff_id": "HND-METHODC-CASE3-1427382-SUBSTEP-20261210-001",
        "source_job_id": 1427382,
        "original_checkpoint": "Step-1 Hold increment 1",
        "offline_donor_checkpoint": str(donor_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "offline_donor_sha256": actual_step2_sha,
        "step_01_sha256": actual_step1_sha,
        "prior_five_substeps_json": str(prior_json_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "prior_five_substeps_sha256": actual_prior_sha,
        "mesh_input_path": str(Path(v.INP_PATH).relative_to(REPO_ROOT)).replace("\\", "/"),
        "mesh_input_sha256": actual_inp_sha,
        "uel_source_path": str(Path(v.UEL_PATH).relative_to(REPO_ROOT)).replace("\\", "/"),
        "uel_source_sha256": actual_uel_sha,
        "props_mat": list(EXPECTED_PROPS_MAT),
        "node_count": int(len(nids)),
        "phase_node_count": int(npd),
        "quad_element_count": int(len(mod["q_eids"])),
        "tri_element_count": int(len(mod["t_eids"])),
        "gp_count": int(4 * len(mod["q_eids"]) + len(mod["t_eids"])),
        "gp_order": "same sparse-model element and quadrature order as donor-generating code; shapes and node IDs verified",
        "donor_verified_u2_mm": float(u_comm[ix[rp_nid], 1]),
        "donor_verified_residual_inf": s2_res_inf,
        "donor_verified_rf2_kN": s2_rf2,
        "donor_verified_connected_tip_x_mm": s2_tip_x,
        "donor_verified_active_set": s2_active_counts,
        "donor_step2_energies_kNmm": {
            "e_elas": prior["steps"][1]["seven_residuals"]["e_elas_kNmm"],
            "e_frac": prior["steps"][1]["seven_residuals"]["e_frac_kNmm"],
            "e_total": prior["steps"][1]["seven_residuals"]["e_total_kNmm"],
        },
        "committed_snapshot_arrays_sha256": committed_hash_before,
        "pbs_submissions_consumed": 0,
        "cumulative_pbs_submissions": 133,
    }
    prov_path.write_text(json.dumps(prov, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    # 2. Initialize mutable working arrays for Substep 3
    u = u_comm.copy()
    d = d_comm.copy()
    lam = lam_comm.copy()
    for n in nsets["N_UPPER_HOLE"]:
        u[ix[n], 1] = TARGET_U2_MM
    u[ix[rp_nid], 1] = TARGET_U2_MM

    out = {
        "handoff_id": "HND-METHODC-CASE3-1427382-SUBSTEP-20261210-001",
        "diagnostic_script": "scripts/validation/diagnose_1427382_substep3_budget.py",
        "evidence_directory": str(DIAG_EV_DIR.relative_to(REPO_ROOT)).replace("\\", "/"),
        "donor_checkpoint": prov["offline_donor_checkpoint"],
        "donor_sha256": actual_step2_sha,
        "mesh_input_sha256": actual_inp_sha,
        "uel_source_sha256": actual_uel_sha,
        "committed_snapshot_arrays_sha256_before": committed_hash_before,
        "donor_u2_mm": EXPECTED_DONOR_U2_MM,
        "target_u2_mm": TARGET_U2_MM,
        "delta_u2_mm": DELTA_U2_MM,
        "pbs_submissions": 0,
        "cumulative_pbs_submissions": 133,
        "max_accepted_corrections": MAX_ACCEPTED_CORRECTIONS,
        "max_backtracking_halvings": MAX_BACKTRACK_HALVINGS,
        "residual_tol": RESIDUAL_TOL,
        "replay_strict_tolerance": "abs <= 1e-12 + 1e-10 * abs(ref), exact accepted_alpha",
        "replay_screening_rule": "abs <= 1e-12 or rel <= 1e-4",
        "iterations": [],
        "status": "RUNNING",
        "outcome_classification": None,
        "rollback_checks": 0,
        "rejected_trial_count": 0,
        "rejected_working_state_mutation_failures": 0,
        "committed_state_immutability_failures": 0,
    }

    pdas_log = {
        "step2_active_counts": s2_active_counts,
        "evaluations": [],
        "switching_nodes_after_iter30_and_small_changes": [],
    }

    def save_diag():
        diag_path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    def assemble(uu, dd, ll, jac):
        return gf._assemble_monolithic(mod, uu, dd, ll, lb_comm, hq_comm, ht_comm, free, pidx, include_kdu=jac)

    start = time.monotonic()
    prev_av = None
    max_abs_replay_diff = 0.0
    max_rel_replay_diff = 0.0
    all_alpha_matched = True

    try:
        for corrections in range(MAX_ACCEPTED_CORRECTIONS + 1):
            elapsed_now = time.monotonic() - start
            if elapsed_now > MAX_WALLTIME_SECONDS:
                out["status"] = "FAIL_WALLTIME_LIMIT"
                break

            r, J, ru, rd, phi = assemble(u, d, lam, True)
            norm = float(np.max(np.abs(r)))
            mech_inf = float(np.max(np.abs(r[:nf])))
            phase_inf = float(np.max(np.abs(r[nf : nf + npd])))
            comp_inf = float(np.max(np.abs(r[nf + npd :])))

            av = _active_codes(d, lam, lb_comm, pidx)
            counts = _active_counts(av)
            trans_counts, trans_nodes = _transition_breakdown(prev_av, av, phase_nids)

            # Read-only GP history activation count (without mutating hq_comm/ht_comm)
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
            out["iterations"].append(row)

            pdas_entry = {
                "evaluation": corrections + 1,
                "accepted_corrections": corrections,
                "active_counts": counts,
                "changes_since_previous": row["active_changes_since_previous"],
                "transition_counts": trans_counts,
                "gp_history_trial_activated_count": gp_act_q + gp_act_t,
            }
            pdas_log["evaluations"].append(pdas_entry)
            if trans_nodes and (corrections >= 29 or len(trans_nodes) <= 100):
                pdas_log["switching_nodes_after_iter30_and_small_changes"].append({
                    "evaluation": corrections + 1,
                    "accepted_corrections": corrections,
                    "transitions": [
                        {"nid": nid, "from": STATE_NAMES[fc], "to": STATE_NAMES[tc]}
                        for nid, fc, tc in trans_nodes
                    ],
                })
            prev_av = av

            if corrections < 40:
                ref = float(old_iters[corrections]["residual_inf"])
                abs_diff = abs(norm - ref)
                rel_diff = abs_diff / abs(ref) if ref != 0.0 else 0.0
                max_abs_replay_diff = max(max_abs_replay_diff, abs_diff)
                max_rel_replay_diff = max(max_rel_replay_diff, rel_diff)
                row["original_residual_inf"] = ref
                row["replay_abs_diff"] = abs_diff
                row["replay_rel_diff"] = rel_diff
                if abs_diff > 1.0e-12 + 1.0e-10 * abs(ref):
                    out["status"] = "FAIL_REPLAY_RESIDUAL_MISMATCH"
                    break

            save_diag()
            print("EVAL %2d (corr=%2d) RES=%0.6e MECH=%0.3e PHASE=%0.3e COMP=%0.3e" % (
                corrections + 1, corrections, norm, mech_inf, phase_inf, comp_inf
            ), flush=True)

            if norm < RESIDUAL_TOL:
                if corrections < 40:
                    out["status"] = "FAIL_REPLAY_EARLY_CONVERGENCE"
                else:
                    out["status"] = "CONVERGED"
                break

            if corrections == MAX_ACCEPTED_CORRECTIONS:
                out["status"] = "FAIL_CORRECTION_LIMIT"
                break

            delta = spla.spsolve(J, -r)
            if not np.all(np.isfinite(delta)):
                out["status"] = "FAIL_NONFINITE_NEWTON_STEP"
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
                    out["committed_state_immutability_failures"] += 1
                    raise AssertionError("Committed snapshot mutated during line search!")

                out["rollback_checks"] += 1
                is_accept = bool(np.isfinite(trial) and (trial < norm or trial < RESIDUAL_TOL))
                if not is_accept:
                    out["rejected_trial_count"] += 1
                    working_after_reject = _sha256_arrays([("u", u), ("d", d), ("lam", lam)])
                    if working_after_reject != working_before_ls_hash:
                        out["rejected_working_state_mutation_failures"] += 1
                        raise AssertionError("Working state mutated on rejected trial!")

                row["trials"].append({
                    "halvings": halves,
                    "alpha": alpha,
                    "residual_inf": trial if np.isfinite(trial) else None,
                    "accepted": is_accept,
                })

                if is_accept:
                    if corrections < 40:
                        orig_alpha = float(old_iters[corrections]["accepted_alpha"])
                        if alpha != orig_alpha:
                            all_alpha_matched = False
                            out["status"] = "FAIL_REPLAY_ALPHA_MISMATCH"
                            break
                        orig_trial = float(old_iters[corrections]["trials"][-1]["residual_inf"])
                        t_abs = abs(trial - orig_trial)
                        t_rel = t_abs / abs(orig_trial) if orig_trial != 0.0 else 0.0
                        max_abs_replay_diff = max(max_abs_replay_diff, t_abs)
                        max_rel_replay_diff = max(max_rel_replay_diff, t_rel)
                        if t_abs > 1.0e-12 + 1.0e-10 * abs(orig_trial):
                            out["status"] = "FAIL_REPLAY_TRIAL_MISMATCH"
                            break
                    u, d, lam = ut, dt, lt
                    row["accepted_alpha"] = alpha
                    row["line_search_trial_count"] = len(row["trials"])
                    row["accepted_correction_inf"] = float(alpha * row["newton_step_inf"])
                    row["accepted_correction_l2"] = float(alpha * row["newton_step_l2"])
                    accepted = True
                    break

            save_diag()
            if not accepted:
                if out["status"] == "RUNNING":
                    out["status"] = "FAIL_LINE_SEARCH_NO_DECREASE"
                break

        out["replayed_original_corrections"] = sum("accepted_alpha" in x for x in out["iterations"][:40])
        out["total_accepted_corrections"] = sum("accepted_alpha" in x for x in out["iterations"])
        out["replay_comparison"] = {
            "replayed_original_corrections": out["replayed_original_corrections"],
            "all_accepted_alpha_matched": all_alpha_matched,
            "max_abs_residual_diff": max_abs_replay_diff,
            "max_rel_residual_diff": max_rel_replay_diff,
            "passes_screening_rule": bool(
                out["replayed_original_corrections"] == 40
                and all_alpha_matched
                and (max_abs_replay_diff <= 1.0e-12 or max_rel_replay_diff <= 1.0e-4)
            ),
        }

        committed_hash_after = _sha256_arrays([
            ("u_comm", u_comm),
            ("d_comm", d_comm),
            ("lam_comm", lam_comm),
            ("lb_comm", lb_comm),
            ("hq_comm", hq_comm),
            ("ht_comm", ht_comm),
        ])
        out["committed_snapshot_arrays_sha256_after"] = committed_hash_after
        assert committed_hash_after == committed_hash_before, "Committed snapshot hash changed!"

        if out["status"] == "CONVERGED":
            r, _, ru, rd, phi = assemble(u, d, lam, False)
            rf = {int(n): (0.0, 0.0) for n in nids}
            for n in nsets["N_LOWER_HOLE"]:
                rf[n] = (float(ru[2 * ix[n]]), float(ru[2 * ix[n] + 1]))
            for n in nsets["N_UPPER_HOLE"]:
                rf[n] = (float(ru[2 * ix[n]]), 0.0)
            rf2 = sum(float(ru[2 * ix[n] + 1]) for n in nsets["N_UPPER_HOLE"])
            rf[rp_nid] = (0.0, rf2)

            q_new, t_new = gf._update_h_trial(mod, u, hq_comm, ht_comm)
            assert _sha256_arrays([
                ("u_comm", u_comm),
                ("d_comm", d_comm),
                ("lam_comm", lam_comm),
                ("lb_comm", lb_comm),
                ("hq_comm", hq_comm),
                ("ht_comm", ht_comm),
            ]) == committed_hash_before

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
            max_coords = [float(nodes[max_nid][0]), float(nodes[max_nid][1])]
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

            prev_step = prior["steps"][1]
            prev_res = prev_step["seven_residuals"]
            prev_e_elas = float(prev_res["e_elas_kNmm"])
            prev_e_frac = float(prev_res["e_frac_kNmm"])
            prev_e_tot = float(prev_res["e_total_kNmm"])

            e_elas = float(audit["e_elas_kNmm"])
            e_frac = float(audit["e_frac_kNmm"])
            e_tot = float(audit["e_total_kNmm"])

            de_elas = e_elas - prev_e_elas
            de_frac = e_frac - prev_e_frac
            de_tot = e_tot - prev_e_tot
            rp_work = 0.5 * (float(prev_step["rf2_kN"]) + rf2) * (TARGET_U2_MM - float(prev_step["target_u2_mm"]))
            defect = rp_work - de_tot

            cum_work = sum(float(s["signed_rp_work_kNmm"]) for s in prior["steps"][:2]) + rp_work
            cum_de_elas = e_elas - HOLD_E_ELAS_KNMM
            cum_de_frac = e_frac - HOLD_E_FRAC_KNMM
            cum_de_tot = e_tot - HOLD_E_TOTAL_KNMM
            cum_defect = cum_work - cum_de_tot

            cand_av = _active_codes(d, lam, lb_comm, pidx)
            cand_active_counts = _active_counts(cand_av)
            s2_to_s3_trans, s2_to_s3_nodes = _transition_breakdown(s2_active_av, cand_av, phase_nids)

            u2_rp_err = abs(float(u[ix[rp_nid], 1]) - TARGET_U2_MM)
            u2_upper_err = max(abs(float(u[ix[n], 1]) - TARGET_U2_MM) for n in nsets["N_UPPER_HOLE"])
            positive_rf2 = rf2 > 0.0

            audit_gates_ok = bool(
                audit["pass"]
                and float(np.min(growth)) >= -1.0e-7
                and hist_min >= -1.0e-7
                and u2_rp_err <= 1.0e-15
                and u2_upper_err <= 1.0e-15
                and positive_rf2
                and out["committed_state_immutability_failures"] == 0
                and out["rejected_working_state_mutation_failures"] == 0
            )
            jump_flag = bool(float(np.max(growth)) > 0.1 or (after_tip - before_tip) > 0.1)

            out.update(
                seven_residuals=qa.compact_7res(audit),
                audit_pass=bool(audit["pass"]),
                all_mandatory_gates_pass=audit_gates_ok,
                target_u2_rp_err_mm=u2_rp_err,
                target_u2_upper_err_mm=u2_upper_err,
                rf2_kN=rf2,
                rf2_change_vs_step2_kN=rf2 - float(prev_step["rf2_kN"]),
                min_damage_change=float(np.min(growth)),
                min_damage_change_node_id=min_nid,
                max_damage_change=float(np.max(growth)),
                max_damage_change_node_id=max_nid,
                max_damage_change_coords_mm=max_coords,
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
                step2_active_set=s2_active_counts,
                candidate_active_set=cand_active_counts,
                step2_to_candidate_active_transitions=s2_to_s3_trans,
                step2_to_candidate_switching_node_count=len(s2_to_s3_nodes),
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
                cumulative_hold_to_substep3={
                    "starting_hold_u2_mm": HOLD_U2_MM,
                    "starting_hold_rf2_kN": HOLD_RF2_KN,
                    "starting_hold_e_elas_kNmm": HOLD_E_ELAS_KNMM,
                    "starting_hold_e_frac_kNmm": HOLD_E_FRAC_KNMM,
                    "starting_hold_e_total_kNmm": HOLD_E_TOTAL_KNMM,
                    "starting_step2_u2_mm": EXPECTED_DONOR_U2_MM,
                    "starting_step2_rf2_kN": float(prev_step["rf2_kN"]),
                    "starting_step2_e_elas_kNmm": prev_e_elas,
                    "starting_step2_e_frac_kNmm": prev_e_frac,
                    "starting_step2_e_total_kNmm": prev_e_tot,
                    "cumulative_signed_rp_work_kNmm": float(cum_work),
                    "cumulative_elastic_energy_change_kNmm": float(cum_de_elas),
                    "cumulative_fracture_energy_change_kNmm": float(cum_de_frac),
                    "cumulative_total_energy_change_kNmm": float(cum_de_tot),
                    "cumulative_energy_defect_kNmm": float(cum_defect),
                    "cumulative_relative_energy_defect_vs_work_pct": float(100.0 * cum_defect / cum_work),
                    "cumulative_relative_energy_defect_vs_de_pct": float(100.0 * cum_defect / cum_de_tot),
                },
                jump_flag=jump_flag,
                jump_flag_thresholds={"max_nodal_damage_increase": 0.1, "connected_front_advance_mm": 0.1},
                qualification="GP law evaluated with same implementation; RP work assumes all external work channels; diagnostic is not an approved continuation checkpoint.",
            )

            pdas_log["step2_to_candidate_switching_nodes"] = [
                {"nid": nid, "from": STATE_NAMES[fc], "to": STATE_NAMES[tc]}
                for nid, fc, tc in s2_to_s3_nodes
            ]

            if not audit_gates_ok:
                out["status"] = "FAIL_FULL_AUDIT"
                out["outcome_classification"] = "OUTCOME_C"
                # Restore working arrays to committed donor state on gate failure
                u = u_comm.copy()
                d = d_comm.copy()
                lam = lam_comm.copy()
                out["working_state_restored_sha256"] = _sha256_arrays([("u", u), ("d", d), ("lam", lam)])
            else:
                np.savez_compressed(
                    cand_path,
                    all_nids=np.array(nids),
                    u=u,
                    d=d,
                    lam=lam,
                    hq=q_new,
                    ht=t_new,
                )
                out["candidate_archive"] = str(cand_path.relative_to(REPO_ROOT)).replace("\\", "/")
                out["candidate_archive_sha256"] = _sha256_file(cand_path)
                if jump_flag:
                    out["status"] = "CONVERGED_CONTINUITY_FLAG_PENDING_REVIEW"
                    out["outcome_classification"] = "OUTCOME_B"
                else:
                    out["status"] = "CONVERGED_DIAGNOSTIC_PENDING_REVIEW"
                    out["outcome_classification"] = "OUTCOME_A"
        else:
            # Terminal non-convergence or replay mismatch: restore working arrays explicitly
            if out["status"] in (
                "FAIL_REPLAY_RESIDUAL_MISMATCH",
                "FAIL_REPLAY_EARLY_CONVERGENCE",
                "FAIL_REPLAY_ALPHA_MISMATCH",
                "FAIL_REPLAY_TRIAL_MISMATCH",
            ):
                out["outcome_classification"] = "OUTCOME_E"
            else:
                out["outcome_classification"] = "OUTCOME_D"
            u = u_comm.copy()
            d = d_comm.copy()
            lam = lam_comm.copy()
            out["working_state_restored_sha256"] = _sha256_arrays([("u", u), ("d", d), ("lam", lam)])

    except Exception as exc:
        out["status"] = "EXCEPTION"
        out["error"] = repr(exc)
        raise
    finally:
        out["elapsed_seconds"] = time.monotonic() - start
        save_diag()
        pdas_path.write_text(json.dumps(pdas_log, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print("RESULT", out["status"], "OUTCOME", out.get("outcome_classification"), "ELAPSED", round(out["elapsed_seconds"], 2), flush=True)


if __name__ == "__main__":
    main()
