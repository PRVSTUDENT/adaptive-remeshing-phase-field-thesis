# -*- coding: utf-8 -*-
"""
execution_controller.py (Package 311 R1)
========================================
Single-workstation Stage N1 controller for imfd024 (Debian Linux 13.8):
  - Uses authoritative workstation-wide state dir ($HOME/.local/state/method_c_case3_stage_n1)
    so duplicate ZIP extractions cannot bypass once-only accounting (P311-PREFLIGHT-03);
  - Enforces affirmative license probe, bound Muse+user authorization, and frozen strict
    N0-DECK-01 validation on BOTH top-level preflight AND direct datacheck entrypoints
    (P311-LICENSE-01/02, P311-AUTH-01, P311-DECK-01);
  - Runs finite 1800s wall-capped datacheck (no accepted-increment timer) and 1-CPU
    7200s-inactivity / 28800s-wall solve under 8 gb Abaqus memory within >=12 GB free RAM,
    verifying PGID descendant termination on exit and stopping cleanly before N2.
"""

from __future__ import division, print_function

import argparse
import json
import os
import shutil
import sys

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
PKG_DIR_DEFAULT = os.path.abspath(os.path.join(SRC_DIR, ".."))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from execution_provenance import (
    EXPECTED_UEL_SHA256,
    _read_json,
    expand_workstation_path,
    prepare_immutable_attempt_dir,
    probe_workstation_environment,
    probe_workstation_license_readonly,
    resolve_authoritative_state_dir,
    resolve_pkg_paths,
    update_ledger_lifecycle,
    verify_authorized_execution,
    verify_datacheck_receipt_for_solve,
    verify_datacheck_strict,
    verify_executed_attempt_copies,
    verify_package_integrity,
    verify_semantic_deck_equivalence,
)
from solver_watchdog import atomic_write_json, run_monitored_command, utc_now_iso


def resolve_runtime_paths(pkg_dir, scratch_root=None, state_dir=None):
    """Resolve scratch run paths and authoritative workstation-wide state paths."""
    p = resolve_pkg_paths(pkg_dir)
    cfg = _read_json(p["workstation_cfg"])
    if scratch_root:
        run_root = os.path.abspath(expand_workstation_path(scratch_root))
    else:
        run_root = os.path.abspath(expand_workstation_path(cfg["directories"]["scratch_run_root_default"]))
    ws_state_dir = resolve_authoritative_state_dir(pkg_dir, override_state_dir=state_dir)
    backup_root = os.path.abspath(expand_workstation_path(cfg["directories"]["permanent_raw_backup_dir_default"]))
    results_dir = os.path.join(os.path.abspath(pkg_dir), "results")
    return {
        "run_root": run_root,
        "attempts_dir": os.path.join(run_root, "attempts"),
        "ws_state_dir": ws_state_dir,
        "backup_root": backup_root,
        "results_dir": results_dir,
        "ledger_path": os.path.join(ws_state_dir, "workstation_once_only_ledger.json"),
        "preflight_out": os.path.join(results_dir, "P311_R1_WORKSTATION_PREFLIGHT.json"),
        "dc_receipt_out": os.path.join(ws_state_dir, "n1_datacheck_receipt.json"),
        "dc_pointer_out": os.path.join(ws_state_dir, "n1_latest_dc_attempt.json"),
        "solve_pointer_out": os.path.join(ws_state_dir, "n1_latest_solve_attempt.json"),
    }


