#!/usr/bin/env python3
"""Offline unit tests for REDUCED V1.1 STOP-AND-ACCEPT (HND-106).

Covers:
  1. Live trigger: d>=0.50 within max(1.5*l0, expected+0.5*l0) & d>=0.30 reaching boundary
  2. Stop-frame transfer: mutually complete (step, inc) selection ignoring partial frames
  3. Graded safety guard: d>=0.50 in h>l0/2 rejects, d>=0.30 in h>l0 rejects, d=0.35 in ring1 passes
  4. Multi-hotspot & hole re-nucleation trigger independently of primary tip
  5. Immediate trigger (distance<=0 / first obs / no Step-2 frame guard)
  6. Healing=0 & hold gate & documented-snap remain strictly enforced
  7. Fine stepping (initiation / peak / new hotspot / 6*l0 hole / 2nd RF rise) & advance cap
  8. Exact shifted pre-patch along tip travel direction
  9. live_odb_metrics_producer.py Python 2.7 / Abaqus compatibility check
"""
from __future__ import annotations

import ast
import math
import sys
from pathlib import Path

import pytest

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic
import autonomous_driver_abaqus as ada
import autonomous_driver_v1 as core
import live_odb_metrics_producer as prod


def _v1_1_cfg(l0: float = 0.0075, *, with_hole: bool = True) -> dict:
    geom = {
        "slit_y": 0.5,
        "slit_a0": 0.5,
        "expected_holes": 1 if with_hole else 0,
        "plate_bounds": [0.0, 1.0, 0.0, 1.0],
    }
    if with_hole:
        geom["hole_center"] = [0.65, 0.65]
        geom["hole_radius"] = 0.10
    return {
        "schema": "AUTONOMOUS_DRIVER_CASE_CONFIG_V1",
        "case_id": "case2" if with_hole else "case1",
        "l0_mm": l0,
        "material": {"E_gpa": 210.0, "nu": 0.30, "gc_kn_mm": 0.0027, "k_res": 1e-7},
        "geometry": geom,
        "coarse_donor": {
            "deck_rel": "dummy.inp",
            "uel_rel": "dummy.for",
            "job_base": "DUMMY",
            "causal_cutoff": {"rule": "max_d_threshold", "threshold": 0.30},
        },
        "cycle": {
            "refinement": {"strategy": "red_green_current", "ratio": 1.25},
            "u2_advance_mm": 0.0006,
            "step2_num_increments": 60,
            "step2_max_u2_increment_mm": 1e-5,
            "step2_ramp": "linear_hold",
            "hold_gate_pct": 5.0,
            "max_halvings": 3,
            "max_cycles": 80,
            "severance": {"rf2_fraction_of_peak": 0.05},
            "stop_and_accept": {
                "enabled": True,
                "d50_trigger_l0_mult": 1.5,
                "extra_margin_l0_mult": 0.5,
                "early_threshold": 0.30,
                "mature_threshold": 0.50,
                "pre_patch_from_stop_front": True,
                "pre_patch_shift_l0_mult": 1.0,
                "fine_stepping": {
                    "factor": 0.5,
                    "hole_proximity_l0_mult": 6.0,
                    "near_peak_rf2_fraction": 0.90,
                    "second_rf_rise_drop_fraction": 0.02,
                },
            },
            "documented_snap_accept": {
                "enabled": True,
                "invariant_abs_tol_pct": 0.0005,
                "require_coverage_guard_passed": True,
                "require_falling_rf2": True,
                "require_healing_zero": True,
                "require_invariant_hold_across_halvings": True,
                "disclose": True,
            },
        },
        "coverage_guard": {
            "enabled": True,
            "damage_threshold": 0.30,
            "hotspot_damage_threshold": 0.30,
            "refined_h_over_l0": 0.5,
            "tip_margin_l0": 2.0,
            "ahead_h_guard_l0": 4.0,
            "coarse_ahead_policy": "enlarge_path_ahead_retry",
            "max_coarse_ahead_enlargements": 8,
            "max_coverage_halvings": 10,
            "local_patch": {
                "enabled": True,
                "max_local_patches": 4,
                "radius_l0_mult": 1.0,
                "directional_ahead_l0_mult": 4.0,
            },
            "graded_safety": {
                "enabled": True,
                "fine_h_over_l0": 0.5,
                "ring1_h_over_l0": 1.0,
                "early_threshold": 0.30,
                "mature_threshold": 0.50,
            },
        },
    }


