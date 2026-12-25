#!/usr/bin/env python3
"""Offline tests for generic post-cycle coverage guard + peak diagnostic stop."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(BASE_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as core  # noqa: E402
import autonomous_driver_abaqus as ab  # noqa: E402
import adaptive_increment_controller as aic  # noqa: E402


def _cfg() -> dict:
    raw = json.loads((BASE_DIR / "autonomous_driver_configs/case1_v16.json").read_text(encoding="utf-8"))
    return json.loads(json.dumps({k: v for k, v in raw.items() if not k.startswith("_")}))


def _guard_cfg(**over):
    g = {
        "enabled": True,
        "damage_threshold": 0.15,
        "refined_h_over_l0": 0.5,
        "hotspot_damage_threshold": 0.30,
        "hotspot_min_nodes": 1,
        "tip_margin_l0": 2.0,
        "ahead_h_guard_l0": 4.0,
        "max_coverage_halvings": 2,
    }
    g.update(over)
    return g


def _pass_raw(**over):
    r = {
        "enabled": True,
        "n_coarse_elems": 100,
        "damage_outside_refined_new_nodes": 0,
        "damage_outside_refined_new_max_d": 0.0,
        "secondary_hotspot_count": 1,
        "secondary_hotspot_baseline_count": 1,
        "secondary_hotspot_outside_refined_count": 0,
        "secondary_hotspot_outside_refined_baseline_count": 0,
        "tip_to_coarse_refined_boundary_mm": 1.0,
        "tip_ahead_4l0_coarse_elems": 0,
        "tip_ahead_4l0_coarse_max_h_mm": 0.0,
    }
    r.update(over)
    return r


class TestCoverageGuardAndPeakStop(unittest.TestCase):
    def test_01_validation_and_pure_coverage_guard(self) -> None:
        cfg = _cfg()
        cfg["coverage_guard"] = _guard_cfg()
        cfg["cycle"]["peak_diagnostic_stop"] = {"enabled": True, "rf2_fraction_of_peak": 0.80, "u2_limit_mm": 0.090}
        core.validate_case_config(cfg)
        bad = copy.deepcopy(cfg)
        bad["coverage_guard"]["refined_h_over_l0"] = 1.0
        with self.assertRaises(ValueError):
            core.validate_case_config(bad)
        bad2 = copy.deepcopy(cfg)
        bad2["cycle"]["peak_diagnostic_stop"]["rf2_fraction_of_peak"] = 1.2
        with self.assertRaises(ValueError):
            core.validate_case_config(bad2)
        # pure evaluation: pass then each trigger
        gcfg = copy.deepcopy(cfg)
        self.assertTrue(core.evaluate_coverage_guard(gcfg, {"coverage_guard": _pass_raw()})["passed"])
        out = core.evaluate_coverage_guard(gcfg, {"coverage_guard": _pass_raw(
            damage_outside_refined_new_nodes=2, damage_outside_refined_new_max_d=0.17)})
        self.assertFalse(out["passed"])
        self.assertTrue(out["reasons"][0].startswith("COVERAGE_DAMAGE_OUTSIDE_REFINED_2_NODES"))
        out = core.evaluate_coverage_guard(gcfg, {"coverage_guard": _pass_raw(
            secondary_hotspot_outside_refined_count=2, secondary_hotspot_outside_refined_baseline_count=0)})
        self.assertFalse(out["passed"])
        self.assertTrue(out["reasons"][0].startswith("COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED_2"))
        out = core.evaluate_coverage_guard(gcfg, {"coverage_guard": _pass_raw(
            tip_ahead_4l0_coarse_elems=3, tip_ahead_4l0_coarse_max_h_mm=0.009)})
        self.assertFalse(out["passed"])
        self.assertTrue(out["reasons"][0].startswith("COVERAGE_COARSE_ELEMENT_AHEAD_4L0_3"))
        out = core.evaluate_coverage_guard(gcfg, {"coverage_guard": _pass_raw(
            tip_to_coarse_refined_boundary_mm=0.010)})
        self.assertFalse(out["passed"])
        self.assertTrue(out["reasons"][0].startswith("COVERAGE_TIP_WITHIN_2L0"))
        out = core.evaluate_coverage_guard(gcfg, {})
        self.assertFalse(out["passed"])
        self.assertEqual(out["reasons"], ["COVERAGE_GUARD_METRICS_MISSING"])

    def test_02_backend_coverage_mesh_metrics(self) -> None:
        # 4 refined 0.5x0.5 quads [0,1]^2 (h=0.5, l0=1 -> h<=l0/2) + one coarse quad [1,0]-[3,2] (h=2).
        nodes = {
            1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
            4: (0.0, 0.5), 5: (0.5, 5.0 * 0 + 0.5), 6: (1.0, 0.5),
            7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
            10: (3.0, 0.0), 11: (3.0, 2.0), 12: (1.0, 2.0),
        }
        quads = {
            101: [1, 2, 5, 4], 102: [2, 3, 6, 5], 103: [4, 5, 8, 7], 104: [5, 6, 9, 8],
            201: [3, 10, 11, 12],
        }
        mm = aic.MeshModel(nodes=nodes, quads=quads, tris={}, n_top=set(), n_bottom=set(), n_pin=set(),
                           elem_levels={e: 0 for e in quads}, parent_map={}, hanging_ties=[],
                           slit_y=-1.0, slit_a0=-1.0)
        cfg = {"l0_mm": 1.0, "coverage_guard": _guard_cfg()}
        d = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0, 6: 0.0, 7: 0.0, 8: 0.0, 9: 0.0,
             10: 0.35, 11: 0.0, 12: 0.0, 4: 0.4}
        # node 4 (0,1) and node 11 (1,2)?? use separated refined nodes 1 and 9 for hotspot
        d[1] = 0.35; d[9] = 0.35
        base = {n: 0.0 for n in nodes}
        m = ab.compute_coverage_guard_metrics(mm, d, base, cfg, tip_xy_mm=(0.5, 0.5))
        self.assertTrue(m["enabled"])
        self.assertEqual(m["damage_outside_refined_new_nodes"], 1)  # node 10 in coarse
        self.assertAlmostEqual(m["damage_outside_refined_new_max_d"], 0.35)
        self.assertEqual(m["damage_outside_refined_all_nodes"], 1)
        self.assertGreaterEqual(m["secondary_hotspot_count"], 2)
        self.assertEqual(m["secondary_hotspot_baseline_count"], 0)
        self.assertGreaterEqual(m["secondary_hotspot_outside_refined_count"], 1)
        self.assertEqual(m["secondary_hotspot_outside_refined_baseline_count"], 0)
        # distance from tip (0.5,0.5) to coarse element [1,0]-[3,2] boundary is 0.5 mm
        self.assertAlmostEqual(m["tip_to_coarse_refined_boundary_mm"], 0.5, places=9)
        self.assertAlmostEqual(m["tip_to_coarse_refined_boundary_l0"], 0.5, places=9)
        cfg_ahead = copy.deepcopy(cfg)
        cfg_ahead["coverage_guard"]["ahead_h_guard_l0"] = 1.6
        m_ahead = ab.compute_coverage_guard_metrics(mm, d, base, cfg_ahead, tip_xy_mm=(0.5, 0.5))
        self.assertGreaterEqual(m_ahead["tip_ahead_4l0_coarse_elems"], 1)
        self.assertGreater(m_ahead["tip_ahead_4l0_coarse_max_h_mm"], 0.5)
        # same damage but baseline already had it -> not "new"; baseline hotspot count matches solved
        m2 = ab.compute_coverage_guard_metrics(mm, d, {**base, 10: 0.35, 1: 0.35, 9: 0.35}, cfg, tip_xy_mm=(0.5, 0.5))
        self.assertEqual(m2["damage_outside_refined_new_nodes"], 0)
        self.assertEqual(m2["secondary_hotspot_count"], m2["secondary_hotspot_baseline_count"])

    def test_03_driver_coverage_rejection_halves_and_retries(self) -> None:
        cfg = _cfg()
        cfg["coverage_guard"] = _guard_cfg(max_coverage_halvings=2)
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 5
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(damage_outside_refined_new_nodes=1, damage_outside_refined_new_max_d=0.2)}
        ok = {"coverage_guard": _pass_raw()}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588, solver_wall_sec=1.0)},
                  {"metrics": dict(ok, rf2_end_kN=0.586, solver_wall_sec=1.0)}]
        with tempfile.TemporaryDirectory(prefix="ad_cov_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            hist = json.loads((Path(td) / "run" / "full_history.json").read_text())["rows"]
            cyc = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT"]
            self.assertEqual(len(cyc), 2)
            self.assertEqual(cyc[0]["status"], core.REJECTED_COVERAGE_GUARD)
            self.assertTrue(cyc[0]["coverage_guard_reasons"][0].startswith("COVERAGE_DAMAGE_OUTSIDE_REFINED"))
            self.assertEqual(cyc[1]["status"], core.ACCEPTED_STATUS)
            self.assertEqual(len(backend.requests), 2)
            self.assertAlmostEqual(backend.requests[0]["advance_mm"], cfg["cycle"]["u2_advance_mm"], places=12)
            self.assertAlmostEqual(backend.requests[1]["advance_mm"], cfg["cycle"]["u2_advance_mm"] / 2.0, places=12)
            self.assertEqual(backend.requests[1]["donor_state"]["attempt_id"], "coarse_donor")
            self.assertEqual(summary["accepted_cycles"], 1)
            self.assertEqual(summary["rejected_attempts_count"], 1)

    def test_04_driver_coverage_halving_limit_stops(self) -> None:
        cfg = _cfg()
        cfg["coverage_guard"] = _guard_cfg(max_coverage_halvings=2)
        cfg["cycle"]["max_cycles"] = 2
        cfg["cycle"]["iteration_cap"] = 8
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(secondary_hotspot_outside_refined_count=1,
                                            secondary_hotspot_outside_refined_baseline_count=0)}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)} for _ in range(4)]
        with tempfile.TemporaryDirectory(prefix="ad_cov_lim_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["status"], core.STATUS_STOPPED_COVERAGE_GUARD_LIMIT)
            self.assertEqual(len(backend.requests), 3)  # h0 reject, h1 reject, h2 reject -> stop
            advs = [r["advance_mm"] for r in backend.requests]
            self.assertAlmostEqual(advs[1], advs[0] / 2.0)
            self.assertAlmostEqual(advs[2], advs[0] / 4.0)

    def test_05_peak_diagnostic_stop_and_checkpoint(self) -> None:
        cfg = _cfg()
        cfg["cycle"]["max_cycles"] = 10
        cfg["cycle"]["iteration_cap"] = 10
        cfg["cycle"]["late_stage"] = {"enabled": False}
        cfg["cycle"]["peak_diagnostic_stop"] = {"enabled": True, "rf2_fraction_of_peak": 0.80, "u2_limit_mm": 0.090}
        script = [{"metrics": {"rf2_end_kN": 0.590013}},
                  {"metrics": {"rf2_end_kN": 0.50}},
                  {"metrics": {"rf2_end_kN": 0.46}}]
        with tempfile.TemporaryDirectory(prefix="ad_peak_stop_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["status"], core.STATUS_STOPPED_PEAK_DIAGNOSTIC)
            self.assertIn("RF2_LE_80PCT_PEAK", summary["termination_reason"])
            self.assertEqual(summary["accepted_cycles"], 3)
            cp = json.loads((Path(td) / "run" / "checkpoint.json").read_text())
            self.assertEqual(cp["status"], core.STATUS_STOPPED_PEAK_DIAGNOSTIC)
            self.assertEqual(cp["donor"]["attempt_id"], "cycle03_att01_h0")
        # u2 limit branch
        cfg2 = copy.deepcopy(cfg)
        cfg2["cycle"]["peak_diagnostic_stop"] = {"enabled": True, "rf2_fraction_of_peak": 0.80, "u2_limit_mm": 0.00551}
        with tempfile.TemporaryDirectory(prefix="ad_peak_stop_u_") as td:
            backend = core.MockSolverBackend(cfg2, [{"metrics": {"rf2_end_kN": 0.590013}}], clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg2, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["status"], core.STATUS_STOPPED_PEAK_DIAGNOSTIC)
            self.assertIn("U2_GE_0.00551MM", summary["termination_reason"])


if __name__ == "__main__":
    unittest.main()
