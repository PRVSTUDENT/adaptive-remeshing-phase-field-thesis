#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit and regression tests for offline C5 -> C6 Package 171 conservation,
donor-stationarity, and slit-tip continuity audit.

Clean-checkout compatible: imports only committed modules and reads only
committed model/evidence artifacts. Zero HPC submissions, zero physics edits.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D
from scripts.validation.audit_c5_c6_transfer_conservation_and_stationarity import (
    FROZEN_UEL_CE8_SHA256,
    compute_uel_integrals,
    evaluate_phase_kkt_and_free_solve,
    inspect_slit_tip_closing,
    run_audit,
    sha256_file,
    summarize_psi_exceedance,
)


def _make_one_quad_mesh() -> Mesh2D:
    m = Mesh2D("ONE_QUAD")
    m.nodes = {
        1: (0.0, 0.0),
        2: (0.01, 0.0),
        3: (0.01, 0.01),
        4: (0.0, 0.01),
    }
    m.elements = {1: [1, 2, 3, 4]}
    m.element_centroids = {1: (0.005, 0.005)}
    m.element_flank = {1: "UPPER"}
    m.node_flank = {1: "LIGAMENT", 2: "LIGAMENT", 3: "UPPER", 4: "UPPER"}
    m.seam_pairs = []
    return m


def test_01_frozen_uels_and_committed_inputs_present():
    uel_171 = REPO_ROOT / "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for"
    uel_167 = REPO_ROOT / "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/f42_mixed_uel.for"
    assert sha256_file(uel_171) == FROZEN_UEL_CE8_SHA256
    assert sha256_file(uel_167) == FROZEN_UEL_CE8_SHA256


def test_02_synthetic_quad_integrals_and_stale_history_stationarity():
    mesh = _make_one_quad_mesh()
    # Constant-damage stationary state under zero history -> d=0 is exact equilibrium
    u_zero = {n: (0.0, 0.0) for n in mesh.nodes}
    d_zero = {n: 0.0 for n in mesh.nodes}
    h_zero = {(1, g): 0.0 for g in range(1, 5)}

    integ_zero = compute_uel_integrals(mesh, u_zero, d_zero, h_zero)
    assert math.isclose(integ_zero["area_mm2"], 1.0e-4, rel_tol=1e-12)
    assert integ_zero["e_tot_kNmm"] == 0.0

    res_stat = evaluate_phase_kkt_and_free_solve(mesh, d_zero, h_zero)
    assert res_stat["pdas_free_count"] == 0
    assert res_stat["exact_free_solve_max_abs_dd"] == 0.0

    # Raising H while keeping d0=0 fixed triggers PDAS release and nonzero d_free
    h_high = {(1, g): 5.0 for g in range(1, 5)}
    res_stale = evaluate_phase_kkt_and_free_solve(mesh, d_zero, h_high)
    assert res_stale["pdas_free_count"] == 4
    assert res_stale["exact_free_solve_max_abs_dd"] > 0.5


