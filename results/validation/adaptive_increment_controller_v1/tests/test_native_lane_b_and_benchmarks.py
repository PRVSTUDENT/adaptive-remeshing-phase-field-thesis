#!/usr/bin/env python3
"""Tests verifying native Abaqus Lane B driver, G0 restart-parity package, and Case 2 / 7-hole Case 4 EXP_V5_R1 builds."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
REPO_ROOT = PKG_DIR.parents[2]
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import native_abaqus_driver as nad  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


class TestNativeLaneBAndBenchmarks(unittest.TestCase):
    def test_nb_01_parse_real_1429277_native_evidence_into_trial_step_result(self) -> None:
        ev_dir = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_g0_r1_1429277_solve_evidence"
        g0_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/PK_EXP5R1_PATCH_EQ_Q1.inp"
        lns = g0_inp.read_text(encoding="utf-8").splitlines()
        nodes = {}
        i = lns.index("*NODE, NSET=ALLNODES") + 1
        while not lns[i].startswith("*"):
            p = lns[i].split(",")
            if int(p[0]) <= 18:
                nodes[int(p[0])] = (float(p[1]), float(p[2]))
            i += 1
        quads = {}
        j = lns.index("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD") + 1
        while not lns[j].startswith("*"):
            p = [int(x) for x in lns[j].split(",")]
            quads[p[0]] = p[1:]
            j += 1
        mesh = aic.MeshModel(
            nodes=nodes, quads=quads, tris={},
            n_top={7, 8, 9}, n_bottom={1, 2, 3, 10, 15}, n_pin={1},
            hanging_ties=[(12, 4, 5, [1, 2, 3]), (17, 5, 6, [1, 2, 3])],
        )
        tr = nad.parse_native_evidence_dir_to_trial(
            ev_dir,
            mesh,
            inp_path=g0_inp,
            obstacle_path=g0_inp.parent / "cb_obstacle_v1.txt",
            expected_job_name="PK_EXP5R1_PATCH_EQ_Q1",
            expected_u2_mm=0.00802334,
            expected_step=2,
            expected_inc=55,
        )
        self.assertTrue(tr.converged, msg=f"reason={tr.failure_reason}, diag={tr.failure_diagnostics}")
        self.assertGreater(tr.internal_increments, 50)
        self.assertEqual(len(tr.d_node), 18)
        self.assertEqual(len(tr.gp_h), 40)
        self.assertGreater(max(tr.d_node.values()), 0.90)
        self.assertAlmostEqual(tr.u_ext_mm, 0.008023342117667198, places=6)
        self.assertTrue(tr.failure_diagnostics["imix8_digest_verified"])
        self.assertTrue(len(tr.substep_records) >= 50)

    def test_nb_02_native_backend_builds_fresh_and_fails_closed_without_release(self) -> None:
        st = osh.load_case1_base_state(0.008850)
        with tempfile.TemporaryDirectory() as td:
            drv = nad.NativeAbaqusBackend(Path(td))
            pkg = drv.build_native_step_package(
                st, job_name="PK_TEST_STEP", remote_run_dir="/scratchtemp/test/nb02",
                operation_id="TEST_NB02", u2_target_mm=0.00890, mode="FRESH",
            )
            self.assertIn("dc", pkg["stages"])
            self.assertIn("solve", pkg["stages"])
            dc_inp = (Path(td) / "PK_TEST_STEP/dc/PK_TEST_STEP.inp").read_text(encoding="utf-8")
            self.assertIn("U1, U2, U3", dc_inp)
            self.assertNotIn("UR3", dc_inp)
            self.assertNotIn("N_RP, 1, 1", dc_inp)
            with self.assertRaises(RuntimeError):
                drv.solve_load_advance(st.clone(), 0.00890)

    def test_nb_03_g0_restart_parity_package_built_and_bound_to_exp5r1(self) -> None:
        summary_p = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/RESTART_PARITY_PACKAGE_SUMMARY.json"
        self.assertTrue(summary_p.is_file(), f"Missing {summary_p}")
        data = json.loads(summary_p.read_text(encoding="utf-8"))
        self.assertEqual(data["uel_sha256"], nad.EXP_V5_R1_SHA256)
        self.assertTrue(data["independent_of_1429337"])
        dc_lines = (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/cb_exec_mode_v3.txt").read_text(encoding="ascii").splitlines()
        self.assertEqual(len(dc_lines), 22)
        self.assertEqual(dc_lines[0], "A6EXECMODE v3")
        self.assertEqual(dc_lines[1], "mode=RESTART")
        self.assertTrue(dc_lines[15].startswith("snapshot_sha256="))
        self.assertTrue(dc_lines[16].startswith("receipt_sha256="))
        auth_lines = (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/cb_attempt_auth_v1.txt").read_text(encoding="ascii").splitlines()
        self.assertEqual(len(auth_lines), 19)
        self.assertEqual(auth_lines[-1], "ENDOFAUTH")

    def test_nb_04_case2_and_canon_sevenhole_case4_exp5r1_packages_valid(self) -> None:
        ws3_p = PKG_DIR / "WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json"
        self.assertTrue(ws3_p.is_file(), f"Missing {ws3_p}")
        ws3 = json.loads(ws3_p.read_text(encoding="utf-8"))
        self.assertTrue(ws3["independent_of_1429337"])
        # Case 2 checks
        c2 = ws3["case2_exp5_r1"]
        self.assertEqual(c2["uel_sha256"], nad.EXP_V5_R1_SHA256)
        self.assertEqual(c2["fix13_offline_adapter_verification"]["certified_area_fraction"], 1.0)
        c2_inp = (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/PK_C2_C00_EXP5R1_DONOR.inp").read_text(encoding="utf-8")
        self.assertIn("U1, U2, U3", c2_inp)
        self.assertNotIn("UR3", c2_inp)
        self.assertNotIn("N_RP, 1, 1", c2_inp)
        # Canonical 7-hole Case 4 checks
        c4 = ws3["case4_seven_hole_exp5_r1"]
        self.assertEqual(c4["uel_sha256"], nad.EXP_V5_R1_SHA256)
        self.assertEqual(c4["fix13_sevenhole_multifront_verification"]["coarse_elems"], 2566)
        self.assertEqual(c4["fix13_sevenhole_multifront_verification"]["certified_area_fraction"], 1.0)
        c4_inp = (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/PK_C4_EXP5R1_SEVENHOLE_DONOR.inp").read_text(encoding="utf-8")
        self.assertIn("U1, U2, U3", c4_inp)
        self.assertNotIn("CB_F1720_STRESS", c4_inp)
        self.assertNotIn("N_RP, 1, 1", c4_inp)


if __name__ == "__main__":
    unittest.main()
