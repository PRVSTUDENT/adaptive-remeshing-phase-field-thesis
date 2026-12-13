# -*- coding: utf-8 -*-
"""
state_extraction.py (Package 311 R1)
====================================
Stage N1 raw artifact availability collector (P310-PREFLIGHT-07), Abaqus 2025 ODB
extractor, permanent full raw-evidence backup (P311-BACKUP-01), and lightweight review
bundle packager (strictly separated from raw binaries).
"""

from __future__ import division, print_function

import argparse
import os
import shutil
import subprocess
import sys
import tarfile

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR_DEFAULT = os.path.abspath(os.path.join(SRC_DIR, ".."))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from execution_provenance import (
    _read_json,
    expand_workstation_path,
    resolve_authoritative_state_dir,
    resolve_pkg_paths,
)
from solver_watchdog import (
    atomic_write_json,
    compute_sha256,
    parse_unique_accepted_sta_increments,
    utc_now_iso,
)

REQUIRED_RAW_SOLVER_EXTS = (".sta", ".msg", ".dat", ".fil", ".odb")
GENERIC_SOLVER_CSVS = (
    "uel_energy_balance.csv",
    "uel_u5_state_audit.csv",
    "uel_commit_rollback_audit.csv",
    "uel_rollback_snapshots.csv",
)


def collect_n1_raw_outputs(attempt_dir, job_prefix, launch_epoch, out_manifest_path, allow_partial=False):
    """P310-PREFLIGHT-07 & P311-FAILURE-01: Check freshness & hashes of raw solver artifacts."""
    attempt_abs = os.path.abspath(attempt_dir)
    sta_path = os.path.join(attempt_abs, job_prefix + ".sta")
    uniq_incs = parse_unique_accepted_sta_increments(sta_path)
    reasons = []
    raw_files = {}

    for ext in REQUIRED_RAW_SOLVER_EXTS:
        fp = os.path.join(attempt_abs, job_prefix + ext)
        if not os.path.isfile(fp) or os.path.getsize(fp) <= 0:
            reasons.append("Missing or empty raw solver artifact: %s" % fp)
            continue
        if launch_epoch is not None and os.path.getmtime(fp) < (float(launch_epoch) - 1.0):
            reasons.append("Stale raw solver artifact (mtime < launch_epoch): %s" % fp)
            continue
        raw_files[ext] = {"path": fp, "sha256": compute_sha256(fp), "bytes": int(os.path.getsize(fp))}

    promoted_csvs = {}
    for fn in GENERIC_SOLVER_CSVS:
        src = os.path.join(attempt_abs, fn)
        if not os.path.isfile(src):
            if fn in ("uel_energy_balance.csv", "uel_u5_state_audit.csv", "uel_rollback_snapshots.csv"):
                reasons.append("Missing required UEL CSV: %s" % src)
            continue
        if launch_epoch is not None and os.path.getmtime(src) < (float(launch_epoch) - 1.0):
            reasons.append("Stale UEL CSV: %s" % src)
            continue
        if os.path.getsize(src) <= 0:
            reasons.append("Empty UEL CSV: %s" % src)
            continue
        dst = os.path.join(attempt_abs, "%s_%s" % (job_prefix, fn))
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy2(src, dst)
        promoted_csvs[fn] = {"promoted_path": dst, "sha256": compute_sha256(dst), "bytes": int(os.path.getsize(dst))}

    manifest = {
        "schema": "P311_R1_N1_RAW_COLLECTION_MANIFEST_V1",
        "collected_at_utc": utc_now_iso(),
        "classification_scope": "ARTIFACT_AVAILABILITY_AND_HASH_INTEGRITY_ONLY_NOT_SCIENTIFIC_PASS",
        "ready_for_frozen_n1_audit": len(reasons) == 0,
        "partial_collection": bool(allow_partial and len(reasons) > 0),
        "attempt_dir": attempt_abs,
        "job_prefix": job_prefix,
        "unique_accepted_sta_increments": len(uniq_incs),
        "raw_solver_artifacts": raw_files,
        "promoted_solver_csvs": promoted_csvs,
        "reasons": reasons,
    }
    atomic_write_json(out_manifest_path, manifest)
    return manifest


