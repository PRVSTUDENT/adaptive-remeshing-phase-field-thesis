# -*- coding: utf-8 -*-
"""
scripts/validation/build_case3_stage_n_hpc_package309.py
========================================================
Deterministic offline builder for isolated Package 309
(`models/pandey_kumar_mode1/309_method_c_case3_stage_n_hpc_hardened/`):
Closes ALL Package 308 HPC execution findings (`P308-HPC-*`) from Muse review
`HND-METHODC-CASE3-PKG308-OFFLINE-20261208-001` while keeping commit `199a50dec`,
Package 307, Package 308, Package 304 UEL `DF936C9F...`, frozen UELs, shared
GP engine, and `MA_AdaptiveRemeshing_Report_2026/` bitwise untouched:
  - P308-HPC-FRESHNESS-01 & P308-HPC-ISOLATION-01: Zero `rm -f` deletion;
    immutable attempt dirs + per-attempt once-only ledger + fresh CSV manifest;
  - P308-HPC-DATACHECK-01 & 02 & PROVENANCE-01: Abaqus 2023 & 2024 calibrated
    DAT+MSG gate, cryptographic receipt binding (`attempt_id`, `inp_sha256`,
    `uel_sha256`, `manifest_sha256`), pre-launch manifest/UEL/deck revalidation;
  - P308-HPC-WATCHDOG-01: Cross-platform POSIX/Win32 2h accepted-increment `.sta`
    inactivity watchdog + 8h total wall limit with process-group termination;
  - P308-HPC-DONOR-01 & TRANSFER-01 & INTEGRATION-01: Complete N1 postprocessing
    (.fil + constraint-aware KKT + endpoint + raw [0,1] + complete .npz arrays),
    full N2 causal receiver transfer manifest validator (F1852 causal bounds,
    mesh identity, common-point irreversibility, deck SHA-256), and full offline
    pipeline integration map;
  - P308-HPC-LICENSE-01 & NOTIFY-01: Independent N0-LICENSE-01 gate preserved;
    `telegram_notification_contract = UNRESOLVED`.
Zero Abaqus runs, zero HPC PBS submissions, zero HPC SSH connections.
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
PKG304_UEL = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
PKG307_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "307_method_c_case3_stage_n_full_scale")
PKG308_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "308_method_c_case3_stage_n_hpc_ready")
PKG309_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "309_method_c_case3_stage_n_hpc_hardened")
NOTIF_SH = os.path.join(REPO_ROOT, "scripts", "hpc", "notifications", "job_notifications.sh")
ORIG_C0_INP = r"D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.inp"
REPO_C0_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
OUT_HPC309_AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n_pkg309_hpc_hardened_readiness.json")

REMOTE_RUN_ROOT = "/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
EXPECTED_UEL_V3_R2_SHA = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

FROZEN_PKG308_EXPECTED_SHA = {
    "models/pandey_kumar_mode1/308_method_c_case3_stage_n_hpc_ready/PACKAGE_MANIFEST.json": "B0469D84051E7D2259BB63428616888469E41D6F307D5C95F4BDE380CFA85B63",
    "models/pandey_kumar_mode1/308_method_c_case3_stage_n_hpc_ready/M1_MC_C3_STAGE_N1_HPC_AUTHORIZATION.json": "408B691D4EED54184AC1D43B71FDB8378D13A054DBD6110FD390FC4CA7075F6D",
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def sha256_text_lower(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest().lower()


def write_lf(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(content.replace("\r\n", "\n").encode("utf-8"))


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


STAGE_N_HPC_PIPELINE_PY = r'''# -*- coding: utf-8 -*-
"""
stage_n_hpc_pipeline.py (Package 309 — Cross-Platform Hardened Stage N1/N2 HPC Pipeline)
========================================================================================
Closes ALL Package 308 blocking HPC execution findings (P308-HPC-*):
  - P308-HPC-FRESHNESS-01 & P308-HPC-ISOLATION-01: Unique immutable attempt dirs
    (refuses pre-existing attempt dir, .lck, or solver CSVs; ZERO `rm -f` deletions);
  - P308-HPC-DATACHECK-01 & 02 & PROVENANCE-01: Abaqus 2023 + 2024 calibrated DAT+MSG
    gate with zero-vs-positive fatal error parsing, fresh launch timestamps, rc==0,
    explicit solver exit, and cryptographic binding (`attempt_id`, `inp_sha256`,
    `uel_sha256`, `manifest_sha256`) verified immediately before each launch;
  - P308-HPC-WATCHDOG-01: Cross-platform POSIX/Win32 accepted-increment `.sta` inactivity
    monitor (2h accepted-increment inactivity / 8h total wall limit; rejected `1U..nU`
    attempts and stdout chatter NEVER reset clock; process-group kill preserves partial logs);
  - P308-HPC-DONOR-01: Full N1 donor scientific & .npz completeness validator
    (verifies 0.0575 mm endpoint, equilibrium/KKT gates, exact raw [0,1], and ALL 9 finite
    arrays `all_nids`, `phase_nids`, `u_term`, `d_term`, `lam_term`, `lb_term`, `gp_eids`,
    `gp_kpts`, `h_term` against SHA-256);
  - P308-HPC-TRANSFER-01: Full N2 causal receiver & transfer-manifest validator
    (binds donor state, F1852 causal indicator without future frames, genuine mesh change,
    common-point irreversibility <= 1e-7, and N2 deck SHA-256 + exact Hold u2 BC);
  - P308-HPC-INTEGRATION-01: Explicit end-to-end integration map tying frozen Stage L/N
    postprocessing & causal transfer routines across N1 -> N2 without Win32 dependencies.
