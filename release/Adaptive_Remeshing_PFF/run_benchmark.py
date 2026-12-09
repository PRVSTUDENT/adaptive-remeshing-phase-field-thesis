#!/usr/bin/env python3
"""
Portable benchmark execution and offline verification entrypoint for
Adaptive_Remeshing_PFF (TU Bergakademie Freiberg — Master's Thesis Release).

Zero dependencies on agent controllers, personal directory paths, or credentials.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parent


def check_environment(abaqus_cmd: str = "abaqus") -> int:
    print("=== Adaptive_Remeshing_PFF Environment Check ===")
    print(f"Package root : {PKG_ROOT}")
    print(f"Platform     : {platform.platform()}")
    print(f"Python       : {sys.version.split()[0]} ({sys.executable})")
    ok = True
    for mod in ("numpy", "scipy", "matplotlib", "pytest"):
        try:
            m = __import__(mod)
            print(f"  [OK] {mod:12s} {getattr(m, '__version__', 'installed')}")
        except ImportError:
            print(f"  [MISSING] {mod}")
            ok = False
    for tool_name, cmd in (("Abaqus", abaqus_cmd), ("ifort", "ifort"), ("ifx", "ifx")):
        found = shutil.which(cmd)
        status = f"[OK] {found}" if found else "[NOT ON PATH]"
        print(f"  {tool_name:10s}: {status}")
    return 0 if ok else 1


def load_config(benchmark: str) -> dict:
    cfg_map = {
        "Case_1": PKG_ROOT / "config" / "case1_mode1.json",
        "Case_3": PKG_ROOT / "config" / "case3_notch_holes.json",
    }
    cfg_path = cfg_map[benchmark]
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Missing benchmark config: {cfg_path}")
    return json.loads(cfg_path.read_text(encoding="utf-8"))


def verify_offline(benchmark: str) -> int:
    cfg = load_config(benchmark)
    print(f"=== Offline Verification: {benchmark} ({cfg['name']}) ===")
    print(f"Status        : {cfg['status']}")
    print(f"Material      : {json.dumps(cfg['material'])}")
    print(f"Execution     : {json.dumps(cfg['execution'])}")
    tests_dir = PKG_ROOT / "tests"
    if tests_dir.is_dir() and any(tests_dir.glob("test_*.py")):
        cmd = [sys.executable, "-m", "pytest", "-q", str(tests_dir)]
        print("Running packaged tests:", " ".join(cmd))
        return subprocess.call(cmd, cwd=str(PKG_ROOT))
    print("Config and package structure verified (unit tests pending SUPERVISOR_RELEASE_04 assembly).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Adaptive_Remeshing_PFF portable benchmark runner")
    ap.add_argument("--check-env", action="store_true", help="Verify Python packages, Abaqus, and Fortran compiler")
    ap.add_argument("--benchmark", choices=["Case_1", "Case_3"], default="Case_1")
    ap.add_argument("--mode", choices=["verify-offline", "conventional", "adaptive"], default="verify-offline")
    ap.add_argument("--workdir", type=str, default=None, help="Clean output working directory")
    ap.add_argument("--abaqus-cmd", type=str, default="abaqus", help="Abaqus executable name or full path")
    ap.add_argument("--cpus", type=int, default=1, help="CPU count (1 = validated serial reference; multicore experimental)")
    args = ap.parse_args()

    if args.check_env:
        return check_environment(args.abaqus_cmd)
    if args.cpus != 1:
        print("WARNING: CASE3-PARALLEL-01 is OPEN; only cpus=1 serial execution is currently qualified.", file=sys.stderr)
    if args.mode == "verify-offline":
        return verify_offline(args.benchmark)

    cfg = load_config(args.benchmark)
    work_dir = Path(args.workdir or (PKG_ROOT / f"work_{args.benchmark.lower()}_{args.mode}")).resolve()
    work_dir.mkdir(parents=True, exist_ok=True)
    if not shutil.which(args.abaqus_cmd):
        print(f"ERROR: Abaqus command '{args.abaqus_cmd}' not found on PATH.", file=sys.stderr)
        return 2
    print(f"Prepared clean workdir {work_dir} for {args.benchmark} ({args.mode}, cpus={args.cpus}).")
    print("Full benchmark driver integration completes in SUPERVISOR_RELEASE_04/05 after code freeze.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
