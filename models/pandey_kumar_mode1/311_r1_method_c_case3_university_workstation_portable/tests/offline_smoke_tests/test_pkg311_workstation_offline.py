# -*- coding: utf-8 -*-
"""
Self-contained offline smoke tests bundled inside Package 311 R1.
Runnable on BOTH Windows build host and Debian Linux 13.8 workstation imfd024:
    /usr/bin/python3 -m unittest discover -s tests/offline_smoke_tests -v
Zero Abaqus runs, zero HPC SSH, zero rclone network calls.
"""

import os
import sys
import tempfile
import unittest

PKG_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC_DIR = os.path.join(PKG_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import execution_provenance as ep
import execution_controller as ec
import scientific_audit as sa
import solver_watchdog as sw


class Package311R1WorkstationOfflineTests(unittest.TestCase):
    def test_01_package_integrity_and_protected_uel_hash(self):
        chk = ep.verify_package_integrity(PKG_DIR, expected_uel_sha256=ep.EXPECTED_UEL_SHA256)
        self.assertTrue(chk["verified"], msg=str(chk["reasons"]))
        self.assertEqual(chk["uel_sha256"], ep.EXPECTED_UEL_SHA256)

    def test_02_frozen_strict_deck_and_semantic_equivalence_P311_DECK_01(self):
        sem = ep.verify_semantic_deck_equivalence(PKG_DIR)
        self.assertTrue(sem["semantic_equivalence_pass"], msg=str(sem["reasons"]))
        self.assertTrue(sem["frozen_strict_deck_validator"]["strict_deck_valid"])
        self.assertEqual(sem["equations_count"], 16)

    def test_03_authorization_requires_bound_review_and_fails_closed(self):
        self.assertFalse(ep.verify_authorized_execution(PKG_DIR)["authorized"])
        cand_p = os.path.join(PKG_DIR, "configuration", "authorization_candidate.json")
        self.assertFalse(ep.verify_authorized_execution(PKG_DIR, auth_file=cand_p)["authorized"])

    def test_04_frozen_dependencies_and_n1_evaluator(self):
        sn, _ = sa._load_frozen_stage_n()
        res = sn.evaluate_n1_donor_eligibility(
            completed_successfully=True,
            all_increments_pass_strict_gates=True,
            chron_u2_step2=[0.052, 0.055, 0.0575],
            raw_term_min_d=-1.0e-9,
            raw_term_max_d=0.999,
        )
        self.assertTrue(res["n1_coupled_pass"])
        self.assertFalse(res["n2_authorized_exact_raw"])

    def test_05_license_probe_fails_closed_without_affirmative_entitlement(self):
        r = ep.probe_workstation_license_readonly("/nonexistent/abq", _test_probe_runner=lambda _e: (1, ""))
        self.assertFalse(r["preflight_readonly_pass"])
        r_empty = ep.probe_workstation_license_readonly("/app/bin/abq2025", _test_probe_runner=lambda _e: (0, "unknown output"))
        self.assertFalse(r_empty["preflight_readonly_pass"])

    def test_06_workstation_ledger_blocks_duplicate_across_copies(self):
        with tempfile.TemporaryDirectory() as td:
            ldg = os.path.join(td, "ws_ledger.json")
            ep.prepare_immutable_attempt_dir(os.path.join(td, "att1"), ldg, "dc1", "N1_DC", "RES-DC-01", {})
            with self.assertRaises(RuntimeError):
                ep.prepare_immutable_attempt_dir(os.path.join(td, "att2"), ldg, "dc2", "N1_DC", "RES-DC-02", {})

    def test_07_offline_preflight_isolated_writes_no_repo_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["MC3_WORKSTATION_STATE_DIR"] = td
            res_dir = os.path.join(PKG_DIR, "results")
            pre = os.path.isdir(res_dir)
            out_p = os.path.join(res_dir, "P311_R1_WORKSTATION_PREFLIGHT.json")
            out_pre = os.path.isfile(out_p)
            try:
                res = ec.run_preflight_cmd(PKG_DIR, scratch_root=td, state_dir=td, offline_only=True)
                self.assertEqual(res["execution_counts"]["abaqus_datachecks_launched"], 0)
                self.assertTrue(res["package_integrity"]["verified"])
                self.assertTrue(res["semantic_deck_equivalence_P311_DECK_01"]["semantic_equivalence_pass"])
            finally:
                os.environ.pop("MC3_WORKSTATION_STATE_DIR", None)
                if not out_pre and os.path.isfile(out_p):
                    os.unlink(out_p)
                if not pre and os.path.isdir(res_dir) and not os.listdir(res_dir):
                    os.rmdir(res_dir)


if __name__ == "__main__":
    unittest.main(verbosity=2)