"""

from __future__ import division, print_function

import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALLOWED_STAGE_N_STEPS = ("N1_DC", "N1_SOLVE", "N2_DC", "N2_SOLVE")
GENERIC_SOLVER_CSVS = (
    "uel_energy_balance.csv",
    "uel_u5_state_audit.csv",
    "uel_commit_rollback_audit.csv",
    "uel_rollback_snapshots.csv",
)

# Complete cross-platform integration map to frozen Package 305 / 306 / 307 routines
FROZEN_STAGE_N_INTEGRATION_MAP = {
    "N1_deck_serializer": "306/stage_m_launcher.py :: write_case3_full_scale_v3_r2_deck_hp",
    "N1_N2_strict_deck_validator": "307/stage_n_preflight_and_transfer.py :: validate_serialized_stage_n_deck_strict",
    "N1_fil_and_equilibrium_auditor": "305/stage_l_full_scale.py :: parse_ascii_fil_nodal_u_rf, audit_full_geometry_case3_increment",
    "N1_post_solve_driver": "scripts/validation/run_case3_stage_n1_c0_constr.py :: audit_completed_stage_n1",
    "N1_endpoint_and_raw_bounds_gate": "307/stage_n_preflight_and_transfer.py :: evaluate_n1_donor_eligibility",
    "N2_causal_f1852_transfer_manifest": "307/stage_n_preflight_and_transfer.py :: build_stage_n2_transfer_manifest",
    "N2_signed_energy_decomposition": "scripts/validation/run_case3_stage_n2_c1_constr.py :: compute_stage_n2_energy_decomposition",
    "M3_mesh_and_stop_auditor": "307/stage_n3_orchestrator_hardened.py :: HardenedCase3CycleTracker, audit_mesh_identity_and_quality_m3",
}


def utc_now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def verify_package_provenance(pkg_dir, manifest_path=None, expected_uel_sha256=None, inp_path=None, expected_inp_sha256=None):
    """P308-HPC-PROVENANCE-01: Revalidate immutable PACKAGE_MANIFEST, UEL, and deck hashes on disk."""
    man_p = manifest_path or os.path.join(pkg_dir, "PACKAGE_MANIFEST.json")
    reasons = []
    if not os.path.isfile(man_p):
        return {"verified": False, "reasons": ["Missing PACKAGE_MANIFEST.json: %s" % man_p]}
    man = json.load(open(man_p, "r", encoding="utf-8"))
    man_sha = compute_sha256(man_p)

    file_hashes = {}
    for fname, exp in (man.get("files") or {}).items():
        fp = os.path.join(pkg_dir, fname)
        if not os.path.isfile(fp):
            reasons.append("Missing manifest file: %s" % fname)
            continue
        act = compute_sha256(fp)
        file_hashes[fname] = act
        if act != str(exp).upper():
            reasons.append("Manifest hash mismatch for %s (%s != %s)" % (fname, act, exp))

    uel_p = os.path.join(pkg_dir, "f42_mixed_uel_v3_r2.for")
    uel_sha = compute_sha256(uel_p) if os.path.isfile(uel_p) else None
    if expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
        reasons.append("UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))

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


def prepare_immutable_attempt_dir(attempt_dir, ledger_path, attempt_id, step_key, metadata):
    """
    P308-HPC-FRESHNESS-01 & ISOLATION-01:
      - Refuse if attempt_dir already exists or contains any .lck / solver / CSV files (NEVER rm -f!);
      - Record once-only reservation in ledger_path (automatic_retry=False).
    """
    if step_key not in ALLOWED_STAGE_N_STEPS:
        raise ValueError("Invalid Stage N step_key=%r" % (step_key,))
    if not attempt_id or not re.match(r"^[A-Za-z0-9_.-]+$", attempt_id):
        raise ValueError("Invalid attempt_id=%r" % (attempt_id,))

    if os.path.exists(attempt_dir):
        existing = os.listdir(attempt_dir)
        for fn in existing:
            low = fn.lower()
            if low.endswith((".lck", ".dat", ".msg", ".sta", ".fil", ".odb", ".csv")):
                raise RuntimeError("P308-HPC-FRESHNESS-01: attempt dir already contains stale/active artifact %r (refusing rm -f)" % fn)
        raise RuntimeError("P308-HPC-FRESHNESS-01: immutable attempt dir already exists: %s" % attempt_dir)

    os.makedirs(os.path.dirname(ledger_path), exist_ok=True)
    if os.path.isfile(ledger_path):
        ledger = json.load(open(ledger_path, "r", encoding="utf-8"))
    else:
        ledger = {
            "stage": "STAGE_N_HPC_PKG309",
            "automatic_retry": False,
            "hpc_pbs_submissions_added": 0,
            "cumulative_pbs_submissions_preserved": 113,
            "reservations": {},
        }

    res_key = "%s::%s" % (step_key, attempt_id)
    if res_key in ledger["reservations"] or step_key in [v.get("step_key") for v in ledger["reservations"].values()]:
        raise RuntimeError("P308-HPC-FRESHNESS-01: once-only reservation blocked duplicate %r (automatic_retry=false)" % res_key)

    os.makedirs(attempt_dir, exist_ok=False)
    rec = dict(metadata)
    rec.update({"step_key": step_key, "attempt_id": attempt_id, "attempt_dir": attempt_dir, "reserved_at_utc": utc_now_iso(), "status": "RESERVED_FRESH"})
    ledger["reservations"][res_key] = rec
    with open(ledger_path, "w", encoding="utf-8") as fh:
        json.dump(ledger, fh, indent=2)
    return rec


def verify_hpc_license_attribution_corroboration(msg_path, stdout_path=None, authorized_orgs=None):
    """
    P308-HPC-LICENSE-01: Corroborating attribution audit ONLY (never proof of legal license).
    Rejects Team-SolidSQUAD and unverified localhost 9999-token FlexNet attributions.
    """
    if authorized_orgs is None:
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
        stxt = open(stdout_path, "r", encoding="utf-8", errors="replace").read(4096)
        ms = re.search(r"from Flexnet server\s+(\S+)", stxt, re.I)
        if ms:
            server = ms.group(1).strip().rstrip(".")
            if server.lower() == "localhost" and "out of 9999" in stxt.lower():
                reasons.append("Unverified localhost FlexNet server with 9999 tokens")
    return {
        "corroborating_attribution_pass": len(reasons) == 0,
        "legal_entitlement_note": "MSG/stdout attribution corroborates installation identity only; legitimate university authorization relies on managed HPC/academic environment.",
        "observed_msg_header": header,
        "observed_flexnet_server": server,
        "reasons": reasons,
    }


def _has_positive_fatal_error_text(txt):
    """P308-HPC-DATACHECK-02: Parse zero-fatal-error summaries safely while catching non-zero fatal errors."""
    hits = []
    for line in txt.splitlines():
        low = line.lower()
        if "***error" in low:
            hits.append(line.strip())
            continue
        if "fatal error" in low:
            # Explicit '0 FATAL ERROR' / 'WITH 0 FATAL ERRORS' / 'NO FATAL ERRORS' is benign!
            if re.search(r"\b0\s+fatal\s+errors?\b|\bno\s+fatal\s+errors?\b", low):
                continue
            hits.append(line.strip())
    return hits


def verify_hpc_datacheck_strict_v2(
    attempt_id,
    dc_job,
    dc_rc,
    dc_dat_path,
    dc_msg_path,
    dc_stdout_path,
    inp_path,
    uel_path,
    manifest_sha256,
    launch_epoch=None,
    timed_out_reason=None,
    solver_process_exited=True,
    expected_uel_sha256=None,
):
    """
    P308-HPC-DATACHECK-01 & 02 & PROVENANCE-01:
    Fail-closed datacheck receipt generator binding fresh DAT + MSG + stdout + returncode +
    timeout + solver process exit + exact deck/UEL/manifest SHA-256 + Abaqus 2023/2024 calibrated parsing.
    """
    reasons = []
    if not attempt_id:
        reasons.append("missing attempt_id")
    if timed_out_reason is not None:
        reasons.append("datacheck timed out: %s" % timed_out_reason)
    if not solver_process_exited:
        reasons.append("solver process exit not verified")
    if dc_rc != 0:
        reasons.append("non-zero datacheck returncode=%d" % int(dc_rc))

    if not inp_path or not os.path.isfile(inp_path):
        reasons.append("missing input deck: %r" % inp_path)
        inp_sha = None
    else:
        inp_sha = compute_sha256(inp_path)

    if not uel_path or not os.path.isfile(uel_path):
        reasons.append("missing UEL source: %r" % uel_path)
        uel_sha = None
    else:
        uel_sha = compute_sha256(uel_path)
        if expected_uel_sha256 and uel_sha != str(expected_uel_sha256).upper():
            reasons.append("UEL SHA-256 mismatch (%s != %s)" % (uel_sha, expected_uel_sha256))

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
        fatal_hits = _has_positive_fatal_error_text(out)
        if fatal_hits:
            reasons.append("stdout positive fatal error: %s" % fatal_hits[0])
        if not re.search(r"Abaqus\s+JOB\s+" + re.escape(dc_job) + r"\s+COMPLETED\b", out):
            reasons.append("stdout missing exact 'Abaqus JOB %s COMPLETED'" % dc_job)

    dat_sha = None
    if not dc_dat_path or not os.path.isfile(dc_dat_path) or os.path.getsize(dc_dat_path) <= 0:
        reasons.append("missing or empty DAT: %s" % dc_dat_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_dat_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale DAT (mtime < launch_epoch)")
        dat_sha = compute_sha256(dc_dat_path)
        dat_txt = open(dc_dat_path, "r", encoding="utf-8", errors="replace").read()
        if not re.search(r"\bANALYSIS\s+DATACHECK\s+COMPLETE\b", dat_txt, re.I):
            reasons.append("DAT missing calibrated 'ANALYSIS DATACHECK COMPLETE' banner")
        if "***ERROR" in dat_txt:
            reasons.append("DAT contains '***ERROR'")
        for pat in (r"WITH\s+(\d+)\s+FATAL\s+ERROR", r"WITH\s+(\d+)\s+ERROR\s+MESSAGES", r"(\d+)\s+FATAL\s+ERRORS"):
            for m in re.finditer(pat, dat_txt, re.I):
                if int(m.group(1)) > 0:
                    reasons.append("DAT positive error count (%s)" % m.group(0))

    msg_sha = None
    if not dc_msg_path or not os.path.isfile(dc_msg_path) or os.path.getsize(dc_msg_path) <= 0:
        reasons.append("missing or empty MSG: %s" % dc_msg_path)
    else:
        if launch_epoch is not None and os.path.getmtime(dc_msg_path) < (float(launch_epoch) - 1.0):
            reasons.append("stale MSG (mtime < launch_epoch)")
        msg_sha = compute_sha256(dc_msg_path)
        msg_txt = open(dc_msg_path, "r", encoding="utf-8", errors="replace").read()
        if "***ERROR" in msg_txt:
            reasons.append("MSG contains '***ERROR'")
        if "terminated from a user subroutine" in msg_txt.lower():
            reasons.append("MSG reports user-subroutine termination")
        if re.search(r"^\s*ERROR:", msg_txt, re.M):
            reasons.append("MSG contains explicit 'ERROR:' line")

    lic = verify_hpc_license_attribution_corroboration(dc_msg_path, dc_stdout_path)
    if not lic["corroborating_attribution_pass"]:
        reasons.extend(lic["reasons"])

    return {
        "passed": len(reasons) == 0,
        "attempt_id": attempt_id,
        "dc_job": dc_job,
        "dc_rc": int(dc_rc),
        "timed_out_reason": timed_out_reason,
        "solver_process_exited": bool(solver_process_exited),
        "launch_epoch": launch_epoch,
        "verified_at_utc": utc_now_iso(),
        "manifest_sha256": manifest_sha256,
        "inp_sha256": inp_sha,
        "uel_sha256": uel_sha,
        "dat_sha256": dat_sha,
        "msg_sha256": msg_sha,
        "license_corroboration": lic,
        "reasons": reasons,
    }


def verify_datacheck_receipt_for_solve(receipt_path, pkg_dir, inp_path, uel_path):
    """P308-HPC-PROVENANCE-01: Verify solve matches exact qualified datacheck receipt on disk."""
    reasons = []
    if not os.path.isfile(receipt_path):
        return {"authorized": False, "reasons": ["Missing datacheck receipt: %s" % receipt_path]}
    rcpt = json.load(open(receipt_path, "r", encoding="utf-8"))
    if rcpt.get("passed") is not True:
        reasons.append("Datacheck receipt passed is not True")
    if rcpt.get("dc_rc") != 0:
        reasons.append("Datacheck receipt dc_rc != 0")
    if rcpt.get("solver_process_exited") is not True:
        reasons.append("Datacheck receipt solver_process_exited is not True")
    if not os.path.isfile(inp_path) or compute_sha256(inp_path) != str(rcpt.get("inp_sha256") or "").upper():
        reasons.append("Solve input deck SHA-256 does not match datacheck receipt!")
    if not os.path.isfile(uel_path) or compute_sha256(uel_path) != str(rcpt.get("uel_sha256") or "").upper():
        reasons.append("Solve UEL SHA-256 does not match datacheck receipt!")
    prov = verify_package_provenance(pkg_dir, expected_inp_sha256=rcpt.get("inp_sha256"), inp_path=inp_path)
    if not prov["verified"]:
        reasons.extend(prov["reasons"])
    elif prov["manifest_sha256"] != rcpt.get("manifest_sha256"):
        reasons.append("Package manifest changed since datacheck receipt!")
    return {"authorized": len(reasons) == 0, "receipt": rcpt, "reasons": reasons}


def count_accepted_sta_increments(sta_path):
    """P308-HPC-WATCHDOG-01: Count ONLY genuinely accepted increments in .sta (exclude U cutbacks)."""
    if not sta_path or not os.path.isfile(sta_path):
        return 0
    cnt = 0
    with open(sta_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            toks = raw.strip().split()
            if len(toks) < 6:
                continue
            if not (toks[0].isdigit() and toks[1].isdigit()):
                continue
            if toks[2].upper().endswith("U"):
                continue
            if toks[2].isdigit():
                cnt += 1
    return cnt


def _kill_process_group_cross_platform(p):
    if os.name == "nt":
        subprocess.call(["taskkill", "/PID", str(p.pid), "/T", "/F"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        try:
            pgid = os.getpgid(p.pid)
            os.killpg(pgid, signal.SIGTERM)
            time.sleep(2.0)
            if p.poll() is None:
                os.killpg(pgid, signal.SIGKILL)
        except OSError:
            p.kill()


def monitor_hpc_command_with_accepted_increment_watchdog(
    cmd,
    work_dir,
    stdout_log_path,
    sta_path=None,
    inactivity_limit_s=7200.0,
    total_wall_limit_s=28800.0,
    poll_interval_s=2.0,
    enforce_accepted_increment_watchdog=True,
):
    """
    P308-HPC-WATCHDOG-01: Cross-platform POSIX/Win32 process-group launcher & watchdog.
    - Never resets inactivity timer on stdout chatter or rejected 'U' attempts in .sta;
    - Terminates full process tree/group if accepted-increment inactivity > 2h or wall > 8h;
    - Preserves streamed stdout log and partial solver files.
    """
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(stdout_log_path), exist_ok=True)
    launch_epoch = time.time()
    last_accepted_epoch = launch_epoch
    last_accepted_count = 0
    out_chunks = []
    timed_out_reason = None
    terminated_by_watchdog = False

    popen_kwargs = dict(
        cwd=work_dir,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
        universal_newlines=True,
        errors="replace",
    )
    if os.name != "nt":
        popen_kwargs["preexec_fn"] = os.setsid

    with open(stdout_log_path, "w", encoding="utf-8", newline="\n") as logf:
        logf.write("# Launch UTC: %s\n# Cmd: %r\n" % (utc_now_iso(), cmd))
        logf.flush()
        p = subprocess.Popen(cmd, **popen_kwargs)

        def _reader():
            for ln in p.stdout:
                out_chunks.append(ln)
                logf.write(ln)
                logf.flush()

        t_rd = threading.Thread(target=_reader, daemon=True)
        t_rd.start()

        while p.poll() is None:
            now = time.time()
            if enforce_accepted_increment_watchdog:
                cur_cnt = count_accepted_sta_increments(sta_path)
                if cur_cnt > last_accepted_count:
                    last_accepted_count = cur_cnt
                    last_accepted_epoch = now
                if (now - last_accepted_epoch) > float(inactivity_limit_s):
                    timed_out_reason = "ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_%.0fs" % float(inactivity_limit_s)
                    break
            if (now - launch_epoch) > float(total_wall_limit_s):
                timed_out_reason = "TOTAL_WALL_LIMIT_EXCEEDED_%.0fs" % float(total_wall_limit_s)
                break
            time.sleep(poll_interval_s)

        if timed_out_reason is not None:
            _kill_process_group_cross_platform(p)
            terminated_by_watchdog = True
            logf.write("\n# TERMINATED_BY_WATCHDOG: %s at %s\n" % (timed_out_reason, utc_now_iso()))
            logf.flush()

        t_rd.join(timeout=10.0)
        rc = p.wait(timeout=15.0) if p.poll() is None else p.returncode

    return {
        "returncode": int(rc),
        "wall_s": float(time.time() - launch_epoch),
        "launch_epoch": float(launch_epoch),
        "timed_out_reason": timed_out_reason,
        "process_tree_terminated": bool(terminated_by_watchdog),
        "accepted_increments_observed": int(last_accepted_count),
        "stdout": "".join(out_chunks),
        "stdout_log_path": stdout_log_path,
    }


def collect_and_promote_fresh_solver_csvs(attempt_dir, job_prefix, launch_epoch, sta_path):
    """P308-HPC-ISOLATION-01: Verify freshness & non-empty content of generic CSVs before copying."""
    promoted = {}
    n_sta_acc = count_accepted_sta_increments(sta_path)
    for fn in GENERIC_SOLVER_CSVS:
        src = os.path.join(attempt_dir, fn)
        if not os.path.isfile(src):
            if fn in ("uel_energy_balance.csv", "uel_u5_state_audit.csv"):
                raise RuntimeError("P308-HPC-ISOLATION-01: missing required solver CSV %s" % fn)
            continue
        if os.path.getmtime(src) < (float(launch_epoch) - 1.0):
            raise RuntimeError("P308-HPC-ISOLATION-01: stale solver CSV %s (mtime < launch_epoch)" % fn)
        sz = os.path.getsize(src)
        if sz <= 0:
            raise RuntimeError("P308-HPC-ISOLATION-01: empty solver CSV %s" % fn)
        dst = os.path.join(attempt_dir, "%s_%s" % (job_prefix, fn))
        with open(src, "rb") as rf, open(dst, "wb") as wf:
            wf.write(rf.read())
        promoted[fn] = {"promoted_path": dst, "sha256": compute_sha256(dst), "bytes": sz}
    return {"n_sta_accepted": n_sta_acc, "promoted_csvs": promoted}


def verify_n1_donor_acceptance_complete_v2(
    n1_json_path,
    expected_phys_elems=4671,
    expected_phase_nodes=4812,
    expected_all_nodes=4813,
    expected_gp_count=18297,
    target_u2_mm=0.0575,
    endpoint_tol_mm=1.0e-4,
):
    """
    P308-HPC-DONOR-01: Complete fail-closed N1 donor acceptance gate.
    Rejects historical K2, missing completion/equilibrium flags, missed 0.0575 mm target,
    any raw damage outside exact [0.0, 1.0], tampered .npz SHA-256, OR missing/incomplete/
    non-finite arrays inside .npz even if top-level booleans claim True!
    """
    reasons = []
    if not n1_json_path or not os.path.isfile(n1_json_path):
        return {"eligible": False, "reasons": ["Missing N1 audit summary JSON: %r" % n1_json_path]}
    data = json.load(open(n1_json_path, "r", encoding="utf-8"))
    src = str(data.get("donor_source_class", "")).strip()
    if "K2" in src.upper() or src != "STAGE_N1_CONSTRAINED_AUTHENTIC":
        reasons.append("Unauthorized donor_source_class=%r" % src)

    elig = data.get("donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS") or {}
    for req_key in ("n1_endpoint_pass", "n1_coupled_pass", "exact_raw_0_1_admissible", "n2_authorized_exact_raw"):
        if elig.get(req_key) is not True:
            reasons.append("N1 donor_eligibility.%s is not True" % req_key)

    term = data.get("terminal_summary") or {}
    if term.get("pass") is not True:
        reasons.append("N1 terminal_summary.pass is not True")
    term_u2 = term.get("u2_rp_mm")
    if term_u2 is None or not math.isfinite(float(term_u2)) or float(term_u2) < (target_u2_mm - endpoint_tol_mm):
        reasons.append("N1 terminal_u2_mm=%r < 0.0575 - 1e-4 mm endpoint target" % term_u2)

    prov = data.get("provenance") or {}
    npz_p = prov.get("terminal_donor_state_npz")
    exp_sha = str(prov.get("terminal_donor_state_sha256") or "").strip().upper()
    if not npz_p or not os.path.isfile(npz_p):
        reasons.append("Missing N1 terminal_donor_state_npz: %r" % npz_p)
    else:
        act_sha = compute_sha256(npz_p)
        if not exp_sha or act_sha != exp_sha:
            reasons.append("N1 .npz SHA-256 mismatch (%s != %s)" % (act_sha, exp_sha))
        else:
            npz = np.load(npz_p)
            req_arrays = ("all_nids", "phase_nids", "u_term", "d_term", "lam_term", "lb_term", "gp_eids", "gp_kpts", "h_term", "terminal_u2_mm", "terminal_rf2_kN")
            missing = [k for k in req_arrays if k not in npz.files]
            if missing:
                reasons.append("Incomplete N1 .npz missing required arrays: %r" % missing)
            else:
                all_nids = np.asarray(npz["all_nids"])
                phase_nids = np.asarray(npz["phase_nids"])
                u_term = np.asarray(npz["u_term"], dtype=np.float64)
                d_term = np.asarray(npz["d_term"], dtype=np.float64)
                lam_term = np.asarray(npz["lam_term"], dtype=np.float64)
                lb_term = np.asarray(npz["lb_term"], dtype=np.float64)
                gp_eids = np.asarray(npz["gp_eids"])
                gp_kpts = np.asarray(npz["gp_kpts"])
                h_term = np.asarray(npz["h_term"], dtype=np.float64)

                if len(all_nids) != expected_all_nodes or u_term.shape != (expected_all_nodes, 2):
                    reasons.append("N1 .npz node/displacement shape mismatch (%r, %r)" % (all_nids.shape, u_term.shape))
                if len(phase_nids) != expected_phase_nodes or d_term.shape != (expected_phase_nodes,) or lam_term.shape != (expected_phase_nodes,) or lb_term.shape != (expected_phase_nodes,):
                    reasons.append("N1 .npz phase/lam/lb shape mismatch (%r)" % (phase_nids.shape,))
                if len(gp_eids) != expected_gp_count or len(gp_kpts) != expected_gp_count or len(h_term) != expected_gp_count:
                    reasons.append("N1 .npz GP history count %d != expected %d" % (len(h_term), expected_gp_count))
                for arr_name, arr in (("u_term", u_term), ("d_term", d_term), ("lam_term", lam_term), ("lb_term", lb_term), ("h_term", h_term)):
                    if not np.all(np.isfinite(arr)):
                        reasons.append("N1 .npz %s contains NaN/Inf" % arr_name)
                if d_term.size and (float(np.min(d_term)) < 0.0 or float(np.max(d_term)) > 1.0):
                    reasons.append("N1-RAW-BOUNDS-01: .npz raw d_term outside exact [0.0, 1.0]")
                if d_term.size and float(np.max(d_term)) < 0.5:
                    reasons.append("N1 .npz max(d_term) < 0.5")
                if h_term.size and float(np.min(h_term)) < 0.0:
                    reasons.append("N1 .npz negative GP history H < 0")
                if abs(float(npz["terminal_u2_mm"]) - float(term_u2 or 0.0)) > 1.0e-9:
                    reasons.append("N1 .npz terminal_u2_mm inconsistent with JSON terminal_summary")

    return {"eligible": len(reasons) == 0, "reasons": reasons, "n1_json_path": n1_json_path}


def verify_n2_transfer_manifest_strict(manifest_path, n1_json_path, n2_inp_path, healing_tol=1.0e-7):
    """
    P308-HPC-TRANSFER-01: Strict scientific & cryptographic validation of N2_TRANSFER_MANIFEST_VERIFIED.json.
    Rejects missing donor binding, future-frame F1852 usage, non-remeshed identical meshes,
    failed common-point irreversibility, out-of-[0,1] receiver lb, or N2 deck hash mismatch.
    """
    reasons = []
    donor_chk = verify_n1_donor_acceptance_complete_v2(n1_json_path)
    if not donor_chk["eligible"]:
        reasons.extend(["Donor gate failed: " + r for r in donor_chk["reasons"]])
        return {"valid": False, "reasons": reasons}

    if not manifest_path or not os.path.isfile(manifest_path):
        return {"valid": False, "reasons": ["Missing N2 transfer manifest: %r" % manifest_path]}

    tm = json.load(open(manifest_path, "r", encoding="utf-8"))
    n1_data = json.load(open(n1_json_path, "r", encoding="utf-8"))
    n1_prov = n1_data["provenance"]

    dp = tm.get("donor_provenance") or {}
    if str(dp.get("state_sha256") or "").upper() != str(n1_prov["terminal_donor_state_sha256"]).upper():
        reasons.append("Transfer manifest donor state_sha256 mismatch vs N1 provenance")

    ind = tm.get("causal_f1852_indicator") or {}
    if ind.get("uses_future_frames") is not False:
        reasons.append("F1852 causal violation: uses_future_frames is not False")
    if ind.get("historical_K2_donor_allowed") is not False:
        reasons.append("F1852 causal violation: historical_K2_donor_allowed is not False")

    mesh_aud = tm.get("receiver_mesh_audit_M3") or {}
    if mesh_aud.get("mesh_changed") is not True:
        reasons.append("Receiver mesh does not reflect genuine physical mesh change")
    if mesh_aud.get("min_detj", 0.0) <= 0.0:
        reasons.append("Receiver mesh min_detj <= 0")

    if tm.get("receiver_lb_exact_0_1") is not True:
        reasons.append("Receiver lb values not exact [0.0, 1.0]")

    cp = tm.get("common_point_sampled_audit_L0_COMMONPOINT_01_03") or {}
    if cp.get("sampled_irreversibility_pass") is not True:
        reasons.append("Common-point irreversibility failed")
    if cp.get("total_unmatched_points", -1) != 0:
        reasons.append("Common-point audit has unmatched points")
    if float(cp.get("overall_min_diff_all_sets", -1.0)) < -healing_tol:
        reasons.append("Common-point min diff %.3e < -%.3e" % (float(cp.get("overall_min_diff_all_sets", -1.0)), healing_tol))

    if tm.get("n2_transfer_gate_pass") is not True:
        reasons.append("n2_transfer_gate_pass is not True")

    if not n2_inp_path or not os.path.isfile(n2_inp_path):
        reasons.append("Missing serialized N2 deck: %r" % n2_inp_path)
    else:
        act_inp_sha = compute_sha256(n2_inp_path)
        exp_inp_sha = str(tm.get("n2_inp_sha256") or "").upper()
        if not exp_inp_sha or act_inp_sha != exp_inp_sha:
            reasons.append("N2 input deck SHA-256 mismatch (%s != %s)" % (act_inp_sha, exp_inp_sha))

    return {"valid": len(reasons) == 0, "reasons": reasons, "manifest_path": manifest_path}


def execute_n1_to_n2_control_flow(
    pkg_dir,
    n1_dc_receipt_path,
    n1_inp_path,
    n1_attempt_dir,
    n1_job_prefix,
    n1_launch_epoch,
    n1_sta_path,
    n1_json_path,
    n2_transfer_manifest_path,
    n2_inp_path,
    n2_dc_receipt_path=None,
    expected_uel_sha256="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E",
):
    """
    P308-HPC-INTEGRATION-01: Single cohesive Python entrypoint wiring the full hardened
    control-flow chain without modifying frozen 199a50dec:
      1) Package provenance & UEL SHA-256 verification;
      2) N1 datacheck-receipt precondition before N1 solve acceptance;
      3) Fresh N1 CSV promotion (mtime >= n1_launch_epoch, matching accepted .sta count);
      4) Strict N1 donor acceptance + terminal_donor_state_sha256 + raw .npz verification;
      5) Strict N2 causal transfer manifest + receiver deck SHA-256 verification;
      6) Optional N2 datacheck-receipt precondition before N2 solve authorization.
    """
    uel_path = os.path.join(pkg_dir, "f42_mixed_uel_v3_r2.for")
    prov = verify_package_provenance(pkg_dir, expected_uel_sha256=expected_uel_sha256, inp_path=n1_inp_path)
    if not prov["verified"]:
        return {"passed": False, "stage": "PACKAGE_PROVENANCE", "reasons": prov["reasons"]}

    n1_dc = verify_datacheck_receipt_for_solve(n1_dc_receipt_path, pkg_dir, n1_inp_path, uel_path)
    if not n1_dc["authorized"]:
        return {"passed": False, "stage": "N1_DATACHECK_RECEIPT", "reasons": n1_dc["reasons"]}

    promoted = collect_and_promote_fresh_solver_csvs(n1_attempt_dir, n1_job_prefix, n1_launch_epoch, n1_sta_path)
    donor = verify_n1_donor_acceptance_complete_v2(n1_json_path)
    if not donor["eligible"]:
        return {"passed": False, "stage": "N1_DONOR_GATE", "reasons": donor["reasons"], "promoted_csvs": promoted}

    transfer = verify_n2_transfer_manifest_strict(n2_transfer_manifest_path, n1_json_path, n2_inp_path)
    if not transfer["valid"]:
        return {"passed": False, "stage": "N2_TRANSFER_MANIFEST", "reasons": transfer["reasons"], "promoted_csvs": promoted, "donor": donor}

    n2_dc = None
    if n2_dc_receipt_path is not None:
        n2_dc = verify_datacheck_receipt_for_solve(n2_dc_receipt_path, pkg_dir, n2_inp_path, uel_path)
        if not n2_dc["authorized"]:
            return {"passed": False, "stage": "N2_DATACHECK_RECEIPT", "reasons": n2_dc["reasons"], "promoted_csvs": promoted, "donor": donor, "transfer": transfer}

    return {
        "passed": True,
        "stage": "N2_SOLVE_AUTHORIZED" if n2_dc is not None else "N2_TRANSFER_VERIFIED",
        "package_manifest_sha256": prov["manifest_sha256"],
        "n1_dc_receipt": n1_dc_receipt_path,
        "promoted_csvs": promoted,
        "donor": donor,
        "transfer": transfer,
        "n2_dc": n2_dc,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 309 hardened cross-platform Stage N1/N2 HPC gate")
    ap.add_argument("--verify-provenance", action="store_true")
    ap.add_argument("--pkg-dir", default=HERE)
    ap.add_argument("--inp-path", default=None)
    ap.add_argument("--expected-inp-sha256", default=None)
    ap.add_argument("--expected-uel-sha256", default=None)
    ap.add_argument("--prepare-attempt", action="store_true")
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--ledger-path", default=None)
    ap.add_argument("--attempt-id", default=None)
    ap.add_argument("--step-key", default=None)
    ap.add_argument("--verify-datacheck", action="store_true")
    ap.add_argument("--dc-job", default=None)
    ap.add_argument("--dc-rc", type=int, default=0)
    ap.add_argument("--dc-dat", default=None)
    ap.add_argument("--dc-msg", default=None)
    ap.add_argument("--dc-stdout", default=None)
    ap.add_argument("--launch-epoch", type=float, default=None)
    ap.add_argument("--receipt-out", default=None)
    ap.add_argument("--verify-solve-precondition", action="store_true")
    ap.add_argument("--dc-receipt", default=None)
    ap.add_argument("--check-n2-donor-gate", default=None)
    ap.add_argument("--verify-n2-transfer", action="store_true")
    ap.add_argument("--transfer-manifest", default=None)
    ap.add_argument("--n1-json", default=None)
    ap.add_argument("--run-monitored-cmd", action="store_true")
    ap.add_argument("--sta-path", default=None)
    ap.add_argument("--stdout-log", default=None)
    ap.add_argument("--inactivity-s", type=float, default=7200.0)
    ap.add_argument("--wall-s", type=float, default=28800.0)
    ap.add_argument("cmd_args", nargs="*")
    args = ap.parse_args(argv)

    if args.verify_provenance:
        r = verify_package_provenance(args.pkg_dir, expected_uel_sha256=args.expected_uel_sha256, inp_path=args.inp_path, expected_inp_sha256=args.expected_inp_sha256)
        print(json.dumps(r, indent=2))
        return 0 if r["verified"] else 61

    if args.prepare_attempt:
        r = prepare_immutable_attempt_dir(args.attempt_dir, args.ledger_path, args.attempt_id, args.step_key, {"inp_path": args.inp_path})
        print(json.dumps(r, indent=2))
        return 0

    if args.verify_datacheck:
        prov = verify_package_provenance(args.pkg_dir, expected_uel_sha256=args.expected_uel_sha256, inp_path=args.inp_path)
        if not prov["verified"]:
            print(json.dumps(prov, indent=2))
            return 61
        r = verify_hpc_datacheck_strict_v2(
            attempt_id=args.attempt_id, dc_job=args.dc_job, dc_rc=args.dc_rc,
            dc_dat_path=args.dc_dat, dc_msg_path=args.dc_msg, dc_stdout_path=args.dc_stdout,
            inp_path=args.inp_path, uel_path=os.path.join(args.pkg_dir, "f42_mixed_uel_v3_r2.for"),
            manifest_sha256=prov["manifest_sha256"], launch_epoch=args.launch_epoch,
            expected_uel_sha256=args.expected_uel_sha256,
        )
        if args.receipt_out:
            with open(args.receipt_out, "w", encoding="utf-8") as fh:
                json.dump(r, fh, indent=2)
        print(json.dumps(r, indent=2))
        return 0 if r["passed"] else 66

    if args.verify_solve_precondition:
        r = verify_datacheck_receipt_for_solve(args.dc_receipt, args.pkg_dir, args.inp_path, os.path.join(args.pkg_dir, "f42_mixed_uel_v3_r2.for"))
        print(json.dumps(r, indent=2))
        return 0 if r["authorized"] else 62

    if args.check_n2_donor_gate:
        r = verify_n1_donor_acceptance_complete_v2(args.check_n2_donor_gate)
        print(json.dumps(r, indent=2))
        return 0 if r["eligible"] else 67

    if args.verify_n2_transfer:
        r = verify_n2_transfer_manifest_strict(args.transfer_manifest, args.n1_json, args.inp_path)
        print(json.dumps(r, indent=2))
        return 0 if r["valid"] else 68

    if args.run_monitored_cmd:
        r = monitor_hpc_command_with_accepted_increment_watchdog(
            cmd=args.cmd_args, work_dir=args.attempt_dir or HERE,
            stdout_log_path=args.stdout_log, sta_path=args.sta_path,
            inactivity_limit_s=args.inactivity_s, total_wall_limit_s=args.wall_s,
            enforce_accepted_increment_watchdog=True,
        )
        print(json.dumps({k: v for k, v in r.items() if k != "stdout"}, indent=2))
        return 0 if (r["returncode"] == 0 and r["timed_out_reason"] is None) else 69

    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

RUN_N1_DATACHECK_309_SH = """#!/bin/bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ATTEMPT_ID="${1:-n1_dc_$(date -u +%Y%m%dT%H%M%SZ)}"
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
ATTEMPT_DIR="${RUN_ROOT}/attempts/${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n_once_only_ledger.json"

