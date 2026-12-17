#!/usr/bin/env python3
"""Build isolated 3-file Stage-1 DC controller candidate for:
  1. Case 4 Seven-Hole V5 pre-peak donor DC (PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC, 1h, entryq)
  2. Case 2 Cycle-1 early-load nonmatching receiver DC (PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC, 1h, entryq)

Zero live controller edits; 0 new PBS submissions; offline Stage-2 SOLVE packages
remain unregistered until Stage-1 DC PASS and subsequent bridge authorization.
"""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import subprocess
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_exp_v5_r2_c4_v5_and_c2_c01_dc_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

sha256_upper = _R2P.sha256_upper
write_lf = _R2P.write_lf
replace_exact = _R2P.replace_exact


def patch_trust_root(src: str, dc_records: List[Dict[str, Any]]) -> str:
    const_adds = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in dc_records)
    anchor_const = 'LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_SOLVE_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1"\n'
    s = replace_exact(src, anchor_const, anchor_const + const_adds, "trust_root C4 V5 / C2 C01 DC constants")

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
    anchor_prof = '            "predecessor_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n}'
    repl_prof = '            "predecessor_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1",\n            "abaqus_mode_flag": "interactive"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor_prof, repl_prof, "trust_root G0_PROFILES C4 V5 / C2 C01 DC")


def patch_preflight(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = '    \'PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_EXACT_BINDING_V1\': {"stage": 2, "job_kind": "SOLVE", "job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for", "uel_sha": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35", "manifest_sha": "9C7788082085676CADEDB21221EE0F8F5D7C8AC79704FFD18563E50D51C4A683", "pbs_sha": "58E541C8DF2703AF822CEBBDC8DBA9DFADFF3A17A5C8EBBC4C6643BDE3C72BE8", "queue": "entryq", "walltime_hours": 4, "dc_contract_id": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1", "dc_reservation_id": "RES-PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC-0001", "dc_job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC", "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc", "dc_manifest_sha": "249E4EDC5E6CC21FE03CD51911A7AC7E0E1460836F8669F1EC43F370138B3CF1", "dc_attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_", "deck_heading": "EXP_V5_R2 Method C PK_C4_EXP5R2_SEVENHOLE_DONOR_V4"},\n}'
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
    return replace_exact(src, anchor, repl, "preflight C4 V5 / C2 C01 DC")


def patch_guarded_ssh(src: str, dc_records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4V4R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C4_EXP5R2_SEVENHOLE_DONOR_V4\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ\\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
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
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh C4 V5 / C2 C01 DC regexes")
    cond_old = " -or $isLaneBC4V4R2EqSolveUpload)"
    cond_new = " -or $isLaneBC4V4R2EqSolveUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh C4 V5 / C2 C01 DC boolean check")


def main() -> int:
    c4_sum = json.loads((PKG_BASE / "P2_case4_exp5_r2_seven_hole_v5_entryq/PACKAGE_BUILD_SUMMARY.json").read_text(encoding="utf-8"))
    c2_rep = json.loads((THIS_DIR / "CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json").read_text(encoding="utf-8"))

    c4_dc = c4_sum["stage1_dc"]
    c4_sv = c4_sum["offline_stage2_solve"]
    c2_dc = c2_rep["track_a_1429595_inc190_causal_cycle1"]["abaqus_cycle1_packages"]["dc"]
    c2_sv = c2_rep["track_a_1429595_inc190_causal_cycle1"]["abaqus_cycle1_packages"]["solve"]

    dc_records = [c4_dc, c2_dc]
    chain_plan = [
        {"key": "P2_CASE4_V5_R2_HOLD", "stage1_dc": c4_dc, "offline_stage2_solve": c4_sv},
        {"key": "P1_CASE2_C01_EARLY_U0055_R2", "stage1_dc": c2_dc, "offline_stage2_solve": c2_sv},
    ]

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
        "schema": "METHOD_C_EXP_V5_R2_C4_V5_AND_C2_C01_STAGE1_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-017",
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
    print(f"C4_V5_AND_C2_C01_CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
