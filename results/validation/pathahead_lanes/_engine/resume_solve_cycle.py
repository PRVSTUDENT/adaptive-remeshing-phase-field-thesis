#!/usr/bin/env python3
"""Resume a lane cycle after DC is already sealed: VERIFY->SUBMIT->WAIT->HARVEST SOLVE only."""
from __future__ import annotations
import argparse, json, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
PKG_REL = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"


def run(cmd, timeout=900):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=timeout)


def parse_pbs(text):
    ids = re.findall(r"^\s*(\d{7}\.mmaster\d+)\s*$", text or "", re.M)
    return ids[-1] if ids else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-name", required=True)
    ap.add_argument("--job-base", required=True)
    ap.add_argument("--deck-name", required=True)
    ap.add_argument("--ev-base", required=True)
    ap.add_argument("--receipt-rel", required=True)
    ap.add_argument("--wait-solve-s", type=int, default=7200)
    a = ap.parse_args()
    pkg_dir = ROOT / PKG_REL / a.pkg_name
    summary = json.loads((pkg_dir / "PACKAGE_BUILD_SUMMARY.json").read_text())
    sv = summary["packages"]["solve"]
    out_base = ROOT / a.ev_base
    out_base.mkdir(parents=True, exist_ok=True)
    logp = out_base / "resume_solve.log"

    def plog(msg):
        print(msg, flush=True)
        with logp.open("a", encoding="utf-8") as fh:
            fh.write(msg + "\n")

    def step(name, cmd, timeout=900, expect_pbs=False):
        t0 = time.time()
        r = run(cmd, timeout=timeout)
        pbs = parse_pbs(r.stdout) if expect_pbs else None
        plog(f"[resume] {name} rc={r.returncode} pbs={pbs} ({time.time()-t0:.1f}s)")
        if r.returncode != 0:
            raise RuntimeError(f"{name} failed rc={r.returncode}\n{r.stdout[-2000:]}\n{r.stderr[-1200:]}")
        return pbs, r

    try:
        step("solve_verify", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                              "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/solve", "--job-base", a.job_base,
                              "--stage", "solve", "--deck-name", a.deck_name, "--run-dir", sv["run_dir"],
                              "--receipt-rel", a.receipt_rel, "--no-submit"], 600)
        pbs, _ = step("solve_submit", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                                       "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/solve", "--job-base", a.job_base,
                                       "--stage", "solve", "--deck-name", a.deck_name, "--run-dir", sv["run_dir"],
                                       "--receipt-rel", a.receipt_rel], 600, expect_pbs=True)
        if not pbs:
            raise RuntimeError("No SOLVE PBS id parsed")
        _, w = step("solve_wait", [sys.executable, str(V1 / "wait_job.py"), pbs, str(a.wait_solve_s)], a.wait_solve_s + 90)
        jline = [ln for ln in (w.stdout or "").splitlines() if ln.strip().startswith("{")]
        info = json.loads(jline[-1]) if jline else {}
        if info.get("Exit_status") != 0:
            raise RuntimeError(f"SOLVE terminal non-zero: {info}")
        ev_sv = f"{a.ev_base}/ev_{pbs.split('.')[0]}"
        step("solve_harvest", [sys.executable, str(V1 / "harvest_c2_nols_cycle.py"),
                               "--pbs-id", pbs, "--job", sv["job_id"], "--run-dir", sv["run_dir"],
                               "--ev-dir", ev_sv, "--pkg-solve-dir", f"{PKG_REL}/{a.pkg_name}/solve",
                               "--out-json", f"{a.ev_base}/ev_{pbs.split('.')[0]}_harvest_summary.json"], 900)
        plog(f"[resume] OK solve={pbs} ev={ev_sv}")
        (out_base / "resume_solve_result.json").write_text(json.dumps(
            {"pbs": pbs, "ev_dir": ev_sv, "status": "OK"}, indent=2) + "\n", encoding="utf-8")
        return 0
    except Exception as exc:
        plog(f"[resume] FAILED: {exc}")
        (out_base / "resume_solve_result.json").write_text(json.dumps(
            {"status": "FAILED", "error": str(exc)}, indent=2) + "\n", encoding="utf-8")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
