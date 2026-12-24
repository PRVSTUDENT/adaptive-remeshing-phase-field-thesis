#!/usr/bin/env python3
"""Unit tests for opt-in post-severance RF tail extension via checkpoint resume."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CFG_DIR = HERE / "autonomous_driver_configs"
sys.path.insert(0, str(HERE))
import autonomous_driver_v1 as core  # noqa: E402


class _FakeTailBackend:
    def __init__(self, rf2_seq):
        self.rf2_seq = list(rf2_seq)
        self.requests = []
        self._i = 0

    def run_coarse_donor(self, cfg, run_dir):
        raise AssertionError("coarse donor should not run during checkpoint resume")

    def run_cycle_attempt(self, cfg, run_dir, request):
        self.requests.append(copy.deepcopy(request))
        rf2 = float(self.rf2_seq[self._i])
        self._i += 1
        d_state = request["donor_state"]
        u2_end = float(request["target_u2_mm"])
        att_id = request["attempt_id"]
        att_dir = Path(run_dir) / "attempts" / att_id
        att_dir.mkdir(parents=True, exist_ok=True)
        inp_rel = f"attempts/{att_id}/{att_id.upper()}.inp"
        (Path(run_dir) / inp_rel).write_text("*HEADING\n", encoding="utf-8")
        new_state = {
            "attempt_id": att_id,
            "label": att_id.upper(),
            "u2_mm": u2_end,
            "rf2_kN": rf2,
            "e_elastic_kNmm": 1.0e-5,
            "e_fracture_kNmm": 2.0e-3,
            "elems": int(d_state["elems"]),
            "n_nodes": int(d_state["n_nodes"]),
            "q4": int(d_state["q4"]),
            "t3": int(d_state["t3"]),
            "max_d": 1.0,
            "tip_x_mm": 1.0,
            "tip_y_mm": 0.5,
            "hanging_ties": 0,
            "ev_rel": f"attempts/{att_id}",
            "inp_rel": inp_rel,
            "state_loader": {
                "kind": "terminal", "attempt_id": att_id,
                "ev_rel": f"attempts/{att_id}", "inp_rel": inp_rel,
                "step": 2, "inc": 100, "source_job_id": att_id.upper(),
            },
        }
        metrics = {
            "solver_status": "SOLVED",
            "exit_status": 0,
            "sta_completed_successfully": True,
            "label": att_id.upper(),
            "u2_start_mm": float(d_state["u2_mm"]),
            "u2_end_mm": u2_end,
            "target_u2_mm": u2_end,
            "max_d_before": 1.0,
            "max_d_after_hold": 1.0,
            "max_d_end": 1.0,
            "rf2_transfer_inc1_jump_pct": -0.2,
            "rf2_hold_end_jump_pct": -1.0,
            "e_el_hold_end_jump_pct": -1.0,
            "e_fr_hold_end_jump_pct": 0.5,
            "d_healing_count": 0,
            "h_healing_count": 0,
            "rf2_hold_end_kN": rf2 * 1.1,
            "rf2_end_kN": rf2,
            "e_el_end_kNmm": 1.0e-5,
            "e_fr_end_kNmm": 2.0e-3,
            "elems": int(d_state["elems"]),
            "n_nodes": int(d_state["n_nodes"]),
            "q4": int(d_state["q4"]),
            "t3": int(d_state["t3"]),
            "hanging_ties": 0,
            "tip_x_mm": 1.0,
            "tip_y_mm": 0.5,
            "holes_detected": 0,
            "holes_untouched": None,
            "cutoff_step": 2,
            "cutoff_inc": 100,
            "source_inp": inp_rel,
        }
        return {
            "attempt_id": att_id,
            "solver_status": "SOLVED",
            "metrics": metrics,
            "state": new_state,
            "solver_wall_sec": 1.0,
            "attempt_dir_rel": f"attempts/{att_id}",
        }


def _seed_severed_run_dir(run_dir: Path, cfg: dict, peak: float = 1.0, rf2_c1: float = 0.037) -> None:
    att_id = "cycle01_att01_h0"
    ev_rel = f"attempts/{att_id}"
    inp_rel = f"{ev_rel}/AUTOC1_CYCLE01_ATT01_H0.inp"
    (run_dir / ev_rel).mkdir(parents=True, exist_ok=True)
    (run_dir / inp_rel).write_text("*HEADING\n", encoding="utf-8")
    donor = {
        "attempt_id": att_id, "label": "AUTOC1_CYCLE01_ATT01_H0",
        "u2_mm": 0.007, "rf2_kN": rf2_c1,
        "e_elastic_kNmm": 5e-5, "e_fracture_kNmm": 1.5e-3,
        "elems": 1000, "n_nodes": 1050, "q4": 900, "t3": 100,
        "max_d": 1.0, "tip_x_mm": 1.0, "tip_y_mm": 0.5, "hanging_ties": 0,
        "ev_rel": ev_rel, "inp_rel": inp_rel,
        "state_loader": {"kind": "terminal", "attempt_id": att_id, "ev_rel": ev_rel,
                         "inp_rel": inp_rel, "step": 2, "inc": 100, "source_job_id": "AUTOC1_CYCLE01_ATT01_H0"},
    }
    rows = [
        {"seq": 1, "kind": "COARSE_DONOR", "cycle": 0, "attempt_index": 0, "attempt_id": "coarse_donor",
         "status": "ACCEPTED", "accepted": True, "rf2_end_kN": peak, "peak_rf2_kN": peak,
         "rf2_pct_of_peak": 100.0, "severance_reached": False, "interrupted": False},
        {"seq": 2, "kind": "CYCLE_ATTEMPT", "cycle": 1, "attempt_index": 1, "attempt_id": att_id,
         "label": "AUTOC1_CYCLE01_ATT01_H0", "status": "ACCEPTED", "accepted": True,
         "attempt_dir_rel": ev_rel, "source_inp": inp_rel, "cutoff_step": 2, "cutoff_inc": 100,
         "u2_start_mm": 0.00695, "target_u2_mm": 0.007, "u2_end_mm": 0.007,
         "rf2_end_kN": rf2_c1, "e_el_end_kNmm": 5e-5, "e_fr_end_kNmm": 1.5e-3,
         "max_d_end": 1.0, "tip_x_mm": 1.0, "tip_y_mm": 0.5,
         "elems": 1000, "n_nodes": 1050, "q4": 900, "t3": 100, "hanging_ties": 0,
         "peak_rf2_kN": peak, "rf2_pct_of_peak": round(100.0 * rf2_c1 / peak, 4),
         "severance_reached": True, "interrupted": False},
    ]
    (run_dir / "full_history.json").write_text(
        json.dumps({"schema": "AUTONOMOUS_DRIVER_FULL_HISTORY_V1", "case_id": "case1", "rows": rows}, indent=2),
        encoding="utf-8",
    )
    cp = {
        "schema": core.CHECKPOINT_SCHEMA, "driver_version": core.DRIVER_VERSION,
        "case_id": "case1", "mode": "dry-run", "config_sha256": "OLD_SHA",
        "status": core.STATUS_COMPLETED_SEVERANCE, "phase": "terminal",
        "accepted_cycles": 1, "current_cycle": 1, "attempt_index": 1, "halving_level": 0,
        "current_advance_mm": 5e-5, "late_stage_active": True, "tail_extension_active": False,
        "rejected_streak_in_cycle": 0, "donor": donor, "base_donor": donor,
        "peak_rf2_kN": peak, "in_progress": None, "resume_epoch": 0, "log_seq": 0,
        "history_rows": 2, "history_seq": 2, "cumulative_solver_wall_sec": 10.0,
        "termination_reason": "RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK",
        "saved_at_utc": "2026-12-24T00:00:00Z",
    }
    (run_dir / "checkpoint.json").write_text(json.dumps(cp, indent=2), encoding="utf-8")
    (run_dir / "driver.log.jsonl").write_text("", encoding="utf-8")


class TestRfTailExtension(unittest.TestCase):
    def _base_cfg(self):
        return json.loads((HERE / "autonomous_driver_configs" / "case1_v16.json").read_text(encoding="utf-8"))

    def test_01_validation_rejects_looser_or_invalid_target(self):
        for bad in (0.0, -0.001, 0.05, 0.1):
            cfg = self._base_cfg()
            cfg["cycle"]["rf_tail_extension"] = {
                "enabled": True,
                "target_rf2_fraction_of_peak": bad,
            }
            with self.assertRaises(ValueError):
                core.validate_case_config(cfg)

    def test_02_validation_accepts_strict_sub_severance_target(self):
        cfg = self._base_cfg()
        cfg["cycle"]["rf_tail_extension"] = {
            "enabled": True,
            "target_rf2_fraction_of_peak": 0.0005,
            "u2_advance_mm": 0.0001,
            "step2_num_increments": 100,
            "step2_settle_frac": 0.45,
        }
        core.validate_case_config(cfg)

    def test_03_resume_from_severed_extends_until_near_zero_target(self):
        cfg = self._base_cfg()
        cfg["cycle"]["max_cycles"] = 10
        cfg["cycle"]["rollback"] = {
            "policy": "half_advance",
            "allow_config_change_on_resume": True,
            "resume_from_accepted_cycle": 1,
        }
        cfg["cycle"]["rf_tail_extension"] = {
            "enabled": True,
            "target_rf2_fraction_of_peak": 0.0005,
            "u2_advance_mm": 0.0001,
            "step2_num_increments": 96,
            "step2_settle_frac": 0.42,
        }
        with tempfile.TemporaryDirectory(prefix="autodrv_tail_ext_") as td:
            rd = Path(td)
            _seed_severed_run_dir(rd, cfg, peak=1.0, rf2_c1=0.037)
            backend = _FakeTailBackend([0.012, 0.002, 0.0004])
            drv = core.AutonomousDriver(cfg, rd, backend, mode="dry-run")
            summary = drv.run(resume=True)
            self.assertEqual(summary["status"], core.STATUS_COMPLETED_SEVERANCE)
            self.assertEqual(summary["termination_reason"], "RF2_TERMINAL_LE_TAIL_EXTENSION_TARGET")
            self.assertEqual(summary["accepted_cycles"], 4)
            self.assertAlmostEqual(summary["final_rf2_kN"], 0.0004, places=9)
            self.assertTrue(summary["rf_tail_extension_enabled"])
            self.assertTrue(summary["rf_tail_extension_active"])
            self.assertTrue(summary["canonical_severance_already_reached"])
            self.assertEqual(len(backend.requests), 3)
            self.assertAlmostEqual(backend.requests[0]["advance_mm"], 0.0001, places=12)
            self.assertEqual(backend.requests[0]["step2_num_increments"], 96)
            self.assertAlmostEqual(backend.requests[0]["step2_settle_frac"], 0.42, places=9)
            self.assertTrue((rd / "pre_resume_backups").is_dir())
            hist = json.loads((rd / "full_history.json").read_text(encoding="utf-8"))["rows"]
            for r in hist[1:]:
                self.assertTrue(r["severance_reached"])

    def test_04_disabled_tail_extension_stops_at_canonical_5pct(self):
        cfg = self._base_cfg()
        cfg["cycle"]["max_cycles"] = 10
        cfg["cycle"]["rollback"] = {
            "policy": "half_advance",
            "allow_config_change_on_resume": True,
            "resume_from_accepted_cycle": 1,
        }
        with tempfile.TemporaryDirectory(prefix="autodrv_tail_off_") as td:
            rd = Path(td)
            _seed_severed_run_dir(rd, cfg, peak=1.0, rf2_c1=0.06)
            backend = _FakeTailBackend([0.04, 0.001])
            drv = core.AutonomousDriver(cfg, rd, backend, mode="dry-run")
            summary = drv.run(resume=True)
            self.assertEqual(summary["status"], core.STATUS_COMPLETED_SEVERANCE)
            self.assertEqual(summary["termination_reason"], "RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK")
            self.assertEqual(summary["accepted_cycles"], 2)
            self.assertEqual(len(backend.requests), 1)


if __name__ == "__main__":
    unittest.main()
