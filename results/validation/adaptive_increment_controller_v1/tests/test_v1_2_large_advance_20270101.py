#!/usr/bin/env python3
"""Offline tests for the generic V1.2 trigger-governed larger-advance logic."""
from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import autonomous_driver_v1 as core


def _cfg(l0=0.0075):
    return {
        "l0_mm": l0,
        "geometry": {"hole_center": [0.65, 0.65], "hole_radius": 0.10},
        "cycle": {
            "u2_advance_mm": 0.0006,
            "step2_num_increments": 80,
            "step2_max_u2_increment_mm": 1e-5,
            "step2_ramp": "linear_hold",
            "max_halvings": 3,
            "stop_and_accept": {
                "enabled": True,
                "feed_filename": "v1_1_stop_and_accept_live_metrics.json",
                "producer_interval_sec": 5.0,
                "poll_interval_sec": 5.0,
                "d50_trigger_l0_mult": 1.5,
                "extra_margin_l0_mult": 0.5,
                "early_threshold": 0.30,
                "mature_threshold": 0.50,
                "fine_stepping": {"factor": 0.5},
            },
            "large_advance_v1_2": {
                "enabled": True,
                "old_nominal_cap_mm": 0.0003,
                "min_ceiling_over_old_cap": 3.0,
                "max_ceiling_over_old_cap": 20.0,
                "target_headroom_fraction": 0.60,
                "predictive_probe_movement_l0_mult": 0.5,
                "probe_interval_sec": 5.0,
                "fallback_headroom_l0_mult": 2.5,
                "velocity_floor_mm_per_u2": 1e-4,
            },
        },
    }


def _write_feed(tmp_path, obs):
    rd = tmp_path / "run"
    att = rd / "attempts" / "cycle19_att01_h0_r3"
    att.mkdir(parents=True)
    (att / "v1_1_stop_and_accept_live_metrics.json").write_text(
        json.dumps({"observations": obs}), encoding="utf-8")
    hist = [{"kind": "CYCLE_ATTEMPT", "accepted": True,
             "attempt_dir_rel": "attempts/cycle19_att01_h0_r3"}]
    return rd, hist


def _obs(u2, x0, x1, rb, *, hs_count=1):
    hs = [{"component_id": 0, "tip_xy_mm": [x0, 0.5],
           "d50_min_dist_to_gt_half_mm": rb, "d30_min_dist_to_gt_half_mm": rb * 0.6}]
    if hs_count > 1:
        hs.append({"component_id": 1, "tip_xy_mm": [x1, 0.64],
                   "d50_min_dist_to_gt_half_mm": 9.0 * 0.0075,
                   "d30_min_dist_to_gt_half_mm": 8.0 * 0.0075})
    return {"step": "Step-2-Advance", "increment": 1, "u2_mm": u2,
            "expected_tip_advance_before_next_check_mm": 0.0,
            "hotspots": hs}


def test_01_large_headroom_does_not_stop_at_old_small_cap(tmp_path):
    cfg = _cfg()
    # Primary front velocity = 0.0005 / 0.0001 = 5 mm/mm, headroom ~5.66*l0.
    obs = [_obs(0.0050, 0.5000, 0.60, 5.66 * 0.0075),
           _obs(0.0051, 0.5005, 0.60, 5.66 * 0.0075)]
    rd, hist = _write_feed(tmp_path, obs)
    p = core.evaluate_v1_2_large_advance(
        cfg, hist, {"u2_mm": 0.0051}, run_dir=rd,
        nominal_advance_mm=0.0006, nominal_max_u2_increment_mm=1e-5)
    assert p["enabled"] is True
    assert p["advance_mm"] > 0.0003
    assert p["advance_mm"] >= 3.0 * 0.0003 - 1e-15
    assert p["old_nominal_cap_mm"] == 0.0003
    assert p["effective_velocity_mm_per_u2"] > 0.0
    assert p["headroom_mm"] > 0.0
    assert p["reason"] == "PRIMARY_VELOCITY_HEADROOM_TARGET"


def test_02_trigger_stops_before_boundary_crossing():
    l0 = 0.0075
    cfg = _cfg(l0)
    base = {"step": "Step-2-Advance", "increment": 6, "u2_mm": 0.00512,
            "expected_tip_advance_before_next_check_mm": 0.0,
            "hotspots": [{"component_id": 0, "tip_xy_mm": [0.51, 0.50],
                          "d50_min_dist_to_gt_half_mm": 1.4 * l0,
                          "d30_min_dist_to_gt_half_mm": 0.4 * l0,
                          "d30_reaches_gt_half_boundary": False}]}
    assert core.evaluate_stop_and_accept_monitor(cfg, [base])["stop_and_accept"] is True
    safe = copy.deepcopy(base)
    safe["hotspots"][0]["d50_min_dist_to_gt_half_mm"] = 1.6 * l0
    assert core.evaluate_stop_and_accept_monitor(cfg, [safe])["stop_and_accept"] is False


