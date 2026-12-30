"""Unit tests for predictive refinement helpers (v1)."""
from __future__ import annotations

import copy
import json
import math
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

import autonomous_driver_v1 as core

CONFIG_REL = "autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json"

PREDICTIVE_REFINEMENT = {
    "enabled": True,
    "capsule": {
        "min_ahead_l0_mult": 6.0,
        "safety_ahead_l0_mult": 4.0,
        "max_ahead_l0_mult": 12.0,
        "min_lateral_half_l0_mult": 3.0,
        "lateral_half_fraction": 0.35,
        "core_h_over_l0": 0.5,
        "ring1_width_l0_mult": 2.0,
        "ring2_width_l0_mult": 4.0,
        "ring1_h_over_l0": 1.0,
        "ring2_h_over_l0": 2.0,
        "behind_l0_mult": 0.5,
        "uncertain_direction_min_samples": 2,
        "uncertain_direction_angle_deg": 20.0,
    },
    "rejected_retry": {"enabled": True, "safety_margin_l0_mult": 4.0},
    "adaptive_advance": {
        "enabled": True,
        "nominal_advance_mm": 0.0006,
        "min_factor": 0.25,
        "max_factor": 1.0,
        "restore_multiplier": 1.25,
        "low_growth_streak_required": 2,
        "target_extension_l0_mult": 6.0,
    },
}


def _cfg():
    cfg = copy.deepcopy(json.loads((BASE / CONFIG_REL).read_text(encoding="utf-8")))
    cfg["cycle"]["predictive_refinement"] = copy.deepcopy(PREDICTIVE_REFINEMENT)
    return cfg


def _row(cycle, u, tips, accepted=True, status=None):
    if status is None:
        status = "ACCEPTED" if accepted else "REJECTED_COVERAGE_GUARD"
    comps = []
    for (x, y) in tips:
        comps.append(
            {
                "tip_xy_mm": [float(x), float(y)],
                "bbox_mm": [float(x) - 0.001, float(x) + 0.001, float(y) - 0.001, float(y) + 0.001],
                "node_count": 10,
            }
        )
    return {
        "kind": "CYCLE_ATTEMPT",
        "cycle": cycle,
        "attempt_id": "att%d" % cycle,
        "accepted": bool(accepted),
        "status": status,
        "u2_end_mm": float(u),
        "damage_components": comps,
    }