def run_preflight_cmd(pkg_dir, scratch_root=None, auth_file=None, review_file=None, state_dir=None, offline_only=False):
    """Run comprehensive workstation, integrity, frozen strict deck, affirmative license, and auth preflight."""
    p = resolve_pkg_paths(pkg_dir)
    rt = resolve_runtime_paths(pkg_dir, scratch_root=scratch_root, state_dir=state_dir)
    cfg = _read_json(p["workstation_cfg"])

    pkg_chk = verify_package_integrity(pkg_dir, expected_uel_sha256=EXPECTED_UEL_SHA256)
    sem_chk = verify_semantic_deck_equivalence(pkg_dir)
    env_chk = probe_workstation_environment(
        pkg_dir, run_compiler_probe=(not offline_only), run_rclone_probe=(not offline_only)
    )
    lic_chk = (
        {"preflight_readonly_pass": False, "affirmative_entitlement_evidence": False, "requires_datacheck_msg_corroboration": True, "skipped_offline": True, "reasons": ["Offline mode deferred live license probe"]}
        if offline_only
        else probe_workstation_license_readonly(cfg["executables"]["abaqus"])
    )
    auth_chk = verify_authorized_execution(pkg_dir, auth_file=auth_file, review_file=review_file)

    technical_ok = bool(
        pkg_chk["verified"]
        and sem_chk["semantic_equivalence_pass"]
        and env_chk["workstation_runtime_ready"]
        and lic_chk["preflight_readonly_pass"]
    )
    if offline_only:
        overall = "OFFLINE_PACKAGE_VALID_WORKSTATION_CHECKS_DEFERRED" if (pkg_chk["verified"] and sem_chk["semantic_equivalence_pass"]) else "PREFLIGHT_FAILED"
    elif not technical_ok:
        overall = "WORKSTATION_PREFLIGHT_FAILED"
    elif not auth_chk["authorized"]:
        overall = "PREFLIGHT_PASS_AWAITING_BOUNDED_AUTHORIZATION"
    else:
        overall = "READY_FOR_BOUNDED_STAGE_N1_EXECUTION"

    report = {
        "schema": "P311_R1_WORKSTATION_PREFLIGHT_V1",
        "generated_at_utc": utc_now_iso(),
        "package_dir": os.path.abspath(pkg_dir),
        "runtime_paths": rt,
        "execution_counts": {
            "abaqus_datachecks_launched": 0,
            "abaqus_solves_launched": 0,
            "hpc_pbs_submissions": 0,
            "hpc_ssh_connections": 0,
            "cumulative_pbs_submissions_preserved": 113,
        },
        "package_integrity": pkg_chk,
        "semantic_deck_equivalence_P311_DECK_01": sem_chk,
        "workstation_environment": env_chk,
        "license_readonly_probe_P311_LICENSE_01": lic_chk,
        "bounded_authorization_P311_AUTH_01": auth_chk,
        "technical_workstation_preflight_pass": technical_ok,
        "overall_status": overall,
    }
    atomic_write_json(rt["preflight_out"], report)
    return report


def _build_abq_bash_cmd(setvars_path, abaqus_exe, job_name, inp_file, uel_file, cpus, memory, is_datacheck):
    dc_flag = " datacheck" if is_datacheck else ""
    script = (
        'set -e\n'
        'set +e\n'
        'source "$1" intel64 >/dev/null 2>&1\n'
        'set -e\n'
        'command -v ifort >/dev/null 2>&1 || { echo "ABAQUS_WRAPPER_ERROR: ifort not found after oneAPI setvars"; exit 91; }\n'
        'exec "$2" job="$3" input="$4" user="$5" cpus="$6" memory="$7" interactive ask_delete=OFF%s\n' % dc_flag
    )
    return [
        "bash", "-c", script, "_",
        setvars_path, abaqus_exe, job_name, inp_file, uel_file, str(int(cpus)), str(memory),
    ]


