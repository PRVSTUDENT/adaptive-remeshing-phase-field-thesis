# -*- coding: utf-8 -*-
"""
n2_execution_guard.py (Package 312 R1)
======================================
Self-contained HPC execution guard bundled into n2_package/ for Compute Cluster 2019:
  1. Unique-accepted-increment inactivity watchdog (7200 s) + walltime guard with
     full process-group SIGTERM/SIGKILL escalation and exec-record JSON output.
  2. Strict datacheck verifier binding executed attempt .inp / .for / .dat / .msg /
     stdout / exec_record SHA-256s, freshness, and TU Bergakademie Freiberg license
     attribution into N2_DATACHECK_RECEIPT.json.
  3. Solve-precondition verifier reopening and rehashing all datacheck receipt
     artifacts plus verifying reservation_id, dc_job, manifest_sha256, and solve
     attempt .inp / .for SHA-256s before launching Abaqus.

D4 CORRECTION (METHOD_C_SHARED_WATCHDOG_STA_BINDING_CORRECTION_V1)
=================================================================
ISOLATED PROPOSAL - NOT DEPLOYED.  Base: n2_execution_guard.py
sha256 E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21.
Only the status-stream binding/monitoring path and the exec record changed; the
datacheck verifier, solve-precondition verifier, their CLI subcommands and the
predecessor-authentication functions are preserved byte-for-byte.

  D4-F01  The authoritative status path is DERIVED from the authenticated attempt
          working directory and job identity (work_dir/<job>.sta) instead of
          preferring whichever configured path happens to exist.  Every candidate
          is classified (absent / unreadable / stale / foreign job / outside the
          attempt / conflicting) and ambiguous or mismatched candidates are
          REJECTED, never silently preferred.  The binding is locked once resolved.
  D4-F02  No new premature-termination criterion.  There is no missing-file grace
          period: while the status stream has never been resolved the 7200 s
          accepted-increment inactivity limit does not apply (it is defined on
          accepted increments); only the registered 28500 s wall limit bounds the
          startup/compilation phase.  The 7200 s inactivity limit is unchanged and
          still applies to the accepted-increment clock.
  D4-F03  Missing, unreadable, replaced/truncated and genuinely inactive streams
          are distinguished (separate state history; the termination reason names
          the stream defect AND the inactivity limit).
  D4-F04  This is the production guard CLI itself (run-watchdog / verify-datacheck /
          verify-solve-precondition), with the predecessor-authentication functions
          and the datacheck exec-record contract preserved.
  D4-F05  The Windows process-tree branch reports verified termination only when the
          root process exited, taskkill succeeded AND every pre-kill descendant is
          confirmed gone; otherwise descendants_verified_dead is False.
  D4-F06  A zero solver exit without terminal STA evidence is classified
          UNPROVEN_EXIT_WITHOUT_TERMINAL_STA_EVIDENCE (solve_success False), never as
          a successful solve.  --require-terminal-sta-evidence makes the CLI fail in
          that case; without the flag the historical exit-code contract is unchanged.
"""

from __future__ import division, print_function

import argparse
import datetime
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time


def utc_now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(1024 * 1024)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_p = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_p, path)


def parse_unique_accepted_sta_increments(sta_path):
    """Return ordered unique accepted (step, inc) keys from Abaqus .sta; duplicates and 'U' ignored.

    Unchanged parsing contract (D4-F04): only rows with a numeric step, a numeric
    increment and a numeric (non-'U') attempt token are accepted; the first
    occurrence of a (step, inc) key wins, so duplicates and rejected attempts can
    never refresh the accepted-increment clock.
    """
    return [row[0] for row in parse_accepted_sta_rows(sta_path)["rows"]]


TERMINAL_STA_MARKERS = {
    "COMPLETED_SUCCESSFULLY": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY",
    "TERMINATED_WITH_ERROR": "THE ANALYSIS HAS TERMINATED WITH ERROR",
    "NOT_COMPLETED": "THE ANALYSIS HAS NOT COMPLETED",
    "ABAQUS_ERROR": "ABAQUS ERROR",
}


def _read_status_stream(sta_path):
    """Read a status stream once; classify it instead of collapsing every failure to 'no data'.

    Returns a dict with state in {MISSING, UNREADABLE, EMPTY, READABLE} plus the
    exact errno for an unreadable stream (D4-F03).
    """
    if not sta_path:
        return {"state": "MISSING", "errno": None, "errno_name": None, "size": None, "sha256": None, "text": ""}
    if not os.path.exists(sta_path):
        return {"state": "MISSING", "errno": None, "errno_name": None, "size": None, "sha256": None, "text": ""}
    if os.path.isdir(sta_path):
        return {"state": "UNREADABLE", "errno": None, "errno_name": "EISDIR", "size": None, "sha256": None, "text": ""}
    try:
        with open(sta_path, "rb") as fh:
            raw = fh.read()
    except OSError as exc:
        return {
            "state": "UNREADABLE",
            "errno": int(exc.errno) if exc.errno is not None else None,
            "errno_name": errno.errorcode.get(exc.errno, "UNKNOWN") if exc.errno is not None else type(exc).__name__,
            "size": None,
            "sha256": None,
            "text": "",
        }
    text = raw.decode("utf-8", "replace")
    return {
        "state": "READABLE" if raw else "EMPTY",
        "errno": None,
        "errno_name": None,
        "size": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "text": text,
    }


def _parse_rows_from_text(text):
    """Split one STA text snapshot into unique accepted rows and terminal evidence.

    Duplicate (step, inc) keys and 'U' (rejected) attempts are dropped, so they can
    never refresh the accepted-increment clock (D4-F01 requirement 5).
    """
    seen = set()
    rows = []
    for raw in text.splitlines():
        toks = raw.strip().split()
        if len(toks) < 6:
            continue
        if not (toks[0].isdigit() and toks[1].isdigit()):
            continue
        att_tok = toks[2].upper()
        if att_tok.endswith("U") or not att_tok.isdigit():
            continue
        key = (int(toks[0]), int(toks[1]))
        if key in seen:
            continue
        seen.add(key)
        rows.append((key, att_tok))
    terminal = dict((name, marker in text) for name, marker in TERMINAL_STA_MARKERS.items())
    return rows, terminal


def parse_accepted_sta_rows(sta_path):
    """Parse one status stream snapshot; separates accepted increments from terminal evidence.

    Returns {"state", "errno", ..., "rows": [(key, attempt_token)], "unique_count",
    "terminal": {marker: bool}, "completed_successfully": bool, "max_key"}.
    A missing/unreadable/empty stream yields zero rows and no terminal evidence;
    it is never interpreted as a successful solve (D4-F03, D4-F06).
    """
    snap = _read_status_stream(sta_path)
    rows, terminal = _parse_rows_from_text(snap["text"])
    snap.update(
        {
            "rows": rows,
            "unique_count": len(rows),
            "terminal": terminal,
            "completed_successfully": bool(terminal["COMPLETED_SUCCESSFULLY"]),
            "max_key": rows[-1][0] if rows else None,
        }
    )
    snap.pop("text", None)
    return snap


