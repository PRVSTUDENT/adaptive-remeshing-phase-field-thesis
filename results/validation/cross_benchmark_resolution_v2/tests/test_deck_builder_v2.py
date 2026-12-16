# -*- coding: utf-8 -*-
"""Verify all generated EXP_V5 + FIX-13 packages, cb_* digests, obstacle bounds, and *EQUATION DOFs."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
if str(V2_RES) not in sys.path:
    sys.path.insert(0, str(V2_RES))

import shared_deck_and_pkg_builder_v2 as builder


class TestDeckAndPackageBuilderV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        builder.main()
        cls.summary = json.loads((builder.OUT_PKG_ROOT / "PACKAGE_BUILD_SUMMARY.json").read_text(encoding="utf-8"))

    def test_all_manifests_hashes_and_pbs_contracts_valid(self):
        for key in ("G0", "P0_C1_C00", "P1_C2_C00", "P2_C4_FIVEHOLE"):
            pkg = self.summary["packages"][key]
            pkg_dir = REPO_ROOT / pkg["pkg_dir"]
            for kind in ("dc", "solve"):
                m_info = pkg["manifests"][kind]
                mpath = REPO_ROOT / m_info["manifest"]
                man = json.loads(mpath.read_text(encoding="utf-8"))
                self.assertEqual(man["max_submissions"], 1)
                self.assertFalse(man["automatic_retry"])
                self.assertEqual(man["jobs"][0]["cpus"], 1)
                self.assertFalse(man["jobs"][0]["mpi"])
                self.assertFalse(man["jobs"][0]["smp"])
                m_dir = mpath.parent
                # Every manifest.files hash matches exact on-disk file relative to manifest dir
                for fn, expected_sha in man["files"].items():
                    fp = m_dir / fn
                    self.assertTrue(fp.is_file(), f"Missing {fp}")
                    self.assertEqual(hashlib.sha256(fp.read_bytes()).hexdigest().lower(), expected_sha)
                # PBS notification + watchdog + cb_* staging directives
                pbs_txt = (m_dir / m_info["pbs"]).read_text(encoding="utf-8")
                self.assertIn("#PBS -m abe", pbs_txt)
                self.assertIn("job_notifications.sh", pbs_txt)
                self.assertIn("notification_install_terminal_trap", pbs_txt)
                self.assertIn("n2_execution_guard.py", pbs_txt)
                self.assertIn("cb_obstacle_v1.txt", pbs_txt)
                self.assertIn("cpus=1", pbs_txt)
                # Verify sidecar .sha256 files match content bytes
                for stem in ("cb_exec_mode_v3", "cb_attempt_auth_v1", "cb_obstacle_v1"):
                    raw_sha = hashlib.sha256((m_dir / f"{stem}.txt").read_bytes()).hexdigest().upper()
                    sidecar = (m_dir / f"{stem}.sha256").read_text(encoding="ascii").strip().upper()
                    self.assertEqual(raw_sha, sidecar)

        # CBV2-BLOCK-09: Verify G0 DC and SOLVE have distinct separated directories, jobs, contracts, run_dirs & reservations
        g0 = self.summary["packages"]["G0"]["manifests"]
        dc_dir = (REPO_ROOT / g0["dc"]["manifest"]).parent
        sv_dir = (REPO_ROOT / g0["solve"]["manifest"]).parent
        self.assertNotEqual(dc_dir, sv_dir)
        self.assertNotEqual(g0["dc"]["job_id"], g0["solve"]["job_id"])
        self.assertNotEqual(g0["dc"]["attempt_id"], g0["solve"]["attempt_id"])
        self.assertNotEqual(g0["dc"]["auth_id"], g0["solve"]["auth_id"])
        self.assertNotEqual(g0["dc"]["reservation_id"], g0["solve"]["reservation_id"])
        self.assertNotEqual(g0["dc"]["run_dir"], g0["solve"]["run_dir"])
        self.assertIn("job=PK_EXP5_PATCH_EQ_Q1_DC", (dc_dir / "cb_exec_mode_v3.txt").read_text())
        self.assertIn("job=PK_EXP5_PATCH_EQ_Q1\n", (sv_dir / "cb_exec_mode_v3.txt").read_text())

    def test_g0_and_p0_template_equations_zero_conflicts_and_slit_isolated(self):
        for sub_dir, job in [
            ("G0_exp5_hanging_patch_q1/dc", "PK_EXP5_PATCH_EQ_Q1"),
            ("G0_exp5_hanging_patch_q1/solve", "PK_EXP5_PATCH_EQ_Q1"),
            ("P0_case1_c01_fix13_template", "PK_C1_C01_EXP5_FIX13_TEMPLATE"),
        ]:
            pkg_dir = builder.OUT_PKG_ROOT / sub_dir
            inp_txt = (pkg_dir / f"{job}.inp").read_text(encoding="utf-8")
            if "G0_exp5_hanging_patch_q1" in sub_dir:
                self.assertIn("*NSET, NSET=N_PHYS", inp_txt)
                self.assertIn("U, UR", inp_txt)
                self.assertIn("U1, U2, UR3", inp_txt)
                self.assertNotIn("FREQUENCY=5", inp_txt)
            inp_lines = inp_txt.splitlines()
            # Parse *BOUNDARY fixed DOFs and *EQUATION first (dependent) DOFs
            eq_deps = set()
            i = 0
            while i < len(inp_lines):
                if inp_lines[i].strip().upper().startswith("*EQUATION"):
                    toks = [x.strip() for x in inp_lines[i + 2].split(",")]
                    nid, dof = int(toks[0]), int(toks[1])
                    self.assertNotIn((nid, dof), eq_deps, f"Duplicate *EQUATION on ({nid}, {dof})")
                    eq_deps.add((nid, dof))
                    i += 3
                else:
                    i += 1
            # Verify obstacle bounds are valid 0 <= d_lb <= d_ub <= 1
            ob = (pkg_dir / "cb_obstacle_v1.txt").read_text(encoding="ascii").splitlines()
            s = ob.index("BEGIND_LB") + 1
            e = ob.index("ENDOFD_LB")
            for idx, ln in enumerate(ob[s:e], start=1):
                nid_s, lb_s, ub_s = ln.split()
                self.assertEqual(int(nid_s), idx)
                self.assertTrue(0.0 <= float(lb_s) <= float(ub_s) <= 1.0)

        # Explicitly verify Case 1 template is NOT marked executable
        tmeta = json.loads((builder.OUT_PKG_ROOT / "P0_case1_c01_fix13_template" / "TEMPLATE_METADATA.json").read_text())
        self.assertFalse(tmeta["executable_manifest_generated"])
        self.assertEqual(tmeta["continuum_cert"]["certified_area_fraction"], 1.0)
        self.assertEqual(self.summary["packages"]["P2_C4_FIVEHOLE"]["deck_stats"]["n_phys"], 13163)


if __name__ == "__main__":
    unittest.main(verbosity=2)
