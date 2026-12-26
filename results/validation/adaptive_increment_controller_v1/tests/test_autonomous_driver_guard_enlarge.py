#!/usr/bin/env python3
"""Offline tests for generic coarse-ahead coverage-guard correction."""
from __future__ import annotations

import copy
import json
import math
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
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402


def _cfg() -> dict:
    raw = json.loads((BASE_DIR / "autonomous_driver_configs/case1_v16.json").read_text(encoding="utf-8"))
    cfg = json.loads(json.dumps({k: v for k, v in raw.items() if not k.startswith("_")}))
    cfg["coverage_guard"] = {
        "enabled": True,
        "damage_threshold": 0.15,
        "refined_h_over_l0": 0.5,
        "hotspot_damage_threshold": 0.30,
        "hotspot_min_nodes": 1,
        "tip_margin_l0": 2.0,
        "ahead_h_guard_l0": 4.0,
        "max_coverage_halvings": 2,
        "coarse_ahead_policy": "enlarge_path_ahead_retry",
        "max_coarse_ahead_enlargements": 2,
        "coarse_ahead_enlarge_step_l0": 4.0,
    }
    return cfg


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


def _synthetic_state(cfg, *, center, d_peak, width, u2_mm):
    inp = REPO_ROOT / cfg["coarse_donor"]["deck_rel"]
    mesh = sixg.parse_case1_inp_mesh(inp)
    cx, cy = center
    d_node = {}
    for n, (x, y) in mesh["nodes"].items():
        r2 = (x - cx) ** 2 + (y - cy) ** 2
        d_node[n] = min(d_peak, d_peak * math.exp(-r2 / (2.0 * width ** 2)))
    u_disp = {n: (0.0, u2_mm * y) for n, (x, y) in mesh["nodes"].items()}
    d_elem = {e: sum(d_node[n] for n in c) / float(len(c))
              for e, c in list(mesh["quads"].items()) + list(mesh["tris"].items())}
    gp_h = {}
    for eid in mesh["quads"]:
        for g in range(1, 5):
            gp_h[(eid, g)] = max(1.0e-5, d_elem[eid] * 0.5)
    for eid in mesh["tris"]:
        gp_h[(eid, 1)] = max(1.0e-5, d_elem[eid] * 0.5)
    mm = aic.MeshModel(
        nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
        n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
        elem_levels={e: 0 for e in list(mesh["quads"]) + list(mesh["tris"])},
        parent_map={}, hanging_ties=[],
        slit_y=float(cfg["geometry"]["slit_y"]), slit_a0=float(cfg["geometry"]["slit_a0"]),
    )
    return aic.CommittedState(
        ext_step=1, remesh_cycle=0, u_ext_mm=u2_mm, u_disp=u_disp, d_node=d_node,
        d_elem=d_elem, gp_h=gp_h, d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=0.59, rf2_top_kN=0.59, rf2_bot_kN=-0.59, e_elastic_kNmm=0.00162,
        e_fracture_kNmm=5.45e-5, mesh=mm, cumulative_internal_incs=1,
    )


