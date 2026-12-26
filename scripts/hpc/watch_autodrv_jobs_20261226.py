#!/usr/bin/env python3
"""Detached auto-harvest + GitHub evidence publishing watcher for running autodrv jobs."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
SSH = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
HARVEST = ROOT / "results/validation/adaptive_increment_controller_v1/harvest_autodrv_run.py"
WATCH = ROOT / "results/validation/adaptive_increment_controller_v1/auto_harvest_watch"
LOG = WATCH / "watcher.log"
JOBS = {
    "1431562.mmaster02": {
        "job_name": "PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX",
        "remote_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_singlejob_v21disc4l0_entryq",
        "dest": "auto_harvest_watch/1431562_c1_guardfix",
    },
    "1431565.mmaster02": {
        "job_name": "PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3",
        "remote_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq",
        "dest": "auto_harvest_watch/1431565_c3_r3",
    },
}
def log(msg: str) -> None:
    WATCH.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + msg + "\n")
def active_ids() -> set[str]:
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SSH),
                        "-RemoteCommand", "qstat -u pr21vyci", "-TimeoutSeconds", "60"],
                       capture_output=True, text=True)
    ids = set()
    for line in r.stdout.splitlines():
        tok = line.strip().split()
        if tok and tok[0].endswith(".mmaster02"):
            ids.add(tok[0])
    return ids
def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"command failed {cmd}: {r.stderr[-1500:]}")
def main() -> int:
    WATCH.mkdir(parents=True, exist_ok=True)
    log("watcher_started " + json.dumps(sorted(JOBS)))
    done: set[str] = set()
    while len(done) < len(JOBS):
        try:
            act = active_ids()
            for jid, spec in JOBS.items():
                if jid in done:
                    continue
                if jid in act:
                    continue
                # Job no longer active: harvest one-shot and publish evidence.
                dest = ROOT / "results/validation/adaptive_increment_controller_v1" / spec["dest"]
                marker = dest / "harvest_audit.json"
                if not marker.is_file():
                    log(f"harvest_start {jid}")
                    run([sys.executable, str(HARVEST), "--job-id", jid, "--remote-dir", spec["remote_dir"],
                         "--dest-dir", str(dest), "--job-name", spec["job_name"]])
                rel = str(dest.relative_to(ROOT)).replace("\\", "/")
                run(["git", "add", rel])
                r = subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=str(ROOT))
                if r.returncode != 0:
                    msg = (f"Auto-harvest {jid} {spec['job_name']} lightweight evidence\n\n"
                           "Co-authored-by: CommandCodeBot <noreply@commandcode.ai>")
                    run(["git", "commit", "-m", msg])
                    run(["git", "push", "origin", "exp/autonomous-driver-v1"])
                log(f"harvest_published {jid} {rel}")
                done.add(jid)
        except Exception as exc:
            log("watcher_error " + repr(exc))
        if len(done) < len(JOBS):
            time.sleep(300)
    log("watcher_complete")
    return 0
if __name__ == "__main__":
    raise SystemExit(main())
