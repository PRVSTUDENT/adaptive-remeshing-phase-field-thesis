#!/usr/bin/env python3
"""Build isolated Case 1 V6 & Case 2 V3 line-search-off (NOLS) donor DC+SOLVE packages
and Stage-1 DC 3-file controller candidate (0 live edits, 0 new PBS).

Surgical deck modification relative to the hold-equilibrated V6 / V3 decks:
  - Update only job label and title heading (V6 -> V6_NOLS, V3 -> V3_NOLS)
  - Remove ONLY the two lines:
      *CONTROLS, PARAMETERS=LINE SEARCH
      4
  - Preserve mesh, *UEL PROPERTY, *AMPLITUDE, *STEP, *STATIC,
    *CONTROLS PARAMETERS=TIME INCREMENTATION, *BOUNDARY, *OUTPUT, *NODE PRINT FREQ=1,
    frozen EXP_V5_R1 (40D3803C...), and obstacle files bitwise identically.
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
CAND_DIR = THIS_DIR / "controller_hold_eq_nols_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

_REROUTE_SPEC = importlib.util.spec_from_file_location(
    "build_entryq_reroute_candidate", THIS_DIR / "build_entryq_reroute_candidate.py"
)
_REROUTE = importlib.util.module_from_spec(_REROUTE_SPEC)
assert _REROUTE_SPEC.loader is not None
_REROUTE_SPEC.loader.exec_module(_REROUTE)

sha256_lower = _REROUTE.sha256_lower
sha256_upper = _REROUTE.sha256_upper
write_lf = _REROUTE.write_lf
write_contract_pair = _REROUTE.write_contract_pair
build_auth_txt = _REROUTE.build_auth_txt
build_exec_mode_txt = _REROUTE.build_exec_mode_txt
build_pbs = _REROUTE.build_pbs
replace_exact = _REROUTE.replace_exact
EXP_V5_R1_UEL = _REROUTE.EXP_V5_R1_UEL
EXP_V5_R1_UEL_SHA = _REROUTE.EXP_V5_R1_UEL_SHA
EXP_V5_R1_ANCHOR_SHA = _REROUTE.EXP_V5_R1_ANCHOR_SHA


def remove_line_search_only(src_text: str, old_label: str, new_label: str) -> str:
    txt = replace_exact(
        src_text,
        f"** Job Label: {old_label}\n",
        f"** Job Label: {new_label}\n",
        f"{new_label} job label",
    )
    txt = replace_exact(
        txt,
        f"EXP_V5_R1 Method C {old_label}\n",
        f"EXP_V5_R1 Method C {new_label}\n",
        f"{new_label} deck heading",
    )
    txt = replace_exact(
        txt,
        "*CONTROLS, PARAMETERS=LINE SEARCH\n4\n",
        "",
        f"{new_label} remove LINE SEARCH control",
    )
    assert "LINE SEARCH" not in txt.upper()
    return txt


PACKAGE_SPECS: List[Dict[str, Any]] = [
    {
        "key": "P1_CASE2_V3_NOLS_HOLD",
        "priority": 1,
        "hypothesis": (
            "Remove '*CONTROLS, PARAMETERS=LINE SEARCH\\n4' from PK_C2_C00_EXP5R1_DONOR_V3.inp "
            "(which passed G_CKPT_02=7.62e-8 & G_CKPT_05=0.5813 at Inc 455 before Inc 456 "
            "LINE SEARCH=1e-4 / RHO_L=1e8 two-cycle chatter) so full-step semismooth Newton latches "
            "ACT_L(nid)=1 and completes all 50 hold increments to t=1.0."
        ),
        "u2_hold_mm": 0.006950,
        "u2_knee_mm": 0.005000,
        "dt_step": 0.002,
        "hold_increments": 50,
        "src_label": "PK_C2_C00_EXP5R1_DONOR_V3",
        "new_label": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS",
        "src_dc_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/dc",
        "src_dc_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C2_C00_EXP5R1_DONOR_V3.inp",
        "src_solve_dir": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_entryq/solve",
        "src_solve_manifest": "M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P1_case2_c00_exp5_r1_donor_v3_nols_entryq",
        "deck_filename": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR_V3_NOLS",
        "mode": "FRESH",
        "mesh_sha256": "3EDBBE25ADDA175F24092D279E588BB31960244399B2EBE75C4FC7C36C161C0A",
        "d_lb_digest": "D6FD6D2EFB65F3D1",
        "conn_digest": "28FF100BA7A75518",
        "nphys": 2906,
        "nnode": 3010,
        "dc": {
            "trust_const": "LANE_B_P1_CASE2_V3_NOLS_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_NOLS_EQ_DC",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_nols_eq_dc-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_nols_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isLaneBC2V3NolsEqDcUpload",
        },
        "solve": {
            "contract_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_ENTRYQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_V3_NOLS_EQ_SOLVE",
            "job_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ",
            "pbs": "submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_solve",
            "attempt_id": "pk_c2_c00_exp5r1_donor_v3_nols_eq-0001",
            "auth_id": "PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ-0001",
            "attempt_prefix": "pk_c2_c00_exp5r1_donor_v3_nols_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
        },
    },
    {
        "key": "P0_CASE1_V6_NOLS_HOLD",
        "priority": 2,
        "hypothesis": (
            "Remove '*CONTROLS, PARAMETERS=LINE SEARCH\\n4' from PK_C1_C00_EXP5R1_DONOR_V6.inp "
            "(which passed G_CKPT_02=8.72e-7 & G_CKPT_05=0.6573 at Inc 453 before Inc 454 "
            "LINE SEARCH=1e-4 / RHO_L=1e8 two-cycle chatter) so full-step semismooth Newton latches "
            "ACT_L(nid)=1 and completes all 50 hold increments to t=1.0."
        ),
        "u2_hold_mm": 0.008600,
        "u2_knee_mm": 0.005000,
        "dt_step": 0.002,
        "hold_increments": 50,
        "src_label": "PK_C1_C00_EXP5R1_DONOR_V6",
        "new_label": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS",
        "src_dc_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/dc",
        "src_dc_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC_MANIFEST.json",
        "src_dc_deck": "PK_C1_C00_EXP5R1_DONOR_V6.inp",
        "src_solve_dir": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_entryq/solve",
        "src_solve_manifest": "M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_MANIFEST.json",
        "dst_root": PKG_BASE / "P0_case1_c00_exp5_r1_donor_v6_nols_entryq",
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS.inp",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V6_NOLS",
        "mode": "FRESH",
        "mesh_sha256": "9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "dc": {
            "trust_const": "P0_C1_R1_V6_NOLS_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-DC-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_nols_eq_dc_",
            "walltime_hours": 1,
            "ssh_guard_var": "$isP0C1V6NolsEqDcUpload",
        },
        "solve": {
            "contract_id": "EXP_V5_R1_P0_C1_C00_V6_NOLS_ENTRYQ_SOLVE_EXACT_BINDING_V1",
            "manifest_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_MANIFEST.json",
            "batch_name": "M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ",
            "operation_id": "P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_SOLVE",
            "job_id": "PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ",
            "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve",
            "attempt_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-0001",
            "auth_id": "P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-AUTH-0001",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V6-NOLS-EQ-SOLVE-0001",
            "attempt_prefix": "pk_c1_c00_exp5r1_donor_v6_nols_eq_",
            "walltime_hours": 2,
            "stage_kind": "DONOR_SOLVE",
        },
    },
]


def build_stage_dir(pair: Dict[str, Any], is_dc: bool, predecessor_dc_meta: Dict[str, Any] | None = None) -> Dict[str, Any]:
    sub = pair["dc"] if is_dc else pair["solve"]
    src_dir: Path = pair["src_dc_dir"] if is_dc else pair["src_solve_dir"]
    src_man_name = pair["src_dc_manifest"] if is_dc else pair["src_solve_manifest"]
    dst_dir: Path = pair["dst_root"] / ("dc" if is_dc else "solve")
    dst_dir.mkdir(parents=True, exist_ok=True)

    for fn in (EXP_V5_R1_UEL, "job_notifications.sh", "n2_execution_guard.py", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"):
        shutil.copyfile(src_dir / fn, dst_dir / fn)
        assert sha256_lower(src_dir / fn) == sha256_lower(dst_dir / fn)

    src_deck_text = (pair["src_dc_dir"] / pair["src_dc_deck"]).read_text(encoding="utf-8").replace("\r\n", "\n")
    new_deck_text = remove_line_search_only(src_deck_text, pair["src_label"], pair["new_label"])
    write_lf(dst_dir / pair["deck_filename"], new_deck_text)
    deck_sha_low = sha256_lower(dst_dir / pair["deck_filename"])

    src_man = json.loads((src_dir / src_man_name).read_text(encoding="utf-8"))
    campaign_id = str(src_man["campaign_id"])
    if "NOLS" not in campaign_id:
        campaign_id = campaign_id + "_NOLS"

    spec = {
        "mode": pair["mode"],
        "oldjob": None,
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
        "deck_filename": pair["deck_filename"],
        "deck_sha256": deck_sha_low,
        "nphys": pair["nphys"],
        "nnode": pair["nnode"],
        "mesh_sha256": pair["mesh_sha256"],
    }

    auth_txt = build_auth_txt(spec, campaign_id)
    auth_sha_low, auth_sha_sig = write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
    exec_txt = build_exec_mode_txt(spec, campaign_id, auth_sha_low.upper())
    exec_sha_low, exec_sha_sig = write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

    pbs_path = dst_dir / sub["pbs"]
    write_lf(pbs_path, build_pbs(spec))
    pbs_sha_low = sha256_lower(pbs_path)

    files_map = {
        pair["deck_filename"]: deck_sha_low,
        EXP_V5_R1_UEL: sha256_lower(dst_dir / EXP_V5_R1_UEL),
        "job_notifications.sh": sha256_lower(dst_dir / "job_notifications.sh"),
        "n2_execution_guard.py": sha256_lower(dst_dir / "n2_execution_guard.py"),
        sub["pbs"]: pbs_sha_low,
        "cb_exec_mode_v3.txt": exec_sha_low,
        "cb_exec_mode_v3.sha256": exec_sha_sig,
        "cb_attempt_auth_v1.txt": auth_sha_low,
        "cb_attempt_auth_v1.sha256": auth_sha_sig,
        "cb_obstacle_v1.txt": sha256_lower(dst_dir / "cb_obstacle_v1.txt"),
        "cb_obstacle_v1.sha256": sha256_lower(dst_dir / "cb_obstacle_v1.sha256"),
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
    man["launched_deck_sha256"] = deck_sha_low.upper()
    man["attempt_id"] = sub["attempt_id"]
    man["auth_id"] = sub["auth_id"]
    man["reservation_id"] = sub["reservation_id"]
    man["remediation_note"] = pair["hypothesis"]
    man["line_search_off_experiment"] = {
        "source_deck": pair["src_dc_deck"],
        "source_deck_sha256": sha256_upper(pair["src_dc_dir"] / pair["src_dc_deck"]),
        "removed_block": "*CONTROLS, PARAMETERS=LINE SEARCH / 4",
        "uel_preserved_bitwise": EXP_V5_R1_UEL_SHA,
    }
    if is_dc:
        man["execution_authorization_status"] = "ISOLATED_HOLD_EQ_NOLS_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
    else:
        assert predecessor_dc_meta is not None
        man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_HOLD_EQ_NOLS_STAGE2_SOLVE_PENDING_DC_PASS"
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
    job_entry["input"] = pair["deck_filename"]
    job_entry["datacheck"] = f"{pair['dc']['job_id']}.dat"
    job_entry["pbs"] = sub["pbs"]
    job_entry["command"] = cmd
    job_entry["command_sha256"] = cmd_sha
    job_entry["walltime_hours"] = int(sub["walltime_hours"])
    job_entry["queue"] = "entryq"
    job_entry["purpose"] = f"[{pair['key']}] {pair['hypothesis']}"

    write_lf(man_path, json.dumps(man, indent=2) + "\n")
    return {
        "key": pair["key"],
        "stage": 1 if is_dc else 2,
        "stage_kind": man["stage_kind"],
        "technical_stage": man["technical_stage"],
        "campaign_id": campaign_id,
        "trust_const": sub.get("trust_const"),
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
        "deck_filename": pair["deck_filename"],
        "deck_sha256_upper": deck_sha_low.upper(),
        "deck_heading": pair["deck_heading"],
        "mesh_sha256": pair["mesh_sha256"],
        "d_lb_digest": pair["d_lb_digest"],
        "conn_digest": pair["conn_digest"],
        "nphys": pair["nphys"],
        "nnode": pair["nnode"],
        "walltime_hours": sub["walltime_hours"],
        "obst_txt_sha256": sha256_upper(dst_dir / "cb_obstacle_v1.txt"),
        "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
        "manifest_sha256": sha256_upper(man_path),
        "ssh_guard_var": sub.get("ssh_guard_var"),
        "u2_hold_mm": pair["u2_hold_mm"],
        "hold_increments": pair["hold_increments"],
    }


def patch_trust_root(src: str, dc_records: List[Dict[str, Any]]) -> str:
    const_adds = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in dc_records)
    s = replace_exact(
        src,
        'LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1"\n',
        'LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root NOLS Stage-1 DC constants",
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
            "abaqus_mode_flag": "datacheck",
        }
        entries.append(f"    {r['trust_const']}: {json.dumps(obj, indent=12)},")
    anchor = '            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n}'
    repl = '            "predecessor_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES NOLS Stage-1 DC")


def patch_preflight(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = '    \'PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_EXACT_BINDING_V1\': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "AD030C6E4D1B9E934BD9E3380E7A91F3C8097842C7CB8CDDA804F14789C4E12B", "pbs_sha": "4E5C09AB22919300FD834EF9B820C906FB149C418E6CD4D7CA431D33C28299DE", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC-0001", "dc_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc", "dc_manifest_sha": "40BF4BBE256359762B1BDBCEE3CD6F0042EF83ADA207176B07D66DFECB73214F", "dc_attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_", "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR_V3"},\n}'
    entries = []
    for r in dc_records:
        obj = {
            "stage": 1,
            "job_kind": "DATACHECK",
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": EXP_V5_R1_UEL,
            "uel_sha": EXP_V5_R1_UEL_SHA,
            "manifest_sha": r["manifest_sha256"],
            "pbs_sha": r["pbs_sha256"],
            "queue": "entryq",
            "walltime_hours": r["walltime_hours"],
        }
        entries.append(f"    '{r['contract_id']}': {json.dumps(obj)},")
    repl = anchor[:-1] + "\n".join(entries) + "\n}"
    return replace_exact(src, anchor, repl, "preflight NOLS Stage-1 DC contracts")


def patch_guarded_ssh(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4V3EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C4_EXP5R1_SEVENHOLE_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    add_lines = []
    var_names = []
    for r in dc_records:
        v = r["ssh_guard_var"]
        var_names.append(v)
        inp_esc = r["deck_filename"].replace(".", "\\.")
        pbs_esc = r["pbs"].replace(".", "\\.")
        man_esc = Path(r["manifest_rel"]).name.replace(".", "\\.")
        add_lines.append(
            f"    {v} = ($RemotePath -match '^{r['run_dir']}/(?:preflight_package49_authorization\\.py|{inp_esc}|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        )
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh NOLS DC regexes")
    cond_old = " -or $isLaneBC4V3EqSolveUpload)"
    cond_new = " -or $isLaneBC4V3EqSolveUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh NOLS DC boolean check")


def main() -> int:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    dc_records: List[Dict[str, Any]] = []
    chain_plan: List[Dict[str, Any]] = []
    for pair in PACKAGE_SPECS:
        dc_meta = build_stage_dir(pair, is_dc=True)
        solve_meta = build_stage_dir(pair, is_dc=False, predecessor_dc_meta=dc_meta)
        dc_records.append(dc_meta)
        chain_plan.append({"key": pair["key"], "stage1_dc": dc_meta, "offline_stage2_solve": solve_meta})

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
        "schema": "METHOD_C_HOLD_EQ_NOLS_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-011",
        "live_controller_modified": False,
        "new_pbs_submitted": 0,
        "queue": "entryq",
        "route_target": "shortq (12h max)",
        "uel_preserved": {"filename": EXP_V5_R1_UEL, "sha256": EXP_V5_R1_UEL_SHA, "anchor_sha256": EXP_V5_R1_ANCHOR_SHA},
        "candidate_files": cand_files,
        "stage1_dc_contracts_registered": dc_records,
        "dc_then_solve_chain_plan": chain_plan,
        "offline_stage2_unregistered_until_dc_pass_and_stage2_review": [c["offline_stage2_solve"]["job_id"] for c in chain_plan],
    }
    sum_p = CAND_DIR / "CANDIDATE_SUMMARY.json"
    write_lf(sum_p, json.dumps(summary, indent=2) + "\n")
    print(f"NOLS_CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    for c in chain_plan:
        print(
            f"CHAIN {c['key']}: DC={c['stage1_dc']['job_id']} ({c['stage1_dc']['manifest_sha256'][:12]}) "
            f"SOLVE={c['offline_stage2_solve']['job_id']} ({c['offline_stage2_solve']['manifest_sha256'][:12]}) "
            f"deck_sha={c['stage1_dc']['deck_sha256_upper'][:12]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
