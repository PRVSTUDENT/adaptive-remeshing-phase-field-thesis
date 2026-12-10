# -*- coding: utf-8 -*-
"""Deterministic offline verification tests for Case 3 Option-A SOLVE job 1427503.mmaster02."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
EV_DIR = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
REPORT = REPO_ROOT / "docs" / "validation" / "METHOD_C_CASE3_1427503_DC_QUAL_SOLVE_REPORT.md"


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def test_1427503_audit_and_log_hashes():
    audit = json.loads((EV_DIR / "production_1427503_scientific_audit.json").read_text(encoding="utf-8"))
    for fname, key in (
        ("PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_sta.txt", "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.sta"),
        ("PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_dat.txt", "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.dat"),
        ("PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_msg.txt", "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.msg"),
        ("PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json", "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json"),
        ("uel_u5_state_audit.csv", "uel_u5_state_audit.csv"),
        ("uel_commit_rollback_audit.csv", "uel_commit_rollback_audit.csv"),
        ("uel_energy_balance.csv", "uel_energy_balance.csv"),
    ):
        assert _sha256_upper(EV_DIR / fname) == audit["hashes"][key]

    exec_rec = json.loads((EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_exec_record.json").read_text(encoding="utf-8"))
    assert exec_rec["returncode"] == 0
    assert exec_rec["unique_accepted_increments_observed"] == 12
    assert "0  ERROR MESSAGES" in (EV_DIR / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL_msg.txt").read_text(encoding="utf-8")


def test_1427503_all_gates_and_extrema():
    audit = json.loads((EV_DIR / "production_1427503_scientific_audit.json").read_text(encoding="utf-8"))
    assert audit["qualification_status"] == "ALL_PREDECLARED_GATES_PASS"
    assert len(audit["gates"]) == 19
    assert all(audit["gates"].values())

    ext = audit["global_extrema_across_12_increments"]
    assert ext["max_free_mech_res_kN"] <= 1.0e-10
    assert ext["max_mpc_err_mm"] == 0.0
    assert ext["max_phase_stat_res_kNmm"] <= 1.0e-7
    assert ext["max_pdas_phi_inf"] <= 1.0e-7
    assert ext["min_step_d_inc_from_lb"] >= -1.0e-7
    assert ext["hold_to_terminal_min_dd"] >= -1.0e-7
    assert ext["max_gp_history_law_diff"] <= 1.0e-12
    assert ext["min_gp_history_inc"] >= -1.0e-14
    assert ext["max_sdv1_odb_vs_nodal_diff"] <= 1.0e-6
    assert ext["hold_to_terminal_connected_tip_advance_mm"] > 0.15

    rbs = audit["rollbacks"]
    assert len(rbs) == 3
    assert all(r["rollback_integrity_pass"] for r in rbs)
    assert rbs[1]["max_restored_hq_comm_diff"] == 0.0
    assert rbs[2]["max_restored_hq_comm_diff"] == 0.0
    assert rbs[2]["max_rejected_trial_h_excursion"] > 1.0


def test_1427503_reference_parity_and_compact_npz():
    audit = json.loads((EV_DIR / "production_1427503_scientific_audit.json").read_text(encoding="utf-8"))
    cmps = audit["reference_comparisons"]
    assert abs(cmps["Hold"]["rf2_rel_pct"]) <= 0.1
    assert abs(cmps["Hold"]["e_total_rel_pct"]) <= 0.1
    assert abs(cmps["Substep5_Terminal"]["rf2_rel_pct"]) <= 0.5
    assert abs(cmps["Substep5_Terminal"]["e_total_rel_pct"]) <= 0.5
    assert cmps["Substep5_Terminal"]["max_abs_d_diff"] <= 0.02
    assert abs(cmps["Substep5_Terminal"]["tip_x_diff_mm"]) == 0.0
    assert cmps["Substep4"]["interpolation_is_diagnostic_only"] is True
    assert cmps["Substep4"]["bracket_keys"] == [[2, 9], [2, 10]]
    assert abs(cmps["Substep4"]["interp_weight"] - (0.8 - 0.775) / (0.8875 - 0.775)) < 1.0e-12
    assert abs(audit["increments"][-2]["t_step2"] - 0.8875) < 1.0e-10

    zp = np.load(EV_DIR / "production_1427503_states_compact.npz")
    z5 = np.load(S45_EV / "substep5_1427382_accepted.npz")
    assert np.array_equal(zp["all_nids"], z5["all_nids"])
    assert float(np.max(np.abs(zp["d_term"] - z5["d"]))) < 1.0e-3
    assert float(np.min(zp["d_term"] - zp["d_hold"])) >= -1.0e-12

    with open(EV_DIR / "production_1427503_trajectory.csv", "r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 12
    assert abs(float(rows[-1]["t_step2"]) - 1.0) <= 1e-12


def test_1427503_figures_and_report_exist():
    manifest = json.loads((EV_DIR / "image_manifest_1427503_dc_qual_solve.json").read_text(encoding="utf-8"))
    assert len(manifest["images"]) == 3
    for item in manifest["images"]:
        p = REPO_ROOT / item["repository_path"]
        assert p.exists()
        assert _sha256_upper(p) == item["sha256"]
    assert REPORT.exists()
    f1852_eval = json.loads((EV_DIR / "terminal_1427503_f1852_and_horizon_eval.json").read_text(encoding="utf-8"))
    assert f1852_eval["f1852_evaluation"]["core_elements_marked_under_f1852"] == 0
    assert f1852_eval["f1852_evaluation"]["all_core_max_h_eq_over_l0"] <= 0.5
    assert f1852_eval["scientific_decision"]["immediate_cycle4_remesh_indicated"] is False
    assert f1852_eval["scientific_decision"]["recommended_next_stage"] == "N3_EARLY_R1_DC_EXTENDED_CONTINUATION"