def _make_strip_mesh(l0: float = 0.01):
    """Build a 3-zone strip along x: fine (h=0.4*l0), ring1 (h=0.8*l0), coarse (h=1.6*l0)."""
    nodes = {}
    quads = {}
    nid = 1
    eid = 1
    # Helper to add a quad grid block cleanly
    def add_block(x0, x1, y0, y1, nx, ny):
        nonlocal nid, eid
        dx = (x1 - x0) / nx
        dy = (y1 - y0) / ny
        grid = {}
        for j in range(ny + 1):
            for i in range(nx + 1):
                nodes[nid] = (x0 + i * dx, y0 + j * dy)
                grid[(i, j)] = nid
                nid += 1
        for j in range(ny):
            for i in range(nx):
                quads[eid] = [grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]]
                eid += 1
        return grid

    # Zone 1: fine x in [0, 4*l0], h = 0.4*l0 (10x10)
    add_block(0.0, 4.0 * l0, 0.0, 4.0 * l0, 10, 10)
    # Zone 2: ring1 x in [4*l0, 7.2*l0], h = 0.8*l0 (4x4)
    add_block(4.0 * l0, 7.2 * l0, 0.0, 3.2 * l0, 4, 4)
    # Zone 3: coarse x in [7.2*l0, 13.6*l0], h = 1.6*l0 (4x4)
    add_block(7.2 * l0, 13.6 * l0, 0.0, 6.4 * l0, 4, 4)

    mesh = aic.MeshModel(
        nodes=nodes, quads=quads, tris={},
        n_top={n for n, (_x, y) in nodes.items() if abs(y - 4.0 * l0) < 1e-12},
        n_bottom={n for n, (_x, y) in nodes.items() if abs(y) < 1e-12},
        n_pin={1},
        elem_levels={e: 0 for e in quads},
        parent_map={}, hanging_ties=[],
        slit_y=0.5, slit_a0=0.5,
    )
    elem_h = {e: ada.element_char_size_mm(mesh, e) for e in quads}
    return mesh, elem_h


def test_01_stop_and_accept_predictive_margin_and_d30_trigger():
    l0 = 0.0075
    cfg = _v1_1_cfg(l0)
    # Case A: safe (d50 at 2.0*l0 > 1.5*l0, d30 at 0.5*l0 > 0)
    obs_safe = [{
        "step": "Step-2-Advance", "increment": 5, "frame_value": 0.1,
        "u2_mm": 0.0051, "rf2_kN": 0.50,
        "expected_tip_advance_before_next_check_mm": 0.0,
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.51, 0.50],
            "d50_min_dist_to_gt_half_mm": 2.0 * l0,
            "d30_min_dist_to_gt_half_mm": 0.5 * l0,
            "d30_reaches_gt_half_boundary": False,
        }],
    }]
    r_safe = core.evaluate_stop_and_accept_monitor(cfg, obs_safe)
    assert r_safe["enabled"] is True
    assert r_safe["stop_and_accept"] is False

    # Case B: d50 within 1.5*l0 -> triggers
    obs_d50 = [{
        "step": "Step-2-Advance", "increment": 6, "frame_value": 0.12,
        "u2_mm": 0.00512, "rf2_kN": 0.49,
        "expected_tip_advance_before_next_check_mm": 0.0,
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.515, 0.50],
            "d50_min_dist_to_gt_half_mm": 1.45 * l0,
            "d50_closest_xy_mm": [0.515, 0.50],
            "d30_min_dist_to_gt_half_mm": 0.4 * l0,
            "d30_reaches_gt_half_boundary": False,
        }],
    }]
    r_d50 = core.evaluate_stop_and_accept_monitor(cfg, obs_d50)
    assert r_d50["stop_and_accept"] is True
    assert any("D50_WITHIN" in s for s in r_d50["reasons"])
    assert math.isclose(r_d50["predictive_margin_mm"], 1.5 * l0, rel_tol=1e-9)

    # Case C: predictive margin expands beyond 1.5*l0 when expected tip advance is large!
    obs_fast = [{
        "step": "Step-2-Advance", "increment": 7, "frame_value": 0.14,
        "u2_mm": 0.00514, "rf2_kN": 0.48,
        "expected_tip_advance_before_next_check_mm": 2.0 * l0,  # -> margin = 2.5*l0
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.52, 0.50],
            "d50_min_dist_to_gt_half_mm": 2.2 * l0,
            "d30_min_dist_to_gt_half_mm": 0.8 * l0,
        }],
    }]
    r_fast = core.evaluate_stop_and_accept_monitor(cfg, obs_fast)
    assert r_fast["stop_and_accept"] is True
    assert math.isclose(r_fast["predictive_margin_mm"], 2.5 * l0, rel_tol=1e-9)

    # Case D: d30 reaches boundary even though d50 is far behind
    obs_d30 = [{
        "step": "Step-2-Advance", "increment": 8, "frame_value": 0.16,
        "u2_mm": 0.00516, "rf2_kN": 0.47,
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.51, 0.50],
            "d50_min_dist_to_gt_half_mm": 3.0 * l0,
            "d30_min_dist_to_gt_half_mm": 0.0,
            "d30_closest_xy_mm": [0.53, 0.50],
            "d30_reaches_gt_half_boundary": True,
        }],
    }]
    r_d30 = core.evaluate_stop_and_accept_monitor(cfg, obs_d30)
    assert r_d30["stop_and_accept"] is True
    assert any("D30_REACHES" in s for s in r_d30["reasons"])