def backup_raw_attempts_to_permanent_archive(pkg_dir, attempt_dirs, archive_root=None, extra_result_files=None):
    """
    P311-BACKUP-01: Copy complete authentic datacheck & solve attempt directories (including
    .odb, .fil, .dat, .msg, .sta, .inp, .for, CSVs, exec_records, and terminal donor NPZ)
    to permanent university home storage and hash-verify EVERY copied file.
    """
    p = resolve_pkg_paths(pkg_dir)
    cfg = _read_json(p["workstation_cfg"])
    dest_root = os.path.abspath(expand_workstation_path(archive_root or cfg["directories"]["permanent_raw_backup_dir_default"]))
    os.makedirs(dest_root, exist_ok=True)

    verified_files = []
    for src_dir in attempt_dirs:
        if not src_dir or not os.path.isdir(src_dir):
            continue
        src_abs = os.path.abspath(src_dir)
        att_name = os.path.basename(src_abs)
        dst_dir = os.path.join(dest_root, att_name)
        os.makedirs(dst_dir, exist_ok=True)
        for fn in sorted(os.listdir(src_abs)):
            src_f = os.path.join(src_abs, fn)
            if not os.path.isfile(src_f):
                continue
            dst_f = os.path.join(dst_dir, fn)
            shutil.copy2(src_f, dst_f)
            s_sha = compute_sha256(src_f)
            d_sha = compute_sha256(dst_f)
            if s_sha != d_sha:
                raise RuntimeError("P311-BACKUP-01 hash mismatch after raw backup: %s" % dst_f)
            verified_files.append({"relative_path": "%s/%s" % (att_name, fn), "bytes": int(os.path.getsize(dst_f)), "sha256": d_sha})

    for ef in (extra_result_files or []):
        if ef and os.path.isfile(ef):
            res_sub = os.path.join(dest_root, "audit_and_donor_artifacts")
            os.makedirs(res_sub, exist_ok=True)
            dst_f = os.path.join(res_sub, os.path.basename(ef))
            shutil.copy2(ef, dst_f)
            s_sha, d_sha = compute_sha256(ef), compute_sha256(dst_f)
            if s_sha != d_sha:
                raise RuntimeError("P311-BACKUP-01 extra artifact hash mismatch: %s" % dst_f)
            verified_files.append({"relative_path": "audit_and_donor_artifacts/%s" % os.path.basename(ef), "bytes": int(os.path.getsize(dst_f)), "sha256": d_sha})

    man = {
        "schema": "P311_R1_PERMANENT_RAW_BACKUP_MANIFEST_V1",
        "backed_up_at_utc": utc_now_iso(),
        "archive_root": dest_root,
        "files_verified_count": len(verified_files),
        "all_hashes_verified": True,
        "files": verified_files,
    }
    man_out = os.path.join(dest_root, "RAW_BACKUP_SHA256_MANIFEST.json")
    atomic_write_json(man_out, man)
    return man


