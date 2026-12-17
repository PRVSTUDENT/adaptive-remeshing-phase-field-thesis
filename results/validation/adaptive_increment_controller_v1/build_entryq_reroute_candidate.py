#!/usr/bin/env python3
"""Build isolated entryq->shortq reroute packages and 7-file controller candidate (0 live edits)."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import shutil
import sys
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_entryq_reroute_candidate"

LIVE_INVOKE = REPO_ROOT / "scripts/hpc/Invoke-Mode1Execution.ps1"
LIVE_SUBMIT = REPO_ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"
LIVE_NOTIFY = REPO_ROOT / "scripts/hpc/notify_mode1_submitted.sh"
LIVE_GATE = REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"
LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

EXP_V5_R1_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_UEL_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"

REUSED_P0_V3_DC_CONTRACT = "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1"
REUSED_P0_V3_DC_RES = "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001"
REUSED_P0_V3_DC_JOB = "PK_C1_C00_EXP5R1_DONOR_V3_DC"
REUSED_P0_V3_DC_RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc"
REUSED_P0_V3_DC_MAN_SHA = "2DFF8484DA9BBB05F16E22DA2EBDB6AF08AE39B4EC0B9FAC1E55A98727E51585"
REUSED_P0_V3_DC_ATT_PREFIX = "pk_c1_c00_exp5r1_donor_v3_dc_"
REUSED_P0_V3_DC_HEADING = "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3"

PRED_G0_RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/attempts/pk_exp5r1_patch_eq_q1_1429277.mmaster02"
PRED_G0_JOB = "PK_EXP5R1_PATCH_EQ_Q1"
PRED_G0_RES = "RES-M1G0-EXP5R1-PATCH-SOLVE-0001"
PRED_G0_SNAP_SHA = "441EE2AFF6BBBE2E70D97AB6FE61EA7C042CDFD5DDD5BF11298D90B433AFE26E"
PRED_G0_RCPT_SHA = "8FFB44CDCB7173156E37EEA65C1C298EDE6A75A9931EB719FD08EC313B3B912D"
PRED_G0_HASHES = [
    ("PK_EXP5R1_PATCH_EQ_Q1.mdl", "d9aecf8e262782a71b2d9203c9aa4f7051d9c94a32f3df409a61dda17de0233d"),
    ("PK_EXP5R1_PATCH_EQ_Q1.odb", "95c1dd2772280015e25f8d0596b263bd6b9fa87ce0fa9d43785715810fcca3b0"),
    ("PK_EXP5R1_PATCH_EQ_Q1.prt", "2de26ed86a75e64abc5cccc70b6839ad4bad9d765e0a66e210c93a2bd14bc1a1"),
    ("PK_EXP5R1_PATCH_EQ_Q1.res", "89777fb32fe652ac74cae09f703dbdb295de5e273234a7ed41cef0eddce51975"),
    ("PK_EXP5R1_PATCH_EQ_Q1.stt", "e060368be13a480934cd5e8b289c9a1a95bf1b16a37a16d82bcf2c961766f167"),
    ("cb_committed_state_v3.bin", "441ee2aff6bbbe2e70d97ab6fe61ea7c042cdfd5ddd5bf11298d90b433afe26e"),
    ("cb_hold_receipt_v3.manifest", "8ffb44cdcb7173156e37eea65c1c298ede6a75a9931eb719fd08ec313b3b912d"),
]


ACTIVE_ENTRYQ_PACKAGES: List[Dict[str, Any]] = [
    {
        "lane": "Lane A (donor V4 SOLVE, reuses 1429325 Stage-1 DC)",
        "replaces_stalled_pbs": "1429337.mmaster02",
        "src_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v4/solve",
        "src_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json",
        "dst_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v4_entryq/solve",
        "dst_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V4_EQ_MANIFEST.json",
        "contract_id": "EXP_V5_R1_P0_C1_C00_V4_ENTRYQ_SOLVE_EXACT_BINDING_V1",
        "trust_const": "P0_C1_R1_V4_ENTRYQ_SOLVE_CONTRACT_ID",
        "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V4_EQ",
        "operation_id": "P0_C1_C00_EXP5R1_DONOR_V4_EQ_SOLVE",
        "job_id": "PK_C1_C00_EXP5R1_DONOR_V4_EQ",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V4_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_entryq_solve",
        "attempt_id": "P0-C1-C00-EXP5R1-V4-EQ-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V4-EQ-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-EQ-SOLVE-0001",
        "attempt_prefix": "pk_c1_c00_exp5r1_donor_v4_eq_",
        "walltime_hours": 2,
        "mode": "FRESH",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job_kind": "SOLVE",
        "datacheck": "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat",
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "reuses_stage1": True,
        "ssh_guard_var": "$isP0C1V4EqSolveUpload",
    },
    {
        "lane": "Lane B Stage-1 Restart DC",
        "replaces_stalled_pbs": "1429358.mmaster02",
        "src_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1/dc",
        "src_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
        "dst_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1_entryq/dc",
        "dst_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC_MANIFEST.json",
        "contract_id": "PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_DC_EXACT_BINDING_V1",
        "trust_const": "LANE_B_G0_RESTART_ENTRYQ_DC_CONTRACT_ID",
        "batch_name": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC",
        "operation_id": "NB_RESTART_QUAL_G0_EXP5R1_V1_EQ_DC",
        "job_id": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC",
        "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_dc",
        "attempt_id": "pk_exp5r1_patch_restart_v1_eq_dc-0001",
        "auth_id": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC-AUTH-0001",
        "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V1_EQ_DC-0001",
        "attempt_prefix": "pk_exp5r1_patch_restart_v1_eq_dc_",
        "walltime_hours": 1,
        "mode": "RESTART",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job_kind": "DATACHECK",
        "datacheck": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC.dat",
        "deck_filename": "PK_EXP5R1_PATCH_RESTART_V1.inp",
        "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V1 from STEP=1, INC=1",
        "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
        "d_lb_digest": "D0BA01339D6B8AED",
        "conn_digest": "AD3E4D5B94200FEB",
        "nphys": 10,
        "nnode": 18,
        "oldjob": "PK_EXP5R1_PATCH_EQ_Q1",
        "ssh_guard_var": "$isLaneBRestartV1EqDcUpload",
    },
    {
        "lane": "Lane B Stage-1 Case 2 Donor DC",
        "replaces_stalled_pbs": "1429359.mmaster02",
        "src_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor/dc",
        "src_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST.json",
        "dst_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_entryq/dc",
        "dst_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_EQ_DC_MANIFEST.json",
        "contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
        "trust_const": "LANE_B_P1_CASE2_ENTRYQ_DC_CONTRACT_ID",
        "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_EQ_DC",
        "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_EQ_DC",
        "job_id": "PK_C2_C00_EXP5R1_DONOR_EQ_DC",
        "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_EQ_DC.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc",
        "attempt_id": "pk_c2_c00_exp5r1_donor_eq_dc-0001",
        "auth_id": "PK_C2_C00_EXP5R1_DONOR_EQ_DC-AUTH-0001",
        "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ_DC-0001",
        "attempt_prefix": "pk_c2_c00_exp5r1_donor_eq_dc_",
        "walltime_hours": 1,
        "mode": "FRESH",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job_kind": "DATACHECK",
        "datacheck": "PK_C2_C00_EXP5R1_DONOR_EQ_DC.dat",
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "d_lb_digest": "D6FD6D2EFB65F3D1",
        "conn_digest": "28FF100BA7A75518",
        "nphys": 2906,
        "nnode": 3010,
        "ssh_guard_var": "$isLaneBC2EqDcUpload",
    },
    {
        "lane": "Lane B Stage-1 Case 4 Seven-Hole Donor DC",
        "replaces_stalled_pbs": "1429361.mmaster02",
        "src_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole/dc",
        "src_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST.json",
        "dst_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_entryq/dc",
        "dst_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC_MANIFEST.json",
        "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
        "trust_const": "LANE_B_P2_CASE4_7HOLE_ENTRYQ_DC_CONTRACT_ID",
        "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC",
        "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_EQ_DC",
        "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC",
        "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc",
        "attempt_id": "pk_c4_exp5r1_sevenhole_donor_eq_dc-0001",
        "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-AUTH-0001",
        "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-0001",
        "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_",
        "walltime_hours": 1,
        "mode": "FRESH",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job_kind": "DATACHECK",
        "datacheck": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC.dat",
        "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "d_lb_digest": "FFFFFFBC7BFFFFFF",
        "conn_digest": "2045CD942DCF9FB5",
        "nphys": 2566,
        "nnode": 2688,
        "ssh_guard_var": "$isLaneBC4EqDcUpload",
    },
]

OFFLINE_STAGE2_SOLVE_PACKAGES: List[Dict[str, Any]] = [
    {
        "lane": "Offline Stage-2 Restart SOLVE (deferred until _EQ_DC pass + bridge APPROVE)",
        "src_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1/solve",
        "src_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_MANIFEST.json",
        "dst_dir": PKG_BASE / "G0_exp5_r1_restart_parity_v1_entryq/solve",
        "dst_manifest": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_MANIFEST.json",
        "contract_id": "PK_EXP5R1_PATCH_RESTART_V1_ENTRYQ_EXACT_BINDING_V1",
        "batch_name": "M1_PK_EXP5R1_PATCH_RESTART_V1_EQ",
        "operation_id": "NB_RESTART_QUAL_G0_EXP5R1_V1_EQ_SOLVE",
        "job_id": "PK_EXP5R1_PATCH_RESTART_V1_EQ",
        "pbs": "submit_PK_EXP5R1_PATCH_RESTART_V1_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_solve",
        "attempt_id": "pk_exp5r1_patch_restart_v1_eq-0001",
        "auth_id": "PK_EXP5R1_PATCH_RESTART_V1_EQ-AUTH-0001",
        "reservation_id": "RES-PK_EXP5R1_PATCH_RESTART_V1_EQ-0001",
        "attempt_prefix": "pk_exp5r1_patch_restart_v1_eq_",
        "walltime_hours": 1,
        "mode": "RESTART",
        "stage": 2,
        "stage_kind": "PATCH_SOLVE",
        "job_kind": "SOLVE",
        "datacheck": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC.dat",
        "deck_filename": "PK_EXP5R1_PATCH_RESTART_V1.inp",
        "mesh_sha256": "8209275C8D95D4AD1A07F2B7855C634521598823AA14E312480764BE45CD2D09",
        "nphys": 10,
        "nnode": 18,
        "oldjob": "PK_EXP5R1_PATCH_EQ_Q1",
    },
    {
        "lane": "Offline Stage-2 Case 2 Donor SOLVE (deferred until _EQ_DC pass + bridge APPROVE)",
        "src_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor/solve",
        "src_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_MANIFEST.json",
        "dst_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_entryq/solve",
        "dst_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_EQ_MANIFEST.json",
        "contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_EXACT_BINDING_V1",
        "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_EQ",
        "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_EQ_SOLVE",
        "job_id": "PK_C2_C00_EXP5R1_DONOR_EQ",
        "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_solve",
        "attempt_id": "pk_c2_c00_exp5r1_donor_eq-0001",
        "auth_id": "PK_C2_C00_EXP5R1_DONOR_EQ-AUTH-0001",
        "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ-0001",
        "attempt_prefix": "pk_c2_c00_exp5r1_donor_eq_",
        "walltime_hours": 4,
        "mode": "FRESH",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job_kind": "SOLVE",
        "datacheck": "PK_C2_C00_EXP5R1_DONOR_EQ_DC.dat",
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR.inp",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "nphys": 2906,
        "nnode": 3010,
    },
    {
        "lane": "Offline Stage-2 Case 4 Seven-Hole Donor SOLVE (deferred until _EQ_DC pass + bridge APPROVE)",
        "src_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole/solve",
        "src_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_MANIFEST.json",
        "dst_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_entryq/solve",
        "dst_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_MANIFEST.json",
        "contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_EXACT_BINDING_V1",
        "batch_name": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ",
        "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_EQ_SOLVE",
        "job_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ",
        "pbs": "submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ.pbs",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve",
        "attempt_id": "pk_c4_exp5r1_sevenhole_donor_eq-0001",
        "auth_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ-AUTH-0001",
        "reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ-0001",
        "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_",
        "walltime_hours": 4,
        "mode": "FRESH",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job_kind": "SOLVE",
        "datacheck": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC.dat",
        "deck_filename": "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "nphys": 2566,
        "nnode": 2688,
    },
]


def sha256_lower(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().lower()


def sha256_upper(path: Path) -> str:
    return sha256_lower(path).upper()


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def write_contract_pair(directory: Path, stem: str, text: str) -> tuple[str, str]:
    txt_p = directory / f"{stem}.txt"
    sha_p = directory / f"{stem}.sha256"
    write_lf(txt_p, text)
    h_up = sha256_upper(txt_p)
    write_lf(sha_p, h_up + "\n")
    return sha256_lower(txt_p), sha256_lower(sha_p)


def build_auth_txt(spec: Dict[str, Any], campaign_id: str) -> str:
    is_restart = spec["mode"] == "RESTART"
    lines = [
        "A6ATTEMPTAUTH v1",
        f"auth_id={spec['auth_id']}",
        f"attempt={spec['attempt_id']}",
        f"campaign={campaign_id}",
        f"operation={spec['operation_id']}",
        f"job={spec['job_id']}",
        f"pred={PRED_G0_JOB if is_restart else 'NONE'}",
        f"pred_reservation={PRED_G0_RES if is_restart else 'NONE'}",
        f"uel_sha256={EXP_V5_R1_UEL_SHA}",
        f"uel_anchor_sha256={EXP_V5_R1_ANCHOR_SHA}",
        f"deck_sha256={spec['deck_sha256'].upper()}",
        f"mesh_sha256={spec['mesh_sha256']}",
        f"hold_step={'1' if is_restart else '0'}",
        f"hold_inc={'1' if is_restart else '0'}",
        f"snapshot_sha256={PRED_G0_SNAP_SHA if is_restart else 'NONE'}",
        f"receipt_sha256={PRED_G0_RCPT_SHA if is_restart else 'NONE'}",
        "schema=A6CBSTATE_v3",
        f"mode={spec['mode']}",
        "ENDOFAUTH",
        "",
    ]
    return "\n".join(lines)


def build_exec_mode_txt(spec: Dict[str, Any], campaign_id: str, auth_sha_upper: str) -> str:
    is_restart = spec["mode"] == "RESTART"
    lines = [
        "A6EXECMODE v3",
        f"mode={spec['mode']}",
        f"job={spec['job_id']}",
        f"pred={PRED_G0_JOB if is_restart else 'NONE'}",
        f"nphys={spec['nphys']}",
        f"pred_dir={PRED_G0_RUN_DIR if is_restart else 'NONE'}",
        f"campaign={campaign_id}",
        f"operation={spec['operation_id']}",
        f"uel_sha256={EXP_V5_R1_UEL_SHA}",
        f"uel_anchor_sha256={EXP_V5_R1_ANCHOR_SHA}",
        f"deck_sha256={spec['deck_sha256'].upper()}",
        f"mesh_sha256={spec['mesh_sha256']}",
        f"pred_reservation={PRED_G0_RES if is_restart else 'NONE'}",
        f"hold_step={'1' if is_restart else '0'}",
        f"hold_inc={'1' if is_restart else '0'}",
        f"snapshot_sha256={PRED_G0_SNAP_SHA if is_restart else 'NONE'}",
        f"receipt_sha256={PRED_G0_RCPT_SHA if is_restart else 'NONE'}",
        "schema=A6CBSTATE_v3",
        "marker_bytes=4",
        f"attempt={spec['attempt_id']}",
        f"auth_sha256={auth_sha_upper}",
        "auth_digest_file=cb_attempt_auth_v1.sha256",
        "",
    ]
    return "\n".join(lines)


def build_pbs(spec: Dict[str, Any]) -> str:
    job = spec["job_id"]
    run = spec["run_dir"]
    wall_h = int(spec["walltime_hours"])
    wall_str = f"{wall_h:02d}:00:00"
    wall_s = wall_h * 3600 - 300
    is_dc = spec["job_kind"] == "DATACHECK"
    is_restart = spec["mode"] == "RESTART"
    inact_s = 1800 if is_dc else 7200
    deck = spec["deck_filename"]
    res_id = spec["reservation_id"]
    att_pfx = spec["attempt_prefix"]

    lines = [
        "#!/bin/bash",
        f"#PBS -N {job}",
        "#PBS -l select=1:ncpus=1:mem=16gb",
        f"#PBS -l walltime={wall_str}",
        "#PBS -q entryq",
        "#PBS -j oe",
        "#PBS -r n",
        f"#PBS -o {run}/{spec['pbs'].replace('.pbs', '.log')}",
        "#PBS -m abe",
        "#PBS -M pr21vyci@mailserver.tu-freiberg.de",
        "",
        "set -euo pipefail",
        f'RUN_DIR="{run}"',
        'mkdir -p "${RUN_DIR}/attempts"',
        'cd "${RUN_DIR}"',
        'if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi',
        f'export JOB_NAME="{job}"',
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"',
        'source "${RUN_DIR}/job_notifications.sh"',
        "notification_load_config",
        "notification_install_terminal_trap",
        "notify_start",
        "if ! type module >/dev/null 2>&1; then",
        "    source /etc/profile.d/lmod.sh 2>/dev/null || source /usr/share/Modules/init/bash 2>/dev/null || true",
        "fi",
        "module purge",
        "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
        "module load python/gcc/11.4.0/3.11.7",
        "command -v ifort",
        f'ATTEMPT_ID="{att_pfx}${{PBS_JOBID:-manual}}"',
        'ATTEMPT_DIR="${RUN_DIR}/attempts/${ATTEMPT_ID}"',
        'mkdir -p "${ATTEMPT_DIR}"',
        f'cp -p "${{RUN_DIR}}/{deck}" "${{ATTEMPT_DIR}}/{deck}"',
        f'cp -p "${{RUN_DIR}}/{EXP_V5_R1_UEL}" "${{ATTEMPT_DIR}}/{EXP_V5_R1_UEL}"',
        "for CF in cb_exec_mode_v3.txt cb_exec_mode_v3.sha256 cb_attempt_auth_v1.txt cb_attempt_auth_v1.sha256 cb_obstacle_v1.txt cb_obstacle_v1.sha256; do",
        '    cp -p "${RUN_DIR}/${CF}" "${ATTEMPT_DIR}/${CF}"',
        "done",
    ]
    if is_restart:
        lines.extend([
            f'PRED_DIR="{PRED_G0_RUN_DIR}"',
            f'PRED_JOB="{PRED_G0_JOB}"',
            'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]] && [[ ! -f "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING_PRELAUNCH" >&2; exit 89; fi'
            if is_dc else "# Stage-2 restart pre-check",
            "for EXT in res mdl stt prt odb abq pac sel; do",
            '    if [[ -f "${PRED_DIR}/${PRED_JOB}.${EXT}" ]]; then cp -p "${PRED_DIR}/${PRED_JOB}.${EXT}" "${ATTEMPT_DIR}/${PRED_JOB}.${EXT}"; fi',
            "done",
            'cp -p "${PRED_DIR}/cb_hold_receipt_v3.manifest" "${ATTEMPT_DIR}/cb_hold_receipt_v3.manifest"',
            'cp -p "${PRED_DIR}/cb_committed_state_v3.bin" "${ATTEMPT_DIR}/cb_committed_state_v3.bin"',
        ])
        for fn, fsha in PRED_G0_HASHES:
            lines.append(
                f'if [[ "$(sha256sum "${{ATTEMPT_DIR}}/{fn}" | awk \'{{print $1}}\')" != "{fsha}" ]]; then echo "PRED_SHA_MISMATCH:{fn}" >&2; exit 87; fi'
            )

    lines.append('cd "${ATTEMPT_DIR}"')
    oldjob_flag = f' oldjob="{spec["oldjob"]}"' if spec.get("oldjob") else ""
    mode_flags = " datacheck interactive" if is_dc else " interactive"
    if is_dc:
        lines.extend([
            "WD_RC=0",
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job}.sta" --inactivity-s {inact_s} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" -- abaqus job={job} input="{deck}"{oldjob_flag} user="{EXP_V5_R1_UEL}" cpus=1 memory="16 gb"{mode_flags} || WD_RC=$?',
            f'if [[ -f "${{ATTEMPT_DIR}}/{job}_exec_record.json" ]]; then cp -p "${{ATTEMPT_DIR}}/{job}_exec_record.json" "${{RUN_DIR}}/{job}_exec_record.json"; fi',
            f'if [[ -f "${{ATTEMPT_DIR}}/{job}.dat" ]]; then cp -p "${{ATTEMPT_DIR}}/{job}.dat" "${{RUN_DIR}}/{job}.dat"; fi',
            'if [[ ! -f "${RUN_DIR}/M1_G0_DC_BINDING.json" ]]; then echo "MISSING_M1_G0_DC_BINDING" >&2; exit 89; fi',
            'cp -p "${RUN_DIR}/M1_G0_DC_BINDING.json" "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json"',
            'G0_MAN_SHA="$(python3 -c \'import json,sys; print(str(json.load(open(sys.argv[1],encoding="utf-8"))["manifest_sha256"]).upper())\' "${ATTEMPT_DIR}/M1_G0_DC_BINDING.json")"',
            "VD_RC=0",
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" verify-datacheck --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" --attempt-dir "${{ATTEMPT_DIR}}" --dc-job "{job}" --dc-dat "${{ATTEMPT_DIR}}/{job}.dat" --dc-msg "${{ATTEMPT_DIR}}/{job}.msg" --dc-stdout "${{ATTEMPT_DIR}}/{job}_stdout.log" --attempt-inp "${{ATTEMPT_DIR}}/{deck}" --attempt-uel "${{ATTEMPT_DIR}}/{EXP_V5_R1_UEL}" --manifest-sha256 "${{G0_MAN_SHA}}" --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --expected-inp-sha256 "{spec["deck_sha256"].upper()}" --expected-uel-sha256 "{EXP_V5_R1_UEL_SHA}" --pbs-job-id "${{PBS_JOBID:-manual}}" --binding-json "${{ATTEMPT_DIR}}/M1_G0_DC_BINDING.json" --receipt-out "${{ATTEMPT_DIR}}/G0_EXP5_DATACHECK_RECEIPT.json" || VD_RC=$?',
            'if [[ -f "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" ]]; then cp -p "${ATTEMPT_DIR}/G0_EXP5_DATACHECK_RECEIPT.json" "${RUN_DIR}/G0_EXP5_DATACHECK_RECEIPT.json"; fi',
            'if [[ "${WD_RC}" -ne 0 ]]; then exit "${WD_RC}"; fi',
            'if [[ "${VD_RC}" -ne 0 ]]; then exit "${VD_RC}"; fi',
        ])
    else:
        lines.append(
            f'python3 "${{RUN_DIR}}/n2_execution_guard.py" run-watchdog --work-dir "${{ATTEMPT_DIR}}" --stdout-log "${{ATTEMPT_DIR}}/{job}_stdout.log" --sta-path "${{ATTEMPT_DIR}}/{job}.sta" --inactivity-s {inact_s} --wall-s {wall_s} --exec-record "${{ATTEMPT_DIR}}/{job}_exec_record.json" --attempt-id "${{ATTEMPT_ID}}" --reservation-id "{res_id}" -- abaqus job={job} input="{deck}"{oldjob_flag} user="{EXP_V5_R1_UEL}" cpus=1 memory="16 gb"{mode_flags}'
        )
    lines.append(f'echo "{job}_FINISHED"')
    lines.append("")
    return "\n".join(lines)


def clone_package(spec: Dict[str, Any], offline_stage2: bool = False) -> Dict[str, Any]:
    src_dir: Path = spec["src_dir"]
    dst_dir: Path = spec["dst_dir"]
    dst_dir.mkdir(parents=True, exist_ok=True)
    src_man = json.loads((src_dir / spec["src_manifest"]).read_text(encoding="utf-8"))

    # Copy identical immutable files: deck, UEL, notifications, watchdog, obstacle txt+sha256
    copy_names = [
        spec["deck_filename"],
        EXP_V5_R1_UEL,
        "job_notifications.sh",
        "n2_execution_guard.py",
        "cb_obstacle_v1.txt",
        "cb_obstacle_v1.sha256",
    ]
    for fn in copy_names:
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn), f"Copy mismatch: {fn}"

    spec["deck_sha256"] = sha256_lower(dst_dir / spec["deck_filename"])
    campaign_id = str(src_man["campaign_id"])

    auth_txt = build_auth_txt(spec, campaign_id)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_exec_mode_txt(spec, campaign_id, auth_sha_low.upper())
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / spec["pbs"]
    write_lf(pbs_path, build_pbs(spec))
    pbs_sha_low = sha256_lower(pbs_path)

    obst_sha_low = sha256_lower(dst_dir / "cb_obstacle_v1.txt")
    obst_sig_low = sha256_lower(dst_dir / "cb_obstacle_v1.sha256")
    uel_sha_low = sha256_lower(dst_dir / EXP_V5_R1_UEL)
    notif_sha_low = sha256_lower(dst_dir / "job_notifications.sh")
    guard_sha_low = sha256_lower(dst_dir / "n2_execution_guard.py")

    files_map = {
        spec["deck_filename"]: spec["deck_sha256"],
        EXP_V5_R1_UEL: uel_sha_low,
        "job_notifications.sh": notif_sha_low,
        "n2_execution_guard.py": guard_sha_low,
        spec["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": obst_sha_low,
        "cb_obstacle_v1.sha256": obst_sig_low,
    }

    cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {spec["run_dir"]}/{spec["pbs"]}"'
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

    dst_man = json.loads(json.dumps(src_man))
    man_rel = (dst_dir / spec["dst_manifest"]).relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    dst_man["batch_name"] = spec["batch_name"]
    dst_man["operation_id"] = spec["operation_id"]
    dst_man["g0_qualification_contract"] = spec["contract_id"]
    dst_man["stage_job_name"] = spec["job_id"]
    dst_man["remote_run_dir"] = spec["run_dir"]
    dst_man["queue_reroute_note"] = (
        f"Queue-variant copy targeting entryq->shortq (12h max walltime), replacing stalled original "
        f"{spec['replaces_stalled_pbs']} in normal_imfdfkmq; identical deck/UEL/obstacle/tolerances."
        if not offline_stage2
        else "Offline Stage-2 SOLVE queue-variant targeting entryq->shortq; deferred until Stage-1 _EQ_DC pass and bridge review APPROVE."
    )
    if offline_stage2:
        dst_man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_PREPARATION_ONLY_PENDING_DC_AND_REVIEW"
    elif spec.get("reuses_stage1"):
        dst_man["execution_authorization_status"] = "ISOLATED_QUEUE_VARIANT_CANDIDATE_PENDING_BRIDGE_REVIEW"
        dst_man["supersedes_stalled_normal_imfdfkmq_job"] = spec["replaces_stalled_pbs"]
    else:
        dst_man["supersedes_stalled_normal_imfdfkmq_job"] = spec["replaces_stalled_pbs"]
    if "controller_entrypoint" in dst_man:
        dst_man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel}"
        )
    dst_man["attempt_id"] = spec["attempt_id"]
    dst_man["auth_id"] = spec["auth_id"]
    dst_man["reservation_id"] = spec["reservation_id"]
    dst_man["contract_summary"]["contract_files"] = {
        k: files_map[k]
        for k in (
            "cb_exec_mode_v3.txt",
            "cb_exec_mode_v3.sha256",
            "cb_attempt_auth_v1.txt",
            "cb_attempt_auth_v1.sha256",
            "cb_obstacle_v1.txt",
            "cb_obstacle_v1.sha256",
        )
    }
    dst_man["files"] = files_map
    j0 = dst_man["jobs"][0]
    j0["id"] = spec["job_id"]
    j0["datacheck"] = spec["datacheck"]
    j0["pbs"] = spec["pbs"]
    j0["command"] = cmd
    j0["command_sha256"] = cmd_sha
    j0["walltime_hours"] = int(spec["walltime_hours"])
    j0["queue"] = "entryq"
    j0["purpose"] = f"{src_man['jobs'][0]['purpose']} [entryq->shortq reroute: {spec['job_id']}]"

    man_path = dst_dir / spec["dst_manifest"]
    write_lf(man_path, json.dumps(dst_man, indent=2) + "\n")
    man_sha_up = sha256_upper(man_path)

    return {
        **spec,
        "campaign_id": campaign_id,
        "technical_stage": str(dst_man["technical_stage"]),
        "manifest_path": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": man_sha_up,
        "pbs_sha256": pbs_sha_low.upper(),
        "cb_exec_mode_sha256": exec_sha_low.upper(),
        "cb_attempt_auth_sha256": auth_sha_low.upper(),
        "obst_txt_sha256": obst_sha_low.upper(),
        "command": cmd,
        "command_sha256": cmd_sha,
        "deck_sha256_upper": spec["deck_sha256"].upper(),
    }


def replace_exact(src: str, old: str, new: str, label: str) -> str:
    cnt = src.count(old)
    if cnt != 1:
        raise RuntimeError(f"Expected 1 occurrence for {label}, found {cnt}")
    return src.replace(old, new)


def patch_invoke_ps1(src: str) -> str:
    old = "$selectedQueue = 'entry_imfdfkmq'"
    new = (
        "$hasEntryq = @($batch.jobs | Where-Object { $_.queue -ceq 'entryq' }).Count\n"
        "if($hasEntryq -gt 0 -and $hasEntryq -ne @($batch.jobs).Count){throw 'Mixed entryq and non-entryq queues in one batch prohibited'}\n"
        "$selectedQueue = if($hasEntryq -gt 0){'entryq'}else{'entry_imfdfkmq'}"
    )
    return replace_exact(src, old, new, "Invoke-Mode1Execution selectedQueue")


def patch_submit_ps1(src: str) -> str:
    old1 = "$remote='qsub -q entry_imfdfkmq '+$run+'/'+$j.pbs"
    new1 = (
        "$submitQueue=if($j.queue -ceq 'entryq' -and $batch.PSObject.Properties['adapter'] -and ([string]$batch.adapter) -ceq 'mode1-exp-v5-g0-patch-v1'){'entryq'}else{'entry_imfdfkmq'}\n"
        "$remote='qsub -q '+$submitQueue+' '+$run+'/'+$j.pbs"
    )
    s = replace_exact(src, old1, new1, "Submit-Mode1Batch remote qsub")

    old2 = 'Add-Content -LiteralPath (Join-Path $repo \'project_coordination/HPC_JOB_LEDGER.csv\') -Value "$id,$name,$run,,entry_imfdfkmq,$([DateTimeOffset]::UtcNow.ToString(\'o\')),SUBMITTED,,STANDING_MODE1_V2_ACCEPTED_ONCE,$($batch.files.PSObject.Properties[$j.input].Value)"'
    new2 = 'Add-Content -LiteralPath (Join-Path $repo \'project_coordination/HPC_JOB_LEDGER.csv\') -Value "$id,$name,$run,,$submitQueue,$([DateTimeOffset]::UtcNow.ToString(\'o\')),SUBMITTED,,STANDING_MODE1_V2_ACCEPTED_ONCE,$($batch.files.PSObject.Properties[$j.input].Value)"'
    s = replace_exact(s, old2, new2, "Submit-Mode1Batch ledger queue")

    old3 = '& powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "bash $run/notify_mode1_submitted.sh $run $id $name"'
    new3 = (
        '$notifyCmd=if($submitQueue -ceq \'entryq\'){"bash $run/notify_mode1_submitted.sh $run $id $name entryq"}else{"bash $run/notify_mode1_submitted.sh $run $id $name"}\n'
        ' & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand $notifyCmd'
    )
    return replace_exact(s, old3, new3, "Submit-Mode1Batch notify command")


def patch_notify_sh(src: str) -> str:
    old = (
        '[[ $# == 3 && "$1" =~ ^(/scratch9|/scratchtemp)/pr21vyci/runs/mode1_[a-z0-9_/]+$ && "$1" != *..* ]] || exit 64\n'
        '[[ "$2" =~ ^[0-9]+\\.mmaster02$ && "$3" =~ ^[A-Za-z0-9_]+$ ]] || exit 64\n'
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"\n'
        'source "$1/job_notifications.sh"\n'
        'notification_load_config\n'
        'notify_submitted "$2" "$3" entry_imfdfkmq'
    )
    new = (
        '[[ $# -ge 3 && $# -le 4 && "$1" =~ ^(/scratch9|/scratchtemp)/pr21vyci/runs/mode1_[a-z0-9_/]+$ && "$1" != *..* ]] || exit 64\n'
        '[[ "$2" =~ ^[0-9]+\\.mmaster02$ && "$3" =~ ^[A-Za-z0-9_]+$ ]] || exit 64\n'
        'SUBMIT_QUEUE="${4:-entry_imfdfkmq}"\n'
        '[[ "$SUBMIT_QUEUE" == "entry_imfdfkmq" || "$SUBMIT_QUEUE" == "entryq" ]] || exit 64\n'
        'export NOTIFICATION_CONFIG="${NOTIFICATION_CONFIG:-${HOME}/.config/adaptive-remeshing/notifications.env}"\n'
        'source "$1/job_notifications.sh"\n'
        'notification_load_config\n'
        'notify_submitted "$2" "$3" "$SUBMIT_QUEUE"'
    )
    return replace_exact(src, old, new, "notify_mode1_submitted.sh")


def patch_gate_py(src: str) -> str:
    old = (
        "            require(job['cpus'] in (1, 8, 16, 32, 64) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=64 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=12,'Resource bounds exceeded')\n"
        "            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue']=='entry_imfdfkmq','Serial/SMP routing required (Abaqus UEL: serial only)')\n"
        "            if job.get('job_kind') == 'SOLVE' and files.get('f42_mixed_uel.for') == FROZEN_UEL:\n"
        "                require(job['cpus']==1 and job['execution']=='single-rank serial','Abaqus UEL SOLVE must remain single-rank serial')\n"
        "        require(job['max_submissions']==1 and job.get('purpose') and job.get('input') in files,'Bound input/purpose/once-only limit required')\n"
        "        require(re.fullmatch(r'submit_(?:M1_)?[A-Za-z0-9_]+[.]pbs',job['pbs']) and job['pbs'] in files,'Unbound/unsafe PBS script')\n"
        "        expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q entry_imfdfkmq '+run+'/'+job['pbs']+'\"'"
    )
    new = (
        "            allowed_queues = ('entry_imfdfkmq', 'entryq') if is_g0_exp5 else ('entry_imfdfkmq',)\n"
        "            require(job['cpus'] in (1, 8, 16, 32, 64) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=64 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=12,'Resource bounds exceeded')\n"
        "            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue'] in allowed_queues,'Serial/SMP routing required (Abaqus UEL: serial only)')\n"
        "            if job.get('job_kind') == 'SOLVE' and files.get('f42_mixed_uel.for') == FROZEN_UEL:\n"
        "                require(job['cpus']==1 and job['execution']=='single-rank serial','Abaqus UEL SOLVE must remain single-rank serial')\n"
        "        require(job['max_submissions']==1 and job.get('purpose') and job.get('input') in files,'Bound input/purpose/once-only limit required')\n"
        "        require(re.fullmatch(r'submit_(?:M1_)?[A-Za-z0-9_]+[.]pbs',job['pbs']) and job['pbs'] in files,'Unbound/unsafe PBS script')\n"
        "        sub_q = job['queue'] if (is_g0_exp5 and job['queue'] in ('entry_imfdfkmq', 'entryq')) else 'entry_imfdfkmq'\n"
        "        expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand \"qsub -q '+sub_q+' '+run+'/'+job['pbs']+'\"'"
    )
    return replace_exact(src, old, new, "mode1_execution_gate.py queue whitelist")


def patch_trust_root_py(src: str, active_records: List[Dict[str, Any]]) -> str:
    const_anchor = 'LANE_B_P2_CASE4_7HOLE_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_EXACT_BINDING_V1"\n'
    const_add = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in active_records)
    s = replace_exact(src, const_anchor, const_anchor + const_add, "trust root constants")

    prof_entries: List[str] = []
    for r in active_records:
        d = {
            "contract_id": r["contract_id"],
            "manifest_sha256": r["manifest_sha256"],
            "technical_stage": r["technical_stage"],
            "campaign_id": r["campaign_id"],
            "stage": r["stage"],
            "stage_kind": r["stage_kind"],
            "job": r["job_id"],
            "job_kind": r["job_kind"],
            "execution_mode": r["job_kind"],
            "operation": r["operation_id"],
            "attempt_id": r["attempt_id"],
            "auth_id": r["auth_id"],
            "reservation_id": r["reservation_id"],
            "run_dir": r["run_dir"],
            "pbs": r["pbs"],
            "pbs_sha256": r["pbs_sha256"],
            "command": r["command"],
            "cb_exec_mode_sha256": r["cb_exec_mode_sha256"],
            "cb_attempt_auth_sha256": r["cb_attempt_auth_sha256"],
            "uel_filename": EXP_V5_R1_UEL,
            "uel_sha256": EXP_V5_R1_UEL_SHA,
            "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
            "deck_filename": r["deck_filename"],
            "deck_sha256": r["deck_sha256_upper"],
            "deck_heading": r["deck_heading"],
            "mesh_sha256": r["mesh_sha256"],
            "d_lb_digest": r["d_lb_digest"],
            "conn_digest": r["conn_digest"],
            "nphys": r["nphys"],
            "nnode": r["nnode"],
            "walltime_hours": r["walltime_hours"],
            "queue": "entryq",
            "obst_txt_sha256": r["obst_txt_sha256"],
            "attempt_prefix": r["attempt_prefix"],
            "abaqus_mode_flag": "interactive" if r["job_kind"] == "SOLVE" else "datacheck",
        }
        if r.get("oldjob"):
            d["oldjob"] = r["oldjob"]
        if r.get("reuses_stage1"):
            d["predecessor_job"] = REUSED_P0_V3_DC_JOB
            d["predecessor_contract_id"] = REUSED_P0_V3_DC_CONTRACT
        entry_json = json.dumps(d, indent=8)
        indented = "\n".join("    " + ln if ln else ln for ln in entry_json.splitlines())
        prof_entries.append(f'    {r["trust_const"]}: {indented.lstrip()},')

    prof_anchor = '        "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_dc_",\n        "abaqus_mode_flag": "datacheck",\n    },\n}'
    prof_new = '        "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_dc_",\n        "abaqus_mode_flag": "datacheck",\n    },\n' + "\n".join(prof_entries) + "\n}"
    s = replace_exact(s, prof_anchor, prof_new, "trust root G0_PROFILES")

    val_old = (
        '    exp_wall_h = int(prof.get("walltime_hours", 1))\n'
        '    _req(batch.get("technical_stage") == exp_stage, "EXP_V5 G0 technical_stage mismatch")'
    )
    val_new = (
        '    exp_wall_h = int(prof.get("walltime_hours", 1))\n'
        '    exp_queue = str(prof.get("queue", "entry_imfdfkmq"))\n'
        '    _req(exp_queue in ("entry_imfdfkmq", "entryq"), "EXP_V5 G0 unapproved queue")\n'
        '    if exp_queue == "entryq":\n'
        '        _req(1 <= exp_wall_h <= 12, "EXP_V5 G0 entryq->shortq walltime must be <= 12h")\n'
        '    _req(batch.get("technical_stage") == exp_stage, "EXP_V5 G0 technical_stage mismatch")'
    )
    s = replace_exact(s, val_old, val_new, "trust root exp_queue declaration")

    s = replace_exact(
        s,
        '         and job.get("queue") == "entry_imfdfkmq"\n',
        '         and job.get("queue") == exp_queue\n',
        "trust root job queue check",
    )
    s = replace_exact(
        s,
        '        "#PBS -q entry_imfdfkmq",\n',
        '        f"#PBS -q {exp_queue}",\n',
        "trust root pbs queue directive check",
    )
    return s


def patch_preflight_py(src: str, active_records: List[Dict[str, Any]]) -> str:
    extra_lines: List[str] = []
    reroute_ids: List[str] = []
    for r in active_records:
        reroute_ids.append(f"    {r['contract_id']!r},")
        pf: Dict[str, Any] = {
            "stage": r["stage"],
            "job_kind": r["job_kind"],
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": EXP_V5_R1_UEL,
            "uel_sha": EXP_V5_R1_UEL_SHA,
            "manifest_sha": r["manifest_sha256"],
            "pbs_sha": r["pbs_sha256"],
            "queue": "entryq",
            "walltime_hours": r["walltime_hours"],
        }
        if r.get("reuses_stage1"):
            pf.update({
                "dc_contract_id": REUSED_P0_V3_DC_CONTRACT,
                "dc_reservation_id": REUSED_P0_V3_DC_RES,
                "dc_job": REUSED_P0_V3_DC_JOB,
                "dc_run_dir": REUSED_P0_V3_DC_RUN_DIR,
                "dc_manifest_sha": REUSED_P0_V3_DC_MAN_SHA,
                "dc_attempt_prefix": REUSED_P0_V3_DC_ATT_PREFIX,
                "deck_heading": REUSED_P0_V3_DC_HEADING,
            })
        extra_lines.append(f"    {r['contract_id']!r}: {json.dumps(pf)},")

    extra_block = (
        "\n".join(extra_lines)
        + "\n}\n\nSTALLED_NORMAL_IMFD_JOB_IDS = frozenset({\n"
        + "    '1429337.mmaster02',\n"
        + "    '1429358.mmaster02',\n"
        + "    '1429359.mmaster02',\n"
        + "    '1429361.mmaster02',\n"
        + "})\n"
        + "STALLED_NORMAL_IMFD_REROUTE_CONTRACTS = frozenset({\n"
        + "\n".join(reroute_ids)
        + "\n})"
    )
    anchor_prof = (
        "        'manifest_sha': '72BF83D97D887B595D828D2B3347B7266439209A8CC17C9BB34C9A5708600BE3',\n"
        "        'pbs_sha': '52B372617F52E6CD33450CAADB7024094F705A528FF6C65E4C2D8436845A8415',\n"
        "    },\n"
        "}"
    )
    anchor_new = (
        "        'manifest_sha': '72BF83D97D887B595D828D2B3347B7266439209A8CC17C9BB34C9A5708600BE3',\n"
        "        'pbs_sha': '52B372617F52E6CD33450CAADB7024094F705A528FF6C65E4C2D8436845A8415',\n"
        "    },\n"
        + extra_block
    )
    s = replace_exact(src, anchor_prof, anchor_new, "preflight G0_EXP5_PREFLIGHT_PROFILES")

    helper = (
        "def _count_effective_active_jobs(qstat_stdout, allow_stalled_reroute_exclusion=False):\n"
        "    source_text = qstat_stdout\n"
        "    if 'Job Id:' not in source_text:\n"
        "        # PBSPro overrides -f with compact table when -u is passed; query exact job IDs via qselect.\n"
        "        try:\n"
        "            qs = subprocess.run(['qselect', '-u', 'pr21vyci'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "            if qs.returncode == 0:\n"
        "                jids = [ln.strip() for ln in qs.stdout.splitlines() if ln.strip()]\n"
        "                if not jids:\n"
        "                    return 0, 0\n"
        "                qf = subprocess.run(['qstat', '-f'] + jids, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "                if qf.returncode == 0 and 'Job Id:' in qf.stdout:\n"
        "                    source_text = qf.stdout\n"
        "        except FileNotFoundError:\n"
        "            pass\n"
        "    stanzas = []\n"
        "    cur = []\n"
        "    for line in source_text.splitlines():\n"
        "        if line.startswith('Job Id:'):\n"
        "            if cur:\n"
        "                stanzas.append('\\n'.join(cur))\n"
        "            cur = [line]\n"
        "        elif cur:\n"
        "            cur.append(line)\n"
        "    if cur:\n"
        "        stanzas.append('\\n'.join(cur))\n"
        "    total = 0\n"
        "    effective = 0\n"
        "    for stanza in stanzas:\n"
        "        jm = re.search(r'^Job Id:\\s*(\\S+)', stanza, flags=re.MULTILINE)\n"
        "        sm = re.search(r'\\bjob_state\\s*=\\s*([QRHTWESB])\\b', stanza)\n"
        "        if not jm or not sm:\n"
        "            continue\n"
        "        jid = jm.group(1)\n"
        "        state = sm.group(1)\n"
        "        qm = re.search(r'\\bqueue\\s*=\\s*(\\S+)', stanza)\n"
        "        qname = qm.group(1) if qm else ''\n"
        "        total += 1\n"
        "        if allow_stalled_reroute_exclusion and jid in STALLED_NORMAL_IMFD_JOB_IDS and state == 'Q' and qname == 'normal_imfdfkmq':\n"
        "            continue\n"
        "        effective += 1\n"
        "    if total == 0:\n"
        "        total = len(re.findall(r'\\bjob_state\\s*=\\s*[Q R H T W E S B]\\b', source_text))\n"
        "        effective = total\n"
        "    return total, effective\n\n\n"
        "def _parse_pbs_walltime_seconds(text):\n"
        "    m = re.search(r'resources_max\\.walltime\\s*=\\s*(\\d+):(\\d{2}):(\\d{2})', text)\n"
        "    if not m:\n"
        "        return None\n"
        "    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))\n\n\n"
        "def _user_in_acl_groups(query_stdout):\n"
        "    if 'acl_group_enable = True' not in query_stdout:\n"
        "        return True\n"
        "    grps = subprocess.run(['id', '-Gn'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True, timeout=15)\n"
        "    if grps.returncode != 0:\n"
        "        return False\n"
        "    held = set(grps.stdout.split())\n"
        "    m = re.search(r'acl_groups\\s*=\\s*([\\s\\S]*?)(?:\\n\\s*[A-Za-z_]+(?:\\.[A-Za-z_]+)?\\s*=|$)', query_stdout)\n"
        "    if not m:\n"
        "        return False\n"
        "    allowed = {tok.strip() for tok in m.group(1).replace(',', ' ').split() if tok.strip()}\n"
        "    return bool(held & allowed)\n\n\n"
    )
    s = replace_exact(s, "def check(payload):\n", helper + "def check(payload):\n", "preflight helpers")

    old_cap = (
        "    active_count=len(re.findall(r'\\bjob_state\\s*=\\s*[Q R H T W E S B]\\b',active.stdout))\n"
        "    is_case3_mc = payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')\n"
        "    is_python_cn = payload.get('batch', {}).get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1')\n"
        "    if is_case3_mc:\n"
        "        require(active_count == 0, 'Case 3 single-job scheduler exclusivity violated: active PBS job present')\n"
        "    else:\n"
        "        require(active_count < 4,'Four-job project resource limit reached; preserve running jobs')\n"
        "    facts = {}\n"
        "    queue = payload.get('submission_queue', 'entry_imfdfkmq')\n"
        "    require(queue in ('normal_imfdfkmq', 'entry_imfdfkmq'), 'Unapproved queue')\n"
        "    query = subprocess.run(['qstat', '-Qf', queue], stdout=subprocess.PIPE,\n"
        "                           stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "    require(query.returncode == 0, 'Queue query failed')\n"
        "    require('from_route_only = True' not in query.stdout,\n"
        "            'Direct submission prohibited: use authorized entry_imfdfkmq routing queue')\n"
        "    for key in ('enabled', 'started'):\n"
        "        require(re.search(r'\\b' + key + r'\\s*=\\s*True', query.stdout), 'Queue not ' + key)\n"
        "    if queue == 'entry_imfdfkmq':\n"
        "        require('queue_type = Route' in query.stdout and\n"
        "                'normal_imfdfkmq' in query.stdout, 'Routing destination mismatch')"
    )
    new_cap = (
        "    g0_contract_id = str(payload.get('batch', {}).get('g0_qualification_contract') or '')\n"
        "    is_g0_exp5_entryq = (\n"
        "        payload.get('batch', {}).get('adapter') == G0_EXP5_ADAPTER\n"
        "        and g0_contract_id in G0_EXP5_PREFLIGHT_PROFILES\n"
        "        and G0_EXP5_PREFLIGHT_PROFILES[g0_contract_id].get('queue') == 'entryq'\n"
        "    )\n"
        "    allow_stalled_reroute = is_g0_exp5_entryq and g0_contract_id in STALLED_NORMAL_IMFD_REROUTE_CONTRACTS\n"
        "    total_active_count, active_count = _count_effective_active_jobs(active.stdout, allow_stalled_reroute_exclusion=allow_stalled_reroute)\n"
        "    is_case3_mc = payload.get('batch', {}).get('adapter') in ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')\n"
        "    is_python_cn = payload.get('batch', {}).get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1')\n"
        "    if is_case3_mc:\n"
        "        require(active_count == 0, 'Case 3 single-job scheduler exclusivity violated: active PBS job present')\n"
        "    else:\n"
        "        require(active_count < 4,'Four-job project resource limit reached; preserve running jobs')\n"
        "        if allow_stalled_reroute:\n"
        "            require(total_active_count < 8, 'Reroute total scheduler ceiling (>=8) reached')\n"
        "    facts = {}\n"
        "    queue = payload.get('submission_queue', 'entry_imfdfkmq')\n"
        "    allowed_queues = ('entryq',) if is_g0_exp5_entryq else ('normal_imfdfkmq', 'entry_imfdfkmq')\n"
        "    require(queue in allowed_queues, 'Unapproved queue')\n"
        "    query = subprocess.run(['qstat', '-Qf', queue], stdout=subprocess.PIPE,\n"
        "                           stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "    require(query.returncode == 0, 'Queue query failed')\n"
        "    require('from_route_only = True' not in query.stdout,\n"
        "            'Direct submission prohibited: use authorized routing queue')\n"
        "    for key in ('enabled', 'started'):\n"
        "        require(re.search(r'\\b' + key + r'\\s*=\\s*True', query.stdout), 'Queue not ' + key)\n"
        "    if queue == 'entry_imfdfkmq':\n"
        "        require('queue_type = Route' in query.stdout and\n"
        "                'normal_imfdfkmq' in query.stdout, 'Routing destination mismatch')\n"
        "    elif queue == 'entryq':\n"
        "        require('queue_type = Route' in query.stdout and\n"
        "                re.search(r'\\bshortq\\b', query.stdout), 'entryq routing destination shortq missing')\n"
        "        require(_user_in_acl_groups(query.stdout), 'User lacks ACL group access for entryq')\n"
        "        sq = subprocess.run(['qstat', '-Qf', 'shortq'], stdout=subprocess.PIPE,\n"
        "                            stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "        require(sq.returncode == 0, 'shortq query failed')\n"
        "        require('queue_type = Execution' in sq.stdout and\n"
        "                re.search(r'\\benabled\\s*=\\s*True', sq.stdout) and\n"
        "                re.search(r'\\bstarted\\s*=\\s*True', sq.stdout), 'shortq execution queue not active')\n"
        "        max_wt_s = _parse_pbs_walltime_seconds(sq.stdout)\n"
        "        require(max_wt_s is not None and max_wt_s >= 12 * 3600, 'shortq max walltime below 12h')\n"
        "        require(_user_in_acl_groups(sq.stdout), 'User lacks ACL group access for shortq')"
    )
    s = replace_exact(s, old_cap, new_cap, "preflight capacity & queue whitelist")

    old_pbs = (
        "        else:\n"
        "            directives = ['#PBS -q entry_imfdfkmq', '#PBS -m abe',"
    )
    new_pbs = (
        "        else:\n"
        "            exp_pbs_q = 'entryq' if is_g0_exp5_entryq else 'entry_imfdfkmq'\n"
        "            directives = ['#PBS -q ' + exp_pbs_q, '#PBS -m abe',"
    )
    s = replace_exact(s, old_pbs, new_pbs, "preflight pbs queue directive")
    return s


def patch_guarded_ssh_ps1(src: str, active_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc/(?:preflight_package49_authorization\\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')\n"
    new_vars: List[str] = []
    guard_names: List[str] = []
    for r in active_records:
        allowed_files = [
            r"preflight_package49_authorization\.py",
            r["deck_filename"].replace(".", r"\."),
            r"f42_mixed_uel_committed_obstacle_exp_v5_r1\.for",
            r"job_notifications\.sh",
            r"n2_execution_guard\.py",
            r["pbs"].replace(".", r"\."),
            r["dst_manifest"].replace(".", r"\."),
            r"cb_exec_mode_v3\.(?:txt|sha256)",
            r"cb_attempt_auth_v1\.(?:txt|sha256)",
            r"cb_obstacle_v1\.(?:txt|sha256)",
        ]
        if r.get("reuses_stage1"):
            allowed_files.insert(1, r"g0_stage1_terminal_receipt\.json")
        vname = r["ssh_guard_var"]
        guard_names.append(vname)
        new_vars.append(f"    {vname} = ($RemotePath -match '^{r['run_dir']}/(?:{'|'.join(allowed_files)})$')")

    s = replace_exact(src, anchor, anchor + "\n".join(new_vars) + "\n", "Invoke-GuardedSsh upload regexes")
    cond_old = "-or $isLaneBC2DcUpload -or $isLaneBC4DcUpload) -"
    cond_new = "-or $isLaneBC2DcUpload -or $isLaneBC4DcUpload -or " + " -or ".join(guard_names) + ") -"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh upload condition")


def build_all() -> Dict[str, Any]:
    active_records = [clone_package(spec, offline_stage2=False) for spec in ACTIVE_ENTRYQ_PACKAGES]
    offline_records = [clone_package(spec, offline_stage2=True) for spec in OFFLINE_STAGE2_SOLVE_PACKAGES]

    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    file_specs = [
        ("Invoke-Mode1Execution.ps1", LIVE_INVOKE, patch_invoke_ps1),
        ("Submit-Mode1Batch.ps1", LIVE_SUBMIT, patch_submit_ps1),
        ("notify_mode1_submitted.sh", LIVE_NOTIFY, patch_notify_sh),
        ("mode1_execution_gate.py", LIVE_GATE, patch_gate_py),
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root_py(s, active_records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight_py(s, active_records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh_ps1(s, active_records)),
    ]

    candidate_files: Dict[str, Any] = {}
    for fname, live_path, transform in file_specs:
        live_text = live_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        cand_text = transform(live_text).replace("\r\n", "\n")
        cand_path = CAND_DIR / fname
        cand_path.write_bytes(cand_text.encode("utf-8"))
        if fname.endswith(".py"):
            py_compile.compile(str(cand_path), doraise=True)
        diff_txt = "".join(
            difflib.unified_diff(
                live_text.replace("\r\n", "\n").splitlines(keepends=True),
                cand_text.splitlines(keepends=True),
                fromfile=f"a/{live_path.relative_to(REPO_ROOT).as_posix()}",
                tofile=f"b/{live_path.relative_to(REPO_ROOT).as_posix()}",
            )
        )
        patch_path = patches_dir / f"{fname}.patch"
        patch_path.write_bytes(diff_txt.encode("utf-8"))
        candidate_files[fname] = {
            "live_relpath": live_path.relative_to(REPO_ROOT).as_posix(),
            "live_before_sha256": sha256_upper(live_path),
            "candidate_relpath": cand_path.relative_to(REPO_ROOT).as_posix(),
            "candidate_after_sha256": sha256_upper(cand_path),
            "patch_relpath": patch_path.relative_to(REPO_ROOT).as_posix(),
            "patch_sha256": sha256_upper(patch_path),
        }

    # Verify live Invoke-Mode1Engine.ps1 untouched
    summary = {
        "schema": "METHOD_C_ENTRYQ_SHORTQ_REROUTE_CANDIDATE_V1",
        "owner_authorization": "2026-12-17 06:27 CET Option A (entryq->shortq 12h whitelist expansion + queue-variant packages pending bridge APPROVE)",
        "live_controller_modified": False,
        "candidate_dir": CAND_DIR.relative_to(REPO_ROOT).as_posix(),
        "candidate_files": candidate_files,
        "active_entryq_packages": [
            {
                k: r[k]
                for k in (
                    "lane",
                    "replaces_stalled_pbs",
                    "contract_id",
                    "batch_name",
                    "operation_id",
                    "job_id",
                    "pbs",
                    "run_dir",
                    "attempt_id",
                    "auth_id",
                    "reservation_id",
                    "walltime_hours",
                    "stage",
                    "job_kind",
                    "manifest_path",
                    "manifest_sha256",
                    "pbs_sha256",
                    "cb_exec_mode_sha256",
                    "cb_attempt_auth_sha256",
                    "obst_txt_sha256",
                    "command",
                    "command_sha256",
                )
            }
            for r in active_records
        ],
        "offline_stage2_solve_packages": [
            {
                k: r[k]
                for k in (
                    "lane",
                    "contract_id",
                    "job_id",
                    "pbs",
                    "run_dir",
                    "reservation_id",
                    "walltime_hours",
                    "manifest_path",
                    "manifest_sha256",
                    "pbs_sha256",
                )
            }
            for r in offline_records
        ],
    }
    summary_path = CAND_DIR / "CANDIDATE_SUMMARY.json"
    summary_path.write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    print(f"CANDIDATE_BUILT_OK summary={summary_path.relative_to(REPO_ROOT).as_posix()} sha256={sha256_upper(summary_path)}")
    return summary


if __name__ == "__main__":
    build_all()
