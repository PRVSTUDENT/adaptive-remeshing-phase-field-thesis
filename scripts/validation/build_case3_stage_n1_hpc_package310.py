# -*- coding: utf-8 -*-
"""
scripts/validation/build_case3_stage_n1_hpc_package310.py
=========================================================
Minimal, surgical Stage N1 HPC Readiness Closure builder (Package 310) resolving
all N1-specific blockers from Muse review HND-METHODC-CASE3-PKG309-OFFLINE-20261208-001
(0 Abaqus runs, 0 HPC SSH connections, 0 PBS submissions; cumulative 113 preserved):

  - P309-HPC-RECEIPT-01  : Receipt bound to exact dc_job, reservation_id, attempt_dir,
                           and reopened/rehashed DAT/MSG/stdout/exec_record/INP/UEL files.
  - P309-HPC-PROCESS-01  : Removed permissive default solver_process_exited=True; mandatory
                           explicit execution record + PID/exit/timeout corroboration.
  - P309-HPC-WATCHDOG-02 : Unique chronological (step, inc) accepted-increment clock (immune to
                           duplicate STA lines) + verified full process-group/descendant kill.
  - P309-HPC-LEDGER-01   : Atomic O_EXCL lock + atomic write ledger lifecycle transitions
                           bound to single-consumer guarded execution accounting.
  - P309-HPC-COPY-01     : Mandatory post-cp attempt-dir INP/UEL byte rehash immediately
                           before Abaqus launch; receipt binds executed attempt copies.
  - P309-HPC-INTEGRATION-02 (N1 part): Complete authentic N1 raw-output retrieval manifest
                           (.sta/.msg/.dat/.fil/.odb + CSVs + receipts); N2 items kept in
                           separate N2_CONDITIONAL_REQUIREMENTS_CHECKLIST.json.

Preserves frozen 199a50dec, Packages 304/307/308/309, all frozen UELs, shared engine,
Package 171 R12, Cases 1/2/5, and MA_AdaptiveRemeshing_Report_2026/ bitwise untouched.
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")
PKG309_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "309_method_c_case3_stage_n_hpc_hardened")
PKG310_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "310_method_c_case3_stage_n1_hpc_closure")

ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
REPO_C0_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
PKG304_UEL = os.path.join(PKG304_DIR, "f42_mixed_uel_v3_r2.for")
NOTIF_SH = os.path.join(REPO_ROOT, "scripts", "hpc", "notifications", "job_notifications.sh")
OUT_READINESS_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_pkg310_hpc_closure_readiness.json")

EXPECTED_UEL_V3_R2_SHA = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
FROZEN_PKG309_MANIFEST_SHA = "91E64703370056D73945B909CB77766AC19B62ABB84929D56F1D68176BD5E65D"
REMOTE_RUN_ROOT = "/scratch9/pr21vyci/runs/mode1_310_case3_stage_n1_hpc_closure"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def sha256_text_lower(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def write_lf(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(text.replace("\r\n", "\n").encode("utf-8"))


STAGE_N1_HPC_CLOSURE_PY = '''# -*- coding: utf-8 -*-
"""
stage_n1_hpc_closure.py (Package 310)
=====================================
Minimal N1-readiness closure gate closing P309-HPC-RECEIPT-01, P309-HPC-PROCESS-01,
P309-HPC-WATCHDOG-02, P309-HPC-LEDGER-01, P309-HPC-COPY-01, and N1 raw-output
retrieval contracts (0 Abaqus runs, 0 HPC SSH/PBS; preserves 199a50dec & Pkg 309).
"""

from __future__ import division, print_function

import argparse
from contextlib import contextmanager
import datetime
import errno
import hashlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED_N1_STEPS = ("N1_DC", "N1_SOLVE")
GENERIC_SOLVER_CSVS = (
    "uel_energy_balance.csv",
    "uel_u5_state_audit.csv",
    "uel_commit_rollback_audit.csv",
    "uel_rollback_snapshots.csv",
)
REQUIRED_RAW_SOLVER_EXTS = (".sta", ".msg", ".dat", ".fil", ".odb")


def utc_now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


@contextmanager
def _exclusive_ledger_lock(ledger_path, timeout_s=15.0):
    """P309-HPC-LEDGER-01: Cross-platform atomic O_CREAT|O_EXCL sidecar lock."""
    lock_p = ledger_path + ".lock"
    os.makedirs(os.path.dirname(os.path.abspath(ledger_path)), exist_ok=True)
    t_start = time.time()
    fd = None
    while True:
        try:
            fd = os.open(lock_p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, ("%s pid=%d\\n" % (utc_now_iso(), os.getpid())).encode("utf-8"))
            os.close(fd)
            fd = None
            break
        except OSError as exc:
            if exc.errno != errno.EEXIST:
                raise
            if (time.time() - t_start) > timeout_s:
                raise RuntimeError("P309-HPC-LEDGER-01: timed out acquiring ledger lock %s" % lock_p)
            time.sleep(0.05)
    try:
        yield
    finally:
        try:
            if os.path.exists(lock_p):
                os.unlink(lock_p)
        except OSError:
            pass


def _atomic_write_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_p = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp_p, "w", encoding="utf-8", newline="\\n") as fh:
        json.dump(obj, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_p, path)


def verify_package_provenance(pkg_dir, expected_uel_sha256=None, inp_path=None, expected_inp_sha256=None):
    man_p = os.path.join(pkg_dir, "PACKAGE_MANIFEST.json")
    reasons = []
    if not os.path.isfile(man_p):
        return {"verified": False, "reasons": ["Missing PACKAGE_MANIFEST.json: %s" % man_p]}
    man = json.load(open(man_p, "r", encoding="utf-8"))
    man_sha = compute_sha256(man_p)
    for fname, exp in (man.get("files") or {}).items():
        fp = os.path.join(pkg_dir, fname)
        if not os.path.isfile(fp):
            reasons.append("Missing manifest file: %s" % fname)
            continue
        act = compute_sha256(fp)
        if act != str(exp).upper():
            reasons.append("Manifest hash mismatch for %s (%s != %s)" % (fname, act, exp))
    uel_p = os.path.join(pkg_dir, "f42_mixed_uel_v3_r2.for")
    uel_sha = compute_sha256(uel_p) if os.path.isfile(uel_p) else None
    if expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
        reasons.append("Package UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))
    inp_sha = None
    if inp_path:
        if not os.path.isfile(inp_path):
            reasons.append("Missing input deck: %s" % inp_path)
        else:
            inp_sha = compute_sha256(inp_path)
            if expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
                reasons.append("Input deck SHA-256 mismatch (%s != %s)" % (inp_sha, expected_inp_sha256))
    return {
        "verified": len(reasons) == 0,
        "manifest_path": man_p,
        "manifest_sha256": man_sha,
        "uel_sha256": uel_sha,
        "inp_sha256": inp_sha,
        "reasons": reasons,
    }


def verify_executed_attempt_copies(attempt_inp, attempt_uel, expected_inp_sha256, expected_uel_sha256):
    """P309-HPC-COPY-01: Mandatory post-cp rehash of exact executed attempt files before Abaqus."""
    reasons = []
    inp_sha = None
    uel_sha = None
    if not os.path.isfile(attempt_inp):
        reasons.append("Missing executed attempt input: %s" % attempt_inp)
    else:
        inp_sha = compute_sha256(attempt_inp)
        if expected_inp_sha256 and inp_sha != str(expected_inp_sha256).upper():
            reasons.append("Executed attempt input SHA-256 mismatch (%s != %s)" % (inp_sha, expected_inp_sha256))
    if not os.path.isfile(attempt_uel):
        reasons.append("Missing executed attempt UEL: %s" % attempt_uel)
    else:
        uel_sha = compute_sha256(attempt_uel)
        if expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
            reasons.append("Executed attempt UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))
    return {"verified": len(reasons) == 0, "attempt_inp_sha256": inp_sha, "attempt_uel_sha256": uel_sha, "reasons": reasons}


def prepare_immutable_attempt_dir(attempt_dir, ledger_path, attempt_id, step_key, reservation_id, metadata):
    """P309-HPC-LEDGER-01 & FRESHNESS-01: Locked atomic reservation & immutable dir creation."""
    if step_key not in ALLOWED_N1_STEPS:
        raise ValueError("Invalid N1 step_key=%r" % (step_key,))
    if not attempt_id or not re.match(r"^[A-Za-z0-9_.-]+$", attempt_id):
        raise ValueError("Invalid attempt_id=%r" % (attempt_id,))
    if not reservation_id or not re.match(r"^[A-Za-z0-9_.:-]+$", reservation_id):
        raise ValueError("Invalid reservation_id=%r" % (reservation_id,))

    if os.path.exists(attempt_dir):
        existing = os.listdir(attempt_dir)
        for fn in existing:
            if fn.lower().endswith((".lck", ".dat", ".msg", ".sta", ".fil", ".odb", ".csv")):
                raise RuntimeError("P309-HPC-FRESHNESS-01: existing attempt dir has artifact %r" % fn)
        raise RuntimeError("P309-HPC-FRESHNESS-01: immutable attempt dir already exists: %s" % attempt_dir)

    with _exclusive_ledger_lock(ledger_path):
        if os.path.isfile(ledger_path):
            ledger = json.load(open(ledger_path, "r", encoding="utf-8"))
        else:
            ledger = {
                "stage": "STAGE_N1_HPC_PKG310",
                "single_submission_authority": "scripts/hpc/Invoke-Mode1Execution.ps1",
                "automatic_retry": False,
                "hpc_pbs_submissions_added": 0,
                "cumulative_pbs_submissions_preserved": 113,
                "reservations": {},
            }
        res_key = "%s::%s" % (step_key, attempt_id)
        for existing_k, existing_v in ledger["reservations"].items():
            if existing_k == res_key or existing_v.get("step_key") == step_key or existing_v.get("reservation_id") == reservation_id:
                raise RuntimeError("P309-HPC-LEDGER-01: duplicate reservation/step blocked (%r)" % res_key)

        os.makedirs(attempt_dir, exist_ok=False)
        rec = dict(metadata or {})
        rec.update({
            "step_key": step_key,
            "attempt_id": attempt_id,
            "reservation_id": reservation_id,
            "attempt_dir": attempt_dir,
            "reserved_at_utc": utc_now_iso(),
            "status": "RESERVED_FRESH",
            "lifecycle": [{"status": "RESERVED_FRESH", "at_utc": utc_now_iso()}],
        })
        ledger["reservations"][res_key] = rec
        _atomic_write_json(ledger_path, ledger)
    return rec


def update_ledger_lifecycle(ledger_path, step_key, attempt_id, reservation_id, status, extra=None):
    res_key = "%s::%s" % (step_key, attempt_id)
    with _exclusive_ledger_lock(ledger_path):
        if not os.path.isfile(ledger_path):
            raise RuntimeError("P309-HPC-LEDGER-01: missing ledger %s" % ledger_path)
        ledger = json.load(open(ledger_path, "r", encoding="utf-8"))
        rec = ledger.get("reservations", {}).get(res_key)
        if not rec or rec.get("reservation_id") != reservation_id:
            raise RuntimeError("P309-HPC-LEDGER-01: unknown reservation %r / %r" % (res_key, reservation_id))
        rec["status"] = status
        rec["updated_at_utc"] = utc_now_iso()
        if extra:
            rec.update(extra)
        rec.setdefault("lifecycle", []).append({"status": status, "at_utc": rec["updated_at_utc"], "extra": extra or {}})
        _atomic_write_json(ledger_path, ledger)
    return rec


def parse_unique_accepted_sta_increments(sta_path):
    """P309-HPC-WATCHDOG-02: Return chronological UNIQUE (step, inc) accepted keys; duplicates & U ignored."""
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


def _kill_process_group_verified(proc):
    """P309-HPC-WATCHDOG-02: Unconditional full PGID SIGTERM+SIGKILL even if parent exited early."""
    if os.name == "nt":
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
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
    # Unconditionally escalate to SIGKILL on entire PGID regardless of parent exit status!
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
):
    """
    P309-HPC-PROCESS-01 & WATCHDOG-02:
      - Inactivity resets ONLY on newly seen UNIQUE accepted (step, inc) in .sta;
      - Kills complete process group & verifies descendants dead on timeout;
      - Writes explicit execution record JSON with solver_process_exited + exit timestamp.
    """
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(stdout_log_path)), exist_ok=True)
    launch_epoch = time.time()
    last_accepted_epoch = launch_epoch
    last_unique_count = 0
    timed_out_reason = None
    terminated_by_watchdog = False
    descendants_dead = True

    popen_kwargs = dict(
        cwd=work_dir,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    if os.name != "nt":
        popen_kwargs["preexec_fn"] = os.setsid

    import threading
    out_chunks = []
    with open(stdout_log_path, "w", encoding="utf-8", newline="\\n") as logf:
        logf.write("# Launch UTC: %s\\n# Cmd: %r\\n" % (utc_now_iso(), cmd))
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
            time.sleep(poll_interval_s)

        if timed_out_reason is not None:
            descendants_dead = _kill_process_group_verified(proc)
            terminated_by_watchdog = True
            logf.write("\\n# TERMINATED_BY_WATCHDOG: %s (descendants_dead=%s)\\n" % (timed_out_reason, descendants_dead))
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
        "unique_accepted_increments_observed": int(len(parse_unique_accepted_sta_increments(sta_path))),
        "stdout_log_path": stdout_log_path,
        "stdout_sha256": compute_sha256(stdout_log_path),
    }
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
        txt = open(msg_path, "r", encoding="utf-8", errors="replace").read(4096)
        m = re.search(r"For use by\\s+(.+)", txt)
        if not m:
            reasons.append("Missing 'For use by ...' license attribution in MSG")
        else:
            header = m.group(1).strip()
            if "solidsquad" in header.lower():
                reasons.append("Unauthorized attribution in MSG header: '%s'" % header)
            elif not any(org.lower() in header.lower() for org in authorized_orgs):
                reasons.append("Unverified organization in MSG header: '%s'" % header)
    if stdout_path and os.path.isfile(stdout_path):
        stxt = open(stdout_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\\s+(\\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {"corroborating_attribution_pass": len(reasons) == 0, "msg_header": header, "flexnet_server": server, "reasons": reasons}


def _parse_dat_and_msg_strict(dc_job, dc_dat_path, dc_msg_path, dc_stdout_path, launch_epoch):
    reasons = []
    if not dc_stdout_path or not os.path.isfile(dc_stdout_path):
        reasons.append("missing wrapper stdout: %s" % dc_stdout_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_stdout_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale wrapper stdout (mtime < launch_epoch)")
        out = open(dc_stdout_path, "r", encoding="utf-8", errors="replace").read()
        out_l = out.lower()
        for bad in ("abaqus error", "problem during linking", "problem during compilation", "exited with error", "aborted with system error"):
            if bad in out_l:
                reasons.append("stdout failure marker '%s'" % bad)
        if not re.search(r"Abaqus\\s+JOB\\s+" + re.escape(dc_job) + r"\\s+COMPLETED\\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)
    if not dc_dat_path or not os.path.isfile(dc_dat_path) or os.path.getsize(dc_dat_path) <= 0:
        reasons.append("missing or empty DAT: %s" % dc_dat_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_dat_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale DAT (mtime < launch_epoch)")
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if not re.search(r"\\bANALYSIS\\s+DATACHECK\\s+COMPLETE\\b", dat_txt, re.I):
            reasons.append("DAT missing calibrated 'ANALYSIS DATACHECK COMPLETE' banner")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\\s+(\\d+)\\s+FATAL\\s+ERROR", r"WITH\\s+(\\d+)\\s+ERROR\\s+MESSAGES", r"(\\d+)\\s+FATAL\\s+ERRORS"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT positive error count (%s)" % m.group(0))
    if not dc_msg_path or not os.path.isfile(dc_msg_path) or os.path.getsize(dc_msg_path) <= 0:
        reasons.append("missing or empty MSG: %s" % dc_msg_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_msg_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale MSG (mtime < launch_epoch)")
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt or "terminated from a user subroutine" in msg_txt.lower() or re.search(r"^\\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit error/termination")
    lic = verify_hpc_license_attribution_corroboration(dc_msg_path, dc_stdout_path)
    if not lic["corroborating_attribution_pass"]:
        reasons.extend(lic["reasons"])
    return reasons, lic


def verify_hpc_datacheck_strict_v3(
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
    expected_uel_sha256=None,
    expected_inp_sha256=None,
    dc_rc=None,
    launch_epoch=None,
    timed_out_reason=None,
    solver_process_exited=None,
):
    """
    P309-HPC-PROCESS-01 & COPY-01 & RECEIPT-01:
      - Requires explicit exec_record_path (NO default solver_process_exited=True!);
      - Binds receipt to executed attempt_inp_path, attempt_uel_path, dat, msg, stdout,
        exec_record, attempt_id, reservation_id, attempt_dir, and dc_job!
    """
    reasons = []
    exec_sha = None
    if not exec_record_path or not os.path.isfile(exec_record_path):
        reasons.append("P309-HPC-PROCESS-01: missing mandatory execution record: %r" % exec_record_path)
        er = {}
    else:
        exec_sha = compute_sha256(exec_record_path)
        er = json.load(open(exec_record_path, "r", encoding="utf-8"))
        if er.get("solver_process_exited") is not True:
            reasons.append("P309-HPC-PROCESS-01: execution record reports solver_process_exited is not True")
        if er.get("descendants_verified_dead") is False:
            reasons.append("P309-HPC-PROCESS-01: descendant processes not verified dead")
        if er.get("timed_out_reason") is not None:
            reasons.append("P309-HPC-PROCESS-01: execution timed out: %s" % er.get("timed_out_reason"))
        if dc_rc is None:
            dc_rc = er.get("returncode")
        if launch_epoch is None:
            launch_epoch = er.get("launch_epoch")
        if solver_process_exited is None:
            solver_process_exited = er.get("solver_process_exited")
        if timed_out_reason is None:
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
        "passed": len(reasons) == 0,
        "attempt_id": attempt_id,
        "reservation_id": reservation_id,
        "attempt_dir": os.path.abspath(attempt_dir),
        "dc_job": dc_job,
        "dc_rc": int(dc_rc) if dc_rc is not None else None,
        "timed_out_reason": timed_out_reason,
        "solver_process_exited": bool(solver_process_exited),
        "launch_epoch": launch_epoch,
        "verified_at_utc": utc_now_iso(),
        "manifest_sha256": manifest_sha256,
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


def verify_datacheck_receipt_for_solve_v3(
    receipt_path,
    pkg_dir,
    ledger_path,
    expected_dc_job,
    expected_dc_reservation_id,
    solve_attempt_inp_path,
    solve_attempt_uel_path,
    expected_uel_sha256=None,
):
    """
    P309-HPC-RECEIPT-01 & COPY-01: Reopen and rehash EVERY original datacheck artifact
    (.dat, .msg, stdout, exec_record, executed inp/uel) plus verify job/reservation/ledger
    identity AND exact solve attempt file match before authorizing solve!
    """
    reasons = []
    if not receipt_path or not os.path.isfile(receipt_path):
        return {"authorized": False, "reasons": ["Missing datacheck receipt: %r" % receipt_path]}
    rcpt = json.load(open(receipt_path, "r", encoding="utf-8"))

    if rcpt.get("passed") is not True or rcpt.get("dc_rc") != 0 or rcpt.get("solver_process_exited") is not True or rcpt.get("timed_out_reason") is not None:
        reasons.append("Datacheck receipt status/exit/timeout check failed")
    if rcpt.get("dc_job") != expected_dc_job:
        reasons.append("Cross-job receipt mismatch (%r != %r)" % (rcpt.get("dc_job"), expected_dc_job))
    if rcpt.get("reservation_id") != expected_dc_reservation_id:
        reasons.append("Cross-reservation receipt mismatch (%r != %r)" % (rcpt.get("reservation_id"), expected_dc_reservation_id))

    if ledger_path and os.path.isfile(ledger_path):
        ldg = json.load(open(ledger_path, "r", encoding="utf-8"))
        res_k = "N1_DC::%s" % rcpt.get("attempt_id")
        res_v = ldg.get("reservations", {}).get(res_k)
        if not res_v or res_v.get("reservation_id") != expected_dc_reservation_id:
            reasons.append("Ledger missing matching N1_DC reservation for receipt (%r)" % res_k)
        elif str(res_v.get("status", "")).startswith(("FAILED", "TERMINATED")):
            reasons.append("Ledger N1_DC reservation shows failed/terminated status (%s)" % res_v.get("status"))

    # Reopen and rehash ALL original DC artifacts on disk!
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
            reasons.append("Missing reopened receipt artifact %s=%r" % (p_key, fp))
        elif not exp_h or compute_sha256(fp) != exp_h:
            reasons.append("Tampered/changed receipt artifact hash for %s" % p_key)

    # Re-parse reopened DAT/MSG/stdout with launch_epoch freshness!
    if rcpt.get("dc_dat_path") and rcpt.get("dc_msg_path") and rcpt.get("dc_stdout_path"):
        parse_reasons, _ = _parse_dat_and_msg_strict(
            expected_dc_job, rcpt.get("dc_dat_path"), rcpt.get("dc_msg_path"),
            rcpt.get("dc_stdout_path"), rcpt.get("launch_epoch"),
        )
        reasons.extend(["Reopened artifact check failed: " + r for r in parse_reasons])

    # Verify solve's executed attempt copies match both receipt AND Package 310 manifest
    solve_chk = verify_executed_attempt_copies(
        solve_attempt_inp_path, solve_attempt_uel_path,
        rcpt.get("inp_sha256"), expected_uel_sha256 or rcpt.get("uel_sha256"),
    )
    if not solve_chk["verified"]:
        reasons.extend(solve_chk["reasons"])

    prov = verify_package_provenance(pkg_dir, expected_uel_sha256=rcpt.get("uel_sha256"))
    if not prov["verified"]:
        reasons.extend(prov["reasons"])
    elif prov["manifest_sha256"] != rcpt.get("manifest_sha256"):
        reasons.append("Package manifest changed since datacheck receipt")

    return {"authorized": len(reasons) == 0, "receipt_sha256": compute_sha256(receipt_path), "reasons": reasons}


def collect_and_manifest_n1_raw_outputs(attempt_dir, job_prefix, launch_epoch, sta_path, out_manifest_path):
    """
    P309-HPC-INTEGRATION-02 (N1 raw collection): Verify freshness & record hashes for ALL
    authentic raw solver outputs (.sta/.msg/.dat/.fil/.odb + CSVs) required by frozen N1 auditor.
    """
    reasons = []
    uniq_incs = parse_unique_accepted_sta_increments(sta_path)
    raw_files = {}
    for ext in REQUIRED_RAW_SOLVER_EXTS:
        fp = os.path.join(attempt_dir, job_prefix + ext)
        if not os.path.isfile(fp) or os.path.getsize(fp) <= 0:
            reasons.append("Missing/empty required N1 raw artifact: %s" % fp)
            continue
        if os.path.getmtime(fp) < (float(launch_epoch) - 1.0):
            reasons.append("Stale N1 raw artifact (mtime < launch_epoch): %s" % fp)
            continue
        raw_files[ext] = {"path": os.path.abspath(fp), "sha256": compute_sha256(fp), "bytes": int(os.path.getsize(fp))}

    promoted_csvs = {}
    for fn in GENERIC_SOLVER_CSVS:
        src = os.path.join(attempt_dir, fn)
        if not os.path.isfile(src):
            if fn in ("uel_energy_balance.csv", "uel_u5_state_audit.csv"):
                reasons.append("Missing required generic UEL CSV: %s" % fn)
            continue
        if os.path.getmtime(src) < (float(launch_epoch) - 1.0) or os.path.getsize(src) <= 0:
            reasons.append("Stale/empty generic UEL CSV: %s" % fn)
            continue
        dst = os.path.join(attempt_dir, "%s_%s" % (job_prefix, fn))
        with open(src, "rb") as rf, open(dst, "wb") as wf:
            wf.write(rf.read())
        promoted_csvs[fn] = {"promoted_path": os.path.abspath(dst), "sha256": compute_sha256(dst), "bytes": int(os.path.getsize(dst))}

    manifest = {
        "ready_for_frozen_n1_audit": len(reasons) == 0,
        "attempt_dir": os.path.abspath(attempt_dir),
        "job_prefix": job_prefix,
        "unique_accepted_sta_increments": len(uniq_incs),
        "raw_solver_artifacts": raw_files,
        "promoted_solver_csvs": promoted_csvs,
        "reasons": reasons,
    }
    _atomic_write_json(out_manifest_path, manifest)
    if reasons:
        raise RuntimeError("N1 raw output collection failed: %r" % reasons)
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 310 minimal N1 HPC closure gate")
    ap.add_argument("--verify-provenance", action="store_true")
    ap.add_argument("--verify-attempt-copies", action="store_true")
    ap.add_argument("--prepare-attempt", action="store_true")
    ap.add_argument("--update-ledger", action="store_true")
    ap.add_argument("--verify-datacheck", action="store_true")
    ap.add_argument("--verify-solve-precondition", action="store_true")
    ap.add_argument("--collect-n1-outputs", action="store_true")
    ap.add_argument("--run-monitored-cmd", action="store_true")
    ap.add_argument("--pkg-dir", default=HERE)
    ap.add_argument("--inp-path", default=None)
    ap.add_argument("--uel-path", default=None)
    ap.add_argument("--expected-inp-sha256", default=None)
    ap.add_argument("--expected-uel-sha256", default=None)
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--ledger-path", default=None)
    ap.add_argument("--attempt-id", default=None)
    ap.add_argument("--reservation-id", default=None)
    ap.add_argument("--step-key", default=None)
    ap.add_argument("--status", default=None)
    ap.add_argument("--dc-job", default=None)
    ap.add_argument("--dc-dat", default=None)
    ap.add_argument("--dc-msg", default=None)
    ap.add_argument("--dc-stdout", default=None)
    ap.add_argument("--exec-record", default=None)
    ap.add_argument("--receipt-out", default=None)
    ap.add_argument("--dc-receipt", default=None)
    ap.add_argument("--job-prefix", default="PK_C3_STAGE_N1_C0_CONSTR")
    ap.add_argument("--sta-path", default=None)
    ap.add_argument("--stdout-log", default=None)
    ap.add_argument("--manifest-out", default=None)
    ap.add_argument("--launch-epoch", type=float, default=None)
    ap.add_argument("--inactivity-s", type=float, default=7200.0)
    ap.add_argument("--wall-s", type=float, default=28800.0)
    ap.add_argument("cmd_args", nargs="*")
    args = ap.parse_args(argv)

    if args.verify_provenance:
        r = verify_package_provenance(args.pkg_dir, args.expected_uel_sha256, args.inp_path, args.expected_inp_sha256)
        print(json.dumps(r, indent=2))
        return 0 if r["verified"] else 61

    if args.verify_attempt_copies:
        r = verify_executed_attempt_copies(args.inp_path, args.uel_path, args.expected_inp_sha256, args.expected_uel_sha256)
        print(json.dumps(r, indent=2))
        return 0 if r["verified"] else 62

    if args.prepare_attempt:
        r = prepare_immutable_attempt_dir(args.attempt_dir, args.ledger_path, args.attempt_id, args.step_key, args.reservation_id, {"inp_path": args.inp_path})
        print(json.dumps(r, indent=2))
        return 0

    if args.update_ledger:
        r = update_ledger_lifecycle(args.ledger_path, args.step_key, args.attempt_id, args.reservation_id, args.status)
        print(json.dumps(r, indent=2))
        return 0

    if args.run_monitored_cmd:
        r = monitor_hpc_command_with_unique_increment_watchdog(
            cmd=args.cmd_args, work_dir=args.attempt_dir or HERE, stdout_log_path=args.stdout_log,
            sta_path=args.sta_path, inactivity_limit_s=args.inactivity_s, total_wall_limit_s=args.wall_s,
            exec_record_out=args.exec_record, attempt_id=args.attempt_id, reservation_id=args.reservation_id,
        )
        print(json.dumps({k: v for k, v in r.items() if k != "stdout"}, indent=2))
        return 0 if (r["returncode"] == 0 and r["timed_out_reason"] is None) else 69

    if args.verify_datacheck:
        prov = verify_package_provenance(args.pkg_dir, expected_uel_sha256=args.expected_uel_sha256)
        if not prov["verified"]:
            print(json.dumps(prov, indent=2))
            return 61
        r = verify_hpc_datacheck_strict_v3(
            attempt_id=args.attempt_id, reservation_id=args.reservation_id, attempt_dir=args.attempt_dir,
            dc_job=args.dc_job, dc_dat_path=args.dc_dat, dc_msg_path=args.dc_msg, dc_stdout_path=args.dc_stdout,
            attempt_inp_path=args.inp_path, attempt_uel_path=args.uel_path,
            manifest_sha256=prov["manifest_sha256"], exec_record_path=args.exec_record,
            expected_uel_sha256=args.expected_uel_sha256, expected_inp_sha256=args.expected_inp_sha256,
        )
        if args.receipt_out:
            _atomic_write_json(args.receipt_out, r)
        print(json.dumps(r, indent=2))
        return 0 if r["passed"] else 66

    if args.verify_solve_precondition:
        r = verify_datacheck_receipt_for_solve_v3(
            args.dc_receipt, args.pkg_dir, args.ledger_path, args.dc_job, args.reservation_id,
            args.inp_path, args.uel_path, expected_uel_sha256=args.expected_uel_sha256,
        )
        print(json.dumps(r, indent=2))
        return 0 if r["authorized"] else 62

    if args.collect_n1_outputs:
        r = collect_and_manifest_n1_raw_outputs(args.attempt_dir, args.job_prefix, args.launch_epoch, args.sta_path, args.manifest_out)
        print(json.dumps(r, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

RUN_N1_DATACHECK_310_SH = """#!/bin/bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ATTEMPT_ID="${1:-n1_dc_$(date -u +%Y%m%dT%H%M%SZ)}"
RESERVATION_ID="${2:-RES_N1_DC_${ATTEMPT_ID}}"
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_310_case3_stage_n1_hpc_closure"
ATTEMPT_DIR="${RUN_ROOT}/attempts/${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n1_once_only_ledger.json"

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
EXPECTED_INP_SHA="$(python3 -c "import json; print(json.load(open('${PKG_DIR}/PACKAGE_MANIFEST.json'))['files']['${INP_NAME}'])")"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --verify-provenance --pkg-dir "${PKG_DIR}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --step-key "N1_DC" --inp-path "${PKG_DIR}/${INP_NAME}"

cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"

# P309-HPC-COPY-01: Mandatory byte-hash verification of ACTUAL executed attempt files before Abaqus
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --verify-attempt-copies --inp-path "${ATTEMPT_DIR}/${INP_NAME}" --uel-path "${ATTEMPT_DIR}/${USER_SUB}" --expected-inp-sha256 "${EXPECTED_INP_SHA}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"

cd "${ATTEMPT_DIR}"
if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_DC" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "RUNNING"
set +e
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --run-monitored-cmd --attempt-dir "${ATTEMPT_DIR}" --stdout-log "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" --exec-record "${ATTEMPT_DIR}/${DC_NAME}_exec_record.json" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --inactivity-s 1800 --wall-s 3600 -- abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive
MON_RC=$?
set -e

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" \\
    --verify-datacheck \\
    --pkg-dir "${PKG_DIR}" \\
    --attempt-dir "${ATTEMPT_DIR}" \\
    --attempt-id "${ATTEMPT_ID}" \\
    --reservation-id "${RESERVATION_ID}" \\
    --dc-job "${DC_NAME}" \\
    --dc-dat "${ATTEMPT_DIR}/${DC_NAME}.dat" \\
    --dc-msg "${ATTEMPT_DIR}/${DC_NAME}.msg" \\
    --dc-stdout "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" \\
    --exec-record "${ATTEMPT_DIR}/${DC_NAME}_exec_record.json" \\
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \\
    --uel-path "${ATTEMPT_DIR}/${USER_SUB}" \\
    --expected-inp-sha256 "${EXPECTED_INP_SHA}" \\
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}" \\
    --receipt-out "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_DC" --attempt-id "${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "COMPLETED"
