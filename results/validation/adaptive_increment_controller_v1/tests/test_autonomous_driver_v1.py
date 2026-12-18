#!/usr/bin/env python3
"""Unit tests for the single-job autonomous Method C driver core (AUTONOMOUS_DRIVER_BUILD_V1).

Covers:
  * per-case configs + frozen physics/tolerance pins;
  * gate classification vs Case 2 recorded cycle metrics (replay);
  * full replay loop vs recorded Case 2 metrics incl. C06 gate breach rollback;
  * ROLLBACK-ON-GATE-BREACH: halving, max 3 halvings, rejected preservation;
  * non-convergence follows rollback path;
  * per-cycle checkpoint/resume (interrupted attempt + terminal no-op);
  * full-history + cost accounting incl. rejected attempts;
  * deterministic logging (two fresh runs byte-identical);
  * dry-run mode CLI + artifact manifest;
  * offline PBS template emission (never submits).

No PBS, no Abaqus, no network.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
for _p in (str(REPO_ROOT), str(BASE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import autonomous_driver_v1 as drv  # noqa: E402

C2_METRICS = BASE_DIR / "C2_R125_NOLS_CYCLE_METRICS.json"
R2_UEL_SAMPLE = (
    REPO_ROOT
    / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/"
      "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/"
      "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
)


class TestAutonomousDriverCore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="autodrv_test_")
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # ---- helpers
    def _run_replay(self, out_dir: Path):
        cfg = drv.load_case_config(case_id="case2")
        clock = drv.DeterministicClock()
        backend = drv.ReplaySolverBackend(cfg, C2_METRICS, clock=clock)
        driver = drv.AutonomousDriver(cfg, out_dir, backend, clock=clock, mode="replay")
        summary = driver.run(resume=False)
        return cfg, driver, summary

    def _cfg_with_max_cycles(self, n: int):
        cfg = drv.load_case_config(case_id="case2")
        cfg = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
        cfg["cycle"]["max_cycles"] = n
        return cfg

    # ---- 1: configs + pinned constants
    def test_01_case_configs_pinned_physics_and_tolerances(self) -> None:
        hashes = set()
        for case_id, l0 in drv.PINNED_L0_BY_CASE.items():
            cfg = drv.load_case_config(case_id=case_id)
            self.assertEqual(cfg["case_id"], case_id)
            self.assertEqual(cfg["l0_mm"], l0)
            self.assertEqual(cfg["material"]["E_gpa"], 210.0)
            self.assertEqual(cfg["material"]["nu"], 0.3)
            self.assertEqual(cfg["material"]["k_res"], 1.0e-7)
            expected_gc = 0.00228 if case_id == "case3" else 0.0027
            self.assertEqual(cfg["material"]["gc_kn_mm"], expected_gc)
            self.assertEqual(cfg["cycle"]["hold_gate_pct"], 5.0)
            self.assertEqual(cfg["cycle"]["max_halvings"], 3)
            self.assertEqual(cfg["cycle"]["severance"]["rf2_fraction_of_peak"], 0.05)
            self.assertEqual(cfg["geometry"]["expected_holes"], drv.EXPECTED_HOLES_BY_CASE[case_id])
            hashes.add(drv.config_sha256(cfg))
        self.assertEqual(len(hashes), 4)
        # pinned UEL constants vs authentic repo file
        self.assertEqual(drv.EXP_V5_R2_UEL_SHA256, drv.sha256_upper_file(R2_UEL_SAMPLE))
        self.assertEqual(
            drv.FROZEN_UEL_SHA256,
            "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        )
        self.assertEqual(
            drv.EXP_V5_R2_ANCHOR_SHA256,
            "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
        )

    def test_02_invalid_config_rejected_fail_closed(self) -> None:
        base = drv.load_case_config(case_id="case2")
        for mutate in (
            lambda c: c["cycle"].__setitem__("hold_gate_pct", 6.0),
            lambda c: c["cycle"].__setitem__("max_halvings", 4),
            lambda c: c["cycle"]["severance"].__setitem__("rf2_fraction_of_peak", 0.10),
            lambda c: c["material"].__setitem__("E_gpa", 200.0),
            lambda c: c["material"].__setitem__("gc_kn_mm", 0.004),
            lambda c: c.__setitem__("l0_mm", 0.008),
            lambda c: c["cycle"].__setitem__("u2_advance_mm", 0.0),
        ):
            bad = json.loads(json.dumps({k: v for k, v in base.items() if not k.startswith("_")}))
            mutate(bad)
            with self.assertRaises(ValueError):
                drv.validate_case_config(bad)

    # ---- 2: gate classification vs recorded Case 2 metrics
    def test_03_gate_classification_vs_case2_recorded_cycle_metrics(self) -> None:
        cfg = drv.load_case_config(case_id="case2")
        backend = drv.ReplaySolverBackend(cfg, C2_METRICS)
        expected_rejected = {5}  # recorded C06 (-12.1389 % hold RF2, 1 d-healing frame)
        donor = {"rf2_kN": backend.baseline["rf2_end_kN"]}
        self.assertEqual(len(backend.cycles), 8)
        for idx, rec in enumerate(backend.cycles):
            metrics = backend._record_to_metrics(rec, idx)
            # recorded metrics JSON lacks an explicit hole field; replay mode uses the declared
            # recorded-metric-limited exemption. Real mode is strict (checked below).
            decision = drv.evaluate_gate(cfg, metrics, donor, allow_missing_hole_evidence=True)
            self.assertEqual(metrics["rf2_hold_end_jump_pct"], rec["rf2_hold_end_jump_pct"])
            self.assertEqual(metrics["d_healing_count"], rec["d_healing_count"])
            self.assertEqual(metrics["u2_start_mm"], rec["u2_start_mm"])
            self.assertEqual(metrics["u2_end_mm"], rec["u2_end_mm"])
            if idx in expected_rejected:
                self.assertFalse(decision["accepted"])
                self.assertEqual(decision["status"], drv.REJECTED_GATE_BREACH)
                joined = ";".join(decision["reasons"])
                self.assertIn("RF2_HOLD_JUMP", joined)
                self.assertIn("DAMAGE_HEALING", joined)
                self.assertLess(rec["rf2_hold_end_jump_pct"], -cfg["cycle"]["hold_gate_pct"])
            else:
                self.assertTrue(decision["accepted"], msg=f"{rec['label']}: {decision}")
                self.assertEqual(decision["status"], drv.ACCEPTED_STATUS)
                self.assertLessEqual(abs(rec["rf2_hold_end_jump_pct"]), 5.0)
                self.assertEqual(rec["d_healing_count"], 0)
                self.assertEqual(rec["h_healing_count"], 0)
            donor = {"rf2_kN": rec["rf2_end_kN"]}

        # strict (real-mode default): missing hole-untouched evidence for a with-holes case fails closed
        good_rec = backend._record_to_metrics(backend.cycles[0], 0)
        strict_missing = drv.evaluate_gate(cfg, good_rec, donor)
        self.assertFalse(strict_missing["accepted"])
        self.assertIn("MISSING_HOLE_UNTOUCHED_EVIDENCE", ";".join(strict_missing["reasons"]))
        # post-processing failure is classified separately from solver non-convergence
        post = dict(good_rec, solver_status="POSTPROCESS_FAILED",
                    failure_phase="MEASUREMENT", failure_reason="MEASUREMENT_FAILED:test")
        d_post = drv.evaluate_gate(cfg, post, donor)
        self.assertFalse(d_post["accepted"])
        self.assertEqual(d_post["status"], drv.REJECTED_POSTPROCESS_FAILED)
        self.assertIn("POSTPROCESS_FAILURE:MEASUREMENT:MEASUREMENT_FAILED:test", d_post["reasons"][0])

        # non-convergence and hole violation classification (synthetic mutations of a passing record)
        good = dict(backend._record_to_metrics(backend.cycles[0], 0), holes_untouched=True, holes_detected=1)
        bad_conv = dict(good, exit_status=1, sta_completed_successfully=False,
                        solver_status="SOLVER_FAILED", missing_outputs=True)
        d_conv = drv.evaluate_gate(cfg, bad_conv, donor)
        self.assertFalse(d_conv["accepted"])
        self.assertEqual(d_conv["status"], drv.REJECTED_NONCONVERGENCE)
        bad_hole = dict(good, holes_untouched=False, holes_detected=1)
        d_hole = drv.evaluate_gate(cfg, bad_hole, donor)
        self.assertFalse(d_hole["accepted"])
        self.assertIn("HOLE_INTERIOR_TOUCHED", ";".join(d_hole["reasons"]))
        bad_heal = dict(good, h_healing_count=2)
        d_heal = drv.evaluate_gate(cfg, bad_heal, donor)
        self.assertFalse(d_heal["accepted"])
        self.assertIn("HISTORY_HEALING", ";".join(d_heal["reasons"]))

    # ---- 3: full replay loop vs recorded Case 2 metrics
    def test_04_replay_case2_recorded_metrics_driver_rollback_and_severance(self) -> None:
        out = self.tmp / "replay"
        cfg, driver, summary = self._run_replay(out)
        self.assertEqual(summary["status"], drv.STATUS_COMPLETED_SEVERANCE)
        self.assertTrue(summary["severance_achieved"])
        self.assertEqual(summary["accepted_cycles"], 7)
        self.assertEqual(summary["rejected_attempts_count"], 1)
        self.assertEqual(summary["interrupted_attempts_count"], 0)
        self.assertAlmostEqual(summary["peak_rf2_kN"], 0.63983094, places=9)
        self.assertAlmostEqual(summary["final_rf2_kN"], 0.023199412, places=9)
        self.assertAlmostEqual(summary["final_rf2_pct_of_peak"], 3.6259, places=3)
        self.assertAlmostEqual(summary["severance_threshold_kN"], 0.05 * 0.63983094, places=9)

        rows = driver.history
        self.assertEqual(len(rows), 9)  # coarse donor + 8 recorded records consumed
        coarse = rows[0]
        self.assertEqual(coarse["kind"], "COARSE_DONOR")
        self.assertTrue(coarse["accepted"])
        self.assertEqual(coarse["status"], drv.ACCEPTED_STATUS)
        self.assertIn("REPLAY_RECORDED_CASE2_BASELINE_C00", coarse["cutoff_rule"])
        self.assertEqual(coarse["elems"], 2906)
        # C01..C05C accepted
        for i in range(1, 6):
            self.assertTrue(rows[i]["accepted"], msg=f"row {i}: {rows[i]['status']}")
            self.assertEqual(rows[i]["cycle"], i)
            self.assertEqual(rows[i]["attempt_index"], 1)
            self.assertEqual(rows[i]["halving_level"], 0)
        # C06 rejected on gate breach (-12.1389 %, 1 d-healing)
        rej = rows[6]
        self.assertEqual(rej["cycle"], 6)
        self.assertEqual(rej["attempt_index"], 1)
        self.assertEqual(rej["halving_level"], 0)
        self.assertFalse(rej["accepted"])
        self.assertEqual(rej["status"], drv.REJECTED_GATE_BREACH)
        self.assertAlmostEqual(rej["rf2_hold_end_jump_pct"], -12.1389, places=4)
        self.assertEqual(rej["d_healing_count"], 1)
        self.assertIn("RF2_HOLD_JUMP", rej["rejection_reason"])
        self.assertIn("DAMAGE_HEALING", rej["rejection_reason"])
        self.assertEqual(rej["label"], "C06_R125_NOLS_HOLD_DIAGNOSTIC")
        self.assertEqual(rej["parent_donor_attempt_id"], rows[5]["attempt_id"])
        # retry same cycle 6 at half advance, donor unchanged
        retry = rows[7]
        self.assertEqual(retry["cycle"], 6)
        self.assertEqual(retry["attempt_index"], 2)
        self.assertEqual(retry["halving_level"], 1)
        self.assertTrue(retry["accepted"])
        self.assertAlmostEqual(retry["advance_mm"], 0.00015, places=12)
        self.assertAlmostEqual(retry["target_u2_mm"], rows[5]["u2_end_mm"] + 0.00015, places=9)
        self.assertEqual(retry["parent_donor_attempt_id"], rows[5]["attempt_id"])
        self.assertEqual(retry["retry_of_attempt_id"], rej["attempt_id"])
        self.assertEqual(retry["label"], "C07_R125_NOLS")
        # next cycle resets advance/halving and consumes final recorded record -> severance
        last = rows[8]
        self.assertEqual(last["cycle"], 7)
        self.assertEqual(last["attempt_index"], 1)
        self.assertEqual(last["halving_level"], 0)
        self.assertAlmostEqual(last["advance_mm"], 0.0003, places=12)
        self.assertTrue(last["accepted"])
        self.assertTrue(last["severance_reached"])
        self.assertAlmostEqual(last["rf2_end_kN"], 0.023199412, places=9)
        self.assertAlmostEqual(last["rf2_pct_of_peak"], 3.6259, places=3)
        self.assertEqual(last["label"], "C08_R125_NOLS_POSTHOLE")
        # early rows were not severance
        for r in rows[:-1]:
            self.assertFalse(r["severance_reached"])

        # full-history outputs on disk
        hist_json = json.loads((out / "full_history.json").read_text(encoding="utf-8"))
        self.assertEqual(hist_json["schema"], drv.HISTORY_SCHEMA)
        self.assertEqual(len(hist_json["rows"]), 9)
        with (out / "full_history.csv").open(encoding="utf-8", newline="") as fh:
            csv_rows = list(csv.DictReader(fh))
        self.assertEqual(len(csv_rows), 9)
        self.assertEqual(list(csv_rows[0].keys()), drv.CSV_COLUMNS)
        self.assertEqual(csv_rows[6]["status"], drv.REJECTED_GATE_BREACH)
        self.assertEqual(csv_rows[6]["accepted"], "false")
        self.assertEqual(csv_rows[8]["severance_reached"], "true")
        self.assertEqual(csv_rows[8]["status"], drv.ACCEPTED_STATUS)

        # cost accounting incl. rejected attempt (recorded pbs_walltime)
        cost = json.loads((out / "cost_accounting.json").read_text(encoding="utf-8"))
        tot = cost["totals"]
        self.assertEqual(cost["schema"], drv.COST_SCHEMA)
        self.assertEqual(tot["accepted_cycle_attempts_count"], 7)
        self.assertEqual(tot["rejected_attempts_count"], 1)
        self.assertEqual(tot["rejected_gate_breach_count"], 1)
        self.assertEqual(tot["rejected_nonconvergence_count"], 0)
        self.assertAlmostEqual(tot["accepted_solver_wall_sec"], 2849.0, places=3)
        self.assertAlmostEqual(tot["rejected_solver_wall_sec"], 436.0, places=3)
        self.assertAlmostEqual(tot["total_solver_wall_sec_incl_rejected"], 3285.0, places=3)
        self.assertEqual(len(cost["rows"]), 9)
        self.assertEqual(cost["rows"][6]["status"], drv.REJECTED_GATE_BREACH)
        self.assertAlmostEqual(cost["rows"][6]["solver_wall_sec"], 436.0, places=3)

        # log events + manifest
        log_records = [json.loads(l) for l in (out / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        seqs = [r["seq"] for r in log_records]
        self.assertEqual(seqs, list(range(1, len(seqs) + 1)))
        events = [r["event"] for r in log_records]
        for ev in ("driver_start", "coarse_donor_start", "coarse_donor_done", "cycle_attempt_start",
                   "gate_decision", "attempt_rejected", "rollback_halve", "attempt_accepted",
                   "severance_reached", "driver_stop"):
            self.assertIn(ev, events)
        manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        for fname, meta in manifest["files"].items():
            self.assertEqual(meta["sha256"], drv.sha256_upper_file(out / fname))

    # ---- 4: deterministic logging
    def test_05_deterministic_logging_two_fresh_replay_runs_identical(self) -> None:
        out1 = self.tmp / "det1"
        out2 = self.tmp / "det2"
        self._run_replay(out1)
        self._run_replay(out2)
        for name in ("driver.log.jsonl", "full_history.json", "full_history.csv",
                     "cost_accounting.json", "run_summary.json", "config_snapshot.json"):
            self.assertEqual((out1 / name).read_bytes(), (out2 / name).read_bytes(), msg=name)

    # ---- 5: max 3 halvings -> preserve all attempts -> physical snap event stop
    def test_06_rollback_max_three_halvings_preserves_rejected_and_stops(self) -> None:
        cfg = drv.load_case_config(case_id="case2")
        clock = drv.DeterministicClock()
        breach = {"metrics": {"rf2_hold_end_jump_pct": -8.0, "e_el_hold_end_jump_pct": -8.0,
                              "e_fr_hold_end_jump_pct": 20.0, "rf2_end_kN": 0.55},
                  "solver_wall_sec": 10.0}
        backend = drv.MockSolverBackend(cfg, [breach, breach, breach, breach], clock=clock)
        out = self.tmp / "maxhalve"
        driver = drv.AutonomousDriver(cfg, out, backend, clock=clock, mode="dry-run")
        summary = driver.run(resume=False)
        self.assertEqual(summary["status"], drv.STATUS_STOPPED_PHYSICAL_SNAP_EVENT)
        self.assertIn("MAX_HALVINGS_3", summary["termination_reason"])
        self.assertEqual(summary["accepted_cycles"], 0)
        self.assertEqual(summary["rejected_attempts_count"], 4)
        cyc_rows = [r for r in driver.history if r["kind"] == "CYCLE_ATTEMPT"]
        self.assertEqual(len(cyc_rows), 4)
        self.assertEqual([r["halving_level"] for r in cyc_rows], [0, 1, 2, 3])
        self.assertEqual([r["attempt_index"] for r in cyc_rows], [1, 2, 3, 4])
        expected_adv = [0.0003, 0.00015, 0.000075, 0.0000375]
        for r, adv in zip(cyc_rows, expected_adv):
            self.assertAlmostEqual(r["advance_mm"], adv, places=12)
            self.assertAlmostEqual(r["target_u2_mm"], 0.005501 + adv, places=9)
            self.assertEqual(r["parent_donor_attempt_id"], "coarse_donor")
            self.assertFalse(r["accepted"])
            self.assertEqual(r["status"], drv.REJECTED_GATE_BREACH)
            self.assertFalse(r["severance_reached"])
        self.assertEqual(cyc_rows[0]["retry_of_attempt_id"], None)
        for prev, cur in zip(cyc_rows, cyc_rows[1:]):
            self.assertEqual(cur["retry_of_attempt_id"], prev["attempt_id"])
        # rejected evidence directories preserved
        for r in cyc_rows:
            d = out / "attempts" / r["attempt_id"]
            self.assertTrue((d / "mock_evidence.json").is_file(), msg=str(d))
        cost = json.loads((out / "cost_accounting.json").read_text(encoding="utf-8"))
        self.assertEqual(cost["totals"]["rejected_attempts_count"], 4)
        self.assertAlmostEqual(cost["totals"]["rejected_solver_wall_sec"], 40.0, places=3)
        self.assertAlmostEqual(cost["totals"]["accepted_solver_wall_sec"], 0.0, places=3)
        # no accepted cycle row beyond coarse donor
        self.assertEqual(sum(1 for r in driver.history if r["kind"] == "CYCLE_ATTEMPT" and r["accepted"]), 0)

    # ---- 6: retry accepted after halving; reset next cycle; nonconvergence path
    def test_07_rollback_retry_accept_and_advance_reset(self) -> None:
        cfg = self._cfg_with_max_cycles(2)
        clock = drv.DeterministicClock()
        script = [
            {"metrics": {"rf2_hold_end_jump_pct": -7.0, "rf2_end_kN": 0.55}, "solver_wall_sec": 12.0},
            {"metrics": {"rf2_hold_end_jump_pct": -0.2, "rf2_end_kN": 0.61, "max_d_end": 0.42,
                         "u2_end_mm": 0.005651}, "solver_wall_sec": 11.0},
            {"metrics": {"rf2_hold_end_jump_pct": -0.3, "rf2_end_kN": 0.62, "max_d_end": 0.5,
                         "u2_end_mm": 0.005951}, "solver_wall_sec": 13.0},
        ]
        backend = drv.MockSolverBackend(cfg, script, clock=clock)
        out = self.tmp / "retry_accept"
        driver = drv.AutonomousDriver(cfg, out, backend, clock=clock, mode="dry-run")
        summary = driver.run(resume=False)
        self.assertEqual(summary["status"], drv.STATUS_STOPPED_MAX_CYCLES)
        self.assertEqual(summary["accepted_cycles"], 2)
        self.assertEqual(summary["rejected_attempts_count"], 1)
        rows = [r for r in driver.history if r["kind"] == "CYCLE_ATTEMPT"]
        self.assertEqual(len(rows), 3)
        self.assertEqual([r["status"] for r in rows], [drv.REJECTED_GATE_BREACH, drv.ACCEPTED_STATUS, drv.ACCEPTED_STATUS])
        self.assertEqual([r["cycle"] for r in rows], [1, 1, 2])
        self.assertEqual([r["attempt_index"] for r in rows], [1, 2, 1])
        self.assertEqual([r["halving_level"] for r in rows], [0, 1, 0])
        self.assertAlmostEqual(rows[1]["advance_mm"], 0.00015, places=12)
        self.assertAlmostEqual(rows[1]["target_u2_mm"], 0.005501 + 0.00015, places=9)
        self.assertEqual(rows[1]["retry_of_attempt_id"], rows[0]["attempt_id"])
        self.assertAlmostEqual(rows[2]["advance_mm"], 0.0003, places=12)
        self.assertAlmostEqual(rows[2]["target_u2_mm"], rows[1]["u2_end_mm"] + 0.0003, places=9)
        self.assertEqual(rows[2]["parent_donor_attempt_id"], rows[1]["attempt_id"])
        self.assertNotEqual(rows[2]["attempt_id"], rows[0]["attempt_id"])
        # history on disk includes rejected row + accepted rows
        hist = json.loads((out / "full_history.json").read_text(encoding="utf-8"))
        self.assertEqual(len(hist["rows"]), 4)  # coarse + 3 attempts
        cost = json.loads((out / "cost_accounting.json").read_text(encoding="utf-8"))
        self.assertEqual(cost["totals"]["accepted_cycle_attempts_count"], 2)
        self.assertEqual(cost["totals"]["rejected_attempts_count"], 1)
        self.assertAlmostEqual(cost["totals"]["accepted_solver_wall_sec"], 24.0, places=3)
        self.assertAlmostEqual(cost["totals"]["rejected_solver_wall_sec"], 12.0, places=3)

    def test_08_nonconvergence_follows_rollback_path(self) -> None:
        cfg = self._cfg_with_max_cycles(1)
        cfg = json.loads(json.dumps(cfg))
        cfg["cycle"]["u2_advance_mm"] = 0.0003
        clock = drv.DeterministicClock()
        script = [
            {"metrics": {"solver_status": "SOLVER_FAILED", "exit_status": 1,
                         "sta_completed_successfully": False, "missing_outputs": True},
             "solver_wall_sec": 7.0},
            {"metrics": {"rf2_hold_end_jump_pct": -0.15, "rf2_end_kN": 0.60, "u2_end_mm": 0.005651},
             "solver_wall_sec": 9.0},
        ]
        backend = drv.MockSolverBackend(cfg, script, clock=clock)
        out = self.tmp / "nonconv"
        driver = drv.AutonomousDriver(cfg, out, backend, clock=clock, mode="dry-run")
        summary = driver.run(resume=False)
        self.assertEqual(summary["status"], drv.STATUS_STOPPED_MAX_CYCLES)
        rows = [r for r in driver.history if r["kind"] == "CYCLE_ATTEMPT"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["status"], drv.REJECTED_NONCONVERGENCE)
        self.assertIn("NON_CONVERGENCE_OR_INCOMPLETE_SOLVE", rows[0]["rejection_reason"])
        self.assertEqual(rows[1]["status"], drv.ACCEPTED_STATUS)
        self.assertEqual(rows[1]["halving_level"], 1)
        self.assertAlmostEqual(rows[1]["advance_mm"], 0.00015, places=12)
        cost = json.loads((out / "cost_accounting.json").read_text(encoding="utf-8"))
        self.assertEqual(cost["totals"]["rejected_nonconvergence_count"], 1)
        self.assertEqual(cost["totals"]["rejected_gate_breach_count"], 0)

    # ---- 7: checkpoint / resume
    def test_09_checkpoint_resume_interrupted_attempt_and_terminal_noop(self) -> None:
        out = self.tmp / "resume"
        cfg = drv.load_case_config(case_id="case2")
        clock = drv.DeterministicClock()
        # run 1: accept cycle 1, then simulate crash mid-cycle-2 attempt before any result
        script1 = [
            {"metrics": {"rf2_hold_end_jump_pct": -0.2, "rf2_end_kN": 0.4720104}},
            {"raise": "SIMULATED_JOB_KILL_INSIDE_SOLVE"},
        ]
        backend1 = drv.MockSolverBackend(cfg, script1, clock=clock)
        driver1 = drv.AutonomousDriver(cfg, out, backend1, clock=clock, mode="dry-run")
        with self.assertRaises(RuntimeError) as ctx:
            driver1.run(resume=False)
        self.assertIn("SIMULATED_JOB_KILL", str(ctx.exception))
        cp = json.loads((out / "checkpoint.json").read_text(encoding="utf-8"))
        self.assertEqual(cp["accepted_cycles"], 1)
        self.assertEqual(cp["current_cycle"], 2)
        self.assertIsNotNone(cp["in_progress"])
        self.assertEqual(cp["in_progress"]["attempt_id"], "cycle02_att01_h0")
        self.assertTrue((out / "attempts/cycle02_att01_h0/interrupted_partial.json").is_file())
        hist_before = json.loads((out / "full_history.json").read_text(encoding="utf-8"))
        self.assertEqual(len(hist_before["rows"]), 2)  # coarse + cycle1 accepted

        # run 2: resume with fresh clock/backend; continue cycle 2 (accepted) & cycle 3 (severance)
        clock2 = drv.DeterministicClock(start_utc="2026-12-19T00:00:00Z")
        script2 = [
            {"metrics": {"rf2_hold_end_jump_pct": -0.2, "rf2_end_kN": 0.2360052}},
            {"metrics": {"rf2_hold_end_jump_pct": -0.1, "rf2_end_kN": 0.02360052}},
        ]
        backend2 = drv.MockSolverBackend(cfg, script2, clock=clock2)
        driver2 = drv.AutonomousDriver(cfg, out, backend2, clock=clock2, mode="dry-run")
        summary = driver2.run(resume=True)
        self.assertEqual(summary["status"], drv.STATUS_COMPLETED_SEVERANCE)
        self.assertEqual(summary["accepted_cycles"], 3)
        self.assertEqual(summary["interrupted_attempts_count"], 1)
        kinds = [(r["kind"], r["cycle"], r["attempt_index"], r["status"], r["attempt_id"]) for r in driver2.history]
        self.assertEqual(kinds[0][0], "COARSE_DONOR")
        self.assertEqual(kinds[1][3], drv.ACCEPTED_STATUS)
        self.assertEqual(kinds[1][1], 1)
        intr = driver2.history[2]
        self.assertEqual(intr["status"], drv.INTERRUPTED_STATUS)
        self.assertIsNone(intr["accepted"])
        self.assertTrue(intr["interrupted"])
        self.assertEqual(intr["attempt_id"], "cycle02_att01_h0")
        rerun = driver2.history[3]
        self.assertEqual(rerun["status"], drv.ACCEPTED_STATUS)
        self.assertEqual(rerun["cycle"], 2)
        self.assertEqual(rerun["attempt_index"], 1)
        self.assertEqual(rerun["attempt_id"], "cycle02_att01_h0_r1")
        self.assertEqual(rerun["resume_epoch"], 1)
        self.assertTrue(rerun["interrupted"] is False)
        self.assertEqual(driver2.history[4]["cycle"], 3)
        self.assertEqual(driver2.history[4]["attempt_id"], "cycle03_att01_h0_r1")
        self.assertTrue(driver2.history[4]["severance_reached"])
        # both partial-interrupted and rerun evidence dirs preserved
        self.assertTrue((out / "attempts/cycle02_att01_h0/interrupted_partial.json").is_file())
        self.assertTrue((out / "attempts/cycle02_att01_h0_r1/mock_evidence.json").is_file())
        log_lines = [json.loads(l) for l in (out / "driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        events = [r["event"] for r in log_lines]
        self.assertIn("driver_resumed", events)
        self.assertIn("resume_interrupted_attempt", events)
        self.assertIn("resume_rerun_same_attempt_spec", events)
        self.assertEqual([r["seq"] for r in log_lines], list(range(1, len(log_lines) + 1)))

        # run 3: resume on terminal state is a no-op (no duplicated rows/output changes)
        n_rows = len(driver2.history)
        clock3 = drv.DeterministicClock(start_utc="2026-12-20T00:00:00Z")
        backend3 = drv.MockSolverBackend(cfg, [], clock=clock3)
        driver3 = drv.AutonomousDriver(cfg, out, backend3, clock=clock3, mode="dry-run")
        summary3 = driver3.run(resume=True)
        self.assertEqual(summary3["status"], drv.STATUS_COMPLETED_SEVERANCE)
        hist_after = json.loads((out / "full_history.json").read_text(encoding="utf-8"))
        self.assertEqual(len(hist_after["rows"]), n_rows)

    def test_10_resume_rejects_changed_config_fail_closed(self) -> None:
        out = self.tmp / "resume_badcfg"
        cfg = drv.load_case_config(case_id="case2")
        clock = drv.DeterministicClock()
        backend = drv.MockSolverBackend(cfg, [{"raise": "CRASH"}], clock=clock)
        driver = drv.AutonomousDriver(cfg, out, backend, clock=clock, mode="dry-run")
        with self.assertRaises(RuntimeError):
            driver.run(resume=False)
        cfg_mod = json.loads(json.dumps({k: v for k, v in cfg.items() if not k.startswith("_")}))
        cfg_mod["cycle"]["u2_advance_mm"] = 0.00031
        backend2 = drv.MockSolverBackend(cfg_mod, [], clock=clock)
        driver2 = drv.AutonomousDriver(cfg_mod, out, backend2, clock=clock, mode="dry-run")
        with self.assertRaises(ValueError):
            driver2.run(resume=True)
        # existing checkpoint/outputs were not overwritten
        self.assertTrue((out / "checkpoint.json").is_file())

    # ---- 8: dry-run CLI + artifacts
    def test_11_dry_run_cli_artifacts_and_determinism(self) -> None:
        d1 = self.tmp / "dry1"
        d2 = self.tmp / "dry2"
        rc1 = drv.main(["run", "--mode", "dry-run", "--case", "case2", "--run-dir", str(d1)])
        rc2 = drv.main(["run", "--mode", "dry-run", "--case", "case2", "--run-dir", str(d2)])
        self.assertEqual(rc1, 0)
        self.assertEqual(rc2, 0)
        for name in ("config_snapshot.json", "checkpoint.json", "driver.log.jsonl",
                     "full_history.json", "full_history.csv", "cost_accounting.json",
                     "run_summary.json", "manifest.json"):
            self.assertTrue((d1 / name).is_file(), msg=name)
        summary = json.loads((d1 / "run_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["schema"], drv.SUMMARY_SCHEMA)
        self.assertEqual(summary["status"], drv.STATUS_COMPLETED_SEVERANCE)
        self.assertEqual(summary["mode"], "dry-run")
        self.assertEqual(summary["accepted_cycles"], 3)
        self.assertTrue(summary["severance_achieved"])
        self.assertAlmostEqual(summary["peak_rf2_kN"], 0.590013, places=6)
        self.assertAlmostEqual(summary["final_rf2_kN"], 0.02360052, places=8)
        self.assertAlmostEqual(summary["final_rf2_pct_of_peak"], 4.0, places=3)
        hist = json.loads((d1 / "full_history.json").read_text(encoding="utf-8"))
        self.assertEqual(len(hist["rows"]), 4)  # synthetic coarse donor + 3 dry-run cycles
        self.assertFalse(hist["rows"][0]["severance_reached"])
        self.assertTrue(hist["rows"][-1]["severance_reached"])
        cost = json.loads((d1 / "cost_accounting.json").read_text(encoding="utf-8"))
        self.assertEqual(cost["totals"]["accepted_cycle_attempts_count"], 3)
        self.assertAlmostEqual(cost["totals"]["accepted_solver_wall_sec"], 6.0, places=3)
        self.assertAlmostEqual(cost["totals"]["coarse_donor_solver_wall_sec"], 5.0, places=3)
        self.assertAlmostEqual(cost["totals"]["total_solver_wall_sec_incl_rejected"], 11.0, places=3)
        for name in ("driver.log.jsonl", "full_history.json", "full_history.csv",
                     "cost_accounting.json", "run_summary.json", "config_snapshot.json"):
            self.assertEqual((d1 / name).read_bytes(), (d2 / name).read_bytes(), msg=name)
        manifest = json.loads((d1 / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["status"], drv.STATUS_COMPLETED_SEVERANCE)
        for fname, meta in manifest["files"].items():
            self.assertEqual(meta["sha256"], drv.sha256_upper_file(d1 / fname))

    # ---- 9: replay CLI
    def test_12_replay_cli_case2(self) -> None:
        out = self.tmp / "replay_cli"
        rc = drv.main(["run", "--mode", "replay", "--case", "case2", "--run-dir", str(out),
                       "--metrics-json", str(C2_METRICS)])
        self.assertEqual(rc, 0)
        summary = json.loads((out / "run_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["status"], drv.STATUS_COMPLETED_SEVERANCE)
        self.assertEqual(summary["accepted_cycles"], 7)
        self.assertEqual(summary["rejected_attempts_count"], 1)

    # ---- 10: PBS template (offline artifact, never submits)
    def test_13_emit_pbs_template_offline_only(self) -> None:
        out = self.tmp / "submit_AUTOC2_TEST.pbs"
        rc = drv.main(["emit-pbs-template", "--case", "case2", "--run-dir", "/scratchtemp/pr21vyci/runs/autodrv_c2",
                       "--job-name", "AUTOC2_TEST", "--walltime", "12:00:00",
                       "--bundle-root", "/scratchtemp/pr21vyci/runs/autodrv_c2/bundle",
                       "--out", str(out)])
        self.assertEqual(rc, 0)
        txt = out.read_text(encoding="utf-8")
        for needle in (
            "#PBS -N AUTOC2_TEST", "#PBS -l select=1:ncpus=1:mem=16gb", "walltime=12:00:00",
            "#PBS -q entryq", "#PBS -m abe", "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
            "job_notifications.sh", "notification_install_terminal_trap", "notify_start",
            "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023", "module load python/gcc/11.4.0/3.11.7",
            "BUNDLE_ROOT=\"/scratchtemp/pr21vyci/runs/autodrv_c2/bundle\"",
            "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py",
            "autonomous_driver_configs/case2.json",
            "--mode real", "--repo-root \"${BUNDLE_ROOT}\"", "--resume", "AUTOC2_TEST_FINISHED",
        ):
            self.assertIn(needle, txt)
        self.assertNotIn("qsub ", txt.split("# Generated OFFLINE", 1)[1])
        # default bundle root falls back to RUN_DIR/bundle
        txt_default = drv.emit_pbs_template("case4", "/scratch/r", "J")  # type: ignore[arg-type]
        self.assertIn('BUNDLE_ROOT="/scratch/r/bundle"', txt_default)
        self.assertIn("autonomous_driver_configs/case4.json", txt_default)

    # ---- 11: Case 3 real-mode fail-closed + postprocess failure classification/rollback
    def test_14_case3_real_mode_blocked_and_postprocess_rollback(self) -> None:
        cfg3 = drv.load_case_config(case_id="case3")
        clock = drv.DeterministicClock()
        backend3 = drv.MockSolverBackend(cfg3, [], clock=clock)
        with self.assertRaises(ValueError) as ctx:
            drv.AutonomousDriver(cfg3, self.tmp / "c3_real_block", backend3, clock=clock, mode="real")
        self.assertIn("REAL_EXECUTION_BLOCKED:case3", str(ctx.exception))
        # non-real modes remain usable for config/test tooling
        cfg3_dry = json.loads(json.dumps({k: v for k, v in cfg3.items() if not k.startswith("_")}))
        cfg3_dry["cycle"]["max_cycles"] = 1
        b3dry = drv.MockSolverBackend(cfg3_dry, [{"metrics": {"rf2_hold_end_jump_pct": -0.2}}], clock=clock)
        d3dry = drv.AutonomousDriver(cfg3_dry, self.tmp / "c3_dry", b3dry, clock=clock, mode="dry-run")
        self.assertEqual(d3dry.run(resume=False)["status"], drv.STATUS_STOPPED_MAX_CYCLES)

        # post-processing failure -> REJECTED_POSTPROCESS_FAILED -> same rollback path -> retry accepted
        cfg = self._cfg_with_max_cycles(1)
        script = [
            {"metrics": {"solver_status": "POSTPROCESS_FAILED", "failure_phase": "MEASUREMENT",
                         "failure_reason": "MEASUREMENT_FAILED:test", "missing_outputs": True,
                         "exit_status": 0, "sta_completed_successfully": True},
             "solver_wall_sec": 3.0},
            {"metrics": {"rf2_hold_end_jump_pct": -0.15, "rf2_end_kN": 0.600,
                         "u2_end_mm": 0.005651}, "solver_wall_sec": 9.0},
        ]
        backend = drv.MockSolverBackend(cfg, script, clock=clock)
        out = self.tmp / "postprocess"
        driver = drv.AutonomousDriver(cfg, out, backend, clock=clock, mode="dry-run")
        summary = driver.run(resume=False)
        self.assertEqual(summary["status"], drv.STATUS_STOPPED_MAX_CYCLES)
        rows = [r for r in driver.history if r["kind"] == "CYCLE_ATTEMPT"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["status"], drv.REJECTED_POSTPROCESS_FAILED)
        self.assertEqual(rows[0]["failure_phase"], "MEASUREMENT")
        self.assertIn("POSTPROCESS_FAILURE:MEASUREMENT:MEASUREMENT_FAILED:test", rows[0]["rejection_reason"])
        self.assertFalse(rows[0]["accepted"])
        self.assertEqual(rows[1]["status"], drv.ACCEPTED_STATUS)
        self.assertEqual(rows[1]["halving_level"], 1)
        self.assertAlmostEqual(rows[1]["advance_mm"], 0.00015, places=12)
        self.assertEqual(rows[1]["retry_of_attempt_id"], rows[0]["attempt_id"])
        cost = json.loads((out / "cost_accounting.json").read_text(encoding="utf-8"))
        self.assertEqual(cost["totals"]["rejected_postprocess_failed_count"], 1)
        self.assertEqual(cost["totals"]["rejected_nonconvergence_count"], 0)
        self.assertEqual(cost["totals"]["rejected_gate_breach_count"], 0)
        self.assertEqual(cost["totals"]["rejected_attempts_count"], 1)
        self.assertAlmostEqual(cost["totals"]["rejected_solver_wall_sec"], 3.0, places=3)


if __name__ == "__main__":
    unittest.main()
