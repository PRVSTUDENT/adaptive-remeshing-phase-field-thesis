#!/usr/bin/env python3
"""Offline tests for V1.3 mesh-locality rebuild + V1.2 monitoring/accounting revision."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic
import autonomous_driver_abaqus as ab
import autonomous_driver_v1 as core
import live_odb_metrics_producer as prod


def _model(l0=0.01, tip=(1.0, 0.5), mature=(), pockets=(), active=(), direction=(1.0, 0.0)):
    mp = np.asarray(mature, float).reshape((-1, 2)) if len(mature) else np.asarray([], float).reshape((-1, 2))
    return {
        "enabled": True, "v1_3_enabled": True, "l0_mm": l0, "cycle": 19,
        "tip_x_mm": tip[0], "tip_y_mm": tip[1], "pockets": list(pockets),
        "boundary_bands": [],
        "v1_3": {
            "enabled": True, "l0_mm": l0, "tip_xy_mm": [tip[0], tip[1]],
            "tip_direction_xy": list(direction),
            "ahead_l0_mult": 6.0, "lateral_l0_mult": 2.0, "behind_l0_mult": 1.0,
            "core_h_over_l0": 0.5, "wake_margin_l0_mult": 1.5,
            "annulus_width_l0_mult": 0.5, "annulus_h_over_l0": 0.5,
            "ring1_h_over_l0": 1.0, "ring2_h_over_l0": 2.0,
            "ring1_width_l0_mult": 1.0, "ring2_width_l0_mult": 2.0,
            "mature_pts": mp, "mature_tree": (cKDTree(mp) if len(mp) else None),
            "active_secondary_hotspots": [dict(x) for x in active],
        },
    }


def _base_cfg(l0=0.01):
    return {
        "case_id": "case2", "l0_mm": l0,
        "geometry": {"slit_y": 0.5, "slit_a0": 0.5, "plate_bounds": [0.0, 1.0, 0.0, 1.0],
                     "voids": [{"x": 0.65, "y": 0.65, "r": 0.1}]},
        "cycle": {
            "u2_advance_mm": 0.0006, "step2_num_increments": 80,
            "step2_max_u2_increment_mm": 1e-5, "step2_ramp": "linear_hold",
            "max_halvings": 3,
            "refinement": {"reduced_refinement": {
                "enabled": True,
                "directional": {"ahead_l0_mult": 6.0, "lateral_l0_mult": 2.0,
                                "behind_l0_mult": 1.0, "core_h_over_l0": 0.5},
                "graded": {"ring1_h_over_l0": 1.0, "ring2_h_over_l0": 2.0,
                           "ring1_width_l0_mult": 1.0, "ring2_width_l0_mult": 2.0},
                "narrow_wake": {"mature_damage_threshold": 0.5, "fine_margin_l0_mult": 1.5},
                "thin_hole_annulus": {"width_l0_mult": 0.5, "core_h_over_l0": 0.5},
                "locality_v1_3": {"enabled": True, "rebuild_from_raw_coarse_base": True,
                                  "wake_margin_max_l0_mult": 1.5,
                                  "ring1_max_width_l0_mult": 2.0, "ring2_max_width_l0_mult": 2.0},
            }},
            "stop_and_accept": {"enabled": True, "d50_trigger_l0_mult": 1.5,
                                "extra_margin_l0_mult": 0.5, "early_threshold": 0.30,
                                "mature_threshold": 0.50,
                                "feed_filename": "v1_1_stop_and_accept_live_metrics.json"},
            "large_advance_v1_2": {"enabled": True, "old_nominal_cap_mm": 0.0003,
                                   "min_ceiling_over_old_cap": 3.0, "max_ceiling_over_old_cap": 20.0,
                                   "target_headroom_fraction": 0.60, "probe_interval_sec": 5.0,
                                   "velocity_floor_mm_per_u2": 1e-4},
        },
        "coverage_guard": {"local_patch": {"radius_l0_mult": 1.0}},
    }


def test_01_obsolete_core_removed_and_narrow_wake_kept_coarsened():
    m = _model(l0=0.01, tip=(1.0, 0.5), mature=[(0.4, 0.5), (0.4, 0.51)])
    # old obsolete tip at x=0.3 is far outside current tip core/max2l0 rings and mature wake
    q_old = ab.reduced_refinement_query(m, 0.30, 0.50)
    assert q_old["target_h_mm"] is None and q_old["zone"] is None
    # narrow wake kept within 1.5*l0 of mature d>=0.50 band
    q_wake = ab.reduced_refinement_query(m, 0.4, 0.5 + 1.4 * 0.01)
    assert q_wake["zone"] == "narrow_wake" and q_wake["target_h_mm"] == 0.005
    # obsolete broad wake/core behind tip coarsened to ring then coarse
    q_ring = ab.reduced_refinement_query(m, 0.4, 0.5 + 3.0 * 0.01)
    assert q_ring["zone"] in ("ring1", "ring2") and q_ring["target_h_mm"] > 0.005
    q_coarse = ab.reduced_refinement_query(m, 0.4, 0.5 + 6.0 * 0.01)
    assert q_coarse["target_h_mm"] is None


def test_02_annulus_kept_and_secondary_hotspot_only_while_active():
    pockets = [{"x": 0.65, "y": 0.65, "r": 0.1, "active": True}]
    m = _model(l0=0.01, tip=(0.9, 0.1), mature=[], pockets=pockets)
    qa = ab.reduced_refinement_query(m, 0.65 + 0.1 + 0.2 * 0.01, 0.65)
    assert qa["zone"] == "hole_annulus" and qa["target_h_mm"] == 0.005
    active = [{"component_index": 1, "tip_xy_mm": [0.2, 0.2], "activity_reason": "ACTIVE_GROWTH"}]
    ma = _model(l0=0.01, tip=(0.9, 0.1), mature=[], pockets=[], active=active)
    qs = ab.reduced_refinement_query(ma, 0.2 + 0.01, 0.2)
    assert qs["zone"] == "secondary_hotspot_core" and qs["target_h_mm"] == 0.005
    mi = _model(l0=0.01, tip=(0.9, 0.1), mature=[], pockets=[], active=[])
    qi = ab.reduced_refinement_query(mi, 0.2 + 0.01, 0.2)
    assert qi["target_h_mm"] is None and qi["zone"] is None


def test_03_directional_enlargement_is_sector_based_not_whole_perimeter():
    cfg = _base_cfg()
    hs = [{"component_id": 0, "tip_xy_mm": [0.6, 0.56],
           "d50_closest_xy_mm": [0.95, 0.56], "d30_closest_xy_mm": [0.95, 0.56]}]
    cen, lp, rec = ab.v1_1_enlarge_headroom_spec(cfg, None, hs, repeat_index=1, donor_tip_xy=[0.6, 0.56])
    rr = cen["cycle"]["refinement"]["reduced_refinement"]["directional"]
    assert rr["ahead_l0_mult"] == 8.0
    assert rr["lateral_l0_mult"] == 2.0  # unchanged in V1.3
    assert rec["v1_3_sector_based"] is True
    assert rec["whole_perimeter_enlargement"] is False
    assert rec["lateral_unchanged_v1_3"] is True
    assert rec["sector_directions"] and rec["sector_directions"][0]["direction_xy"][0] > 0.9
    assert cen["coverage_guard"]["local_patch"]["radius_l0_mult"] == 1.0


def test_04_trigger_and_rollback_invariants_unchanged():
    cfg = _base_cfg()
    l0 = 0.01
    obs = [{"step": "Step-2-Advance", "increment": 1, "u2_mm": 0.005,
            "expected_tip_advance_before_next_check_mm": 0.0,
            "hotspots": [{"component_id": 0, "tip_xy_mm": [0.6, 0.5],
                          "d50_min_dist_to_gt_half_mm": 1.4 * l0,
                          "d30_min_dist_to_gt_half_mm": 0.4 * l0}]}]
    r = core.evaluate_stop_and_accept_monitor(cfg, obs)
    assert r["stop_and_accept"] is True
    assert math.isclose(r["predictive_margin_mm"], 1.5 * l0, rel_tol=1e-9)
    planned = 0.0009
    seq = [planned, core.v1_2_halved_advance_mm(planned), core.v1_2_halved_advance_mm(core.v1_2_halved_advance_mm(planned))]
    assert [round(x, 7) for x in seq] == [0.0009, 0.00045, 0.000225]
    assert core.ROLLBACK_ADVANCE_DIVISOR == 2


def test_05_locality_audit_fails_disconnected_unexplained_fine_element():
    cfg = _base_cfg(l0=0.01)
    model = _model(l0=0.01, tip=(0.05, 0.05), mature=[], pockets=[], active=[])
    nodes = {1: (0.8, 0.8), 2: (0.8, 0.802), 3: (0.802, 0.802), 4: (0.802, 0.8)}
    mesh = aic.MeshModel(nodes=nodes, quads={1: [1, 2, 3, 4]}, tris={}, n_top=set(), n_bottom=set(),
                         n_pin=set(), elem_levels={}, parent_map={}, hanging_ties=[], slit_y=0.5, slit_a0=0.5)
    aud = ab.v1_3_locality_audit(mesh, model, cfg, previous_total_elems=1,
                                 growth_evidence={"initial_cycle_or_no_previous": True},
                                 allowed_unexplained_fine=0)
    assert aud["fine_h_le_l0_half_elements"] == 1
    assert aud["elements_by_zone"]["coarse"] == 1
    assert aud["unexplained_fine_elements_count"] == 1
    assert aud["locality_ok"] is False


def test_06_v12_ceiling_uses_fastest_relevant_hotspot(tmp_path):
    cfg = _base_cfg(l0=0.0075)
    rd = tmp_path / "run"; att = rd / "attempts" / "c19"; att.mkdir(parents=True)
    def ob(u2, x0, x1):
        return {"step": "Step-2-Advance", "increment": 1, "u2_mm": u2,
                "expected_tip_advance_before_next_check_mm": 0.0,
                "hotspots": [
                    {"component_id": 0, "tip_xy_mm": [x0, 0.5],
                     "d50_min_dist_to_gt_half_mm": 0.02, "d30_min_dist_to_gt_half_mm": 0.015},
                    {"component_id": 1, "tip_xy_mm": [x1, 0.2],
                     "d50_min_dist_to_gt_half_mm": 0.04, "d30_min_dist_to_gt_half_mm": 0.03}]}
    (att / "v1_1_stop_and_accept_live_metrics.json").write_text(
        json.dumps({"observations": [ob(0.005, 0.5, 0.2), ob(0.0051, 0.5001, 0.201)]}), encoding="utf-8")
    hist = [{"kind": "CYCLE_ATTEMPT", "accepted": True, "attempt_dir_rel": "attempts/c19"}]
    p = core.evaluate_v1_2_large_advance(cfg, hist, {"u2_mm": 0.0051}, run_dir=rd,
                                         nominal_advance_mm=0.0006, nominal_max_u2_increment_mm=1e-5)
    assert math.isclose(p["primary_velocity_mm_per_u2"], 1.0, rel_tol=1e-9)
    assert math.isclose(p["effective_velocity_mm_per_u2"], 10.0, rel_tol=1e-6)
    assert p["fastest_relevant_hotspot_component_id"] == 1
    assert p["reason"] == "FASTEST_RELEVANT_HOTSPOT_VELOCITY_HEADROOM_TARGET"


def test_07_adaptive_probe_interval_enforces_half_l0_and_sparse_large_headroom():
    l0 = 0.0075
    limit = 0.5 * l0
    fast = prod.compute_adaptive_probe_interval(tip_speed_mm_per_sec=0.0008, headroom_mm=2.0 * l0,
                                                l0_mm=l0, min_interval_sec=2.0, max_interval_sec=20.0)
    assert fast["predicted_front_movement_mm"] < limit
    assert fast["predicted_below_limit"] is True
    assert fast["interval_sec"] <= 20.0
    close_static = prod.compute_adaptive_probe_interval(tip_speed_mm_per_sec=0.0, headroom_mm=2.0 * l0,
                                                        l0_mm=l0, min_interval_sec=2.0, max_interval_sec=20.0)
    assert close_static["interval_sec"] == 2.0 and close_static["near_front"] is True
    large_static = prod.compute_adaptive_probe_interval(tip_speed_mm_per_sec=0.0, headroom_mm=6.0 * l0,
                                                        l0_mm=l0, min_interval_sec=2.0, max_interval_sec=20.0)
    assert large_static["interval_sec"] == 20.0 and large_static["near_front"] is False


def test_08_csv_cap_fields_and_cost_rollup_matches_history():
    assert "cap_governed" in core.CSV_COLUMNS
    assert "cycle_cap_reason" in core.CSV_COLUMNS
    assert "monitoring_overhead_sec" in core.CSV_COLUMNS
    obj = object.__new__(core.AutonomousDriver)
    rowcsv = obj._row_csv({"cycle": 20, "cap_governed": True, "cycle_cap_reason": "CAP_GOVERNED",
                           "monitoring_overhead_sec": 12.5})
    assert rowcsv["cap_governed"] == "true"
    assert rowcsv["cycle_cap_reason"] == "CAP_GOVERNED"
    assert rowcsv["monitoring_overhead_sec"] == 12.5
    hist = [
        {"seq": 1, "kind": "COARSE_DONOR", "status": "COARSE_DONOR", "accepted": True,
         "solver_wall_sec": 4.0, "driver_wall_sec": 5.0, "monitoring_overhead_sec": 1.0},
        {"seq": 2, "kind": "CYCLE_ATTEMPT", "status": "ACCEPTED_SNAP_EXCEPTION", "accepted": True,
         "solver_wall_sec": 10.0, "driver_wall_sec": 11.0, "monitoring_overhead_sec": 2.0},
        {"seq": 3, "kind": "CYCLE_ATTEMPT", "status": "ACCEPTED_STOP_AND_ACCEPT", "accepted": True,
         "solver_wall_sec": 5.0, "driver_wall_sec": 6.0, "monitoring_overhead_sec": 3.0},
        {"seq": 4, "kind": "CYCLE_ATTEMPT", "status": core.REJECTED_GATE_BREACH, "accepted": False,
         "solver_wall_sec": 7.0, "driver_wall_sec": 8.0, "monitoring_overhead_sec": 4.0},
        {"seq": 5, "kind": "CYCLE_ATTEMPT", "status": core.INTERRUPTED_STATUS, "accepted": False,
         "solver_wall_sec": 3.0, "driver_wall_sec": 4.0, "monitoring_overhead_sec": 5.0},
    ]
    obj.case_id = "case2"; obj.mode = "real"; obj.history = hist
    ca = obj._build_cost_accounting()["totals"]
    cb = obj._build_cycle_cost_breakdown()["totals"]
    assert ca["accepted_cycle_attempts_count"] == 2
    assert cb["accepted_cycle_attempts_count"] == 2
    assert ca["accepted_solver_wall_sec"] == 15.0 and cb["accepted_solve_sec"] == 15.0
    assert ca["rejected_solver_wall_sec"] == 7.0 and cb["rejected_solve_sec"] == 7.0
    assert ca["coarse_donor_solver_wall_sec"] == 4.0
    assert ca["total_solver_wall_sec_incl_rejected"] == 29.0
    assert ca["monitoring_overhead_sec_total"] == 15.0
    assert ca["total_solver_plus_monitoring_sec"] == 44.0
    assert cb["monitoring_overhead_sec_total"] == 15.0 and cb["total_solver_plus_monitoring_sec"] == 44.0
