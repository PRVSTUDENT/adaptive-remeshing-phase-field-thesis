# -*- coding: utf-8 -*-
"""Unit tests verifying Case 3 (1427382) zero-PBS DC-qual preparation and discrepancy reconciliation."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation import prepare_1427382_dc_qual_candidate as p

EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_dc_qual_prep"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def test_immutable_sources_and_original_figure_untouched():
    verified = p.verify_all_inputs()
    assert len(verified) == len(p.EXPECTED_HASHES)
    orig_fig = FIG_DIR / "fig_1427382_substeps4_5_load_disp_and_energy.png"
    assert orig_fig.is_file()
    assert p.sha256_file(orig_fig).startswith("4DA97F13")


def test_dc_qual_deck_isolated_and_strict_three_line_diff():
    prov = json.loads((EV_DIR / "dc_qual_provenance_and_diff.json").read_text(encoding="utf-8"))
    assert prov["pbs_submissions_consumed"] == 0
    assert prov["cumulative_pbs_submissions"] == 133
    assert prov["offline_nonlinear_solves_executed"] == 0
    assert prov["abaqus_jobs_executed"] == 0
    assert prov["candidate_deck"]["isolated_nonproduction"] is True
    assert prov["candidate_deck"]["production_deck_modified"] is False

    cand_path = REPO_ROOT / prov["candidate_deck"]["path"]
    assert cand_path.is_file()
    assert p.sha256_file(cand_path) == prov["candidate_deck"]["sha256"]

    diff_info = prov["requirement_B_D_semantic_diff_and_identity"]
    assert diff_info["line_count_src"] == 177180
    assert diff_info["line_count_dst"] == 177180
    assert diff_info["changed_line_count"] == 3
    assert [c["line_number"] for c in diff_info["changed_lines"]] == [177158, 177159, 177170]
    assert diff_info["changed_lines"][0]["before"] == "*STATIC, RIKS"
    assert diff_info["changed_lines"][0]["after"] == "*STATIC"
    assert diff_info["changed_lines"][1]["after"] == "0.2, 1.0, 1.0E-08, 0.2"
    assert diff_info["changed_lines"][2]["after"] == "N_RP, 2, 2, 5.000000000000000e-04"
    assert diff_info["mesh_parity"]["nodes_identical"] is True
    assert diff_info["mesh_parity"]["quads_identical"] is True
    assert diff_info["mesh_parity"]["tris_identical"] is True
    assert diff_info["mesh_parity"]["nsets_identical"] is True

    ladder = prov["requirement_A_coordinate_mapping"]["reference_state_ladder"]
    assert len(ladder) == 6
    assert prov["requirement_A_coordinate_mapping"]["double_counting_absent"] is True
    for row in ladder[1:]:
        assert row["u2_mapping_ulp_diff_mm"] <= 1e-16


def test_uel_audit_energy_reconciliation_f1852_and_plan_only():
    ue = json.loads((EV_DIR / "uel_and_energy_static_audit.json").read_text(encoding="utf-8"))
    assert ue["uel_audit"]["uel_modified"] is False
    assert ue["uel_audit"]["compatible_without_modification"] is True
    assert len(ue["uel_audit"]["references_by_variable"]["PARAMS_or_LPF"]) == 2  # declaration only

    disc = ue["reporting_discrepancies_reconciled"]
    assert disc["1_substep4_rollback_counters"]["original_json_truth"]["rollback_checks"] == 22
    assert disc["1_substep4_rollback_counters"]["original_json_truth"]["rejected_trial_count"] == 12
    assert abs(disc["2_substep4_5_walltimes"]["substep4_solve_elapsed_seconds"] - 17.218818) < 1e-5
    assert abs(disc["2_substep4_5_walltimes"]["substep5_solve_elapsed_seconds"] - 9.5538435) < 1e-5
    assert abs(disc["2_substep4_5_walltimes"]["script_total_elapsed_seconds"] - 28.4081194) < 1e-5
    assert (REPO_ROOT / disc["3_energy_plot_units"]["corrected_figure_created"]).is_file()
    assert disc["4_energy_interpretation_wording"]["reconciled"] is True

    f18 = json.loads((EV_DIR / "f1852_adaptive_readiness_audit.json").read_text(encoding="utf-8"))
    assert f18["original_769_halo_membership_status"] == "MISSING"
    assert f18["no_corridor_seeding"] is True
    assert f18["step5_state"]["selected_driver_no_halo"] == "CONSTRUCTED_DAMAGE_ENVELOPE"

    plan = json.loads((EV_DIR / "dc_qual_execution_plan_only.json").read_text(encoding="utf-8"))
    assert plan["plan_status"] == "PLAN_ONLY_NOT_EXECUTION_AUTHORIZATION"
    assert plan["execution_authorized_now"] is False
    assert plan["pbs_submissions_consumed"] == 0
    assert plan["cumulative_pbs_submissions"] == 133
    assert plan["requested_prospective_pbs_budget"] == 1
    assert plan["job"]["cpus"] == 1


def test_option_a_manifest_and_uel_thread_safety_audit():
    audit_path = EV_DIR / "uel_shared_state_thread_safety_audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["uel_modified"] is False
    assert audit["uel_sha256"] == "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"
    assert audit["hazard_analysis"]["smp_multithread_safety"] == "NOT_SMP_SAFE"
    assert audit["hazard_analysis"]["mpi_domain_decomposition_safety"] == "NOT_MPI_SAFE"
    assert audit["explicit_omp_or_mutex_count"] == 0
    assert len(audit["common_block_declarations"]) == 9

    man_path = (
        REPO_ROOT
        / "models"
        / "pandey_kumar_mode1"
        / "312_method_c_case3_n2_n3_hpc"
        / "n3_early_r1_dc_qual"
        / "M1_MC_C3_N3_EARLY_R1_DC_QUAL_AUTHORIZATION.json"
    )
    man = json.loads(man_path.read_text(encoding="utf-8"))
    assert man["adapter"] == "mode1-case3-methodc-incr-u-v1"
    assert man["max_submissions"] == 2
    assert len(man["jobs"]) == 2
    assert man["jobs"][0]["job_kind"] == "DATACHECK_BOOTSTRAP"
    assert man["jobs"][1]["job_kind"] == "SOLVE"
    assert man["files"]["PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"] == (
        "46c39c5f215718e598e6bdfe7d82a5117dc26bc4ef280ff433d350d9d5383504"
    )
    assert man["files"]["f42_mixed_uel_v3_r2_incr_u.for"] == (
        "244b5a2c57f6877cf2e21848769f2a83c35e60d7e1d9727e937d1f5de0fed696"
    )
