#!/usr/bin/env python
"""EXP_V5 G0 Patch Exact Experimental Qualification Adapter and Trust Root.

ISOLATED CANDIDATE under results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/.
NOT deployed to live scripts/hpc/ pending independent review.

Narrowly pins exclusively the small G0 native patch (PK_EXP5_PATCH_EQ_Q1_DC
and PK_EXP5_PATCH_EQ_Q1) using isolated EXP_V5 (457CBAA0..., anchor 71DCF4AD...)
and preserves FROZEN_UEL CE8D5EDC, B45K_V6, and RC03_V4_R3 completely untouched.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

G0_ADAPTER = "mode1-exp-v5-g0-patch-v1"
G0_TECHNICAL_STAGE = "G0_EXP5_PATCH_EQ_Q1_QUALIFICATION"
G0_CAMPAIGN = "CROSSBENCH_EXP_V5_G0"

G0_DC_CONTRACT_ID = "EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1"
G0_SOLVE_CONTRACT_ID = "EXP_V5_G0_PATCH_SOLVE_EXACT_BINDING_V1"

EXP_V5_FILENAME = "f42_mixed_uel_committed_obstacle_exp_v5.for"
EXP_V5_UEL_SHA = "457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D"
EXP_V5_ANCHOR_SHA = "71DCF4ADAD5A6AC3741A7A3845F27B050FBC5D6F3AEDA7164C314E3F76B6B96B"
FROZEN_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
EXP_V4_SHA = "69C6F15BE9C9D6DD13BC79AD3C0C8A90BBFC74660897EFE4863EDD8E8C1655B4"

G0_DECK_SHA = "E9FE59F0D4C61C242B03770A3F8CD21675A7FA9C7AC0EC35F8C7AA033EF3A3EA"
G0_NPHYS = 10
G0_NNODE = 18
G0_SCHEMA = "A6CBSTATE_v3"
G0_MARKER_BYTES = 4

G0_CONTRACT_FILES = (
    "cb_exec_mode_v3.txt",
    "cb_exec_mode_v3.sha256",
    "cb_attempt_auth_v1.txt",
    "cb_attempt_auth_v1.sha256",
    "cb_obstacle_v1.txt",
    "cb_obstacle_v1.sha256",
)

G0_PROFILES = {
    G0_DC_CONTRACT_ID: {
        "contract_id": G0_DC_CONTRACT_ID,
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_EXP5_PATCH_EQ_Q1_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "G0_EXP5_HANGING_PATCH_Q1_DC",
        "attempt_id": "G0-EXP5-PATCH-DC-0001",
        "auth_id": "G0-EXP5-PATCH-DC-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5-PATCH-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc",
        "pbs": "submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs",
    },
    G0_SOLVE_CONTRACT_ID: {
        "contract_id": G0_SOLVE_CONTRACT_ID,
        "stage": 2,
        "stage_kind": "PATCH_SOLVE",
        "job": "PK_EXP5_PATCH_EQ_Q1",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "G0_EXP5_HANGING_PATCH_Q1_SOLVE",
        "attempt_id": "G0-EXP5-PATCH-SOLVE-0001",
        "auth_id": "G0-EXP5-PATCH-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1G0-EXP5-PATCH-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve",
        "pbs": "submit_PK_EXP5_PATCH_EQ_Q1.pbs",
        "predecessor_job": "PK_EXP5_PATCH_EQ_Q1_DC",
    },
}


def _req(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def resolve_g0_profile(batch: dict) -> dict:
    cid = str(batch.get("g0_qualification_contract") or "")
    _req(cid in G0_PROFILES, f"Unknown or missing EXP_V5 G0 contract: {cid!r}")
    return dict(G0_PROFILES[cid])


def validate_g0_manifest(batch: dict, files: dict, job: dict, manifest_path: Path) -> dict:
    prof = resolve_g0_profile(batch)
    _req(batch.get("adapter") == G0_ADAPTER, "EXP_V5 G0 adapter required")
    _req(batch.get("technical_stage") == G0_TECHNICAL_STAGE, "EXP_V5 G0 technical_stage mismatch")
    _req(batch.get("campaign_id") == G0_CAMPAIGN, "EXP_V5 G0 campaign_id mismatch")
    _req(batch.get("operation_id") == prof["operation"], "EXP_V5 G0 operation_id mismatch")
    _req(batch.get("stage") == prof["stage"] and batch.get("stage_kind") == prof["stage_kind"],
         "EXP_V5 G0 stage mismatch")
    _req(batch.get("stage_job_name") == prof["job"], "EXP_V5 G0 stage_job_name mismatch")
    _req(batch.get("remote_run_dir") == prof["run_dir"], "EXP_V5 G0 remote_run_dir mismatch")
    _req(batch.get("max_submissions") == 1 and batch.get("automatic_retry") is False,
         "EXP_V5 G0 requires one-shot execution with automatic_retry=false")
    _req(str(batch.get("uel_sha256") or "").upper() == EXP_V5_UEL_SHA,
         "EXP_V5 G0 uel_sha256 mismatch")
    _req(str(batch.get("uel_content_anchor_sha256") or "").upper() == EXP_V5_ANCHOR_SHA,
         "EXP_V5 G0 uel_content_anchor_sha256 mismatch")
    _req(str(batch.get("launched_deck_sha256") or "").upper() == G0_DECK_SHA,
         "EXP_V5 G0 deck sha256 mismatch")
    _req(int(batch.get("nphys", -1)) == G0_NPHYS and int(batch.get("nnode", -1)) == G0_NNODE,
         "EXP_V5 G0 nphys/nnode mismatch")
    _req(batch.get("schema") == G0_SCHEMA and int(batch.get("marker_bytes", -1)) == G0_MARKER_BYTES,
         "EXP_V5 G0 ABI mismatch")
    _req(batch.get("attempt_id") == prof["attempt_id"]
         and batch.get("auth_id") == prof["auth_id"]
         and batch.get("reservation_id") == prof["reservation_id"],
         "EXP_V5 G0 attempt/auth/reservation binding mismatch")

    _req(job.get("id") == prof["job"] and job.get("job_kind") == prof["job_kind"]
         and job.get("execution_mode") == prof["execution_mode"]
         and job.get("pbs") == prof["pbs"],
         "EXP_V5 G0 job definition mismatch")
    _req(job.get("cpus") == 1 and job.get("memory_gb") == 16 and job.get("walltime_hours") == 1
         and job.get("execution") == "single-rank serial"
         and job.get("queue") == "entry_imfdfkmq"
         and job.get("mpi", False) is False and job.get("smp", False) is False,
         "EXP_V5 G0 resource limits violated")
    _req(job.get("user_subroutine") == EXP_V5_FILENAME
         and str(files.get(EXP_V5_FILENAME, "")).upper() == EXP_V5_UEL_SHA,
         "EXP_V5 G0 staged UEL must be exact EXP_V5 457CBAA0")
    _req(str(files.get(job["input"], "")).upper() == G0_DECK_SHA,
         "EXP_V5 G0 staged input deck sha mismatch")
    _req("job_notifications.sh" in files and "n2_execution_guard.py" in files,
         "EXP_V5 G0 notification and watchdog scripts required")

    mdir = manifest_path.parent
    for cf in G0_CONTRACT_FILES:
        _req(cf in files, f"Missing G0 contract file in manifest.files: {cf}")
        _req((mdir / cf).is_file(), f"Missing G0 contract file on disk: {cf}")
    for stem in ("cb_exec_mode_v3", "cb_attempt_auth_v1", "cb_obstacle_v1"):
        _req(_sha256_upper(mdir / f"{stem}.txt") == (mdir / f"{stem}.sha256").read_text(encoding="ascii").strip().upper(),
             f"G0 sidecar digest mismatch for {stem}")

    exec_txt = (mdir / "cb_exec_mode_v3.txt").read_text(encoding="ascii")
    auth_txt = (mdir / "cb_attempt_auth_v1.txt").read_text(encoding="ascii")
    _req(f"\njob={prof['job']}\n" in exec_txt, f"cb_exec_mode_v3 job does not match {prof['job']}")
    _req(f"\nattempt={prof['attempt_id']}\n" in exec_txt, "cb_exec_mode_v3 attempt mismatch")
    _req(f"\noperation={prof['operation']}\n" in exec_txt, "cb_exec_mode_v3 operation mismatch")
    _req(f"\nuel_sha256={EXP_V5_UEL_SHA}\n" in exec_txt, "cb_exec_mode_v3 UEL sha mismatch")
    _req(f"\nauth_id={prof['auth_id']}\n" in auth_txt and f"\njob={prof['job']}\n" in auth_txt,
         "cb_attempt_auth_v1 job/auth mismatch")

    pbs_txt = (mdir / prof["pbs"]).read_text(encoding="utf-8")
    _req(f'--reservation-id "{prof["reservation_id"]}"' in pbs_txt,
         "PBS script missing exact G0 stage reservation id")
    _req(f'job={prof["job"]}' in pbs_txt, "PBS script Abaqus job= disagrees with profile")
    return prof


def validate_g0_preflight(batch: dict, proof: dict, dc_entry: dict, files: dict, job: dict) -> None:
    prof = resolve_g0_profile(batch)
    if prof["stage"] == 1:
        _req(dc_entry.get("status") in ("BOOTSTRAP_READY", "PASS")
             and dc_entry.get("input_sha256") == files[job["input"]],
             "EXP_V5 G0 Stage-1 datacheck input mismatch")
    else:
        _req(dc_entry.get("status") == "PASS"
             and dc_entry.get("input_sha256") == files[job["input"]],
             "EXP_V5 G0 Stage-2 SOLVE requires completed Stage-1 DATACHECK proof (PASS)")


def assert_g0_dependency_ready(batch: dict, data: dict) -> None:
    prof = resolve_g0_profile(batch)
    res_map = data.setdefault("g0_exp5_reservations", {})
    _req(prof["reservation_id"] not in res_map,
         f"Duplicate G0 reservation prohibited: {prof['reservation_id']}")
    if prof["stage"] == 2:
        pred_job = prof["predecessor_job"]
        dc_rec = (data.get("g0_exp5_stage1_dc") or {}).get(pred_job)
        _req(isinstance(dc_rec, dict) and dc_rec.get("exit_status") == 0
             and dc_rec.get("datacheck_complete") is True,
             f"G0 Stage-2 SOLVE blocked until Stage-1 {pred_job} completes Exit 0 datacheck")


def record_g0_reservation(data: dict, batch: dict, manifest_key: str, res_id: str) -> None:
    prof = resolve_g0_profile(batch)
    data.setdefault("g0_exp5_reservations", {})[prof["reservation_id"]] = {
        "manifest_sha256": manifest_key,
        "controller_res_id": res_id,
        "job": prof["job"],
        "stage": prof["stage"],
    }
