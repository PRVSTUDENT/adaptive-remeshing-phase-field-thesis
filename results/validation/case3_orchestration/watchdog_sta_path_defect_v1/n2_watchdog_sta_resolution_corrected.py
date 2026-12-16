# -*- coding: utf-8 -*-
"""
n2_watchdog_sta_resolution_corrected.py
======================================
ISOLATED PROPOSAL - NOT DEPLOYED, NOT INTEGRATED.

Corrects one demonstrated defect in the shared execution guard
(n2_execution_guard.py, sha256 e862c18e...):

  OBSERVED (PBS 1428866.mmaster02, 2026-12-16):
    submit_C3_B45K_RIKS_SOLVE.pbs passed
        --work-dir  "${STAGE_DIR}"          (ATTEMPT_DIR/stage)
        --sta-path  "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE.sta"
    Abaqus writes the .sta inside its cwd (STAGE_DIR), so the monitored path
    never existed. parse_unique_accepted_sta_increments() returns [] for a
    missing file, the inactivity timer is never refreshed, and after 7200 s the
    process group is killed although 472+ increments had been accepted.

CORRECTED BEHAVIOUR (this module):
  1. Resolve the STA path deterministically: an existing monitored path wins;
     otherwise a bounded candidate search (monitored path, work-dir basename,
     attempt-dir/job-name fallbacks) is used and the resolution is recorded.
  2. Distinguish STA_MISSING from genuine inactivity. STA absence is its own
     reason (WATCHDOG_STA_UNRESOLVED) after a bounded grace period, so a path
     defect can never masquerade as a numerical stall.
  3. Count only unique accepted (step, inc) keys; duplicates, 'U' attempts and
     rejected attempts do not refresh the timer.
  4. Keep SIGTERM -> SIGKILL process-group escalation and an honest
     descendants_verified_dead record.

The registered 7200 s inactivity threshold is unchanged.
"""

from __future__ import division, print_function

import json
import os
import signal
import subprocess
import sys
import threading
import time


def parse_unique_accepted_sta_increments(sta_path):
    """Return ordered unique accepted (step, inc) keys from Abaqus .sta; duplicates and 'U' ignored."""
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


def resolve_sta_path(monitored_sta_path, work_dir, attempt_id=None, job_name=None):
    """Resolve the real .sta location without guessing beyond bounded candidates.

    Returns (resolved_path_or_None, candidates_checked).
    An existing monitored path always wins so behaviour is unchanged when correct.
    """
    candidates = []
    if monitored_sta_path:
        candidates.append(monitored_sta_path)
    if work_dir:
        base = os.path.basename(monitored_sta_path) if monitored_sta_path else None
        if base:
            candidates.append(os.path.join(work_dir, base))
        if job_name:
            candidates.append(os.path.join(work_dir, job_name + ".sta"))
    if attempt_id and monitored_sta_path:
        # attempt dir is the parent of a nested work dir (e.g. <attempt>/stage)
        attempt_dir = os.path.dirname(os.path.abspath(work_dir))
        candidates.append(os.path.join(attempt_dir, os.path.basename(monitored_sta_path)))

    checked = []
    for cand in candidates:
        norm = os.path.normpath(cand)
        if norm in checked:
            continue
        checked.append(norm)
        if os.path.isfile(norm):
            return norm, checked
    return None, checked


def _kill_process_group_verified(proc):
    """Terminate complete process tree / PGID unconditionally and verify exit."""
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        return True
    try:
        pgid = os.getpgid(proc.pid)
    except Exception:
        pgid = proc.pid
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    t_wait = time.time() + 2.0
    while time.time() < t_wait:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return True
    t_kill = time.time() + 5.0
    while time.time() < t_kill:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