echo "${DC_NAME}: PKG310_N1_DATACHECK_PASS (attempt=${ATTEMPT_ID}, mon_rc=${MON_RC})"
"""

SUBMIT_N1_310_PBS = """#!/bin/bash
#PBS -N M1_MC_C3_STAGE_N1_P310
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratch9/pr21vyci/runs/mode1_310_case3_stage_n1_hpc_closure/pbs_n1_p310.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_310_case3_stage_n1_hpc_closure"
PKG_DIR="${RUN_ROOT}/pkg310"
ATTEMPT_ID="${PBS_JOBID:-n1_solve_manual}"
RESERVATION_ID="${MC3_N1_SOLVE_RESERVATION_ID:-RES_N1_SOLVE_${ATTEMPT_ID}}"
DC_RESERVATION_ID="${MC3_N1_DC_RESERVATION_ID:?Must provide exact authorized N1_DC reservation ID}"
ATTEMPT_DIR="${RUN_ROOT}/attempts/n1_solve_${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n1_once_only_ledger.json"

export JOB_NAME="M1_MC_C3_STAGE_N1_P310"
export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"
source "${PKG_DIR}/job_notifications.sh"
notification_load_config
notification_install_terminal_trap
notify_start

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

DC_JOB="PK_C3_STAGE_N1_C0_CONSTR_DC"
SOLVE_JOB="PK_C3_STAGE_N1_C0_CONSTR"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"
EXPECTED_INP_SHA="$(python3 -c "import json; print(json.load(open('${PKG_DIR}/PACKAGE_MANIFEST.json'))['files']['${INP_NAME}'])")"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" --attempt-id "n1_solve_${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --step-key "N1_SOLVE" --inp-path "${PKG_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"

# Verify exact attempt copies AND reopen/rehash original DC receipt & artifacts before solve!
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" \\
    --verify-solve-precondition \\
    --pkg-dir "${PKG_DIR}" \\
    --ledger-path "${LEDGER_PATH}" \\
    --dc-receipt "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json" \\
    --dc-job "${DC_JOB}" \\
    --reservation-id "${DC_RESERVATION_ID}" \\
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \\
    --uel-path "${ATTEMPT_DIR}/${USER_SUB}" \\
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}"