def _attempt_roots(attempt_id, work_dir):
    """Return the attempt directory roots implied by the attempt identity and the working dir.

    attempt_id is an IDENTITY (e.g. 'c3b45k_riks_solve_1428866.mmaster02'), not a
    path, so it is matched against work_dir and its ancestors by basename.  An
    absolute attempt path is honoured only when it really is an ancestor of
    work_dir.  work_dir itself is always the innermost root.
    """
    roots = []
    wd = os.path.abspath(work_dir) if work_dir else None
    if not wd:
        return roots
    want = os.path.normcase(str(attempt_id or "").strip())
    cur = wd
    for _ in range(6):
        roots.append(cur)
        if want and os.path.normcase(os.path.basename(cur)) == want:
            break
        parent = os.path.dirname(cur)
        if not parent or parent == cur:
            break
        cur = parent
    return roots


def _attempt_root(attempt_id, work_dir):
    """Outermost authenticated attempt root (the directory named like attempt_id when found)."""
    roots = _attempt_roots(attempt_id, work_dir)
    return roots[-1] if roots else None


def _inside(path, roots):
    p = os.path.normcase(os.path.abspath(path))
    for r in roots:
        rn = os.path.normcase(os.path.abspath(r))
        if p == rn or p.startswith(rn + os.sep):
            return True
    return False


def _classify_stream_freshness(sta_path, launch_epoch, row_count):
    """Classify a readable stream as FRESH / STALE_UNCHANGED_SINCE_LAUNCH / UNKNOWN.

    D4-F01 freshness rule: a stream whose mtime predates the launch epoch by more
    than STALE_MTIME_TOLERANCE_S AND whose content carries no accepted row is a
    leftover from an earlier attempt and must not be adopted as this attempt's
    authoritative stream.  A file with accepted rows is never rejected purely on
    mtime (clock skew / copied files would otherwise kill a progressing solve).
    """
    if not sta_path or not os.path.isfile(sta_path):
        return "UNKNOWN", None
    try:
        mtime = os.path.getmtime(sta_path)
    except OSError:
        return "UNKNOWN", None
    if launch_epoch is None:
        return "UNKNOWN", mtime
    if mtime < (float(launch_epoch) - STALE_MTIME_TOLERANCE_S) and row_count == 0:
        return "STALE_UNCHANGED_SINCE_LAUNCH", mtime
    return "FRESH", mtime


STALE_MTIME_TOLERANCE_S = 1.0


def resolve_authoritative_sta_path(work_dir, job_name, sta_path=None, attempt_id=None, launch_epoch=None):
    """Derive the authoritative STA path from the attempt working dir and job identity.

    D4-F01: the authoritative location is work_dir/<job_name>.sta because Abaqus
    writes its .sta into its own working directory.  Every supplied candidate is
    validated (inside this attempt, matching job identity, readable, fresh) and is
    only accepted when it names exactly the authoritative file.  A stale file in a
    parent directory, a foreign job's file, or multiple conflicting candidates are
    REJECTED with an explicit reason; they never win by appearing first.

    Returns {"resolved_path", "authoritative_path", "status", "reasons", "freshness",
             "candidates": [{"path", "roles", "exists", "inside_attempt", "job_match",
                             "state", "size", "sha256", "max_key", "mtime",
                             "freshness", "verdict"}]}.
    status is RESOLVED, ABSENT or REJECTED.
    """
    reasons = []
    wd = os.path.abspath(work_dir) if work_dir else None
    job = str(job_name or "").strip()
    if not wd:
        reasons.append("MISSING_WORK_DIR: no attempt working directory was supplied")
        return {
            "resolved_path": None,
            "authoritative_path": None,
            "status": "REJECTED",
            "reasons": reasons,
            "freshness": None,
            "candidates": [],
        }
    if not job:
        reasons.append("MISSING_JOB_IDENTITY: no job name was supplied to bind the status stream")
        return {
            "resolved_path": None,
            "authoritative_path": None,
            "status": "REJECTED",
            "reasons": reasons,
            "freshness": None,
            "candidates": [],
        }
    if job.lower().endswith(".sta"):
        job = job[: -len(".sta")]
    authoritative = os.path.normpath(os.path.join(wd, job + ".sta"))
    roots = _attempt_roots(attempt_id, wd)

    cand_specs = [("AUTHORITATIVE", authoritative)]
    if sta_path:
        cand_specs.append(("CONFIGURED", os.path.normpath(os.path.abspath(sta_path))))
    attempt_root = _attempt_root(attempt_id, wd)
    if attempt_root and os.path.normcase(attempt_root) != os.path.normcase(wd):
        cand_specs.append(("ATTEMPT_ROOT_DERIVED", os.path.normpath(os.path.join(attempt_root, job + ".sta"))))

    candidates = []
    seen = set()
    for role, path in cand_specs:
        keyp = os.path.normcase(path)
        if keyp in seen:
            for c in candidates:
                if os.path.normcase(c["path"]) == keyp and role not in c["roles"]:
                    c["roles"].append(role)
            continue
        seen.add(keyp)
        snap = parse_accepted_sta_rows(path)
        freshness, mtime = _classify_stream_freshness(path, launch_epoch, snap["unique_count"])
        job_match = os.path.normcase(os.path.basename(path)) == os.path.normcase(job + ".sta")
        inside = _inside(path, roots)
        exists = snap["state"] != "MISSING"
        verdict = []
        if not inside:
            verdict.append("OUTSIDE_ATTEMPT")
        if not job_match:
            verdict.append("FOREIGN_JOB_IDENTITY")
        if snap["state"] == "MISSING":
            verdict.append("ABSENT")
        elif snap["state"] in ("UNREADABLE", "EMPTY"):
            verdict.append(snap["state"])
        if exists and freshness == "STALE_UNCHANGED_SINCE_LAUNCH":
            verdict.append("STALE")
        candidates.append(
            {
                "path": path,
                "roles": [role],
                "exists": bool(exists),
                "inside_attempt": bool(inside),
                "job_match": bool(job_match),
                "state": snap["state"],
                "errno": snap["errno"],
                "errno_name": snap["errno_name"],
                "size": snap["size"],
                "sha256": snap["sha256"],
                "max_key": list(snap["max_key"]) if snap["max_key"] else None,
                "unique_count": int(snap["unique_count"]),
                "mtime": mtime,
                "freshness": freshness,
                "verdict": verdict,
            }
        )

    auth_cand = next(c for c in candidates if "AUTHORITATIVE" in c["roles"])
    competing = [
        c
        for c in candidates
        if "AUTHORITATIVE" not in c["roles"]
        and c["exists"]
        and os.path.normcase(c["path"]) != os.path.normcase(authoritative)
    ]
    for c in competing:
        # D4-F01: a competing candidate is never preferred; the authoritative stream wins.
        if "CONFLICTING_CANDIDATE" not in c["verdict"]:
            c["verdict"].append("CONFLICTING_CANDIDATE")
        reasons.append(
            "COMPETING_STA_CANDIDATE_REJECTED: %s (roles=%s, state=%s, freshness=%s, size=%r, sha256=%r, max_key=%r) is not the authoritative %s"
            % (
                c["path"],
                ",".join(c["roles"]),
                c["state"],
                c["freshness"],
                c["size"],
                c["sha256"],
                c["max_key"],
                authoritative,
            )
        )
    for c in candidates:
        if "OUTSIDE_ATTEMPT" in c["verdict"]:
            reasons.append("CANDIDATE_OUTSIDE_ATTEMPT: %s is not inside %r" % (c["path"], roots))
        if "FOREIGN_JOB_IDENTITY" in c["verdict"]:
            reasons.append("CANDIDATE_FOREIGN_JOB: %s does not match job identity %r" % (c["path"], job))
        if "STALE" in c["verdict"]:
            reasons.append(
                "CANDIDATE_STALE: %s (mtime=%r < launch_epoch-%ss, 0 accepted rows)"
                % (c["path"], c["mtime"], STALE_MTIME_TOLERANCE_S)
            )

    # A candidate is TRUSTED only when it is readable, fresh, inside this attempt and
    # inside the solver's own working directory.  Anything else is never adopted.
    wd_norm = os.path.normcase(os.path.abspath(wd))

    def _trusted(c):
        return bool(
            c["state"] == "READABLE"
            and c["freshness"] != "STALE_UNCHANGED_SINCE_LAUNCH"
            and c["inside_attempt"]
            and os.path.normcase(os.path.dirname(os.path.abspath(c["path"]))) == wd_norm
        )

    trusted = [c for c in candidates if _trusted(c)]
    other_trusted = [c for c in trusted if "AUTHORITATIVE" not in c["roles"]]
    base = {"authoritative_path": authoritative, "candidates": candidates}
    if _trusted(auth_cand) and not other_trusted:
        return dict(base, resolved_path=authoritative, status="RESOLVED", reasons=reasons, freshness=auth_cand["freshness"], binding_role="AUTHORITATIVE")
    if _trusted(auth_cand) and other_trusted:
        for c in other_trusted:
            c["verdict"].append("AMBIGUOUS")
        return dict(
            base,
            resolved_path=None,
            status="REJECTED",
            reasons=reasons
            + [
                "AMBIGUOUS_STA_BINDING: %d readable fresh status streams exist in %s (%s); none is selected"
                % (len(trusted), wd, ", ".join(os.path.basename(c["path"]) for c in trusted))
            ],
            freshness=auth_cand["freshness"],
        )
    if auth_cand["state"] == "READABLE":
        # Exists but stale or unreadable: never adopted, and never silently ignored.
        return dict(
            base,
            resolved_path=None,
            status="REJECTED",
            reasons=reasons
            + [
                "AUTHORITATIVE_STA_NOT_TRUSTWORTHY: %s (state=%s freshness=%s inside_attempt=%s)"
                % (authoritative, auth_cand["state"], auth_cand["freshness"], auth_cand["inside_attempt"])
            ],
            freshness=auth_cand["freshness"],
        )
    if auth_cand["state"] in ("UNREADABLE", "EMPTY"):
        return dict(
            base,
            resolved_path=None,
            status="REJECTED",
            reasons=reasons + ["AUTHORITATIVE_STA_%s: %s" % (auth_cand["state"], authoritative)],
            freshness=auth_cand["freshness"],
        )
    # Authoritative stream not created yet (normal during input processing).
    # A differently located/named stream is NEVER adopted in its place: it is
    # reported and the binding stays unresolved, which can never terminate the
    # solve (D4-F02) but is fully auditable (D4-F01).
    if competing:
        return dict(
            base,
            resolved_path=None,
            status="REJECTED",
            reasons=reasons
            + [
                "AUTHORITATIVE_STA_ABSENT_BUT_COMPETING_STREAM_PRESENT: expected %s; %d other stream(s) exist and none is adopted"
                % (authoritative, len(competing))
            ],
            freshness=None,
        )
    return dict(base, resolved_path=None, status="ABSENT", reasons=reasons, freshness=None)


