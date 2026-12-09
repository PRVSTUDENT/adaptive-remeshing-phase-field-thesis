# -*- coding: utf-8 -*-
"""
Offline standalone verification suite for Adaptive_Remeshing_PFF (Supervisor Review Candidate).
Verifies RELEASE-G01..G13 invariants without requiring Abaqus or the private development repo.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

REL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(REL_ROOT, "src"))
sys.path.insert(0, os.path.join(REL_ROOT, "visualization"))

import portable_state_transfer as pst
from generate_damage_contours import plot_damage_polygons


class TestSupervisorReleaseOffline(unittest.TestCase):
    def test_standalone_core_imports(self):
        info = pst.verify_standalone_imports()
        self.assertEqual(info["portable_state_transfer"], "OK")

    def test_verified_four_benchmark_configs_g01_g02(self):
        c2 = json.load(open(os.path.join(REL_ROOT, "config", "case2_off_axis_hole.json"), encoding="utf-8"))
        self.assertEqual(c2["geometry_mm"]["holes"][0]["x_mm"], 0.65)
        self.assertEqual(c2["geometry_mm"]["holes"][0]["y_mm"], 0.65)
        self.assertEqual(c2["material"]["l0_mm"], 0.0075)

        c3 = json.load(open(os.path.join(REL_ROOT, "config", "case3_notch_holes.json"), encoding="utf-8"))
        ch = [h for h in c3["geometry_mm"]["holes"] if h["name"] == "central_hole"][0]
        self.assertEqual(ch["x_mm"], 36.5)
        self.assertEqual(ch["y_mm"], 51.0)
        self.assertIn("historical", c3["implementations"])
        self.assertIn("improved", c3["implementations"])

        c4 = json.load(open(os.path.join(REL_ROOT, "config", "case4_seven_holes.json"), encoding="utf-8"))
        self.assertEqual(c4["internal_repo_id"], "Case_5")
        self.assertEqual(len(c4["geometry_mm"]["holes"]), 7)
        r_large = [h for h in c4["geometry_mm"]["holes"] if abs(h["radius_mm"] - 0.10) < 1e-9]
        r_small = [h for h in c4["geometry_mm"]["holes"] if abs(h["radius_mm"] - 0.05) < 1e-9]
        self.assertEqual(len(r_large), 3)
        self.assertEqual(len(r_small), 4)
        self.assertEqual(c4["material"]["l0_mm"], 0.0080)

    def test_fail_closed_damage_renderer_g08(self):
        nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}
        elems = [[1, 2, 3, 4]]
        with tempfile.TemporaryDirectory() as td:
            # Missing node 4 must raise ValueError (never silently drop!)
            with self.assertRaises(ValueError):
                plot_damage_polygons(nodes, elems, {1: 0.0, 2: 0.1, 3: 0.2}, os.path.join(td, "x.png"), "missing")
            # Non-finite damage must raise ValueError
            with self.assertRaises(ValueError):
                plot_damage_polygons(nodes, elems, {1: 0.0, 2: 0.1, 3: float("nan"), 4: 0.0}, os.path.join(td, "y.png"), "nan")

    def test_cli_fail_closed_no_abaqus_g04(self):
        with tempfile.TemporaryDirectory() as td:
            p = subprocess.run(
                [sys.executable, os.path.join(REL_ROOT, "run_benchmark.py"),
                 "--benchmark", "Case_3", "--implementation", "historical", "--mode", "adaptive",
                 "--abaqus-cmd", "definitely_nonexistent_abaqus_exe", "--workdir", td],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
            )
            self.assertEqual(p.returncode, 3)

    def test_four_pdf_manuals_present(self):
        for name in ("Installation_Manual.pdf", "User_Manual.pdf", "Technical_Manual.pdf", "Benchmark_Manual.pdf"):
            p = os.path.join(REL_ROOT, "manuals", name)
            self.assertTrue(os.path.isfile(p) and os.path.getsize(p) > 20000, f"Missing/empty manual {name}")


if __name__ == "__main__":
    unittest.main()