cd "${ATTEMPT_DIR}"
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_SOLVE" --attempt-id "n1_solve_${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "RUNNING"
LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
set +e
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" \\
    --run-monitored-cmd \\
    --attempt-dir "${ATTEMPT_DIR}" \\
    --sta-path "${ATTEMPT_DIR}/${SOLVE_JOB}.sta" \\
    --stdout-log "${ATTEMPT_DIR}/${SOLVE_JOB}_wrapper_stdout.txt" \\
    --exec-record "${ATTEMPT_DIR}/${SOLVE_JOB}_exec_record.json" \\
    --attempt-id "n1_solve_${ATTEMPT_ID}" \\
    --reservation-id "${RESERVATION_ID}" \\
    --inactivity-s 7200 \\
    --wall-s 28800 \\
    -- abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="16 gb" interactive
SOLVE_RC=$?
set -e

if [ "${SOLVE_RC}" -ne 0 ]; then
    python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_SOLVE" --attempt-id "n1_solve_${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "FAILED_RC_${SOLVE_RC}"
    exit "${SOLVE_RC}"
fi

# Retain and hash-manifest ALL authentic N1 raw artifacts for frozen Stage N auditor!
python3 "${PKG_DIR}/stage_n1_hpc_closure.py" \\
    --collect-n1-outputs \\
    --attempt-dir "${ATTEMPT_DIR}" \\
    --job-prefix "${SOLVE_JOB}" \\
    --launch-epoch "${LAUNCH_EPOCH}" \\
    --sta-path "${ATTEMPT_DIR}/${SOLVE_JOB}.sta" \\
    --manifest-out "${RUN_ROOT}/N1_RAW_OUTPUT_RETRIEVAL_MANIFEST.json"

python3 "${PKG_DIR}/stage_n1_hpc_closure.py" --update-ledger --ledger-path "${LEDGER_PATH}" --step-key "N1_SOLVE" --attempt-id "n1_solve_${ATTEMPT_ID}" --reservation-id "${RESERVATION_ID}" --status "COMPLETED"
"""

SMOKE_IMPORT_310_PY = '''# -*- coding: utf-8 -*-
"""Package 310 offline smoke & manifest verification (0 Abaqus runs, 0 HPC SSH/PBS)."""
import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg310_n1", os.path.join(HERE, "stage_n1_hpc_closure.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

prov = mod.verify_package_provenance(
    HERE,
    expected_uel_sha256="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E",
    inp_path=os.path.join(HERE, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
)
assert prov["verified"] is True, prov["reasons"]
print("PKG310_N1_CLOSURE_SMOKE_PASS (manifest=%s)" % prov["manifest_sha256"])
'''


def build_package310():
    b308 = _load("build310_b308", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py"))
    b309 = _load("build310_b309", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package309.py"))
    assert b308.verify_frozen_pkg307_untouched()["all_match"] is True
    for rel, exp in b309.FROZEN_PKG308_EXPECTED_SHA.items():
        assert sha256_file(os.path.join(REPO_ROOT, rel.replace("/", os.sep))) == exp
    assert sha256_file(os.path.join(PKG309_DIR, "PACKAGE_MANIFEST.json")) == FROZEN_PKG309_MANIFEST_SHA
    assert sha256_file(PKG304_UEL) == EXPECTED_UEL_V3_R2_SHA

    sn = _load("build310_pkg307_npf", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
    sl, ml = sn.sl, sn.ml

    os.makedirs(PKG310_DIR, exist_ok=True)
    shutil.copy2(PKG304_UEL, os.path.join(PKG310_DIR, "f42_mixed_uel_v3_r2.for"))
    shutil.copy2(NOTIF_SH, os.path.join(PKG310_DIR, "job_notifications.sh"))

    src_c0 = ORIG_C0_INP if os.path.isfile(ORIG_C0_INP) else REPO_C0_INP
    mesh = sl.parse_case3_mesh_and_sets_from_inp(src_c0)
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}
    n1_inp_dst = os.path.join(PKG310_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        n1_inp_dst, nodes, quads, tris, nsets, equations,
        props_mat, h_zero, sn.build_stage_n1_step_lines(), lb0, ub1,
        pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
        heading="PK_C3_STAGE_N1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG310 N1 CLOSURE LF)",
    )
    raw_inp = open(n1_inp_dst, "rb").read().replace(b"\r\n", b"\n")
    with open(n1_inp_dst, "wb") as fh:
        fh.write(raw_inp)
    deck_val = sn.validate_serialized_stage_n_deck_strict(n1_inp_dst, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12)

    write_lf(os.path.join(PKG310_DIR, "stage_n1_hpc_closure.py"), STAGE_N1_HPC_CLOSURE_PY)
    write_lf(os.path.join(PKG310_DIR, "run_n1_datacheck_hpc.sh"), RUN_N1_DATACHECK_310_SH)
    write_lf(os.path.join(PKG310_DIR, "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"), SUBMIT_N1_310_PBS)
    write_lf(os.path.join(PKG310_DIR, "smoke_import.py"), SMOKE_IMPORT_310_PY)

    n2_checklist = {
        "scope": "SEPARATE_CONDITIONAL_POST_N1_REQUIREMENTS_DO_NOT_BLOCK_N1",
        "items": [
            {
                "id": "P309-HPC-DONOR-02",
                "condition": "Required AFTER N1 solve completes, BEFORE authorizing N2 receiver preparation",
                "requirements": [
                    "Bind N1 donor state .npz to exact 4671 physical elements, unique sorted 4813 node IDs, exact (eid, kpt) pairs across 18297 Gauss points",
                    "Enforce finite scalar RF2, full lower-bound lb consistency, max_inc_exhausted=False, and authentic chronological equilibrium records matching frozen evaluate_n1_donor_eligibility",
                ],
            },
            {
                "id": "P309-HPC-TRANSFER-02",
                "condition": "Required AFTER N1 acceptance, BEFORE N2 datacheck/solve",
                "requirements": [
                    "Validate actual finite metrics and recompute hashes of F1852 causal indicator, receiver mesh, mapped displacement/damage/history fields, and serialized Hold displacement BC",
                    "Reject unchanged-mesh substitution (canvas node/element SHA identity), NaN metrics, and false-positive manifests",
                ],
            },
            {
                "id": "P309-HPC-INTEGRATION-02-RECEIVER-BUILD",
                "condition": "Required ONLY once authentic N1 donor exists",
                "requirements": [
                    "Execute frozen 305/307 N1 scientific extraction -> F1852 causal receiver generation -> GP history & nodal damage transfer -> serialized N2 deck creation",
                ],
            },
        ],
    }
    write_lf(os.path.join(PKG310_DIR, "N2_CONDITIONAL_REQUIREMENTS_CHECKLIST.json"), json.dumps(n2_checklist, indent=2, sort_keys=True) + "\n")

    pkg_files = [
        "N2_CONDITIONAL_REQUIREMENTS_CHECKLIST.json",
        "PK_C3_STAGE_N1_C0_CONSTR.inp",
        "f42_mixed_uel_v3_r2.for",
        "job_notifications.sh",
        "run_n1_datacheck_hpc.sh",
        "smoke_import.py",
        "stage_n1_hpc_closure.py",
        "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
    ]
    manifest = {
        "package": "310_method_c_case3_stage_n1_hpc_closure",
        "frozen_stage_n_reference_commit": "199a50dec8f4a599f8f7ae08b25d459796d3cc6d",
        "frozen_package_309_manifest_sha256": FROZEN_PKG309_MANIFEST_SHA,
        "execution_status": "OFFLINE_N1_READINESS_CLOSED_WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS",
        "telegram_notification_contract": "UNRESOLVED",
        "reference_uel_unchanged": {
            "path": "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
            "sha256": EXPECTED_UEL_V3_R2_SHA,
        },
        "files": {fn: sha256_file(os.path.join(PKG310_DIR, fn)) for fn in sorted(pkg_files)},
    }
    man_path = os.path.join(PKG310_DIR, "PACKAGE_MANIFEST.json")
    write_lf(man_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    qsub_cmd = (
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        '-RemoteCommand "qsub -q entry_imfdfkmq %s/pkg310/submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"' % REMOTE_RUN_ROOT
    )
    auth_files = {fn: sha256_file(os.path.join(PKG310_DIR, fn)).lower() for fn in sorted(pkg_files + ["PACKAGE_MANIFEST.json"])}
    auth_manifest = {
        "acceptance": {
            "M1_MC_C3_STAGE_N1_P310": "Minimal N1-only Stage N1 constrained C0 donor (4671 phys elems, 4812 U5 nodes, unchanged UEL DF936C9F, 1 CPU serial, Step-1 0.05 mm -> Step-2 0.0575 mm) closing all P309-HPC-* N1 blockers (RECEIPT-01, PROCESS-01, WATCHDOG-02, LEDGER-01, COPY-01, N1 retrieval manifest); N2 conditionally separated."
        },
        "adapter": "mode1-qualified-batch-v2",
        "automatic_retry": False,
        "batch_name": "MODE1_METHOD_C_CASE3_STAGE_N1_HPC_PKG310",
        "configuration": "MODE1_BASELINE",
        "execution_status": "OFFLINE_CANDIDATE_NOT_SUBMITTED_WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS",
        "telegram_notification_contract": "UNRESOLVED",
        "files": auth_files,
        "hours_valid": 24,
        "jobs": [
            {
                "command": qsub_cmd,
                "command_sha256": sha256_text_lower(qsub_cmd),
                "cpus": 1,
                "datacheck": "PK_C3_STAGE_N1_C0_CONSTR_DC.dat",
                "depends_on": [],
                "execution": "single-rank serial",
                "id": "M1_MC_C3_STAGE_N1_P310",
                "input": "PK_C3_STAGE_N1_C0_CONSTR.inp",
                "max_submissions": 1,
                "memory_gb": 16,
                "pbs": "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
                "purpose": "Single bounded N1 constrained C0 donor solve on officially licensed HPC (or verified local Abaqus) closing all P309-HPC N1 blockers with N2 deferred to authentic N1 acceptance.",
                "queue": "entry_imfdfkmq",
                "walltime_hours": 8,
            }
        ],
        "max_submissions": 1,
        "remote_run_dir": REMOTE_RUN_ROOT,
        "runtime_root": REMOTE_RUN_ROOT + "/runtime",
        "scientific_predecessor_review": "Reconciles HND-METHODC-CASE3-PKG309-OFFLINE-20261208-001 (77EE7DE5...): closes all P309-HPC N1 blockers offline while keeping 199a50dec & Pkg 309 frozen and cumulative PBS 113 unchanged.",
        "scientific_scope": "MODE1",
        "technical_stage": "MODE1_BASELINE",
    }
    auth_path = os.path.join(PKG310_DIR, "M1_MC_C3_STAGE_N1_PKG310_HPC_AUTHORIZATION.json")
    write_lf(auth_path, json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")

    out = {
        "package": "310_method_c_case3_stage_n1_hpc_closure",
        "execution_counts": {"local_abaqus_runs": 0, "hpc_pbs_submissions": 0, "hpc_ssh_connections": 0, "cumulative_pbs_submissions_preserved": 113},
        "frozen_stage_n_199a50dec_preserved": True,
        "frozen_package_309_preserved": True,
        "deck_n0_deck_01_validation": deck_val,
        "package_310_manifest_sha256": sha256_file(man_path),
        "authorization_manifest_sha256": sha256_file(auth_path),
        "telegram_notification_contract": "UNRESOLVED",
    }
    with open(OUT_READINESS_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    r = build_package310()
    print("PKG310_BUILT:", r["package_310_manifest_sha256"])
    print("AUTH_SHA256:", r["authorization_manifest_sha256"])