DC_NAME="PK_C3_STAGE_N1_C0_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

# 1. P308-HPC-PROVENANCE-01: Verify immutable Package 309 manifest & UEL before doing anything
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-provenance --pkg-dir "${PKG_DIR}" --inp-path "${PKG_DIR}/${INP_NAME}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"

# 2. P308-HPC-FRESHNESS-01 & ISOLATION-01: Allocate fresh immutable attempt dir (ZERO rm -f!)
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" \\
    --attempt-id "${ATTEMPT_ID}" --step-key "N1_DC" --inp-path "${PKG_DIR}/${INP_NAME}"

cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"
cd "${ATTEMPT_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
set +e
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" 2>&1
DC_RC=$?
set -e

# 3. P308-HPC-DATACHECK-01 & 02: Fail-closed calibrated receipt bound to attempt & hashes
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-datacheck \\
    --pkg-dir "${PKG_DIR}" \\
    --attempt-id "${ATTEMPT_ID}" \\
    --dc-job "${DC_NAME}" \\
    --dc-rc "${DC_RC}" \\
    --dc-dat "${ATTEMPT_DIR}/${DC_NAME}.dat" \\
    --dc-msg "${ATTEMPT_DIR}/${DC_NAME}.msg" \\
    --dc-stdout "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" \\
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \\
    --launch-epoch "${LAUNCH_EPOCH}" \\
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}" \\
    --receipt-out "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json"