class TestGuardEnlargeCorrection(unittest.TestCase):
    def test_01_policy_classification_and_validation(self) -> None:
        cfg = _cfg()
        core.validate_case_config(cfg)
        self.assertEqual(core.coverage_rollback_policy_for_reasons(
            cfg, ["COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.004915MM"]), core.COVERAGE_ROLLBACK_ENLARGE)
        self.assertEqual(core.coverage_rollback_policy_for_reasons(
            cfg, ["COVERAGE_DAMAGE_OUTSIDE_REFINED_1_NODES_MAXD_0.2000"]), core.COVERAGE_ROLLBACK_HALVE)
        self.assertEqual(core.coverage_rollback_policy_for_reasons(
            cfg, ["COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.004915MM",
                  "COVERAGE_DAMAGE_OUTSIDE_REFINED_1_NODES_MAXD_0.2000"]), core.COVERAGE_ROLLBACK_ENLARGE)
        self.assertEqual(core.coverage_rollback_policy_for_reasons(
            cfg, ["COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.004915MM",
                  "COVERAGE_DAMAGE_OUTSIDE_REFINED_1_NODES_MAXD_0.2000"],
            coverage_enlarge_level=2), core.COVERAGE_ROLLBACK_HALVE)
        self.assertEqual(core.coverage_rollback_policy_for_reasons(
            cfg, ["COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.004915MM"],
            coverage_enlarge_level=2), core.COVERAGE_ROLLBACK_ENLARGE)
        bad = copy.deepcopy(cfg)
        bad["coverage_guard"]["coarse_ahead_policy"] = "bogus"
        with self.assertRaises(ValueError):
            core.validate_case_config(bad)
        bad2 = copy.deepcopy(cfg)
        bad2["coverage_guard"]["max_coarse_ahead_enlargements"] = 0
        with self.assertRaises(ValueError):
            core.validate_case_config(bad2)
        bad3 = copy.deepcopy(cfg)
        bad3["coverage_guard"]["coarse_ahead_enlarge_step_l0"] = -1.0
        with self.assertRaises(ValueError):
            core.validate_case_config(bad3)

    def test_02_driver_enlarge_retries_same_advance_and_donor(self) -> None:
        cfg = _cfg()
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 5
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(tip_ahead_4l0_coarse_elems=2,
                                            tip_ahead_4l0_coarse_max_h_mm=0.004915)}
        ok = {"coverage_guard": _pass_raw()}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)}, {"metrics": dict(ok, rf2_end_kN=0.586)}]
        with tempfile.TemporaryDirectory(prefix="ad_cov_enl_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["accepted_cycles"], 1)
            self.assertEqual(summary["rejected_attempts_count"], 1)
            self.assertEqual(len(backend.requests), 2)
            r0, r1 = backend.requests
            self.assertEqual(r0["coverage_enlarge_level"], 0)
            self.assertEqual(r1["coverage_enlarge_level"], 1)
            self.assertAlmostEqual(r0["advance_mm"], cfg["cycle"]["u2_advance_mm"], places=12)
            self.assertAlmostEqual(r1["advance_mm"], r0["advance_mm"], places=12)
            self.assertEqual(r0["halving_level"], 0)
            self.assertEqual(r1["halving_level"], 0)
            self.assertEqual(r1["donor_state"]["attempt_id"], "coarse_donor")
            rows = drv.history
            self.assertEqual(rows[1]["coverage_rollback_policy"], core.COVERAGE_ROLLBACK_ENLARGE)
            self.assertEqual(rows[1]["coverage_enlarge_level"], 0)
            self.assertEqual(rows[2]["accepted"], True)
            self.assertEqual(rows[2]["coverage_enlarge_level"], 1)
            events = [json.loads(l)["event"] for l in
                      (Path(td) / "run" / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertIn("coverage_guard_enlarge_path_ahead_retry", events)
            self.assertNotIn("coverage_guard_rollback_halve", events)

    def test_03_damage_outside_retains_advance_halving(self) -> None:
        cfg = _cfg()
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 5
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(damage_outside_refined_new_nodes=1,
                                            damage_outside_refined_new_max_d=0.2)}
        ok = {"coverage_guard": _pass_raw()}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)}, {"metrics": dict(ok, rf2_end_kN=0.586)}]
        with tempfile.TemporaryDirectory(prefix="ad_cov_half_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            drv.run(resume=False)
            r0, r1 = backend.requests
            self.assertEqual(r0["coverage_enlarge_level"], 0)
            self.assertEqual(r1["coverage_enlarge_level"], 0)
            self.assertAlmostEqual(r1["advance_mm"], r0["advance_mm"] / 2.0, places=12)
            self.assertEqual(r1["halving_level"], 1)
            self.assertEqual(drv.history[1]["coverage_rollback_policy"], core.COVERAGE_ROLLBACK_HALVE)
            events = [json.loads(l)["event"] for l in
                      (Path(td) / "run" / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertIn("coverage_guard_rollback_halve", events)
            self.assertNotIn("coverage_guard_enlarge_path_ahead_retry", events)

    def test_04_enlargement_limit_stops_and_checkpoint_persists(self) -> None:
        cfg = _cfg()
        cfg["coverage_guard"]["max_coarse_ahead_enlargements"] = 1
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 8
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(tip_ahead_4l0_coarse_elems=2,
                                            tip_ahead_4l0_coarse_max_h_mm=0.004915)}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)} for _ in range(3)]
        with tempfile.TemporaryDirectory(prefix="ad_cov_enl_lim_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["status"], core.STATUS_STOPPED_COVERAGE_GUARD_LIMIT)
            self.assertIn("COVERAGE_GUARD_MAX_ENLARGEMENTS_1_PRESERVE_FOR_REVIEW", summary["termination_reason"])
            self.assertEqual(len(backend.requests), 2)
            self.assertEqual(backend.requests[0]["coverage_enlarge_level"], 0)
            self.assertEqual(backend.requests[1]["coverage_enlarge_level"], 1)
            self.assertAlmostEqual(backend.requests[1]["advance_mm"], backend.requests[0]["advance_mm"], places=12)
            self.assertEqual(backend.requests[1]["halving_level"], 0)
            cp = json.loads((Path(td) / "run" / "checkpoint.json").read_text())
            self.assertEqual(cp["coverage_enlarge_level"], 1)
            events = [json.loads(l)["event"] for l in
                      (Path(td) / "run" / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            self.assertIn("stop_coverage_guard_enlarge_limit", events)

    def test_05_backend_enlargement_covers_guard_radius_and_keeps_physics(self) -> None:
        cfg = _cfg()
        st = _synthetic_state(cfg, center=(0.5, 0.5), d_peak=0.34, width=0.03, u2_mm=0.0069)
        ref0, info0 = ab.build_red_green_receiver(st, cfg, 1, coverage_enlarge_level=0)
        ref1, info1 = ab.build_red_green_receiver(st, cfg, 1, coverage_enlarge_level=1)
        m0 = info0["coverage_guard_enlargement"]
        m1 = info1["coverage_guard_enlargement"]
        self.assertFalse(m0["enabled"])
        self.assertTrue(m1["enabled"])
        self.assertEqual(m1["level"], 1)
        self.assertGreater(m1["effective_eval_radius_l0"], m0["effective_eval_radius_l0"])
        self.assertGreater(m1["effective_refine_radius_l0"], m0["effective_refine_radius_l0"])
        self.assertAlmostEqual(m1["effective_eval_radius_l0"], 8.0, places=12)
        self.assertAlmostEqual(m1["effective_refine_radius_l0"], 8.0, places=12)
        self.assertGreater(m1["corridor_half_height_mm_after"], m1["corridor_half_height_mm_before"])
        hg0 = info0["donor_h_guard"]["after"]
        hg1 = info1["donor_h_guard"]["after"]
        self.assertTrue(hg1["passed"])
        self.assertLessEqual(hg1["h_max_mm"], hg1["max_allowed_h_mm"] + 1e-12)
        self.assertGreaterEqual(hg1["band_elem_count"], hg0["band_elem_count"])
        self.assertGreaterEqual(len(ref1["quads"]) + len(ref1["tris"]), len(ref0["quads"]) + len(ref0["tris"]))
        self.assertEqual(cfg["cycle"]["hold_gate_pct"], 5.0)
        self.assertEqual(cfg["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
        self.assertTrue(cfg["cycle"]["snap_exception"]["enabled"])
        self.assertNotIn("multi_hotspot", cfg["cycle"]["refinement"])


    def test_06_resume_loader_prefers_terminal_frame_over_donor_cutoff(self) -> None:
        import csv
        cfg = _cfg()
        def row(**over):
            r = {
                "kind": "CYCLE_ATTEMPT", "accepted": True, "cycle": 4, "attempt_id": "cycle04_att06_h5",
                "attempt_dir_rel": "attempts/cycle04_att06_h5",
                "source_inp": "attempts/cycle04_att06_h5/AUTOC3_CYCLE04_ATT06_H5.inp",
                "label": "AUTOC3_CYCLE04_ATT06_H5",
                "target_u2_mm": 0.068255951, "u2_end_mm": 0.06825595,
                "rf2_end_kN": 4.4731033, "e_el_end_kNmm": 0.1, "e_fr_end_kNmm": 0.01,
                "max_d_end": 1.0, "tip_x_mm": 14.5, "tip_y_mm": 69.7,
                "elems": 10755, "n_nodes": 9565, "q4": 7939, "t3": 2816, "hanging_ties": 0,
                "cutoff_step": 2, "cutoff_inc": 13, "total_increments": 18,
            }
            r.update(over)
            return r
        with tempfile.TemporaryDirectory(prefix="ad_resume_term_") as td:
            rd = Path(td) / "run"
            adir = rd / "attempts/cycle04_att06_h5"
            adir.mkdir(parents=True)
            (adir / "AUTOC3_CYCLE04_ATT06_H5.inp").write_text("*HEADING\n", encoding="utf-8")
            # Explicit terminal fields win over donor cutoff fields.
            d = core.donor_state_from_accepted_history_row(row(terminal_step=2, terminal_inc=8), run_dir=rd)
            self.assertEqual((d["state_loader"]["step"], d["state_loader"]["inc"]), (2, 8))
            # Legacy row (no terminal fields): checkpoint donor loader with matching attempt wins when no CSV.
            (rd / "checkpoint.json").write_text(json.dumps({
                "donor": {"attempt_id": "cycle04_att06_h5", "state_loader": {"step": 2, "inc": 8}}
            }), encoding="utf-8")
            d2 = core.donor_state_from_accepted_history_row(row(), run_dir=rd)
            self.assertEqual((d2["state_loader"]["step"], d2["state_loader"]["inc"]), (2, 8))
            # Authentic attempt rf_u_increments.csv overrides a stale/wrong checkpoint loader (c4 case).
            (rd / "checkpoint.json").write_text(json.dumps({
                "donor": {"attempt_id": "cycle04_att06_h5", "state_loader": {"step": 2, "inc": 13}}
            }), encoding="utf-8")
            with (adir / "rf_u_increments.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh); w.writerow(["step", "increment", "u2_mm", "rf2_kN"])
                w.writerow([1, 10, 0.067865326, 4.5874894])
                w.writerow([2, 8, 0.068255951, 4.4731033])
            d3 = core.donor_state_from_accepted_history_row(row(), run_dir=rd)
            self.assertEqual((d3["state_loader"]["step"], d3["state_loader"]["inc"]), (2, 8))


    def test_07_combined_rejection_enlarges_first_keeping_advance(self) -> None:
        cfg = _cfg()
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 8
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(tip_ahead_4l0_coarse_elems=2,
                                            tip_ahead_4l0_coarse_max_h_mm=0.004915,
                                            damage_outside_refined_new_nodes=2,
                                            damage_outside_refined_new_max_d=0.22)}
        ok = {"coverage_guard": _pass_raw()}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)}, {"metrics": dict(fail, rf2_end_kN=0.587)},
                  {"metrics": dict(ok, rf2_end_kN=0.586)}]
        with tempfile.TemporaryDirectory(prefix="ad_cov_comb_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["accepted_cycles"], 1)
            self.assertEqual([r["coverage_enlarge_level"] for r in backend.requests], [0, 1, 2])
            self.assertAlmostEqual(backend.requests[1]["advance_mm"], backend.requests[0]["advance_mm"], places=12)
            self.assertAlmostEqual(backend.requests[2]["advance_mm"], backend.requests[0]["advance_mm"], places=12)
            self.assertEqual([r["halving_level"] for r in backend.requests], [0, 0, 0])
            self.assertEqual(drv.history[1]["coverage_rollback_policy"], core.COVERAGE_ROLLBACK_ENLARGE)
            self.assertEqual(drv.history[2]["coverage_rollback_policy"], core.COVERAGE_ROLLBACK_ENLARGE)

    def test_08_combined_rejection_halves_after_enlargement_exhausted(self) -> None:
        cfg = _cfg()
        cfg["cycle"]["max_cycles"] = 1
        cfg["cycle"]["iteration_cap"] = 8
        cfg["cycle"]["late_stage"] = {"enabled": False}
        fail = {"coverage_guard": _pass_raw(tip_ahead_4l0_coarse_elems=2,
                                            tip_ahead_4l0_coarse_max_h_mm=0.004915,
                                            damage_outside_refined_new_nodes=1,
                                            damage_outside_refined_new_max_d=0.21)}
        ok = {"coverage_guard": _pass_raw()}
        script = [{"metrics": dict(fail, rf2_end_kN=0.588)} for _ in range(3)] + [{"metrics": dict(ok, rf2_end_kN=0.586)}]
        with tempfile.TemporaryDirectory(prefix="ad_cov_comblim_") as td:
            backend = core.MockSolverBackend(cfg, script, clock=core.DeterministicClock())
            drv = core.AutonomousDriver(cfg, Path(td) / "run", backend, clock=core.DeterministicClock(), mode="dry-run")
            summary = drv.run(resume=False)
            self.assertEqual(summary["accepted_cycles"], 1)
            self.assertEqual([r["coverage_enlarge_level"] for r in backend.requests], [0, 1, 2, 2])
            self.assertEqual([r["halving_level"] for r in backend.requests], [0, 0, 0, 1])
            self.assertAlmostEqual(backend.requests[3]["advance_mm"], backend.requests[2]["advance_mm"] / 2.0, places=12)
            self.assertEqual(drv.history[-2]["coverage_rollback_policy"], core.COVERAGE_ROLLBACK_HALVE)


    def test_09_case2_failed_1431571_receiver_post_repair_hguard(self) -> None:
        """Regression: Case2 1431571 cycle2 enlarge level1 receiver must satisfy strict h<=l0/2."""
        import numpy as np
        ev = BASE_DIR / "c2_failed_1431571_harvest_20261226/evidence"
        snap = json.loads((ev / "attempts/cycle01_att01_h0/mesh_damage_snapshot.json").read_text(encoding="utf-8"))
        cfg = json.loads((ev / "config_snapshot.json").read_text(encoding="utf-8"))["config"]
        nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
        quads = {int(q[0]): [int(x) for x in q[1:]] for q in snap["quads"]}
        tris = {int(t[0]): [int(x) for x in t[1:]] for t in snap["tris"]}
        d_node = {int(x[0]): float(x[1]) for x in snap["d_node"]}
        d_elem = {int(x[0]): float(x[1]) for x in snap["d_elem"]}
        n_top = {n for n, (x, y) in nodes.items() if abs(y - 1.0) < 1e-7}
        n_bottom = {n for n, (x, y) in nodes.items() if abs(y - 0.0) < 1e-7}
        pin = min(nodes, key=lambda n: math.hypot(nodes[n][0] - 0.5, nodes[n][1] - 1.0))
        mm = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=n_top, n_bottom=n_bottom,
                           n_pin={pin}, elem_levels={e: 0 for e in list(quads) + list(tris)},
                           parent_map={}, hanging_ties=[], slit_y=float(cfg["geometry"]["slit_y"]),
                           slit_a0=float(cfg["geometry"]["slit_a0"]))
        u2 = float(snap.get("u2_mm") or 0.0048651429)
        u_disp = {n: (0.0, u2 * y) for n, (x, y) in nodes.items()}
        state = aic.CommittedState(
            ext_step=2, remesh_cycle=1, u_ext_mm=u2, u_disp=u_disp, d_node=d_node, d_elem=d_elem,
            gp_h={}, d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
            rf2_kN=float(snap.get("rf2_kN") or 0.52063799),
            rf2_top_kN=float(snap.get("rf2_kN") or 0.52063799),
            rf2_bot_kN=-float(snap.get("rf2_kN") or 0.52063799),
            e_elastic_kNmm=0.0012664891205704193, e_fracture_kNmm=3.7437564902275694e-05,
            mesh=mm, cumulative_internal_incs=195,
        )
        ref, info = ab.build_red_green_receiver(state, cfg, 2, coverage_enlarge_level=1)
        hg = info["donor_h_guard"]["after"]
        self.assertTrue(hg["passed"])
        self.assertLessEqual(hg["h_max_mm"], hg["max_allowed_h_mm"] + 1e-12)
        self.assertEqual(cfg["cycle"]["hold_gate_pct"], 5.0)
        self.assertEqual(cfg["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
        self.assertGreaterEqual(len(ref["quads"]) + len(ref["tris"]), 6471)


if __name__ == "__main__":
    unittest.main()
