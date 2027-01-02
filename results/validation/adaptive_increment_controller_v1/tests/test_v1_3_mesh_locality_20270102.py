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


def test_09_v13_oriented_headroom_sector_direction_lateral_limit_and_required_zone():
    cfg = _base_cfg(l0=0.01)
    l0 = 0.01
    hs = [{"component_id": 0, "tip_xy_mm": [0.2, 0.5],
           "d50_min_dist_mm": 1.195 * l0, "d30_min_dist_mm": 0.8 * l0,
           "d50_closest_xy_mm": [0.5, 0.5], "d30_closest_xy_mm": [0.45, 0.5]}]
    cen, lp, rec = ab.v1_1_enlarge_headroom_spec(cfg, None, hs, repeat_index=1, donor_tip_xy=[0.1, 0.4])
    secs = cen["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"]
    assert len(secs) == 1
    sec = secs[0]
    assert math.isclose(sec["direction_xy"][0], 1.0, abs_tol=1e-9)
    assert math.isclose(sec["direction_xy"][1], 0.0, abs_tol=1e-9)
    assert math.isclose(sec["length_l0"], 32.0, abs_tol=1e-9)
    assert math.isclose(sec["half_width_l0"], 2.0, abs_tol=1e-9)
    assert rec["sector_max_lateral_l0_mult"] <= 2.0
    m = _model(l0=l0, tip=(0.9, 0.1), mature=[], pockets=[], active=[])
    m["v1_3"]["headroom_sectors"] = secs
    q_in = ab.reduced_refinement_query(m, 0.2 + 0.25, 0.5 + 1.9 * l0)
    assert q_in["target_h_mm"] == 0.5 * l0 and q_in["zone"] == "headroom_sector" and q_in["required"] is True
    q_out = ab.reduced_refinement_query(m, 0.2 + 0.25, 0.5 + 2.1 * l0)
    assert q_out["zone"] != "headroom_sector" and q_out["target_h_mm"] > 0.5 * l0
    cen2, lp2, rec2 = ab.v1_1_enlarge_headroom_spec(cen, lp, hs, repeat_index=2, donor_tip_xy=[0.1, 0.4])
    sec2 = cen2["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]
    assert math.isclose(sec2["length_l0"], sec["length_l0"] + 2.0, abs_tol=1e-9)
    assert sec2["half_width_l0"] <= 2.0
    assert rec2["sector_ahead_increment_l0"] == 2.0


def test_10_offline_cycle1_headroom_gate_moves_headroom_and_refined_area():
    rep = json.loads((PKG_DIR / "V1_3_R2_OFFLINE_GATE_20270102" / "V1_3_R2_OFFLINE_HEADROOM_GATE_20270102.json").read_text())
    assert rep["base_headroom_l0"] is not None and abs(rep["base_headroom_l0"] - 1.1951676722389548) < 1e-9
    assert rep["final_headroom_l0"] > 2.5
    assert rep["headroom_gt_2p5_l0"] is True and rep["gate_pass"] is True
    reps = rep["repeats"]
    assert len(reps) >= 3 and reps[0]["repeat"] == 0
    for prev, cur in zip(reps, reps[1:]):
        assert cur["mesh_hash"] != prev["mesh_hash"]
        assert cur["refined_area_mm2"] > prev["refined_area_mm2"]
        assert cur["headroom_l0"] > prev["headroom_l0"]
        assert cur["progress_hash_area_headroom"] is True
    assert rep["final_locality_audit"]["locality_ok"] is True
    assert rep["final_locality_audit"]["elements_by_zone"]["headroom_sector"] > 0
    assert rep["final_locality_audit"]["unexplained_fine_elements_count"] == 0
    assert (PKG_DIR.parent.parent.parent / rep["old_mesh_image_comparison"]).is_file()


def test_11_producer_python27_syntax_and_smoke_feed_updates_intervals_overhead(tmp_path):
    import re, subprocess
    src = (PKG_DIR / "live_odb_metrics_producer.py").read_text(encoding="utf-8")
    assert not re.findall(r"def\s+\w+\s*\(\s*\*", src)
    assert "nonlocal " not in src
    assert not re.findall(r"(^|[^A-Za-z0-9_])f[\"']", src)
    outp = tmp_path / "smoke_feed.json"
    cp = subprocess.run([sys.executable, str(PKG_DIR / "live_odb_metrics_producer.py"),
                         "--smoke-mode", "--out", str(outp), "--l0", "0.0075",
                         "--v1-1-mode", "--adaptive-monitoring", "--min-interval", "0.5",
                         "--max-interval", "1.0", "--smoke-probes", "4"],
                        capture_output=True, text=True, timeout=60)
    assert cp.returncode == 0, cp.stderr
    j = json.loads(outp.read_text())
    assert j["smoke_complete"] is True and j["observations_update_verified"] is True
    assert j["probe_count"] == 4 and len(j["observations"]) == 4
    assert j["adaptive_interval_changed"] is True and len(j["adaptive_intervals_distinct"]) >= 2
    assert j["monitoring_overhead_sec"] > 0.0 and j["monitoring_overhead_recorded"] is True
    rep = json.loads((PKG_DIR / "V1_3_R2_OFFLINE_GATE_20270102" / "V1_3_R2_OFFLINE_HEADROOM_GATE_20270102.json").read_text())
    pyro = rep.get("producer_py27_smoke") or {}
    assert pyro.get("passed") is True and pyro.get("feed_started") is True
    assert pyro.get("observations_update_verified") is True and pyro.get("adaptive_interval_changed") is True
    assert pyro.get("monitoring_overhead_recorded") is True and pyro.get("monitoring_overhead_sec", 0) > 0


def test_12_guard_rejection_remedy_invariant_and_sector_remedy():
    reasons = ["V1_1_START_HEADROOM_UNSATISFIED", "V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS",
               "COVERAGE_DAMAGE_OUTSIDE_REFINED", "COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED",
               "COVERAGE_COARSE_ELEMENT_AHEAD", "LOCAL_PATCH_H_GUARD_UNSATISFIED",
               "RF2_HOLD_JUMP", "RF2_TRANSFER", "HEALING"]
    mp = ab.v1_3_guard_remedy_map(reasons)
    assert len(mp) == len(reasons)
    assert all(x["capable"] is True for x in mp)
    assert "SECTOR_ENLARGEMENT" in mp[0]["receiver_remedy"]
    assert "NO_BLIND_REPEAT" in mp[1]["receiver_remedy"]


def test_13_sector_union_preserved_and_direction_never_rotated():
    cfg = _base_cfg(l0=0.01)
    hs_x = [{"component_id": 0, "tip_xy_mm": [0.2, 0.5],
             "d50_closest_xy_mm": [0.5, 0.5], "d30_closest_xy_mm": [0.5, 0.5],
             "d50_min_dist_mm": 0.01195, "d30_min_dist_mm": 0.008}]
    hs_y = [{"component_id": 0, "tip_xy_mm": [0.2, 0.5],
             "d50_closest_xy_mm": [0.2, 0.8], "d30_closest_xy_mm": [0.2, 0.8],
             "d50_min_dist_mm": 0.01195, "d30_min_dist_mm": 0.008}]
    c1, l1, r1 = ab.v1_1_enlarge_headroom_spec(cfg, None, hs_x, repeat_index=1)
    s1 = c1["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"]
    assert len(s1) == 1 and math.isclose(s1[0]["direction_xy"][0], 1.0, abs_tol=1e-9)
    old_dir = list(s1[0]["direction_xy"]); old_len = s1[0]["length_mm"]
    # same direction repeat extends only length, never rotates
    c1b, l1b, r1b = ab.v1_1_enlarge_headroom_spec(c1, l1, hs_x, repeat_index=2)
    s1b = c1b["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"]
    assert len(s1b) == 1 and s1b[0]["direction_xy"] == old_dir
    assert s1b[0]["length_mm"] > old_len and r1b["sector_union_preserved"] is True
    # different direction adds a sector; prior sector remains byte-identical in direction/length/width
    c2, l2, r2 = ab.v1_1_enlarge_headroom_spec(c1, l1, hs_y, repeat_index=2)
    s2 = c2["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"]
    assert len(s2) == 2
    assert s2[0]["direction_xy"] == old_dir and math.isclose(s2[0]["length_mm"], old_len, abs_tol=1e-12)
    assert s2[1]["direction_xy"][0] == 0.0 and math.isclose(s2[1]["direction_xy"][1], 1.0, abs_tol=1e-9)
    assert r2["sector_union_count"] == 2
    assert r2["sector_union_extent"]["union_box_area_mm2"] > r1["sector_union_extent"]["union_box_area_mm2"]


def test_14_lateral_widening_only_when_audited_front_points_outside_current_sector():
    l0 = 0.01
    cfg = _base_cfg(l0=l0)
    # seed one sector
    hs = [{"component_id": 0, "tip_xy_mm": [0.2, 0.5],
           "d50_closest_xy_mm": [0.5, 0.5], "d30_closest_xy_mm": [0.5, 0.5],
           "d50_min_dist_mm": 0.01195, "d30_min_dist_mm": 0.008}]
    c1, l1, r1 = ab.v1_1_enlarge_headroom_spec(cfg, None, hs, repeat_index=1)
    sec0 = c1["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]
    assert math.isclose(sec0["half_width_l0"], 2.0, abs_tol=1e-9)
    inside_pt = {"xy": [0.45, 0.5 + 1.0 * l0], "dist_mm": 2.6 * l0, "dist_l0": 2.6}
    fa_in = {"extent_front_points": [inside_pt], "front_points_all": [inside_pt]}
    c_in, l_in, r_in = ab.v1_1_enlarge_headroom_spec(c1, l1, hs, repeat_index=2, front_audit=fa_in)
    sec_in = c_in["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]
    assert math.isclose(sec_in["half_width_mm"], 2.0 * l0, abs_tol=1e-12)
    assert r_in["sector_directions"][0]["width_from_front_extent"] is False
    out_pt = {"xy": [0.45, 0.5 + 3.0 * l0], "dist_mm": 1.4 * l0, "dist_l0": 1.4}
    fa_out = {"extent_front_points": [inside_pt, out_pt], "front_points_all": [inside_pt, out_pt]}
    c_out, l_out, r_out = ab.v1_1_enlarge_headroom_spec(c1, l1, hs, repeat_index=2, front_audit=fa_out)
    sec_out = c_out["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]
    assert sec_out["half_width_mm"] > 2.0 * l0
    assert math.isclose(sec_out["half_width_l0"], 3.0 + 2.0, abs_tol=1e-9)
    assert r_out["sector_directions"][0]["width_from_front_extent"] is True
    assert r_out["sector_directions"][0]["lateral_widening_proof"]["front_points_outside_current"] == 1
    assert math.isclose(r_out["sector_directions"][0]["lateral_widening_proof"]["lateral_extent_l0"], 3.0, abs_tol=1e-9)
    # monotonic remedy helper: no widening without outside points, widening with outside points, union never shrinks
    aud_in = {"front_extent": {"front_points_all": [inside_pt]}, "hotspots": hs}
    cw0, wa0 = ab.v1_3_widen_sectors_for_monotonic(c1, aud_in, l0)
    assert wa0["widened_triggered"] is False
    assert cw0["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]["half_width_mm"] == sec0["half_width_mm"]
    aud_out = {"front_extent": {"front_points_all": [inside_pt, out_pt]}, "hotspots": hs}
    cw1, wa1 = ab.v1_3_widen_sectors_for_monotonic(c1, aud_out, l0)
    assert wa1["widened_triggered"] is True and wa1["union_preserved"] is True
    secw = cw1["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"][0]
    assert secw["half_width_l0"] > sec_in["half_width_l0"] - 1e-12
    assert len(cw1["cycle"]["refinement"]["reduced_refinement"]["locality_v1_3"]["headroom_sectors"]) == 1


def test_15_offline_cycle3_gate_monotonic_union_headroom_locality_producer_retained():
    rep = json.loads((PKG_DIR / "V1_3_R3_CYCLE3_OFFLINE_GATE_20270102" / "V1_3_R3_CYCLE3_OFFLINE_GATE_20270102.json").read_text())
    assert rep["gate_pass"] is True
    assert rep["preferred_target_headroom_l0_mult"] == 3.0 and rep["minimum_headroom_l0_mult"] == 2.5
    assert rep["monotonic_nondecreasing"] is True and rep["headroom_gt_2p5_l0"] is True
    assert rep["final_d50_headroom_l0"] > 2.5
    reps = rep["repeats"]
    assert len(reps) >= 4
    assert abs(reps[0]["d50_headroom_l0"] - 0.8023251297432223) < 1e-9
    for prev, cur in zip(reps, reps[1:]):
        assert cur["mesh_hash"] != prev["mesh_hash"]
        assert cur["refined_area_mm2"] > prev["refined_area_mm2"]
        assert cur["d50_headroom_l0"] >= prev["d50_headroom_l0"] - 1e-9
        assert cur["progress_hash_area_extent_headroom"] is True
        assert cur["sector_union"]["union_box_area_mm2"] > prev["sector_union"]["union_box_area_mm2"]
        assert cur["sector_union"]["sector_count"] == prev["sector_union"]["sector_count"] + 1
        assert cur["headroom_nondecreasing"] is True
        assert "sector_snapshot" in cur and len(cur["sector_snapshot"]) == cur["sector_union"]["sector_count"]
    assert len(reps[-1]["sector_snapshot"]) >= 3
    assert rep["final_locality_audit"]["locality_ok"] is True
    assert rep["final_locality_audit"]["unexplained_fine_elements_count"] == 0
    assert (PKG_DIR.parent.parent.parent / rep["old_new_image"]).is_file()
    prod = rep["producer_py27_smoke"]
    assert prod.get("passed") is True and prod.get("observations_update_verified") is True
    assert prod.get("adaptive_interval_changed") is True and prod.get("monitoring_overhead_recorded") is True
    assert "producer_source_unchanged_r2_r3" in prod


def test_16_trigger_rollback_and_extent_invariant_unchanged():
    cfg = _base_cfg(l0=0.01)
    l0 = 0.01
    obs = [{"step": "Step-2-Advance", "increment": 1, "u2_mm": 0.005,
            "expected_tip_advance_before_next_check_mm": 0.0,
            "hotspots": [{"component_id": 0, "tip_xy_mm": [0.6, 0.5],
                          "d50_min_dist_to_gt_half_mm": 1.4 * l0,
                          "d30_min_dist_to_gt_half_mm": 0.4 * l0}]}]
    r = core.evaluate_stop_and_accept_monitor(cfg, obs)
    assert r["stop_and_accept"] is True and math.isclose(r["predictive_margin_mm"], 1.5 * l0, rel_tol=1e-9)
    assert core.v1_2_halved_advance_mm(0.0009) == 0.00045
    assert core.v1_2_halved_advance_mm(core.v1_2_halved_advance_mm(0.0009)) == 0.000225
    assert core.ROLLBACK_ADVANCE_DIVISOR == 2
    rep = json.loads((PKG_DIR / "V1_3_R3_CYCLE3_OFFLINE_GATE_20270102" / "V1_3_R3_CYCLE3_OFFLINE_GATE_20270102.json").read_text())
    reps = rep["repeats"]
    for prev, rr in zip(reps, reps[1:]):
        assert rr["progress_hash_area_extent_headroom"] is True
        assert rr["headroom_nondecreasing"] is True and rr["headroom_changed"] is True
        assert rr["refined_area_mm2"] > prev["refined_area_mm2"]
        assert rr["sector_union"]["union_box_area_mm2"] > prev["sector_union"]["union_box_area_mm2"]
        en = rr["enlargement_report"]
        assert en["sector_union_extent"]["sector_count"] >= 1
        assert len(rr["sector_snapshot"]) >= 1
        for sec in rr["sector_snapshot"]:
            assert sec["direction_xy"] and sec["angular_extent_deg"] is not None
            assert sec["lateral_extent_l0"] is not None and sec["half_width_l0"] > 0.0


def test_17_cycle4_13_centers_classified_slit_void_hole_material_exempt():
    import json
    from pathlib import Path
    h = PKG_DIR / "final_1432739_case2_v13_r3"
    snap = json.loads((h / "c3_mesh_damage_snapshot.json").read_text())
    fail = json.loads((h / "c4_local_patch_h_guard_failure.json").read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
    mesh = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=set(), n_bottom=set(), n_pin=set(),
                         elem_levels={}, parent_map={}, hanging_ties=[], slit_y=0.5, slit_a0=0.5)
    centers = [cd["center"] for cd in fail["center_details"]]
    aud = ab.audit_local_patch_center_coverage(
        mesh, centers, 0.00375, plate_bounds=[0.0, 1.0, 0.0, 1.0],
        circles=[{"cx": 0.65, "cy": 0.65, "r": 0.1}], hole_clearance_mm=0.03,
        slit_y=0.5, slit_a0=0.5)
    assert aud["centers_count"] == 13
    assert aud["covered_centers"] == 11 and aud["exempt_centers"] == 2 and aud["uncovered_centers"] == 0
    assert aud["all_covered_or_exempt"] is True and isinstance(aud["h_at_centers_ok"], bool)
    assert aud["slit_gap_info"]["derived"] is True
    assert math.isclose(aud["slit_gap_info"]["lower_face_y_mm"], 0.499, abs_tol=1e-9)
    assert math.isclose(aud["slit_gap_info"]["upper_face_y_mm"], 0.501, abs_tol=1e-9)
    assert math.isclose(aud["slit_gap_info"]["gap_mm"], 0.002, abs_tol=1e-9)
    counts = aud["center_classification_counts"]
    assert counts == {"MATERIAL": 11, "HOLE_VOID": 1, "SLIT_VOID_OPENING": 1,
                      "EXTERNAL_BOUNDARY": 0, "INTERIOR": 0}
    slit_cd = next(c for c in aud["center_details"] if c["classification"] == "SLIT_VOID_OPENING")
    assert slit_cd["exemption"] == "SLIT_VOID_OPENING_MESH_GAP"
    assert math.isclose(slit_cd["center"][0], 0.477132353983317, abs_tol=1e-12)
    assert math.isclose(slit_cd["center"][1], 0.49973290902642703, abs_tol=1e-12)
    assert 0.0007 < slit_cd["nearest_material_distance_mm"] < 0.0008
    hole_cd = next(c for c in aud["center_details"] if c["classification"] == "HOLE_VOID")
    assert hole_cd["exemption"] in ("HOLE_RIM_OR_INTERIOR", "HOLE_CLEARANCE")
    mat = [c for c in aud["center_details"] if c["classification"] == "MATERIAL"]
    assert all(c["status"] == "COVERED" and c["h_ok"] == (c["min_h_mm"] <= 0.00375)
               and c["coverage_reason"] == "MATERIAL_ELEMENT_CONTAINED" for c in mat)


def test_18_material_uncovered_and_h_exceedance_still_fail_closed():
    import json
    h = PKG_DIR / "final_1432739_case2_v13_r3"
    snap = json.loads((h / "c3_mesh_damage_snapshot.json").read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
    mesh = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=set(), n_bottom=set(), n_pin=set(),
                         elem_levels={}, parent_map={}, hanging_ties=[], slit_y=0.5, slit_a0=0.5)
    # Same gap point, but with no slit-void geometry proof: must be INTERIOR uncovered -> fail closed.
    aud = ab.audit_local_patch_center_coverage(
        mesh, [[0.477132353983317, 0.49973290902642703]], 0.00375,
        plate_bounds=[0.0, 1.0, 0.0, 1.0], circles=[], slit_y=None, slit_a0=None)
    cd = aud["center_details"][0]
    assert cd["classification"] == "INTERIOR"
    assert cd["status"] == "UNCOVERED_NO_REMEDY" and cd["exemption"] is None
    assert aud["uncovered_centers"] == 1 and aud["all_covered_or_exempt"] is False
    # A material-covered center with h above allowed must still fail h_at_centers_ok.
    mat_center = next(c["center"] for c in json.loads((h / "c4_local_patch_h_guard_failure.json").read_text())["center_details"]
                      if c["status"] == "COVERED")
    aud2 = ab.audit_local_patch_center_coverage(
        mesh, [mat_center], 1.0e-9, plate_bounds=[0.0, 1.0, 0.0, 1.0], slit_y=0.5, slit_a0=0.5)
    assert aud2["center_details"][0]["classification"] == "MATERIAL"
    assert aud2["center_details"][0]["h_ok"] is False
    assert aud2["h_at_centers_ok"] is False and aud2["all_covered_or_exempt"] is True


def test_19_monitoring_overhead_rollup_reconciles_full_live_producer_feed(tmp_path):
    import types
    obj = object.__new__(core.AutonomousDriver)
    obj.case_id = "case2"; obj.mode = "real"; obj.run_dir = tmp_path
    obj.cfg = {"cycle": {"stop_and_accept": {"feed_filename": "v1_1_stop_and_accept_live_metrics.json"}}}
    events = []
    obj.logger = types.SimpleNamespace(event=lambda ev, **kw: events.append((ev, kw)))
    for rel, mon, probes in [("attempts/cycle02_att01_h0_r1", 84.18855, 85),
                             ("attempts/cycle03_att01_h0_r2", 367.621871, 274)]:
        d = tmp_path / rel; d.mkdir(parents=True)
        (d / "v1_1_stop_and_accept_live_metrics.json").write_text(json.dumps({
            "monitoring_overhead_sec": mon, "probe_count": probes, "observations": []}), encoding="utf-8")
    obj.history = [
        {"seq": 1, "kind": "COARSE_DONOR", "cycle": 0, "attempt_dir_rel": "donor/coarse_donor",
         "accepted": True, "status": "ACCEPTED", "solver_wall_sec": 733.674, "driver_wall_sec": 782.262,
         "monitoring_overhead_sec": 0.0},
        {"seq": 2, "kind": "CYCLE_ATTEMPT", "cycle": 2, "attempt_id": "cycle02_att01_h0_r1",
         "attempt_dir_rel": "attempts/cycle02_att01_h0_r1", "accepted": True,
         "status": "ACCEPTED_STOP_AND_ACCEPT", "solver_wall_sec": 1154.75, "driver_wall_sec": 1278.78,
         "monitoring_overhead_sec": 0.0},
        {"seq": 3, "kind": "CYCLE_ATTEMPT", "cycle": 3, "attempt_id": "cycle03_att01_h0_r2",
         "attempt_dir_rel": "attempts/cycle03_att01_h0_r2", "accepted": True,
         "status": "ACCEPTED", "solver_wall_sec": 1787.947, "driver_wall_sec": 2001.671},
    ]
    corr = obj._reconcile_monitoring_overhead_from_live_feeds()
    assert len(corr) == 2
    r2, r3 = obj.history[1], obj.history[2]
    assert math.isclose(r2["monitoring_overhead_sec"], 84.18855, abs_tol=1e-9)
    assert math.isclose(r3["monitoring_overhead_sec"], 367.621871, abs_tol=1e-9)
    assert r3["monitoring_overhead_sec_before_reconcile"] == 0.0
    assert r3["monitoring_probe_count"] == 274 and r3["monitoring_overhead_sec_source"] == "live_producer_feed_reconciled"
    assert events and events[-1][0] == "monitoring_overhead_reconciled"
    ca = obj._build_cost_accounting()
    cb = obj._build_cycle_cost_breakdown()
    expected_mon = 84.18855 + 367.621871
    assert math.isclose(ca["totals"]["monitoring_overhead_sec_total"], round(expected_mon, 3), abs_tol=1e-6)
    assert math.isclose(cb["totals"]["monitoring_overhead_sec_total"], round(expected_mon, 3), abs_tol=1e-6)
    assert math.isclose(ca["totals"]["total_solver_plus_monitoring_sec"],
                        round(ca["totals"]["total_solver_wall_sec_incl_rejected"] + expected_mon, 3), abs_tol=1e-3)
    assert obj._row_csv(r3)["monitoring_overhead_sec"] == 367.621871


def test_20_cycle4_offline_gate_resolves_13_centers_monotonic_headroom_locality_producer():
    rep = json.loads((PKG_DIR / "V1_3_R4_CYCLE4_OFFLINE_GATE_20270102" / "V1_3_R4_CYCLE4_OFFLINE_GATE_20270102.json").read_text())
    assert rep["gate_pass"] is True
    assert rep["cycle4_centers_13_resolved"] is True
    assert rep["cycle4_center_audit"]["centers_count"] == 13
    assert rep["cycle4_center_audit"]["covered_centers"] == 11
    assert rep["cycle4_center_audit"]["exempt_centers"] == 2
    assert rep["cycle4_center_audit"]["uncovered_centers"] == 0
    assert rep["cycle4_center_audit"]["all_covered_or_exempt"] is True
    assert rep["cycle4_center_audit"]["h_at_centers_ok"] is True
    assert rep["cycle4_center_audit"]["refined_h_ok"] is True
    assert rep["cycle4_center_audit"]["center_classification_counts"] == {
        "MATERIAL": 11, "HOLE_VOID": 1, "SLIT_VOID_OPENING": 1,
        "EXTERNAL_BOUNDARY": 0, "INTERIOR": 0}
    assert rep["monotonic_nondecreasing"] is True
    assert rep["headroom_gt_2p5_l0"] is True and rep["headroom_gt_3p0_l0"] is True
    assert rep["final_d50_headroom_l0"] > 3.0
    reps = rep["repeats"]
    assert len(reps) >= 3
    for prev, cur in zip(reps, reps[1:]):
        assert cur["mesh_hash"] != prev["mesh_hash"]
        assert cur["refined_area_mm2"] > prev["refined_area_mm2"]
        assert cur["sector_union"]["union_box_area_mm2"] > prev["sector_union"]["union_box_area_mm2"]
        assert cur["headroom_nondecreasing"] is True and cur["headroom_changed"] is True
        assert cur["progress_hash_area_extent_headroom"] is True
    for rr in reps[1:]:
        assert rr["local_patch"]["uncovered_centers"] == 0
        assert rr["local_patch"]["all_covered_or_exempt"] is True
    assert rep["final_locality_audit"]["locality_ok"] is True
    assert rep["final_locality_audit"]["unexplained_fine_elements_count"] == 0
    assert (PKG_DIR.parent.parent.parent / rep["old_new_image"]).is_file()
    prod = rep["producer_py27_smoke"]
    assert prod.get("passed") is True and prod.get("monitoring_overhead_recorded") is True
    assert "producer_source_unchanged_r2_r4" in prod
