#!/usr/bin/env python3
"""
run_benchmark.py (v2 remediation: audit G14/G15/G27)
=====================================================
Portable benchmark runner for Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes).
Distinct paths: --mode conventional runs the bundled exact conventional deck;
--mode adaptive runs the bundled adaptive deck for the implementation (never
the conventional deck; byte-equality guard fails closed). Serial execution is
enforced (--cpus must be 1) for the frozen COMMON-block UELs. Unsupported
mode/implementation/deck combinations exit nonzero; nothing silently falls
back to a different calculation.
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
# G15: exact bundled conventional (full-area) decks — the executed decks.
CONVENTIONAL_INP = {
    "Case_1": "benchmarks/Case_1/PK_COST_CASE1_NORMAL.inp",
    "Case_2": "benchmarks/Case_2/PK_COST_CASE2_NORMAL.inp",
    "Case_3": "benchmarks/Case_3/PK_COST_CASE3_NORMAL.inp",
    "Case_4": "benchmarks/Case_4_Seven_Holes/PK_COST_CASE5_NORMAL.inp",
}
# G14: distinct adaptive decks (adaptive_phys where bundled).
ADAPTIVE_INP = {
    ("Case_1", "historical"): "benchmarks/Case_1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
    ("Case_2", "historical"): "benchmarks/Case_2/PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp",
    ("Case_3", "historical"): "benchmarks/Case_3/historical_successful/PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp",
    ("Case_3", "improved"): "benchmarks/Case_3/improved_incremental/PK_C3_CTRL_A_SAME_MESH_INCR_U.inp",
    ("Case_4", "historical"): "benchmarks/Case_4_Seven_Holes/PK_METHOD_C_CASE5_ADAPTIVE_PHYS.inp",
}


def _sha256(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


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
    if cpus != 1:
        sys.stderr.write("ERROR: --cpus must be 1 for the frozen UELs in this release (G27: COMMON-block UELs are not parallel-qualified).\n")
        return 2
    cfg = json.load(open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8-sig"))
    abq = shutil.which(abaqus_cmd)
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable '{abaqus_cmd}' not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3

    if mode == "conventional":
        inp_rel = CONVENTIONAL_INP[benchmark]
        impl_key = "conventional"
        label = f"{benchmark}_conventional"
    elif mode == "adaptive":
        inp_rel = ADAPTIVE_INP.get((benchmark, implementation))
        if not inp_rel:
            sys.stderr.write(f"ERROR: No adaptive deck configured for {benchmark}/{implementation} (fail-closed, G14).\n")
            return 4
        impl_key = implementation
        label = f"{benchmark}_{implementation}_adaptive"
    else:
        sys.stderr.write(f"ERROR: Unsupported mode '{mode}'.\n")
        return 4

    impl_cfg = cfg["implementations"].get(impl_key, {})
    uel_rel = uel_override or impl_cfg.get("uel") or impl_cfg.get("uel_virgin")
    if not uel_rel:
        sys.stderr.write(f"ERROR: No UEL configured for {benchmark} ({impl_key}).\n")
        return 5
    uel_abs = uel_rel if os.path.isabs(uel_rel) else os.path.join(ROOT, uel_rel)
    inp_abs = os.path.join(ROOT, inp_rel)
    if not os.path.isfile(uel_abs):
        sys.stderr.write(f"ERROR: Configured UEL file missing: {uel_abs}\n")
        return 5
    if not os.path.isfile(inp_abs):
        sys.stderr.write(f"ERROR: Input deck missing for {label}: {inp_rel}\n")
        return 6

    # G14 guard: adaptive and conventional decks must never be byte-identical.
    conv_abs = os.path.join(ROOT, CONVENTIONAL_INP[benchmark])
    if mode == "adaptive" and os.path.isfile(conv_abs) and _sha256(inp_abs) == _sha256(conv_abs):
        sys.stderr.write("ERROR: Adaptive deck is byte-identical to the conventional deck (G14 guard).\n")
        return 7

    os.makedirs(workdir, exist_ok=True)
    job_name = label
    dst_inp = os.path.join(workdir, job_name + ".inp")
    dst_uel = os.path.join(workdir, os.path.basename(uel_abs))
    shutil.copy2(inp_abs, dst_inp)
    shutil.copy2(uel_abs, dst_uel)
    cmd = [abq, f"job={job_name}", f"user={os.path.basename(dst_uel)}", "cpus=1", "interactive"]
    print(f"[RUN] {label}: deck={inp_rel} sha256={_sha256(inp_abs)} uel={os.path.basename(uel_abs)} cpus=1")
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
