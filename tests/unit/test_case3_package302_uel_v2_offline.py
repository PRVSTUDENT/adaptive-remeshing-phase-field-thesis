# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package302_uel_v2_offline.py
===================================================
Stage I1 comprehensive 18-case offline mathematical, Fortran-ABI, node-mapping,
history-consistency, and commit-rollback verification suite for isolated Package 302.
"""

from __future__ import division, print_function

import importlib.util
import math
import os
import sys

import numpy as np
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG302_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "302_method_c_case3_uel_v2_r1")
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")


def _load_mod(unique_name, path):
    if unique_name in sys.modules:
        return sys.modules[unique_name]
    spec = importlib.util.spec_from_file_location(unique_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[unique_name] = mod
    spec.loader.exec_module(mod)
    return mod


v2 = _load_mod("test_pkg302_case3_uel_v2_r1", os.path.join(PKG302_DIR, "case3_uel_v2_r1.py"))


def _make_9node_fixture():
    nodes = {
        1: (0.0, 0.0), 2: (2.0, 0.0), 3: (4.0, 0.0),
        4: (0.0, 1.0), 5: (2.0, 1.0), 6: (4.0, 1.0),
        7: (0.0, 2.0), 8: (2.0, 2.0), 9: (4.0, 2.0),
    }
    quads = {1: (1, 2, 5, 4), 2: (4, 5, 8, 7)}
    tris = {3: (2, 3, 6), 4: (2, 6, 5), 5: (5, 6, 9), 6: (5, 9, 8)}
    mesh = {"nodes": nodes, "quads": quads, "tris": tris, "elements": {**quads, **tris}}
    props = (0.50, 0.0027, 210.0, 0.30, 1.0e-7)
    h_gp = {}
    for eid in (1, 2):
        for g in range(1, 5):
            h_gp[(eid, g)] = 0.001 if eid == 1 else 0.025
    for eid in (3, 4, 5, 6):
        h_gp[(eid, 1)] = 0.002 if eid in (3, 4) else 0.080
    return mesh, props, h_gp


def test_01_unconstrained_feasible_pure_free():
    mesh, props, h_gp = _make_9node_fixture()
    h_mild = {k: 0.002 for k in h_gp}
    lb = np.zeros(9)
    ub = np.ones(9)
    res = v2.solve_coupled_phase_u5_system(mesh, h_mild, props, lb, ub, pen_c=1.0)
    assert res["kkt"]["kkt_pass"] is True
    assert res["kkt"]["max_phi_abs"] <= 1.0e-12
    assert res["kkt"]["stationarity_u5_inf"] <= 1.0e-12
    assert np.max(np.abs(res["lam"])) <= 1.0e-12
    assert len(res["kkt"]["free_nodes_u5"]) == 9


def test_02_lower_bound_active_and_decomposed_multiplier_sign():
    mesh, props, _ = _make_9node_fixture()
    h_zero = {k: 0.0 for k in _make_9node_fixture()[2]}
    lb = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20])
    ub = np.ones(9)
    res = v2.solve_coupled_phase_u5_system(mesh, h_zero, props, lb, ub, pen_c=1.0)
    assert res["kkt"]["kkt_pass"] is True
    assert np.max(np.abs(res["d"] - lb)) <= 1.0e-12
    # Negative lam corresponds to positive lam_L = -lam (r_d - lam_L = 0 => r_d > 0)
    assert np.min(res["lam_l"]) > 0.0
    assert np.max(res["lam_u"]) == 0.0
    assert np.max(res["lam"]) < 0.0


def test_03_upper_bound_active_only():
    mesh, props, _ = _make_9node_fixture()
    h_high = {k: 2.0 for k in _make_9node_fixture()[2]}
    lb = np.zeros(9)
    # Free AT2 solution at H=2.0 is ~0.99865; use ub=0.95 to activate upper bound at all 9 nodes,
    # and also confirm physical ub=1.0 activation under mixed gradient H_INIT in test_04.
    ub = np.full(9, 0.95)
    res = v2.solve_coupled_phase_u5_system(mesh, h_high, props, lb, ub, pen_c=1.0)
    assert res["kkt"]["kkt_pass"] is True
    assert np.max(np.abs(res["d"] - 0.95)) <= 1.0e-12
    assert np.min(res["lam_u"]) > 0.0
    assert np.max(res["lam_l"]) == 0.0
    assert len(res["kkt"]["active_upper_nodes_u5"]) == 9


def test_04_mixed_lower_upper_free_and_05_06_pure_and_full_active():
    mesh, props, h_gp = _make_9node_fixture()
    lb = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20])
    ub = np.ones(9)
    res_mix = v2.solve_coupled_phase_u5_system(mesh, h_gp, props, lb, ub, pen_c=1.0)
    assert res_mix["kkt"]["kkt_pass"] is True
    assert res_mix["kkt"]["active_lower_nodes_u5"] == [1, 2, 4]
    assert res_mix["kkt"]["active_upper_nodes_u5"] == [9]
    assert len(res_mix["kkt"]["free_nodes_u5"]) == 5

    # Pure free with mild nonzero bounds strictly below solution
    h_mild = {k: 0.002 for k in h_gp}
    res_free = v2.solve_coupled_phase_u5_system(mesh, h_mild, props, np.full(9, 0.01), np.ones(9), pen_c=1.0)
    assert len(res_free["kkt"]["free_nodes_u5"]) == 9
    assert np.max(np.abs(res_free["lam"])) <= 1.0e-12

    # Fully constrained set: bounds narrow around mixed points so every node locks onto lb or ub
    lb_full = np.full(9, 0.99)
    lb_full[8] = 1.0
    res_full = v2.solve_coupled_phase_u5_system(mesh, {k: 0.001 for k in h_gp}, props, lb_full, np.ones(9), pen_c=1.0)
    assert len(res_full["kkt"]["free_nodes_u5"]) == 0


def test_07_equal_bounds_nonsingular_for_positive_and_negative_residual():
    mesh, props, h_gp = _make_9node_fixture()
    # Force equal bounds lb = ub = 1.0 on nodes 7,8,9 and lb = ub = 0.5 on nodes 4,5
    lb = np.array([0.1, 0.1, 0.1, 0.5, 0.5, 0.1, 1.0, 1.0, 1.0])
    ub = np.array([1.0, 1.0, 1.0, 0.5, 0.5, 1.0, 1.0, 1.0, 1.0])
    res = v2.solve_coupled_phase_u5_system(mesh, h_gp, props, lb, ub, pen_c=1.0)
    assert res["kkt"]["kkt_pass"] is True
    assert res["kkt"]["equal_bound_nodes"] == [4, 5, 7, 8, 9]
    assert abs(res["d"][3] - 0.5) <= 1.0e-12
    assert abs(res["d"][6] - 1.0) <= 1.0e-12
    assert abs(res["kkt"]["stationarity_u5_inf"]) <= 1.0e-12
    # Check Jacobian determinant of U5 block alone under equal bounds is non-singular: det([[k, 1], [-c, 0]]) = c > 0
    u5 = v2.u5_element_residual_and_tangent(1.0, 0.05, 1.0, 1.0, pen_c=2.5)
    assert u5["branch_name"] == "EQUAL_BOUND"
    mat = np.array([[0.05, 0.0], [0.0, 0.0]]) + u5["amatrx"]
    assert abs(np.linalg.det(mat) - 2.5) <= 1.0e-14


def test_08_infeasible_and_nonfinite_bounds_rejected():
    mesh, props, h_gp = _make_9node_fixture()
    with pytest.raises(v2.InfeasibleBoundsError):
        v2.solve_coupled_phase_u5_system(mesh, h_gp, props, np.full(9, 1.01), np.ones(9))
    with pytest.raises(v2.InfeasibleBoundsError):
        v2.solve_coupled_phase_u5_system(mesh, h_gp, props, np.full(9, -0.01), np.ones(9))
    bad_lb = np.zeros(9)
    bad_lb[0] = float("nan")
    with pytest.raises((v2.InfeasibleBoundsError, ValueError)):
        v2.solve_coupled_phase_u5_system(mesh, h_gp, props, bad_lb, np.ones(9))
    with pytest.raises(v2.InfeasibleBoundsError):
        v2.u5_element_residual_and_tangent(0.5, 0.0, 0.8, 0.7)


def test_09_missing_or_nonfinite_gp_history_rejected():
    mesh, props, h_gp = _make_9node_fixture()
    h_missing = dict(h_gp)
    del h_missing[(1, 3)]
    with pytest.raises((ValueError, KeyError)):
        v2.solve_coupled_phase_u5_system(mesh, h_missing, props, np.zeros(9), np.ones(9))
    h_nan = dict(h_gp)
    h_nan[(3, 1)] = float("nan")
    with pytest.raises(ValueError):
        v2.solve_coupled_phase_u5_system(mesh, h_nan, props, np.zeros(9), np.ones(9))


def test_10_11_12_u5_mapping_sparse_duplicate_missing_and_coincident_slit():
    # Sparse node IDs + RP 999999 + coincident slit flank nodes (IDs 501 and 502 both at (2.0, 1.0))
    nodes = {
        10: (0.0, 0.0), 25: (2.0, 0.0),
        501: (2.0, 1.0), 502: (2.0, 1.0),
        900: (0.0, 1.0), 45000: (0.0, 2.0),
        999999: (0.0, 2.0),  # mechanical RP - must be excluded from phase nodes
    }
    phase_elems = {1: (10, 25, 501, 900), 2: (900, 502, 45000)}
    offset = 10
    entries = v2.build_u5_node_mapping(phase_elems, nodes, u5_offset=offset)
    mapped_nids = [e["nid"] for e in entries]
    assert mapped_nids == [10, 25, 501, 502, 900, 45000]
    assert 999999 not in mapped_nids
    assert entries[2]["slot"] != entries[3]["slot"]  # coincident slit nodes independent!
    assert v2.validate_u5_node_mapping(entries, mapped_nids, offset, nodes)

    # Missing node mapping rejected
    with pytest.raises(ValueError, match="Missing"):
        v2.validate_u5_node_mapping(entries[:-1], mapped_nids, offset, nodes)
    # Duplicate node mapping rejected
    dup = list(entries) + [dict(entries[0], u5_eid=offset + 99, slot=99)]
    with pytest.raises(ValueError, match="Duplicate"):
        v2.validate_u5_node_mapping(dup, mapped_nids, offset, nodes)


def test_13_14_fd_tangent_and_switching_directional_derivative():
    # Away from switching points across all 4 branches
    eps = 1.0e-7
    cases = [
        (0.45, 0.002, 0.2, 0.9, 1.5),   # FREE
        (0.20, -0.05, 0.2, 0.9, 1.5),   # ACTIVE_LOWER
        (0.90, 0.05, 0.2, 0.9, 1.5),    # ACTIVE_UPPER
        (0.70, 0.02, 0.7, 0.7, 1.5),    # EQUAL_BOUND
    ]
    for d, lam, lb, ub, c in cases:
        base = v2.u5_element_residual_and_tangent(d, lam, lb, ub, pen_c=c)
        j_ana = base["amatrx"]
        j_fd = np.zeros((2, 2))
        r_dp = v2.u5_element_residual_and_tangent(d + eps, lam, lb, ub, pen_c=c)["residual"]
        r_dm = v2.u5_element_residual_and_tangent(d - eps, lam, lb, ub, pen_c=c)["residual"]
        r_lp = v2.u5_element_residual_and_tangent(d, lam + eps, lb, ub, pen_c=c)["residual"]
        r_lm = v2.u5_element_residual_and_tangent(d, lam - eps, lb, ub, pen_c=c)["residual"]
        j_fd[:, 0] = (r_dp - r_dm) / (2.0 * eps)
        j_fd[:, 1] = (r_lp - r_lm) / (2.0 * eps)
        assert np.max(np.abs(j_ana - j_fd)) <= 1.0e-9

    # Kink at z = d + lam/c == lb (d=0.2, lam=0.0, lb=0.2): check directional derivatives along (-1, 0) vs (+1, 0)
    c = 2.0
    r0 = v2.u5_element_residual_and_tangent(0.2, 0.0, 0.2, 1.0, pen_c=c)["residual"]
    r_left = v2.u5_element_residual_and_tangent(0.2 - eps, 0.0, 0.2, 1.0, pen_c=c)["residual"]
    r_right = v2.u5_element_residual_and_tangent(0.2 + eps, 0.0, 0.2, 1.0, pen_c=c)["residual"]
    dir_left = (r_left - r0) / eps   # ACTIVE_LOWER along (-1, 0): dR/d(-d) = [0, +c]
    dir_right = (r_right - r0) / eps  # FREE along (+1, 0): dR/d(+d) = [0, 0]
    assert np.max(np.abs(dir_left - np.array([0.0, c]))) <= 1.0e-8
    assert np.max(np.abs(dir_right - np.array([0.0, 0.0]))) <= 1.0e-8


def test_15_exact_kkt_equivalence_against_package301_pdas_and_c_scaling():
    mesh, props, h_gp = _make_9node_fixture()
    lb = np.array([0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20])
    ub = np.ones(9)
    nids, _, k_mat, f_vec = v2.assemble_phase_system(mesh, h_gp, l0=props[0], Gc=props[1])
    ref = v2.solve_box_pdas(k_mat, f_vec, lb, ub, tol=1.0e-13)
    ref_lam_signed = ref["lam_upper"] - ref["lam_lower"]

    for c_val in (0.01, 0.1, 1.0, 10.0, 100.0):
        got = v2.solve_coupled_phase_u5_system(mesh, h_gp, props, lb, ub, pen_c=c_val, tol=1.0e-13)
        assert got["kkt"]["kkt_pass"] is True
        assert np.max(np.abs(got["d"] - ref["d"])) <= 1.0e-12
        assert np.max(np.abs(got["lam"] - ref_lam_signed)) <= 1.0e-12
        assert got["kkt"]["stationarity_u5_inf"] <= 1.0e-12
        assert got["kkt"]["max_phi_abs"] <= 1.0e-12


def test_16_17_history_iterate_overshoot_isolation_and_cutback_rollback():
    # Sequence: Attempt 1 fails with huge transient POS_M overshoot (25.0) & healing (0.4), Attempt 2 has iter1=10.0 -> iter2=2.0
    seq = [
        {"iters": [(25.0, 0.99), (12.0, 0.40)], "converged": False},
        {"iters": [(10.0, 0.88), (2.0, 0.86)], "converged": True},
    ]
    legacy = v2.simulate_uel_v2_trial_iteration_sequence(seq, h_committed_init=0.5, d_lb_init=0.70, constr_mode=0)
    fixed = v2.simulate_uel_v2_trial_iteration_sequence(seq, h_committed_init=0.5, d_lb_init=0.70, constr_mode=1)
    # Legacy pollutes H with Attempt 2 iter1 overshoot (10.0)!
    assert legacy["h_committed"] == 10.0
    # Fixed UEL-v2 ignores Attempt 1 cutback AND ignores Attempt 2 iter1 transient overshoot!
    assert fixed["h_committed"] == 2.0
    assert fixed["d_committed"] == 0.86
    assert fixed["lb_committed"] == 0.86

    # Reject inadmissible commit at LOP=2 cleanly
    bad_seq = [{"iters": [(1.0, 0.65)], "converged": True}]
    with pytest.raises(v2.InfeasibleBoundsError):
        v2.simulate_uel_v2_trial_iteration_sequence(bad_seq, h_committed_init=0.5, d_lb_init=0.70, constr_mode=1)


def test_18_disabled_parity_deck_and_dat_parser_on_stage_h_dat():
    import glob
    mesh, props, h_gp = _make_9node_fixture()
    tmp_inp = os.path.join(PKG302_DIR, "_tmp_unit_parity_check.inp")
    try:
        steps = [
            "*STEP, NAME=S1\n*STATIC\n1.0, 1.0, 1e-6, 1.0\n*BOUNDARY\nN_BOT, 1, 2, 0.0\nN_TOP, 2, 2, 0.01\n*END STEP"
        ]
        v2.write_9node_uel_v2_probe_deck(
            tmp_inp, mesh["nodes"], mesh["quads"], mesh["tris"], props, h_gp, steps, constr_mode=0
        )
        txt = open(tmp_inp, "r", encoding="utf-8").read()
        assert "PROPERTIES=6" in txt
        assert "TYPE=U5" not in txt
    finally:
        if os.path.exists(tmp_inp):
            os.remove(tmp_inp)

    dat_files = sorted(
        p for p in glob.glob(os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_h1_closed_loop", "*", "*_dat.txt"))
        if not p.endswith("_DC_dat.txt")
    )
    assert dat_files
    blocks = v2.parse_all_node_print_blocks_from_dat(dat_files[0], component_names=("U3", "RF3"))
    assert len(blocks) == 2  # Step 1 and Step 2
    assert blocks[0]["step"] == 1 and len(blocks[0]["values"]) == 9
