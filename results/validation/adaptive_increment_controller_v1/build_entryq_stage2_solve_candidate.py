#!/usr/bin/env python3
"""Build isolated 3-file Stage-2 SOLVE controller candidate for passing entryq DCs (1429448 & 1429449)."""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path
import py_compile
import subprocess
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = THIS_DIR / "controller_entryq_stage2_solve_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"

EXP_V5_R1_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
EXP_V5_R1_UEL_SHA = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
EXP_V5_R1_ANCHOR_SHA = "4668DEFBD1526933F579FEDD738249AECDB662019293216A3D0B80C79824702F"


STAGE2_SPECS: List[Dict[str, Any]] = [
    {
        "trust_const": "LANE_B_P1_CASE2_ENTRYQ_SOLVE_CONTRACT_ID",
        "manifest_rel": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor_entryq/solve/M1_PK_C2_C00_EXP5R1_DONOR_EQ_MANIFEST.json",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
        "predecessor_const": "LANE_B_P1_CASE2_ENTRYQ_DC_CONTRACT_ID",
        "dc_contract_id": "PK_C2_C00_EXP5R1_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
        "dc_reservation_id": "RES-PK_C2_C00_EXP5R1_DONOR_EQ_DC-0001",
        "dc_job": "PK_C2_C00_EXP5R1_DONOR_EQ_DC",
        "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc",
        "dc_manifest_sha": "1F204CCC09CFE74522354EFD407A764E630950B99BFB130C07151854E0F8BF2B",
        "dc_attempt_prefix": "pk_c2_c00_exp5r1_donor_eq_dc_",
        "dc_pbs_job_id": "1429448.mmaster02",
        "dc_receipt_path": "project_coordination/p1_c2_eq_stage1_terminal_receipt.json",
        "ssh_guard_var": "$isLaneBC2EqSolveUpload",
    },
    {
        "trust_const": "LANE_B_P2_CASE4_7HOLE_ENTRYQ_SOLVE_CONTRACT_ID",
        "manifest_rel": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole_entryq/solve/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_MANIFEST.json",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
        "predecessor_const": "LANE_B_P2_CASE4_7HOLE_ENTRYQ_DC_CONTRACT_ID",
        "dc_contract_id": "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1",
        "dc_reservation_id": "RES-PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC-0001",
        "dc_job": "PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC",
        "dc_run_dir": "/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc",
        "dc_manifest_sha": "5A973A37318992D4F69EF79D14AF45EB7587A038A784D3DA76DE4188B2827335",
        "dc_attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_",
        "dc_pbs_job_id": "1429449.mmaster02",
        "dc_receipt_path": "project_coordination/p2_c4_eq_stage1_terminal_receipt.json",
        "ssh_guard_var": "$isLaneBC4EqSolveUpload",
    },
]


def sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def replace_exact(src: str, old: str, new: str, label: str) -> str:
    cnt = src.count(old)
    if cnt != 1:
        raise RuntimeError(f"Expected 1 occurrence for {label}, found {cnt}")
    return src.replace(old, new)


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for sp in STAGE2_SPECS:
        mpath = REPO_ROOT / sp["manifest_rel"]
        man = json.loads(mpath.read_text(encoding="utf-8"))
        j0 = man["jobs"][0]
        files = man["files"]
        rcpt_p = REPO_ROOT / sp["dc_receipt_path"]
        rcpt = json.loads(rcpt_p.read_text(encoding="utf-8"))
        records.append({
            **sp,
            "manifest_path": sp["manifest_rel"],
            "manifest_sha256": sha256_upper(mpath),
            "contract_id": man["g0_qualification_contract"],
            "technical_stage": man["technical_stage"],
            "campaign_id": man["campaign_id"],
            "stage": man["stage"],
            "stage_kind": man["stage_kind"],
            "job": j0["id"],
            "job_kind": j0["job_kind"],
            "execution_mode": j0["execution_mode"],
            "operation": man["operation_id"],
            "attempt_id": man["attempt_id"],
            "auth_id": man["auth_id"],
            "reservation_id": man["reservation_id"],
            "run_dir": man["remote_run_dir"],
            "pbs": j0["pbs"],
            "pbs_sha256": files[j0["pbs"]].upper(),
            "command": j0["command"],
            "command_sha256": j0["command_sha256"],
            "cb_exec_mode_sha256": files["cb_exec_mode_v3.txt"].upper(),
            "cb_attempt_auth_sha256": files["cb_attempt_auth_v1.txt"].upper(),
            "obst_txt_sha256": files["cb_obstacle_v1.txt"].upper(),
            "deck_filename": j0["input"],
            "deck_sha256": files[j0["input"]].upper(),
            "mesh_sha256": man["canonical_mesh_sha256"].upper(),
            "d_lb_digest": man["contract_summary"]["d_lb_digest"],
            "conn_digest": man["contract_summary"]["conn_digest"],
            "nphys": man["nphys"],
            "nnode": man["nnode"],
            "walltime_hours": j0["walltime_hours"],
            "dc_receipt_sha256": rcpt["receipt_sha256"],
        })
    return records


