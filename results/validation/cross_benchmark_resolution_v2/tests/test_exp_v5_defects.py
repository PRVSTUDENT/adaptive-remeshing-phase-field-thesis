# -*- coding: utf-8 -*-
"""Verify EXP_V5 Defects A, B, C, D, E fixes side-by-side against EXP_V4 using gfortran."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
DIR_334 = REPO_ROOT / "models" / "pandey_kumar_mode1" / "334_crossbench_committed_obstacle_v1"
STUBS = REPO_ROOT / "models" / "pandey_kumar_mode1" / "329_agent6_c00_pipeline" / "offline_tests" / "A6_HARNESS_STUBS.F90"
DRV_F90 = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2" / "tests" / "test_exp_v5_defects_a_to_e.F90"
import glob as _glob
GFORTRAN = r"C:\strawberry\c\bin\x86_64-w64-mingw32-gfortran.exe"
GCC = r"C:\strawberry\c\bin\gcc.exe"
_F951_DIRS = _glob.glob(r"C:\strawberry\c\libexec\gcc\*\*")
B_OPT = ["-B", _F951_DIRS[0] + "\\"] if _F951_DIRS else []
M64 = (1 << 64) - 1


def imix8(h, iv):
    x = (h ^ (iv & M64)) & M64
    return ((x << 13) | (x >> 51)) & M64


def ihash_str(s):
    s = s.rstrip(" ")
    h = 0
    for ch in s:
        h = imix8(h, ord(ch))
    return h


def dbits(v):
    return struct.unpack("<Q", struct.pack("<d", v))[0]


def make_mode_and_obstacle(jobdir: Path, anchor: str, for_path: Path, d_lb_nodes: list[float]):
    """Write authentic A6EXECMODE v3 + A6ATTEMPTAUTH v1 + A6OBSTACLE v1 using Agent 6 exact schema."""
    import importlib.util
    mat_path = REPO_ROOT / "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_IRR_EXP_OBSTACLE_V1/run_irr_exp_obstacle_v1_matrix.py"
    spec = importlib.util.spec_from_file_location("a6_mat_helper", str(mat_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    nphys = 2
    nnode = 5
    mesh_sha = "A" * 64
    uel_sha = mod.sha256_file(str(for_path))
    c = {
        "magic": "A6EXECMODE v3", "mode": "FRESH", "job": "EXP5_TEST", "pred": "NONE",
        "nphys": nphys, "pred_dir": "NONE", "campaign": mod.CAMP,
        "operation": mod.OPER, "uel_sha256": uel_sha,
        "uel_anchor_sha256": anchor, "deck_sha256": mod.DECK_SHA,
        "mesh_sha256": mesh_sha, "pred_reservation": "NONE", "hold_step": 0,
        "hold_inc": 0, "snapshot_sha256": "NONE", "receipt_sha256": "NONE",
        "schema": mod.SCHEMA, "marker_bytes": mod.MRKB, "attempt": mod.ATTEMPT,
        "auth_id": mod.AUTH_ID, "auth_sha256": None, "auth_digest_file": mod.AUTH_SHA,
    }
    ab = ("\n".join(mod._auth_lines(c)) + "\n").encode("ascii")
    adig = mod.sha256_bytes(ab)
    c["auth_sha256"] = adig
    dl = [("auth_sha256=%s" % adig) if l.startswith("auth_sha256=") else l for l in mod._desc_lines(c)]
    db = ("\n".join(dl) + "\n").encode("ascii")
    (jobdir / mod.DESC).write_bytes(db)
    (jobdir / mod.DESC_SHA).write_bytes((mod.sha256_bytes(db) + "\n").encode("ascii"))
    (jobdir / mod.AUTH).write_bytes(ab)
    (jobdir / mod.AUTH_SHA).write_bytes((adig + "\n").encode("ascii"))

    bounds = [(i, float(d_lb_nodes[i - 1]), 1.0) for i in range(1, nnode + 1)]
    elems = [(1, 1, 4, [1, 2, 3, 4]), (2, 3, 3, [2, 5, 3])]
    ih2, ih3 = mod.obst_digests(nnode, bounds, elems)
    ob_lines = [
        "A6OBSTACLE v1", f"uel_anchor={anchor}", f"nphys={nphys}", f"nnode={nnode}",
        f"mesh_sha256={mesh_sha}", f"d_lb_digest={mod.hex16(ih2)}", f"conn_digest={mod.hex16(ih3)}",
        "BEGIND_LB",
    ] + [f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds] + [
        "ENDOFD_LB", "BEGINCONN",
        "1 1 4 1 2 3 4", "2 3 3 2 5 3",
        "ENDOFCONN", "ENDOFOBSTACLE",
    ]
    ob_b = ("\n".join(ob_lines) + "\n").encode("ascii")
    (jobdir / mod.OBST).write_bytes(ob_b)
    (jobdir / mod.OBST_SHA).write_bytes((mod.sha256_bytes(ob_b) + "\n").encode("ascii"))


def compile_and_run(for_path: Path, exe_path: Path, cmd: str, d_lb_nodes: list[float]) -> str:
    with tempfile.TemporaryDirectory() as td:
        jobdir = Path(td)
        res_a = subprocess.run([str(exe_path), "anchor"], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True)
        anchor = [ln.split("=", 1)[1].strip() for ln in res_a.stdout.splitlines() if ln.startswith("ANCHOR=")][0]
        make_mode_and_obstacle(jobdir, anchor, for_path, d_lb_nodes)
        env = os.environ.copy()
        env["A6_JOBDIR"] = str(jobdir)
        res = subprocess.run([str(exe_path), cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True, env=env)
        if res.returncode != 0:
            u7 = (jobdir / "fort.7").read_text(encoding="utf-8", errors="replace") if (jobdir / "fort.7").is_file() else ""
            raise RuntimeError(f"cmd={cmd} rc={res.returncode}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}\nFORT.7:\n{u7}")
        return res.stdout


class TestExpV5Defects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.bdir = Path(cls.tmp.name)
        cls.exes = {}
        for lbl, fn in [
            ("EXP_V4", "f42_mixed_uel_committed_obstacle_exp_v4.for"),
            ("EXP_V5", "f42_mixed_uel_committed_obstacle_exp_v5.for"),
            ("EXP_V5_R1", "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"),
        ]:
            exe = cls.bdir / f"test_{lbl}.exe"
            objs = []
            for src, onm, fl in [
                (STUBS, f"stubs_{lbl}.o", ["-std=legacy", "-ffree-form", "-ffree-line-length-none"]),
                (DIR_334 / fn, f"exp_{lbl}.o", ["-std=legacy", "-ffixed-form", "-ffixed-line-length-132"]),
                (DRV_F90, f"drv_{lbl}.o", ["-ffree-form", "-ffree-line-length-none", "-fcheck=bounds"]),
            ]:
                obj = cls.bdir / onm
                rc = subprocess.run(
                    [GFORTRAN] + B_OPT + ["-O2", "-I", str(STUBS.parent)] + fl + ["-c", str(src), "-o", str(obj)],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True
                )
                if rc.returncode != 0:
                    raise RuntimeError(f"compile failed {src}:\n{rc.stderr}\n{rc.stdout}")
                objs.append(str(obj))
            rc = subprocess.run([GCC] + objs + ["-o", str(exe), "-lgfortran", "-lquadmath", "-lm"],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if rc.returncode != 0:
                rc = subprocess.run([GFORTRAN] + objs + ["-o", str(exe)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if rc.returncode != 0:
                raise RuntimeError(f"link failed {fn}:\n{rc.stderr}\n{rc.stdout}")
            cls.exes[lbl] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_defect_a_newton_overshoot_not_committed(self):
        out4 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v4.for", self.exes["EXP_V4"], "defect_a", [0.0]*5)
        out5 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5.for", self.exes["EXP_V5"], "defect_a", [0.0]*5)
        v4_vals = [float(x) for x in [l for l in out4.splitlines() if "DEFECT_A_COMMITTED_H" in l][0].split()[1:]]
        v5_vals = [float(x) for x in [l for l in out5.splitlines() if "DEFECT_A_COMMITTED_H" in l][0].split()[1:]]
        # EXP_V4 leaks the unconverged iter-1 overshoot (> 10.0) into committed H!
        self.assertGreater(v4_vals[0], 10.0)
        self.assertGreater(v4_vals[1], 10.0)
        # EXP_V5 preserves committed H = 1.0 on both Q4 and T3!
        self.assertAlmostEqual(v5_vals[0], 1.0, places=12)
        self.assertAlmostEqual(v5_vals[1], 1.0, places=12)
        out5r1 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", self.exes["EXP_V5_R1"], "defect_a", [0.0]*5)
        v5r1_vals = [float(x) for x in [l for l in out5r1.splitlines() if "DEFECT_A_COMMITTED_H" in l][0].split()[1:]]
        self.assertAlmostEqual(v5r1_vals[0], 1.0, places=12)
        self.assertAlmostEqual(v5r1_vals[1], 1.0, places=12)

    def test_defect_b_lop2_atomic_fail_closed(self):
        out4 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v4.for", self.exes["EXP_V4"], "defect_b", [0.0]*5)
        out5 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5.for", self.exes["EXP_V5"], "defect_b", [0.0]*5)
        p4 = [l for l in out4.splitlines() if "DEFECT_B_STATE" in l][0].split()
        p5 = [l for l in out5.splitlines() if "DEFECT_B_STATE" in l][0].split()
        # EXP_V4 mutated SV_PHASE_COMMITTED to 0.90 before failing!
        self.assertAlmostEqual(float(p4[3]), 0.90, places=12)
        # EXP_V5 fails closed with RL_FAIL=81 WITHOUT mutating pre-commit 0.25 / 0.50!
        self.assertEqual(int(p5[1]), 81)
        self.assertAlmostEqual(float(p5[3]), 0.25, places=12)
        self.assertAlmostEqual(float(p5[4]), 0.50, places=12)
        out5r1 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", self.exes["EXP_V5_R1"], "defect_b", [0.0]*5)
        p5r1 = [l for l in out5r1.splitlines() if "DEFECT_B_STATE" in l][0].split()
        self.assertEqual(int(p5r1[1]), 81)
        self.assertAlmostEqual(float(p5r1[3]), 0.25, places=12)
        self.assertAlmostEqual(float(p5r1[4]), 0.50, places=12)

    def test_defect_c_svars_init_independent_of_mech_before_phase_order(self):
        out4 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v4.for", self.exes["EXP_V4"], "defect_c", [0.0]*5)
        out5 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5.for", self.exes["EXP_V5"], "defect_c", [0.0]*5)
        v4 = [float(x) for x in [l for l in out4.splitlines() if "DEFECT_C_LOADED_H" in l][0].split()[1:]]
        v5 = [float(x) for x in [l for l in out5.splitlines() if "DEFECT_C_LOADED_H" in l][0].split()[1:]]
        # EXP_V4 skipped loading SVARS completely (left 0.0)!
        self.assertEqual(v4, [0.0, 0.0])
        # EXP_V5 loads 3.5 (Q4) and 4.5 (T3) even when JTYPE=2/4 runs before JTYPE=1/3!
        self.assertAlmostEqual(v5[0], 3.5, places=12)
        self.assertAlmostEqual(v5[1], 4.5, places=12)
        out5r1 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", self.exes["EXP_V5_R1"], "defect_c", [0.0]*5)
        v5r1 = [float(x) for x in [l for l in out5r1.splitlines() if "DEFECT_C_LOADED_H" in l][0].split()[1:]]
        self.assertAlmostEqual(v5r1[0], 3.5, places=12)
        self.assertAlmostEqual(v5r1[1], 4.5, places=12)

    def test_defect_e_transferred_obstacle_degrades_kinc1_mech_stiffness(self):
        d_lb = [0.8, 0.8, 0.8, 0.8, 0.8]
        out4 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v4.for", self.exes["EXP_V4"], "defect_e", d_lb)
        out5 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5.for", self.exes["EXP_V5"], "defect_e", d_lb)
        v4 = [float(x) for x in [l for l in out4.splitlines() if "DEFECT_E_Q4_MECH" in l][0].split()[1:]]
        v5 = [float(x) for x in [l for l in out5.splitlines() if "DEFECT_E_Q4_MECH" in l][0].split()[1:]]
        # EXP_V4 ran JTYPE=2 with uncracked D_VAL=0.0 (DEG=1.0), ~25x stiffer energy!
        self.assertAlmostEqual(v4[0], 0.0, places=12)
        self.assertAlmostEqual(v4[2], 1.0 + 1e-7, places=12)
        # EXP_V5 immediately starts with transferred D_VAL=0.8 (DEG = 0.04 + 1e-7)!
        self.assertAlmostEqual(v5[0], 0.8, places=12)
        self.assertAlmostEqual(v5[2], (1.0 - 0.8)**2 + 1e-7, places=12)
        self.assertAlmostEqual(v5[3] / v4[3], ((1.0 - 0.8)**2 + 1e-7) / (1.0 + 1e-7), places=10)
        out5r1 = compile_and_run(DIR_334 / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", self.exes["EXP_V5_R1"], "defect_e", d_lb)
        v5r1 = [float(x) for x in [l for l in out5r1.splitlines() if "DEFECT_E_Q4_MECH" in l][0].split()[1:]]
        self.assertAlmostEqual(v5r1[0], 0.8, places=12)
        self.assertAlmostEqual(v5r1[2], (1.0 - 0.8)**2 + 1e-7, places=12)
        self.assertAlmostEqual(v5r1[3] / v4[3], ((1.0 - 0.8)**2 + 1e-7) / (1.0 + 1e-7), places=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
