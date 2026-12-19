#!/usr/bin/env python3
"""Run one CASE2_PATHAHEAD_RERUN_V1 cycle through the guarded DC->seal->SOLVE->harvest chain.

Shells out to the proven stage_and_submit_cycle.py, wait_job.py, seal_c2_cycle_dc.py and
harvest_c2_nols_cycle.py. No direct qsub/ssh logic is reimplemented here.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
PKG_REL = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"


def run(cmd, timeout=600):
    return subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=timeout)


def parse_pbs(text: str):
    ids = re.findall(r"^\s*(\d{7}\.mmaster\d+)\s*$", text or "", re.M)
    return ids[-1] if ids else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--pkg-name", required=True)
    ap.add_argument("--job-base", required=True)
    ap.add_argument("--deck-name", required=True)
    ap.add_argument("--ev-base", default="scratchpad/c2_pa_v1_ev")
    ap.add_argument("--receipt-out", required=True)
    ap.add_argument("--wait-solve-s", type=int, default=5400)
    ap.add_argument("--wait-dc-s", type=int, default=1200)
    ap.add_argument("--resume-dc-pbs", default="")
    a = ap.parse_args()
    pkg_dir = ROOT / PKG_REL / a.pkg_name
    summary = json.loads((pkg_dir / "PACKAGE_BUILD_SUMMARY.json").read_text(encoding="utf-8"))
    packages = summary["packages"]
    dc = packages["dc"]
    sv = packages["solve"]
    out_base = ROOT / a.ev_base
    out_base.mkdir(parents=True, exist_ok=True)
    log_file = out_base / f"driver_C{a.cycle:02d}.txt"

    def plog(msg: str) -> None:
        print(msg, flush=True)
        try:
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(msg + "\n")
        except Exception:
            pass

    plog(f"[cycle{a.cycle}] START {time.strftime('%Y-%m-%d %H:%M:%S')} pkg={a.pkg_name}")
    log = {"cycle": a.cycle, "steps": []}

    def step(name, cmd, timeout=600, expect_pbs=False):
        t0 = time.time()
        r = run(cmd, timeout=timeout)
        rec = {"step": name, "rc": r.returncode, "secs": round(time.time() - t0, 1),
               "stdout_tail": (r.stdout or "")[-1500:], "stderr_tail": (r.stderr or "")[-800:]}
        if expect_pbs:
            rec["pbs_id"] = parse_pbs(r.stdout or "")
        log["steps"].append(rec)
        plog(f"[cycle{a.cycle}] {name}: rc={r.returncode} pbs={rec.get('pbs_id')} ({rec['secs']}s)")
        if r.returncode != 0:
            raise RuntimeError(f"{name} failed rc={r.returncode}\n{r.stdout[-2500:]}\n{r.stderr[-1200:]}")
        return rec

    try:
        # Stage + verify-only DC (skipped when resuming from an already-submitted DC job)
        if a.resume_dc_pbs:
            dc_pbs = a.resume_dc_pbs
            log["dc_pbs_id"] = dc_pbs
        else:
            step("dc_verify", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                               "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/dc", "--job-base", a.job_base,
                               "--stage", "dc", "--deck-name", a.deck_name, "--run-dir", dc["run_dir"], "--no-submit"], 600)
            dc_sub = step("dc_submit", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                                        "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/dc", "--job-base", a.job_base,
                                        "--stage", "dc", "--deck-name", a.deck_name, "--run-dir", dc["run_dir"]],
                          600, expect_pbs=True)
            dc_pbs = dc_sub["pbs_id"]
            if not dc_pbs:
                raise RuntimeError("No DC PBS id parsed")
            log["dc_pbs_id"] = dc_pbs
        w = step("dc_wait", [sys.executable, str(V1 / "wait_job.py"), dc_pbs, str(a.wait_dc_s)], a.wait_dc_s + 90)
        jline = [ln for ln in (w["stdout_tail"] or "").splitlines() if ln.strip().startswith("{")]
        dc_info = json.loads(jline[-1]) if jline else {}
        log["dc_terminal"] = dc_info
        if dc_info.get("Exit_status") != 0:
            raise RuntimeError(f"DC terminal non-zero: {dc_info}")

        # Seal DC receipt + deploy Stage-2 live registration
        ev_dc_rel = f"{a.ev_base}/ev_{dc_pbs.split('.')[0]}_dc"
        step("dc_seal", [sys.executable, str(V1 / "seal_c2_cycle_dc.py"),
                         "--pbs-id", dc_pbs,
                         "--pkg-summary", f"{PKG_REL}/{a.pkg_name}/PACKAGE_BUILD_SUMMARY.json",
                         "--receipt-out", a.receipt_out, "--ev-dir", ev_dc_rel, "--deploy-solve"], 600)

        # Stage + verify-only SOLVE
        step("solve_verify", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                              "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/solve", "--job-base", a.job_base,
                              "--stage", "solve", "--deck-name", a.deck_name, "--run-dir", sv["run_dir"],
                              "--receipt-rel", a.receipt_out, "--no-submit"], 600)
        sv_sub = step("solve_submit", [sys.executable, str(V1 / "stage_and_submit_cycle.py"),
                                       "--pkg-dir", f"{PKG_REL}/{a.pkg_name}/solve", "--job-base", a.job_base,
                                       "--stage", "solve", "--deck-name", a.deck_name, "--run-dir", sv["run_dir"],
                                       "--receipt-rel", a.receipt_out], 600, expect_pbs=True)
        sv_pbs = sv_sub["pbs_id"]
        if not sv_pbs:
            raise RuntimeError("No SOLVE PBS id parsed")
        log["solve_pbs_id"] = sv_pbs
        w2 = step("solve_wait", [sys.executable, str(V1 / "wait_job.py"), sv_pbs, str(a.wait_solve_s)], a.wait_solve_s + 90)
        jline2 = [ln for ln in (w2["stdout_tail"] or "").splitlines() if ln.strip().startswith("{")]
        sv_info = json.loads(jline2[-1]) if jline2 else {}
        log["solve_terminal"] = sv_info
        if sv_info.get("Exit_status") != 0:
            raise RuntimeError(f"SOLVE terminal non-zero: {sv_info}")

        # Harvest
        ev_sv_rel = f"{a.ev_base}/ev_{sv_pbs.split('.')[0]}"
        step("solve_harvest", [sys.executable, str(V1 / "harvest_c2_nols_cycle.py"),
                               "--pbs-id", sv_pbs, "--job", sv["job_id"], "--run-dir", sv["run_dir"],
                               "--ev-dir", ev_sv_rel, "--pkg-solve-dir", f"{PKG_REL}/{a.pkg_name}/solve",
                               "--out-json", f"{a.ev_base}/ev_{sv_pbs.split('.')[0]}_harvest_summary.json"], 900)
        log["ev_dir"] = ev_sv_rel
        log["ev_dir_dc"] = ev_dc_rel
        log["status"] = "OK"
    except Exception as exc:
        log["status"] = "FAILED"
        log["error"] = str(exc)
        plog(f"[cycle{a.cycle}] FAILED: {exc}")
        out_p = out_base / f"hpc_result_C{a.cycle:02d}.json"
        out_p.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
        return 1
    out_p = out_base / f"hpc_result_C{a.cycle:02d}.json"
    out_p.write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")
    plog(f"[cycle{a.cycle}] OK dc={log['dc_pbs_id']} solve={log['solve_pbs_id']} ev={log['ev_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
