#!/usr/bin/env python
"""EXP_V5 G0 Patch Exact Experimental Qualification Adapter and Trust Root.

ISOLATED CANDIDATE under results/validation/cross_benchmark_resolution_v2/controller_g0_exp5_candidate/.
NOT deployed to live scripts/hpc/ pending independent review.

Narrowly pins exclusively the small G0 native patch (PK_EXP5_PATCH_EQ_Q1_DC
and PK_EXP5_PATCH_EQ_Q1) using isolated EXP_V5 (457CBAA0..., anchor 71DCF4AD...),
authenticates exact Stage-1 -> Stage-2 terminal receipts and DAT digests, and
preserves FROZEN_UEL CE8D5EDC, B45K_V6, and RC03_V4_R3 completely untouched.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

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
G0_MESH_SHA = "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09"
G0_DLB_DIGEST = "D0BA01339D6B8AED"
G0_CONN_DIGEST = "AD3E4D5B94200FEB"
G0_NOTIF_SHA = "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11"
G0_WATCHDOG_SHA = "E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21"
G0_OBST_TXT_SHA = "CE6AEDEB653CC449E04145419CAC09633090C31C780249DC3BBF679A9E5635C5"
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
        "manifest_sha256": "1FC8D3892774BD9CE36B06C2802E1172CB88F9668B842C17B3F34184D18C8C5A",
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
        "pbs_sha256": "2D64B332B8026E604EC51901524C14BF39EB42E8D773570D4014782B95BD5605",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs"',
        "cb_exec_mode_sha256": "2174F02F3B7530E5B39B0892D5AE8F8CBC6B06395B75B0B6A7F863F936FC7F0A",
        "cb_attempt_auth_sha256": "02E9ACE89581D55FA7C36D8E7A59F9026928FE490B11DB0557668E105AAB6857",
        "abaqus_mode_flag": "datacheck",
    },
    G0_SOLVE_CONTRACT_ID: {
        "contract_id": G0_SOLVE_CONTRACT_ID,
        "manifest_sha256": "AB90BFFDBF85700067DBBA3495F45EA11B467D50085358A24BA68E708756AE0C",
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
        "pbs_sha256": "8AFFA70004D705F335EF53DF56B1051BCF522D3DE61934CACAA71EE15D3520EE",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve/submit_PK_EXP5_PATCH_EQ_Q1.pbs"',
        "cb_exec_mode_sha256": "70637F1BB0EEF3CA17FD59FBCA6637C37CBB942014DDEB33ED6CF97FD10A8FDC",
        "cb_attempt_auth_sha256": "B9991ABE10AA19CC39BF3114C31AFC4B3D3AAB94034DCD69CECFD2FF245B2F0D",
        "predecessor_job": "PK_EXP5_PATCH_EQ_Q1_DC",
        "abaqus_mode_flag": "interactive",
    },
}

_HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


def _req(cond: bool, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _is_hex64(val: object) -> bool:
    return isinstance(val, str) and bool(_HEX64.match(val))


def canonical_stage1_receipt_digest(rec: dict) -> str:
    core = {
        "contract_id": rec.get("contract_id"),
        "manifest_sha256": str(rec.get("manifest_sha256") or "").upper(),
        "reservation_id": rec.get("reservation_id"),
        "pbs_job_id": rec.get("pbs_job_id"),
        "job": rec.get("job"),
        "deck_sha256": str(rec.get("deck_sha256") or "").upper(),
        "uel_sha256": str(rec.get("uel_sha256") or "").upper(),
        "exit_status": rec.get("exit_status"),
        "datacheck_complete": rec.get("datacheck_complete"),
        "dat_path": rec.get("dat_path"),
        "dat_sha256": str(rec.get("dat_sha256") or "").upper(),
        "notification_verified": bool(rec.get("notification_verified")),
    }
    return hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()


def resolve_g0_profile(batch: dict) -> dict:
    cid = str(batch.get("g0_qualification_contract") or "")
    _req(cid in G0_PROFILES, f"Unknown or missing EXP_V5 G0 contract: {cid!r}")
    return dict(G0_PROFILES[cid])


def _validate_obstacle_contents(obst_txt: str) -> None:
    lines = [ln.strip() for ln in obst_txt.splitlines() if ln.strip()]
    _req(lines and lines[0] == "A6OBSTACLE v1", "cb_obstacle_v1 header mismatch")
    _req(f"uel_anchor={EXP_V5_ANCHOR_SHA}" in lines, "cb_obstacle_v1 uel_anchor mismatch")
    _req(f"nphys={G0_NPHYS}" in lines and f"nnode={G0_NNODE}" in lines, "cb_obstacle_v1 nphys/nnode mismatch")
    _req(f"mesh_sha256={G0_MESH_SHA}" in lines, "cb_obstacle_v1 mesh_sha256 mismatch")
    _req(f"d_lb_digest={G0_DLB_DIGEST}" in lines and f"conn_digest={G0_CONN_DIGEST}" in lines,
         "cb_obstacle_v1 d_lb/conn digest mismatch")
    try:
        i_lb0, i_lb1 = lines.index("BEGIND_LB"), lines.index("ENDOFD_LB")
        i_c0, i_c1 = lines.index("BEGINCONN"), lines.index("ENDOFCONN")
    except ValueError as exc:
        raise ValueError("cb_obstacle_v1 missing BEGIND_LB/BEGINCONN delimiters") from exc
    _req(i_lb1 - i_lb0 - 1 == G0_NNODE, f"cb_obstacle_v1 must declare {G0_NNODE} D_LB nodes")
    _req(i_c1 - i_c0 - 1 == G0_NPHYS, f"cb_obstacle_v1 must declare {G0_NPHYS} CONN elements")


def validate_g0_manifest(batch: dict, files: dict, job: dict, manifest_path: Path) -> dict:
    prof = resolve_g0_profile(batch)
    _req(_sha256_upper(manifest_path) == prof["manifest_sha256"],
         f"EXP_V5 G0 manifest SHA-256 not pinned ({prof['contract_id']})")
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
    _req(str(batch.get("uel_sha256") or "").upper() == EXP_V5_UEL_SHA, "EXP_V5 G0 uel_sha256 mismatch")
    _req(str(batch.get("uel_content_anchor_sha256") or "").upper() == EXP_V5_ANCHOR_SHA,
         "EXP_V5 G0 uel_content_anchor_sha256 mismatch")
    _req(str(batch.get("launched_deck_sha256") or "").upper() == G0_DECK_SHA, "EXP_V5 G0 deck sha256 mismatch")
    _req(str(batch.get("canonical_mesh_sha256") or "").upper() == G0_MESH_SHA, "EXP_V5 G0 mesh sha256 mismatch")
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
    _req(job.get("command") == prof["command"], "EXP_V5 G0 exact qsub command mismatch")
    _req(job.get("cpus") == 1 and job.get("memory_gb") == 16 and job.get("walltime_hours") == 1
         and job.get("execution") == "single-rank serial"
         and job.get("queue") == "entry_imfdfkmq"
         and job.get("mpi", False) is False and job.get("smp", False) is False,
         "EXP_V5 G0 resource limits violated")
    _req(job.get("user_subroutine") == EXP_V5_FILENAME
         and str(files.get(EXP_V5_FILENAME, "")).upper() == EXP_V5_UEL_SHA,
         "EXP_V5 G0 staged UEL must be exact EXP_V5 457CBAA0")
    _req(str(files.get(job["input"], "")).upper() == G0_DECK_SHA, "EXP_V5 G0 staged input deck sha mismatch")
    _req(str(files.get("job_notifications.sh", "")).upper() == G0_NOTIF_SHA,
         "EXP_V5 G0 job_notifications.sh sha mismatch")
    _req(str(files.get("n2_execution_guard.py", "")).upper() == G0_WATCHDOG_SHA,
         "EXP_V5 G0 n2_execution_guard.py sha mismatch")
    _req(str(files.get(prof["pbs"], "")).upper() == prof["pbs_sha256"],
         "EXP_V5 G0 pinned PBS sha mismatch")

    mdir = manifest_path.parent
    for cf in G0_CONTRACT_FILES:
        _req(cf in files, f"Missing G0 contract file in manifest.files: {cf}")
        _req((mdir / cf).is_file(), f"Missing G0 contract file on disk: {cf}")
    _req(_sha256_upper(mdir / "cb_exec_mode_v3.txt") == prof["cb_exec_mode_sha256"],
         "G0 pinned cb_exec_mode_v3.txt hash mismatch")
    _req(_sha256_upper(mdir / "cb_attempt_auth_v1.txt") == prof["cb_attempt_auth_sha256"],
         "G0 pinned cb_attempt_auth_v1.txt hash mismatch")
    _req(_sha256_upper(mdir / "cb_obstacle_v1.txt") == G0_OBST_TXT_SHA,
         "G0 pinned cb_obstacle_v1.txt hash mismatch")
    for stem in ("cb_exec_mode_v3", "cb_attempt_auth_v1", "cb_obstacle_v1"):
        _req(_sha256_upper(mdir / f"{stem}.txt") == (mdir / f"{stem}.sha256").read_text(encoding="ascii").strip().upper(),
             f"G0 sidecar digest mismatch for {stem}")

    _validate_obstacle_contents((mdir / "cb_obstacle_v1.txt").read_text(encoding="ascii"))
    exec_txt = (mdir / "cb_exec_mode_v3.txt").read_text(encoding="ascii")
    auth_txt = (mdir / "cb_attempt_auth_v1.txt").read_text(encoding="ascii")
    _req(f"\njob={prof['job']}\n" in exec_txt, f"cb_exec_mode_v3 job does not match {prof['job']}")
    _req(f"\nattempt={prof['attempt_id']}\n" in exec_txt, "cb_exec_mode_v3 attempt mismatch")
    _req(f"\noperation={prof['operation']}\n" in exec_txt, "cb_exec_mode_v3 operation mismatch")
    _req(f"\nuel_sha256={EXP_V5_UEL_SHA}\n" in exec_txt, "cb_exec_mode_v3 UEL sha mismatch")
    _req(f"\nauth_id={prof['auth_id']}\n" in auth_txt and f"\njob={prof['job']}\n" in auth_txt,
         "cb_attempt_auth_v1 job/auth mismatch")

    pbs_path = mdir / prof["pbs"]
    _req(_sha256_upper(pbs_path) == prof["pbs_sha256"], "PBS raw bytes do not match pinned SHA-256")
    pbs_txt = pbs_path.read_text(encoding="utf-8")
    for req_line in (
        "#PBS -l select=1:ncpus=1:mem=16gb",
        "#PBS -l walltime=01:00:00",
        "#PBS -q entry_imfdfkmq",
        "#PBS -r n",
        f'--reservation-id "{prof["reservation_id"]}"',
        f'abaqus job={prof["job"]} input="PK_EXP5_PATCH_EQ_Q1.inp" user="{EXP_V5_FILENAME}" cpus=1 memory="16 gb"',
    ):
        _req(req_line in pbs_txt, f"PBS missing required pinned directive/command: {req_line}")
    return prof


def validate_g0_preflight(batch: dict, proof: dict, dc_entry: dict, files: dict, job: dict) -> None:
    prof = resolve_g0_profile(batch)
    if prof["stage"] == 1:
        _req(dc_entry.get("status") in ("BOOTSTRAP_READY", "PASS")
             and str(dc_entry.get("input_sha256") or "").lower() == str(files[job["input"]]).lower(),
             "EXP_V5 G0 Stage-1 datacheck input mismatch")
    else:
        _req(dc_entry.get("status") == "PASS"
             and str(dc_entry.get("input_sha256") or "").lower() == str(files[job["input"]]).lower()
             and _is_hex64(dc_entry.get("dat_sha256"))
             and _is_hex64(dc_entry.get("receipt_sha256")),
             "EXP_V5 G0 Stage-2 SOLVE requires completed authenticated Stage-1 DAT and terminal receipt digests")


def record_g0_stage1_terminal_outcome(
    data: dict,
    manifest_path: Path,
    pbs_job_id: str,
    exit_status: int,
    dat_path: Path,
    notification_evidence_path: Path | None = None,
    receipt_out_path: Path | None = None,
) -> dict:
    """Authenticate and record genuine Stage-1 PK_EXP5_PATCH_EQ_Q1_DC terminal outcome in controller ledger."""
    dc_prof = G0_PROFILES[G0_DC_CONTRACT_ID]
    mpath = Path(manifest_path).resolve()
    _req(mpath.is_file(), f"Missing G0 Stage-1 manifest: {mpath}")
    man_sha = _sha256_upper(mpath)
    _req(man_sha == dc_prof["manifest_sha256"], "Executed Stage-1 manifest hash mismatch")

    res_entry = (data.get("g0_exp5_reservations") or {}).get(dc_prof["reservation_id"])
    _req(isinstance(res_entry, dict) and str(res_entry.get("manifest_sha256") or "").upper() == man_sha,
         f"No matching controller reservation {dc_prof['reservation_id']} for Stage-1 terminal event")
    _req(isinstance(pbs_job_id, str) and bool(re.fullmatch(r"\d+\.mmaster02", pbs_job_id)),
         f"Invalid Stage-1 PBS job ID: {pbs_job_id!r}")
    _req(isinstance(exit_status, int) and not isinstance(exit_status, bool) and exit_status == 0,
         f"Stage-1 did not exit 0: {exit_status!r}")

    dpath = Path(dat_path).resolve()
    _req(dpath.is_file(), f"Missing Stage-1 DAT file: {dpath}")
    dat_bytes = dpath.read_bytes()
    dat_txt = dat_bytes.decode("utf-8", errors="replace")
    _req("ANALYSIS DATACHECK COMPLETE" in dat_txt and "***ERROR" not in dat_txt,
         "Stage-1 DAT missing ANALYSIS DATACHECK COMPLETE or contains ***ERROR")
    dat_sha = hashlib.sha256(dat_bytes).hexdigest().upper()

    notif_verified = False
    notif_sha = None
    if notification_evidence_path is not None:
        np_path = Path(notification_evidence_path).resolve()
        _req(np_path.is_file(), f"Missing notification evidence path: {np_path}")
        notif_sha = _sha256_upper(np_path)
        notif_verified = True

    rec = {
        "schema": "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V1",
        "contract_id": G0_DC_CONTRACT_ID,
        "manifest_sha256": man_sha,
        "reservation_id": dc_prof["reservation_id"],
        "controller_res_id": res_entry.get("controller_res_id"),
        "pbs_job_id": pbs_job_id,
        "job": dc_prof["job"],
        "deck_sha256": G0_DECK_SHA,
        "uel_sha256": EXP_V5_UEL_SHA,
        "exit_status": 0,
        "datacheck_complete": True,
        "dat_path": str(dpath),
        "dat_sha256": dat_sha,
        "notification_verified": notif_verified,
        "notification_evidence_sha256": notif_sha,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    rec["receipt_sha256"] = canonical_stage1_receipt_digest(rec)

    if receipt_out_path is not None:
        rp = Path(receipt_out_path).resolve()
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        rec["receipt_path"] = str(rp)

    data.setdefault("g0_exp5_stage1_dc", {})[dc_prof["job"]] = rec
    return rec


def assert_g0_dependency_ready(batch: dict, data: dict, proof: dict | None = None) -> None:
    prof = resolve_g0_profile(batch)
    res_map = data.setdefault("g0_exp5_reservations", {})
    _req(prof["reservation_id"] not in res_map,
         f"Duplicate G0 reservation prohibited: {prof['reservation_id']}")
    if prof["stage"] == 2:
        pred_job = prof["predecessor_job"]
        dc_prof = G0_PROFILES[G0_DC_CONTRACT_ID]
        dc_rec = (data.get("g0_exp5_stage1_dc") or {}).get(pred_job)
        _req(isinstance(dc_rec, dict), f"Missing Stage-1 terminal receipt record for {pred_job}")
        _req(str(dc_rec.get("manifest_sha256") or "").upper() == dc_prof["manifest_sha256"],
             "Stage-1 receipt executed manifest hash mismatch")
        _req(dc_rec.get("reservation_id") == dc_prof["reservation_id"],
             "Stage-1 receipt reservation_id mismatch")
        _req(str(dc_rec.get("deck_sha256") or "").upper() == G0_DECK_SHA
             and str(dc_rec.get("uel_sha256") or "").upper() == EXP_V5_UEL_SHA,
             "Stage-1 receipt deck/UEL hash mismatch")
        _req(isinstance(dc_rec.get("pbs_job_id"), str) and bool(re.fullmatch(r"\d+\.mmaster02", dc_rec["pbs_job_id"])),
             "Stage-1 receipt missing valid PBS job id")
        _req(dc_rec.get("exit_status") == 0 and dc_rec.get("datacheck_complete") is True,
             f"G0 Stage-2 SOLVE blocked until Stage-1 {pred_job} completes Exit 0 datacheck")
        _req(_is_hex64(dc_rec.get("dat_sha256")) and _is_hex64(dc_rec.get("receipt_sha256")),
             "Stage-1 receipt missing dat_sha256 or receipt_sha256")
        _req(str(dc_rec.get("receipt_sha256")).upper() == canonical_stage1_receipt_digest(dc_rec),
             "Stage-1 terminal receipt failed canonical digest integrity check (forged/tampered)")
        if proof is not None:
            dc_pf = (proof.get("datachecks") or {}).get(prof["job"], {})
            _req(str(dc_pf.get("dat_sha256") or "").upper() == str(dc_rec["dat_sha256"]).upper(),
                 "Stage-2 preflight dat_sha256 disagrees with authenticated Stage-1 terminal receipt")
            _req(str(dc_pf.get("receipt_sha256") or "").upper() == str(dc_rec["receipt_sha256"]).upper(),
                 "Stage-2 preflight receipt_sha256 disagrees with authenticated Stage-1 terminal receipt")


def record_g0_reservation(data: dict, batch: dict, manifest_key: str, res_id: str) -> None:
    prof = resolve_g0_profile(batch)
    data.setdefault("g0_exp5_reservations", {})[prof["reservation_id"]] = {
        "manifest_sha256": manifest_key,
        "controller_res_id": res_id,
        "job": prof["job"],
        "stage": prof["stage"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-ps-routing", action="store_true")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    if args.verify_ps_routing:
        mpath = Path(args.manifest).resolve()
        batch = json.loads(mpath.read_text(encoding="utf-8"))
        files = batch.get("files") or {}
        jobs = [j for j in batch.get("jobs", []) if j.get("id") == args.job]
        _req(len(jobs) == 1, "Job missing/ambiguous in G0 manifest")
        prof = validate_g0_manifest(batch, files, jobs[0], mpath)
        lpath = Path(args.root) / "project_coordination" / "MODE1_EXECUTION_LEDGER.json"
        _req(lpath.is_file(), "MODE1_EXECUTION_LEDGER.json missing for G0 PS routing")
        data = json.loads(lpath.read_text(encoding="utf-8"))
        # Verify reservation WAS created for current manifest & if stage 2 verify authenticated Stage-1 receipt
        res_map = data.get("g0_exp5_reservations") or {}
        rrec = res_map.get(prof["reservation_id"])
        _req(isinstance(rrec, dict) and str(rrec.get("manifest_sha256") or "").upper() == prof["manifest_sha256"],
             f"G0 reservation {prof['reservation_id']} not active in ledger")
        if prof["stage"] == 2:
            shadow = dict(data)
            shadow["g0_exp5_reservations"] = {}
            assert_g0_dependency_ready(batch, shadow)
        print(json.dumps({"ok": True, "stage": prof["stage"], "job": prof["job"], "reservation_id": prof["reservation_id"]}))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
