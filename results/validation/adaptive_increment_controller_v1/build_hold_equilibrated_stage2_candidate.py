#!/usr/bin/env python3
"""Build isolated 3-file Stage-2 SOLVE controller candidate for the 3 passing hold-eq DCs (1429495-1429497)."""
from __future__ import annotations

import difflib
import importlib.util
import json
from pathlib import Path
import py_compile
import subprocess
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
STAGE1_SUMMARY_PATH = THIS_DIR / "controller_hold_eq_stage1_candidate/CANDIDATE_SUMMARY.json"
CAND_DIR = THIS_DIR / "controller_hold_eq_stage2_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

_R_SPEC = importlib.util.spec_from_file_location("build_entryq_reroute_candidate", THIS_DIR / "build_entryq_reroute_candidate.py")
_R = importlib.util.module_from_spec(_R_SPEC)
assert _R_SPEC.loader is not None
_R_SPEC.loader.exec_module(_R)

sha256_upper = _R.sha256_upper
write_lf = _R.write_lf
replace_exact = _R.replace_exact
EXP_V5_R1_UEL = _R.EXP_V5_R1_UEL
EXP_V5_R1_UEL_SHA = _R.EXP_V5_R1_UEL_SHA
EXP_V5_R1_ANCHOR_SHA = _R.EXP_V5_R1_ANCHOR_SHA

META_MAP = {
    "P0_CASE1_V6_HOLD": (
        "P0_C1_R1_V6_ENTRYQ_SOLVE_CONTRACT_ID",
        "project_coordination/p0_c1_v6_eq_stage1_terminal_receipt.json",
        "1429495.mmaster02",
        "$isP0C1V6EqSolveUpload",
    ),
    "P1_CASE2_V3_HOLD": (
        "LANE_B_P1_CASE2_V3_ENTRYQ_SOLVE_CONTRACT_ID",
        "project_coordination/p1_c2_v3_eq_stage1_terminal_receipt.json",
        "1429496.mmaster02",
        "$isLaneBC2V3EqSolveUpload",
    ),
    "P2_CASE4_V3_HOLD": (
        "LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_SOLVE_CONTRACT_ID",
        "project_coordination/p2_c4_v3_eq_stage1_terminal_receipt.json",
        "1429497.mmaster02",
        "$isLaneBC4V3EqSolveUpload",
    ),
}


def build_records() -> List[Dict[str, Any]]:
    s1 = json.loads(STAGE1_SUMMARY_PATH.read_text(encoding="utf-8"))
    records: List[Dict[str, Any]] = []
    for ch in s1["dc_then_solve_chain_plan"]:
        k = ch["key"]
        dc = ch["stage1_dc"]
        sv = ch["offline_stage2_solve"]
        tconst, rcpt_rel, expected_pbs, ssh_var = META_MAP[k]
        rcpt_p = REPO_ROOT / rcpt_rel
        rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
        assert rcpt["pbs_job_id"] == expected_pbs, f"Receipt PBS mismatch for {k}"
        assert rcpt["contract_id"] == dc["contract_id"]
        assert rcpt["exit_status"] == 0 and rcpt["datacheck_complete"] is True
        records.append({
            **sv,
            "trust_const": tconst,
            "dc_contract_id": dc["contract_id"],
            "dc_reservation_id": dc["reservation_id"],
            "dc_job": dc["job_id"],
            "dc_run_dir": dc["run_dir"],
            "dc_manifest_sha": dc["manifest_sha256"],
            "dc_attempt_prefix": dc["attempt_prefix"],
            "dc_pbs_job_id": rcpt["pbs_job_id"],
            "dc_receipt_path": rcpt_rel,
            "dc_receipt_sha256": sha256_upper(rcpt_p),
            "dc_receipt_canonical_sha256": rcpt["receipt_sha256"],
            "ssh_guard_var": ssh_var,
        })
    return records