def test_02_mutually_complete_stop_frame_selection():
    odb = {
        "steps": [
            {"step_name": "Step-1-Hold", "frames": [
                {"increment": 1, "sdvs": {"SDV1": [[1, 1, 0.1]], "SDV2": [[1, 1, 1.0]]}},
            ]},
            {"step_name": "Step-2-Advance", "frames": [
                {"increment": 5, "sdvs": {"SDV1": [[1, 1, 0.3]], "SDV2": [[1, 1, 2.0]]}},
                {"increment": 6, "sdvs": {"SDV1": [[1, 1, 0.4]], "SDV2": [[1, 1, 3.0]]}},
                # inc 7 in ODB but missing/truncated in DAT -> must be ignored!
                {"increment": 7, "sdvs": {"SDV1": [[1, 1, 0.5]], "SDV2": [[1, 1, 4.0]]}},
            ]},
        ]
    }
    dat_incs = {
        (1, 1): {"rp": {"u2": 0.005, "rf2": 0.5}, "phys": {1: (0.0, 0.0, 0.1)}},
        (2, 5): {"rp": {"u2": 0.0051, "rf2": 0.51}, "phys": {1: (0.0, 0.0, 0.3)}},
        (2, 6): {"rp": {"u2": 0.0052, "rf2": 0.52}, "phys": {1: (0.0, 0.0, 0.4)}},
        # inc 7 has truncated empty phys -> must be ignored!
        (2, 7): {"rp": {"u2": 0.0053, "rf2": None}, "phys": {}},
    }
    sel = ada.select_latest_mutually_complete_frame(dat_incs, odb, min_step=2)
    assert sel is not None
    step_i, inc_i, _fr = sel
    assert (step_i, inc_i) == (2, 6)

    # No Step-2 complete frame -> returns None (fail-closed)
    dat_step1_only = {(1, 1): dat_incs[(1, 1)]}
    assert ada.select_latest_mutually_complete_frame(dat_step1_only, odb, min_step=2) is None


