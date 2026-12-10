# -*- coding: utf-8 -*-
"""Unit tests verifying Case 3 (1427382) sequential offline Substeps 4-5 and matched-endpoint comparison."""

import hashlib
import json
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def test_predecessor_artifacts_preserved_untouched():
    assert _sha256_upper(STEP3_EV / "substep3_budget_1427382_candidate.npz") == (
        "967D57F85ABBC8EC963F46E5FB4708927817217AE502ED6B24C85C80CB5FDD79"
    )
    assert _sha256_upper(PRIOR_EV / "damped_monolithic_1427382_candidate.npz") == (
        "2200688FE59C222326CEBB9323231741CDDFC2E1F265B75AE15523CD15FB8390"
    )


def test_substeps4_5_provenance_and_step3_reconstruction():
    prov = json.loads((S45_EV / "substeps4_5_1427382_provenance.json").read_text(encoding="utf-8"))
    assert prov["handoff_id"] == "HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001"
    assert prov["pbs_submissions_consumed"] == 0
    assert prov["cumulative_pbs_submissions"] == 133
    assert prov["reconstructed_step3_residual_inf"] < 1.0e-12
    assert prov["reconstructed_step3_history_max_diff"] == 0.0
    assert abs(prov["reconstructed_step3_rf2_kN"] - 3.039035229674233) < 1.0e-12
    assert abs(prov["reconstructed_step3_tip_x_mm"] - 14.500032175) < 1.0e-12


def test_substeps4_5_convergence_audits_and_archives():
    cont = json.loads((S45_EV / "substeps4_5_1427382_continuation.json").read_text(encoding="utf-8"))
    assert cont["status"] == "FIVE_SUBSTEPS_COMPLETE_ENDPOINT_CONSISTENT_PENDING_REVIEW"
    assert cont["outcome_classification"] == "OUTCOME_A"
    assert cont["pbs_submissions"] == 0
    assert cont["cumulative_pbs_submissions"] == 133
    assert len(cont["steps"]) == 2

    z3 = np.load(STEP3_EV / "substep3_budget_1427382_candidate.npz")
    prev_z = z3
    for idx, step in enumerate(cont["steps"], start=4):
        assert step["step"] == idx
        assert step["status"] == "CONVERGED_ACCEPTED_DIAGNOSTIC"
        assert step["outcome_classification"] == "PASS"
        assert step["audit_pass"] is True
        assert step["all_mandatory_gates_pass"] is True
        assert step["seven_residuals"]["pass"] is True
        assert step["iterations"][-1]["residual_inf"] < 1.0e-12
        assert step["min_damage_change"] >= -1.0e-7
        assert step["history_min_change"] >= 0.0
        assert step["rf2_kN"] > 0.0
        assert step["jump_flag"] is False
        assert step["committed_state_immutability_failures"] == 0
        assert step["rejected_working_state_mutation_failures"] == 0
        assert step["committed_snapshot_arrays_sha256_before"] == step["committed_snapshot_arrays_sha256_after"]

        acc_path = REPO_ROOT / step["accepted_archive"]
        assert acc_path.is_file()
        assert _sha256_upper(acc_path) == step["accepted_archive_sha256"]
        z_curr = np.load(acc_path)
        assert np.array_equal(z_curr["all_nids"], prev_z["all_nids"])
        assert np.min(z_curr["d"] - prev_z["d"]) >= -1.0e-7
        assert np.min(z_curr["hq"] - prev_z["hq"]) >= 0.0
        assert np.min(z_curr["ht"] - prev_z["ht"]) >= 0.0
        prev_z = z_curr


def test_matched_endpoint_comparison_and_figures():
    cmp_res = json.loads((S45_EV / "endpoint_comparison_1427382.json").read_text(encoding="utf-8"))
    assert cmp_res["single_step_recomputed_residual_inf"] < 1.0e-12
    assert cmp_res["all_screens_pass"] is True
    assert abs(cmp_res["reaction"]["rel_diff_pct"]) < 0.1
    assert cmp_res["damage"]["max_abs_nodal_diff"] < 0.01
    assert cmp_res["damage"]["vol_weighted_rms_diff_full_domain"] < 0.001
    assert cmp_res["damage"]["vol_weighted_rms_diff_crack_window_11_17_68_72"] < 0.005
    assert abs(cmp_res["connected_front"]["tip_diff_mm"]) < 1.0e-12
    assert abs(cmp_res["energy"]["rel_e_total_diff_pct"]) < 0.01
    assert cmp_res["energy"]["moving_boundary_work_channel_check"]["rp_captures_all_dirichlet_work"] is True

    for name in (
        "fig_1427382_substeps4_5_sequential_damage.png",
        "fig_1427382_substeps4_5_state_05.png",
        "fig_1427382_substeps4_5_endpoint_damage_diff.png",
        "fig_1427382_substeps4_5_load_disp_and_energy.png",
    ):
        p = FIG_DIR / name
        assert p.is_file() and p.stat().st_size > 10000