def patch_trust_root(src: str, records: List[Dict[str, Any]]) -> str:
    const_adds = "\n".join(f'{r["trust_const"]} = "{r["contract_id"]}"' for r in records)
    s = replace_exact(
        src,
        'LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1"',
        'LANE_B_P2_CASE4_7HOLE_V3_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root Hold-Eq Stage-2 SOLVE constants",
    )
    entries = []
    for r in records:
        obj: Dict[str, Any] = {
            "contract_id": r["contract_id"],
            "manifest_sha256": r["manifest_sha256"],
            "technical_stage": r["technical_stage"],
            "campaign_id": r["campaign_id"],
            "stage": 2,
            "stage_kind": r["stage_kind"],
            "job": r["job_id"],
            "job_kind": "SOLVE",
            "execution_mode": "SOLVE",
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
            "predecessor_job": r["dc_job"],
            "predecessor_contract_id": r["dc_contract_id"],
            "abaqus_mode_flag": "interactive",
        }
        entries.append(f"    {r['trust_const']}: {json.dumps(obj, indent=12)},")

    anchor = '            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n},\n}'
    repl = '            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_v3_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES Hold-Eq Stage-2 SOLVE")


def patch_preflight(src: str, records: List[Dict[str, Any]]) -> str:
    anchor = '    \'PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_ENTRYQ_DC_EXACT_BINDING_V1\': {"stage": 1, "job_kind": "DATACHECK", "job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC", "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc", "uel_file": "f42_mixed_uel_committed_obstacle_exp_v5_r1.for", "uel_sha": "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120", "manifest_sha": "40BF4BBE256359762B1BDBCEE3CD6F0042EF83ADA207176B07D66DFECB73214F", "pbs_sha": "FF6B3C3FCE00BFEAAE2EFD3660C7B39BDCA722E9F4B76BD205F45BD6AEB4CF07", "queue": "entryq", "walltime_hours": 1},\n}'
    entries = []
    for r in records:
        obj = {
            "stage": 2,
            "job_kind": "SOLVE",
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": EXP_V5_R1_UEL,
            "uel_sha": EXP_V5_R1_UEL_SHA,
            "manifest_sha": r["manifest_sha256"],
            "pbs_sha": r["pbs_sha256"],
            "queue": "entryq",
            "walltime_hours": r["walltime_hours"],
            "dc_contract_id": r["dc_contract_id"],
            "dc_reservation_id": r["dc_reservation_id"],
            "dc_job": r["dc_job"],
            "dc_run_dir": r["dc_run_dir"],
            "dc_manifest_sha": r["dc_manifest_sha"],
            "dc_attempt_prefix": r["dc_attempt_prefix"],
            "deck_heading": r["deck_heading"],
        }
        entries.append(f"    '{r['contract_id']}': {json.dumps(obj)},")
    repl = anchor[:-1] + "\n".join(entries) + "\n}"
    return replace_exact(src, anchor, repl, "preflight Hold-Eq Stage-2 SOLVE contracts")


def patch_guarded_ssh(src: str, records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4V3EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc/(?:preflight_package49_authorization\\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    add_lines = []
    var_names = []
    for r in records:
        v = r["ssh_guard_var"]
        var_names.append(v)
        inp_esc = r["deck_filename"].replace(".", "\\.")
        pbs_esc = r["pbs"].replace(".", "\\.")
        man_esc = Path(r["manifest_rel"]).name.replace(".", "\\.")
        add_lines.append(
            f"    {v} = ($RemotePath -match '^{r['run_dir']}/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|{inp_esc}|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        )
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh Hold-Eq Stage-2 SOLVE regexes")
    cond_old = " -or $isLaneBC4V3EqDcUpload)"
    cond_new = " -or $isLaneBC4V3EqDcUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh Hold-Eq Stage-2 boolean check")


def main() -> int:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    patches_dir = CAND_DIR / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)

    records = build_records()
    specs = [
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root(s, records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight(s, records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh(s, records)),
    ]

    cand_files = {}
    for name, live_p, xform in specs:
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
                ["powershell", "-NoProfile", "-Command", f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"],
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
        "schema": "METHOD_C_HOLD_EQUILIBRATED_STAGE2_SOLVE_CANDIDATE_V1",
        "prior_review_handoff": "HND-C22R-ADAPTINC-ENTRYQ-20261217-009",
        "live_controller_modified_beyond_stage1_dc_deploy": False,
        "candidate_files": cand_files,
        "stage2_solve_packages": records,
    }
    sum_p = CAND_DIR / "CANDIDATE_SUMMARY.json"
    write_lf(sum_p, json.dumps(summary, indent=2) + "\n")
    print(f"HOLD_EQ_STAGE2_CANDIDATE_SUMMARY_SHA256={sha256_upper(sum_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