def test_03_graded_safety_guard_ring1_allowed_coarse_rejected():
    l0 = 0.01
    cfg = _v1_1_cfg(l0)
    mesh, elem_h = _make_strip_mesh(l0)

    # d=0.35 inside ring1 (0.5*l0 < h <= l0) -> ALLOWED!
    d_ring1_ok = {n: 0.0 for n in mesh.nodes}
    for n, (x, _y) in mesh.nodes.items():
        if 4.0 * l0 <= x <= 6.5 * l0:
            d_ring1_ok[n] = 0.35
    gm_ok = ada.compute_graded_safety_metrics(mesh, d_ring1_ok, elem_h, l0)
    assert gm_ok["d50_in_coarse_gt_half_count"] == 0
    assert gm_ok["d30_in_coarse_gt_ring1_count"] == 0
    ev_ok = core.evaluate_coverage_guard(cfg, {"coverage_guard": gm_ok})
    assert ev_ok["passed"] is True
    assert ev_ok["graded_safety"] is True

    # d=0.55 inside ring1 (h > l0/2) -> REJECTED!
    d_50_ring1 = dict(d_ring1_ok)
    for n, (x, _y) in mesh.nodes.items():
        if 4.5 * l0 <= x <= 5.5 * l0:
            d_50_ring1[n] = 0.55
    gm_50 = ada.compute_graded_safety_metrics(mesh, d_50_ring1, elem_h, l0)
    assert gm_50["d50_in_coarse_gt_half_count"] > 0
    ev_50 = core.evaluate_coverage_guard(cfg, {"coverage_guard": gm_50})
    assert ev_50["passed"] is False
    assert any("GRADED_SAFETY_D50_IN_COARSE_GT_HALF" in r for r in ev_50["reasons"])

    # d=0.35 inside coarse zone (h > l0) -> REJECTED!
    d_30_coarse = {n: 0.0 for n in mesh.nodes}
    for n, (x, _y) in mesh.nodes.items():
        if x >= 8.0 * l0:
            d_30_coarse[n] = 0.35
    gm_30 = ada.compute_graded_safety_metrics(mesh, d_30_coarse, elem_h, l0)
    assert gm_30["d30_in_coarse_gt_ring1_count"] > 0
    ev_30 = core.evaluate_coverage_guard(cfg, {"coverage_guard": gm_30})
    assert ev_30["passed"] is False
    assert any("GRADED_SAFETY_D30_IN_COARSE_GT_RING1" in r for r in ev_30["reasons"])
    # And rollback policy routes GRADED_SAFETY_ to local patch retry!
    assert core.coverage_rollback_policy_for_reasons(
        cfg, ev_30["reasons"], coverage_local_patch_level=0
    ) == core.COVERAGE_ROLLBACK_LOCAL_PATCH


def test_04_multi_hotspot_and_hole_renucleation_trigger():
    l0 = 0.0075
    # Two disjoint blocks: primary fine block + hole-rim fine block beside coarse element
    nodes = {
        # Primary block: 2x2 grid of h = 0.4*l0
        1: (0.0, 0.0), 2: (0.4 * l0, 0.0), 3: (0.4 * l0, 0.4 * l0), 4: (0.0, 0.4 * l0),
        5: (0.8 * l0, 0.0), 6: (0.8 * l0, 0.4 * l0),
        # Far-away hole-rim fine element (h=0.4*l0) sharing an edge with coarse (h=1.2*l0)
        10: (0.75, 0.50), 11: (0.75 + 0.4 * l0, 0.50), 12: (0.75 + 0.4 * l0, 0.50 + 0.4 * l0), 13: (0.75, 0.50 + 0.4 * l0),
        14: (0.75 + 1.6 * l0, 0.50), 15: (0.75 + 1.6 * l0, 0.50 + 1.2 * l0), 16: (0.75 + 0.4 * l0, 0.50 + 1.2 * l0),
    }
    elements = {
        1: [1, 2, 3, 4],
        2: [2, 5, 6, 3],
        10: [10, 11, 12, 13],  # fine hole-rim
        11: [11, 14, 15, 16],  # coarse adjacent to hole-rim (shares nodes 11, 12? actually edge 11-16)
    }
    # Connect coarse right at node 11-12 so boundary edge is exact
    nodes[16] = (0.75 + 0.4 * l0, 0.50 + 0.4 * l0)
    elements[11] = [11, 14, 15, 12]
    ed = {1: 0.65, 2: 0.05, 10: 0.55, 11: 0.0}  # primary safe, hole rim re-nucleating right at boundary!
    obs = prod.compute_live_observation_v1_1(nodes, elements, ed, l0, increment=4, step="Step-2-Advance")
    assert obs["hotspot_count"] == 2
    ev = core.evaluate_stop_and_accept_monitor(_v1_1_cfg(l0), [obs])
    assert ev["stop_and_accept"] is True
    assert any("HS1" in r for r in ev["reasons"])


