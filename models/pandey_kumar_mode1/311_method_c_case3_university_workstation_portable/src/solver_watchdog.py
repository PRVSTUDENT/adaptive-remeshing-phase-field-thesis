# -*- coding: utf-8 -*-
"""
solver_watchdog.py (Package 311)
================================
Workstation process monitor closing P309-HPC-WATCHDOG-02, P310-PREFLIGHT-02,
P310-PREFLIGHT-03, and P310-PREFLIGHT-08 on Debian Linux 13.8 (imfd024):
  - Tracks ONLY unique chronological accepted (step, inc) pairs in .sta;
  - Enforces finite wall-time limit on datacheck WITHOUT increment inactivity;
  - Enforces accepted-increment inactivity + finite wall-time on nonlinear solve;
  - Kills complete POSIX PGID on timeout AND probes /proc after BOTH normal exit
    and timeout cleanup so descendants_verified_dead is empirically established.
"""

from __future__ import division, print_function

import datetime
import hashlib
import json
import os
import signal
import subprocess
import threading
import time


def utc_now_iso():
    """Return current UTC ISO-8601 timestamp."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(path):
    """Compute uppercase SHA-256 hex digest for a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def atomic_write_json(path, obj):
    """Persist JSON atomically via temp file + fsync + replace."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    tmp_p = "%s.tmp.%d.%d" % (path, os.getpid(), int(time.time() * 1000) % 1000000)
    with open(tmp_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_p, path)


def parse_unique_accepted_sta_increments(sta_path):
    """
    P309-HPC-WATCHDOG-02: Parse Abaqus .sta file and return unique chronological
    accepted (step, inc) tuples. Duplicate increment rows and rejected 'U' attempts
    never advance the count or reset the inactivity timer.
    """
    if not sta_path or not os.path.isfile(sta_path):
        return []
    seen = set()
    ordered = []
    with open(sta_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            toks = raw.strip().split()
            if len(toks) < 6:
                continue
            if not (toks[0].isdigit() and toks[1].isdigit()):
                continue
            att_tok = toks[2].upper()
            if att_tok.endswith("U") or not att_tok.isdigit():
                continue
            key = (int(toks[0]), int(toks[1]))
            if key not in seen:
                seen.add(key)
                ordered.append(key)
    return ordered


def probe_posix_pgid_survivors(pgid):
    """
    P310-PREFLIGHT-08: Inspect Linux /proc/*/stat (when available) and os.killpg(pgid, 0)
    to verify whether any non-zombie descendant process remains alive in pgid.
    Returns dict with 'verified_dead', 'alive_pids', and 'probe_method'.
    """
    if os.name == "nt":
        return {"verified_dead": False, "alive_pids": [], "probe_method": "windows_unsupported"}

    alive_proc_pids = []
    proc_root = "/proc"
    if os.path.isdir(proc_root):
        for name in os.listdir(proc_root):
            if not name.isdigit():
                continue
            stat_p = os.path.join(proc_root, name, "stat")
            try:
                with open(stat_p, "r", encoding="utf-8", errors="replace") as sf:
                    txt = sf.read().strip()
                rp = txt.rfind(")")
                if rp < 0:
                    continue
                after = txt[rp + 2:].split()
                if len(after) < 3:
                    continue
                state = after[0]
                p_pgid = int(after[2])
                if p_pgid == int(pgid) and state != "Z":
                    alive_proc_pids.append(int(name))
            except OSError:
                continue
        return {
            "verified_dead": len(alive_proc_pids) == 0,
            "alive_pids": sorted(alive_proc_pids),
            "probe_method": "linux_proc_pgid_scan",
        }

    # Non-Linux POSIX fallback via killpg(pgid, 0)
    try:
        os.killpg(int(pgid), 0)
        return {"verified_dead": False, "alive_pids": [int(pgid)], "probe_method": "posix_killpg_zero"}
    except ProcessLookupError:
        return {"verified_dead": True, "alive_pids": [], "probe_method": "posix_killpg_zero"}
    except PermissionError:
        return {"verified_dead": False, "alive_pids": [int(pgid)], "probe_method": "posix_killpg_zero"}


def terminate_pgid_and_verify_dead(proc, pgid, term_wait_s=2.0, kill_wait_s=5.0):
    """
    P309-HPC-WATCHDOG-02 & P310-PREFLIGHT-08: Unconditionally send SIGTERM then
    SIGKILL to the entire process group (regardless of parent exit state) and probe
    survivors afterward.
    """
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
            )
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        return {"verified_dead": proc.poll() is not None, "alive_pids": [], "probe_method": "windows_taskkill"}

    try:
        os.killpg(int(pgid), signal.SIGTERM)
    except ProcessLookupError:
        pass
    t_end = time.time() + float(term_wait_s)
    while time.time() < t_end:
        probe = probe_posix_pgid_survivors(pgid)
        if probe["verified_dead"]:
            return probe
        time.sleep(0.1)

    try:
        os.killpg(int(pgid), signal.SIGKILL)
    except ProcessLookupError:
        pass
    t_kill = time.time() + float(kill_wait_s)
    probe = probe_posix_pgid_survivors(pgid)
    while not probe["verified_dead"] and time.time() < t_kill:
        time.sleep(0.05)
        probe = probe_posix_pgid_survivors(pgid)
    return probe


def run_monitored_command(
    cmd,
    work_dir,
    stdout_log_path,
    sta_path=None,
    inactivity_limit_s=7200.0,
    total_wall_limit_s=28800.0,
    poll_interval_s=2.0,
    enforce_accepted_increment_watchdog=True,
    exec_record_out=None,
    attempt_id=None,
    reservation_id=None,
    step_key=None,
    extra_metadata=None,
):
    """
    Execute cmd inside an isolated session/PGID, stream stdout line-by-line, monitor
    unique accepted (step, inc) rows or finite wall-time limit, verify descendant death
    after completion or termination, and write a complete P310-PREFLIGHT-02 record.
    """
    work_abs = os.path.abspath(work_dir)
    os.makedirs(work_abs, exist_ok=True)
    log_abs = os.path.abspath(stdout_log_path)
    os.makedirs(os.path.dirname(log_abs), exist_ok=True)

    launch_utc = utc_now_iso()
    launch_epoch = time.time()
    last_accepted_epoch = launch_epoch
    last_unique_count = 0
    timed_out_reason = None
    terminated_by_watchdog = False

    popen_kwargs = dict(
        cwd=work_abs,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if os.name != "nt":
        popen_kwargs["preexec_fn"] = os.setsid

    out_chunks = []
    with open(log_abs, "w", encoding="utf-8", newline="\n") as logf:
        logf.write("# Launch UTC: %s\n# Attempt ID: %s\n# Reservation ID: %s\n# Cmd: %r\n" % (
            launch_utc, attempt_id, reservation_id, cmd
        ))
        logf.flush()
        proc = subprocess.Popen(cmd, bufsize=1, universal_newlines=True, errors="replace", **popen_kwargs)
        if os.name != "nt":
            try:
                pgid = os.getpgid(proc.pid)
            except Exception:
                pgid = proc.pid
        else:
            pgid = proc.pid

        def _reader():
            for ln in proc.stdout:
                out_chunks.append(ln)
                logf.write(ln)
                logf.flush()

        t_rd = threading.Thread(target=_reader, daemon=True)
        t_rd.start()

        while proc.poll() is None:
            now = time.time()
            if enforce_accepted_increment_watchdog:
                uniq = parse_unique_accepted_sta_increments(sta_path)
                if len(uniq) > last_unique_count:
                    last_unique_count = len(uniq)
                    last_accepted_epoch = now
                if (now - last_accepted_epoch) > float(inactivity_limit_s):
                    timed_out_reason = "UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.0fs" % float(inactivity_limit_s)
                    break
            if (now - launch_epoch) > float(total_wall_limit_s):
                timed_out_reason = "TOTAL_WALL_LIMIT_EXCEEDED_%.0fs" % float(total_wall_limit_s)
                break
            time.sleep(float(poll_interval_s))

        if timed_out_reason is not None:
            probe = terminate_pgid_and_verify_dead(proc, pgid)
            terminated_by_watchdog = True
            logf.write("\n# TERMINATED_BY_WATCHDOG: %s (descendants_probe=%r)\n" % (timed_out_reason, probe))
            logf.flush()

        t_rd.join(timeout=15.0)
        rc = proc.wait(timeout=15.0) if proc.poll() is None else proc.returncode

        if timed_out_reason is None:
            # P310-PREFLIGHT-08: Verify PGID is clean even after ordinary exit.
            time.sleep(0.1)
            probe = probe_posix_pgid_survivors(pgid)
            if os.name == "nt":
                probe = {
                    "verified_dead": bool(proc.poll() is not None),
                    "alive_pids": [],
                    "probe_method": "windows_proc_poll",
                }
            logf.write("\n# EXIT_POST_PROBE: rc=%d descendants_probe=%r\n" % (int(rc), probe))
            logf.flush()

    exit_epoch = time.time()
    exit_utc = utc_now_iso()
    uniq_final = parse_unique_accepted_sta_increments(sta_path)

    rec = {
        "schema": "WORKSTATION_EXECUTION_RECORD_V1",
        "step_key": step_key,
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "attempt_dir": work_abs,
        "pid": int(proc.pid),
        "pgid": int(pgid),
        "returncode": int(rc),
        "launch_utc": launch_utc,
        "exit_utc": exit_utc,
        "launch_epoch": float(launch_epoch),
        "exit_epoch": float(exit_epoch),
        "wall_s": float(exit_epoch - launch_epoch),
        "solver_process_exited": bool(proc.poll() is not None),
        "process_tree_terminated": bool(terminated_by_watchdog),
        "enforce_accepted_increment_watchdog": bool(enforce_accepted_increment_watchdog),
        "inactivity_limit_s": float(inactivity_limit_s) if enforce_accepted_increment_watchdog else None,
        "total_wall_limit_s": float(total_wall_limit_s),
        "descendants_verified_dead": bool(probe.get("verified_dead")),
        "descendants_probe": probe,
        "timed_out_reason": timed_out_reason,
        "unique_accepted_increments_observed": int(len(uniq_final)),
        "stdout_log_path": log_abs,
        "stdout_sha256": compute_sha256(log_abs),
    }
    if extra_metadata:
        rec["extra_metadata"] = dict(extra_metadata)
    if exec_record_out:
        atomic_write_json(exec_record_out, rec)
    rec["stdout"] = "".join(out_chunks)
    return rec
