#!/usr/bin/env python3
"""Bounded scheduler poll for a single PBS job id via the guarded SSH wrapper."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SSH = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"


def qstat_xf(job_id: str) -> dict | None:
    r = subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
         "-RemoteCommand", f"qstat -xf -F json {job_id}"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=150,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    txt = r.stdout.strip()
    if not txt.startswith("{"):
        return None
    try:
        d = json.loads(txt)
    except Exception:
        return None
    return d.get("Jobs", {}).get(job_id)


def main() -> int:
    job_id = sys.argv[1]
    max_wait = int(sys.argv[2]) if len(sys.argv) > 2 else 900
    interval = 15
    t0 = time.time()
    while True:
        j = qstat_xf(job_id)
        if j is not None:
            state = j.get("job_state")
            if state == "F":
                print(json.dumps({"job_id": job_id, "job_state": state,
                                  "Exit_status": j.get("Exit_status"),
                                  "walltime": (j.get("resources_used") or {}).get("walltime"),
                                  "cput": (j.get("resources_used") or {}).get("cput"),
                                  "run_count": j.get("run_count")}))
                return 0
        if time.time() - t0 > max_wait:
            print(json.dumps({"job_id": job_id, "timeout": True, "last_state": (j or {}).get("job_state")}))
            return 2
        time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
