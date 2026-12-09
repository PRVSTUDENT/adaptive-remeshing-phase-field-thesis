#!/usr/bin/env python3
"""
run_benchmark.py (v2 — Closes RELEASE-G04)
==========================================
Portable benchmark runner for Case_1, Case_2, Case_3 (historical + improved), and Case_4 (Seven Holes).
Explicitly propagates --cpus, --uel, --abaqus-cmd, and --workdir; never silently overrides CPU count
or returns fake success when Abaqus or required inputs are absent.
"""
import argparse
import gzip
import hashlib
import tempfile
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
    try:
        import portable_state_transfer as pst
        core = pst.verify_standalone_imports()
    except ImportError as exc:
        core = {"status": "MISSING", "detail": str(exc)}
    report = {
        "python": sys.version.split()[0],
        "standalone_core": core,
        "packages": {},
        "abaqus": shutil.which(abaqus_cmd),
        "ifort": shutil.which("ifort"),
        "ffmpeg": shutil.which("ffmpeg"),
        "ifx": shutil.which("ifx"),
    }
    for pkg in ("numpy", "scipy", "matplotlib"):
        try:
            m = __import__(pkg)
            report["packages"][pkg] = getattr(m, "__version__", "installed")
        except ImportError:
            report["packages"][pkg] = "MISSING"
    offline_ready = core.get("status") != "MISSING" and all(v != "MISSING" for v in report["packages"].values())
    report["offline_readiness"] = "PASS" if offline_ready else "FAIL"
    # PATH detection alone cannot prove Abaqus compiler integration or license access.
    report["live_solver_readiness"] = "UNVERIFIED" if report["abaqus"] else "UNAVAILABLE"
    report["live_solver_note"] = ("Executable discovery does not verify Abaqus compiler integration or licensing; "
                                  "an authentic solver datacheck is required. Compiler PATH discovery may not reflect Abaqus configuration.")
    print(json.dumps(report, indent=2))
    return 0 if offline_ready else 2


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
    try:
        with open(os.path.join(ROOT, CFG_MAP[benchmark]), "r", encoding="utf-8") as fh:
            cfg = json.load(fh)
        sys.path.insert(0, os.path.join(ROOT, "src"))
        from config_validation import validate_config
        validate_config(cfg, benchmark, ROOT)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.stderr.write("ERROR: Invalid benchmark configuration: %s\n" % exc)
        return 2
    abq = shutil.which(abaqus_cmd)
    if not abq:
        sys.stderr.write(f"ERROR: Abaqus executable '{abaqus_cmd}' not found on PATH. Cannot run {benchmark} ({mode}/{implementation}). Use --mode verify-offline for Abaqus-free verification.\n")
        return 3

    if mode == "adaptive":
        sys.stderr.write("ERROR: Adaptive workflow is not implemented end-to-end in this package; refusing to run only the initial deck as an adaptive analysis.\n")
        return 7

    impl_key = "conventional" if mode == "conventional" else implementation
    impl_cfg = cfg["implementations"].get(impl_key)
    if not impl_cfg:
        sys.stderr.write(f"ERROR: Implementation '{impl_key}' is not configured for {benchmark}.\n")
        return 4

    if mode == "conventional":
        conventional_inp = impl_cfg.get("inp")
        historical_inp = cfg["implementations"].get("historical", {}).get("initial_inp")
        if conventional_inp and conventional_inp == historical_inp:
            sys.stderr.write("ERROR: Conventional input points to the historical coarse adaptive donor, not the full-area reference; refusing to mislabel the solve.\n")
            return 8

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
    if os.path.exists(dst_inp) or os.path.exists(dst_uel):
        sys.stderr.write("ERROR: Work directory already contains the target input or UEL; choose a fresh work directory.\n")
        return 9
    expected_uel = impl_cfg.get("uel_sha256")
    if expected_uel:
        with open(uel_abs, "rb") as fh:
            actual_uel = hashlib.sha256(fh.read()).hexdigest().upper()
        if actual_uel != expected_uel.upper():
            sys.stderr.write("ERROR: UEL hash does not match the recorded reference pairing.\n")
            return 9
    if inp_rel.endswith(".gz"):
        expected = impl_cfg.get("input_sha256")
        if not expected:
            sys.stderr.write("ERROR: Missing uncompressed reference deck hash.\n")
            return 9
        temp_path = None
        try:
            digest = hashlib.sha256()
            with tempfile.NamedTemporaryFile(dir=workdir, prefix=".deck_", delete=False) as temp:
                temp_path = temp.name
                with gzip.open(os.path.join(ROOT, inp_rel), "rb") as src:
                    for block in iter(lambda: src.read(1048576), b""):
                        digest.update(block)
                        temp.write(block)
            if digest.hexdigest().upper() != expected.upper():
                raise ValueError("uncompressed deck hash mismatch")
            os.replace(temp_path, dst_inp)
            temp_path = None
        except (OSError, EOFError, ValueError) as exc:
            sys.stderr.write("ERROR: Reference deck verification failed: %s\n" % exc)
            return 9
        finally:
            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)
    else:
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