def monitor_with_resolved_sta_watchdog(
    cmd,
    work_dir,
    stdout_log_path,
    sta_path=None,
    inactivity_limit_s=7200.0,
    total_wall_limit_s=28800.0,
    poll_interval_s=2.0,
    sta_missing_grace_s=300.0,
    exec_record_out=None,
    attempt_id=None,
    reservation_id=None,
    job_name=None,
):
    """Run a command with a path-resolved, defect-distinguishing STA watchdog."""
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(stdout_log_path)), exist_ok=True)
    launch_epoch = time.time()
    last_accepted_epoch = launch_epoch
    last_unique_count = 0
    timed_out_reason = None
    terminated_by_watchdog = False
    descendants_dead = True
    resolved_sta = None
    sta_checked = []

    popen_kwargs = dict(
        cwd=work_dir,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if os.name != "nt":
        popen_kwargs["preexec_fn"] = os.setsid

    out_chunks = []
    with open(stdout_log_path, "w", encoding="utf-8", newline="\n") as logf:
        logf.write("# Launch UTC: %s\n# Cmd: %r\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), cmd))
        logf.flush()
        proc = subprocess.Popen(cmd, bufsize=1, universal_newlines=True, errors="replace", **popen_kwargs)

        def _reader():
            for ln in proc.stdout:
                out_chunks.append(ln)
                logf.write(ln)
                logf.flush()

        t_rd = threading.Thread(target=_reader, daemon=True)
        t_rd.start()

        while proc.poll() is None:
            now = time.time()
            if resolved_sta is None:
                resolved_sta, sta_checked = resolve_sta_path(
                    sta_path, work_dir, attempt_id=attempt_id, job_name=job_name
                )
            if resolved_sta is not None:
                uniq = parse_unique_accepted_sta_increments(resolved_sta)
                if len(uniq) > last_unique_count:
                    last_unique_count = len(uniq)
                    last_accepted_epoch = now
                if (now - last_accepted_epoch) > float(inactivity_limit_s):
                    timed_out_reason = "UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.3fs" % float(inactivity_limit_s)
                    break
            elif (now - launch_epoch) > float(sta_missing_grace_s):
                timed_out_reason = "WATCHDOG_STA_UNRESOLVED_AFTER_%.3fs" % float(sta_missing_grace_s)
                break
            if (now - launch_epoch) > float(total_wall_limit_s):
                timed_out_reason = "TOTAL_WALL_LIMIT_EXCEEDED_%.3fs" % float(total_wall_limit_s)
                break
            time.sleep(poll_interval_s)

        if timed_out_reason is not None:
            descendants_dead = _kill_process_group_verified(proc)
            terminated_by_watchdog = True
            logf.write("\n# TERMINATED_BY_WATCHDOG: %s (descendants_dead=%s)\n" % (timed_out_reason, descendants_dead))
            logf.flush()

        t_rd.join(timeout=10.0)
        rc = proc.wait(timeout=15.0) if proc.poll() is None else proc.returncode
    exit_epoch = time.time()

    rec = {
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "pid": int(proc.pid),
        "returncode": int(rc),
        "launch_epoch": float(launch_epoch),
        "exit_epoch": float(exit_epoch),
        "wall_s": float(exit_epoch - launch_epoch),
        "solver_process_exited": bool(proc.poll() is not None),
        "process_tree_terminated": bool(terminated_by_watchdog),
        "descendants_verified_dead": bool(descendants_dead),
        "timed_out_reason": timed_out_reason,
        "monitored_sta_path": os.path.abspath(sta_path) if sta_path else None,
        "resolved_sta_path": resolved_sta,
        "sta_candidates_checked": sta_checked,
        "sta_path_defect_detected": bool(
            sta_path and resolved_sta and os.path.abspath(sta_path) != os.path.abspath(resolved_sta)
        ),
        "unique_accepted_increments_observed": int(len(parse_unique_accepted_sta_increments(resolved_sta))),
        "stdout_log_path": os.path.abspath(stdout_log_path),
        "stdout_sha256": _sha256_file(stdout_log_path),
    }
    if exec_record_out:
        _atomic_write_json(exec_record_out, rec)
    rec["stdout"] = "".join(out_chunks)
    return rec


def _sha256_file(path):
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(1024 * 1024)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _atomic_write_json(path, obj):
    tmp_p = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_p, path)


if __name__ == "__main__":
    rec = monitor_with_resolved_sta_watchdog(
        cmd=[sys.executable, "-c", "print('stub')"],
        work_dir=os.getcwd(),
        stdout_log_path=os.path.join(os.getcwd(), "watchdog_proposal_selftest.log"),
        sta_path=os.path.join(os.getcwd(), "nonexistent.sta"),
        sta_missing_grace_s=1.0,
    )
    print(json.dumps({k: v for k, v in rec.items() if k != "stdout"}, indent=2))
