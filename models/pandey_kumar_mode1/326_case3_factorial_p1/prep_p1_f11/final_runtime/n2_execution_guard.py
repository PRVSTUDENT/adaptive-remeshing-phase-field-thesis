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
    """Run command with accepted-increment inactivity watchdog and walltime cap."""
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
                uniq = parse_unique_accepted_sta_increments(sta_path)
                if len(uniq) > last_unique_count:
                    last_unique_count = len(uniq)
                    last_accepted_epoch = now
                if (now - last_accepted_epoch) > float(inactivity_limit_s):
                    timed_out_reason = "UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.3fs" % float(inactivity_limit_s)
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
        "unique_accepted_increments_observed": int(len(parse_unique_accepted_sta_increments(sta_path))),
        "stdout_log_path": os.path.abspath(stdout_log_path),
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


def verify_run_binding_prelaunch(binding_path, expected_reservation_id=None, expected_manifest_sha256=None, expected_inp_sha256=None, expected_uel_sha256=None, expected_job_id=None, expected_dc_job=None, attempt_inp_path=None, attempt_uel_path=None, mandatory=True):
    """Fail-closed PRE-LAUNCH runtime binding verification (iter33 FINAL package).

    Verifies engine-deployed binding JSON against caller-trusted expected identities
    and rehashes executed attempt copies BEFORE any solver launch. Returns
    {"authorized": bool, "reasons": [...], "binding": dict|None}.

    MANDATORY MODE (iter33 hardening, default True): EVERY expected identity and
    BOTH executed-copy paths are required. A missing/empty expected identity, a
    missing copy path, or a missing/empty binding field rejects the check. This
    closes the iter32 proposal's optional-argument weakness (FACT33-B02) for the
    scoped P1 execution path: with mandatory=True the launch cannot proceed on
    partially supplied expectations. mandatory=False restores the legacy
    optional semantics (kept only for backward compatibility; the FINAL P1 PBS
    never uses it).
    """
    reasons = []
    if mandatory:
        for _name, _val in (("expected_reservation_id", expected_reservation_id),
                            ("expected_manifest_sha256", expected_manifest_sha256),
                            ("expected_inp_sha256", expected_inp_sha256),
                            ("expected_uel_sha256", expected_uel_sha256),
                            ("expected_job_id", expected_job_id),
                            ("expected_dc_job", expected_dc_job),
                            ("attempt_inp_path", attempt_inp_path),
                            ("attempt_uel_path", attempt_uel_path)):
            if not str(_val or "").strip():
                reasons.append("Mandatory pre-launch verification input missing: %s" % _name)
    if not binding_path or not os.path.isfile(binding_path):
        return {"authorized": False, "reasons": reasons + ["Missing mandatory runtime binding JSON: %r" % binding_path], "binding": None}
    try:
        with open(binding_path, "r", encoding="utf-8") as bf:
            bnd = json.load(bf)
    except Exception as exc:
        return {"authorized": False, "reasons": reasons + ["Invalid runtime binding JSON: %s" % exc], "binding": None}
    if not isinstance(bnd, dict):
        return {"authorized": False, "reasons": reasons + ["Runtime binding JSON is not an object"], "binding": None}
    b_res = str(bnd.get("solve_reservation_id") or bnd.get("reservation_id") or "")
    if not b_res.strip():
        reasons.append("Runtime binding missing mandatory reservation identity")
    if expected_reservation_id is not None and b_res != str(expected_reservation_id):
        reasons.append("Runtime binding reservation_id mismatch (%r != %r)" % (b_res, expected_reservation_id))
    if expected_manifest_sha256 is not None and str(bnd.get("manifest_sha256") or "").upper() != str(expected_manifest_sha256).upper():
        reasons.append("Runtime binding manifest_sha256 mismatch")
    if expected_inp_sha256 is not None and str(bnd.get("inp_sha256") or "").upper() != str(expected_inp_sha256).upper():
        reasons.append("Runtime binding inp_sha256 mismatch")
    if expected_uel_sha256 is not None and str(bnd.get("uel_sha256") or "").upper() != str(expected_uel_sha256).upper():
        reasons.append("Runtime binding uel_sha256 mismatch")
    if expected_job_id is not None and str(bnd.get("job_id") or "") != str(expected_job_id):
        reasons.append("Runtime binding job_id mismatch (%r != %r)" % (bnd.get("job_id"), expected_job_id))
    if expected_dc_job is not None and str(bnd.get("dc_job") or "") != str(expected_dc_job):
        reasons.append("Runtime binding dc_job mismatch (%r != %r)" % (bnd.get("dc_job"), expected_dc_job))
    if mandatory:
        for _field in ("manifest_sha256", "inp_sha256", "uel_sha256", ("solve_reservation_id", "reservation_id"), "job_id"):
            _fields = (_field,) if isinstance(_field, str) else _field
            if not any(str(bnd.get(_f) or "").strip() for _f in _fields):
                reasons.append("Runtime binding missing mandatory field: %s" % "/".join(_fields))
    if attempt_inp_path is not None or attempt_uel_path is not None:
        copy_chk = verify_executed_attempt_copies(attempt_inp_path, attempt_uel_path, expected_inp_sha256, expected_uel_sha256)
        if not copy_chk["verified"]:
            reasons.extend(copy_chk["reasons"])
    return {"authorized": len(reasons) == 0, "reasons": reasons, "binding": bnd}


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
    rw.add_argument("--binding-json", default=None)
    rw.add_argument("--expected-reservation-id", default=None)
    rw.add_argument("--expected-manifest-sha256", default=None)
    rw.add_argument("--expected-inp-sha256", default=None)
    rw.add_argument("--expected-uel-sha256", default=None)
    rw.add_argument("--expected-job-id", default=None)
    rw.add_argument("--expected-dc-job", default=None)
    rw.add_argument("--attempt-inp", default=None)
    rw.add_argument("--attempt-uel", default=None)
    rw.add_argument("--mandatory-binding", action="store_true",
                    help="iter33 FINAL: require ALL binding/expected/copy arguments (fail closed, rc45) before launch; the P1 FINAL PBS always passes this flag")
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
        _bind_any = (args.binding_json is not None or args.expected_reservation_id is not None or args.expected_manifest_sha256 is not None or args.expected_inp_sha256 is not None or args.expected_uel_sha256 is not None or args.expected_job_id is not None or args.expected_dc_job is not None or args.attempt_inp is not None or args.attempt_uel is not None)
        # iter33 FINAL: --mandatory-binding makes pre-launch verification UNCONDITIONAL:
        # it runs even when no binding argument is supplied (all expectations then
        # count as missing -> rc45, zero launches). Without the flag the legacy
        # iter32 optional semantics are preserved for other consumers.
        if getattr(args, "mandatory_binding", False) or _bind_any:
            _bres = verify_run_binding_prelaunch(binding_path=args.binding_json, expected_reservation_id=args.expected_reservation_id, expected_manifest_sha256=args.expected_manifest_sha256, expected_inp_sha256=args.expected_inp_sha256, expected_uel_sha256=args.expected_uel_sha256, expected_job_id=args.expected_job_id, expected_dc_job=args.expected_dc_job, attempt_inp_path=args.attempt_inp, attempt_uel_path=args.attempt_uel, mandatory=bool(getattr(args, "mandatory_binding", False)))
            if _bres["authorized"] and _bres.get("binding"):
                _bnd_res = str(_bres["binding"].get("solve_reservation_id") or _bres["binding"].get("reservation_id") or "")
                if _bnd_res != str(args.reservation_id):
                    _bres = {"authorized": False, "reasons": ["Runtime binding reservation_id != watchdog --reservation-id (%r != %r)" % (_bnd_res, args.reservation_id)], "binding": _bres["binding"]}
            print(json.dumps(_bres, indent=2))
            if not _bres["authorized"]:
                return 45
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
        )
        print(json.dumps({k: v for k, v in rec.items() if k != "stdout"}, indent=2))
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