def run_abq2025_odb_extraction(pkg_dir, attempt_dir, job_prefix, out_dir):
    """Run `/app/bin/abq2025 python src/odb_extract_abq.py` on the workstation ODB."""
    p = resolve_pkg_paths(pkg_dir)
    cfg = _read_json(p["workstation_cfg"])
    abq_exe = cfg["executables"]["abaqus"]
    odb_path = os.path.join(os.path.abspath(attempt_dir), job_prefix + ".odb")
    helper = os.path.join(SRC_DIR, "odb_extract_abq.py")
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.isfile(odb_path):
        return {"executed": False, "passed": False, "reasons": ["Missing ODB file: %s" % odb_path]}
    if not os.path.isfile(abq_exe):
        return {"executed": False, "passed": False, "reasons": ["Missing workstation Abaqus executable: %s" % abq_exe]}
    proc = subprocess.run([abq_exe, "python", helper, odb_path, os.path.abspath(out_dir), job_prefix], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    summary_p = os.path.join(out_dir, "%s_odb_extracted_summary.json" % job_prefix)
    ok = (proc.returncode == 0) and os.path.isfile(summary_p)
    res = {"executed": True, "passed": ok, "returncode": int(proc.returncode), "summary_path": summary_p if ok else None, "stdout_excerpt": proc.stdout[-1500:]}
    if ok:
        res["summary"] = _read_json(summary_p)
    return res


def build_review_archive(pkg_dir, attempt_dir, job_prefix, archive_out_path, state_dir=None):
    """Build lightweight review bundle (strictly separate from permanent raw .odb/.fil backup)."""
    pkg_abs = os.path.abspath(pkg_dir)
    att_abs = os.path.abspath(attempt_dir) if attempt_dir else None
    ws_state = resolve_authoritative_state_dir(pkg_dir, override_state_dir=state_dir)
    os.makedirs(os.path.dirname(os.path.abspath(archive_out_path)), exist_ok=True)

    included = []
    with tarfile.open(archive_out_path, "w:gz") as tf:
        for base_label, root_dir in (("results", os.path.join(pkg_abs, "results")), ("manifests", os.path.join(pkg_abs, "manifests")), ("workstation_state", ws_state)):
            if not os.path.isdir(root_dir):
                continue
            for r, _dirs, files in os.walk(root_dir):
                for fn in sorted(files):
                    if fn.endswith((".tar.gz", ".zip", ".lock")):
                        continue
                    full = os.path.join(r, fn)
                    arc = "%s/%s" % (base_label, os.path.relpath(full, root_dir).replace("\\", "/"))
                    tf.add(full, arcname=arc)
                    included.append(arc)
        if att_abs and os.path.isdir(att_abs):
            for fn in sorted(os.listdir(att_abs)):
                if fn.lower().endswith((".sta", ".dat", ".msg", ".log", ".json", ".csv")):
                    full = os.path.join(att_abs, fn)
                    arc = "solve_attempt_lightweight/%s" % fn
                    tf.add(full, arcname=arc)
                    included.append(arc)
    return {"archive_path": os.path.abspath(archive_out_path), "archive_sha256": compute_sha256(archive_out_path), "bytes": int(os.path.getsize(archive_out_path)), "files_included": len(included)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 311 R1 raw collection, permanent raw backup, and review archive")
    ap.add_argument("--pkg-dir", default=PKG_DIR_DEFAULT)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--archive-root", default=None)
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--job-prefix", default="PK_C3_STAGE_N1_C0_CONSTR")
    ap.add_argument("--collect", action="store_true")
    ap.add_argument("--allow-partial", action="store_true")
    ap.add_argument("--extract-odb", action="store_true")
    ap.add_argument("--permanent-backup", action="store_true")
    ap.add_argument("--build-review-archive", action="store_true")
    args = ap.parse_args(argv)

    ws_state = resolve_authoritative_state_dir(args.pkg_dir, override_state_dir=args.state_dir)
    solve_ptr_p = os.path.join(ws_state, "n1_latest_solve_attempt.json")
    dc_ptr_p = os.path.join(ws_state, "n1_latest_dc_attempt.json")
    attempt_dir = args.attempt_dir
    launch_epoch = None
    if not attempt_dir and os.path.isfile(solve_ptr_p):
        ptr = _read_json(solve_ptr_p)
        attempt_dir = ptr.get("attempt_dir")
        launch_epoch = ptr.get("launch_epoch")
    if not attempt_dir and args.allow_partial and os.path.isfile(dc_ptr_p):
        attempt_dir = _read_json(dc_ptr_p).get("attempt_dir")

    results_dir = os.path.join(args.pkg_dir, "results")
    if args.collect:
        if not attempt_dir:
            if args.allow_partial:
                atomic_write_json(os.path.join(results_dir, "N1_RAW_COLLECTION_MANIFEST.json"), {"ready_for_frozen_n1_audit": False, "reasons": ["No attempt directory found"]})
                return 0
            raise RuntimeError("No solve attempt directory found")
        m = collect_n1_raw_outputs(attempt_dir, args.job_prefix, launch_epoch, os.path.join(results_dir, "N1_RAW_COLLECTION_MANIFEST.json"), allow_partial=args.allow_partial)
        print(json.dumps(m, indent=2))
        return 0 if (m["ready_for_frozen_n1_audit"] or args.allow_partial) else 5

    if args.extract_odb:
        r = run_abq2025_odb_extraction(args.pkg_dir, attempt_dir, args.job_prefix, results_dir)
        print(json.dumps(r, indent=2))
        return 0 if r.get("passed") else 6

    if args.permanent_backup:
        dirs = []
        for p_f in (dc_ptr_p, solve_ptr_p):
            if os.path.isfile(p_f):
                dirs.append(_read_json(p_f).get("attempt_dir"))
        if attempt_dir and attempt_dir not in dirs:
            dirs.append(attempt_dir)
        extras = [os.path.join(results_dir, "%s_terminal_donor_state.npz" % args.job_prefix), os.path.join(results_dir, "%s_scientific_audit.json" % args.job_prefix), os.path.join(results_dir, "N1_INDEPENDENT_REVIEW_HANDOFF.json")]
        r = backup_raw_attempts_to_permanent_archive(args.pkg_dir, dirs, archive_root=args.archive_root, extra_result_files=extras)
        print(json.dumps({"archive_root": r["archive_root"], "files_verified_count": r["files_verified_count"], "all_hashes_verified": r["all_hashes_verified"]}, indent=2))
        return 0

    if args.build_review_archive:
        arch = os.path.join(results_dir, "Method_C_Case3_Stage_N1_Review_Bundle.tar.gz")
        r = build_review_archive(args.pkg_dir, attempt_dir, args.job_prefix, arch, state_dir=args.state_dir)
        print(json.dumps(r, indent=2))
        return 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