def test_05_immediate_trigger_and_healing_snap_guards():
    l0 = 0.0075
    cfg = _v1_1_cfg(l0)
    # Immediate trigger on increment 0/1 with d30 at boundary
    obs_imm = [{
        "step": "Step-2-Advance", "increment": 1,
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.51, 0.50],
            "d50_min_dist_to_gt_half_mm": 0.0,
            "d30_min_dist_to_gt_half_mm": 0.0,
            "d30_reaches_gt_half_boundary": True,
        }],
    }]
    ev = core.evaluate_stop_and_accept_monitor(cfg, obs_imm)
    assert ev["stop_and_accept"] is True
    assert ev["immediate_trigger"] is True

    # Healing=0 & hold gate remain STRICT even on stop-and-accept
    donor = {"u2_mm": 0.005, "rf2_kN": 0.50}
    m_heal = {
        "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
        "rf2_hold_end_jump_pct": -0.5, "d_healing_count": 1, "h_healing_count": 0,
        "holes_detected": 1, "holes_untouched": True, "u2_end_mm": 0.0051,
        "u2_step2_monotonic": True, "u2_step2_drop_mm": 0.0,
    }
    g_heal = core.evaluate_gate(cfg, m_heal, donor)
    assert g_heal["accepted"] is False
    assert any("DAMAGE_HEALING" in r for r in g_heal["reasons"])

    m_jump = dict(m_heal, d_healing_count=0, rf2_hold_end_jump_pct=-6.2)
    g_jump = core.evaluate_gate(cfg, m_jump, donor)
    assert g_jump["accepted"] is False
    assert any("RF2_HOLD_JUMP" in r for r in g_jump["reasons"])


def test_06_fine_stepping_and_shifted_prepatch():
    l0 = 0.0075
    cfg = _v1_1_cfg(l0, with_hole=True)
    # Near hole boundary (<= 6*l0 from hole rim r=0.10 centered at 0.65,0.65)
    donor_near_hole = {"max_d": 0.9, "rf2_kN": 0.30, "tip_x_mm": 0.65, "tip_y_mm": 0.52}
    hist = [
        {"kind": "COARSE_DONOR", "rf2_end_kN": 0.40},
        {"kind": "CYCLE_ATTEMPT", "accepted": True, "rf2_end_kN": 0.55},
        {"kind": "CYCLE_ATTEMPT", "accepted": True, "rf2_end_kN": 0.45},
    ]
    fs = core.evaluate_v1_1_fine_stepping(
        cfg, hist, donor_near_hole, nominal_advance_mm=0.0006, nominal_max_u2_inc_mm=1e-5
    )
    assert fs["fine_active"] is True
    assert "NEAR_HOLE_BOUNDARY_6L0" in fs["triggers"]
    assert math.isclose(fs["advance_mm"], 0.0003, rel_tol=1e-9)
    assert math.isclose(fs["max_u2_increment_mm"], 5e-6, rel_tol=1e-9)

    # Second RF rise re-entry trigger
    hist_rise = [
        {"kind": "COARSE_DONOR", "rf2_end_kN": 0.40},
        {"kind": "CYCLE_ATTEMPT", "accepted": True, "rf2_end_kN": 0.55},
        {"kind": "CYCLE_ATTEMPT", "accepted": True, "rf2_end_kN": 0.48},
        {"kind": "CYCLE_ATTEMPT", "accepted": True, "rf2_end_kN": 0.50},
    ]
    donor_far = {"max_d": 0.9, "rf2_kN": 0.50, "tip_x_mm": 0.10, "tip_y_mm": 0.10}
    fs_rise = core.evaluate_v1_1_fine_stepping(cfg, hist_rise, donor_far, nominal_advance_mm=0.0006)
    assert "SECOND_RF_RISE" in fs_rise["triggers"]

    # Exact pre-patch shifted forward along tip direction (+x)
    pre = core.build_v1_1_shifted_prepatch_spec(
        cfg, [[0.52, 0.50]], tip_xy_mm=[0.52, 0.50], prev_tip_xy_mm=[0.50, 0.50],
        patch_level=1, shift_l0_mult=1.5
    )
    assert pre is not None
    assert pre["shift_direction_xy"] == pytest.approx([1.0, 0.0])
    assert pre["candidate_centers_count"] == 2
    assert pre["centers_count"] == 2


def test_07_live_producer_python27_compat():
    src_path = PKG_DIR / "live_odb_metrics_producer.py"
    src = src_path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(src_path))
    for node in ast.walk(tree):
        assert not isinstance(node, ast.JoinedStr), "f-string forbidden for Abaqus Python 2.7"
        assert not isinstance(node, ast.AnnAssign), "type annotation forbidden for Python 2.7"
        if isinstance(node, ast.FunctionDef):
            assert node.returns is None, f"return annotation forbidden on {node.name}"
            for a in node.args.args:
                assert a.annotation is None, f"arg annotation forbidden on {node.name}.{a.arg}"
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name != "pathlib", "pathlib import forbidden"
        if isinstance(node, ast.ImportFrom):
            assert node.module != "pathlib", "pathlib import forbidden"
        if isinstance(node, ast.Attribute):
            if node.attr == "replace" and isinstance(node.value, ast.Name) and node.value.id == "os":
                raise AssertionError("os.replace forbidden for Python 2.7")
            if node.attr == "get" and isinstance(node.value, ast.Name) and node.value.id == "repo":
                raise AssertionError("repo.get forbidden for Abaqus Repository")
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                assert kw.arg != "encoding", "encoding= keyword forbidden for Python 2.7 open()"


