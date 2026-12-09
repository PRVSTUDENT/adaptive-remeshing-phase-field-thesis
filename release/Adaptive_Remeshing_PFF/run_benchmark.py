#!/usr/bin/env python3
"""
run_benchmark.py (v2 — Closes RELEASE-G04)
==========================================
Portable benchmark runner for Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes).
Explicitly propagates --cpus, --uel, --abaqus-cmd, and --workdir; never silently overrides CPU count
or returns fake success when Abaqus or required inputs are absent.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CFG_MAP = {
    "Case_1": "config/case1_mode1.json",
    "Case_2": "config/case2_off_axis_hole.json",
    "Case_3": "config/case3_notch_holes.json",
    "Case_4": "config/case4_seven_holes.json",
}


def check_env(abaqus_cmd):
    sys.path.insert(0, os.path.join(ROOT, "src"))
    import portable_state_transfer as pst
    report = {
        "python": sys.version.split()[0],
        "standalone_core": pst.verify_standalone_imports(),
        "packages": {},
        "abaqus": shutil.which(abaqus_cmd),
        "ifort": shutil.which("ifort"),
        "ffmpeg": shutil.which("ffmpeg"),
    }
    for pkg in ("numpy", "scipy", "matplotlib"):
        try:
            m = __import__(pkg)
            report["packages"][pkg] = getattr(m, "__version__", "installed")
        except ImportError:
            report["packages"][pkg] = "MISSING"
    print(json.dumps(report, indent=2))
    return 0 if all(v != "MISSING" for v in report["packages"].values()) else 2


def verify_offline(benchmark, out_dir, dpi, fps, strict_complete):
    vis_script = os.path.join(ROOT, "visualization", "generate_all_visualizations.py")
    cmd = [sys.executable, vis_script, "--benchmark", benchmark, "--source", "reference", "--output-dir", out_dir, "--dpi", str(dpi), "--fps", str(fps)]
    if strict_complete:
        cmd.append("--strict-complete")
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.stdout:
        print(p.stdout)
    if p.returncode != 0:
        if p.stderr:
            sys.stderr.write(p.stderr)
        return p.returncode
    return 0


def run_solver_mode(benchmark, implementation, mode, workdir, cpus, abaqus_cmd, uel_override):
    if cpus < 1:
        sys.stderr.write("ERROR: --cpus must be >= 1\n")
        return 2
    cfg = json.load(open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8"))
    abq = shutil.which(abaqus_cmd)
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable '{abaqus_cmd}' not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3

    impl_key = "conventional" if mode == "conventional" else implementation
    impl_cfg = cfg["implementations"].get(impl_key)
    if not impl_cfg:
        sys.stderr.write(f"ERROR: Implementation '{impl_key}' is not configured for {benchmark}.\n")
        return 4

    uel_rel = uel_override or impl_cfg.get("uel") or impl_cfg.get("uel_virgin")
    if not uel_rel:
        sys.stderr.write(f"ERROR: No UEL configured for {benchmark} ({impl_key}).\n")
        return 5
    uel_abs = uel_rel if os.path.isabs(uel_rel) else os.path.join(ROOT, uel_rel)
    if not os.path.isfile(uel_abs):
        sys.stderr.write(f"ERROR: Configured UEL file missing: {uel_abs}\n")
        return 5

    inp_rel = impl_cfg.get("initial_inp") or impl_cfg.get("inp")
    if not inp_rel or not os.path.isfile(os.path.join(ROOT, inp_rel)):
        sys.stderr.write(f"ERROR: Input deck missing for {benchmark} ({impl_key}): {inp_rel}\n")
        return 6

    os.makedirs(workdir, exist_ok=True)
    job_name = f"{benchmark}_{impl_key}_{mode}"
    dst_inp = os.path.join(workdir, job_name + ".inp")
    dst_uel = os.path.join(workdir, os.path.basename(uel_abs))
    shutil.copy2(os.path.join(ROOT, inp_rel), dst_inp)
    shutil.copy2(uel_abs, dst_uel)
    cmd = [abq, f"job={job_name}", f"user={os.path.basename(dst_uel)}", f"cpus={cpus}", "interactive"]
    print(f"[RUN] Executing portable solver command in {workdir}: {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=workdir).returncode


def main():
    ap = argparse.ArgumentParser(description="Adaptive_Remeshing_PFF Portable Benchmark Runner (v2)")
    ap.add_argument("--check-env", action="store_true")
    ap.add_argument("--benchmark", choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"], default="all")
    ap.add_argument("--implementation", choices=["historical", "improved"], default="historical")
    ap.add_argument("--mode", choices=["verify-offline", "conventional", "adaptive"], default="verify-offline")
    ap.add_argument("--workdir", default="./work_output")
    ap.add_argument("--cpus", type=int, default=1)
    ap.add_argument("--abaqus-cmd", default="abaqus")
    ap.add_argument("--uel", default=None, help="Optional explicit UEL Fortran source path override")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--fps", type=int, default=2)
    ap.add_argument("--strict-complete", action="store_true")
    args = ap.parse_args()

    if args.check_env:
        return check_env(args.abaqus_cmd)
    if args.mode == "verify-offline":
        return verify_offline(args.benchmark, args.workdir, args.dpi, args.fps, args.strict_complete)
    if args.benchmark == "all":
        sys.stderr.write("ERROR: Specify a single benchmark (Case_1..Case_4) for solver execution.\n")
        return 2
    return run_solver_mode(args.benchmark, args.implementation, args.mode, args.workdir, args.cpus, args.abaqus_cmd, args.uel)


if __name__ == "__main__":
    sys.exit(main())
