# -*- coding: utf-8 -*-
"""Unit tests verifying Case 3 (1427382) Substep-3 extended Newton-budget diagnostic evidence."""

import hashlib
import json
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
DIAG_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def test_original_five_substep_evidence_preserved_unmodified():
    assert _sha256_upper(PRIOR_EV / "continuity_1427382_step_01.npz") == (
        "0AF0C90ADF18C9A6E213C6EEE509FE8B21ACD10132A82AE236897BE40FD653AB"
    )
    assert _sha256_upper(PRIOR_EV / "continuity_1427382_step_02.npz") == (
        "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F"
    )
    assert _sha256_upper(PRIOR_EV / "continuity_1427382_five_substeps.json") == (
        "037F25393229094709B226800496EAA262DA8764BE8A80A67547D8FF4B8750D7"
    )
    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    assert prior["status"] == "FAIL_NEWTON_ITERATION_LIMIT"
    assert len(prior["steps"]) == 3


def test_substep3_budget_provenance_and_replay_gate():
    prov = json.loads((DIAG_EV / "substep3_budget_1427382_provenance.json").read_text(encoding="utf-8"))
    assert prov["handoff_id"] == "HND-METHODC-CASE3-1427382-SUBSTEP-20261210-001"
    assert prov["offline_donor_sha256"] == "02E84E7F858FDCD58388608594F67824A0FFB601BD9DB501002041A42C53C80F"
    assert prov["mesh_input_sha256"] == "7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47"
    assert prov["uel_source_sha256"] == "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
    assert prov["pbs_submissions_consumed"] == 0
    assert prov["cumulative_pbs_submissions"] == 133
    assert abs(prov["donor_verified_u2_mm"] - 0.045336140991636376) < 1.0e-15
    assert abs(prov["donor_verified_rf2_kN"] - 3.042129867042863) < 1.0e-12
    assert abs(prov["donor_verified_connected_tip_x_mm"] - 14.43252325) < 1.0e-12
    assert prov["donor_verified_residual_inf"] < 1.0e-12

    diag = json.loads((DIAG_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    replay = diag["replay_comparison"]
    assert replay["replayed_original_corrections"] == 40
    assert replay["all_accepted_alpha_matched"] is True
    assert replay["max_abs_residual_diff"] == 0.0
    assert replay["max_rel_residual_diff"] == 0.0
    assert replay["passes_screening_rule"] is True


def test_substep3_budget_convergence_audits_and_outcome_a():
    diag = json.loads((DIAG_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    assert diag["status"] == "CONVERGED_DIAGNOSTIC_PENDING_REVIEW"
    assert diag["outcome_classification"] == "OUTCOME_A"
    assert diag["pbs_submissions"] == 0
    assert diag["cumulative_pbs_submissions"] == 133
    assert diag["total_accepted_corrections"] == 41
    assert len(diag["iterations"]) == 42

    final_eval = diag["iterations"][-1]
    assert final_eval["accepted_corrections"] == 41
    assert final_eval["residual_inf"] < 1.0e-12
    assert diag["committed_snapshot_arrays_sha256_before"] == diag["committed_snapshot_arrays_sha256_after"]
    assert diag["committed_state_immutability_failures"] == 0
    assert diag["rejected_working_state_mutation_failures"] == 0
    assert diag["rollback_checks"] == 200

    assert diag["audit_pass"] is True
    assert diag["all_mandatory_gates_pass"] is True
    assert diag["seven_residuals"]["pass"] is True
    assert diag["min_damage_change"] >= -1.0e-7
    assert diag["history_min_change"] >= 0.0
    assert diag["rf2_kN"] > 0.0
    assert diag["target_u2_rp_err_mm"] <= 1.0e-15
    assert diag["target_u2_upper_err_mm"] <= 1.0e-15
    assert diag["max_damage_change"] <= 0.1
    assert diag["front_advance_mm"] <= 0.1
    assert diag["jump_flag"] is False

    cand_path = REPO_ROOT / diag["candidate_archive"]
    assert cand_path.is_file()
    assert _sha256_upper(cand_path) == diag["candidate_archive_sha256"]
    z_cand = np.load(cand_path)
    z_s2 = np.load(PRIOR_EV / "continuity_1427382_step_02.npz")
    assert np.array_equal(z_cand["all_nids"], z_s2["all_nids"])
    assert np.min(z_cand["d"] - z_s2["d"]) >= -1.0e-7
    assert np.min(z_cand["hq"] - z_s2["hq"]) >= 0.0
    assert np.min(z_cand["ht"] - z_s2["ht"]) >= 0.0


def test_substep3_budget_pdas_and_figures_present():
    pdas = json.loads((DIAG_EV / "substep3_budget_1427382_pdas_and_gp_diagnostics.json").read_text(encoding="utf-8"))
    assert len(pdas["evaluations"]) == 42
    assert pdas["evaluations"][-1]["active_counts"] == {
        "fixed": 39,
        "lower": 1886,
        "upper": 2,
        "free": 9865,
    }
    for name in (
        "fig_1427382_substep3_budget_comparison.png",
        "fig_1427382_substep3_budget_state_03.png",
        "fig_1427382_substep3_budget_convergence_and_pdas.png",
    ):
        p = FIG_DIR / name
        assert p.is_file() and p.stat().st_size > 10000
