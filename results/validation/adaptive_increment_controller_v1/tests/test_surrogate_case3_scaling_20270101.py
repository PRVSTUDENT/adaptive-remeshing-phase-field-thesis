#!/usr/bin/env python3
"""Regression tests for NON-EQUIVALENT Case3 surrogate scaling (never thesis Case3)."""
from __future__ import annotations
import json, sys
from pathlib import Path
THIS = Path(__file__).resolve().parent
PKG = THIS.parent
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))
import autonomous_driver_v1 as core
import fresh_start_step0 as fs0


def test_surrogate_scaling_config_deck_step0():
    cfg = core.load_case_config(path=PKG / "autonomous_driver_configs/case3_surrogate_non_equivalent_v1_1_headroom_r1.json")
    assert cfg["surrogate_non_equivalent"]["enabled"] is True
    assert "NON_THESIS" in cfg["surrogate_non_equivalent"]["label"] or "NON_EQUIVALENT" in cfg["surrogate_non_equivalent"]["label"]
    assert abs(float(cfg["l0_mm"]) - 0.057) < 1e-12
    assert abs(float(cfg["material"]["gc_kn_mm"]) - 0.000456) < 1e-12
    assert cfg["geometry"]["plate_bounds"] == [0.0, 6.5, 0.0, 12.0]
    assert abs(cfg["geometry"]["slit_y"] - 7.0) < 1e-12
    assert abs(cfg["geometry"]["slit_a0"] - 1.0) < 1e-12
    holes = {v["name"]: (v["x"], v["y"], v["r"]) for v in cfg["geometry"]["voids"]}
    assert abs(holes["central_hole"][0] - 3.65) < 1e-12 and abs(holes["central_hole"][1] - 5.1) < 1e-12 and abs(holes["central_hole"][2] - 1.0) < 1e-12
    assert abs(holes["lower_pin_hole"][2] - 0.5) < 1e-12 and abs(holes["upper_pin_hole"][2] - 0.5) < 1e-12
    assert cfg["geometry"]["rp_coords_mm"] == [2.0, 10.0]
    assert abs(cfg["cycle"]["u2_advance_mm"] - 0.00125) < 1e-12
    assert abs(cfg["cycle"]["step2_max_u2_increment_mm"] - 0.00015625) < 1e-12
    assert cfg["cycle"]["step2_ramp"] == "linear_hold"
    assert cfg["cycle"]["stop_and_accept"]["enabled"] is True
    assert cfg["coverage_guard"]["graded_safety"]["enabled"] is True
    d = cfg["cycle"]["refinement"]["reduced_refinement"]["directional"]
    assert d["ahead_l0_mult"] == 6.0 and d["lateral_l0_mult"] == 2.0 and d["behind_l0_mult"] == 1.0
    deck = PKG.parents[2] / cfg["coarse_donor"]["deck_rel"]
    nodes, quads, tris, _nsets = fs0.parse_coarse_deck(deck)
    assert len(nodes) == 4812 and len(quads) == 4542 and len(tris) == 129
    xs = [xy[0] for xy in nodes.values()]; ys = [xy[1] for xy in nodes.values()]
    assert max(xs) <= 6.5 + 1e-9 and max(ys) <= 12.0 + 1e-9
    audit = json.loads((PKG / "SURROGATE_CASE3_NON_EQUIVALENT_V1_1_STEP0_PREVIEW_20270101/SURROGATE_C3_STEP0_AUDIT.json").read_text(encoding="utf-8"))
    assert audit["base_nphys"] == 4671 and audit["nphys"] > audit["base_nphys"]
    assert abs(audit["l0_mm"] - 0.057) < 1e-12 and abs(audit["h_limit_mm"] - 0.0285) < 1e-12
    assert audit["disc_max_h_sqrt_area_mm"] <= 0.0285 + 1e-12
    assert audit["annulus_max_h_sqrt_area_mm"] <= 0.0285 + 1e-12
    assert all(h["untouched"] for h in audit["hole_checks"]) and len(audit["hole_checks"]) == 3


def test_non_surrogate_case3_still_rejects_scaled_l0_gc():
    raw = json.loads((PKG / "autonomous_driver_configs/case3_surrogate_non_equivalent_v1_1_headroom_r1.json").read_text(encoding="utf-8"))
    raw.pop("surrogate_non_equivalent", None)
    try:
        core.validate_case_config(raw)
        raised = False
    except ValueError as exc:
        raised = True
        msg = str(exc)
        assert "l0_mm must equal pinned 0.285" in msg
    assert raised is True
