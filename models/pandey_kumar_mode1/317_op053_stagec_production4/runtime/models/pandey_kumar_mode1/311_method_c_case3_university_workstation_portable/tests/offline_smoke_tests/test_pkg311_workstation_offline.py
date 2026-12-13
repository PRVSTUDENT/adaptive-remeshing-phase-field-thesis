# -*- coding: utf-8 -*-
"""
Self-contained offline smoke tests bundled inside Package 311.
Runnable on BOTH Windows build host and Debian Linux 13.8 workstation imfd024:
    /usr/bin/python3 -m unittest discover -s tests/offline_smoke_tests -v
Zero Abaqus runs, zero HPC SSH, zero rclone network calls.
"""

import json
import os
import subprocess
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
import state_extraction as se


class Package311WorkstationOfflineTests(unittest.TestCase):
    def test_01_package_integrity_and_protected_uel_hash(self):
        chk = ep.verify_package_integrity(PKG_DIR, expected_uel_sha256=ep.EXPECTED_UEL_SHA256)
        self.assertTrue(chk["verified"], msg=str(chk["reasons"]))
        self.assertEqual(chk["uel_sha256"], ep.EXPECTED_UEL_SHA256)

    def test_02_semantic_deck_equivalence_P310_PREFLIGHT_06(self):
        sem = ep.verify_semantic_deck_equivalence(PKG_DIR)
        self.assertTrue(sem["semantic_equivalence_pass"], msg=str(sem["reasons"]))
        self.assertEqual(sem["total_nodes"], 4813)
        self.assertEqual(sem["phys_elements"], 4671)
        self.assertEqual(sem["quads"], 4542)
        self.assertEqual(sem["tris"], 129)
        self.assertEqual(sem["u5_elements"], 4812)
        self.assertEqual(sem["gauss_points"], 18297)

    def test_03_candidate_authorization_fails_closed(self):
        auth = ep.verify_authorized_execution(PKG_DIR)
        self.assertFalse(auth["authorized"])
        cand_p = os.path.join(PKG_DIR, "configuration", "authorization_candidate.json")
        auth_c = ep.verify_authorized_execution(PKG_DIR, auth_file=cand_p)
        self.assertFalse(auth_c["authorized"])

    def test_04_frozen_dependencies_importable_and_n1_evaluator(self):
        sn, _ = sa._load_frozen_stage_n()
        res = sn.evaluate_n1_donor_eligibility(
            completed_successfully=True,
            all_increments_pass_strict_gates=True,
            chron_u2_step2=[0.052, 0.055, 0.0575],
            raw_term_min_d=-1.0e-9,
            raw_term_max_d=0.999,
        )
        self.assertTrue(res["n1_coupled_pass"])
        self.assertFalse(res["exact_raw_0_1_admissible"])
        self.assertFalse(res["n2_authorized_exact_raw"])

    def test_05_unique_sta_increment_parser_ignores_duplicates_and_u(self):
        with tempfile.TemporaryDirectory() as td:
            sta = os.path.join(td, "test.sta")
            with open(sta, "w", encoding="utf-8") as fh:
                fh.write("  1  1  1  0  1  2  0.050  0.050  0.050\n")
                fh.write("  1  1  1  0  1  2  0.050  0.050  0.050\n")
                fh.write("  2  1  1U 0  5  5  0.000  0.001  0.001\n")
                fh.write("  2  1  2  0  3  3  0.001  0.001  0.001\n")
            uniq = sw.parse_unique_accepted_sta_increments(sta)
            self.assertEqual(uniq, [(1, 1), (2, 1)])

    def test_06_datacheck_and_ledger_fail_closed_gates(self):
        with tempfile.TemporaryDirectory() as td:
            ldg = os.path.join(td, "ledger.json")
            att = os.path.join(td, "dc_att")
            ep.prepare_immutable_attempt_dir(
                att, ldg, "dc1", "N1_DC", "RES-N1-DC-001", {"job": "DC"}
            )
            with self.assertRaises(RuntimeError):
                ep.prepare_immutable_attempt_dir(
                    os.path.join(td, "dc_att2"), ldg, "dc2", "N1_DC", "RES-N1-DC-002", {"job": "DC"}
                )

    def test_07_offline_preflight_cli_writes_json_without_launching_abaqus(self):
        res_dir = os.path.join(PKG_DIR, "results")
        pre_existed = os.path.isdir(res_dir)
        out_p = os.path.join(res_dir, "P311_WORKSTATION_PREFLIGHT.json")
        out_existed = os.path.isfile(out_p)
        try:
            res = ec.run_preflight_cmd(PKG_DIR, offline_only=True)
            self.assertEqual(res["execution_counts"]["abaqus_datachecks_launched"], 0)
            self.assertEqual(res["execution_counts"]["abaqus_solves_launched"], 0)
            self.assertTrue(res["package_integrity"]["verified"])
            self.assertTrue(res["semantic_deck_equivalence_P310_PREFLIGHT_06"]["semantic_equivalence_pass"])
        finally:
            if not out_existed and os.path.isfile(out_p):
                os.unlink(out_p)
            if not pre_existed and os.path.isdir(res_dir) and not os.listdir(res_dir):
                os.rmdir(res_dir)


if __name__ == "__main__":
    unittest.main(verbosity=2)