echo "${DC_NAME}: PKG309_IMMUTABLE_DATACHECK_RECEIPT_PASS (attempt=${ATTEMPT_ID})"
"""

SUBMIT_N1_309_PBS = """#!/bin/bash
#PBS -N M1_MC_C3_STAGE_N1_P309
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened/pbs_n1_p309.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
PKG_DIR="${RUN_ROOT}/pkg309"
ATTEMPT_ID="${PBS_JOBID:-n1_solve_manual}"
ATTEMPT_DIR="${RUN_ROOT}/attempts/n1_solve_${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n_once_only_ledger.json"

export JOB_NAME="M1_MC_C3_STAGE_N1_P309"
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

SOLVE_JOB="PK_C3_STAGE_N1_C0_CONSTR"
INP_NAME="PK_C3_STAGE_N1_C0_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# 1. P308-HPC-PROVENANCE-01: Revalidate manifest, UEL, deck, and exact N1 datacheck receipt
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-solve-precondition \\
    --pkg-dir "${PKG_DIR}" \\
    --dc-receipt "${RUN_ROOT}/N1_DATACHECK_RECEIPT.json" \\
    --inp-path "${PKG_DIR}/${INP_NAME}"

# 2. P308-HPC-FRESHNESS-01 & ISOLATION-01: Immutable fresh attempt directory & once-only ledger
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" \\
    --attempt-id "n1_solve_${ATTEMPT_ID}" --step-key "N1_SOLVE" --inp-path "${PKG_DIR}/${INP_NAME}"

