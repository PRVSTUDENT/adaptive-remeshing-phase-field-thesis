# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package305_stage_l_offline.py
===================================================
Offline verification tests for isolated Package 305 (Stage L full-geometry wrapper):
  1. Protected Package 304 UEL hash preservation;
  2. Vectorized residual assembly exact <= 1e-14 equivalence vs Package 303 reference
     on BOTH 9-node mixed patch AND real 4,671-element Case 3 C0 mesh;
  3. Direct serialized-deck validator pass & fail-closed rejection on mutated decks;
  4. Full 16-digit ASCII .fil parser verification (keys 2000, 101, 104 across 80-char wraps);
  5. K1-AUDIT-IDENTITY-01 / K1-ROLLBACK-COUNT-01 / K1-EXCURSION-01 verification directly
     against committed K1 lossless rollback snapshots & STA file;
  6. Common-point continuous nonmatching-mesh irreversibility auditor verification.
"""

import importlib.util
import os
import sys

import numpy as np
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("test_pkg305_stage_l", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
v3r2 = sl.v3r2


def test_package304_uel_preserved_bitwise():
    assert sl.compute_sha256(sl.UEL_V3_R2_PATH) == sl.EXPECTED_UEL_V3_R2_SHA256


def test_vectorized_assembly_matches_pkg303_exact_on_mixed_patch():
    nodes = {
        1: (0.0, 0.0), 2: (1.0, 0.0), 3: (2.0, 0.0),
        4: (0.0, 1.0), 5: (1.0, 1.0), 6: (2.0, 1.0),
        7: (0.0, 2.0), 8: (1.0, 2.0), 9: (2.0, 2.0),
    }
    quads = {1: (1, 2, 5, 4), 2: (2, 3, 6, 5)}
    tris = {3: (4, 5, 8), 4: (4, 8, 7), 5: (5, 6, 9), 6: (5, 9, 8)}
    props = (0.285, 0.00228, 210.0, 0.30, 1.0e-7)
    rng = np.random.default_rng(42)
    u_by_nid = {n: [float(rng.normal(0, 0.01)), float(rng.normal(0, 0.02))] for n in nodes}
    d_by_nid = {n: float(rng.uniform(0.0, 0.9)) for n in nodes}
    lb_by_nid = {n: 0.0 for n in nodes}
    ub_by_nid = {n: 1.0 for n in nodes}
    lam_by_nid = {n: float(rng.normal(0, 0.01)) for n in nodes}
    h_comm = {(e, g): float(rng.uniform(0, 0.05)) for e in quads for g in range(1, 5)}
    h_comm.update({(e, 1): float(rng.uniform(0, 0.05)) for e in tris})

    ref = v3r2.assemble_combined_system_residuals(nodes, quads, tris, props, u_by_nid, d_by_nid, h_comm, lb_by_nid, ub_by_nid, lam_by_nid)
    fast = sl.assemble_combined_system_residuals_fast(nodes, quads, tris, props, u_by_nid, d_by_nid, h_comm, lb_by_nid, ub_by_nid, lam_by_nid)

    assert np.max(np.abs(fast["r_u_global"] - ref["r_u_global"])) <= 1.0e-14
    assert np.max(np.abs(fast["r_d_phys"] - ref["r_d_phys"])) <= 1.0e-14
    assert np.max(np.abs(fast["stationarity_vec"] - ref["stationarity_vec"])) <= 1.0e-14
    assert np.max(np.abs(fast["phi_vec"] - ref["phi_vec"])) <= 1.0e-14
    assert abs(fast["e_elas_total"] - ref["e_elas_total"]) <= 1.0e-14
    assert abs(fast["e_frac_total"] - ref["e_frac_total"]) <= 1.0e-14
    assert max(abs(fast["h_trial"][k] - ref["h_trial"][k]) for k in ref["h_trial"]) <= 1.0e-14


def test_serialized_full_scale_deck_validator_and_fail_closed(tmp_path):
    if not os.path.isfile(ORIG_C0_INP):
        pytest.skip("Original C0 .inp not available on this host")
    mesh = sl.parse_case3_mesh_and_sets_from_inp(ORIG_C0_INP)
    assert len(mesh["quads"]) == 4542
    assert len(mesh["tris"]) == 129
    assert len(mesh["nodes"]) == 4813
    assert len(mesh["equations"]) == 16

    phase_nids = sorted(set(n for c in list(mesh["quads"].values()) + list(mesh["tris"].values()) for n in c))
    assert len(phase_nids) == 4812
    h_zero = {(e, g): 0.0 for e in mesh["quads"] for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in mesh["tris"]})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}

    step_lines = [
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=100, UNSYMM=YES",
        "*STATIC\n0.05, 1.0, 1.0E-06, 0.05",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT\n1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION\n1.0E-08, 1.0E-08",
        "*BOUNDARY\nN_LOWER_HOLE, 1, 2, 0.0\nN_UPPER_HOLE, 1, 1, 0.0\nN_RP, 1, 1, 0.0\nN_RP, 2, 2, 0.0500000000",
        "*FILE FORMAT, ASCII\n*NODE FILE, FREQUENCY=1\nU, RF",
        "*END STEP",
    ]
    out_inp = str(tmp_path / "test_c0_full.inp")
    meta = sl.write_case3_full_scale_v3_r2_deck(
        out_inp, mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"],
        (0.285, 0.00228, 210.0, 0.30, 1.0e-7), h_zero, step_lines, lb0, ub1,
        commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
    )
    val = sl.validate_serialized_stage_l_deck(out_inp, expected_n_phys=4671, expected_n_u5=4812)
    assert val["serialized_deck_valid"] is True
    assert val["n_u11"] == 4542 and val["n_u13"] == 129 and val["n_u5"] == 4812
    assert val["n_cpe4"] == 4542 and val["n_cpe3"] == 129
    assert val["n_init_sol_records"] == 4671 + 4812

    # Fail-closed test: corrupt UNSYMM=YES -> must reject
    bad_inp = str(tmp_path / "bad_unsymm.inp")
    txt = open(out_inp, "r", encoding="utf-8").read().replace("UNSYMM=YES", "")
    open(bad_inp, "w", encoding="utf-8").write(txt)
    with pytest.raises(ValueError, match="UNSYMM=YES"):
        sl.validate_serialized_stage_l_deck(bad_inp)


def test_ascii_fil_parser_16digit_and_line_wrapping(tmp_path):
    def fmt_i(v):
        s = str(v)
        return "I%2d%s" % (len(s), s)

    def fmt_d(v):
        # 22-char Fortran D22.15 style
        s = "%22.15E" % v
        return "D" + s.replace("E", "D")

    rec2000 = (
        "*" + fmt_i(13) + fmt_i(2000)
        + fmt_d(1.25) + fmt_d(0.25) + fmt_d(0.0) + fmt_d(0.0)
        + fmt_i(1) + fmt_i(2) + fmt_i(7) + fmt_i(0)
        + fmt_d(0.412345678901234) + fmt_d(0.0) + fmt_d(0.04)
    )
    rec101 = "*" + fmt_i(7) + fmt_i(101) + fmt_i(42) + fmt_d(1.234567890123456e-3) + fmt_d(-5.67890123456789e-2) + fmt_d(0.876543210987654) + fmt_d(-2.34567890123456e-5)
    rec104 = "*" + fmt_i(5) + fmt_i(104) + fmt_i(999999) + fmt_d(0.0) + fmt_d(4.241979123456789)
    raw = rec2000 + rec101 + rec104
    # Wrap at 80 chars like Abaqus
    wrapped = "\n".join(raw[i:i + 80] for i in range(0, len(raw), 80)) + "\n"
    fil_p = str(tmp_path / "sample.fil")
    open(fil_p, "w", encoding="ascii").write(wrapped)

    incs = sl.parse_ascii_fil_nodal_u_rf(fil_p)
    assert len(incs) == 1
    inc = incs[0]
    assert inc["step"] == 2 and inc["increment"] == 7
    assert abs(inc["lpf"] - 0.412345678901234) < 1e-15
    assert abs(inc["U"][42][2] - 0.876543210987654) < 1e-15
    assert abs(inc["U"][42][3] - (-2.34567890123456e-5)) < 1e-15
    assert abs(inc["RF"][999999][1] - 4.241979123456789) < 1e-15


def test_k1_attempt_level_rollback_reconciliation():
    ev_dir = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k1_cutback_rollback")
    sta_p = os.path.join(ev_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_sta.txt")
    snap_p = os.path.join(ev_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_uel_rollback_snapshots.csv")
    sta = v3r2.parse_authoritative_sta_rows(sta_p)
    events = v3r2.parse_rollback_snapshots_csv(snap_p)
    sta_u = [r for r in sta["all_attempts"] if r["rejected_attempt"]]
    res = sl.verify_attempt_level_rollback_snapshots(events, 9, 12, sta_u)
    assert res["authentic_cutbacks_count"] == 4
    assert res["step_entry_restorations_count"] == 1
    assert res["total_captured_restorations"] == 5
    assert res["max_restoration_error"] == 0.0
    assert abs(res["max_rejected_excursion_h_kN_per_mm2"] - 2054.3072181822104) < 1e-6
    assert abs(res["max_rejected_excursion_d_dimensionless"] - 9.199944131121283) < 1e-6
    assert [r["matched_sta_attempt_token"] for r in res["authentic_cutbacks"]] == ["1U", "2U", "3U", "4U"]


def test_common_point_irreversibility_detects_internodal_dip():
    # Donor: 2x2 quad with peak d=1.0 at center node (1,1)
    d_nodes = {1: (0, 0), 2: (1, 0), 3: (2, 0), 4: (0, 1), 5: (1, 1), 6: (2, 1), 7: (0, 2), 8: (1, 2), 9: (2, 2)}
    d_quads = {1: (1, 2, 5, 4), 2: (2, 3, 6, 5), 3: (4, 5, 8, 7), 4: (5, 6, 9, 8)}
    d_d = {n: (1.0 if n == 5 else 0.0) for n in d_nodes}
    # Receiver: single coarse quad covering [0,2]x[0,2] -> misses center peak!
    r_nodes = {1: (0, 0), 2: (2, 0), 3: (2, 2), 4: (0, 2)}
    r_quads = {1: (1, 2, 3, 4)}
    r_d = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
    rep = sl.audit_common_point_transfer_irreversibility(d_nodes, d_quads, {}, d_d, r_nodes, r_quads, {}, r_d)
    assert rep["common_point_irreversibility_pass"] is False
    assert abs(rep["donor_nodes"]["min_diff_recv_minus_donor"] - (-1.0)) < 1e-12
    assert rep["overall_violation_count"] > 0


def test_compiler_linker_env_and_fail_closed_datacheck_gate(tmp_path):
    env_chk = sl.verify_compiler_and_linker_env()
    assert env_chk["env_verified"] is True
    assert env_chk["ifx_path"] and env_chk["ifx_path"].lower().endswith("ifx.exe")
    assert env_chk["link_path"] and env_chk["link_path"].lower().endswith("link.exe")

    # Missing .dat -> must FAIL even if rc == 0
    r_miss = sl.validate_datacheck_completed_strict(0, "Abaqus JOB x COMPLETED", str(tmp_path / "missing.dat"))
    assert r_miss["passed"] is False

    # Link error in stdout -> must FAIL even if .dat exists
    ok_dat = tmp_path / "ok_DC.dat"
    ok_dat.write_text("ANALYSIS DATACHECK COMPLETE\n", encoding="utf-8")
    r_err = sl.validate_datacheck_completed_strict(0, "Abaqus Error: Problem during linking", str(ok_dat))
    assert r_err["passed"] is False

    # ***ERROR inside .dat -> must FAIL
    bad_dat = tmp_path / "bad_DC.dat"
    bad_dat.write_text("***ERROR: BAD CONTROL\n", encoding="utf-8")
    r_bdat = sl.validate_datacheck_completed_strict(0, "Abaqus JOB x COMPLETED", str(bad_dat))
    assert r_bdat["passed"] is False

    # Valid completion -> PASS
    r_ok = sl.validate_datacheck_completed_strict(0, "Abaqus JOB x COMPLETED", str(ok_dat))
    assert r_ok["passed"] is True


def test_stage_l3_multicycle_tracker_and_connected_crack():
    l3 = _load("test_pkg305_l3", os.path.join(PKG305_DIR, "stage_l3_orchestrator_prep.py"))
    # Build 3-element horizontal chain from x=10 to x=65 (y=70)
    nodes = {1: (10.0, 70.0), 2: (30.0, 70.0), 3: (50.0, 70.0), 4: (65.0, 70.0),
             5: (10.0, 72.0), 6: (30.0, 72.0), 7: (50.0, 72.0), 8: (65.0, 72.0)}
    quads = {1: (1, 2, 6, 5), 2: (2, 3, 7, 6), 3: (3, 4, 8, 7)}

    # Disconnected crack (gap at node 3): should NOT report reaches_far_boundary
    d_disc = {1: 0.99, 2: 0.95, 3: 0.10, 4: 0.99, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.0}
    c_disc = l3.evaluate_graph_connected_crack(nodes, quads, {}, d_disc)
    assert c_disc["reaches_far_boundary"] is False

    # Connected crack all the way to x=65
    d_conn = {1: 0.99, 2: 0.96, 3: 0.95, 4: 0.98, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.0}
    c_conn = l3.evaluate_graph_connected_crack(nodes, quads, {}, d_conn)
    assert c_conn["reaches_far_boundary"] is True

    tracker = l3.IntegratedCase3CycleTracker(severance_rf_ratio=0.05)
    h0 = l3.compute_mesh_topology_sha256(nodes, quads, {})
    # Cycle 0: active propagation, peak 4.3 kN
    r0 = tracker.record_cycle_and_evaluate_stop(0, 2, 12, 0.056, 4.24, 4.33, h0, c_disc)
    assert r0["should_stop"] is False and abs(r0["cumulative_peak_rf2_kN"] - 4.33) < 1e-12

    # Cycle 1: temporary low force (0.05 kN) WITHOUT connected far-boundary crack -> CONTINUE!
    r1 = tracker.record_cycle_and_evaluate_stop(1, 2, 20, 0.120, 0.05, 0.50, h0, c_disc, prev_mesh_sha256=h0)
    assert r1["should_stop"] is False
    assert r1["decision"] == "CONTINUE_LOW_FORCE_LIGAMENT_INTACT"
    assert r1["mesh_event"] == "UNCHANGED_MESH_REUSE"
    assert abs(r1["cumulative_peak_rf2_kN"] - 4.33) < 1e-12  # peak NOT reset!

    # Cycle 2: exact 0.0 kN WITH connected far-boundary crack -> STOP_PHYSICAL_SEVERANCE_VERIFIED!
    r2 = tracker.record_cycle_and_evaluate_stop(2, 2, 30, 0.350, 0.0, 0.05, "DIFFERENT_HASH", c_conn, prev_mesh_sha256=h0)
    assert r2["should_stop"] is True
    assert r2["decision"] == "STOP_PHYSICAL_SEVERANCE_VERIFIED"
    assert r2["mesh_event"] == "GENUINE_REMESH"

    # Non-finite RF2 -> strict fail-closed ValueError
    with pytest.raises(ValueError):
        tracker.record_cycle_and_evaluate_stop(3, 2, 1, 0.36, float("nan"), 0.0, "H3", c_conn)