class TestPredictiveRefinementV1(unittest.TestCase):
    def setUp(self):
        self.cfg = _cfg()
        self.l0 = float(self.cfg["l0_mm"])

    def test_straight_growth_capsule(self):
        rows = [
            _row(1, 0.0, [(0.10, 0.50)]),
            _row(2, 0.0006, [(0.13, 0.50)]),
            _row(3, 0.0012, [(0.16, 0.50)]),
        ]
        ctx = core.build_predictive_context(self.cfg, rows, None, 0.0006)
        tip = ctx["tips"][0]
        self.assertFalse(tip["direction_uncertain"])
        self.assertEqual(tip["kind"], "capsule")
        ahead = min(
            12.0 * self.l0,
            max(6.0 * self.l0, tip["predicted_extension_mm"] + 4.0 * self.l0),
        )
        self.assertAlmostEqual(tip["ahead_length_mm"], ahead, places=9)
        halfw = max(3.0 * self.l0, 0.35 * ahead)
        self.assertAlmostEqual(tip["lateral_half_width_mm"], halfw, places=9)
        self.assertEqual(ctx["capsules"][0]["kind"], "capsule")
        q_core = core.predictive_target_at_point(
            ctx, self.l0, tip["tip_xy_mm"][0], tip["tip_xy_mm"][1]
        )
        self.assertAlmostEqual(q_core["target_h_mm"], 0.5 * self.l0, places=9)
        self.assertEqual(q_core["zone"], "predictive_capsule_core")
        x_ring = tip["tip_xy_mm"][0] + tip["ahead_length_mm"] + 0.5 * self.l0
        q_ring = core.predictive_target_at_point(ctx, self.l0, x_ring, tip["tip_xy_mm"][1])
        self.assertAlmostEqual(q_ring["target_h_mm"], 1.0 * self.l0, places=9)
        self.assertEqual(q_ring["zone"], "predictive_capsule_ring1")

    def test_turning_crack_disc(self):
        rows = [
            _row(1, 0.0, [(0.10, 0.50)]),
            _row(2, 0.0006, [(0.13, 0.50)]),
            _row(3, 0.0012, [(0.13, 0.53)]),
        ]
        ctx = core.build_predictive_context(self.cfg, rows, None, 0.0006)
        tip = ctx["tips"][0]
        self.assertTrue(tip["direction_uncertain"])
        self.assertEqual(ctx["capsules"][0]["kind"], "disc")

    def test_secondary_hotspot_separate(self):
        rows = [
            _row(1, 0.0, [(0.10, 0.50), (0.10, 0.20)]),
            _row(2, 0.0006, [(0.13, 0.50), (0.13, 0.20)]),
            _row(3, 0.0012, [(0.16, 0.50), (0.16, 0.20)]),
        ]
        ctx = core.build_predictive_context(self.cfg, rows, None, 0.0006)
        self.assertEqual(len(ctx["tips"]), 2)
        self.assertEqual(len(ctx["capsules"]), 2)
        self.assertEqual(ctx["tips"][0]["component_id"], "primary")
        self.assertEqual(ctx["tips"][1]["component_id"], "secondary_0")
        self.assertNotEqual(
            ctx["capsules"][0]["component_id"], ctx["capsules"][1]["component_id"]
        )

    def test_rejected_retry_region(self):
        rows = [
            _row(1, 0.0, [(0.16, 0.50)], accepted=True),
            _row(
                2,
                0.0006,
                [(0.16, 0.50)],
                accepted=False,
                status="REJECTED_COVERAGE_GUARD",
            ),
        ]
        # make rejected row bbox explicit
        rows[1]["damage_components"][0]["bbox_mm"] = [0.15, 0.17, 0.49, 0.51]
        ctx = core.build_predictive_context(self.cfg, rows, None, 0.0006)
        rr = ctx["retry_region"]
        self.assertIsNotNone(rr)
        self.assertTrue(rr["enabled"])
        comp = rows[1]["damage_components"][0]
        xs = [comp["bbox_mm"][0], comp["bbox_mm"][1], comp["tip_xy_mm"][0]]
        ys = [comp["bbox_mm"][2], comp["bbox_mm"][3], comp["tip_xy_mm"][1]]
        margin = 4.0 * self.l0
        expected = [min(xs) - margin, max(xs) + margin, min(ys) - margin, max(ys) + margin]
        for a, b in zip(rr["bbox_mm"], expected):
            self.assertAlmostEqual(a, b, places=9)
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        q_core = core.predictive_target_at_point(ctx, self.l0, cx, cy)
        self.assertAlmostEqual(q_core["target_h_mm"], 0.5 * self.l0, places=9)
        self.assertIsNotNone(q_core["zone"])
        q_ring = core.predictive_target_at_point(
            ctx, self.l0, min(xs) - margin - 1.0 * self.l0, cy
        )
        self.assertAlmostEqual(q_ring["target_h_mm"], 1.0 * self.l0, places=9)
        self.assertIsNotNone(q_ring["zone"])

    def test_adaptive_advance_bounds_and_restore(self):
        nominal = 0.0006
        # rapid growth
        rapid_rows = [
            _row(1, 0.0, [(0.0, 0.50)]),
            _row(2, 0.0006, [(0.10, 0.50)]),
            _row(3, 0.0012, [(0.20, 0.50)]),
        ]
        res = core.adaptive_advance_selection(self.cfg, rapid_rows, 0.0006)
        self.assertTrue(res["enabled"])
        self.assertGreaterEqual(res["advance_mm"], 0.25 * nominal - 1e-12)
        self.assertLessEqual(res["advance_mm"], 1.0 * nominal + 1e-12)
        self.assertLess(res["factor"], 1.0)
        self.assertGreaterEqual(res["factor"], 0.25)
        # restore after two low-growth accepted cycles
        restore_rows = [
            _row(1, 0.0, [(0.0, 0.50)]),
            _row(2, 0.0006, [(0.10, 0.50)]),
            _row(3, 0.0012, [(0.101, 0.50)]),
            _row(4, 0.0018, [(0.102, 0.50)]),
        ]
        res2 = core.adaptive_advance_selection(self.cfg, restore_rows, 0.0006)
        self.assertGreaterEqual(res2["advance_mm"], 0.25 * nominal - 1e-12)
        self.assertLessEqual(res2["advance_mm"], 1.0 * nominal + 1e-12)
        restore_events = [e for e in res2["events"] if e.get("action") == "restore_factor_1p25"]
        self.assertTrue(len(restore_events) >= 1)
        for e in restore_events:
            self.assertLessEqual(e["factor_after"], e["factor_before"] * 1.25 + 1e-12)
        self.assertLessEqual(res2["factor"], 1.0)

    def test_checkpoint_resume_determinism(self):
        rows = [
            _row(1, 0.0, [(0.10, 0.50)]),
            _row(2, 0.0006, [(0.13, 0.50)]),
            _row(3, 0.0012, [(0.16, 0.50)]),
        ]
        adv = 0.0006
        ctx1 = core.build_predictive_context(self.cfg, rows, None, adv)
        reloaded = json.loads(json.dumps(rows))
        ctx2 = core.build_predictive_context(self.cfg, reloaded, None, adv)
        self.assertEqual(ctx1, ctx2)
        # causal truncated histories
        for i in range(1, len(rows) + 1):
            c_trunc = core.build_predictive_context(self.cfg, rows[:i], None, adv)
            c_reload = core.build_predictive_context(
                self.cfg, json.loads(json.dumps(rows[:i])), None, adv
            )
            self.assertEqual(c_trunc, c_reload)


if __name__ == "__main__":
    unittest.main()