def patch_trust_root(src: str, records: List[Dict[str, Any]]) -> str:
    const_anchor = 'LANE_B_P2_CASE4_7HOLE_ENTRYQ_DC_CONTRACT_ID = "PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1"\n'
    const_add = "".join(f'{r["trust_const"]} = "{r["contract_id"]}"\n' for r in records)
    s = replace_exact(src, const_anchor, const_anchor + const_add, "trust root solve constants")

    entries = []
    for r in records:
        d = {
            "contract_id": r["contract_id"],
            "manifest_sha256": r["manifest_sha256"],
            "technical_stage": r["technical_stage"],
            "campaign_id": r["campaign_id"],
            "stage": r["stage"],
            "stage_kind": r["stage_kind"],
            "job": r["job"],
            "job_kind": r["job_kind"],
            "execution_mode": r["execution_mode"],
            "operation": r["operation"],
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
            "deck_sha256": r["deck_sha256"],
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
        ej = json.dumps(d, indent=8)
        ind = "\n".join("    " + ln if ln else ln for ln in ej.splitlines())
        entries.append(f'    {r["trust_const"]}: {ind.lstrip()},')

    prof_anchor = '            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n    },\n}'
    prof_new = '            "attempt_prefix": "pk_c4_exp5r1_sevenhole_donor_eq_dc_",\n            "abaqus_mode_flag": "datacheck"\n    },\n' + "\n".join(entries) + "\n}"
    return replace_exact(s, prof_anchor, prof_new, "trust root G0_PROFILES solve")


def patch_preflight(src: str, records: List[Dict[str, Any]]) -> str:
    anchor = "    'PK_C4_EXP5R1_SEVENHOLE_DONOR_ENTRYQ_DC_EXACT_BINDING_V1':"
    idx = src.find(anchor)
    if idx < 0:
        raise RuntimeError("Missing P2 _EQ_DC anchor in preflight")
    end_idx = src.find("\n}", idx)
    if end_idx < 0:
        raise RuntimeError("Missing end brace after P2 _EQ_DC")

    add_lines = []
    for r in records:
        pf = {
            "stage": r["stage"],
            "job_kind": r["job_kind"],
            "job": r["job"],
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
        add_lines.append(f"    {r['contract_id']!r}: {json.dumps(pf)},")
    return src[:end_idx] + "\n" + "\n".join(add_lines) + src[end_idx:]


def patch_guarded_ssh(src: str, records: List[Dict[str, Any]]) -> str:
    anchor = "    $isLaneBC4EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc/(?:preflight_package49_authorization\\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')\n"
    new_vars = []
    gnames = []
    for r in records:
        allowed = [
            r"preflight_package49_authorization\.py",
            r"g0_stage1_terminal_receipt\.json",
            r["deck_filename"].replace(".", r"\."),
            r"f42_mixed_uel_committed_obstacle_exp_v5_r1\.for",
            r"job_notifications\.sh",
            r"n2_execution_guard\.py",
            r["pbs"].replace(".", r"\."),
            Path(r["manifest_path"]).name.replace(".", r"\."),
            r"cb_exec_mode_v3\.(?:txt|sha256)",
            r"cb_attempt_auth_v1\.(?:txt|sha256)",
            r"cb_obstacle_v1\.(?:txt|sha256)",
        ]
        vname = r["ssh_guard_var"]
        gnames.append(vname)
        new_vars.append(f"    {vname} = ($RemotePath -match '^{r['run_dir']}/(?:{'|'.join(allowed)})$')")

    s = replace_exact(src, anchor, anchor + "\n".join(new_vars) + "\n", "Invoke-GuardedSsh Stage-2 EQ regexes")
    cond_old = "-or $isLaneBC4EqDcUpload) -"
    cond_new = "-or $isLaneBC4EqDcUpload -or " + " -or ".join(gnames) + ") -"
    return replace_exact(s, cond_old, cond_new, "Invoke-GuardedSsh Stage-2 EQ condition")


def build_candidate() -> Dict[str, Any]:
    records = build_records()
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    pdir = CAND_DIR / "patches"
    pdir.mkdir(parents=True, exist_ok=True)

    specs = [
        ("exp_v5_g0_patch_trust_root.py", LIVE_TRUST, lambda s: patch_trust_root(s, records)),
        ("preflight_package49_authorization.py", LIVE_PREFLIGHT, lambda s: patch_preflight(s, records)),
        ("Invoke-GuardedSsh.ps1", LIVE_GUARDED_SSH, lambda s: patch_guarded_ssh(s, records)),
    ]

    cfiles = {}
    for fname, live_p, fn in specs:
        live_txt = live_p.read_text(encoding="utf-8").replace("\r\n", "\n")
        cand_txt = fn(live_txt).replace("\r\n", "\n")
        cp = CAND_DIR / fname
        cp.write_bytes(cand_txt.encode("utf-8"))
        if fname.endswith(".py"):
            py_compile.compile(str(cp), doraise=True)
        else:
            ps_cmd = f"$err=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{cp}',[ref]$null,[ref]$err);if($err -and $err.Count -gt 0){{exit 1}}"
            proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            if proc.returncode != 0:
                raise RuntimeError(f"PS1 AST error in {fname}")
        diff = "".join(difflib.unified_diff(
            live_txt.splitlines(keepends=True), cand_txt.splitlines(keepends=True),
            fromfile=f"a/{live_p.relative_to(REPO_ROOT).as_posix()}",
            tofile=f"b/{live_p.relative_to(REPO_ROOT).as_posix()}",
        ))
        pp = pdir / f"{fname}.patch"
        pp.write_bytes(diff.encode("utf-8"))
        cfiles[fname] = {
            "live_relpath": live_p.relative_to(REPO_ROOT).as_posix(),
            "live_before_sha256": sha256_upper(live_p),
            "candidate_relpath": cp.relative_to(REPO_ROOT).as_posix(),
            "candidate_after_sha256": sha256_upper(cp),
            "patch_relpath": pp.relative_to(REPO_ROOT).as_posix(),
            "patch_sha256": sha256_upper(pp),
        }

    summary = {
        "schema": "METHOD_C_ENTRYQ_STAGE2_SOLVE_CANDIDATE_V1",
        "owner_authorization": "2026-12-17 06:27 CET Option A same-day Stage-2 advancement for passing DATACHECKs pending bridge APPROVE",
        "live_controller_modified": False,
        "blocked_failed_dc": "PK_EXP5R1_PATCH_RESTART_V1_EQ_DC (1429447.mmaster02 Exit_status=1: Abaqus ERROR INDICATOR OUTPUT IS NOT AVAILABLE IN A RESTART ANALYSIS) -> G0 Restart Stage-2 SOLVE remains UNREGISTERED/BLOCKED",
        "candidate_files": cfiles,
        "stage2_solve_packages": [
            {
                k: r[k]
                for k in (
                    "contract_id", "job", "pbs", "run_dir", "reservation_id", "walltime_hours",
                    "manifest_path", "manifest_sha256", "pbs_sha256", "dc_pbs_job_id",
                    "dc_contract_id", "dc_receipt_path", "dc_receipt_sha256", "command", "command_sha256",
                )
            }
            for r in records
        ],
    }
    sp = CAND_DIR / "CANDIDATE_SUMMARY.json"
    sp.write_bytes((json.dumps(summary, indent=2) + "\n").encode("utf-8"))
    print("STAGE2_CANDIDATE_BUILT_OK sha256=" + sha256_upper(sp))
    return summary


if __name__ == "__main__":
    build_candidate()