def execute_datacheck(pkg_dir, scratch_root=None, auth_file=None, review_file=None, state_dir=None, _license_probe_fn=None):
    """P311-LICENSE-02 & P311-DECK-01: Full mandatory gate enforced directly inside datacheck entrypoint."""
    p = resolve_pkg_paths(pkg_dir)
    rt = resolve_runtime_paths(pkg_dir, scratch_root=scratch_root, state_dir=state_dir)
    cfg = _read_json(p["workstation_cfg"])
    lim = _read_json(p["execution_limits"])

    auth = verify_authorized_execution(pkg_dir, auth_file=auth_file, review_file=review_file)
    if not auth["authorized"]:
        raise RuntimeError("Datacheck refused (P311-AUTH-01): %r" % (auth["reasons"],))

    prov = verify_package_integrity(pkg_dir, expected_uel_sha256=EXPECTED_UEL_SHA256)
    if not prov["verified"]:
        raise RuntimeError("Datacheck refused (package integrity): %r" % (prov["reasons"],))

    sem = verify_semantic_deck_equivalence(pkg_dir)
    if not sem["semantic_equivalence_pass"]:
        raise RuntimeError("Datacheck refused (P311-DECK-01): %r" % (sem["reasons"],))

    lic = (_license_probe_fn or probe_workstation_license_readonly)(cfg["executables"]["abaqus"])
    if not lic["preflight_readonly_pass"]:
        raise RuntimeError("Datacheck refused (P311-LICENSE-01/02): %r" % (lic["reasons"],))

    env_chk = probe_workstation_environment(pkg_dir, run_compiler_probe=True, run_rclone_probe=False)
    if not env_chk["workstation_runtime_ready"]:
        raise RuntimeError("Datacheck refused (workstation runtime): %r" % (env_chk,))

    dc_res_id = auth["n1_dc_reservation_id"]
    attempt_id = "n1_dc_%s" % dc_res_id.replace(":", "_")
    attempt_dir = os.path.join(rt["attempts_dir"], attempt_id)
    dc_job = lim["n1_dc_job_name"]

    prepare_immutable_attempt_dir(
        attempt_dir=attempt_dir,
        ledger_path=rt["ledger_path"],
        attempt_id=attempt_id,
        step_key="N1_DC",
        reservation_id=dc_res_id,
        metadata={
            "job_name": dc_job,
            "authorization_sha256": auth["authorization_sha256"],
            "manifest_sha256": prov["manifest_sha256"],
        },
    )
    atomic_write_json(rt["dc_pointer_out"], {"attempt_id": attempt_id, "reservation_id": dc_res_id, "attempt_dir": os.path.abspath(attempt_dir), "job_prefix": dc_job})

    dst_inp = os.path.join(attempt_dir, os.path.basename(p["inp_path"]))
    dst_uel = os.path.join(attempt_dir, os.path.basename(p["uel_path"]))
    shutil.copy2(p["inp_path"], dst_inp)
    shutil.copy2(p["uel_path"], dst_uel)
    copy_chk = verify_executed_attempt_copies(dst_inp, dst_uel, prov["inp_sha256"], prov["uel_sha256"])
    if not copy_chk["verified"]:
        update_ledger_lifecycle(rt["ledger_path"], "N1_DC", attempt_id, dc_res_id, "FAILED_COPY_CHECK", copy_chk)
        raise RuntimeError("Executed attempt copy verification failed: %r" % (copy_chk["reasons"],))

    update_ledger_lifecycle(rt["ledger_path"], "N1_DC", attempt_id, dc_res_id, "RUNNING")
    cmd = _build_abq_bash_cmd(
        cfg["executables"]["intel_oneapi_setvars"], cfg["executables"]["abaqus"],
        dc_job, os.path.basename(dst_inp), os.path.basename(dst_uel),
        cpus=int(lim["cpus_per_solver"]), memory=str(lim["abaqus_memory"]), is_datacheck=True,
    )
    stdout_log = os.path.join(attempt_dir, "%s_stdout.log" % dc_job)
    exec_rec_path = os.path.join(attempt_dir, "%s_exec_record.json" % dc_job)

    run_res = run_monitored_command(
        cmd=cmd, work_dir=attempt_dir, stdout_log_path=stdout_log, sta_path=None,
        inactivity_limit_s=float(lim["accepted_increment_inactivity_limit_s"]),
        total_wall_limit_s=float(lim["datacheck_wall_limit_s"]),
        poll_interval_s=float(lim["watchdog_poll_interval_s"]),
        enforce_accepted_increment_watchdog=False,
        exec_record_out=exec_rec_path, attempt_id=attempt_id, reservation_id=dc_res_id, step_key="N1_DC",
        extra_metadata={"job_name": dc_job, "mode": "datacheck"},
    )

    rcpt = verify_datacheck_strict(
        attempt_id=attempt_id, reservation_id=dc_res_id, attempt_dir=attempt_dir, dc_job=dc_job,
        dc_dat_path=os.path.join(attempt_dir, dc_job + ".dat"),
        dc_msg_path=os.path.join(attempt_dir, dc_job + ".msg"),
        dc_stdout_path=stdout_log, attempt_inp_path=dst_inp, attempt_uel_path=dst_uel,
        manifest_sha256=prov["manifest_sha256"], authorization_sha256=auth["authorization_sha256"],
        exec_record_path=exec_rec_path, expected_uel_sha256=prov["uel_sha256"], expected_inp_sha256=prov["inp_sha256"],
    )
    atomic_write_json(rt["dc_receipt_out"], rcpt)
    if not rcpt["passed"]:
        status = "TERMINATED_BY_WATCHDOG" if run_res["timed_out_reason"] else "FAILED_DATACHECK"
        update_ledger_lifecycle(rt["ledger_path"], "N1_DC", attempt_id, dc_res_id, status, {"reasons": rcpt["reasons"]})
        raise RuntimeError("Stage N1 datacheck failed: %r" % (rcpt["reasons"],))

    update_ledger_lifecycle(
        rt["ledger_path"], "N1_DC", attempt_id, dc_res_id, "COMPLETED",
        {"receipt_path": rt["dc_receipt_out"], "wall_s": run_res["wall_s"]},
    )
    return rcpt