def _pid_alive(pid):
    """True when the OS still reports the pid (read-only probe, never raises)."""
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["tasklist", "/FI", "PID eq %d" % int(pid), "/NH", "/FO", "CSV"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=10,
                text=True,
            )
            return ('"%d"' % int(pid)) in (out.stdout or "")
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False


def _snapshot_descendants_windows(root_pid):
    """Best-effort descendant PID snapshot for a Windows process tree.

    D4-F05: verification needs a pre-kill snapshot.  Returns (pids_or_None, method).
    pids is None when the tree cannot be enumerated, which is reported honestly as
    'not verified' instead of being treated as dead.
    """
    root = int(root_pid)
    rows = None
    method = None
    try:
        out = subprocess.run(
            ["wmic", "process", "get", "ProcessId,ParentProcessId", "/FORMAT:CSV"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=15,
            text=True,
        )
        if out.returncode == 0 and out.stdout:
            rows = out.stdout.splitlines()
            method = "wmic"
    except Exception:
        rows = None
    if rows is None:
        try:
            ps = (
                "Get-CimInstance Win32_Process | "
                "ForEach-Object { \"$($_.ProcessId),$($_.ParentProcessId)\" }"
            )
            out = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=30,
                text=True,
            )
            if out.returncode == 0 and out.stdout:
                rows = out.stdout.splitlines()
                method = "powershell_cim"
        except Exception:
            rows = None
    if rows is None:
        return None, "unavailable"
    children = {}
    for line in rows:
        toks = [t.strip().strip('"') for t in line.split(",")]
        if len(toks) < 2 or not toks[0].isdigit() or not toks[1].isdigit():
            continue
        children.setdefault(int(toks[1]), []).append(int(toks[0]))
    pids = []
    stack = [root]
    seen = set()
    while stack:
        cur = stack.pop()
        for child in children.get(cur, []):
            if child not in seen:
                seen.add(child)
                pids.append(child)
                stack.append(child)
    return pids, method


def _kill_process_group_verified(proc, details=None):
    """Terminate complete process tree / PGID and return ONLY verified termination.

    D4-F05: on Windows the previous implementation returned True unconditionally.
    This one returns True only when taskkill reported success, the root process has
    exited, and every pre-kill descendant is confirmed gone.  Unverifiable
    termination is reported as False (never assumed).
    """
    det = {} if details is None else details

    def _finish(value):
        det["verified"] = bool(value)
        return bool(value)

    if os.name == "nt":
        snapshot, method = _snapshot_descendants_windows(proc.pid)
        det["snapshot_method"] = method
        det["descendant_pids_snapshot"] = snapshot
        tkill_rc = None
        try:
            res = subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=15,
            )
            tkill_rc = int(res.returncode)
        except Exception as exc:  # noqa: BLE001 - reported, never assumed
            det["taskkill_error"] = "%s: %s" % (type(exc).__name__, exc)
            try:
                proc.kill()
            except Exception:
                pass
        det["taskkill_returncode"] = tkill_rc
        root_exited = False
        try:
            proc.wait(timeout=15)
            root_exited = proc.poll() is not None
        except Exception:
            root_exited = proc.poll() is not None
        det["root_process_exited"] = bool(root_exited)
        if snapshot is None:
            det["surviving_descendants"] = None
            det["reason"] = "descendant enumeration unavailable; termination not verified"
            return _finish(False)
        survivors = [p for p in snapshot if _pid_alive(p)]
        det["surviving_descendants"] = survivors
        verified = bool(tkill_rc == 0 and root_exited and not survivors)
        if not verified:
            det["reason"] = "taskkill_rc=%r root_exited=%r survivors=%r" % (tkill_rc, root_exited, survivors)
        return _finish(verified)

    pgid = None
    try:
        pgid = os.getpgid(proc.pid)
    except Exception:
        pgid = proc.pid
    det["pgid"] = int(pgid)
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        det["reason"] = "process group already gone at SIGTERM"
        return _finish(True)
    t_wait = time.time() + 2.0
    while time.time() < t_wait:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return _finish(True)
        time.sleep(0.1)
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        return _finish(True)
    t_kill = time.time() + 5.0
    while time.time() < t_kill:
        try:
            os.killpg(pgid, 0)
        except ProcessLookupError:
            return _finish(True)
        time.sleep(0.05)
    det["reason"] = "process group still alive after SIGKILL"
    return _finish(False)


