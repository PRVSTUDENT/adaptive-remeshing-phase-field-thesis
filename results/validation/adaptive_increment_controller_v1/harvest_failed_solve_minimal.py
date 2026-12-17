#!/usr/bin/env python3
"""Minimal evidence harvester for a failed/failed-hold Case 2 solve (no ODB extraction).

Pulls .sta, exec_record, qstat -xf (txt+json), submit log, and a msg excerpt (last 90 lines)
from the attempt dir into <pkg>/solve/evidence/<pbs_id>/ and a small FAILURE_DIAGNOSIS.json.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
GUARDED = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"


def ssh_exec_py(py_src: str, timeout_s: int = 240) -> str:
    hx = py_src.encode("utf-8").hex()
    cmd = f"python3 -c 'import sys;exec(bytes.fromhex(sys.argv[1]).decode())' {hx}"
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(GUARDED),
         "-TimeoutSeconds", str(timeout_s), "-RemoteCommand", cmd],
        capture_output=True, text=True, timeout=timeout_s + 60,
    )
    if r.returncode != 0:
        raise RuntimeError(f"ssh failed rc={r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    return r.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbs-id", required=True)
    ap.add_argument("--job", required=True)
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--pkg-solve-dir", required=True)
    a = ap.parse_args()
    adir = f"{a.run_dir}/attempts/{a.job.lower()}_{a.pbs_id}"
    remote_py = f'''import base64, gzip, json, os, subprocess
q_txt = subprocess.check_output(["qstat", "-xf", "{a.pbs_id}"], universal_newlines=True)
q_js = json.loads(subprocess.check_output(["qstat", "-xf", "-F", "json", "{a.pbs_id}"], universal_newlines=True))["Jobs"]["{a.pbs_id}"]
out = {{
  "qstat_xf.txt": base64.b64encode(gzip.compress(q_txt.encode(), 1)).decode(),
  "qstat_xf_job.json": base64.b64encode(gzip.compress(json.dumps(q_js, indent=2).encode(), 1)).decode(),
}}
for fn in ["{a.job}.sta", "{a.job}_exec_record.json", "{a.job}.msg"]:
    p = os.path.join("{adir}", fn)
    if os.path.isfile(p):
        raw = open(p, "rb").read()
        if fn.endswith(".msg"):
            lines = raw.decode("utf-8", "replace").splitlines()
            raw = ("\\n".join(lines[-90:]) + "\\n").encode()
            out["msg_tail_90.txt"] = base64.b64encode(gzip.compress(raw, 1)).decode()
        else:
            out[fn] = base64.b64encode(gzip.compress(raw, 1)).decode()
sl = "{a.run_dir}/submit_{a.job}.log"
if os.path.isfile(sl):
    out["submit_{a.job}.log"] = base64.b64encode(gzip.compress(open(sl, "rb").read(), 1)).decode()
print(json.dumps(out))
'''
    bundle = json.loads(ssh_exec_py(remote_py))
    ev = ROOT / a.pkg_solve_dir / "evidence" / a.pbs_id
    ev.mkdir(parents=True, exist_ok=True)
    for fn, b64 in bundle.items():
        (ev / fn).write_bytes(gzip.decompress(base64.b64decode(b64)))
    q = json.loads((ev / "qstat_xf_job.json").read_text(encoding="utf-8"))
    sta_txt = (ev / f"{a.job}.sta").read_text(encoding="utf-8", errors="replace")
    msg_tail = (ev / "msg_tail_90.txt").read_text(encoding="utf-8", errors="replace")
    broke = "TOO MANY ATTEMPTS MADE FOR THIS INCREMENT" in sta_txt or "TOO MANY ATTEMPTS" in msg_tail
    diag = {
        "pbs_job_id": a.pbs_id,
        "job": a.job,
        "run_dir": a.run_dir,
        "exit_status": int(q.get("Exit_status", -1)),
        "job_state": q.get("job_state"),
        "walltime": (q.get("resources_used") or {}).get("walltime"),
        "cput": (q.get("resources_used") or {}).get("cput"),
        "analysis_completed_successfully": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta_txt,
        "failure_signature": "TOO_MANY_ATTEMPTS_STEP1_INC1" if broke else "OTHER",
        "stepped_to_step2": "Step-2" in sta_txt,
        "files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest().upper() for p in sorted(ev.iterdir()) if p.is_file()},
    }
    (ev / "FAILURE_DIAGNOSIS.json").write_text(json.dumps(diag, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: diag[k] for k in ("pbs_job_id", "exit_status", "job_state", "walltime", "analysis_completed_successfully", "failure_signature", "stepped_to_step2")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