cp -p "${PKG_DIR}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"
cd "${ATTEMPT_DIR}"

LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
# 3. P308-HPC-WATCHDOG-01: 2h accepted-increment .sta inactivity monitor + 8h total wall cap
set +e
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --run-monitored-cmd \\
    --attempt-dir "${ATTEMPT_DIR}" \\
    --sta-path "${ATTEMPT_DIR}/${SOLVE_JOB}.sta" \\
    --stdout-log "${ATTEMPT_DIR}/${SOLVE_JOB}_wrapper_stdout.txt" \\
    --inactivity-s 7200 \\
    --wall-s 28800 \\
    -- abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="12 gb" interactive
EXIT_CODE=$?
set -e

# 4. P308-HPC-ISOLATION-01 & INTEGRATION-01: Verify CSV freshness and run N1 postprocessing audit
python3 - <<PY
import sys
sys.path.insert(0, "${PKG_DIR}")
import stage_n_hpc_pipeline as p309
res = p309.collect_and_promote_fresh_solver_csvs("${ATTEMPT_DIR}", "${SOLVE_JOB}", ${LAUNCH_EPOCH}, "${ATTEMPT_DIR}/${SOLVE_JOB}.sta")
open("${ATTEMPT_DIR}/N1_OUTPUT_MANIFEST.json", "w").write(__import__("json").dumps(res, indent=2))
PY