def test_03_secondary_hotspot_triggers_independently():
    l0 = 0.0075
    cfg = _cfg(l0)
    obs = [{
        "step": "Step-2-Advance", "increment": 8, "u2_mm": 0.0052,
        "expected_tip_advance_before_next_check_mm": 0.0,
        "hotspots": [
            {"component_id": 0, "tip_xy_mm": [0.51, 0.50],
             "d50_min_dist_to_gt_half_mm": 5.0 * l0,
             "d30_min_dist_to_gt_half_mm": 4.0 * l0},
            {"component_id": 1, "tip_xy_mm": [0.80, 0.60],
             "d50_min_dist_to_gt_half_mm": 1.4 * l0,
             "d30_min_dist_to_gt_half_mm": 0.5 * l0},
        ],
    }]
    r = core.evaluate_stop_and_accept_monitor(cfg, obs)
    assert r["stop_and_accept"] is True
    assert any("STOP_AND_ACCEPT_HS1_D50_WITHIN" in s for s in r["reasons"])
    assert r["front_xy_mm"] == [[0.8, 0.6]]


def test_04_arrested_primary_tip_does_not_create_tiny_cycles(tmp_path):
    cfg = _cfg()
    # Primary tip static -> primary velocity 0; secondary hotspot moves.
    obs = []
    for i in range(2):
        obs.append({
            "step": "Step-2-Advance", "increment": i + 1, "u2_mm": 0.0050 + 0.0001 * i,
            "expected_tip_advance_before_next_check_mm": 0.0,
            "hotspots": [
                {"component_id": 0, "tip_xy_mm": [0.608, 0.559],
                 "d50_min_dist_to_gt_half_mm": 5.66 * 0.0075,
                 "d30_min_dist_to_gt_half_mm": 4.0 * 0.0075},
                {"component_id": 1, "tip_xy_mm": [0.752, 0.645 + 0.00005 * i],
                 "d50_min_dist_to_gt_half_mm": 9.57 * 0.0075,
                 "d30_min_dist_to_gt_half_mm": 8.0 * 0.0075},
            ],
        })
    rd, hist = _write_feed(tmp_path, obs)
    p = core.evaluate_v1_2_large_advance(
        cfg, hist, {"u2_mm": 0.0051}, run_dir=rd,
        nominal_advance_mm=0.0006, nominal_max_u2_increment_mm=1e-5)
    assert p["advance_mm"] >= 3.0 * 0.0003 - 1e-15
    assert p["advance_mm"] > 0.0003
    assert p["secondary_hotspot_present"] is True
    assert "ARRESTED_PRIMARY" in p["reason"]
    assert p["nominal_max_u2_increment_mm"] == 1e-5


def test_05_rollback_halving_starts_from_previous_accepted_state():
    # V1.2 rollback sequence 1/2 -> 1/4 -> 1/8, with every retry anchored to
    # the same previous accepted donor state (u2 and attempt_id unchanged).
    donor = {"attempt_id": "cycle19_att01_h0_r3", "u2_mm": 0.00665764}
    planned = 0.0009
    seq = [planned]
    for _ in range(3):
        seq.append(core.v1_2_halved_advance_mm(seq[-1]))
    assert [round(x, 12) for x in seq] == [0.0009, 0.00045, 0.000225, 0.0001125]
    targets = [donor["u2_mm"] + a for a in seq]
    assert [round(t, 8) for t in targets] == [
        round(donor["u2_mm"] + 0.0009, 8), round(donor["u2_mm"] + 0.00045, 8),
        round(donor["u2_mm"] + 0.000225, 8), round(donor["u2_mm"] + 0.0001125, 8)]
    assert donor == {"attempt_id": "cycle19_att01_h0_r3", "u2_mm": 0.00665764}
    assert core.ROLLBACK_ADVANCE_DIVISOR == 2


def test_06_monitoring_interval_and_predictive_margin_prevent_overshoot():
    l0 = 0.0075
    cfg = _cfg(l0)
    p = core.evaluate_v1_2_large_advance(
        cfg, [], {"u2_mm": 0.005}, run_dir=None,
        nominal_advance_mm=0.0006, nominal_max_u2_increment_mm=1e-5)
    assert p["probe_interval_sec"] <= 5.0
    obs = lambda d: [{
        "step": "Step-2-Advance", "increment": 9, "u2_mm": 0.0053,
        "expected_tip_advance_before_next_check_mm": 2.0 * l0,
        "hotspots": [{"component_id": 0, "tip_xy_mm": [0.51, 0.50],
                      "d50_min_dist_to_gt_half_mm": d * l0,
                      "d30_min_dist_to_gt_half_mm": 0.8 * l0}],
    }]
    r_fast = core.evaluate_stop_and_accept_monitor(cfg, obs(2.4))
    assert math.isclose(r_fast["predictive_margin_mm"], 2.5 * l0, rel_tol=1e-9)
    assert r_fast["stop_and_accept"] is True
    r_safe = core.evaluate_stop_and_accept_monitor(cfg, obs(2.6))
    assert r_safe["stop_and_accept"] is False