def execute_solve(pkg_dir, scratch_root=None, auth_file=None, review_file=None, state_dir=None, _license_probe_fn=None):
    """Execute bounded 1-CPU Stage N1 solve after full datacheck receipt + COMPLETED ledger + license gates."""
    p = resolve_pkg_paths(pkg_dir)
    rt = resolve_runtime_paths(pkg_dir, scratch_root=scratch_root, state_dir=state_dir)
    cfg = _read_json(p["workstation_cfg"])
    lim = _read_json(p["execution_limits"])

    auth = verify_authorized_execution(pkg_dir, auth_file=auth_file, review_file=review_file)
    if not auth["authorized"]:
        raise RuntimeError("Solve refused (P311-AUTH-01): %r" % (auth["reasons"],))

    prov = verify_package_integrity(pkg_dir, expected_uel_sha256=EXPECTED_UEL_SHA256)
    if not prov["verified"]:
        raise RuntimeError("Solve refused (package integrity): %r" % (prov["reasons"],))

    lic = (_license_probe_fn or probe_workstation_license_readonly)(cfg["executables"]["abaqus"])
    if not lic["preflight_readonly_pass"]:
        raise RuntimeError("Solve refused (P311-LICENSE-01/02): %r" % (lic["reasons"],))

    env_chk = probe_workstation_environment(pkg_dir, run_compiler_probe=True, run_rclone_probe=False)
    if not env_chk["workstation_runtime_ready"]:
        raise RuntimeError("Solve refused (workstation runtime)")

    solve_res_id = auth["n1_solve_reservation_id"]
    attempt_id = "n1_solve_%s" % solve_res_id.replace(":", "_")
    attempt_dir = os.path.join(rt["attempts_dir"], attempt_id)
    solve_job = lim["n1_solve_job_name"]

    prepare_immutable_attempt_dir(
        attempt_dir=attempt_dir, ledger_path=rt["ledger_path"],
        attempt_id=attempt_id, step_key="N1_SOLVE", reservation_id=solve_res_id,
        metadata={"job_name": solve_job, "authorization_sha256": auth["authorization_sha256"], "manifest_sha256": prov["manifest_sha256"]},
    )

    dst_inp = os.path.join(attempt_dir, os.path.basename(p["inp_path"]))
    dst_uel = os.path.join(attempt_dir, os.path.basename(p["uel_path"]))
    shutil.copy2(p["inp_path"], dst_inp)
    shutil.copy2(p["uel_path"], dst_uel)

    rcpt_chk = verify_datacheck_receipt_for_solve(
        receipt_path=rt["dc_receipt_out"], pkg_dir=pkg_dir, ledger_path=rt["ledger_path"],
        expected_dc_job=lim["n1_dc_job_name"], expected_dc_reservation_id=auth["n1_dc_reservation_id"],
        expected_authorization_sha256=auth["authorization_sha256"],
        solve_attempt_inp_path=dst_inp, solve_attempt_uel_path=dst_uel, expected_uel_sha256=prov["uel_sha256"],
    )
    if not rcpt_chk["authorized"]:
        update_ledger_lifecycle(rt["ledger_path"], "N1_SOLVE", attempt_id, solve_res_id, "FAILED_PRECONDITION", {"reasons": rcpt_chk["reasons"]})
        raise RuntimeError("P310-PREFLIGHT-01/02 solve precondition failed: %r" % (rcpt_chk["reasons"],))

    update_ledger_lifecycle(rt["ledger_path"], "N1_SOLVE", attempt_id, solve_res_id, "RUNNING")
    cmd = _build_abq_bash_cmd(
        cfg["executables"]["intel_oneapi_setvars"], cfg["executables"]["abaqus"],
        solve_job, os.path.basename(dst_inp), os.path.basename(dst_uel),
        cpus=int(lim["cpus_per_solver"]), memory=str(lim["abaqus_memory"]), is_datacheck=False,
    )
    stdout_log = os.path.join(attempt_dir, "%s_stdout.log" % solve_job)
    exec_rec_path = os.path.join(attempt_dir, "%s_exec_record.json" % solve_job)
    sta_path = os.path.join(attempt_dir, solve_job + ".sta")

    # Record solve pointer BEFORE launch so failure/collection always locates attempt_dir (P311-FAILURE-01)
    atomic_write_json(rt["solve_pointer_out"], {"attempt_id": attempt_id, "reservation_id": solve_res_id, "attempt_dir": os.path.abspath(attempt_dir), "job_prefix": solve_job, "status": "LAUNCHING"})

    run_res = run_monitored_command(
        cmd=cmd, work_dir=attempt_dir, stdout_log_path=stdout_log, sta_path=sta_path,
        inactivity_limit_s=float(lim["accepted_increment_inactivity_limit_s"]),
        total_wall_limit_s=float(lim["solve_wall_limit_s"]),
        poll_interval_s=float(lim["watchdog_poll_interval_s"]),
        enforce_accepted_increment_watchdog=True,
        exec_record_out=exec_rec_path, attempt_id=attempt_id, reservation_id=solve_res_id, step_key="N1_SOLVE",
        extra_metadata={"job_name": solve_job, "mode": "solve"},
    )

    pointer = {
        "attempt_id": attempt_id, "reservation_id": solve_res_id, "attempt_dir": os.path.abspath(attempt_dir),
        "job_prefix": solve_job, "exec_record_path": os.path.abspath(exec_rec_path), "stdout_log_path": os.path.abspath(stdout_log),
        "launch_epoch": run_res["launch_epoch"], "exit_epoch": run_res["exit_epoch"], "wall_s": run_res["wall_s"],
        "returncode": run_res["returncode"], "timed_out_reason": run_res["timed_out_reason"],
        "descendants_verified_dead": run_res["descendants_verified_dead"],
        "unique_accepted_increments_observed": run_res["unique_accepted_increments_observed"],
    }
    atomic_write_json(rt["solve_pointer_out"], pointer)
    final_status = "COMPLETED" if (run_res["returncode"] == 0 and run_res["timed_out_reason"] is None and run_res["descendants_verified_dead"]) else (
        "TERMINATED_BY_WATCHDOG" if run_res["timed_out_reason"] else "FAILED_SOLVE_OR_UNRESOLVED"
    )
    update_ledger_lifecycle(rt["ledger_path"], "N1_SOLVE", attempt_id, solve_res_id, final_status, pointer)
    return pointer