def monitor_hpc_command_with_unique_increment_watchdog(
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
    job_name=None,
    require_terminal_sta_evidence=False,
):
    """Run command with accepted-increment inactivity watchdog and walltime cap.

    D4 correction: the STA stream is BOUND to the authenticated attempt working
    directory and job identity, every stream state is distinguished, and the
    registered 7200 s inactivity / 28500 s wall limits are unchanged.
    """
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(stdout_log_path)), exist_ok=True)
    launch_epoch = time.time()
    last_accepted_epoch = launch_epoch
    last_unique_count = 0
    high_water = 0
    prev_keys = set()
    timed_out_reason = None
    terminated_by_watchdog = False
    descendants_dead = True
    termination_details = {}
    binding = None
    bound_path = None
    bound_real = None
    bound_identity = None
    baseline_count = None
    last_snapshot_sha = None
    last_snapshot_size = None
    last_row_key = None
    stream_counts = {}
    stream_events = []
    defect_states = []
    replaced_count = 0

    def _note(state, detail=None, epoch=None):
        stream_counts[state] = stream_counts.get(state, 0) + 1
        if state not in ("READABLE_PROGRESSING", "READABLE_STALLED", "ABSENT_BEFORE_BINDING"):
            if state not in defect_states:
                defect_states.append(state)
        if len(stream_events) < 64:
            ev = {"epoch": float(epoch if epoch is not None else time.time()), "state": state}
            if detail:
                ev.update(detail)
            stream_events.append(ev)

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
        logf.write("# Launch UTC: %s\n# Cmd: %r\n" % (utc_now_iso(), cmd))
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
            if enforce_accepted_increment_watchdog:
                if binding is None or binding.get("status") != "RESOLVED":
                    # Re-attempt the binding on every poll: the STA is normally created
                    # after input processing, which may legitimately take a long time.
                    binding = resolve_authoritative_sta_path(
                        work_dir=work_dir,
                        job_name=job_name,
                        sta_path=sta_path,
                        attempt_id=attempt_id,
                        launch_epoch=launch_epoch,
                    )
                    if binding["status"] == "RESOLVED":
                        bound_path = binding["resolved_path"]
                        snap0 = parse_accepted_sta_rows(bound_path)
                        baseline_count = int(snap0["unique_count"])
                        high_water = baseline_count
                        last_unique_count = baseline_count
                        prev_keys = set(k for k, _ in snap0["rows"])
                        last_row_key = snap0["max_key"]
                        last_snapshot_sha = snap0["sha256"]
                        last_snapshot_size = snap0["size"]
                        bound_identity = (snap0["sha256"], snap0["size"])
                        # The accepted-increment clock starts when the stream first
                        # becomes observable: before that there is no accepted increment
                        # to be inactive on, and no new termination criterion is added
                        # (D4-F02).  The registered 7200 s limit applies from here on.
                        last_accepted_epoch = now
                        _note(
                            "BOUND",
                            {
                                "path": bound_path,
                                "freshness": binding.get("freshness"),
                                "baseline_unique_count": baseline_count,
                                "last_increment": list(last_row_key) if last_row_key else None,
                            },
                            now,
                        )
                        logf.write(
                            "\n# STA_BINDING_RESOLVED: %s (freshness=%s baseline=%d)\n"
                            % (bound_path, binding.get("freshness"), baseline_count)
                        )
                        logf.flush()
                    else:
                        _note(
                            "ABSENT_BEFORE_BINDING" if binding["status"] == "ABSENT" else "BINDING_" + binding["status"],
                            {"reasons": binding["reasons"][:4]},
                            now,
                        )
                        if binding["status"] == "REJECTED" and stream_counts.get("BINDING_REJECTED") == 1:
                            logf.write("\n# STA_BINDING_REJECTED: %s\n" % "; ".join(binding["reasons"]))
                            logf.flush()
                else:
                    snap = parse_accepted_sta_rows(bound_path)
                    state = snap["state"]
                    if state == "READABLE":
                        keys = set(k for k, _ in snap["rows"])
                        identity = (snap["sha256"], snap["size"])
                        superset = prev_keys.issubset(keys)
                        if bound_identity is not None and identity != bound_identity and not superset:
                            # A replaced/truncated stream is NOT progress and NOT inactivity.
                            replaced_count += 1
                            _note(
                                "READABLE_REPLACED_OR_TRUNCATED",
                                {
                                    "size": snap["size"],
                                    "previous_size": last_snapshot_size,
                                    "unique_count": snap["unique_count"],
                                    "high_water": high_water,
                                },
                                now,
                            )
                        elif snap["unique_count"] > high_water and superset:
                            high_water = int(snap["unique_count"])
                            last_unique_count = high_water
                            last_accepted_epoch = now
                            prev_keys = keys
                            last_row_key = snap["max_key"]
                            _note("READABLE_PROGRESSING", {"unique_count": high_water, "last_increment": list(last_row_key)}, now)
                        else:
                            _note("READABLE_STALLED", {"unique_count": snap["unique_count"], "high_water": high_water}, now)
                        last_snapshot_sha = snap["sha256"]
                        last_snapshot_size = snap["size"]
                        bound_identity = identity
                    elif state == "MISSING":
                        _note("MISSING_AFTER_RESOLUTION", {"path": bound_path}, now)
                    elif state == "UNREADABLE":
                        _note("UNREADABLE", {"errno": snap["errno"], "errno_name": snap["errno_name"]}, now)
                    else:
                        _note("EMPTY", {"path": bound_path}, now)
                # D4-F02: before the stream is bound no accepted increment exists, so the
                # accepted-increment inactivity limit is not yet defined; only the
                # registered wall limit bounds startup/compilation/input processing.
                if binding is not None and binding.get("status") == "RESOLVED" and (now - last_accepted_epoch) > float(inactivity_limit_s):
                    timed_out_reason = "UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.3fs" % float(inactivity_limit_s)
                    prefix = []
                    if stream_counts.get("MISSING_AFTER_RESOLUTION"):
                        prefix.append("STA_MISSING_AFTER_RESOLUTION")
                    if stream_counts.get("UNREADABLE"):
                        prefix.append("STA_UNREADABLE")
                    if replaced_count:
                        prefix.append("STA_REPLACED_OR_TRUNCATED")
                    if prefix:
                        timed_out_reason = "%s__%s" % ("+".join(prefix), timed_out_reason)
                    break
            if (now - launch_epoch) > float(total_wall_limit_s):
                timed_out_reason = "TOTAL_WALL_LIMIT_EXCEEDED_%.3fs" % float(total_wall_limit_s)
                break
            time.sleep(poll_interval_s)

        if timed_out_reason is not None:
            descendants_dead = _kill_process_group_verified(proc, details=termination_details)
            terminated_by_watchdog = True
            logf.write("\n# TERMINATED_BY_WATCHDOG: %s (descendants_dead=%s)\n" % (timed_out_reason, descendants_dead))
            logf.flush()

        t_rd.join(timeout=10.0)
        try:
            rc = proc.wait(timeout=15.0) if proc.poll() is None else proc.returncode
        except subprocess.TimeoutExpired:
            rc = -9
    exit_epoch = time.time()
    solver_exited = proc.poll() is not None

    final_snap = parse_accepted_sta_rows(bound_path) if bound_path else None
    final_count = int(final_snap["unique_count"]) if final_snap else int(high_water)
    terminal = final_snap["terminal"] if final_snap else dict((k, False) for k in TERMINAL_STA_MARKERS)
    completed_ok = bool(final_snap["completed_successfully"]) if final_snap else False
    if timed_out_reason is not None:
        success_class = "TERMINATED_BY_WATCHDOG"
    elif rc == 0 and completed_ok:
        success_class = "SOLVE_COMPLETED_SUCCESSFULLY"
    elif rc == 0:
        success_class = "UNPROVEN_EXIT_WITHOUT_TERMINAL_STA_EVIDENCE"
    else:
        success_class = "SOLVER_NONZERO_EXIT"
    solve_success = bool(success_class == "SOLVE_COMPLETED_SUCCESSFULLY")

    wd_abs = os.path.abspath(work_dir)
    auth_path = binding["authoritative_path"] if binding else None
    rec = {
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "job_name": job_name,
        "attempt_work_dir": wd_abs,
        "attempt_roots": _attempt_roots(attempt_id, work_dir),
        "pid": int(proc.pid),
        "returncode": int(rc),
        "launch_epoch": float(launch_epoch),
        "exit_epoch": float(exit_epoch),
        "wall_s": float(exit_epoch - launch_epoch),
        "solver_process_exited": bool(solver_exited),
        "process_tree_terminated": bool(terminated_by_watchdog),
        "descendants_verified_dead": bool(descendants_dead),
        "termination_details": termination_details,
        "timed_out_reason": timed_out_reason,
        "inactivity_limit_s": float(inactivity_limit_s),
        "total_wall_limit_s": float(total_wall_limit_s),
        "monitored_sta_path": os.path.abspath(sta_path) if sta_path else None,
        "authoritative_sta_path": auth_path,
        "resolved_sta_path": bound_path,
        "sta_binding_status": binding["status"] if binding else ("DISABLED" if not enforce_accepted_increment_watchdog else "ABSENT"),
        "sta_binding_reasons": binding["reasons"] if binding else [],
        "sta_binding_freshness": binding.get("freshness") if binding else None,
        "sta_candidates": binding["candidates"] if binding else [],
        "sta_path_matches_work_dir": bool(
            sta_path and auth_path and os.path.normcase(os.path.realpath(sta_path)) == os.path.normcase(os.path.realpath(auth_path))
        ),
        "sta_path_defect_detected": bool(
            sta_path and auth_path and os.path.normcase(os.path.realpath(sta_path)) != os.path.normcase(os.path.realpath(auth_path))
        ),
        "sta_baseline_unique_count_at_binding": baseline_count,
        "unique_accepted_increments_observed": int(final_count),
        "sta_high_water_unique_count": int(high_water),
        "sta_final_unique_count": int(final_count),
        "sta_last_increment": list(last_row_key) if last_row_key else None,
        "sta_last_snapshot_sha256": last_snapshot_sha,
        "sta_last_snapshot_size": last_snapshot_size,
        "sta_stream_state_counts": stream_counts,
        "sta_stream_events": stream_events,
        "sta_stream_defect_states": defect_states,
        "sta_stream_defect_observed": bool(defect_states),
        "sta_replaced_or_truncated_count": int(replaced_count),
        "sta_missing_after_resolution_count": int(stream_counts.get("MISSING_AFTER_RESOLUTION", 0)),
        "sta_unreadable_count": int(stream_counts.get("UNREADABLE", 0)),
        "terminal_sta_evidence": terminal,
        "sta_completed_successfully": bool(completed_ok),
        "solve_success": solve_success,
        "success_classification": success_class,
        "require_terminal_sta_evidence": bool(require_terminal_sta_evidence),
        "stdout_log_path": os.path.abspath(stdout_log_path),
        "stdout_sha256": compute_sha256(stdout_log_path),
    }
    identity_payload = {
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "job_name": job_name,
        "attempt_work_dir": wd_abs,
        "attempt_roots": rec["attempt_roots"],
        "authoritative_sta_path": auth_path,
        "monitored_sta_path": rec["monitored_sta_path"],
    }
    rec["attempt_identity"] = identity_payload
    rec["attempt_identity_sha256"] = hashlib.sha256(
        json.dumps(identity_payload, sort_keys=True).encode("utf-8")
    ).hexdigest().upper()
    if exec_record_out:
        _atomic_write_json(exec_record_out, rec)
    rec["stdout"] = "".join(out_chunks)
    return rec


