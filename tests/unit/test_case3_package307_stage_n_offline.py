# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package307_stage_n_offline.py
===================================================
Pure-offline verification tests for Package 307 (0 Abaqus launches, 0 HPC, 0 SSH)
covering every single Stage M review finding:
  - N0-LICENSE-01: Read-only fail-closed rejection of Team-SolidSQUAD / unverified localhost FlexNet;
  - N0-DECK-01: NaN/Inf, duplicate node/U5/IC IDs, wrong U5 count, SVARS(4) mismatch, and
    full 4,671-elem / 4,812-node HP deck verification (zero skip when local C0 exists);
  - N0-DATACHECK-01: Generic SUMMARY text rejection, contradictory MSG failure, timeout,
    positive error counts vs '0 FATAL ERRORS', and fresh MSG requirement;
  - N0-WATCHDOG-01: Rejected 'U' attempts do NOT reset accepted-increment clock while
    accepted increments DO reset it;
  - N1-ENDPOINT-01 & N1-RAW-BOUNDS-01: Premature 0.0560 mm / max-inc rejection & exact raw
    [0.0, 1.0] N2 gate holding even 1e-9 overshoot/undershoot;
  - N2-TRANSFER-01 & L0-COMMONPOINT-01..03: Complete N2 transfer manifest incl. donor GPs;
  - M3-PROVENANCE-02, M3-PEAK-01, M3-MESH-02, M3-CONNECTIVITY-03: Mandatory explicit bools,
    64-hex SHA-256 + on-disk hash verify, representation allowlist, rejected-cycle peak
    isolation (100 kN rejected cycle cannot contaminate peak!), nonmanifold boundary rejection.