def main(argv=None):
    ap = argparse.ArgumentParser(description="Package 311 R1 portable university workstation Stage N1 controller")
    ap.add_argument("--pkg-dir", default=PKG_DIR_DEFAULT)
    ap.add_argument("--scratch-root", default=None)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--auth-file", default=None)
    ap.add_argument("--review-file", default=None)
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--offline-only", action="store_true")
    ap.add_argument("--check-authorization", action="store_true")
    ap.add_argument("--run-datacheck", action="store_true")
    ap.add_argument("--run-solve", action="store_true")
    args = ap.parse_args(argv)

    if args.preflight:
        r = run_preflight_cmd(args.pkg_dir, scratch_root=args.scratch_root, auth_file=args.auth_file, review_file=args.review_file, state_dir=args.state_dir, offline_only=args.offline_only)
        print(json.dumps({
            "overall_status": r["overall_status"],
            "technical_workstation_preflight_pass": r["technical_workstation_preflight_pass"],
            "authorized": r["bounded_authorization_P311_AUTH_01"]["authorized"],
            "preflight_out": r["runtime_paths"]["preflight_out"],
        }, indent=2))
        if args.offline_only:
            return 0 if (r["package_integrity"]["verified"] and r["semantic_deck_equivalence_P311_DECK_01"]["semantic_equivalence_pass"]) else 2
        return 0 if r["technical_workstation_preflight_pass"] else 2

    if args.check_authorization:
        r = verify_authorized_execution(args.pkg_dir, auth_file=args.auth_file, review_file=args.review_file)
        print(json.dumps(r, indent=2))
        return 0 if r["authorized"] else 10

    if args.run_datacheck:
        r = execute_datacheck(args.pkg_dir, scratch_root=args.scratch_root, auth_file=args.auth_file, review_file=args.review_file, state_dir=args.state_dir)
        print(json.dumps(r, indent=2))
        return 0 if r["passed"] else 3

    if args.run_solve:
        r = execute_solve(args.pkg_dir, scratch_root=args.scratch_root, auth_file=args.auth_file, review_file=args.review_file, state_dir=args.state_dir)
        print(json.dumps(r, indent=2))
        return 0 if (r["returncode"] == 0 and r["timed_out_reason"] is None and r["descendants_verified_dead"]) else 4

    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
