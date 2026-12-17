#!/usr/bin/env python3
"""Tests for Method C Improvements (Priorities 1-6) on branch exp/method-c-adaptive-increment-controller-v1-r3."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys
import unittest

THIS_DIR = Path(__file__).resolve().parent
BASE_DIR = THIS_DIR.parent
REPO_ROOT = BASE_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

for _p in (str(REPO_ROOT), str(BASE_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402


class TestHnd020Priorities1To6(unittest.TestCase):
    def test_01_conforming_c01_c02_c03_meshes_zero_ties_and_hole_preserved(self) -> None:
        for rel in (
            "P1_case2_c01_exp5_r2_conf_u0055_r2_entryq/PACKAGE_BUILD_SUMMARY.json",
            "P1_case2_c02_exp5_r2_conf_u0058_entryq/PACKAGE_BUILD_SUMMARY.json",
            "P1_case2_c03_exp5_r2_conf_entryq/PACKAGE_BUILD_SUMMARY.json",
        ):
            s = json.loads((PKG_BASE / rel).read_text(encoding="utf-8"))
            conf = s["conformity"]
            self.assertTrue(conf["conforming_q4_t3"])
            self.assertEqual(conf["hanging_ties"], 0)
            self.assertEqual(conf["t_junctions"], 0)
            self.assertGreater(conf["min_q4_jacobian"], 0.0)
            self.assertGreater(conf["min_t3_area"], 0.0)
            self.assertTrue(all(h["hole_interior_untouched"] for h in s["hole_checks"]))

    def test_02_nodal_slit_side_disambiguation_fixes_x_a0_tip_boundary(self) -> None:
        # Verify synthetic two-flank tiny patch where an x>=a0 right-side quad has cy >= slit_y
        # while spanning y below slit_y, and a destination node sits at (a0, slit_y - 0.00025).
        import adaptive_increment_controller as aic

        nodes = {
            1: (0.495, 0.499), 2: (0.500, 0.499), 3: (0.500, 0.500), 4: (0.495, 0.500),  # lower-left
            5: (0.500, 0.4995), 6: (0.505, 0.4997), 7: (0.505, 0.501),  # right straddling (cy > 0.50)
            8: (0.495, 0.501), 9: (0.500, 0.501),  # upper-left
        }
        quads = {
            1: [1, 2, 3, 4],
            2: [3, 5, 6, 7],
            3: [4, 3, 9, 8],
        }
        src_mesh = aic.MeshModel(
            nodes=nodes, quads=quads, tris={}, n_top={8, 9, 7}, n_bottom={1, 2, 5, 6}, n_pin={1},
            elem_levels={1: 0, 2: 0, 3: 0}, parent_map={}, hanging_ties=[], slit_y=0.50, slit_a0=0.50,
        )
        u_src = {n: (0.0, nodes[n][1] * 0.01) for n in nodes}
        d_src = {n: 0.25 for n in nodes}
        dst_nodes = dict(nodes)
        dst_nodes[10] = (0.500, 0.49975)  # mid-edge of [3, 5] straddling at x == a0
        dst_quads = {1: [1, 2, 3, 4], 2: [3, 10, 6, 7], 3: [4, 3, 9, 8]}
        dst_tris = {4: [10, 5, 6]}
        u_dst, d_dst, lb_dst = pilot._interpolate_nodal_state_nonmatching(
            src_mesh, dst_nodes, dst_quads, dst_tris, u_src, d_src, d_src, slit_y=0.50, slit_a0=0.50, bin_size=0.01,
        )
        self.assertIn(10, u_dst)
        self.assertAlmostEqual(d_dst[10], 0.25, places=10)
        self.assertAlmostEqual(lb_dst[10], 0.25, places=10)

    def test_03_priority2_to_6_reports_and_tables_consistent(self) -> None:
        rep = json.loads((BASE_DIR / "EXP_V5_R2_HND020_IMPROVEMENTS_1_TO_6_REPORT_20261217.json").read_text(encoding="utf-8"))
        self.assertEqual(rep["master_goal_status"], "OPEN")
        self.assertFalse(rep["master_goal_complete"])
        self.assertEqual(rep["uel_hashes"]["frozen_uel_sha256"], "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6")
        self.assertEqual(rep["uel_hashes"]["exp_v5_r2_uel_sha256"], "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35")

        # Priority 1 progression check: real forward crack growth toward hole across C00->C01->C02
        cycs = rep["priority1_case2_multicycle_closed_loop"]["cycles"]
        self.assertEqual([c["elems"] for c in cycs], [2906, 3687, 4635, 6623])
        self.assertEqual(cycs[1]["exit_status"], 0)
        self.assertEqual(cycs[2]["exit_status"], 0)
        self.assertEqual(cycs[1]["h_healing_count"], 0)
        self.assertEqual(cycs[2]["h_healing_count"], 0)
        self.assertLess(cycs[2]["tip_to_hole_rim_mm"], cycs[1]["tip_to_hole_rim_mm"])
        self.assertEqual(cycs[3]["exit_status"], 1)

        # Priority 2 & 3 checks
        self.assertEqual(rep["priority2_ratio_sweep"]["recommended_ratio"], 1.25)
        self.assertEqual(rep["priority3_cosine_ramp_g6"]["case2_pwl_vs_cosine"]["cosine_exceeds"], 0)
        self.assertEqual(rep["priority3_cosine_ramp_g6"]["case4_pwl_vs_cosine"]["cosine_exceeds"], 0)
        self.assertLess(rep["priority3_cosine_ramp_g6"]["case2_pwl_vs_cosine"]["cosine_max_err_kNmm"], 1e-7)
        self.assertLess(rep["priority3_cosine_ramp_g6"]["case4_pwl_vs_cosine"]["cosine_max_err_kNmm"], 1e-7)
        v6_inp = REPO_ROOT / rep["priority3_cosine_ramp_g6"]["offline_v6_inp_rel"]
        self.assertTrue(v6_inp.is_file())
        self.assertEqual(hashlib.sha256(v6_inp.read_bytes()).hexdigest().upper(), rep["priority3_cosine_ramp_g6"]["offline_v6_inp_sha256"])

        # Priority 4 & 5 checks
        p4_stepwise = [v for v in rep["priority4_damped_staggered_1429623"]["variants_compact"] if v["lb_mode"] == "stepwise_monotone"]
        self.assertTrue(all(v["heal_vs_lb0_gt_1e7"] == 0 and v["step_to_step_heal_gt_1e7"] == 0 for v in p4_stepwise))
        p5_c2 = rep["priority5_energy_consistent_h"]["case2_1429595_inc190"]["results"]
        self.assertLess(p5_c2["energy_proj_single_pass"]["e_fr_jump_pct"], p5_c2["posm_single_pass"]["e_fr_jump_pct"])

        # Priority 6 CSV + Figures hashes check
        csv_p = REPO_ROOT / rep["priority6_thesis_table"]["csv_rel"]
        self.assertEqual(hashlib.sha256(csv_p.read_bytes()).hexdigest().upper(), rep["priority6_thesis_table"]["csv_sha256"])
        with open(csv_p, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), rep["priority6_thesis_table"]["row_count"])
        for f in rep["figures"]:
            fp = REPO_ROOT / f["relpath"]
            self.assertTrue(fp.is_file())
            self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest().upper(), f["sha256"])


if __name__ == "__main__":
    unittest.main()
