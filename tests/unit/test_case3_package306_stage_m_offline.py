# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package306_stage_m_offline.py
===================================================
Offline negative & live toolchain tests for Stage M Package 306 launcher hardening
(L1-LAUNCHER-01..05). Zero Abaqus jobs launched.
"""

import importlib.util
import os
import sys
import time

import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ml = _load("test_pkg306_launcher", os.path.join(PKG306_DIR, "stage_m_launcher.py"))


def test_strict_toolchain_ifx_and_msvc_link_live():
    tc = ml.verify_toolchain_strict()
    assert tc["env_verified"] is True
    assert tc["returncode"] == 0
    assert tc["ifx_path"] and tc["ifx_path"].lower().endswith("ifx.exe")
    assert tc["msvc_link_path"] and "visual studio" in tc["msvc_link_path"].lower() and "msvc" in tc["msvc_link_path"].lower()
    assert "Intel" in tc["ifx_version"] or "ifx" in tc["ifx_version"].lower()
    assert "Incremental Linker" in tc["msvc_link_version"] or "Microsoft" in tc["msvc_link_version"]


def test_datacheck_gate_negative_cases_all_fail_closed(tmp_path):
    job_dc = "PK_C3_STAGE_M1_C0_CONSTR_DC"
    now = time.time()

    # 1. Missing DAT
    r1 = ml.validate_datacheck_completed_strict(0, f"Abaqus JOB {job_dc} COMPLETED", str(tmp_path / "missing.dat"), job_dc, now)
    assert r1["passed"] is False

    # 2. Empty DAT
    empty_dat = tmp_path / "empty.dat"
    empty_dat.write_text("", encoding="utf-8")
    r2 = ml.validate_datacheck_completed_strict(0, f"Abaqus JOB {job_dc} COMPLETED", str(empty_dat), job_dc, now)
    assert r2["passed"] is False

    # 3. Stale DAT (mtime older than launch)
    stale_dat = tmp_path / "stale.dat"
    stale_dat.write_text("ANALYSIS DATACHECK COMPLETE\n", encoding="utf-8")
    os.utime(stale_dat, (now - 120.0, now - 120.0))
    r3 = ml.validate_datacheck_completed_strict(0, f"Abaqus JOB {job_dc} COMPLETED", str(stale_dat), job_dc, now)
    assert r3["passed"] is False

    # 4. Wrong job identity
    good_dat = tmp_path / "good.dat"
    good_dat.write_text("ANALYSIS DATACHECK COMPLETE\n0 FATAL ERRORS\n", encoding="utf-8")
    r4 = ml.validate_datacheck_completed_strict(0, "Abaqus JOB WRONG_JOB_DC COMPLETED", str(good_dat), job_dc, now - 1.0)
    assert r4["passed"] is False

    # 5. Wrapper exit 0 despite linking failure
    r5 = ml.validate_datacheck_completed_strict(0, f"Abaqus Error: Problem during linking\nAbaqus JOB {job_dc} COMPLETED", str(good_dat), job_dc, now - 1.0)
    assert r5["passed"] is False

    # 6. Ambiguous 'completed' substring without exact job marker
    r6 = ml.validate_datacheck_completed_strict(0, "preprocessing step completed with warning", str(good_dat), job_dc, now - 1.0)
    assert r6["passed"] is False

    # 7. Real positive fatal errors in DAT vs 0 FATAL ERRORS
    fat_dat = tmp_path / "fatal.dat"
    fat_dat.write_text("ANALYSIS TERMINATED WITH 2 FATAL ERRORS\n", encoding="utf-8")
    r7 = ml.validate_datacheck_completed_strict(0, f"Abaqus JOB {job_dc} COMPLETED", str(fat_dat), job_dc, now - 1.0)
    assert r7["passed"] is False

    # 8. Genuine pass with '0 FATAL ERRORS' (must NOT false-trigger!)
    r8 = ml.validate_datacheck_completed_strict(0, f"Abaqus JOB {job_dc} COMPLETED", str(good_dat), job_dc, now - 1.0)
    assert r8["passed"] is True, r8["reasons"]


def test_once_only_local_reservation_ledger_blocks_retry(tmp_path):
    led = str(tmp_path / "ledger.json")
    ml.reserve_local_execution_once(led, "M1_DC", {"job": "PK_C3_STAGE_M1_C0_CONSTR_DC"})
    with pytest.raises(RuntimeError, match="Once-only reservation violated"):
        ml.reserve_local_execution_once(led, "M1_DC", {"job": "PK_C3_STAGE_M1_C0_CONSTR_DC"})


def test_no_orphan_abaqus_solvers_check():
    res = ml.check_no_orphan_abaqus_solvers()
    assert "clean" in res and isinstance(res["active_solver_processes"], list)


def test_m3_l3_connectivity_diagonal_q4_counterexample_rejected():
    m3 = _load("test_pkg306_m3", os.path.join(PKG306_DIR, "stage_m3_orchestrator_fixed.py"))
    # Single Q4 from x=10 to x=65: ONLY opposite diagonal corners (1 at (10,70) and 3 at (65,72)) damaged!
    nodes = {1: (10.0, 70.0), 2: (65.0, 70.0), 3: (65.0, 72.0), 4: (10.0, 72.0)}
    quads = {1: (1, 2, 3, 4)}
    d_diag = {1: 0.99, 2: 0.0, 3: 0.99, 4: 0.0}
    rep = m3.evaluate_topological_connected_crack(nodes, quads, {}, d_diag, 2, 10, "STATE_DIAG")
    assert rep["direct_notch_to_right_boundary"] is False
    assert rep["reaches_true_right_boundary"] is False


def test_m3_l3_two_ligament_hole_severance_and_short_of_boundary():
    m3 = _load("test_pkg306_m3", os.path.join(PKG306_DIR, "stage_m3_orchestrator_fixed.py"))
    # Build 3x3 Q4 grid with center element (1,1) REMOVED to form a genuine physical internal hole!
    # x in [10, 30, 50, 65], y in [60, 66, 70, 76]
    xs = [10.0, 30.0, 50.0, 65.0]
    ys = [60.0, 66.0, 70.0, 76.0]
    nodes = {}
    nid_of = {}
    nid = 1
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            nodes[nid] = (x, y)
            nid_of[(i, j)] = nid
            nid += 1
    quads = {}
    eid = 1
    for j in range(3):
        for i in range(3):
            if i == 1 and j == 1:
                continue  # Physical hole!
            quads[eid] = (nid_of[(i, j)], nid_of[(i + 1, j)], nid_of[(i + 1, j + 1)], nid_of[(i, j + 1)])
            eid += 1

    # 1. Two valid ligaments separated by physical hole:
    #    pre-hole: (0,2)->(1,2) [x=10->30, y=70 hits hole]; post-hole: (2,1)->(3,1) [x=50->65, y=66 from hole to right boundary]
    d_two = {n: 0.0 for n in nodes}
    for ij in [(0, 2), (1, 2), (2, 1), (3, 1)]:
        d_two[nid_of[ij]] = 0.96
    rep_two = m3.evaluate_topological_connected_crack(nodes, quads, {}, d_two, 2, 22, "STATE_2LIG")
    assert rep_two["n_internal_hole_loops"] == 1
    assert rep_two["direct_notch_to_right_boundary"] is False
    assert rep_two["pre_hole_ligament_severed"] is True
    assert rep_two["post_hole_ligament_severed"] is True
    assert rep_two["two_ligament_hole_severance"] is True
    assert rep_two["reaches_true_right_boundary"] is True

    # 2. Disconnected crack island near right boundary (pre-hole NOT reaching hole): must NOT sever
    d_isl = {n: 0.0 for n in nodes}
    for ij in [(0, 2), (2, 1), (3, 1)]:
        d_isl[nid_of[ij]] = 0.96
    rep_isl = m3.evaluate_topological_connected_crack(nodes, quads, {}, d_isl, 2, 23, "STATE_ISL")
    assert rep_isl["reaches_true_right_boundary"] is False

    # 3. Crack stopping just short of true right boundary (e.g. x=64.5 vs outer_xmax=65.0): must NOT sever
    nodes_short = dict(nodes)
    # Add column at x=64.5 inside rightmost strip? Even simpler: stop at x=50 (node (2,1) only, not (3,1))
    d_short = {n: 0.0 for n in nodes}
    for ij in [(0, 2), (1, 2), (2, 1)]:
        d_short[nid_of[ij]] = 0.96
    rep_short = m3.evaluate_topological_connected_crack(nodes, quads, {}, d_short, 2, 24, "STATE_SHORT")
    assert rep_short["reaches_true_right_boundary"] is False


def test_m3_l3_canonical_mesh_equivalence_renumbering_vs_refinement():
    m3 = _load("test_pkg306_m3", os.path.join(PKG306_DIR, "stage_m3_orchestrator_fixed.py"))
    nodes1 = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0), 5: (2.0, 0.0), 6: (2.0, 1.0)}
    quads1 = {1: (1, 2, 3, 4), 2: (2, 5, 6, 3)}
    # Renumber every node (+100) and element (+500), cyclically rotate & reverse vertex order
    nodes2 = {k + 100: v for k, v in nodes1.items()}
    quads2 = {502: (103, 106, 105, 102), 501: (104, 103, 102, 101)}
    h1 = m3.compute_canonical_physical_mesh_sha256(nodes1, quads1, {})
    h2 = m3.compute_canonical_physical_mesh_sha256(nodes2, quads2, {})
    assert h1 == h2
    assert m3.classify_mesh_change_canonical(h1, h2) == "UNCHANGED_MESH_REUSE"

    # Genuine refinement (split element 2 into two triangles)
    tris3 = {2: (2, 5, 6), 3: (2, 6, 3)}
    h3 = m3.compute_canonical_physical_mesh_sha256(nodes1, {1: (1, 2, 3, 4)}, tris3)
    assert h3 != h1
    assert m3.classify_mesh_change_canonical(h1, h3) == "GENUINE_REMESH"


def test_m3_l3_stopping_compressive_rejection_and_provenance_binding():
    m3 = _load("test_pkg306_m3", os.path.join(PKG306_DIR, "stage_m3_orchestrator_fixed.py"))
    tracker = m3.QualifiedCase3CycleTracker(severance_rf_ratio=0.05)

    crack_ok = {
        "bound_step": 2, "bound_increment": 10, "bound_state_sha256": "SHA_C0",
        "damage_representation": "AUTHENTIC_SOLVER_NATIVE_FIL_U3",
        "direct_notch_to_right_boundary": False, "two_ligament_hole_severance": False,
        "reaches_true_right_boundary": False,
    }
    r0 = tracker.record_cycle_and_evaluate_stop(0, 2, 10, "SHA_C0", 0.056, 4.24, 4.33, "CAN_0", "RAW_0", crack_ok)
    assert r0["should_stop"] is False and abs(r0["cumulative_peak_rf2_kN"] - 4.33) < 1e-12

    # Large negative compressive RF2 = -2.0 kN with severed crack: MUST NOT accept as severance!
    crack_c1 = dict(crack_ok, bound_increment=20, bound_state_sha256="SHA_C1", two_ligament_hole_severance=True, reaches_true_right_boundary=True)
    r1 = tracker.record_cycle_and_evaluate_stop(1, 2, 20, "SHA_C1", 0.15, -2.0, 0.1, "CAN_1", "RAW_1", crack_c1, prev_canonical_mesh_sha256="CAN_0")
    assert r1["should_stop"] is False
    assert r1["decision"] == "CONTINUE_COMPRESSIVE_FORCE_NOT_SEVERED"

    # Mismatched provenance -> fail-closed ValueError!
    with pytest.raises(ValueError, match="L3-STOP-PROVENANCE-01"):
        tracker.record_cycle_and_evaluate_stop(2, 2, 25, "SHA_C2_REAL", 0.35, 0.0, 0.05, "CAN_2", "RAW_2", crack_c1)

    # Exact zero RF2 + matching authenticated severed crack -> STOP_PHYSICAL_SEVERANCE_VERIFIED!
    crack_c2 = dict(crack_c1, bound_increment=25, bound_state_sha256="SHA_C2_REAL")
    r2 = tracker.record_cycle_and_evaluate_stop(2, 2, 25, "SHA_C2_REAL", 0.35, 0.0, 0.05, "CAN_2", "RAW_2", crack_c2, prev_canonical_mesh_sha256="CAN_1")
    assert r2["should_stop"] is True
    assert r2["decision"] == "STOP_PHYSICAL_SEVERANCE_VERIFIED"


def test_hp_deck_u5_coord_precision_and_256char_limit_on_full_case3_mesh(tmp_path):
    orig_c0 = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
    if not os.path.isfile(orig_c0):
        pytest.skip("Original C0 .inp not present")
    sl = _load("test_pkg305_for_hp_check", os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale", "stage_l_full_scale.py"))
    mesh = sl.parse_case3_mesh_and_sets_from_inp(orig_c0)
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
    out_inp = str(tmp_path / "hp_c0_full.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        out_inp, mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"],
        (0.285, 0.00228, 210.0, 0.30, 1.0e-7), h_zero, steps, lb0, ub1,
    )
    val_gen = sl.validate_serialized_stage_l_deck(out_inp, expected_n_phys=4671, expected_n_u5=4812)
    assert val_gen["serialized_deck_valid"] is True
    val_hp = ml.validate_serialized_u5_coord_precision(out_inp, max_coord_err=1.0e-12)
    assert val_hp["u5_coord_precision_valid"] is True
    assert val_hp["n_u5_checked"] == 4812
    assert val_hp["max_dx_mm"] <= 1.0e-12
    assert val_hp["max_dy_mm"] <= 1.0e-12
    assert val_hp["max_line_len_chars"] <= 256

    # Confirm the legacy %14.7e M1 deck fails the strict 1e-12 coord precision check!
    m1_legacy_inp = r"D:\mc3_local\stage_m\m1_c0_constr\PK_C3_STAGE_M1_C0_CONSTR.inp"
    if os.path.isfile(m1_legacy_inp):
        with pytest.raises(ValueError, match="U5 coord precision violation"):
            ml.validate_serialized_u5_coord_precision(m1_legacy_inp, max_coord_err=1.0e-6)