def test_08_driver_stop_and_accept_and_graded_rollback(tmp_path):
    cfg = _v1_1_cfg(0.0075, with_hole=True)

    class _FakeClock:
        def __init__(self):
            self.t = 0.0
        def monotonic(self):
            self.t += 1.0
            return self.t
        def utc_now(self):
            return "2027-01-01T17:00:00Z"

    class _StopAcceptBackend:
        def __init__(self):
            self.requests = []
        def run_coarse_donor(self, c, rd):
            return {
                "attempt_id": "coarse_donor", "solver_status": "SOLVED", "solver_wall_sec": 5.0,
                "metrics": {
                    "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
                    "u2_mm": 0.0048, "rf2_kN": 0.45, "max_d": 0.35, "elems": 6371,
                    "cutoff_step": 1, "cutoff_inc": 300,
                },
                "state": {
                    "attempt_id": "coarse_donor", "label": "DONOR", "u2_mm": 0.0048,
                    "rf2_kN": 0.45, "e_elastic_kNmm": 0.001, "e_fracture_kNmm": 0.0001,
                    "max_d": 0.35, "elems": 6371, "tip_x_mm": 0.50, "tip_y_mm": 0.50,
                },
            }
        def run_cycle_attempt(self, c, rd, req):
            self.requests.append(dict(req))
            n = len(self.requests)
            if n == 1:
                # Cycle 1 attempt 1: clean stop-and-accept with safe graded metrics!
                return {
                    "attempt_id": req["attempt_id"], "solver_status": "SOLVED",
                    "solver_wall_sec": 10.0,
                    "stop_and_accept_triggered": True,
                    "stop_and_accept_eval": {
                        "reasons": ["STOP_AND_ACCEPT_HS0_D50_WITHIN_1.500L0_AT_1.200L0"],
                        "front_xy_mm": [[0.52, 0.50]], "outside_xy_mm": [],
                    },
                    "monitoring_overhead_sec": 0.42,
                    "metrics": {
                        "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
                        "u2_start_mm": 0.0048, "u2_end_mm": 0.00495,
                        "rf2_hold_end_jump_pct": -0.2, "rf2_hold_end_kN": 0.449,
                        "rf2_end_kN": 0.48, "max_d_end": 0.62,
                        "d_healing_count": 0, "h_healing_count": 0,
                        "u2_step2_monotonic": True, "u2_step2_drop_mm": 0.0,
                        "holes_detected": 1, "holes_untouched": True,
                        "elems": 6800, "terminal_step": 2, "terminal_inc": 12,
                        "stop_and_accept_triggered": True,
                        "stop_and_accept_reasons": ["STOP_AND_ACCEPT_HS0_D50_WITHIN_1.500L0_AT_1.200L0"],
                        "stop_step": 2, "stop_inc": 12, "monitoring_overhead_sec": 0.42,
                        "coverage_guard": {
                            "enabled": True, "graded_safety_enabled": True,
                            "d50_in_coarse_gt_half_count": 0, "d30_in_coarse_gt_ring1_count": 0,
                        },
                    },
                    "state": {
                        "attempt_id": req["attempt_id"], "label": "C1_STOP", "u2_mm": 0.00495,
                        "rf2_kN": 0.48, "e_elastic_kNmm": 0.0011, "e_fracture_kNmm": 0.0002,
                        "max_d": 0.62, "elems": 6800, "tip_x_mm": 0.52, "tip_y_mm": 0.50,
                    },
                }
            # Cycle 2 attempt 1: stop-and-accept WITH graded-safety violation -> must reject & route to local patch!
            return {
                "attempt_id": req["attempt_id"], "solver_status": "SOLVED",
                "solver_wall_sec": 8.0,
                "stop_and_accept_triggered": True,
                "stop_and_accept_eval": {
                    "reasons": ["GRADED_SAFETY_D50_IN_COARSE_GT_HALF_1_MAXD_0.5500"],
                    "front_xy_mm": [[0.54, 0.50]], "outside_xy_mm": [[0.54, 0.50]],
                },
                "monitoring_overhead_sec": 0.31,
                "metrics": {
                    "solver_status": "SOLVED", "exit_status": 0, "sta_completed_successfully": True,
                    "u2_start_mm": 0.00495, "u2_end_mm": 0.00505,
                    "rf2_hold_end_jump_pct": -0.3, "rf2_hold_end_kN": 0.479,
                    "rf2_end_kN": 0.49, "max_d_end": 0.68,
                    "d_healing_count": 0, "h_healing_count": 0,
                    "u2_step2_monotonic": True, "u2_step2_drop_mm": 0.0,
                    "holes_detected": 1, "holes_untouched": True,
                    "elems": 6900, "terminal_step": 2, "terminal_inc": 5,
                    "coverage_guard": {
                        "enabled": True, "graded_safety_enabled": True,
                        "d50_in_coarse_gt_half_count": 1, "d50_in_coarse_gt_half_max_d": 0.55,
                        "d50_in_coarse_gt_half_xy_mm": [[0.54, 0.50]],
                        "d30_in_coarse_gt_ring1_count": 0,
                        "damage_outside_refined_new_node_xy_mm": [[0.54, 0.50]],
                    },
                },
                "state": {
                    "attempt_id": req["attempt_id"], "label": "C2_UNSAFE", "u2_mm": 0.00505,
                    "rf2_kN": 0.49, "e_elastic_kNmm": 0.0012, "e_fracture_kNmm": 0.0003,
                    "max_d": 0.68, "elems": 6900, "tip_x_mm": 0.54, "tip_y_mm": 0.50,
                },
            }

    be = _StopAcceptBackend()
    drv = core.AutonomousDriver(cfg, tmp_path / "run", be, mode="mock", clock=_FakeClock())
    drv._run_coarse_donor()
    res1 = drv._run_cycle_attempt()
    assert res1 == "accepted"
    assert drv.history[-1]["status"] == core.ACCEPTED_STOP_AND_ACCEPT
    assert drv.history[-1]["stop_step"] == 2
    assert drv.history[-1]["stop_inc"] == 12
    assert math.isclose(drv.history[-1]["advance_actual_mm"], 0.00015, abs_tol=1e-9)
    assert math.isclose(drv.history[-1]["monitoring_overhead_sec"], 0.42, abs_tol=1e-9)
    assert drv.coverage_local_patch is not None
    assert drv.donor["u2_mm"] == pytest.approx(0.00495)

    res2 = drv._run_cycle_attempt()
    assert res2 == "rejected"
    assert drv.history[-1]["status"] == core.REJECTED_COVERAGE_GUARD
    assert drv.history[-1]["coverage_rollback_policy"] == core.COVERAGE_ROLLBACK_LOCAL_PATCH
    assert drv.donor["u2_mm"] == pytest.approx(0.00495)  # previous accepted donor preserved!
    assert drv.coverage_local_patch is not None
    assert be.requests[1]["coverage_local_patch"] is not None


