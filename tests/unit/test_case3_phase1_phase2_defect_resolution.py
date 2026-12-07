# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_phase1_phase2_defect_resolution.py
=========================================================
Focused unit and regression tests for Package 298 R1 (Phase 1 + Phase 2):
- Authentic terminal u2 & RF2 extraction from ODB-derived JSON + validated .dat/.sta fallback
- Static, RIKS (with displacement reversal), partial, and cutback-terminated .dat parsing
- High-precision BC serialization (%.10f) and removal of hardcoded coarse_u2_mm / step1_rf2
- Fail-closed rejection of missing, inconsistent, or non-finite donor data
- Fallback strictly on field availability/validity, never terminal_rf2 <= 0.0
- Cumulative global peak_rf2 preservation across cycles
- All 11 required Phase 2 stopping-logic tests + historical replay (local_windows_full_run & 1425070)
- Reused mesh detection and frozen engine/UEL/legacy isolation checks
"""

import json
import math
import os
import sys

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
if PKG298_DIR not in sys.path:
    sys.path.insert(0, PKG298_DIR)

import case3_defect_resolution_orchestrator as orch  # noqa: E402


def _write_synthetic_dat_sta(tmp_path, job_name, steps_spec, cutback_terminated=False):
    """Helper to write synthetic Abaqus .dat and .sta files for extraction testing."""
    dat_path = tmp_path / (job_name + ".dat")
    sta_path = tmp_path / (job_name + ".sta")

    dat_lines = []
    sta_lines = ["SUMMARY OF JOB INFORMATION:\n", " STEP  INC ATT SEVERE EQUIL TOTAL TOTAL-TIME STEP-TIME INC-TIME\n"]
    for step_num, is_riks, incs in steps_spec:
        dat_lines.append("                         S T E P       %d     S T A T I C   A N A L Y S I S\n" % step_num)
        for inc_num, dt, stime, u2, rf2, converged in incs:
            if converged:
                sta_lines.append(" %3d %5d   1     0     2     2  %8.4f  %8.4f  %10.3e%s\n" % (
                    step_num, inc_num, stime, stime, dt, " R" if is_riks else ""
                ))
            else:
                sta_lines.append(" %3d %5d   1U    0     4     4  %8.4f  %8.4f  %10.3e%s\n" % (
                    step_num, inc_num, stime, stime, dt, " R" if is_riks else ""
                ))
            dat_lines.append("                                 INCREMENT   %3d SUMMARY\n" % inc_num)
            if is_riks:
                dat_lines.append("      CURRENT LOAD PROPORTIONALITY FACTOR         %12.4E\n" % stime)
                dat_lines.append("      TOTAL ARC LENGTH   %10.3E, INCREMENT OF ARC LENGTH   %10.3E\n" % (abs(stime), dt))
            else:
                dat_lines.append("  TIME INCREMENT COMPLETED  %10.3E,  FRACTION OF STEP COMPLETED  %10.3E\n" % (dt, stime))
            dat_lines.append("   THE FOLLOWING TABLE IS PRINTED FOR NODES BELONGING TO NODE SET N_RP\n")
            dat_lines.append("       NODE FOOT-  U2             RF2\n")
            dat_lines.append("     999999      %15.7E  %15.7E\n" % (u2, rf2))
            dat_lines.append(" MAXIMUM         0.0            0.0\n")
    if cutback_terminated:
        sta_lines.append(" THE ANALYSIS HAS NOT BEEN COMPLETED\n")

    dat_path.write_text("".join(dat_lines), encoding="utf-8")
    sta_path.write_text("".join(sta_lines), encoding="utf-8")
    return str(dat_path), str(sta_path)


def test_01_protected_artifacts_unchanged():
    expected = {
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for"):
            "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        os.path.join(PKG298_DIR, "f42_mixed_uel.for"):
            "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel_capacity.for"):
            "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114",
        os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py"):
            "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "case3_single_job_orchestrator.py"):
            "9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D",
    }
    for path, sha in expected.items():
        if os.path.isfile(path):
            assert orch.compute_sha256(path) == sha, "Protected file modified: %s" % path


def test_02_authentic_c0_dat_sta_and_corrected_state_json():
    c0_dat = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
        "local_windows_full_run", "PK_METHOD_C_CASE3_COARSE_JOB1.dat"
    )
    c0_sta = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
        "local_windows_full_run", "PK_METHOD_C_CASE3_COARSE_JOB1.sta"
    )
    res = orch.extract_rf_u_from_dat(c0_dat, c0_sta)
    assert abs(res["terminal_u2"] - 0.05611011) < 1e-10
    assert abs(res["terminal_rf2"] - 4.2419791) < 1e-8
    assert abs(res["peak_rf2"] - 4.3318216) < 1e-7
    assert abs(res["step1_rf2"] - 3.9288122) < 1e-7
    assert len(res["chronological_history"]) == 62  # 50 Step-1 + 12 converged Step-2 (skips dummy inc 13)
    assert res["donor_provenance"]["increment"] == 12
    assert res["donor_provenance"]["cutback_terminated"] is True

    corr_json = os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json")
    s = json.load(open(corr_json, "r", encoding="utf-8"))
    assert abs(s["terminal_u2"] - 0.05611011013388634) < 1e-12
    assert abs(s["terminal_rf2"] - 4.241979122161865) < 1e-12
    assert abs(s["peak_rf2"] - 4.331821441650391) < 1e-12
    assert abs(s["rp_lower_hole_equilibrium_residual_kN"]) < 1e-6


def test_03_static_riks_reversal_partial_and_cutback_dat_extraction(tmp_path):
    # Case A: Conventional static + partial completion
    dat_a, sta_a = _write_synthetic_dat_sta(
        tmp_path, "static_partial",
        [(1, False, [(1, 0.5, 0.5, 0.025, 2.0, True), (2, 0.5, 1.0, 0.050, 3.9, True)])],
        cutback_terminated=False,
    )
    res_a = orch.extract_rf_u_from_dat(dat_a, sta_a)
    assert res_a["terminal_u2"] == pytest.approx(0.050)
    assert res_a["terminal_rf2"] == pytest.approx(3.9)
    assert res_a["peak_rf2"] == pytest.approx(3.9)

    # Case B: RIKS with snap-back displacement reversal + cutback dummy frame
    dat_b, sta_b = _write_synthetic_dat_sta(
        tmp_path, "riks_reversal",
        [
            (1, False, [(1, 1.0, 1.0, 0.2894, 2.31, True)]),
            (2, True, [
                (1, 0.002, 0.002, 0.28942, 2.22, True),
                (2, 0.002, -0.00173, 0.2893827, 2.18, True),  # displacement reversal
                (3, 1.0e-35, -0.00173, 0.2893827, 2.18, False),  # unconverged dummy cutback
            ]),
        ],
        cutback_terminated=True,
    )
    res_b = orch.extract_rf_u_from_dat(dat_b, sta_b)
    assert len(res_b["chronological_history"]) == 3
    assert res_b["terminal_u2"] == pytest.approx(0.2893827)
    assert res_b["terminal_rf2"] == pytest.approx(2.18)
    assert res_b["peak_rf2"] == pytest.approx(2.31)
    assert res_b["step1_rf2"] == pytest.approx(2.31)
    assert res_b["donor_provenance"]["increment"] == 2
    assert res_b["donor_provenance"]["cutback_terminated"] is True


def test_04_fail_closed_missing_inconsistent_nonfinite_and_zero_rf2(tmp_path):
    inst = orch.Case3DefectResolutionOrchestrator(run_dir=str(tmp_path), cpus=1)
    inst.current_rf2 = 4.241979  # Previously stored positive RF2 must NEVER leak!

    # Valid state with exact 0.0 terminal_rf2 must NOT trigger .dat fallback or inherit 4.241979
    zero_json = tmp_path / "JOB_ZERO_state.json"
    zero_json.write_text(json.dumps({
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.3456061234]},
        "d_nodal": {"1": 1.0},
        "h_gp": {"1_1": 100.0},
        "terminal_u2": 0.3456061234,
        "terminal_rf2": 0.0,
        "peak_rf2": 0.001,
        "tip_x": 65.0,
        "tip_y": 52.0,
    }), encoding="utf-8")
    st_zero = inst.extract_cycle_state("JOB_ZERO")
    assert st_zero["terminal_rf2"] == 0.0
    assert st_zero["terminal_u2"] == pytest.approx(0.3456061234)

    # Valid negative signed RF2 must NOT trigger fallback
    neg_json = tmp_path / "JOB_NEG_state.json"
    neg_json.write_text(json.dumps({
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.3456]},
        "d_nodal": {"1": 1.0},
        "h_gp": {"1_1": 100.0},
        "terminal_u2": 0.3456,
        "terminal_rf2": -1.5e-5,
        "peak_rf2": 0.001,
        "tip_x": 65.0,
        "tip_y": 52.0,
    }), encoding="utf-8")
    st_neg = inst.extract_cycle_state("JOB_NEG")
    assert st_neg["terminal_rf2"] == pytest.approx(-1.5e-5)

    # Missing RF2 without .dat fails closed
    miss_json = tmp_path / "JOB_MISS_state.json"
    miss_json.write_text(json.dumps({
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.0561101101]},
        "d_nodal": {"1": 0.5},
        "h_gp": {"1_1": 1.0},
        "terminal_u2": 0.0561101101,
    }), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        inst.extract_cycle_state("JOB_MISS")

    # Non-finite RF2 without valid .dat fails closed (even when written as NaN/Inf)
    nan_json = tmp_path / "JOB_NAN_state.json"
    nan_json.write_text(
        '{"u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.0561101101]}, '
        '"d_nodal": {"1": 0.5}, "h_gp": {"1_1": 1.0}, '
        '"terminal_u2": 0.0561101101, "terminal_rf2": NaN, "peak_rf2": 4.3}',
        encoding="utf-8",
    )
    with pytest.raises(FileNotFoundError):
        inst.extract_cycle_state("JOB_NAN")

    # Inconsistent ODB terminal_u2 vs DAT terminal_u2 fails closed
    inc_json = tmp_path / "JOB_INC_state.json"
    inc_json.write_text(json.dumps({
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.0500]},
        "d_nodal": {"1": 0.5},
        "h_gp": {"1_1": 1.0},
        "terminal_u2": 0.0500,
    }), encoding="utf-8")
    _write_synthetic_dat_sta(
        tmp_path, "JOB_INC",
        [(1, False, [(1, 1.0, 1.0, 0.05611011, 4.241979, True)])]
    )
    with pytest.raises(ValueError, match="Inconsistent"):
        inst.extract_cycle_state("JOB_INC")


def test_05_bc_serialization_precision_and_deck_hold(tmp_path):
    c1_phys = os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp")
    deck_path = tmp_path / "test_h1b.inp"
    u_exact = 0.05611011013388634
    t_exact = u_exact + 0.01
    orch.assemble_coupled_deck(
        c1_phys, str(deck_path),
        recip_d={1: 0.0},
        recip_h_gp={(1, 1): 0.0},
        donor_u2=u_exact,
        target_u2=t_exact,
        cycle_idx=1,
        step2_solver_mode="STATIC",
    )
    txt = deck_path.read_text(encoding="utf-8")
    assert "N_RP, 2, 2, 0.0561101101\n" in txt
    assert "N_RP, 2, 2, 0.0661101101\n" in txt
    assert "N_RP, 2, 2, 0.0500\n" not in txt


def test_06_phase2_all_11_stopping_logic_scenarios(tmp_path):
    inst = orch.Case3DefectResolutionOrchestrator(run_dir=str(tmp_path), cpus=1)
    peak = 4.331821441650391

    # 1. Reaction force above severance threshold (e.g. Cycle 52: 0.6377 kN >= 0.2166 kN) -> continue
    done, reason = inst.check_completion(64.1383, 0.637734, peak, current_arc_length=65.0, far_boundary_severed=False)
    assert done is False

    # 2. Reaction force below severance threshold with boundary-reaching evidence -> stop
    done, reason = inst.check_completion(65.0, 0.001694, peak, current_arc_length=66.0, far_boundary_severed=True)
    assert done is True
    assert "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT" in reason

    # 3. Exactly zero terminal reaction force with severance evidence -> stop
    done, reason = inst.check_completion(65.0, 0.0, peak, current_arc_length=66.0, far_boundary_severed=True)
    assert done is True

    # 4. Missing reaction force -> fail closed
    with pytest.raises(ValueError, match="Missing"):
        inst.check_completion(65.0, None, peak)

    # 5. Non-finite reaction force -> fail closed
    with pytest.raises(ValueError, match="Non-finite"):
        inst.check_completion(65.0, float("nan"), peak)
    with pytest.raises(ValueError, match="Non-finite"):
        inst.check_completion(65.0, float("inf"), peak)

    # 6. Previously stored positive RF2 with newly extracted near-zero RF2 (no stale leakage)
    inst.current_rf2 = 4.241979
    near_zero_json = tmp_path / "C53_state.json"
    near_zero_json.write_text(json.dumps({
        "u_nodal": {"1": [0.0, 0.0], "999999": [0.0, 0.345606]},
        "d_nodal": {"1": 1.0},
        "h_gp": {"1_1": 883.4},
        "terminal_u2": 0.345606,
        "terminal_rf2": 0.001694,
        "peak_rf2": 0.001694,
        "tip_x": 65.0,
        "tip_y": 52.0,
    }), encoding="utf-8")
    st53 = inst.extract_cycle_state("C53")
    inst.peak_rf2 = max(peak, st53["peak_rf2"])  # cumulative peak preserved
    assert inst.peak_rf2 == pytest.approx(peak)
    done, _ = inst.check_completion(st53["tip_x"], st53["terminal_rf2"], inst.peak_rf2, far_boundary_severed=True)
    assert done is True

    # 7. Negative signed reaction force:
    #    (a) post-severance numerical residual (-1e-5 kN) -> stop
    done, _ = inst.check_completion(65.0, -1.0e-5, peak, far_boundary_severed=True)
    assert done is True
    #    (b) pre-severance unloading reversal (-0.1 kN at tip_x=20.0, no ligament severance) -> do NOT stop
    done, reason = inst.check_completion(20.0, -0.1, peak, current_arc_length=10.5, far_boundary_severed=False)
    assert done is False
    assert reason == "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    # 8. Crack reaching far boundary (tip_x >= 64.0) with RF2 < 5% peak -> stop
    done, _ = inst.check_completion(64.05, 0.15, peak)
    assert done is True

    # 9. Temporary low force without complete ligament severance (tip_x=45.0, far_boundary_severed=False) -> do NOT stop
    done, reason = inst.check_completion(45.0, 0.05, peak, current_arc_length=38.0, far_boundary_severed=False)
    assert done is False
    assert reason == "TEMPORARY_LOW_FORCE_WITHOUT_LIGAMENT_SEVERANCE"

    # 10. Failed solver job with incomplete fracture -> do NOT stop
    done, reason = inst.check_completion(38.0, 0.01, peak, far_boundary_severed=False, solver_failed_incomplete=True)
    assert done is False
    assert reason == "INCOMPLETE_SOLVER_FAILURE_WITHOUT_SEVERANCE"

    # 11. Reused mesh with no genuine remeshing event detected accurately
    c1_phys = os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_CYCLE1_PHYS_6835.inp")
    donor_st = json.load(open(os.path.join(PKG298_DIR, "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json"), "r", encoding="utf-8"))
    donor_st = {
        "u_nodal": {int(k): v for k, v in donor_st["u_nodal"].items()},
        "d_nodal": {int(k): float(v) for k, v in donor_st["d_nodal"].items()},
        "h_gp": {(int(k.split("_")[0]), int(k.split("_")[1])): float(v) for k, v in donor_st["h_gp"].items()},
    }
    c0_phys = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_PHYS.inp")
    tr_reused = inst.transfer_state(c0_phys, c0_phys, donor_st)
    assert tr_reused["remesh_performed"] is False
    tr_remeshed = inst.transfer_state(c0_phys, c1_phys, donor_st)
    assert tr_remeshed["remesh_performed"] is True


def test_07_historical_stopping_replay_local_full_run_and_1425070():
    summary_path = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
        "local_windows_full_run", "METHOD_C_CASE3_LOCAL_FULL_RUN_COMPLETED_SUMMARY.json"
    )
    cycles = json.load(open(summary_path, "r", encoding="utf-8"))
    inst = orch.Case3DefectResolutionOrchestrator(run_dir=PKG298_DIR, cpus=1)
    cum_peak = 0.0
    stopped_cycle = None
    for row in cycles:
        cum_peak = max(cum_peak, float(row["peak_rf2_kN"]))
        done, _ = inst.check_completion(
            row["tip_x"],
            row["terminal_rf2_kN"],
            cum_peak,
            far_boundary_severed=(float(row.get("far_side_d_max", 0.0)) >= 0.90),
        )
        if done:
            stopped_cycle = row["cycle_idx"]
            break
    assert stopped_cycle == 53  # Avoids redundant Cycles 54, 55, 56

    # Replay documented 1425070 metrics: Cycle 0 peak 4.3318 kN, Cycle 21 RF2=0.457378 kN, Cycle 22 RF2=0.001665 kN, max_x=65.0
    inst_hpc = orch.Case3DefectResolutionOrchestrator(run_dir=PKG298_DIR, cpus=1)
    assert inst_hpc.check_completion(64.363, 0.457378, 4.331821, far_boundary_severed=False)[0] is False
    assert inst_hpc.check_completion(65.0, 0.001665, 4.331821, far_boundary_severed=True)[0] is True
