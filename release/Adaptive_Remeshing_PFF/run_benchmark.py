#!/usr/bin/env python3
"""
run_benchmark.py — Portable Functional Entrypoint for Adaptive_Remeshing_PFF
Supports Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes; internal Case_5).
Never returns fake success when Abaqus or required inputs are unavailable.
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


def check_env():
    report = {"python": sys.version.split()[0], "packages": {}, "abaqus": shutil.which("abaqus"), "ifort": shutil.which("ifort"), "ffmpeg": shutil.which("ffmpeg")}
    for pkg in ("numpy", "scipy", "matplotlib"):
        try:
            m = __import__(pkg)
            report["packages"][pkg] = getattr(m, "__version__", "installed")
        except ImportError:
            report["packages"][pkg] = "MISSING"
    print(json.dumps(report, indent=2))
    return 0 if all(v != "MISSING" for v in report["packages"].values()) else 2


def verify_offline(benchmark, out_dir):
    vis_script = os.path.join(ROOT, "visualization", "generate_all_visualizations.py")
    cmd = [sys.executable, vis_script, "--benchmark", benchmark, "--source", "reference", "--output-dir", out_dir]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        sys.stderr.write(p.stderr or p.stdout)
        return p.returncode
    print(p.stdout)
    return 0


def run_solver_mode(benchmark, implementation, mode, workdir, cpus):
    cfg = json.load(open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8"))
    abq = shutil.which("abaqus")
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3
    impl_cfg = cfg["implementations"].get(implementation if mode == "adaptive" else "conventional")
    if not impl_cfg:
        sys.stderr.write(f"ERROR: Implementation '{implementation}' not configured for {benchmark} ({mode}).\n")
        return 4
    os.makedirs(workdir, exist_ok=True)
    if mode == "adaptive" and "orchestrator" in impl_cfg:
        orch = os.path.join(ROOT, impl_cfg["orchestrator"])
        if not os.path.isfile(orch):
            sys.stderr.write(f"ERROR: Missing orchestrator script {orch}\n")
            return 5
        cmd = [sys.executable, orch, "--run-dir", os.path.abspath(workdir)]
        return subprocess.run(cmd).returncode
    inp = impl_cfg.get("inp") or impl_cfg.get("initial_inp")
    uel = os.path.join(ROOT, impl_cfg["uel"])
    if not inp or not os.path.isfile(os.path.join(ROOT, inp)):
        sys.stderr.write(f"ERROR: Conventional input deck not bundled locally ({inp}); see RELEASE_MANIFEST.json for provenance.\n")
        return 6
    job_name = f"{benchmark}_{mode}"
    shutil.copy2(os.path.join(ROOT, inp), os.path.join(workdir, job_name + ".inp"))
    shutil.copy2(uel, os.path.join(workdir, os.path.basename(uel)))
    cmd = [abq, f"job={job_name}", f"user={os.path.basename(uel)}", f"cpus={cpus}", "interactive"]
    return subprocess.run(cmd, cwd=workdir).returncode


def main():
    ap = argparse.ArgumentParser(description="Adaptive_Remeshing_PFF Portable Benchmark Runner")
    ap.add_argument("--check-env", action="store_true")
    ap.add_argument("--benchmark", choices=["Case_1", "Case_2", "Case_3", "Case_4", "all"], default="all")
    ap.add_argument("--implementation", choices=["historical", "improved"], default="historical")
    ap.add_argument("--mode", choices=["verify-offline", "conventional", "adaptive"], default="verify-offline")
    ap.add_argument("--workdir", default="./work_output")
    ap.add_argument("--cpus", type=int, default=1)
    args = ap.parse_args()

    if args.check_env:
        return check_env()
    if args.mode == "verify-offline":
        return verify_offline(args.benchmark, args.workdir)
    if args.benchmark == "all":
        sys.stderr.write("ERROR: Specify a single benchmark (Case_1..Case_4) for solver execution.\n")
        return 2
    return run_solver_mode(args.benchmark, args.implementation, args.mode, args.workdir, args.cpus)


if __name__ == "__main__":
    sys.exit(main())
