#!/usr/bin/env python3
"""Build isolated EXP_V5_R2 Case 1 V7 & Case 4 Seven-Hole V4 donor DC+SOLVE packages
and isolated 3-file Stage-1 DC controller candidate (0 live edits, 0 new PBS).

Reuses verified EXP_V5_R2 UEL (3DCE168B..., anchor 22520AA4...) and preserves
frozen UEL CE8D5EDC..., material physics (E, nu, Gc, l0, k), *CONTROLS LINE SEARCH=4,
cb_obstacle_v1 digests, and A6CBSTATE_v3 snapshot ABI unchanged.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import shutil
import subprocess
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_exp_v5_r2_c1_c4_dc_candidate"

R2_UEL_SRC = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc/f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

sha256_lower = _R2P.sha256_lower
sha256_upper = _R2P.sha256_upper
write_lf = _R2P.write_lf
write_contract_pair = _R2P.write_contract_pair
replace_exact = _R2P.replace_exact
build_r2_auth_txt = _R2P.build_r2_auth_txt
build_r2_exec_mode_txt = _R2P.build_r2_exec_mode_txt
build_r2_pbs = _R2P.build_r2_pbs


def update_deck_header_only(src_text: str, src_label: str, new_label: str) -> str:
    txt = replace_exact(
        src_text,
        "** Abaqus Input Deck - EXP_V5_R1 (40D3803C) Shared Method C\n",
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B) Shared Method C\n",
        f"{new_label} header comment",
    )
    txt = replace_exact(
        txt,
        f"** Job Label: {src_label}\n",
        f"** Job Label: {new_label}\n",
        f"{new_label} job label",
    )
    txt = replace_exact(
        txt,
        f"EXP_V5_R1 Method C {src_label}\n",
        f"EXP_V5_R2 Method C {new_label}\n",
        f"{new_label} deck heading",
    )
    return txt


PACKAGE_SPECS: List[Dict[str, Any]] = [
    {
        "key": "P0_CASE1_V7_R2_HOLD",
        "campaign_id": "CROSSBENCH_EXP_V5_R2_P0_CASE1_HOLD_EQ_V7",
        "hypothesis": (
            "Deploy verified EXP_V5_R2 C1 Regime-B obstacle UEL (which completed 500/500 incs Exit_status=0 "
            "and passed G_CKPT_01..05 on Case 2 V4 1429595) to Case 1 V6 geometry/mesh/ramp/hold/LINE SEARCH=4 "
            "(u2_hold=0.008600 mm, 50 hold incs) to eliminate Inc 454 hold chatter and obtain qualified Case 1 donor."
        ),
        "u2_hold_mm": 0.008600,
        "hold_increments": 50,
        "src_label": "PK_C1_C00_EXP5R1_DONOR_V6",
        "new_label": "PK_C1_C00_EXP5R2_DONOR_V7",
        "src_dc_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/dc",
        "src_dc_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C1_C00_EXP5R1_DONOR_V6.inp",
        "src_solve_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/solve",
        "src_solve_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P0_case1_c00_exp5_r2_donor_v7_entryq",
        "deck_filename": "PK_C1_C00_EXP5R2_DONOR_V7.inp",
        "deck_heading": "EXP_V5_R2 Method C PK_C1_C00_EXP5R2_DONOR_V7",
        "mode": "FRESH",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "dc": {
            "trust_const": "P0_C1_R2_V7_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ_DC_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "operation_id": "P0_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "job_id": "PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC",
            "pbs": "submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc",
            "attempt_id": "P0-C1-C00-EXP5R2-V7-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R2-V7-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R2-V7-EQ-DC-0001",
            "attempt_prefix": "pk_c1_c00_exp5r2_donor_v7_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isP0C1V7R2EqDcUpload",
        },
        "solve": {
            "trust_const": "P0_C1_R2_V7_ENTRYQ_SOLVE_CONTRACT_ID",
            "contract_id": "EXP_V5_R2_P0_C1_C00_V7_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ",
            "operation_id": "P0_C1_C00_EXP5R2_DONOR_V7_EQ_SOLVE",
            "job_id": "PK_C1_C00_EXP5R2_DONOR_V7_EQ",
            "pbs": "submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_solve",
            "attempt_id": "P0-C1-C00-EXP5R2-V7-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R2-V7-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R2-V7-EQ-SOLVE-0001",
            "attempt_prefix": "pk_c1_c00_exp5r2_donor_v7_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
            "ssh_guard_var": "$isP0C1V7R2EqSolveUpload",
        },
    },
    {
        "key": "P2_CASE4_V4_R2_HOLD",
        "campaign_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_7HOLE_HOLD_EQ_V4",
        "hypothesis": (
            "Deploy verified EXP_V5_R2 C1 Regime-B obstacle UEL to Case 4 Seven-Hole V3 geometry/mesh/ramp/hold/LINE SEARCH=4 "
            "(u2_hold=0.006520 mm, dt=0.001, 100 hold incs) to eliminate Inc 809 ramp-unloading chatter and reach hold d>=0.50."
        ),
        "u2_hold_mm": 0.006520,
        "hold_increments": 100,
        "src_label": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3",
        "new_label": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4",
        "src_dc_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v3_entryq/dc",
        "src_dc_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3.inp",
        "src_solve_dir": PKG_BASE / "P2_case4_exp5_r1_seven_hole_v3_entryq/solve",
        "src_solve_manifest": "M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P2_case4_exp5_r2_seven_hole_v4_entryq",
        "deck_filename": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp",
        "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V4",
        "mode": "FRESH",
        "mesh_sha256": "E5100FA07E7978CBC98585F11A7A0016DDAA3CBE293F9FCEFFFEF602C4508640",
        "d_lb_digest": "FFFFFFBC7BFFFFFF",
        "conn_digest": "2045CD942DCF9FB5",
        "nphys": 2566,
        "nnode": 2688,
        "dc": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V4_EQ_DC",
            "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v4_eq_dc-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-0001",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC4V4R2EqDcUpload",
        },
        "solve": {
            "trust_const": "LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID",
            "contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P2_CASE4_V4_EQ_SOLVE",
            "job_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ",
            "pbs": "submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve",
            "attempt_id": "pk_c4_exp5r2_sevenhole_v4_eq-0001",
            "auth_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ-0001",
            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_",
            "walltime_hours": 4,
            "stage_kind": "DONOR_SOLVE",
            "ssh_guard_var": "$isLaneBC4V4R2EqSolveUpload",
        },
    },
]


def build_stage_dir(spec_root: Dict[str, Any], r2_for_text: str, is_dc: bool, predecessor_dc_meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    sub = spec_root["dc"] if is_dc else spec_root["solve"]
    src_dir: Path = spec_root["src_dc_dir"] if is_dc else spec_root["src_solve_dir"]
    src_man_name = spec_root["src_dc_manifest"] if is_dc else spec_root["src_solve_manifest"]
    dst_dir: Path = spec_root["dst_root"] / ("dc" if is_dc else "solve")
    dst_dir.mkdir(parents=True, exist_ok=True)

    for fn in ("job_notifications.sh", "n2_execution_guard.py"):
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn)

    uel_path = dst_dir / EXP_V5_R2_UEL
    write_lf(uel_path, r2_for_text)
    assert sha256_upper(uel_path) == EXP_V5_R2_UEL_SHA

    src_obst = (src_dir / "cb_obstacle_v1.txt").read_text(encoding="ascii").replace("\r\n", "\n")
    new_obst = replace_exact(src_obst, f"uel_anchor={EXP_V5_R1_ANCHOR_SHA}\n", f"uel_anchor={EXP_V5_R2_ANCHOR_SHA}\n", "cb_obstacle R2 anchor")
    obst_low, obst_sig_low = write_contract_pair(dst_dir, "cb_obstacle_v1", new_obst)

    src_deck = (spec_root["src_dc_dir"] / spec_root["src_dc_deck"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    new_deck = update_deck_header_only(src_deck, spec_root["src_label"], spec_root["new_label"])
    write_lf(dst_dir / spec_root["deck_filename"], new_deck)
    deck_sha_low = sha256_lower(dst_dir / spec_root["deck_filename"])

    src_man = json.loads((src_dir / src_man_name).read_text(encoding="utf-8"))
    campaign_id = spec_root["campaign_id"]

    spec = {
        "mode": spec_root["mode"],
        "stage": 1 if is_dc else 2,
        "job_kind": "DATACHECK" if is_dc else "SOLVE",
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "contract_id": sub["contract_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "walltime_hours": sub["walltime_hours"],
        "deck_filename": spec_root["deck_filename"],
        "deck_sha256": deck_sha_low,
        "nphys": spec_root["nphys"],
        "nnode": spec_root["nnode"],
        "mesh_sha256": spec_root["mesh_sha256"],
    }

    auth_txt = build_r2_auth_txt(spec, campaign_id, EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_r2_exec_mode_txt(spec, campaign_id, auth_sha_low.upper(), EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / sub["pbs"]
    write_lf(pbs_path, build_r2_pbs(spec, EXP_V5_R2_UEL, EXP_V5_R2_UEL_SHA))
    pbs_sha_low = sha256_lower(pbs_path)

    files_map = {
        spec_root["deck_filename"]: deck_sha_low,
        EXP_V5_R2_UEL: EXP_V5_R2_UEL_SHA.lower(),
        "job_notifications.sh": sha256_lower(dst_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_lower(dst_dir / "n2_execution_guard.py"),
        sub["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": obst_low,
        "cb_obstacle_v1.sha256": obst_sig_low,
    }

    cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
    cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

    man = json.loads(json.dumps(src_man))
    man_path = dst_dir / sub["manifest_name"]
    man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
    man["campaign_id"] = campaign_id
    man["batch_name"] = sub["batch_name"]
    man["operation_id"] = sub["operation_id"]
    man["g0_qualification_contract"] = sub["contract_id"]
    man["stage_job_name"] = sub["job_id"]
    man["remote_run_dir"] = sub["run_dir"]
    man["uel_sha256"] = EXP_V5_R2_UEL_SHA
    man["uel_content_anchor_sha256"] = EXP_V5_R2_ANCHOR_SHA
    man["launched_deck_sha256"] = deck_sha_low.upper()
    man["attempt_id"] = sub["attempt_id"]
    man["auth_id"] = sub["auth_id"]
    man["reservation_id"] = sub["reservation_id"]
    man["remediation_note"] = spec_root["hypothesis"]
    if is_dc:
        man["execution_authorization_status"] = "ISOLATED_EXP_V5_R2_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_EXP_V5_R2_STAGE2_SOLVE_PENDING_DC_PASS"
        man["predecessor_dc_job_id"] = predecessor_dc_meta["job_id"]
        man["predecessor_dc_manifest_sha256"] = predecessor_dc_meta["manifest_sha256"].lower()
    if "controller_entrypoint" in man:
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
    man["contract_summary"]["contract_files"] = {k: files_map[k] for k in (
        "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
        "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
        "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
    )}
    man["files"] = files_map

    job_entry = man["jobs"][0]
    job_entry["id"] = sub["job_id"]
    job_entry["input"] = spec_root["deck_filename"]
    job_entry["user_subroutine"] = EXP_V5_R2_UEL
    job_entry["datacheck"] = f"{spec_root['dc']['job_id']}.dat"
    job_entry["pbs"] = sub["pbs"]
    job_entry["command"] = cmd
    job_entry["command_sha256"] = cmd_sha
    job_entry["walltime_hours"] = int(sub["walltime_hours"])
    job_entry["queue"] = "entryq"
    job_entry["purpose"] = f"[{spec_root['key']}] {spec_root['hypothesis']}"

    write_lf(man_path, json.dumps(man, indent=2) + "\n")
    return {
        "key": spec_root["key"],
        "stage": 1 if is_dc else 2,
        "stage_kind": man["stage_kind"],
        "technical_stage": man["technical_stage"],
        "campaign_id": campaign_id,
        "trust_const": sub["trust_const"],
        "contract_id": sub["contract_id"],
        "job_id": sub["job_id"],
        "operation_id": sub["operation_id"],
        "attempt_id": sub["attempt_id"],
        "auth_id": sub["auth_id"],
        "reservation_id": sub["reservation_id"],
        "attempt_prefix": sub["attempt_prefix"],
        "run_dir": sub["run_dir"],
        "pbs": sub["pbs"],
        "pbs_sha256": pbs_sha_low.upper(),
        "command": job_entry["command"],
        "cb_exec_mode_sha256": exec_sha_low.upper(),
        "cb_attempt_auth_sha256": auth_sha_low.upper(),
        "uel_filename": EXP_V5_R2_UEL,
        "uel_sha256": EXP_V5_R2_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
        "deck_filename": spec_root["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": spec_root["deck_heading"],
        "mesh_sha256": spec_root["mesh_sha256"],
        "d_lb_digest": spec_root["d_lb_digest"],
        "conn_digest": spec_root["conn_digest"],
        "nphys": spec_root["nphys"],
        "nnode": spec_root["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "obst_txt_sha256": obst_low.upper(),
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": sha256_upper(man_path),
        "ssh_guard_var": sub["ssh_guard_var"],
        "u2_hold_mm": spec_root["u2_hold_mm"],
        "hold_increments": spec_root["hold_increments"],
    }


def patch_trust_root(src: str, dc_records: List[Dict[str, Any]]) -> str:
    const_adds = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in dc_records)
    s = replace_exact(
        src,
        'LANE_B_P1_CASE2_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1"\n',
        'LANE_B_P1_CASE2_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root C1/C4 R2 Stage-1 DC constants",
    )
    entries = []
    for r in dc_records:
        obj = {
            "contract_id": r["contract_id"],
            "manifest_sha256": r["manifest_sha256"],
            "technical_stage": r["technical_stage"],
            "campaign_id": r["campaign_id"],
            "stage": 1,
            "stage_kind": r["stage_kind"],
            "job": r["job_id"],
            "job_kind": "DATACHECK",
            "execution_mode": "DATACHECK",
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
            "uel_filename": EXP_V5_R2_UEL,
            "uel_sha256": EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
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
            "abaqus_mode_flag": "datacheck",
        }
        entries.append(f"    {r['trust_const']}: {json.dumps(obj, indent=12)},")
    anchor = '            "predecessor_contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n}'
    repl = '            "predecessor_contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES C1/C4 R2 Stage-1 DC")


def patch_preflight(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = '    \'PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_EXACT_BINDING_V1\': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "8C072E3D60C1819806CAD3DCB6E1BE5E3DAFC290FEE00683470CEB7FFB02690C", "pbs_sha": "CF3D3A30186209DEF994D00AC18B539DB40AFFA4B4ACA4988F36F6B28889760A", "queue": "entryq", "walltime_hours": 2, "dc_contract_id": "PK_C2_C00_EXP5R2_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC-0001", "dc_job": "PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc", "dc_manifest_sha": "D6437F7D7E6182122D32C76AD52CDFF1206842A34B5231C2D0903E53A99A6870", "dc_attempt_prefix": "pk_c2_c00_exp5r2_donor_v4_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C2_C00_EXP5R2_DONOR_V4"},\n}'
    entries = []
    for r in dc_records:
        obj = {
            "stage": 1,
            "job_kind": "DATACHECK",
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": EXP_V5_R2_UEL,
            "uel_sha": EXP_V5_R2_UEL_SHA,
            "manifest_sha": r["manifest_sha256"],
            "pbs_sha": r["pbs_sha256"],
            "queue": "entryq",
            "walltime_hours": r["walltime_hours"],
        }
        entries.append(f"    '{r['contract_id']}': {json.dumps(obj)},")
    repl = anchor[:-1] + "\n".join(entries) + "\n}"
    return replace_exact(src, anchor, repl, "preflight C1/C4 R2 Stage-1 DC")


def patch_guarded_ssh(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC2V4R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C2_C00_EXP5R2_DONOR_V4\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ\\.pbs|M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    add_lines = []
    var_names = []
    for r in dc_records:
        v = r["ssh_guard_var"]
        var_names.append(v)
        inp_esc = r["deck_filename"].replace(".", "\\.")
        uel_esc = EXP_V5_R2_UEL.replace(".", "\\.")
        pbs_esc = r["pbs"].replace(".", "\\.")
        man_esc = Path(r["manifest_rel"]).name.replace(".", "\\.")
        add_lines.append(
            f"    {v} = ($RemotePath -match '^{r['run_dir']}/(?:preflight_package49_authorization\\.py|{inp_esc}|{uel_esc}|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        )
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh C1/C4 R2 DC regexes")
    cond_old = " -or $isLaneBC2V4R2EqSolveUpload)"
    cond_new = " -or $isLaneBC2V4R2EqSolveUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh C1/C4 R2 DC boolean check")


def main() -> int:
    assert R2_UEL_SRC.is_file() and sha256_upper(R2_UEL_SRC) == EXP_V5_R2_UEL_SHA
    r2_for_text = R2_UEL_SRC.read_text(encoding="utf-8").replace("\r\n", "\n")

    dc_records: List[Dict[str, Any]] = []
    chain_plan: List[Dict[str, Any]] = []
    for pair in PACKAGE_SPECS:
        dc_meta = build_stage_dir(pair, r2_for_text, is_dc=True)
        solve_meta = build_stage_dir(pair, r2_for_text, is_dc=False, predecessor_dc_meta=dc_meta)
        dc_records.append(dc_meta)
        chain_plan.append({"key": pair["key"], "stage1_dc": dc_meta, "offline_stage2_solve": solve_meta})

    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    live_specs = [
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root(s, dc_records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight(s, dc_records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh(s, dc_records)),
    ]

    cand_files = {}
    for name, live_p, xform in live_specs:
        before_txt = live_p.read_text(encoding="utf-8").replace("\r\n", "\n")
        after_txt = xform(before_txt)
        cand_p = CAND_DIR / name
        write_lf(cand_p, after_txt)
        patch_txt = "".join(
            difflib.unified_diff(
                before_txt.splitlines(keepends=True),
                after_txt.splitlines(keepends=True),
                fromfile=f"a/{live_p.relative_to(REPO_ROOT).as_posix()}",
                tofile=f"b/{live_p.relative_to(REPO_ROOT).as_posix()}",
            )
        )
        patch_p = patches_dir / f"{name}.patch"
        write_lf(patch_p, patch_txt)
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"
                ],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                check=True,
            )
        cand_files[name] = {
            "live_relpath": live_p.relative_to(REPO_ROOT).as_posix(),
            "live_before_sha256": sha256_upper(live_p),
            "candidate_relpath": cand_p.relative_to(REPO_ROOT).as_posix(),
            "candidate_after_sha256": sha256_upper(cand_p),
            "patch_relpath": patch_p.relative_to(REPO_ROOT).as_posix(),
            "patch_sha256": sha256_upper(patch_p),
        }

    summary = {
        "schema": "METHOD_C_EXP_V5_R2_C1_C4_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-015",
        "live_controller_modified": False,
        "new_pbs_submitted": 0,
        "queue": "entryq",
        "route_target": "shortq (12h max)",
        "uel_r2_reused": {
            "filename": EXP_V5_R2_UEL,
            "sha256": EXP_V5_R2_UEL_SHA,
            "anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
            "frozen_uel_preserved_sha256": FROZEN_UEL_SHA,
        },
        "candidate_files": cand_files,
        "stage1_dc_contracts_registered": dc_records,
        "dc_then_solve_chain_plan": chain_plan,
        "offline_stage2_unregistered_until_dc_pass_and_stage2_review": [c["offline_stage2_solve"]["job_id"] for c in chain_plan],
    }
    sum_p = CAND_DIR / "CANDIDATE_SUMMARY.json"
    write_lf(sum_p, json.dumps(summary, indent=2) + "\n")
    print(f"C1_C4_R2_CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    for c in chain_plan:
        print(
            f"CHAIN {c['key']}: DC={c['stage1_dc']['job_id']} ({c['stage1_dc']['manifest_sha256'][:12]}) "
            f"SOLVE={c['offline_stage2_solve']['job_id']} ({c['offline_stage2_solve']['manifest_sha256'][:12]}) "
            f"deck_sha={c['stage1_dc']['deck_sha256_upper'][:12]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
