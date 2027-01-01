#!/usr/bin/env python3
"""V1.1 R3 regressions: c10 local-patch center coverage/exemption + cost classification."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic
import autonomous_driver_abaqus as ada
import autonomous_driver_v1 as core


def _two_fine_squares(l0=0.0075):
    h = 0.4 * l0
    nodes = {
        1: (0.0, 0.0), 2: (h, 0.0), 3: (2 * h, 0.0),
        4: (0.0, h), 5: (h, h), 6: (2 * h, h),
        7: (0.0, 2 * h), 8: (h, 2 * h), 9: (2 * h, 2 * h),
    }
    quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5], 3: [4, 5, 8, 7], 4: [5, 6, 9, 8]}
    mesh = aic.MeshModel(
        nodes=nodes, quads=quads, tris={},
        n_top={7, 8, 9}, n_bottom={1, 2, 3}, n_pin={1},
        elem_levels={}, parent_map={}, hanging_ties=[],
        slit_y=0.0, slit_a0=0.0,
    )
    return mesh, h


def test_c10_centers4_covered2_exempt2_pass_with_zero_pending():
    mesh, h = _two_fine_squares(0.0075)
    h_allowed = 0.5 * 0.0075
    assert h <= h_allowed
    # 4 centers: 2 interior element centers (covered), 1 at hole rim, 1 outside plate domain (explicitly exempt).
    centers = [[0.5 * h, 0.5 * h], [1.5 * h, 1.5 * h], [1.0 + 0.1, 0.5], [-0.01, 0.5]]
    res = ada.audit_local_patch_center_coverage(
        mesh, centers, h_allowed,
        plate_bounds=[0.0, 2.0 * h, 0.0, 2.0 * h],
        circles=[{"cx": 1.0, "cy": 0.5, "r": 0.1}],
        hole_clearance_mm=0.03, slit_y=0.0, slit_a0=0.0,
    )
    assert res["centers_count"] == 4
    assert res["covered_centers"] == 2
    assert res["exempt_centers"] == 2
    assert res["uncovered_centers"] == 0
    assert res["all_covered_or_exempt"] is True
    assert res["h_at_centers_ok"] is True
    assert res["max_min_h_at_centers_mm"] is not None
    assert res["max_min_h_at_centers_mm"] <= h_allowed + 1e-12
    statuses = [d["status"] for d in res["center_details"]]
    assert statuses.count("COVERED") == 2
    assert statuses.count("EXPLICIT_GEOMETRY_EXEMPT") == 2


def test_interior_uncovered_center_fails_closed_with_no_remedy():
    mesh, h = _two_fine_squares(0.0075)
    h_allowed = 0.5 * 0.0075
    # Center far inside the plate but not in any element (mesh only covers a small corner).
    centers = [[0.5 * h, 0.5 * h], [10.0, 10.0]]
    res = ada.audit_local_patch_center_coverage(
        mesh, centers, h_allowed,
        plate_bounds=[0.0, 100.0, 0.0, 100.0],
        circles=[], slit_y=0.0, slit_a0=0.0,
    )
    assert res["covered_centers"] == 1
    assert res["exempt_centers"] == 0
    assert res["uncovered_centers"] == 1
    assert res["all_covered_or_exempt"] is False
    assert any(d["status"] == "UNCOVERED_NO_REMEDY" for d in res["center_details"])


def test_accepted_history_row_donor_uses_actual_stop_endpoint_not_target():
    row = {
        "kind": "CYCLE_ATTEMPT", "accepted": True, "attempt_id": "cycle09_att01_h0",
        "attempt_dir_rel": "attempts/cycle09_att01_h0",
        "source_inp": "attempts/cycle09_att01_h0/INP.inp", "label": "C9",
        "u2_end_mm": 0.00599014, "target_u2_mm": 0.0061963929,
        "rf2_end_kN": 0.42610492, "e_el_end_kNmm": 0.001, "e_fr_end_kNmm": 0.0002,
        "max_d_end": 1.0, "tip_x_mm": 0.5908, "tip_y_mm": 0.5694,
        "primary_tip_x_mm": 0.6082, "primary_tip_y_mm": 0.5591,
        "elems": 7367, "n_nodes": 6520, "q4": 5127, "t3": 2240,
        "terminal_step": 2, "terminal_inc": 25, "cutoff_step": 2, "cutoff_inc": 25,
    }
    st = core.donor_state_from_accepted_history_row(row, run_dir=None)
    assert st["u2_mm"] == 0.00599014
    assert st["u2_mm"] <= row["target_u2_mm"]


def test_cost_accounting_counts_stop_and_accept_as_accepted():
    history = [
        {"kind": "COARSE_DONOR", "status": "ACCEPTED", "accepted": True,
         "solver_wall_sec": 100.0, "driver_wall_sec": 110.0, "monitoring_overhead_sec": 1.0},
        {"kind": "CYCLE_ATTEMPT", "status": "ACCEPTED", "accepted": True,
         "attempt_id": "c1", "cycle": 1, "solver_wall_sec": 10.0, "driver_wall_sec": 12.0},
        {"kind": "CYCLE_ATTEMPT", "status": "ACCEPTED_STOP_AND_ACCEPT", "accepted": True,
         "attempt_id": "c2", "cycle": 2, "solver_wall_sec": 20.0, "driver_wall_sec": 25.0,
         "monitoring_overhead_sec": 5.0},
        {"kind": "CYCLE_ATTEMPT", "status": "ACCEPTED_DOCUMENTED_SNAP", "accepted": True,
         "attempt_id": "c2s", "cycle": 2, "solver_wall_sec": 15.0, "driver_wall_sec": 18.0},
        {"kind": "CYCLE_ATTEMPT", "status": "REJECTED_COVERAGE_GUARD", "accepted": False,
         "attempt_id": "c3", "cycle": 3, "solver_wall_sec": 7.0, "driver_wall_sec": 8.0},
    ]
    dummy = SimpleNamespace(history=history, case_id="case2", mode="real")
    cost = core.AutonomousDriver._build_cost_accounting(dummy)
    t = cost["totals"]
    assert t["accepted_cycle_attempts_count"] == 3
    assert t["accepted_solver_wall_sec"] == 45.0
    assert t["rejected_attempts_count"] == 1
    assert t["rejected_solver_wall_sec"] == 7.0
    assert t["total_solver_wall_sec_incl_rejected"] == 152.0
    assert t["monitoring_overhead_sec_total"] == 6.0
    bd = core.AutonomousDriver._build_cycle_cost_breakdown(dummy)
    bt = bd["totals"]
    assert bt["accepted_cycle_attempts_count"] == 3
    assert bt["accepted_solve_sec"] == 45.0
    assert bt["rejected_solve_sec"] == 7.0
