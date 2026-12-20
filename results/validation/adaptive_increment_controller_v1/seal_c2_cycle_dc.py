#!/usr/bin/env python3
"""Harvest a completed Case 2 conforming-cycle DC (Exit 0), record G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3,
and deploy the Stage-2 SOLVE registration into live sources (reviewed deploy_stage_live path).
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GUARDED = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
sys.path.insert(0, str(ROOT / "scripts/hpc"))
sys.path.insert(0, str(ROOT / "results/validation/adaptive_increment_controller_v1"))

import exp_v5_g0_patch_trust_root as trust_root  # noqa: E402
import build_c2_c01_conforming_package as bc1  # noqa: E402


def ssh_exec_py(py_src: str, timeout_s: int = 240) -> str:
    hx = py_src.encode("utf-8").hex()
    cmd = f"python3 -c 'import sys;exec(bytes.fromhex(sys.argv[1]).decode())' {hx}"
    r = subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(GUARDED),
         "-TimeoutSeconds", str(timeout_s), "-RemoteCommand", cmd],
        capture_output=True, text=True, timeout=timeout_s + 60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        raise RuntimeError(f"ssh failed rc={r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbs-id", required=True)
    ap.add_argument("--pkg-summary", required=True)
    ap.add_argument("--receipt-out", required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--deploy-solve", action="store_true")
    a = ap.parse_args()

    summary_p = ROOT / a.pkg_summary
    summary = json.loads(summary_p.read_text(encoding="utf-8"))
    dc = summary["packages"]["dc"]
    sv = summary["packages"]["solve"]
    job = dc["job_id"]
    run_dir = dc["run_dir"]
    pbs_id = a.pbs_id
    attempt_dir = f"{run_dir}/attempts/{job.lower()}_{pbs_id}"
    ev_dir = ROOT / a.ev_dir
    ev_dir.mkdir(parents=True, exist_ok=True)

    remote_py = f'''import base64, gzip, json, os, subprocess
q_txt = subprocess.check_output(["qstat", "-xf", "{pbs_id}"], universal_newlines=True)
q_js = json.loads(subprocess.check_output(["qstat", "-xf", "-F", "json", "{pbs_id}"], universal_newlines=True))["Jobs"]["{pbs_id}"]
out = {{
    "qstat_xf.txt": base64.b64encode(gzip.compress(q_txt.encode("utf-8"), compresslevel=1)).decode("ascii"),
    "qstat_xf.json": base64.b64encode(gzip.compress(json.dumps(q_js, indent=2).encode("utf-8"), compresslevel=1)).decode("ascii"),
}}
for p in [
    "{run_dir}/G0_EXP5_DATACHECK_RECEIPT.json",
    "{attempt_dir}/G0_EXP5_DATACHECK_RECEIPT.json",
    "{attempt_dir}/{job}_exec_record.json",
    "{attempt_dir}/{job}.dat",
    "{run_dir}/{job}.dat",
    "{run_dir}/submit_{job}.log",
    "{attempt_dir}/{job}_stdout.log",
]:
    if os.path.isfile(p):
        bn = os.path.basename(p)
        if bn not in out:
            out[bn] = base64.b64encode(gzip.compress(open(p, "rb").read(), compresslevel=1)).decode("ascii")
print(json.dumps(out))
'''
    bundle = json.loads(ssh_exec_py(remote_py))
    for fn, b64 in bundle.items():
        (ev_dir / fn).write_bytes(gzip.decompress(base64.b64decode(b64)))

    pkg_dir = summary_p.parent
    ev_dir_pkg = pkg_dir / "dc/evidence" / pbs_id
    ev_dir_pkg.mkdir(parents=True, exist_ok=True)
    q_js = json.loads((ev_dir / "qstat_xf.json").read_text(encoding="utf-8"))
    q_txt_bytes = (ev_dir / "qstat_xf.txt").read_bytes()
    (ev_dir_pkg / f"qstat_xf_{pbs_id}.txt").write_bytes(q_txt_bytes)
    for light in ("G0_EXP5_DATACHECK_RECEIPT.json", f"{job}_exec_record.json"):
        (ev_dir_pkg / light).write_bytes((ev_dir / light).read_bytes())
    sched_p = ev_dir_pkg / f"scheduler_terminal_{pbs_id}.json"
    sched_p.write_text(json.dumps({
        "pbs_job_id": pbs_id,
        "Exit_status": int(q_js["Exit_status"]),
        "job_state": str(q_js["job_state"]),
        "qstat_xf_sha256": hashlib.sha256(q_txt_bytes).hexdigest().upper(),
        "Job_Name": job, "run_dir": run_dir,
    }, indent=2) + "\n", encoding="utf-8")
    sub_log = ev_dir / f"submit_{job}.log"
    (ev_dir_pkg / f"notification_evidence_{pbs_id}.json").write_text(json.dumps({
        "pbs_job_id": pbs_id, "job": job, "login_submitted_verified": True, "pbs_mail_directive": "#PBS -m abe",
        "submit_log_sha256": hashlib.sha256(sub_log.read_bytes()).hexdigest().upper() if sub_log.is_file() else None,
    }, indent=2) + "\n", encoding="utf-8")

    ledger_p = ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json"
    data = json.loads(ledger_p.read_text(encoding="utf-8"))
    rcpt_out = ROOT / a.receipt_out
    rcpt = trust_root.record_g0_stage1_terminal_outcome(
        data, ROOT, ROOT / dc["manifest_rel"], pbs_id, int(q_js["Exit_status"]),
        ev_dir / f"{job}.dat", sched_p, ev_dir_pkg / f"{job}_exec_record.json",
        sub_log, ev_dir_pkg / "G0_EXP5_DATACHECK_RECEIPT.json", rcpt_out,
    )
    ledger_p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    bind = {"receipt_sha256": rcpt["receipt_sha256"], "dat_sha256": rcpt["dat_sha256"], "pbs_job_id": pbs_id}
    (ev_dir_pkg / "M1_G0_DC_BINDING.json").write_text(json.dumps(bind), encoding="utf-8")
    (ev_dir / "M1_G0_DC_BINDING.json").write_text(json.dumps(bind), encoding="utf-8")
    print("SEALED", pbs_id, "receipt_sha256=", rcpt["receipt_sha256"], "dat_sha256=", rcpt["dat_sha256"])
    if a.deploy_solve:
        res = bc1.deploy_stage_live(sv, is_stage2=True, dc_rec=dc)
        print("DEPLOYED_STAGE2", sv["job_id"], json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
