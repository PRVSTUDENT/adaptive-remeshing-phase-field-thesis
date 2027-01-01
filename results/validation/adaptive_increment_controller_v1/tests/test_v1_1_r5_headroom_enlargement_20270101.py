#!/usr/bin/env python3
"""V1.1 R5 headroom enlargement regressions reproducing R4 c10-c17 tiny loop."""
from __future__ import annotations
import json, sys
from pathlib import Path
THIS = Path(__file__).resolve().parent
PKG = THIS.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))
import autonomous_driver_abaqus as ada
import autonomous_driver_v1 as core


def test_r4_c10_c17_identical_mesh_tiny_advances_flagged():
    rep_path = PKG / "preserve_1432707_r4_tiny_loop_20270101" / "R4_STOP_REPORT_TINY_LOOP_20270101.json"
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    sc = rep["stop_chain"]
    assert sc["consecutive_tiny_stops"] == 8
    assert sc["identical_mesh_elems_each_cycle"] == 7408
    assert sc["constant_trigger_distance_l0"] == 1.375
    for row in sc["tiny_stop_cycle_sequence"]:
        assert row["elems"] == 7408
        assert row["stop_step"] == 2
        assert 10 <= row["cycle"] <= 17
        assert ada.v1_1_immediate_tiny_cycle_advance(row["planned_advance_mm"], row["actual_advance_mm"]) is True
    # normal stop-and-accept actual 60% planned is not flagged tiny
    assert ada.v1_1_immediate_tiny_cycle_advance(0.0003, 0.00018) is False
    assert ada.v1_1_immediate_tiny_cycle_advance(0.0003, 0.000075) is True


def test_headroom_enlargement_adds_2l0_ahead_lateral_and_changed_patch():
    cfg = json.loads((PKG / "autonomous_driver_configs/case2_reduced_v1_1_stop_accept_r4_resume_c9.json").read_text(encoding="utf-8"))
    l0 = float(cfg["l0_mm"])
    base_ahead = float(cfg["cycle"]["refinement"]["reduced_refinement"]["directional"]["ahead_l0_mult"])
    base_lat = float(cfg["cycle"]["refinement"]["reduced_refinement"]["directional"]["lateral_l0_mult"])
    hs = [{"tip_xy_mm": [0.6105, 0.5581], "d50_min_dist_mm": 1.375 * l0,
           "d30_min_dist_mm": 0.5 * l0, "d30_reaches": False}]
    cfg1, lp1, rec1 = ada.v1_1_enlarge_headroom_spec(cfg, None, hs, repeat_index=1)
    assert cfg1["cycle"]["refinement"]["reduced_refinement"]["directional"]["ahead_l0_mult"] == base_ahead + 2.0
    assert cfg1["cycle"]["refinement"]["reduced_refinement"]["directional"]["lateral_l0_mult"] == base_lat + 2.0
    assert rec1["extra_l0"] == 2.0
    assert lp1 is not None and lp1["centers_count"] >= 1
    assert lp1["radius_l0_mult"] >= 3.0
    assert lp1["patch_level"] == 1
    cfg2, lp2, rec2 = ada.v1_1_enlarge_headroom_spec(cfg1, lp1, hs, repeat_index=2)
    prev_ahead = float(cfg1["cycle"]["refinement"]["reduced_refinement"]["directional"]["ahead_l0_mult"])
    assert cfg2["cycle"]["refinement"]["reduced_refinement"]["directional"]["ahead_l0_mult"] == prev_ahead + 4.0
    assert rec2["extra_l0"] == 4.0
    assert lp2["patch_level"] == 3
    # original cfg not mutated
    assert cfg["cycle"]["refinement"]["reduced_refinement"]["directional"]["ahead_l0_mult"] == base_ahead
