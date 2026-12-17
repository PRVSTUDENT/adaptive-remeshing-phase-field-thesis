#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verification tests for HND-008 deliverables:
  1. Isolated transfer driver V2 on authentic 1429465 snapshot -> FIX-13 refined receiver
  2. Hold-equilibrated Case 1 V6 / Case 2 V3 / Case 4 V3 DC + offline SOLVE packages
  3. Isolated 3-file Stage-1 DC controller candidate (0 live edits)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
BASE = REPO_ROOT / "results/validation/adaptive_increment_controller_v1"
CAND_DIR = BASE / "controller_hold_eq_stage1_candidate"


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestHoldEqAndIsolatedTransferDriverV2(unittest.TestCase):
    def test_01_live_controller_and_transfer_files_untouched(self) -> None:
        summary = json.loads((CAND_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["live_controller_modified"])
        self.assertEqual(summary["new_pbs_submitted"], 0)
        for _name, info in summary["candidate_files"].items():
            live_p = REPO_ROOT / info["live_relpath"]
            cand_p = REPO_ROOT / info["candidate_relpath"]
            self.assertEqual(_sha256_upper(live_p), info["live_before_sha256"])
            self.assertEqual(_sha256_upper(cand_p), info["candidate_after_sha256"])

        self.assertEqual(
            _sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"),
            "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120",
        )
        self.assertEqual(
            _sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py"),
            "18491F569BEC8DCB488816622FBB6886666533548DE06A2A4A957C2F6F414DC1",
        )
        self.assertEqual(
            _sha256_upper(REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py"),
            "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1",
        )

    def test_02_candidate_validates_all3_stage1_dc_and_blocks_stage2(self) -> None:
        summary = json.loads((CAND_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        trust_cand = _load_module("trust_hold_eq_cand", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
        sys.modules["exp_v5_g0_patch_trust_root"] = trust_cand
        gate_cand = _load_module("gate_hold_eq_cand", REPO_ROOT / "scripts/hpc/mode1_execution_gate.py")
        gate_cand.g0exp5 = trust_cand
        pre_cand = _load_module("preflight_hold_eq_cand", CAND_DIR / "preflight_package49_authorization.py")

        self.assertEqual(len(summary["dc_then_solve_chain_plan"]), 3)
        for chain in summary["dc_then_solve_chain_plan"]:
            dc = chain["stage1_dc"]
            solve = chain["offline_stage2_solve"]

            # Candidate trust root + gate + preflight MUST accept Stage-1 DC
            dc_man = REPO_ROOT / dc["manifest_rel"]
            self.assertEqual(_sha256_upper(dc_man), dc["manifest_sha256"])
            _batch, key, _ = gate_cand.validate_manifest(dc_man, root=REPO_ROOT)
            self.assertEqual(key.upper(), dc["manifest_sha256"])
            res = trust_cand.verify_pre_reservation_readonly(dc_man, dc["job_id"], REPO_ROOT)
            self.assertTrue(res["ok"])
            self.assertIn(dc["contract_id"], pre_cand.G0_EXP5_PREFLIGHT_PROFILES)

            # Offline Stage-2 SOLVE MUST remain unregistered until DC pass + review
            self.assertNotIn(solve["contract_id"], trust_cand.G0_PROFILES)
            self.assertNotIn(solve["contract_id"], pre_cand.G0_EXP5_PREFLIGHT_PROFILES)
            solve_man = REPO_ROOT / solve["manifest_rel"]
            self.assertEqual(_sha256_upper(solve_man), solve["manifest_sha256"])
            with self.assertRaises(Exception):
                gate_cand.validate_manifest(solve_man, root=REPO_ROOT)

    def test_03_hold_eq_decks_amplitude_freq1_and_step1_only(self) -> None:
        summary = json.loads((CAND_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        expected_targets = {
            "P0_CASE1_V6_HOLD": ("RAMP_HOLD_C1_V6", "0.008600", "0.002, 1.0, 1.0e-11, 0.002"),
            "P1_CASE2_V3_HOLD": ("RAMP_HOLD_C2_V3", "0.006950", "0.002, 1.0, 1.0e-11, 0.002"),
            "P2_CASE4_V3_HOLD": ("RAMP_HOLD_C4_V3", "0.006520", "0.001, 1.0, 1.0e-11, 0.001"),
        }
        for chain in summary["dc_then_solve_chain_plan"]:
            key = chain["key"]
            amp, u2_str, static_line = expected_targets[key]
            dc_dir = (REPO_ROOT / chain["stage1_dc"]["manifest_rel"]).parent
            solve_dir = (REPO_ROOT / chain["offline_stage2_solve"]["manifest_rel"]).parent
            dc_inp = dc_dir / chain["stage1_dc"]["deck_filename"]
            solve_inp = solve_dir / chain["offline_stage2_solve"]["deck_filename"]
            self.assertEqual(_sha256_upper(dc_inp), _sha256_upper(solve_inp))
            txt = dc_inp.read_text(encoding="utf-8")
            self.assertEqual(txt.count("*STEP,"), 1, f"{key} must be Step-1 only")
            self.assertIn(f"*AMPLITUDE, NAME={amp}\n", txt)
            self.assertIn(", 0.90, 1.0, 1.0, 1.0\n", txt)
            self.assertIn(f"N_RP, 2, 2, {u2_str}\n", txt)
            self.assertIn(static_line + "\n", txt)
            self.assertIn("*NODE PRINT, FREQ=1, NSET=N_PHYS\nU1, U2, U3\n", txt)
            self.assertIn("*CONTROLS, PARAMETERS=LINE SEARCH\n4\n", txt)

    def test_04_real_1429465_snapshot_transfer_report_invariants(self) -> None:
        rep_path = BASE / "REAL_1429465_SNAPSHOT_FIX13_TRANSFER_REPORT_20261217.json"
        self.assertTrue(rep_path.is_file())
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        self.assertEqual(rep["live_code_edits"], 0)
        self.assertEqual(rep["donor_metadata"]["source_job_id"], "1429465.mmaster02")
        self.assertEqual(rep["fix13_receiver_mesh"]["continuum_certification_status"], "CERTIFIED")
        self.assertEqual(rep["fix13_receiver_mesh"]["certified_area_fraction"], 1.0)
        self.assertEqual(rep["transfer_diagnostics"]["cross_flank_violations"], 0)

        var_a_s = rep["variant_reequilibration_comparison"]["A_legacy_gap_tg06_buggy"]["single_pass_fixed_h_reeq"]
        var_b_s = rep["variant_reequilibration_comparison"]["B_gap_tg06_fixed_only"]["single_pass_fixed_h_reeq"]
        var_c_s = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["single_pass_fixed_h_reeq"]
        var_c_f = rep["variant_reequilibration_comparison"]["C_gap_tg06_fixed_plus_posm_lift"]["full_staggered_coupled_reeq"]

        # Legacy & unlifted have real pre-reeq POS_M violations; full candidate eliminates 100%
        self.assertGreater(var_a_s["pre_reeq_posm_violation_count"], var_b_s["pre_reeq_posm_violation_count"])
        self.assertEqual(var_b_s["pre_reeq_posm_violation_count"], rep["h_lift_magnitude_distribution"]["lifted_gp_count"])
        self.assertEqual(var_c_s["pre_reeq_posm_violation_count"], 0)
        self.assertEqual(var_c_s["pre_reeq_posm_violation_max"], 0.0)

        # Single-pass fixed-H re-equilibration converges and passes matched-load gates (<= 5%, 0 healing)
        self.assertTrue(var_c_s["converged"])
        self.assertTrue(var_c_s["admissible"])
        self.assertEqual(var_c_s["d_healing_violations_gt_1e7"], 0)
        self.assertEqual(var_c_s["h_healing_violations_gt_1e7"], 0)
        self.assertLessEqual(abs(var_c_s["force_change_pct_vs_donor"]), 5.0)
        self.assertLessEqual(abs(var_c_s["elastic_energy_change_pct_vs_donor"]), 5.0)
        self.assertLessEqual(var_c_s["mech_free_res_kN"], 1e-7)
        self.assertLessEqual(var_c_s["phase_kkt_res_kNmm"], 1e-6)

        # Full coupled staggered re-equilibration enforces post-solve H >= POS_M and 0 healing,
        # while documenting supercritical crack-tip propagation at u2=0.0088500 mm on refined mesh
        self.assertLessEqual(var_c_f["post_reeq_posm_violation_max"], 1e-11)
        self.assertEqual(var_c_f["d_healing_violations_gt_1e7"], 0)
        self.assertEqual(var_c_f["h_healing_violations_gt_1e7"], 0)
        self.assertLessEqual(var_c_f["mech_free_res_kN"], 1e-7)


if __name__ == "__main__":
    unittest.main()