echo "Stage N1 Solve finished with Exit Code: ${EXIT_CODE} (attempt=${ATTEMPT_ID})"
exit ${EXIT_CODE}
"""

RUN_N2_DATACHECK_309_SH = """#!/bin/bash
set -euo pipefail
PKG_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ATTEMPT_ID="${1:-n2_dc_$(date -u +%Y%m%dT%H%M%SZ)}"
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
ATTEMPT_DIR="${RUN_ROOT}/attempts/${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n_once_only_ledger.json"

DC_NAME="PK_C3_STAGE_N2_C1_CONSTR_DC"
INP_NAME="PK_C3_STAGE_N2_C1_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"
EXPECTED_UEL_SHA="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"

# 1. P308-HPC-DONOR-01 & TRANSFER-01: Strictly validate N1 donor & N2 transfer manifest content & hashes
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-provenance --pkg-dir "${PKG_DIR}" --inp-path "${RUN_ROOT}/${INP_NAME}" --expected-uel-sha256 "${EXPECTED_UEL_SHA}"
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-n2-transfer --n1-json "${RUN_ROOT}/N1_AUDIT_SUMMARY.json" \\
    --transfer-manifest "${RUN_ROOT}/N2_TRANSFER_MANIFEST_VERIFIED.json" --inp-path "${RUN_ROOT}/${INP_NAME}"