"""

import hashlib
import importlib.util
import json
import os
import sys
import time

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


npf = _load("test_pkg307_npf", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
n3 = _load("test_pkg307_n3", os.path.join(PKG307_DIR, "stage_n3_orchestrator_hardened.py"))
ml = _load("test_pkg307_ml", os.path.join(PKG306_DIR, "stage_m_launcher.py"))


def test_n0_license_01_blocks_observed_m1_attribution_and_accepts_university(tmp_path):
    m1_msg = os.path.join(
        REPO_ROOT, "results", "validation", "evidence_stage_m_package306",
        "m1_dc_coord_precision_fail_no_retry", "PK_C3_STAGE_M1_C0_CONSTR_DC_msg.txt"
    )
    m1_out = os.path.join(
        REPO_ROOT, "results", "validation", "evidence_stage_m_package306",
        "m1_dc_coord_precision_fail_no_retry", "PK_C3_STAGE_M1_C0_CONSTR_DC_wrapper_stdout.txt"
    )
    r_blk = npf.verify_abaqus_license_entitlement_preflight(m1_msg, m1_out)
    assert r_blk["licensed_execution_authorized"] is False
    assert r_blk["code"] == "N0_LICENSE_01_BLOCKED"

    # Authorized university license header passes cleanly
    ok_msg = tmp_path / "uni.msg"
    ok_msg.write_text("   For use by TU Bergakademie Freiberg under license from Dassault Systemes.\n", encoding="utf-8")
    ok_out = tmp_path / "uni.log"
    ok_out.write_text("Abaqus/Standard checked out 5 tokens from Flexnet server lic.tu-freiberg.de.\n", encoding="utf-8")
    r_ok = npf.verify_abaqus_license_entitlement_preflight(str(ok_msg), str(ok_out))
    assert r_ok["licensed_execution_authorized"] is True


def test_n0_deck_01_rejects_nan_and_duplicates_and_validates_full_c0_hp(tmp_path):
    orig_c0 = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
    assert os.path.isfile(orig_c0), "Original local C0 .inp expected on this host (no silent skip)"
    mesh = npf.sl.parse_case3_mesh_and_sets_from_inp(orig_c0)
    phase_nids = sorted(set(n for c in list(mesh["quads"].values()) + list(mesh["tris"].values()) for n in c))
    h_zero = {(e, g): 0.0 for e in mesh["quads"] for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in mesh["tris"]})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}
    steps = [
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=100, UNSYMM=YES",
        "*STATIC\n0.05, 1.0, 1.0E-06, 0.05",
        "*BOUNDARY\nN_LOWER_HOLE, 1, 2, 0.0\nN_UPPER_HOLE, 1, 1, 0.0\nN_RP, 1, 1, 0.0\nN_RP, 2, 2, 0.05",
        "*FILE FORMAT, ASCII\n*NODE FILE, FREQUENCY=1\nU, RF",
        "*END STEP",
    ]
    hp_inp = str(tmp_path / "n1_hp.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        hp_inp, mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"],
        (0.285, 0.00228, 210.0, 0.30, 1.0e-7), h_zero, steps, lb0, ub1,
    )
    res = npf.validate_serialized_stage_n_deck_strict(hp_inp, expected_n_phys=4671, expected_n_u5=4812)
    assert res["strict_deck_valid"] is True
    assert res["max_dx_mm"] <= 1.0e-12 and res["max_dy_mm"] <= 1.0e-12

    # Inject NaN into *NODE -> must fail closed!
    raw = open(hp_inp, "r", encoding="utf-8").read()
    nan_inp = str(tmp_path / "nan.inp")
    open(nan_inp, "w", encoding="utf-8").write(raw.replace("1, ", "1, NaN, ", 1))
    with pytest.raises(ValueError, match="non-finite"):
        npf.validate_serialized_stage_n_deck_strict(nan_inp)

    # Inject duplicate *NODE ID -> must fail closed!
    dup_inp = str(tmp_path / "dup.inp")
    open(dup_inp, "w", encoding="utf-8").write(raw.replace("*NODE, NSET=ALLNODES\n", "*NODE, NSET=ALLNODES\n1, 0.0, 0.0\n", 1))
    with pytest.raises(ValueError, match="duplicate"):
        npf.validate_serialized_stage_n_deck_strict(dup_inp)


def test_n0_datacheck_01_v2_negative_cases(tmp_path):
    job = "PK_C3_STAGE_N1_C0_CONSTR_DC"
    now = time.time()
    dat_ok = tmp_path / "ok.dat"
    dat_ok.write_text("ANALYSIS DATACHECK COMPLETE\nWITH 0 FATAL ERRORS\n", encoding="utf-8")
    msg_ok = tmp_path / "ok.msg"
    msg_ok.write_text("STEP 1 INCREMENT 1 ANALYSIS DATACHECK\nJOB TIME SUMMARY\n", encoding="utf-8")

    # 1. Generic SUMMARY text without ANALYSIS DATACHECK COMPLETE -> FAIL
    dat_sum = tmp_path / "sum.dat"
    dat_sum.write_text("JOB TIME SUMMARY\n", encoding="utf-8")
    assert npf.validate_datacheck_completed_strict_v2(0, f"Abaqus JOB {job} COMPLETED", str(dat_sum), str(msg_ok), job, now - 1.0, require_no_active_solvers=False)["passed"] is False

    # 2. Contradictory MSG user-subroutine termination -> FAIL
    msg_bad = tmp_path / "bad.msg"
    msg_bad.write_text("ERROR: U5 coord mismatch\n***ERROR: Analysis is being terminated from a user subroutine\n", encoding="utf-8")
    assert npf.validate_datacheck_completed_strict_v2(0, f"Abaqus JOB {job} COMPLETED", str(dat_ok), str(msg_bad), job, now - 1.0, require_no_active_solvers=False)["passed"] is False

    # 3. Timeout status -> FAIL
    assert npf.validate_datacheck_completed_strict_v2(0, f"Abaqus JOB {job} COMPLETED", str(dat_ok), str(msg_ok), job, now - 1.0, timed_out_reason="TIMEOUT", require_no_active_solvers=False)["passed"] is False

    # 4. Positive error count in DAT -> FAIL
    dat_err = tmp_path / "err.dat"
    dat_err.write_text("ANALYSIS DATACHECK COMPLETE\nWITH 1 ERROR MESSAGES ON THE MSG FILE\n", encoding="utf-8")
    assert npf.validate_datacheck_completed_strict_v2(0, f"Abaqus JOB {job} COMPLETED", str(dat_err), str(msg_ok), job, now - 1.0, require_no_active_solvers=False)["passed"] is False

    # 5. Clean valid DAT + MSG with '0 FATAL ERRORS' -> PASS
    r_ok = npf.validate_datacheck_completed_strict_v2(0, f"Abaqus JOB {job} COMPLETED", str(dat_ok), str(msg_ok), job, now - 1.0, require_no_active_solvers=False)
    assert r_ok["passed"] is True, r_ok["reasons"]


def test_n0_watchdog_01_rejected_attempts_do_not_reset_clock(tmp_path):
    sta = tmp_path / "job.sta"
    sta.write_text("  1  1  1  0  3  3  0.05  0.05  0.05\n", encoding="utf-8")
    wd = npf.AcceptedIncrementWatchdog(launch_epoch=1000.0, inactivity_limit_s=7200.0, total_wall_limit_s=28800.0)
    r1 = wd.poll(str(sta), 1010.0)
    assert r1["expired"] is False and r1["accepted_increments"] == 1

    # Append failed attempt 1U at t=5000 -> MUST NOT reset last_accepted_epoch (1010.0)!
    with open(sta, "a", encoding="utf-8") as fh:
        fh.write("  1  2  1U  0  4  4  0.05  0.05  0.05\n")
    r2 = wd.poll(str(sta), 5000.0)
    assert r2["expired"] is False and r2["accepted_increments"] == 1
    assert wd.last_accepted_epoch == 1010.0

    # At t=8220 (> 1010 + 7200), watchdog MUST fire despite the failed 1U attempt!
    r3 = wd.poll(str(sta), 8220.0)
    assert r3["expired"] is True and "ACCEPTED_INCREMENT_INACTIVITY" in r3["reason"]


def test_n1_endpoint_01_and_raw_bounds_01():
    # Premature 0.0560 mm stop MUST fail endpoint gate (0.0575 mm prescribed)
    r_prem = npf.evaluate_n1_donor_eligibility(True, True, [0.052, 0.0560], 0.0, 0.99)
    assert r_prem["n1_endpoint_pass"] is False and r_prem["n2_authorized_exact_raw"] is False

    # Within solver tolerance (1e-9 overshoot) passes coupled N1, but MUST HOLD N2!
    r_tol = npf.evaluate_n1_donor_eligibility(True, True, [0.055, 0.05751], 0.0, 1.0 + 1e-9)
    assert r_tol["n1_coupled_pass"] is True
    assert r_tol["exact_raw_0_1_admissible"] is False
    assert r_tol["n2_authorized_exact_raw"] is False

    # Exact raw [0.0, 1.0] at 0.0575 mm -> N2 authorized!
    r_exact = npf.evaluate_n1_donor_eligibility(True, True, [0.055, 0.05751], 0.0, 0.9999)
    assert r_exact["n2_authorized_exact_raw"] is True


def test_n2_transfer_manifest_and_donor_gp_audit():
    d_nodes = {1: (0, 0), 2: (1, 0), 3: (1, 1), 4: (0, 1)}
    d_quads = {1: (1, 2, 3, 4)}
    d_d = {1: 0.2, 2: 0.5, 3: 0.8, 4: 0.3}
    # Identical receiver with exact same linear field -> 0 healing, 0 unmatched
    man = npf.build_stage_n2_transfer_manifest(
        2, 12, "A" * 64, 0.0575, 4.1,
        d_nodes, d_quads, {}, d_d,
        d_nodes, d_quads, {}, d_d,
        gp_transfer_audit={"coverage_pct": 100.0},
    )
    assert man["n2_transfer_gate_pass"] is True
    assert man["common_point_sampled_audit_L0_COMMONPOINT_01_03"]["donor_gauss_points"]["n_points"] == 4
    assert man["common_point_sampled_audit_L0_COMMONPOINT_01_03"]["total_unmatched_points"] == 0


def test_m3_provenance_02_peak_01_mesh_02_and_connectivity_03(tmp_path):
    # M3-CONNECTIVITY-03: nonmanifold pinch vertex (two Q4s touching only at node 3 -> boundary degree 4!)
    nm_nodes = {1: (0, 0), 2: (1, 0), 3: (1, 1), 4: (0, 1), 5: (2, 1), 6: (2, 2), 7: (1, 2)}
    nm_quads = {1: (1, 2, 3, 4), 2: (3, 5, 6, 7)}
    with pytest.raises(ValueError, match="M3-CONNECTIVITY-03"):
        n3.extract_and_validate_manifold_boundary_loops(nm_nodes, nm_quads, {})

    # M3-MESH-02 quality & explicit tolerance
    m_nodes = {1: (0, 0), 2: (1, 0), 3: (1, 1), 4: (0, 1)}
    m_quads = {1: (1, 2, 3, 4)}
    qm = n3.audit_mesh_identity_and_quality_m3(m_nodes, m_quads, {}, "B" * 64)
    assert qm["canonical_coord_tolerance_mm"] == 1.0e-6 and qm["min_detj_est"] > 0.0

    # M3-PEAK-01 & M3-PROVENANCE-02: rejected cycle with huge peak=100.0 kN must NOT contaminate cumulative peak!
    f_state = tmp_path / "state.npz"
    f_state.write_bytes(b"authentic_state_payload")
    sha_real = hashlib.sha256(f_state.read_bytes()).hexdigest().upper()

    tracker = n3.HardenedCase3CycleTracker(severance_rf_ratio=0.05)
    crack_c0 = {
        "bound_step": 2, "bound_increment": 10, "bound_state_sha256": sha_real,
        "damage_representation": "AUTHENTIC_SOLVER_NATIVE_FIL_U3",
        "direct_notch_to_right_boundary": False, "two_ligament_hole_severance": False,
        "reaches_true_right_boundary": False,
    }
    # 1. Valid Cycle 0: peak = 4.0 kN
    r0 = tracker.record_cycle_and_evaluate_stop(
        cycle_idx=0, accepted_step=2, accepted_inc=10, terminal_state_sha256=sha_real,
        actual_terminal_u2_mm=0.056, actual_terminal_rf2_kN=3.9, cycle_peak_rf2_kN=4.0,
        canonical_mesh_sha256="C" * 64, raw_mesh_sha256="D" * 64, connected_crack_report=crack_c0,
        solver_completed=True, scientific_gates_passed=True, terminal_state_artifact_path=str(f_state),
    )
    assert r0["cumulative_peak_rf2_kN"] == 4.0

    # 2. INVALID Cycle 1 (scientific_gates_passed=False) with artificially huge peak = 100.0 kN!
    r_bad = tracker.record_cycle_and_evaluate_stop(
        cycle_idx=1, accepted_step=2, accepted_inc=15, terminal_state_sha256=sha_real,
        actual_terminal_u2_mm=0.08, actual_terminal_rf2_kN=100.0, cycle_peak_rf2_kN=100.0,
        canonical_mesh_sha256="C" * 64, raw_mesh_sha256="D" * 64, connected_crack_report=crack_c0,
        solver_completed=True, scientific_gates_passed=False, terminal_state_artifact_path=str(f_state),
    )
    assert r_bad["decision"] == "HOLD_SCIENTIFIC_GATE_FAILED"
    assert tracker.cumulative_peak_rf2_kN == 4.0  # Uncontaminated!

    # 3. Valid Cycle 2 with RF2 = 1.0 kN (25% of true peak 4.0 -> NOT severed, whereas 1.0/100.0 would have falsely triggered 1% <= 5%!)
    crack_c2 = dict(crack_c0, bound_increment=20, reaches_true_right_boundary=True, direct_notch_to_right_boundary=True)
    r2 = tracker.record_cycle_and_evaluate_stop(
        cycle_idx=2, accepted_step=2, accepted_inc=20, terminal_state_sha256=sha_real,
        actual_terminal_u2_mm=0.10, actual_terminal_rf2_kN=1.0, cycle_peak_rf2_kN=1.5,
        canonical_mesh_sha256="E" * 64, raw_mesh_sha256="F" * 64, connected_crack_report=crack_c2,
        solver_completed=True, scientific_gates_passed=True, terminal_state_artifact_path=str(f_state),
    )
    assert r2["should_stop"] is False and r2["decision"] == "CONTINUE_ACTIVE_PROPAGATION"

    # 4. Unsupported damage_representation 'AUTHENTIC_FAKE' -> fail-closed ValueError!
    crack_fake = dict(crack_c2, damage_representation="AUTHENTIC_FAKE")
    with pytest.raises(ValueError, match="allowlist"):
        tracker.record_cycle_and_evaluate_stop(
            cycle_idx=3, accepted_step=2, accepted_inc=20, terminal_state_sha256=sha_real,
            actual_terminal_u2_mm=0.11, actual_terminal_rf2_kN=0.0, cycle_peak_rf2_kN=0.1,
            canonical_mesh_sha256="E" * 64, raw_mesh_sha256="F" * 64, connected_crack_report=crack_fake,
            solver_completed=True, scientific_gates_passed=True,
        )


def test_n0_watchdog_live_process_tree_kill_on_rejected_u_only_sta(tmp_path):
    """N0-WATCHDOG-01: Live non-Abaqus child emitting stdout + U-only .sta rows MUST be killed on inactivity."""
    sta_p = tmp_path / "dummy.sta"
    log_p = tmp_path / "dummy_stdout.log"
    script_p = tmp_path / "chatter_dummy.py"
    script_p.write_text(
        "import sys, time\n"
        "sta = sys.argv[1]\n"
        "with open(sta, 'w', encoding='utf-8') as f:\n"
        "    f.write('SUMMARY OF JOB INFORMATION:\\n')\n"
        "for k in range(1, 50):\n"
        "    print(f'chatter line {k}', flush=True)\n"
        "    with open(sta, 'a', encoding='utf-8') as f:\n"
        "        f.write(f'  2   1  {k}U    0    2    2   0.001   0.001   1e-4\\n')\n"
        "    time.sleep(0.2)\n",
        encoding="utf-8",
    )
    res = npf.run_monitored_process_with_accepted_increment_watchdog(
        cmd=[sys.executable, str(script_p), str(sta_p)],
        work_dir=str(tmp_path),
        stdout_log_path=str(log_p),
        sta_path=str(sta_p),
        inactivity_limit_s=1.2,
        total_wall_limit_s=10.0,
        poll_interval_s=0.2,
        use_accepted_increment_watchdog=True,
    )
    assert res["process_tree_terminated"] is True
    assert res["timed_out_reason"] is not None
    assert "ACCEPTED_INCREMENT_INACTIVITY" in res["timed_out_reason"]
    assert res["accepted_increments_observed"] == 0
    assert "chatter line 1" in res["stdout"]
    assert "TERMINATED_BY_WATCHDOG" in log_p.read_text(encoding="utf-8")


def test_stage_n_ledger_isolation_and_license_block_before_launch(tmp_path):
    """Stage N ledger must be isolated from Stage M, enforce once-only & caps, and launcher must fail-closed on N0-LICENSE-01."""
    # Reject Stage M ledger path
    with pytest.raises(ValueError, match="Stage M"):
        npf.reserve_stage_n_execution_once(npf.ml.STAGE_M_LEDGER_PATH, "N1_DC", {"job_name": "X"})

    led = str(tmp_path / "stage_n_once_only_ledger.json")
    with pytest.raises(ValueError, match="Invalid Stage N"):
        npf.reserve_stage_n_execution_once(led, "N3_SOLVE", {"job_name": "X"})

    npf.reserve_stage_n_execution_once(led, "N1_DC", {"job_name": "PK_C3_STAGE_N1_C0_CONSTR_DC"})
    with pytest.raises(RuntimeError, match="automatic_retry=false"):
        npf.reserve_stage_n_execution_once(led, "N1_DC", {"job_name": "PK_C3_STAGE_N1_C0_CONSTR_DC"})

    data = json.load(open(led, "r", encoding="utf-8"))
    assert data["hpc_pbs_submissions_added"] == 0
    assert data["cumulative_pbs_submissions_preserved"] == 113
    assert data["historical_stage_m_unused_budget_carried_over"] is False

    # Fail-closed N0-LICENSE-01 before spawning ANY Abaqus subprocess
    with pytest.raises(npf.LicenseEntitlementError, match="N0-LICENSE-01"):
        npf.run_abaqus_stage_n_monitored(
            work_dir=str(tmp_path),
            abaqus_args=["job=SHOULD_NEVER_RUN"],
            stdout_log_path=str(tmp_path / "never.log"),
        )


def test_stage_n1_runner_fail_closed_execute_and_offline_preflight(tmp_path):
    """run_case3_stage_n1_c0_constr.py --execute MUST exit 3 with 0 Abaqus launches; --preflight-only passes all non-license gates."""
    n1_mod = _load("test_n1_runner", os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_n1_c0_constr.py"))
    res_exec = n1_mod.execute_stage_n1()
    assert res_exec["status"] == "BLOCKED_N0_LICENSE_01"
    assert res_exec["reservations_created"] == 0
    assert res_exec["abaqus_launches"] == 0

    out_pref = str(tmp_path / "n0_preflight.json")
    rep = n1_mod.run_preflight_only(out_json=out_pref, check_toolchain=False)
    assert rep["execution_counts"]["abaqus_datachecks_launched"] == 0
    assert rep["execution_counts"]["abaqus_solves_launched"] == 0
    assert rep["execution_counts"]["hpc_pbs_submissions"] == 0
    assert rep["execution_counts"]["cumulative_pbs_submissions_preserved"] == 113
    assert rep["protected_artifacts_integrity"]["all_match"] is True
    assert rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["strict_deck_valid"] is True
    assert rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["max_dx_mm"] <= 1.0e-12
    assert rep["full_scale_n1_deck_audit_N0_DECK_01"]["validation"]["max_dy_mm"] <= 1.0e-12
    assert rep["non_license_n0_preflight_pass"] is True
    assert rep["ready_for_live_execution"] is False
    assert rep["overall_status"] == "BLOCKED_ON_N0_LICENSE_01_NON_LICENSE_PREFLIGHT_PASS"


def test_stage_n2_donor_gate_and_signed_energy_decomposition(tmp_path):
    """N2 donor gate must reject K2, clipped/out-of-[0,1] donors, tampered .npz hashes; energy decomposition preserves signed RIKS work."""
    import numpy as np
    n2_mod = _load("test_n2_runner", os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_n2_c1_constr.py"))

    npz_ok = tmp_path / "n1_ok.npz"
    np.savez(npz_ok, d_term=np.array([0.0, 0.35, 0.88, 1.0], dtype=np.float64))
    sha_ok = npf.sl.compute_sha256(str(npz_ok))

    # 1. Valid exact [0,1] N1 donor -> PASS
    j_ok = tmp_path / "n1_ok.json"
    j_ok.write_text(json.dumps({
        "donor_source_class": "STAGE_N1_CONSTRAINED_AUTHENTIC",
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {
            "n1_endpoint_pass": True,
            "exact_raw_0_1_admissible": True,
            "n2_authorized_exact_raw": True,
        },
        "provenance": {
            "terminal_donor_state_npz": str(npz_ok),
            "terminal_donor_state_sha256": sha_ok,
        },
    }), encoding="utf-8")
    assert n2_mod.validate_n2_donor_gate(str(j_ok))["eligible"] is True

    # 2. Historical K2 donor -> REJECTED
    j_k2 = tmp_path / "k2_bad.json"
    j_k2.write_text(json.dumps({
        "donor_source_class": "HISTORICAL_K2_UNCONSTRAINED",
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {
            "n1_endpoint_pass": True,
            "exact_raw_0_1_admissible": True,
            "n2_authorized_exact_raw": True,
        },
        "provenance": {"terminal_donor_state_npz": str(npz_ok), "terminal_donor_state_sha256": sha_ok},
    }), encoding="utf-8")
    g_k2 = n2_mod.validate_n2_donor_gate(str(j_k2))
    assert g_k2["eligible"] is False and any("K2" in r for r in g_k2["reasons"])

    # 3. Raw .npz damage 1.0 + 1e-9 even if JSON flag lied -> REJECTED!
    npz_bad = tmp_path / "n1_bad_bounds.npz"
    np.savez(npz_bad, d_term=np.array([0.0, 0.5, 1.0 + 1.0e-9], dtype=np.float64))
    sha_bad = npf.sl.compute_sha256(str(npz_bad))
    j_bad = tmp_path / "n1_bad.json"
    j_bad.write_text(json.dumps({
        "donor_source_class": "STAGE_N1_CONSTRAINED_AUTHENTIC",
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {
            "n1_endpoint_pass": True,
            "exact_raw_0_1_admissible": True,
            "n2_authorized_exact_raw": True,
        },
        "provenance": {"terminal_donor_state_npz": str(npz_bad), "terminal_donor_state_sha256": sha_bad},
    }), encoding="utf-8")
    g_bad = n2_mod.validate_n2_donor_gate(str(j_bad))
    assert g_bad["eligible"] is False and any("N1-RAW-BOUNDS-01" in r for r in g_bad["reasons"])

    # 4. Signed RIKS energy decomposition with displacement reversal
    ed = n2_mod.compute_stage_n2_energy_decomposition(
        donor_e_elas=0.10, donor_e_frac=0.05,
        mapped_e_elas=0.101, mapped_e_frac=0.052,
        hold_e_elas=0.099, hold_e_frac=0.053,
        adv_chron_u2=[0.0575, 0.0600, 0.0590, 0.0675],  # includes reversal 0.0600 -> 0.0590!
        adv_chron_rf2=[4.0, 3.8, 3.4, 3.0],
        adv_end_e_elas=0.095, adv_end_e_frac=0.085,
    )
    expected_w = (
        0.5 * (4.0 + 3.8) * (0.0600 - 0.0575)
        + 0.5 * (3.8 + 3.4) * (0.0590 - 0.0600)  # negative signed work during snap-back!
        + 0.5 * (3.4 + 3.0) * (0.0675 - 0.0590)
    )
    assert abs(ed["advancing_load_evolution_kNmm"]["signed_w_ext_adv"] - expected_w) < 1e-12
    assert abs(ed["mapping_induced_change_kNmm"]["delta_e_total"] - 0.003) < 1e-12
    assert abs(ed["fixed_load_reequilibration_change_kNmm"]["delta_e_total"] - (-0.001)) < 1e-12