def verify_hpc_license_attribution_corroboration(msg_path, stdout_path=None):
    authorized_orgs = (
        "TECHNISCHE UNIVERSITAET BERGAKADEMIE FREIBERG",
        "TU Bergakademie Freiberg",
        "Bergakademie",
        "Dassault Systemes Academic",
    )
    reasons = []
    header = None
    server = None
    if not msg_path or not os.path.isfile(msg_path):
        reasons.append("Missing MSG file for license attribution check")
    else:
        with open(msg_path, "r", encoding="utf-8", errors="replace") as f:
            txt = f.read(4096)
        m = re.search(r"For use by\s+(.+)", txt)
        if not m:
            reasons.append("Missing 'For use by ...' license attribution in MSG")
        else:
            header = m.group(1).strip()
            if "solidsquad" in header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % header)
            elif not any(org.lower() in header.lower() for org in authorized_orgs):
                reasons.append("Unverified organization in MSG header: '%s'" % header)
    if stdout_path and os.path.isfile(stdout_path):
        with open(stdout_path, "r", encoding="utf-8", errors="replace") as f:
            stxt = f.read(4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {
        "corroborating_attribution_pass": len(reasons) == 0,
        "msg_header": header,
        "flexnet_server": server,
        "reasons": reasons,
    }


def _parse_dat_and_msg_strict(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch):
    reasons = []
    if not dc_stdout_path or not os.path.isfile(dc_stdout_path):
        reasons.append("missing wrapper stdout: %s" % dc_stdout_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_stdout_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale wrapper stdout (mtime < launch_epoch)")
        with open(dc_stdout_path, "r", encoding="utf-8", errors="replace") as f:
            out = f.read()
        out_l = out.lower()
        for bad in (
            "abaqus error",
            "problem during linking",
            "problem during compilation",
            "exited with error",
            "aborted with system error",
        ):
            if bad in out_l:
                reasons.append("stdout failure marker '%s'" % bad)
        if not re.search(r"Abaqus\s+JOB\s+" + re.escape(dc_job) + r"\s+COMPLETED\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)
    if not dc_dat_path or not os.path.isfile(dc_dat_path) or os.path.getsize(dc_dat_path) <= 0:
        reasons.append("missing or empty DAT: %s" % dc_dat_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_dat_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale DAT (mtime < launch_epoch)")
        with open(dc_dat_path, "r", encoding="utf-8", errors="replace") as f:
            dat_txt = f.read()
        if not re.search(r"\bANALYSIS\s+DATACHECK\s+COMPLETE\b", dat_txt, re.I):
            reasons.append("DAT missing calibrated 'ANALYSIS DATACHECK COMPLETE' banner")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES", r"(\d+)\s+FATAL\s+ERRORS"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT positive error count (%s)" % m.group(0))
    if not dc_msg_path or not os.path.isfile(dc_msg_path) or os.path.getsize(dc_msg_path) <= 0:
        reasons.append("missing or empty MSG: %s" % dc_msg_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_msg_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale MSG (mtime < launch_epoch)")
        with open(dc_msg_path, "r", encoding="utf-8", errors="replace") as f:
            msg_txt = f.read()
        if "***ERROR" in msg_txt or "terminated from a user subroutine" in msg_txt.lower() or re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit error/termination")
    lic = verify_hpc_license_attribution_corroboration(dc_msg_path, dc_stdout_path)
    if not lic["corroborating_attribution_pass"]:
        reasons.extend(lic["reasons"])
    return reasons, lic


def verify_executed_attempt_copies(attempt_inp, attempt_uel, expected_inp_sha256, expected_uel_sha256):
    reasons = []
    inp_sha = None
    uel_sha = None
    if not attempt_inp or not os.path.isfile(attempt_inp):
        reasons.append("Missing executed attempt input: %s" % attempt_inp)
    else:
        inp_sha = compute_sha256(attempt_inp)
        if expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
            reasons.append("Executed attempt input SHA-256 mismatch (%s != %s)" % (inp_sha, expected_inp_sha256))
    if not attempt_uel or not os.path.isfile(attempt_uel):
        reasons.append("Missing executed attempt UEL: %s" % attempt_uel)
    else:
        uel_sha = compute_sha256(attempt_uel)
        if expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
            reasons.append("Executed attempt UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))
    return {"verified": len(reasons) == 0, "attempt_inp_sha256": inp_sha, "attempt_uel_sha256": uel_sha, "reasons": reasons}


def verify_hpc_datacheck_strict(
    attempt_id,
    reservation_id,
    attempt_dir,
    dc_job,
    dc_dat_path,
    dc_msg_path,
    dc_stdout_path,
    attempt_inp_path,
    attempt_uel_path,
    manifest_sha256,
    exec_record_path,
    expected_uel_sha256,
    expected_inp_sha256,
    pbs_job_id="",
    dc_binding_path=None,
):
    """Fail-closed datacheck receipt verification bound to reservation, PBS ID, manifest, and artifacts."""
    reasons = []
    if not str(reservation_id or "").strip():
        reasons.append("Missing/empty mandatory DC reservation_id")
    if not str(pbs_job_id or "").strip():
        reasons.append("Missing/empty mandatory DC pbs_job_id")
    if dc_binding_path is not None:
        if not os.path.isfile(dc_binding_path):
            reasons.append("Missing mandatory M1_MC_C3_DC_BINDING.json: %r" % dc_binding_path)
        else:
            with open(dc_binding_path, "r", encoding="utf-8") as bf:
                bnd = json.load(bf)
            if str(bnd.get("reservation_id") or "") != str(reservation_id or ""):
                reasons.append("DC binding reservation_id mismatch (%r != %r)" % (bnd.get("reservation_id"), reservation_id))
            if str(bnd.get("manifest_sha256") or "").upper() != str(manifest_sha256 or "").upper():
                reasons.append("DC binding manifest_sha256 mismatch")
    exec_sha = None
    dc_rc = None
    launch_epoch = None
    solver_process_exited = None
    timed_out_reason = None
    if not exec_record_path or not os.path.isfile(exec_record_path):
        reasons.append("Missing mandatory datacheck execution record: %r" % exec_record_path)
    else:
        exec_sha = compute_sha256(exec_record_path)
        with open(exec_record_path, "r", encoding="utf-8") as f:
            er = json.load(f)
        if er.get("solver_process_exited") is not True:
            reasons.append("Execution record reports solver_process_exited is not True")
        if er.get("descendants_verified_dead") is False:
            reasons.append("Descendant processes not verified dead")
        if er.get("timed_out_reason") is not None:
            reasons.append("Execution timed out: %s" % er.get("timed_out_reason"))
        if er.get("reservation_id") != reservation_id:
            reasons.append("Exec record reservation_id mismatch (%r != %r)" % (er.get("reservation_id"), reservation_id))
        dc_rc = er.get("returncode")
        launch_epoch = er.get("launch_epoch")
        solver_process_exited = er.get("solver_process_exited")
        timed_out_reason = er.get("timed_out_reason")

    if solver_process_exited is not True:
        reasons.append("solver_process_exited is not explicitly True")
    if timed_out_reason is not None:
        reasons.append("datacheck timed out: %s" % timed_out_reason)
    if dc_rc is None or int(dc_rc) != 0:
        reasons.append("non-zero or missing datacheck returncode=%r" % dc_rc)

    copy_chk = verify_executed_attempt_copies(attempt_inp_path, attempt_uel_path, expected_inp_sha256, expected_uel_sha256)
    if not copy_chk["verified"]:
        reasons.extend(copy_chk["reasons"])

    parse_reasons, lic = _parse_dat_and_msg_strict(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch)
    reasons.extend(parse_reasons)

    return {
        "schema": "PKG312_R2_N2_DATACHECK_RECEIPT_V1",
        "passed": len(reasons) == 0,
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "pbs_job_id": str(pbs_job_id or "").strip(),
        "attempt_dir": os.path.abspath(attempt_dir),
        "dc_job": dc_job,
        "dc_rc": int(dc_rc) if dc_rc is not None else None,
        "timed_out_reason": timed_out_reason,
        "solver_process_exited": bool(solver_process_exited),
        "launch_epoch": launch_epoch,
        "verified_at_utc": utc_now_iso(),
        "manifest_sha256": str(manifest_sha256).upper(),
        "attempt_inp_path": os.path.abspath(attempt_inp_path),
        "attempt_uel_path": os.path.abspath(attempt_uel_path),
        "inp_sha256": copy_chk["attempt_inp_sha256"],
        "uel_sha256": copy_chk["attempt_uel_sha256"],
        "dc_dat_path": os.path.abspath(dc_dat_path) if dc_dat_path else None,
        "dc_msg_path": os.path.abspath(dc_msg_path) if dc_msg_path else None,
        "dc_stdout_path": os.path.abspath(dc_stdout_path) if dc_stdout_path else None,
        "exec_record_path": os.path.abspath(exec_record_path) if exec_record_path else None,
        "dat_sha256": compute_sha256(dc_dat_path) if (dc_dat_path and os.path.isfile(dc_dat_path)) else None,
        "msg_sha256": compute_sha256(dc_msg_path) if (dc_msg_path and os.path.isfile(dc_msg_path)) else None,
        "stdout_sha256": compute_sha256(dc_stdout_path) if (dc_stdout_path and os.path.isfile(dc_stdout_path)) else None,
        "exec_record_sha256": exec_sha,
        "license_corroboration": lic,
        "reasons": reasons,
    }


def verify_solve_precondition(
    receipt_path,
    expected_dc_job,
    expected_dc_reservation_id,
    expected_manifest_sha256,
    solve_attempt_inp_path,
    solve_attempt_uel_path,
    expected_inp_sha256,
    expected_uel_sha256,
    expected_dc_receipt_sha256="",
    expected_dc_pbs_job_id="",
    solve_binding_path=None,
    scientific_review_path=None,
):
    """Reopen and rehash EVERY original DC artifact and verify mandatory reservation/PBS/receipt/review binding."""
    reasons = []
    exp_rev_sha = ""
    if solve_binding_path is not None:
        if not os.path.isfile(solve_binding_path):
            return {"authorized": False, "reasons": ["Missing mandatory M1_MC_C3_SOLVE_BINDING.json: %r" % solve_binding_path]}
        with open(solve_binding_path, "r", encoding="utf-8") as bf:
            sbnd = json.load(bf)
        expected_dc_reservation_id = expected_dc_reservation_id or str(sbnd.get("expected_dc_reservation_id") or "")
        expected_dc_receipt_sha256 = expected_dc_receipt_sha256 or str(sbnd.get("expected_dc_receipt_sha256") or "")
        expected_dc_pbs_job_id = expected_dc_pbs_job_id or str(sbnd.get("expected_dc_pbs_job_id") or "")
        exp_rev_sha = str(sbnd.get("expected_scientific_review_sha256") or "").strip().upper()
        if not str(sbnd.get("solve_reservation_id") or "").strip():
            reasons.append("SOLVE binding missing mandatory solve_reservation_id")
        if not exp_rev_sha:
            reasons.append("SOLVE binding missing mandatory expected_scientific_review_sha256")
        if str(sbnd.get("manifest_sha256") or "").upper() != str(expected_manifest_sha256).upper():
            reasons.append("SOLVE binding manifest_sha256 mismatch")

    if not str(expected_dc_reservation_id or "").strip():
        reasons.append("Missing/empty mandatory expected_dc_reservation_id")
    if not str(expected_dc_receipt_sha256 or "").strip():
        reasons.append("Missing/empty mandatory expected_dc_receipt_sha256")
    if not str(expected_dc_pbs_job_id or "").strip():
        reasons.append("Missing/empty mandatory expected_dc_pbs_job_id")

    if scientific_review_path is not None:
        if not os.path.isfile(scientific_review_path):
            reasons.append("Missing staged N2_DC_SCIENTIFIC_REVIEW.json: %r" % scientific_review_path)
        else:
            actual_rev_sha = compute_sha256(scientific_review_path)
            if exp_rev_sha and actual_rev_sha != exp_rev_sha:
                reasons.append("Scientific review SHA-256 mismatch (%s != %s)" % (actual_rev_sha, exp_rev_sha))
            with open(scientific_review_path, "r", encoding="utf-8") as rf:
                rev = json.load(rf)
            if rev.get("scientific_review") != "PASS" or rev.get("terminal_exit_status") != 0:
                reasons.append("Staged scientific review has not passed")
            if str(rev.get("batch_manifest_sha256") or "").upper() != str(expected_manifest_sha256).upper():
                reasons.append("Staged scientific review manifest mismatch")
            if str(rev.get("predecessor_reservation_id") or "") != str(expected_dc_reservation_id or ""):
                reasons.append("Staged scientific review predecessor_reservation_id mismatch")
            if str(rev.get("predecessor_pbs_job_id") or "") != str(expected_dc_pbs_job_id or ""):
                reasons.append("Staged scientific review predecessor_pbs_job_id mismatch")
            if str(rev.get("datacheck_receipt_sha256") or "").upper() != str(expected_dc_receipt_sha256 or "").upper():
                reasons.append("Staged scientific review datacheck_receipt_sha256 mismatch")
    elif solve_binding_path is not None:
        reasons.append("Missing mandatory --scientific-review-json alongside --solve-binding-json")

    if not receipt_path or not os.path.isfile(receipt_path):
        return {"authorized": False, "reasons": reasons + ["Missing authenticated N2 datacheck receipt: %r" % receipt_path]}
    actual_rcpt_sha = compute_sha256(receipt_path)
    if str(expected_dc_receipt_sha256 or "").strip() and actual_rcpt_sha != str(expected_dc_receipt_sha256).upper():
        reasons.append("Datacheck receipt SHA-256 mismatch (%s != %s)" % (actual_rcpt_sha, expected_dc_receipt_sha256))

    with open(receipt_path, "r", encoding="utf-8") as f:
        rcpt = json.load(f)

    if (
        rcpt.get("passed") is not True
        or rcpt.get("dc_rc") != 0
        or rcpt.get("solver_process_exited") is not True
        or rcpt.get("timed_out_reason") is not None
    ):
        reasons.append("Datacheck receipt status/exit/timeout check failed")
    if rcpt.get("dc_job") != expected_dc_job:
        reasons.append("Cross-job DC receipt mismatch (%r != %r)" % (rcpt.get("dc_job"), expected_dc_job))
    if not str(rcpt.get("reservation_id") or "").strip() or rcpt.get("reservation_id") != expected_dc_reservation_id:
        reasons.append("Cross-reservation DC receipt mismatch (%r != %r)" % (rcpt.get("reservation_id"), expected_dc_reservation_id))
    if not str(rcpt.get("pbs_job_id") or "").strip() or rcpt.get("pbs_job_id") != expected_dc_pbs_job_id:
        reasons.append("Cross-PBS-job DC receipt mismatch (%r != %r)" % (rcpt.get("pbs_job_id"), expected_dc_pbs_job_id))
    if str(rcpt.get("manifest_sha256") or "").upper() != str(expected_manifest_sha256).upper():
        reasons.append("DC receipt manifest_sha256 mismatch (%r != %r)" % (rcpt.get("manifest_sha256"), expected_manifest_sha256))

    for p_key, h_key in (
        ("dc_dat_path", "dat_sha256"),
        ("dc_msg_path", "msg_sha256"),
        ("dc_stdout_path", "stdout_sha256"),
        ("exec_record_path", "exec_record_sha256"),
        ("attempt_inp_path", "inp_sha256"),
        ("attempt_uel_path", "uel_sha256"),
    ):
        fp = rcpt.get(p_key)
        exp_h = str(rcpt.get(h_key) or "").upper()
        if not fp or not os.path.isfile(fp):
            reasons.append("Missing reopened DC receipt artifact %s=%r" % (p_key, fp))
        elif not exp_h or compute_sha256(fp) != exp_h:
            reasons.append("Tampered or changed DC receipt artifact %s" % p_key)

    if rcpt.get("dc_dat_path") and rcpt.get("dc_msg_path") and rcpt.get("dc_stdout_path"):
        parse_reasons, _ = _parse_dat_and_msg_strict(
            expected_dc_job,
            rcpt.get("dc_dat_path"),
            rcpt.get("dc_msg_path"),
            rcpt.get("dc_stdout_path"),
            rcpt.get("launch_epoch"),
        )
        reasons.extend(parse_reasons)

    copy_chk = verify_executed_attempt_copies(
        solve_attempt_inp_path, solve_attempt_uel_path, expected_inp_sha256, expected_uel_sha256
    )
    if not copy_chk["verified"]:
        reasons.extend(copy_chk["reasons"])

    return {
        "authorized": len(reasons) == 0,
        "dc_reservation_id": rcpt.get("reservation_id"),
        "dc_manifest_sha256": rcpt.get("manifest_sha256"),
        "solve_inp_sha256": copy_chk["attempt_inp_sha256"],
        "solve_uel_sha256": copy_chk["attempt_uel_sha256"],
        "reasons": reasons,
    }


def _job_name_from_command(cmd):
    """Extract the Abaqus job identity from a wrapped command (job=<name> or job <name>)."""
    toks = [str(c) for c in (cmd or [])]
    for i, tok in enumerate(toks):
        if tok.startswith("job=") and len(tok) > 4:
            return tok[4:]
        if tok == "job" and i + 1 < len(toks):
            return toks[i + 1]
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 312 R1 HPC execution guard & watchdog")
    sub = ap.add_subparsers(dest="cmd", required=True)

    rw = sub.add_parser("run-watchdog")
    rw.add_argument("--work-dir", required=True)
    rw.add_argument("--stdout-log", required=True)
    rw.add_argument("--sta-path", default=None)
    rw.add_argument("--inactivity-s", type=float, default=7200.0)
    rw.add_argument("--wall-s", type=float, default=28800.0)
    rw.add_argument("--poll-s", type=float, default=2.0)
    rw.add_argument("--no-sta-watchdog", action="store_true")
    rw.add_argument("--exec-record", required=True)
    rw.add_argument("--attempt-id", required=True)
    rw.add_argument("--reservation-id", required=True)
    rw.add_argument("--job-name", default=None)
    rw.add_argument("--require-terminal-sta-evidence", action="store_true")
    rw.add_argument("command", nargs=argparse.REMAINDER)

    vd = sub.add_parser("verify-datacheck")
    vd.add_argument("--attempt-id", required=True)
    vd.add_argument("--reservation-id", required=True)
    vd.add_argument("--attempt-dir", required=True)
    vd.add_argument("--dc-job", required=True)
    vd.add_argument("--dc-dat", required=True)
    vd.add_argument("--dc-msg", required=True)
    vd.add_argument("--dc-stdout", required=True)
    vd.add_argument("--attempt-inp", required=True)
    vd.add_argument("--attempt-uel", required=True)
    vd.add_argument("--manifest-sha256", required=True)
    vd.add_argument("--exec-record", required=True)
    vd.add_argument("--expected-inp-sha256", required=True)
    vd.add_argument("--expected-uel-sha256", required=True)
    vd.add_argument("--pbs-job-id", default="")
    vd.add_argument("--binding-json", default=None)
    vd.add_argument("--receipt-out", required=True)

    vs = sub.add_parser("verify-solve-precondition")
    vs.add_argument("--receipt-path", required=True)
    vs.add_argument("--expected-dc-job", required=True)
    vs.add_argument("--expected-dc-reservation-id", default="")
    vs.add_argument("--expected-dc-receipt-sha256", default="")
    vs.add_argument("--expected-dc-pbs-job-id", default="")
    vs.add_argument("--solve-binding-json", default=None)
    vs.add_argument("--scientific-review-json", default=None)
    vs.add_argument("--expected-manifest-sha256", required=True)
    vs.add_argument("--solve-attempt-inp", required=True)
    vs.add_argument("--solve-attempt-uel", required=True)
    vs.add_argument("--expected-inp-sha256", required=True)
    vs.add_argument("--expected-uel-sha256", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "run-watchdog":
        cmd = list(args.command)
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        if not cmd:
            raise SystemExit("Missing wrapped command after --")
        job_name = args.job_name
        if not job_name:
            # Derive the job identity from the wrapped abaqus invocation (job=<name>).
            job_name = _job_name_from_command(cmd)
        rec = monitor_hpc_command_with_unique_increment_watchdog(
            cmd=cmd,
            work_dir=args.work_dir,
            stdout_log_path=args.stdout_log,
            sta_path=args.sta_path,
            inactivity_limit_s=args.inactivity_s,
            total_wall_limit_s=args.wall_s,
            poll_interval_s=args.poll_s,
            enforce_accepted_increment_watchdog=not args.no_sta_watchdog,
            exec_record_out=args.exec_record,
            attempt_id=args.attempt_id,
            reservation_id=args.reservation_id,
            job_name=job_name,
            require_terminal_sta_evidence=args.require_terminal_sta_evidence,
        )
        print(json.dumps({k: v for k, v in rec.items() if k != "stdout"}, indent=2))
        if args.require_terminal_sta_evidence and not rec["solve_success"] and rec["timed_out_reason"] is None:
            # D4-F06: a clean exit without terminal STA evidence is never a success.
            return 45
        return 0 if (rec["returncode"] == 0 and rec["timed_out_reason"] is None) else (int(rec["returncode"]) or 42)
    if args.cmd == "verify-datacheck":
        rcpt = verify_hpc_datacheck_strict(
            attempt_id=args.attempt_id,
            reservation_id=args.reservation_id,
            attempt_dir=args.attempt_dir,
            dc_job=args.dc_job,
            dc_dat_path=args.dc_dat,
            dc_msg_path=args.dc_msg,
            dc_stdout_path=args.dc_stdout,
            attempt_inp_path=args.attempt_inp,
            attempt_uel_path=args.attempt_uel,
            manifest_sha256=args.manifest_sha256,
            exec_record_path=args.exec_record,
            expected_uel_sha256=args.expected_uel_sha256,
            expected_inp_sha256=args.expected_inp_sha256,
            pbs_job_id=args.pbs_job_id,
            dc_binding_path=args.binding_json,
        )
        _atomic_write_json(args.receipt_out, rcpt)
        print(json.dumps(rcpt, indent=2))
        return 0 if rcpt["passed"] else 43
    if args.cmd == "verify-solve-precondition":
        res = verify_solve_precondition(
            receipt_path=args.receipt_path,
            expected_dc_job=args.expected_dc_job,
            expected_dc_reservation_id=args.expected_dc_reservation_id,
            expected_manifest_sha256=args.expected_manifest_sha256,
            solve_attempt_inp_path=args.solve_attempt_inp,
            solve_attempt_uel_path=args.solve_attempt_uel,
            expected_inp_sha256=args.expected_inp_sha256,
            expected_uel_sha256=args.expected_uel_sha256,
            expected_dc_receipt_sha256=args.expected_dc_receipt_sha256,
            expected_dc_pbs_job_id=args.expected_dc_pbs_job_id,
            solve_binding_path=args.solve_binding_json,
            scientific_review_path=args.scientific_review_json,
        )
        print(json.dumps(res, indent=2))
        return 0 if res["authorized"] else 44
    return 1


if __name__ == "__main__":
    sys.exit(main())