def test_09_step1_hold_never_triggers_stop_and_accept():
    """Regression test for 1432695 cycle07 bug: Step-1-Hold must NEVER trigger stop-and-accept."""
    l0 = 0.0075
    cfg = _v1_1_cfg(l0)
    obs_step1 = [{
        "step": "Step-1-Hold", "increment": 5, "frame_value": 0.5,
        "u2_mm": 0.00578, "rf2_kN": 0.494,
        "hotspots": [{
            "component_id": 0, "tip_xy_mm": [0.577, 0.517],
            "d50_min_dist_to_gt_half_mm": 1.469 * l0,  # <= 1.5*l0!
            "d30_min_dist_to_gt_half_mm": 0.0,
            "d30_reaches_gt_half_boundary": True,
        }],
        "d50_in_coarse_gt_half_count": 1,
        "d50_in_coarse_gt_half_max_d": 0.55,
    }]
    r1 = core.evaluate_stop_and_accept_monitor(cfg, obs_step1)
    assert r1["stop_and_accept"] is False

    # Same observation in Step-2-Advance MUST trigger!
    obs_step2 = [dict(obs_step1[0], step="Step-2-Advance", increment=1)]
    r2 = core.evaluate_stop_and_accept_monitor(cfg, obs_step2)
    assert r2["stop_and_accept"] is True