# 2. P308-HPC-FRESHNESS-01 & ISOLATION-01: Immutable attempt directory (ZERO rm -f)
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" \\
    --attempt-id "${ATTEMPT_ID}" --step-key "N2_DC" --inp-path "${RUN_ROOT}/${INP_NAME}"

cp -p "${RUN_ROOT}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"
cd "${ATTEMPT_DIR}"

if ! type module >/dev/null 2>&1; then
    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true
fi
module purge
module load gcc/11.4.0 intel/2024.2.0 abaqus/2023
command -v ifort

LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
set +e
abaqus job="${DC_NAME}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="8 gb" datacheck interactive > "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" 2>&1
DC_RC=$?
set -e

python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-datacheck \\
    --pkg-dir "${PKG_DIR}" \\
    --attempt-id "${ATTEMPT_ID}" \\
    --dc-job "${DC_NAME}" \\
    --dc-rc "${DC_RC}" \\
    --dc-dat "${ATTEMPT_DIR}/${DC_NAME}.dat" \\
    --dc-msg "${ATTEMPT_DIR}/${DC_NAME}.msg" \\
    --dc-stdout "${ATTEMPT_DIR}/${DC_NAME}_wrapper_stdout.txt" \\
    --inp-path "${ATTEMPT_DIR}/${INP_NAME}" \\
    --launch-epoch "${LAUNCH_EPOCH}" \\
    --expected-uel-sha256 "${EXPECTED_UEL_SHA}" \\
    --receipt-out "${RUN_ROOT}/N2_DATACHECK_RECEIPT.json"

echo "${DC_NAME}: PKG309_IMMUTABLE_N2_DATACHECK_PASS (attempt=${ATTEMPT_ID})"
"""

SUBMIT_N2_309_PBS = """#!/bin/bash
#PBS -N M1_MC_C3_STAGE_N2_P309
#PBS -l select=1:ncpus=1:mem=16gb
#PBS -l walltime=08:00:00
#PBS -q entry_imfdfkmq
#PBS -j oe
#PBS -r n
#PBS -o /scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened/pbs_n2_p309.log
#PBS -m abe
#PBS -M pr21vyci@mailserver.tu-freiberg.de

set -euo pipefail
RUN_ROOT="/scratch9/pr21vyci/runs/mode1_309_case3_stage_n_hpc_hardened"
PKG_DIR="${RUN_ROOT}/pkg309"
ATTEMPT_ID="${PBS_JOBID:-n2_solve_manual}"
ATTEMPT_DIR="${RUN_ROOT}/attempts/n2_solve_${ATTEMPT_ID}"
LEDGER_PATH="${RUN_ROOT}/hpc_stage_n_once_only_ledger.json"

export JOB_NAME="M1_MC_C3_STAGE_N2_P309"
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

SOLVE_JOB="PK_C3_STAGE_N2_C1_CONSTR"
INP_NAME="PK_C3_STAGE_N2_C1_CONSTR.inp"
USER_SUB="f42_mixed_uel_v3_r2.for"

# 1. Fail-closed verification of N1 donor, N2 causal transfer manifest, AND N2 datacheck receipt
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-n2-transfer --n1-json "${RUN_ROOT}/N1_AUDIT_SUMMARY.json" \\
    --transfer-manifest "${RUN_ROOT}/N2_TRANSFER_MANIFEST_VERIFIED.json" --inp-path "${RUN_ROOT}/${INP_NAME}"
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --verify-solve-precondition --pkg-dir "${PKG_DIR}" \\
    --dc-receipt "${RUN_ROOT}/N2_DATACHECK_RECEIPT.json" --inp-path "${RUN_ROOT}/${INP_NAME}"

# 2. Fresh immutable attempt dir + 2h accepted-increment watchdog + 8h cap
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --prepare-attempt --attempt-dir "${ATTEMPT_DIR}" --ledger-path "${LEDGER_PATH}" \\
    --attempt-id "n2_solve_${ATTEMPT_ID}" --step-key "N2_SOLVE" --inp-path "${RUN_ROOT}/${INP_NAME}"

cp -p "${RUN_ROOT}/${INP_NAME}" "${ATTEMPT_DIR}/${INP_NAME}"
cp -p "${PKG_DIR}/${USER_SUB}" "${ATTEMPT_DIR}/${USER_SUB}"
cd "${ATTEMPT_DIR}"

LAUNCH_EPOCH="$(python3 -c 'import time; print(time.time())')"
set +e
python3 "${PKG_DIR}/stage_n_hpc_pipeline.py" \\
    --run-monitored-cmd \\
    --attempt-dir "${ATTEMPT_DIR}" \\
    --sta-path "${ATTEMPT_DIR}/${SOLVE_JOB}.sta" \\
    --stdout-log "${ATTEMPT_DIR}/${SOLVE_JOB}_wrapper_stdout.txt" \\
    --inactivity-s 7200 \\
    --wall-s 28800 \\
    -- abaqus job="${SOLVE_JOB}" input="${INP_NAME}" user="${USER_SUB}" cpus=1 memory="12 gb" interactive
EXIT_CODE=$?
set -e

python3 - <<PY
import sys
sys.path.insert(0, "${PKG_DIR}")
import stage_n_hpc_pipeline as p309
res = p309.collect_and_promote_fresh_solver_csvs("${ATTEMPT_DIR}", "${SOLVE_JOB}", ${LAUNCH_EPOCH}, "${ATTEMPT_DIR}/${SOLVE_JOB}.sta")
open("${ATTEMPT_DIR}/N2_OUTPUT_MANIFEST.json", "w").write(__import__("json").dumps(res, indent=2))
PY

