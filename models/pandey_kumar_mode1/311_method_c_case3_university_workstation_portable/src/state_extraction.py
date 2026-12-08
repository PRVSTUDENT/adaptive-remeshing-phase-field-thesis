# -*- coding: utf-8 -*-
"""
state_extraction.py (Package 311)
=================================
N1 raw artifact availability collector (P310-PREFLIGHT-07), Abaqus 2025 Python ODB
extraction launcher, and review bundle packager. Strictly distinguishes artifact availability
and hash integrity ('ready_for_frozen_n1_audit') from frozen scientific acceptance.
"""

from __future__ import division, print_function

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR_DEFAULT = os.path.abspath(os.path.join(SRC_DIR, ".."))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from execution_provenance import resolve_pkg_paths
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


def collect_n1_raw_outputs(attempt_dir, job_prefix, launch_epoch, out_manifest_path):
    """
    P310-PREFLIGHT-07: Check existence, non-zero size, freshness (mtime >= launch_epoch - 1s),
    and SHA-256 of ALL raw solver outputs (.sta, .msg, .dat, .fil, .odb + UEL CSVs).
    Returns 'ready_for_frozen_n1_audit' (artifact availability only, NOT scientific pass).
    """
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
            if fn in ("uel_energy_balance.csv", "uel_u5_state_audit.csv"):
                reasons.append("Missing mandatory UEL CSV: %s" % src)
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
        "schema": "P311_N1_RAW_COLLECTION_MANIFEST_V1",
        "collected_at_utc": utc_now_iso(),
        "classification_scope": "ARTIFACT_AVAILABILITY_AND_HASH_INTEGRITY_ONLY_NOT_SCIENTIFIC_PASS",
        "ready_for_frozen_n1_audit": len(reasons) == 0,
        "attempt_dir": attempt_abs,
        "job_prefix": job_prefix,
        "unique_accepted_sta_increments": len(uniq_incs),
        "raw_solver_artifacts": raw_files,
        "promoted_solver_csvs": promoted_csvs,
        "reasons": reasons,
    }
    atomic_write_json(out_manifest_path, manifest)
    return manifest


def run_abq2025_odb_extraction(pkg_dir, attempt_dir, job_prefix, out_dir):
    """Run `/app/bin/abq2025 python src/odb_extract_abq.py` on the workstation ODB."""
    p = resolve_pkg_paths(pkg_dir)
    cfg = json.load(open(p["workstation_cfg"], "r", encoding="utf-8"))
    abq_exe = cfg["executables"]["abaqus"]
    odb_path = os.path.join(os.path.abspath(attempt_dir), job_prefix + ".odb")
    helper = os.path.join(SRC_DIR, "odb_extract_abq.py")
    os.makedirs(out_dir, exist_ok=True)
    if not os.path.isfile(odb_path):
        return {"executed": False, "passed": False, "reasons": ["Missing ODB file: %s" % odb_path]}
    if not os.path.isfile(abq_exe):
        return {"executed": False, "passed": False, "reasons": ["Missing workstation Abaqus executable: %s" % abq_exe]}

    proc = subprocess.run(
        [abq_exe, "python", helper, odb_path, os.path.abspath(out_dir), job_prefix],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600,
    )
    summary_p = os.path.join(out_dir, "%s_odb_extracted_summary.json" % job_prefix)
    ok = (proc.returncode == 0) and os.path.isfile(summary_p)
    res = {
        "executed": True,
        "passed": ok,
        "returncode": int(proc.returncode),
        "summary_path": summary_p if os.path.isfile(summary_p) else None,
        "stdout_excerpt": proc.stdout[-1500:],
    }
    if ok:
        res["summary"] = json.load(open(summary_p, "r", encoding="utf-8"))
    return res


def build_review_archive(pkg_dir, attempt_dir, job_prefix, archive_out_path):
    """
    Package all lightweight review artifacts (CSVs, JSONs, figures, text logs, handoff,
    receipts, ledger, summary, NOT raw binary .odb/.fil/.res) into a single .tar.gz bundle.
    """
    pkg_abs = os.path.abspath(pkg_dir)
    att_abs = os.path.abspath(attempt_dir) if attempt_dir else None
    os.makedirs(os.path.dirname(os.path.abspath(archive_out_path)), exist_ok=True)

    included = []
    with tarfile.open(archive_out_path, "w:gz") as tf:
        for folder in ("results", "workstation_state", "manifests", "configuration"):
            fdir = os.path.join(pkg_abs, folder)
            if not os.path.isdir(fdir):
                continue
            for root, _dirs, files in os.walk(fdir):
                for fn in sorted(files):
                    if fn.endswith((".tar.gz", ".zip")):
                        continue
                    full = os.path.join(root, fn)
                    arc = os.path.join("package", os.path.relpath(full, pkg_abs)).replace("\\", "/")
                    tf.add(full, arcname=arc)
                    included.append(arc)

        if att_abs and os.path.isdir(att_abs):
            keep_exts = (".sta", ".dat", ".msg", ".log", ".json", ".csv", ".inp", ".for")
            for fn in sorted(os.listdir(att_abs)):
                if fn.lower().endswith(keep_exts):
                    full = os.path.join(att_abs, fn)
                    arc = os.path.join("solve_attempt_lightweight", fn).replace("\\", "/")
                    tf.add(full, arcname=arc)
                    included.append(arc)

    return {
        "archive_path": os.path.abspath(archive_out_path),
        "archive_sha256": compute_sha256(archive_out_path),
        "bytes": int(os.path.getsize(archive_out_path)),
        "files_included": len(included),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 311 Stage N1 raw output collection & extraction")
    ap.add_argument("--pkg-dir", default=PKG_DIR_DEFAULT)
    ap.add_argument("--collect", action="store_true")
    ap.add_argument("--extract-odb", action="store_true")
    ap.add_argument("--build-review-archive", action="store_true")
    ap.add_argument("--attempt-dir", default=None)
    ap.add_argument("--job-prefix", default="PK_C3_STAGE_N1_C0_CONSTR")
    args = ap.parse_args(argv)

    pointer_p = os.path.join(args.pkg_dir, "workstation_state", "n1_latest_solve_attempt.json")
    attempt_dir = args.attempt_dir
    launch_epoch = None
    if not attempt_dir and os.path.isfile(pointer_p):
        ptr = json.load(open(pointer_p, "r", encoding="utf-8"))
        attempt_dir = ptr.get("attempt_dir")
        launch_epoch = ptr.get("launch_epoch")

    results_dir = os.path.join(args.pkg_dir, "results")
    if args.collect:
        if not attempt_dir:
            raise RuntimeError("No solve attempt directory supplied or recorded")
        m = collect_n1_raw_outputs(
            attempt_dir, args.job_prefix, launch_epoch,
            os.path.join(results_dir, "N1_RAW_COLLECTION_MANIFEST.json"),
        )
        print(json.dumps(m, indent=2))
        return 0 if m["ready_for_frozen_n1_audit"] else 5

    if args.extract_odb:
        r = run_abq2025_odb_extraction(args.pkg_dir, attempt_dir, args.job_prefix, results_dir)
        print(json.dumps(r, indent=2))
        return 0 if r.get("passed") else 6

    if args.build_review_archive:
        arch = os.path.join(results_dir, "Method_C_Case3_Stage_N1_Review_Bundle.tar.gz")
        r = build_review_archive(args.pkg_dir, attempt_dir, args.job_prefix, arch)
        print(json.dumps(r, indent=2))
        return 0

    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
