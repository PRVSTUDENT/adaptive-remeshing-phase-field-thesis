#!/usr/bin/env python3
"""Stage a Case-2 conforming cycle DC/SOLVE package to the cluster and submit through the controller.

Uses ONLY the guarded SSH wrapper and scripts/hpc/Invoke-Mode1Execution.ps1.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SSH = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
EXEC = ROOT / "scripts/hpc/Invoke-Mode1Execution.ps1"


def _run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    if cmd and str(cmd[0]).lower() in ("powershell", "powershell.exe") and "-WindowStyle" not in cmd:
        cmd = [cmd[0], "-WindowStyle", "Hidden", *cmd[1:]]
    return subprocess.run(
        cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=timeout,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pkg-dir", required=True)
    ap.add_argument("--job-base", required=True)
    ap.add_argument("--stage", choices=("dc", "solve"), required=True)
    ap.add_argument("--deck-name", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--receipt-rel", default="")
    ap.add_argument("--no-submit", action="store_true")
    a = ap.parse_args()
    pkg = ROOT / a.pkg_dir
    run_dir = a.run_dir.rstrip("/")
    is_dc = a.stage == "dc"
    pbs = f"submit_{a.job_base}_EQ_DC.pbs" if is_dc else f"submit_{a.job_base}_EQ.pbs"
    man = f"M1_{a.job_base}_EQ_DC_MANIFEST.json" if is_dc else f"M1_{a.job_base}_EQ_MANIFEST.json"
    man_rel = (pkg / man).relative_to(ROOT).as_posix().replace("/", "\\")

    files = [
        (ROOT / "scripts/hpc/preflight_package49_authorization.py", f"{run_dir}/preflight_package49_authorization.py"),
        (pkg / a.deck_name, f"{run_dir}/{a.deck_name}"),
        (pkg / "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", f"{run_dir}/f42_mixed_uel_committed_obstacle_exp_v5_r2.for"),
        (pkg / "job_notifications.sh", f"{run_dir}/job_notifications.sh"),
        (pkg / "n2_execution_guard.py", f"{run_dir}/n2_execution_guard.py"),
        (pkg / pbs, f"{run_dir}/{pbs}"),
        (pkg / man, f"{run_dir}/{man}"),
        (pkg / "cb_exec_mode_v3.txt", f"{run_dir}/cb_exec_mode_v3.txt"),
        (pkg / "cb_exec_mode_v3.sha256", f"{run_dir}/cb_exec_mode_v3.sha256"),
        (pkg / "cb_attempt_auth_v1.txt", f"{run_dir}/cb_attempt_auth_v1.txt"),
        (pkg / "cb_attempt_auth_v1.sha256", f"{run_dir}/cb_attempt_auth_v1.sha256"),
        (pkg / "cb_obstacle_v1.txt", f"{run_dir}/cb_obstacle_v1.txt"),
        (pkg / "cb_obstacle_v1.sha256", f"{run_dir}/cb_obstacle_v1.sha256"),
    ]
    if not is_dc:
        if not a.receipt_rel:
            raise SystemExit("solve stage requires --receipt-rel")
        files.append((ROOT / a.receipt_rel, f"{run_dir}/g0_stage1_terminal_receipt.json"))

    r = _run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
              "-RemoteCommand", f"mkdir -p {run_dir}"], timeout=120)
    if r.returncode != 0:
        print("MKDIR_FAILED", r.stdout, r.stderr)
        return 1
    for local, remote in files:
        if not local.is_file():
            print("MISSING_LOCAL", local)
            return 1
        r = _run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
                  "-UploadFile", str(local), "-RemotePath", remote], timeout=180)
        if r.returncode != 0:
            print("UPLOAD_FAILED", remote, r.stdout[-500:], r.stderr[-500:])
            return 1
    print(f"STAGED_{a.stage.upper()}_OK files={len(files)}")

    base = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(EXEC), "-ManifestPath", man_rel]
    if not is_dc:
        base += ["-G0Stage1ReceiptPath", a.receipt_rel]
    r = _run(base + ["-VerifyOnly"], timeout=600)
    print("VERIFY_RC", r.returncode)
    print((r.stdout or "")[-2500:])
    if r.returncode != 0:
        print("VERIFY_STDERR", (r.stderr or "")[-1500:])
        return 1
    if a.no_submit:
        print("NO_SUBMIT requested")
        return 0
    r = _run(base, timeout=600)
    print("SUBMIT_RC", r.returncode)
    print((r.stdout or "")[-3000:])
    if r.returncode != 0:
        print("SUBMIT_STDERR", (r.stderr or "")[-1500:])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