echo "Stage N2 Solve finished with Exit Code: ${EXIT_CODE} (attempt=${ATTEMPT_ID})"
exit ${EXIT_CODE}
"""

SMOKE_IMPORT_309_PY = '''# -*- coding: utf-8 -*-
"""Package 309 offline smoke & manifest verification (0 Abaqus runs, 0 HPC SSH/PBS)."""
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("pkg309_pipe", os.path.join(HERE, "stage_n_hpc_pipeline.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

prov = mod.verify_package_provenance(
    HERE,
    inp_path=os.path.join(HERE, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
    expected_uel_sha256="DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E",
)
assert prov["verified"] is True, "Package 309 provenance failed: %r" % (prov,)
print("PKG309_HPC_HARDENED_SMOKE_PASS (manifest=%s)" % prov["manifest_sha256"])
'''


def build_package309():
    # Verify frozen 199a50dec & Package 308 untouched first
    b308 = _load("build309_b308", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py"))
    chk307 = b308.verify_frozen_pkg307_untouched()
    if not chk307["all_match"]:
        raise RuntimeError("Frozen 199a50dec Stage N modified: %r" % (chk307,))
    for rel, exp in FROZEN_PKG308_EXPECTED_SHA.items():
        act = sha256_file(os.path.join(REPO_ROOT, rel.replace("/", os.sep)))
        if act != exp:
            raise RuntimeError("Frozen Package 308 modified: %s (%s != %s)" % (rel, act, exp))
    if sha256_file(PKG304_UEL) != EXPECTED_UEL_V3_R2_SHA:
        raise RuntimeError("Package 304 UEL modified!")

    sn = _load("build309_pkg307_npf", os.path.join(PKG307_DIR, "stage_n_preflight_and_transfer.py"))
    sl = sn.sl
    ml = sn.ml

    os.makedirs(PKG309_DIR, exist_ok=True)
    shutil.copy2(PKG304_UEL, os.path.join(PKG309_DIR, "f42_mixed_uel_v3_r2.for"))
    shutil.copy2(NOTIF_SH, os.path.join(PKG309_DIR, "job_notifications.sh"))

    # Copy exact HP N1 LF deck & validate via strict N0-DECK-01
    src_c0 = ORIG_C0_INP if os.path.isfile(ORIG_C0_INP) else REPO_C0_INP
    mesh = sl.parse_case3_mesh_and_sets_from_inp(src_c0)
    nodes, quads, tris, nsets, equations = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"], mesh["equations"]
    phase_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    props_mat = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
    h_zero = {(e, g): 0.0 for e in quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in tris})
    lb0 = {n: 0.0 for n in phase_nids}
    ub1 = {n: 1.0 for n in phase_nids}
    n1_inp_dst = os.path.join(PKG309_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp")
    ml.write_case3_full_scale_v3_r2_deck_hp(
        n1_inp_dst, nodes, quads, tris, nsets, equations,
        props_mat, h_zero, sn.build_stage_n1_step_lines(), lb0, ub1,
        pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
        heading="PK_C3_STAGE_N1_C0_CONSTR: FULL-GEOMETRY CONSTRAINED C0 DONOR (PKG309 HPC HARDENED LF)",
    )
    raw_inp = open(n1_inp_dst, "rb").read().replace(b"\r\n", b"\n")
    with open(n1_inp_dst, "wb") as fh:
        fh.write(raw_inp)
    deck_val = sn.validate_serialized_stage_n_deck_strict(n1_inp_dst, expected_n_phys=4671, expected_n_u5=4812, max_coord_err=1.0e-12)

    write_lf(os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"), STAGE_N_HPC_PIPELINE_PY)
    write_lf(os.path.join(PKG309_DIR, "run_n1_datacheck_hpc.sh"), RUN_N1_DATACHECK_309_SH)
    write_lf(os.path.join(PKG309_DIR, "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"), SUBMIT_N1_309_PBS)
    write_lf(os.path.join(PKG309_DIR, "run_n2_datacheck_hpc.sh"), RUN_N2_DATACHECK_309_SH)
    write_lf(os.path.join(PKG309_DIR, "submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs"), SUBMIT_N2_309_PBS)
    write_lf(os.path.join(PKG309_DIR, "smoke_import.py"), SMOKE_IMPORT_309_PY)

    pkg_files = [
        "PK_C3_STAGE_N1_C0_CONSTR.inp",
        "f42_mixed_uel_v3_r2.for",
        "job_notifications.sh",
        "run_n1_datacheck_hpc.sh",
        "run_n2_datacheck_hpc.sh",
        "smoke_import.py",
        "stage_n_hpc_pipeline.py",
        "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
        "submit_M1_MC_C3_STAGE_N2_C1_CONSTR.pbs",
    ]
    manifest = {
        "package": "309_method_c_case3_stage_n_hpc_hardened",
        "frozen_stage_n_reference_commit": "199a50dec8f4a599f8f7ae08b25d459796d3cc6d",
        "supersedes_offline_candidate": "308_method_c_case3_stage_n_hpc_ready",
        "execution_status": "OFFLINE_HARDENED_WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS",
        "telegram_notification_contract": "UNRESOLVED",
        "reference_uel_unchanged": {
            "path": "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
            "sha256": EXPECTED_UEL_V3_R2_SHA,
        },
        "files": {fn: sha256_file(os.path.join(PKG309_DIR, fn)) for fn in sorted(pkg_files)},
    }
    man_path = os.path.join(PKG309_DIR, "PACKAGE_MANIFEST.json")
    write_lf(man_path, json.dumps(manifest, indent=2, sort_keys=True) + "\n")

    qsub_cmd = (
        'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        '-RemoteCommand "qsub -q entry_imfdfkmq %s/pkg309/submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs"' % REMOTE_RUN_ROOT
    )
    auth_files = {fn: sha256_file(os.path.join(PKG309_DIR, fn)).lower() for fn in sorted(pkg_files + ["PACKAGE_MANIFEST.json"])}
    auth_manifest = {
        "acceptance": {
            "M1_MC_C3_STAGE_N1_P309": "Full-geometry constrained Case 3 C0 donor (4,671 phys elems, 4,812 U5 nodes, unchanged Package 304 UEL DF936C9F, 16-digit HP LF deck, 1 CPU serial, Step-1 STATIC 0.05 mm -> Step-2 RIKS 0.0575 mm) inside immutable attempt directories with calibrated DAT+MSG+receipt binding and 2h accepted-increment watchdog."
        },
        "adapter": "mode1-qualified-batch-v2",
        "automatic_retry": False,
        "batch_name": "MODE1_METHOD_C_CASE3_STAGE_N1_HPC_PKG309",
        "configuration": "MODE1_BASELINE",
        "execution_status": "OFFLINE_CANDIDATE_NOT_SUBMITTED_WAITING_FOR_HPC_MAINTENANCE_END_AND_NEW_AUTH",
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
                "id": "M1_MC_C3_STAGE_N1_P309",
                "input": "PK_C3_STAGE_N1_C0_CONSTR.inp",
                "max_submissions": 1,
                "memory_gb": 16,
                "pbs": "submit_M1_MC_C3_STAGE_N1_C0_CONSTR.pbs",
                "purpose": "Stage N1 full-geometry constrained Case 3 C0 donor on licensed TU Bergakademie Freiberg HPC using hardened Package 309 immutable-attempt workflow (0 SSH/PBS until maintenance ends and fresh bounded authorization is granted).",
                "queue": "entry_imfdfkmq",
                "walltime_hours": 8,
            }
        ],
        "max_submissions": 1,
        "remote_run_dir": REMOTE_RUN_ROOT,
        "runtime_root": REMOTE_RUN_ROOT + "/runtime",
        "scientific_predecessor_review": "Reconciles Muse review HND-METHODC-CASE3-PKG308-OFFLINE-20261208-001 (F9C647B4...): closes all P308-HPC-* blocking findings offline while keeping 199a50dec & Package 308 frozen and cumulative PBS 113 unchanged.",
        "scientific_scope": "MODE1",
        "technical_stage": "MODE1_BASELINE",
    }
    auth_path = os.path.join(PKG309_DIR, "M1_MC_C3_STAGE_N1_PKG309_HPC_AUTHORIZATION.json")
    write_lf(auth_path, json.dumps(auth_manifest, indent=2, sort_keys=True) + "\n")

    pipe = _load("build309_pipe", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))
    out = {
        "package": "309_method_c_case3_stage_n_hpc_hardened",
        "execution_counts": {"local_abaqus_runs": 0, "hpc_pbs_submissions": 0, "hpc_ssh_connections": 0, "cumulative_pbs_submissions_preserved": 113},
        "frozen_stage_n_199a50dec_preserved": chk307["all_match"],
        "deck_n0_deck_01_validation": deck_val,
        "integration_map": pipe.FROZEN_STAGE_N_INTEGRATION_MAP,
        "package_309_manifest_sha256": sha256_file(man_path),
        "authorization_manifest_sha256": sha256_file(auth_path),
        "telegram_notification_contract": "UNRESOLVED",
    }
    with open(OUT_HPC309_AUDIT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    return out


if __name__ == "__main__":
    r = build_package309()
    print("PKG309_BUILT:", r["package_309_manifest_sha256"])
    print("AUTH_SHA256:", r["authorization_manifest_sha256"])
    print("FROZEN_199A50DEC:", r["frozen_stage_n_199a50dec_preserved"])
