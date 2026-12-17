#!/usr/bin/env python3
"""Build isolated 3-file Stage-2 SOLVE controller candidate once Case 1 V7 & Case 4 V4 (EXP_V5_R2) DCs pass."""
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
STAGE1_SUMMARY_PATH = THIS_DIR / "controller_exp_v5_r2_c1_c4_dc_candidate/CANDIDATE_SUMMARY.json"
CAND_DIR = THIS_DIR / "controller_exp_v5_r2_c1_c4_stage2_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

sha256_upper = _R2P.sha256_upper
write_lf = _R2P.write_lf
replace_exact = _R2P.replace_exact

META_MAP = {
    "P0_CASE1_V7_R2_HOLD": "project_coordination/p0_c1_v7_r2_eq_stage1_terminal_receipt.json",
    "P2_CASE4_V4_R2_HOLD": "project_coordination/p2_c4_v4_r2_eq_stage1_terminal_receipt.json",
}


def build_records(coord_root: Path = REPO_ROOT) -> List[Dict[str, Any]]:
    s1 = json.loads(STAGE1_SUMMARY_PATH.read_text(encoding="utf-8"))
    records: List[Dict[str, Any]] = []
    for ch in s1["dc_then_solve_chain_plan"]:
        k = ch["key"]
        dc = ch["stage1_dc"]
        sv = ch["offline_stage2_solve"]
        rcpt_rel = META_MAP[k]
        rcpt_p = coord_root / rcpt_rel
        rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
        assert rcpt["contract_id"] == dc["contract_id"]
        assert rcpt["exit_status"] == 0 and rcpt["datacheck_complete"] is True
        records.append({
            **sv,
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
        })
    return records


def patch_trust_root(src: str, records: List[Dict[str, Any]]) -> str:
    const_adds = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in records)
    s = replace_exact(
        src,
        'LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1"\n',
        'LANE_B_P2_CASE4_7HOLE_V4_R2_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_ENTRYQ_DC_EXACT_BINDING_V1"\n' + const_adds,
        "trust_root C1/C4 R2 Stage-2 SOLVE constants",
    )
    entries = []
    for r in records:
        obj = {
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
            "uel_filename": r["uel_filename"],
            "uel_sha256": r["uel_sha256"],
            "uel_anchor_sha256": r["uel_anchor_sha256"],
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
    anchor = '            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n},\n}'
    repl = '            "attempt_prefix": "pk_c4_exp5r2_sevenhole_donor_v4_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n},\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, anchor, repl, "trust_root G0_PROFILES C1/C4 R2 Stage-2 SOLVE")


def patch_preflight(src: str, records: List[Dict[str, Any]]) -> str:
    dc_anchor_tail = '"job": "PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC"'
    lines = src.splitlines()
    idx = next(i for i, ln in enumerate(lines) if dc_anchor_tail in ln)
    entries = []
    for r in records:
        obj = {
            "stage": 2,
            "job_kind": "SOLVE",
            "job": r["job_id"],
            "run_dir": r["run_dir"],
            "uel_file": r["uel_filename"],
            "uel_sha": r["uel_sha256"],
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
    lines[idx:idx + 1] = [lines[idx]] + entries
    return "\n".join(lines) + ("\n" if src.endswith("\n") else "")


def patch_guarded_ssh(src: str, records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4V4R2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc/(?:preflight_package49_authorization\\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V4\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC\\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    add_lines = []
    var_names = []
    for r in records:
        v = r["ssh_guard_var"]
        var_names.append(v)
        inp_esc = r["deck_filename"].replace(".", "\\.")
        uel_esc = r["uel_filename"].replace(".", "\\.")
        pbs_esc = r["pbs"].replace(".", "\\.")
        man_esc = Path(r["manifest_rel"]).name.replace(".", "\\.")
        add_lines.append(
            f"    {v} = ($RemotePath -match '^{r['run_dir']}/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|{inp_esc}|{uel_esc}|job_notifications\\.sh|n2_execution_guard\\.py|{pbs_esc}|{man_esc}|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        )
    s = replace_exact(src, anchor, anchor + "\n" + "\n".join(add_lines), "Invoke-GuardedSsh C1/C4 R2 Stage-2 regexes")
    cond_old = " -or $isLaneBC4V4R2EqDcUpload)"
    cond_new = " -or $isLaneBC4V4R2EqDcUpload -or " + " -or ".join(var_names) + ")"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh C1/C4 R2 Stage-2 boolean check")


def build_stage2_from_sources(
    trust_src: str, preflight_src: str, ssh_src: str, records: List[Dict[str, Any]], out_dir: Path
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    patches_dir = out_dir / "patches"
    patches_dir.mkdir(parents=True, exist_ok=True)
    specs = [
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, trust_src, lambda s: patch_trust_root(s, records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, preflight_src, lambda s: patch_preflight(s, records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, ssh_src, lambda s: patch_guarded_ssh(s, records)),
    ]
    cand_files = {}
    for name, live_p, before_txt, xform in specs:
        after_txt = xform(before_txt)
        cand_p = out_dir / name
        write_lf(cand_p, after_txt)
        patch_txt = "".join(difflib.unified_diff(
            before_txt.splitlines(keepends=True), after_txt.splitlines(keepends=True),
            fromfile=f"a/{live_p.relative_to(REPO_ROOT).as_posix()}",
            tofile=f"b/{live_p.relative_to(REPO_ROOT).as_posix()}",
        ))
        patch_p = patches_dir / f"{name}.patch"
        write_lf(patch_p, patch_txt)
        if name.endswith(".py"):
            py_compile.compile(str(cand_p), doraise=True)
        else:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cand_p}',[ref]$t,[ref]$e);if($e.Count -ne 0){{exit 1}}"],
                stdin=subprocess.DEVNULL, capture_output=True, check=True,
            )
        cand_files[name] = {
            "live_relpath": live_p.relative_to(REPO_ROOT).as_posix(),
            "candidate_relpath": cand_p.relative_to(REPO_ROOT).as_posix() if cand_p.is_relative_to(REPO_ROOT) else str(cand_p),
            "candidate_after_sha256": sha256_upper(cand_p),
            "patch_sha256": sha256_upper(patch_p),
        }
    summary = {"schema": "METHOD_C_EXP_V5_R2_C1_C4_STAGE2_CANDIDATE_V1", "candidate_files": cand_files, "stage2_solve_packages": records}
    write_lf(out_dir / "CANDIDATE_SUMMARY.json", json.dumps(summary, indent=2) + "\n")
    return summary


def main() -> int:
    records = build_records(REPO_ROOT)
    s = build_stage2_from_sources(
        LIVE_TRUST.read_text(encoding="utf-8").replace("\r\n", "\n"),
        LIVE_PREFLIGHT.read_text(encoding="utf-8").replace("\r\n", "\n"),
        LIVE_GUARDED_SSH.read_text(encoding="utf-8").replace("\r\n", "\n"),
        records,
        CAND_DIR,
    )
    print("EXP_V5_R2_C1_C4_STAGE2_CANDIDATE_BUILT", len(s["candidate_files"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