def test_03_authentic_audit_json_findings_and_donor_separation():
    audit_path = REPO_ROOT / "results/validation/c5_c6_transfer_conservation_and_stationarity_audit.json"
    assert audit_path.is_file(), f"Missing audit JSON: {audit_path}"
    data = json.loads(audit_path.read_text(encoding="utf-8"))

    # Governance & scope invariants
    assert data["scope"]["new_pbs_submissions"] == 0
    assert data["scope"]["executable_packages_prepared"] == 0
    assert data["scope"]["shared_engines_or_frozen_uels_modified"] is False
    assert data["driver_history_wiring_audit"]["driver_167_stale_cp02_inc_copy_defect_present"] is True

    # Distinct C5 donors: CP01 & CP02 stationary (thin PDAS margin <1% below EPS/C=1e-9); CP03 non-stationary matching 1420353 Outer 1
    c5 = data["c5_donor_stationarity_audit"]
    assert c5["cp01_1419485"]["phase_kkt_and_free_solve"]["pdas_free_count"] == 0
    assert c5["cp01_1419485"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"] == 0.0
    assert 0.0 < c5["cp01_1419485"]["phase_kkt_and_free_solve"]["pdas_margin_pct_of_eps_over_c"] < 2.0
    assert c5["cp02_1419499"]["phase_kkt_and_free_solve"]["pdas_free_count"] == 0
    assert c5["cp02_1419499"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"] == 0.0
    assert 0.0 < c5["cp02_1419499"]["phase_kkt_and_free_solve"]["pdas_margin_pct_of_eps_over_c"] < 1.0
    assert c5["cp03_1419566"]["phase_kkt_and_free_solve"]["pdas_free_count"] == 195
    assert math.isclose(
        c5["cp03_1419566"]["phase_kkt_and_free_solve"]["exact_free_solve_max_abs_dd"],
        data["same_mesh_controls_comparison"]["p173_1420353_corrected_isoparametric_control"]["outer1_raw_delta_d"],
        abs_tol=1.0e-5,
    )
    assert data["cp03_stale_cp02_h_reproduction"]["exact_free_solve_max_abs_dd"] == 0.0

    # GAP-C5C6-01: CP02 E_el/E_frac split reconciliation (unresolved acceptance-report split preserved separately)
    split_rec = data["cp02_energy_split_reconciliation"]
    assert split_rec["committed_p163_acceptance_report_split"]["provenance_status"] == "UNRESOLVED"
    assert abs(split_rec["committed_p163_acceptance_report_split"]["component_offset_vs_uel_quadrature_kNmm"]["e_tot_diff"]) < 1.0e-8
    assert split_rec["committed_cp03_1419566_clamped_d_fracture_energy_kNmm"]["abs_diff_vs_cp02_uel_quadrature_kNmm"] < 1.0e-11

    # P171-R12 conservation & slit-tip closing shift + authentic Outer 16 provenance (GAP-C5C6-02)
    p171 = data["c5_cp03_to_c6_package171_r12_audit"]
    assert abs(p171["conservation_vs_cp03_pct"]["int_h_r12_pct"]) < 0.01
    assert abs(p171["conservation_vs_cp03_pct"]["e_frac_pct"]) < 0.01
    assert p171["conservation_vs_cp03_pct"]["e_elas_pct"] > 1.0
    assert p171["psi_u0_minus_h0_exceedance"]["exceed_count"] > 5000
    assert p171["psi_u0_minus_h0_exceedance"]["top_exceedances"][0]["element_id"] == 7623
    assert p171["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"] > 1000
    anchors = p171["p174_1420429_cluster_trajectory_anchors"]
    assert math.isclose(anchors["outer16_min_delta_h_MPa"], 0.43205430713653215, rel_tol=1e-12)
    assert anchors["outer16_min_delta_h_outer"] == 16
    assert anchors["legacy_f1630_report_outer16_delta_h_provenance"].startswith("UNSUPPORTED_HISTORICAL_BRIDGE_REPORT_VALUE")

    # Offline CP02 -> C6 comparison & Node 7685 reproducible choices (GAP-C5C6-05)
    cp02_c6 = data["offline_cp02_to_c6_comparison"]
    assert cp02_c6["donor_job_id"] == "1419499.mmaster02"
    assert abs(cp02_c6["conservation_vs_cp02_pct"]["int_h_pct"]) < 0.01
    assert cp02_c6["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"] > 1000
    n7685 = cp02_c6["node_7685_tiebreak_comparison"]
    assert n7685["nodes_with_distinct_containing_donor_values_count"] == 1
    assert n7685["affected_nodes"][0]["node_id"] == 7685
    assert n7685["selected_rule_status"] == "UNRESOLVED_FOR_INDEPENDENT_REVIEW"
    opts = n7685["options"]
    assert opts["option_a_min_donor_eid_lower_6437"]["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"] == 1301
    assert opts["option_b_max_donor_eid_upper_6551"]["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"] == 1300
    assert opts["option_c_symmetric_mean_containing_donors"]["phase_kkt_and_free_solve_at_d0_h0"]["pdas_free_count"] == 1302
    assert opts["option_c_symmetric_mean_containing_donors"]["transferred_integrals"]["psi_max_MPa"] < 100.0
    bin_sens = n7685["spatial_index_bin_sensitivity_nx50_vs_nx120"]
    assert bin_sens["nx50_exceed_count"] == 6689
    assert bin_sens["nx120_option_a_exceed_count"] == 6696
    assert bin_sens["max_abs_u_diff_mm"] < 1.0e-15
    assert bin_sens["max_abs_d_diff"] < 1.0e-14

    # Distinct C4->C5 comparators preserved
    comp = data["distinct_c4_to_c5_comparators"]
    assert comp["p158_r5_1419269_initial_12544el"]["receiver_elements"] == 12544
    assert comp["p166_r3_1419485_initial_12996el"]["receiver_elements"] == 12996

    # Declared units, indicative-only psi(u0)>H0 classification, and predeclared-limit checks
    units = data["calibration_and_declared_units"]
    assert units["domain_mm"] == [0.0, 0.1, 0.0, 0.1]
    assert math.isclose(units["uel_properties"]["e_kN_per_mm2"], 210.0)
    assert "kN/mm^2" in units["unit_semantics"]["driving_energy_and_history_H"]
    assert data["psi_u0_exceedance_classification"]["status"] == "INDICATIVE_ONLY_NOT_A_CAUSE"
    limits = data["predeclared_limits_comparison"]["measured_vs_limits"]
    assert limits["p171_r12_initial_t0_vs_cp03"]["e_tot_within_2pct"] is True
    assert limits["p171_r12_initial_t0_vs_cp03"]["d0_h0_dd_within_1e_5"] is False
    assert limits["p174_1420429_outer1_vs_cp03"]["rf2_within_2pct"] is True
    assert limits["p174_1420429_outer1_vs_cp03"]["e_tot_within_2pct"] is True
    assert limits["p174_1420429_outer1_vs_cp03"]["delta_d_within_1e_5"] is False
    assert limits["p174_1420429_outer140_vs_cp03"]["rf2_within_5pct"] is False
    assert limits["p174_1420429_outer140_vs_cp03"]["delta_d_within_1e_5"] is False
    assert limits["p173_1420353_same_mesh_outer140_vs_cp03"]["delta_d_within_1e_5"] is False
    assert limits["offline_cp02_to_c6_initial_t0_vs_cp02"]["e_tot_within_2pct"] is True
    assert limits["offline_cp02_to_c6_initial_t0_vs_cp02"]["d0_h0_dd_within_1e_5"] is False


def test_04_synthetic_slit_tip_closing_and_psi_exceedance():
    donor = Mesh2D("SYNTH_DONOR")
    donor.nodes = {1: (0.040, 0.050), 2: (0.040, 0.050), 3: (0.0405, 0.050), 4: (0.0405, 0.0505), 5: (0.040, 0.0505)}
    donor.elements = {1: [2, 3, 4, 5]}
    donor.seam_pairs = [(1, 2, 0.040)]

    rec = Mesh2D("SYNTH_REC")
    rec.nodes = {1: (0.040, 0.050), 2: (0.040, 0.050), 3: (0.04025, 0.050), 4: (0.04025, 0.05025), 5: (0.040, 0.05025)}
    rec.elements = {10: [2, 3, 4, 5]}
    rec.seam_pairs = [(1, 2, 0.040)]

    u_donor = {1: (0.0, 0.0), 2: (0.0, 1.0e-3), 3: (0.0, 0.5e-3), 4: (0.0, 0.5e-3), 5: (0.0, 1.0e-3)}
    u_rec = {1: (0.0, 0.0), 2: (0.0, 1.0e-3), 3: (0.0, 0.25e-3), 4: (0.0, 0.5e-3), 5: (0.0, 1.0e-3)}
    slit = inspect_slit_tip_closing(donor, u_donor, rec, u_rec)
    assert math.isclose(slit["receiver_last_seam_pair"]["upper_tip_to_tied_uy_drop_mm"], 0.75e-3, rel_tol=1e-12)
    assert slit["receiver_last_seam_pair"]["shared_elements_connecting_upper_tip_to_tied_node"][0]["element_id"] == 10

    psi_gp = {(10, 1): 2.0, (10, 2): 5.0, (10, 3): 1.0, (10, 4): 1.0}
    h_gp = {(10, 1): 2.5, (10, 2): 1.5, (10, 3): 1.0, (10, 4): 3.0}
    exc = summarize_psi_exceedance(rec, psi_gp, h_gp, top_n=2)
    assert exc["exceed_count"] == 1
    assert exc["top_exceedances"][0]["element_id"] == 10
    assert math.isclose(exc["max_excess_MPa"], 3.5, rel_tol=1e-12)


def test_05_clean_checkout_dependencies_tracked_without_worktree():
    import subprocess
    audit_src = (REPO_ROOT / "scripts/validation/audit_c5_c6_transfer_conservation_and_stationarity.py").read_text(encoding="utf-8")
    assert "c4_to_c5_spatial_mapping" not in audit_src
    assert "155_c5_candidate_mesh" not in audit_src
    assert "290_method_c_case3" not in audit_src
    assert "optional_untracked_paths" in audit_src

    tracked_deps = [
        "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py",
        "scripts/state_transfer/driver_package146_147_pdas_continuation.py",
        "scripts/state_transfer/isoparametric_gp_transfer.py",
        "scripts/state_transfer/driver_package167_c5_continuation.py",
        "scripts/state_transfer/driver_package163_r2_c5_continuation.py",
        "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
        "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/f42_mixed_uel.for",
        "models/pandey_kumar_mode1/173_c5_same_mesh_corrected_control/P173_MECHANICAL_DC.inp",
        "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/P171_MECHANICAL_DC.inp",
        "models/pandey_kumar_mode1/166_c5_package166_r3_c2_0_nonaccumulating_history/evidence/1419485.mmaster02/converged_checkpoint_01.json",
        "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_displacements_initial.csv",
        "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/nodal_phase_field_initial.csv",
        "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/initial_conditions_solution.inc",
        "results/validation/package163_r3_c5_continuation_acceptance_report.json",
        "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json",
        "models/pandey_kumar_mode1/167_c5_package167_r3_c2_2_continuation/evidence/1419566.mmaster02/converged_checkpoint_03.json",
        "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/re_equilibration_summary.json",
        "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/endpoint.json",
        "models/pandey_kumar_mode1/174_c6_r12_picard_baseline/evidence/1420429.mmaster02/live_iteration_telemetry.json",
        "results/validation/mode1_f1597/package169_reference_evaluation.json",
        "results/validation/f1631_early_divergence_forensics_summary.json",
        "results/validation/f1636_donor_energy_reconciliation.json",
    ]
    proc = subprocess.run(
        ["git", "ls-files", "--error-unmatch", *tracked_deps],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.returncode == 0, f"Untracked required dependency detected: {proc.stderr}"

    audit_path = REPO_ROOT / "results/validation/c5_c6_transfer_conservation_and_stationarity_audit.json"
    data = json.loads(audit_path.read_text(encoding="utf-8"))
    assert data["distinct_c4_to_c5_comparators"]["p158_r5_1419269_initial_12544el"]["git_tracking_status"].startswith("UNTRACKED_LOCAL_ONLY")


def test_06_f1640_non_executable_definition_and_dependencies():
    import subprocess
    def_path = REPO_ROOT / "results/validation/method_c_f1640_fixed_load_test_definition.json"
    assert def_path.is_file(), f"Missing F1640 non-executable definition JSON: {def_path}"
    defn = json.loads(def_path.read_text(encoding="utf-8"))

    scope = defn["scope_and_non_executable_status"]
    assert scope["status_scope"] == "DEFINITION_TIME_PRE_BUILD_SNAPSHOT"
    assert scope["causal_evidence_status"] == "PLANNED"
    assert scope["executable_package_created"] is False
    assert scope["executable_decks_created"] == 0
    assert scope["pbs_scripts_created"] == 0
    assert scope["new_pbs_submissions"] == 0
    assert scope["solver_runs_executed"] == 0
    assert scope["shared_engines_modified"] is False
    assert scope["frozen_uel_modified"] is False
    assert scope["hpc_approval_claimed"] is False
    assert scope["forward_load_advance_mm"] == 0.0
    assert scope["exploratory_plus_5nm_option_rejected"] is True

    built_ref = defn["subsequent_package_build_cross_reference"]
    assert built_ref["status_scope"] == "POST_DEFINITION_OFFLINE_PACKAGE_NOW_BUILT"
    assert built_ref["executable_package_now_built"] is True
    assert built_ref["built_package_dir"] == "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1"
    assert built_ref["executable_decks_now_created"] == 5
    assert built_ref["pbs_scripts_now_created"] == 1
    assert built_ref["datacheck_scripts_now_created"] == 1
    assert built_ref["new_pbs_submissions"] == 0
    assert built_ref["solver_runs_executed"] == 0
    assert built_ref["causal_evidence_status"] == "PLANNED"

    assert defn["source_sha256"]["frozen_uel"] == FROZEN_UEL_CE8_SHA256
    donor = defn["donor_specification_and_cutoff"]["active_donor"]
    assert donor["job_id"] == "1419499.mmaster02"
    assert math.isclose(donor["target_uy_mm"], 0.0018653125442191958, rel_tol=0.0, abs_tol=1e-18)
    assert donor["stationarity"]["pdas_free_count"] == 0
    assert defn["donor_specification_and_cutoff"]["retired_donor_preserved"]["job_id"] == "1419566.mmaster02"
    assert defn["donor_specification_and_cutoff"]["retired_donor_preserved"]["status"] == "RETIRED_NON_STATIONARY_DO_NOT_SUBSTITUTE"

    n7685 = defn["unresolved_scientific_choices"]["node_7685_options_comparison"]
    assert n7685["selected_rule_status"] == "UNRESOLVED_FOR_INDEPENDENT_REVIEW"
    assert set(n7685["options"].keys()) == {
        "option_a_min_donor_eid_lower_6437",
        "option_b_max_donor_eid_upper_6551",
        "option_c_symmetric_mean_containing_donors",
    }

    f1640_tracked = [
        "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/M1_C6_PACKAGE171_R12_C3_0_ADAPTIVE_REEQUILIBRATION.inp",
        "results/validation/mode1_f1597/package169_reference_evaluation.json",
        "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json",
        "scripts/state_transfer/anderson_acceleration.py",
        "scripts/validation/extract_package148_iteration.py",
        "project_coordination/task_definitions/F1640-METHOD-C-CP02-C6-CONTROLLED-EXPERIMENT-QUALIFICATION.json",
    ]
    cp02_row = next(r for r in defn["quantitative_comparison_table"] if r["case_id"] == "CP02_1419499_DONOR")
    assert cp02_row["outer235_source_artifact"] == "results/validation/preparation-0758057d-7424-4273-807d-4cd3c0af5ae7.json"
    pre_checks = " ".join(defn["input_validation_methodology"]["pre_build_and_pre_execution_checks"])
    assert "proposed" in pre_checks.lower()
    assert "not an existing predeclared acceptance gate" in pre_checks.lower()
    proc = subprocess.run(
        ["git", "ls-files", "--error-unmatch", *f1640_tracked],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.returncode == 0, f"Untracked F1640 dependency: {proc.stderr}"
