#!/usr/bin/env python3
"""Build isolated 2-file scripts/hpc Stage-1 DATACHECK controller candidate for Lane B (0 live edits, 0 PBS)."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import py_compile
import sys
from typing import Any, Dict, List

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
CAND_DIR = THIS_DIR / "controller_lane_b_stage1_dc_candidate"

LIVE_TRUST = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
LIVE_PREFLIGHT = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
LIVE_GUARDED_SSH = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
LIVE_GATE = REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"
UNCHANGED_LIVE_FILES = [
    "scripts/hpc/Submit-Mode1Batch.ps1",
    "scripts/hpc/mode1_execution_gate.py",
    "scripts/hpc/Invoke-Mode1Execution.ps1",
]

STAGE1_PACKAGES = [
    {
        "const_name": "LANE_B_G0_RESTART_DC_CONTRACT_ID",
        "manifest_rel": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
        "deck_heading": "EXP_V5_R1 Restart Continuation PK_EXP5R1_PATCH_RESTART_V1 from STEP=1, INC=1",
        "oldjob": "PK_EXP5R1_PATCH_EQ_Q1",
    },
    {
        "const_name": "LANE_B_P1_CASE2_DC_CONTRACT_ID",
        "manifest_rel": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST.json",
        "deck_heading": "EXP_V5_R1 Method C PK_C2_C00_EXP5R1_DONOR",
        "oldjob": None,
    },
    {
        "const_name": "LANE_B_P2_CASE4_7HOLE_DC_CONTRACT_ID",
        "manifest_rel": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST.json",
        "deck_heading": "EXP_V5_R1 Method C PK_C4_EXP5R1_SEVENHOLE_DONOR",
        "oldjob": None,
    },
]


def sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_candidate() -> Dict[str, Any]:
    CAND_DIR.mkdir(parents=True, exist_ok=True)
    trust_src = LIVE_TRUST.read_text(encoding="utf-8")
    preflight_src = LIVE_PREFLIGHT.read_text(encoding="utf-8")

    trust_const_lines: List[str] = []
    trust_profile_blocks: List[str] = []
    preflight_blocks: List[str] = []
    pkg_records: List[Dict[str, Any]] = []

    for item in STAGE1_PACKAGES:
        mpath = REPO_ROOT / item["manifest_rel"]
        man = json.loads(mpath.read_text(encoding="utf-8"))
        job = man["jobs"][0]
        csum = man["contract_summary"]
        cid = man["g0_qualification_contract"]
        m_sha = sha256_upper(mpath)
        files = man["files"]

        trust_const_lines.append(f'{item["const_name"]} = "{cid}"')
        oldjob_entry = f'        "oldjob": "{item["oldjob"]}",\n' if item["oldjob"] else ""
        trust_profile_blocks.append(
            f'    {item["const_name"]}: {{\n'
            f'        "contract_id": {item["const_name"]},\n'
            f'        "manifest_sha256": "{m_sha}",\n'
            f'        "technical_stage": "{man["technical_stage"]}",\n'
            f'        "campaign_id": "{man["campaign_id"]}",\n'
            f'        "stage": 1,\n'
            f'        "stage_kind": "{man["stage_kind"]}",\n'
            f'        "job": "{job["id"]}",\n'
            f'        "job_kind": "DATACHECK",\n'
            f'        "execution_mode": "DATACHECK",\n'
            f'        "operation": "{man["operation_id"]}",\n'
            f'        "attempt_id": "{man["attempt_id"]}",\n'
            f'        "auth_id": "{man["auth_id"]}",\n'
            f'        "reservation_id": "{man["reservation_id"]}",\n'
            f'        "run_dir": "{man["remote_run_dir"]}",\n'
            f'        "pbs": "{job["pbs"]}",\n'
            f'        "pbs_sha256": "{files[job["pbs"]].upper()}",\n'
            f'        "command": {job["command"]!r},\n'
            f'        "cb_exec_mode_sha256": "{files["cb_exec_mode_v3.txt"].upper()}",\n'
            f'        "cb_attempt_auth_sha256": "{files["cb_attempt_auth_v1.txt"].upper()}",\n'
            f'        "uel_filename": EXP_V5_R1_FILENAME,\n'
            f'        "uel_sha256": EXP_V5_R1_UEL_SHA,\n'
            f'        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,\n'
            f'        "deck_filename": "{job["input"]}",\n'
            f'        "deck_sha256": "{files[job["input"]].upper()}",\n'
            f'        "deck_heading": "{item["deck_heading"]}",\n'
            f'        "mesh_sha256": "{csum["mesh_sha256"]}",\n'
            f'        "d_lb_digest": "{csum["d_lb_digest"]}",\n'
            f'        "conn_digest": "{csum["conn_digest"]}",\n'
            f'        "nphys": {int(csum["nphys"])},\n'
            f'        "nnode": {int(csum["nnode"])},\n'
            f'        "walltime_hours": {int(job["walltime_hours"])},\n'
            f'        "obst_txt_sha256": "{files["cb_obstacle_v1.txt"].upper()}",\n'
            f'        "attempt_prefix": "{job["id"].lower()}_",\n'
            f'        "abaqus_mode_flag": "datacheck",\n'
            f'{oldjob_entry}'
            f'    }},'
        )
        preflight_blocks.append(
            f"    '{cid}': {{\n"
            f"        'stage': 1, 'job_kind': 'DATACHECK', 'job': '{job['id']}',\n"
            f"        'run_dir': '{man['remote_run_dir']}',\n"
            f"        'uel_file': '{job['user_subroutine']}',\n"
            f"        'uel_sha': '{man['uel_sha256']}',\n"
            f"        'manifest_sha': '{m_sha}',\n"
            f"        'pbs_sha': '{files[job['pbs']].upper()}',\n"
            f"    }},"
        )
        pkg_records.append({
            "contract_id": cid,
            "job": job["id"],
            "manifest_rel": item["manifest_rel"],
            "manifest_sha256": m_sha,
            "pbs_sha256": files[job["pbs"]].upper(),
            "deck_sha256": files[job["input"]].upper(),
            "controller_entrypoint": man["controller_entrypoint"],
        })

    # Patch isolated copy of exp_v5_g0_patch_trust_root.py
    anchor_const = 'P0_C1_R1_V4_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1"'
    assert anchor_const in trust_src
    trust_new = trust_src.replace(
        anchor_const,
        anchor_const + "\n" + "\n".join(trust_const_lines),
        1,
    )
    anchor_prof_end = '        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,\n        "abaqus_mode_flag": "interactive",\n    },\n}'
    assert anchor_prof_end in trust_new
    trust_new = trust_new.replace(
        anchor_prof_end,
        '        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,\n        "abaqus_mode_flag": "interactive",\n    },\n'
        + "\n".join(trust_profile_blocks)
        + "\n}",
        1,
    )
    anchor_abq = "        f'abaqus job={prof[\"job\"]} input=\"{prof[\"deck_filename\"]}\" user=\"{prof[\"uel_filename\"]}\" cpus=1 memory=\"16 gb\"',"
    assert anchor_abq in trust_new
    trust_new = trust_new.replace(
        anchor_abq,
        '        f\'abaqus job={prof["job"]} input="{prof["deck_filename"]}"\' + (f\' oldjob="{prof["oldjob"]}"\' if prof.get("oldjob") else \'\') + f\' user="{prof["uel_filename"]}" cpus=1 memory="16 gb"\',',
        1,
    )

    # Patch isolated copy of preflight_package49_authorization.py
    anchor_pf = "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',\n    },\n}"
    assert anchor_pf in preflight_src
    preflight_new = preflight_src.replace(
        anchor_pf,
        "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',\n    },\n"
        + "\n".join(preflight_blocks)
        + "\n}",
        1,
    )

    # Patch isolated copy of Invoke-GuardedSsh.ps1 with the exact 3 Stage-1 DC scratchtemp upload allowlists
    ssh_src = LIVE_GUARDED_SSH.read_text(encoding="utf-8")
    ssh_anchor_1 = "$isP0C1V4SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V4\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    assert ssh_anchor_1 in ssh_src
    ssh_add = (
        ssh_anchor_1
        + "\n    $isLaneBRestartV1DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_dc/(?:preflight_package49_authorization\\.py|PK_EXP5R1_PATCH_RESTART_V1\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_EXP5R1_PATCH_RESTART_V1_DC\\.pbs|M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        + "\n    $isLaneBC2DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_dc/(?:preflight_package49_authorization\\.py|PK_C2_C00_EXP5R1_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C2_C00_EXP5R1_DONOR_DC\\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
        + "\n    $isLaneBC4DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc/(?:preflight_package49_authorization\\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC\\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    )
    ssh_new = ssh_src.replace(ssh_anchor_1, ssh_add, 1)
    ssh_anchor_2 = "-or $isP0C1V4SolveUpload) -or"
    assert ssh_anchor_2 in ssh_new
    ssh_new = ssh_new.replace(
        ssh_anchor_2,
        "-or $isP0C1V4SolveUpload -or $isLaneBRestartV1DcUpload -or $isLaneBC2DcUpload -or $isLaneBC4DcUpload) -or",
        1,
    )

    cand_trust = CAND_DIR / "exp_v5_g0_patch_trust_root.py"
    cand_preflight = CAND_DIR / "preflight_package49_authorization.py"
    cand_ssh = CAND_DIR / "Invoke-GuardedSsh.ps1"
    cand_trust.write_text(trust_new, encoding="utf-8")
    cand_preflight.write_text(preflight_new, encoding="utf-8")
    cand_ssh.write_bytes(ssh_new.replace("\r\n", "\n").encode("utf-8"))
    py_compile.compile(str(cand_trust), doraise=True)
    py_compile.compile(str(cand_preflight), doraise=True)

    # Write unified patches
    trust_patch = "".join(
        difflib.unified_diff(
            trust_src.splitlines(keepends=True),
            trust_new.splitlines(keepends=True),
            fromfile="a/scripts/hpc/exp_v5_g0_patch_trust_root.py",
            tofile="b/scripts/hpc/exp_v5_g0_patch_trust_root.py",
        )
    )
    pf_patch = "".join(
        difflib.unified_diff(
            preflight_src.splitlines(keepends=True),
            preflight_new.splitlines(keepends=True),
            fromfile="a/scripts/hpc/preflight_package49_authorization.py",
            tofile="b/scripts/hpc/preflight_package49_authorization.py",
        )
    )
    ssh_patch = "".join(
        difflib.unified_diff(
            ssh_src.splitlines(keepends=True),
            ssh_new.splitlines(keepends=True),
            fromfile="a/.agents/scripts/Invoke-GuardedSsh.ps1",
            tofile="b/.agents/scripts/Invoke-GuardedSsh.ps1",
        )
    )
    (CAND_DIR / "exp_v5_g0_patch_trust_root.py.patch").write_text(trust_patch, encoding="utf-8")
    (CAND_DIR / "preflight_package49_authorization.py.patch").write_text(pf_patch, encoding="utf-8")
    (CAND_DIR / "Invoke-GuardedSsh.ps1.patch").write_text(ssh_patch, encoding="utf-8")

    # End-to-end shadow validation: candidate ACCEPTS all 3 new Stage-1 DC manifests through BOTH
    # trust-root AND REAL mode1_execution_gate.validate_manifest + LF-only PBS check,
    # while live scripts/hpc/ REJECTS all 3 new manifests (unmodified live protection).
    live_mod = _load_module("live_g0_trust_check", LIVE_TRUST)
    cand_mod = _load_module("cand_g0_trust_check", cand_trust)
    cand_pf_mod = _load_module("cand_pf_check", cand_preflight)
    if str(LIVE_GATE.parent) not in sys.path:
        sys.path.insert(0, str(LIVE_GATE.parent))
    gate_mod = _load_module("live_mode1_gate_check", LIVE_GATE)

    validation_results: Dict[str, Any] = {
        "new_stage1_dc_manifests": {},
        "mode1_execution_gate_validate_manifest": {},
        "pbs_lf_only_verified": {},
        "backward_compat": {},
        "live_rejection": {},
    }
    orig_gate_g0 = gate_mod.g0exp5
    try:
        gate_mod.g0exp5 = cand_mod
        for item in STAGE1_PACKAGES:
            mpath = REPO_ROOT / item["manifest_rel"]
            man = json.loads(mpath.read_text(encoding="utf-8"))
            job = man["jobs"][0]
            pbs_bytes = (mpath.parent / job["pbs"]).read_bytes()
            assert b"\r" not in pbs_bytes, f"CRLF detected in {job['pbs']}!"
            prof = cand_mod.validate_g0_manifest(man, man["files"], job, mpath)
            cid = prof["contract_id"]
            assert cid in cand_pf_mod.G0_EXP5_PREFLIGHT_PROFILES
            assert cand_pf_mod.G0_EXP5_PREFLIGHT_PROFILES[cid]["manifest_sha"] == prof["manifest_sha256"]
            assert cand_pf_mod.G0_EXP5_PREFLIGHT_PROFILES[cid]["pbs_sha"] == prof["pbs_sha256"]
            # Real mode1_execution_gate.validate_manifest check (catches missing acceptance/purpose/etc.)
            v_batch, v_dig, _ = gate_mod.validate_manifest(mpath, root=REPO_ROOT)
            assert v_dig.upper() == prof["manifest_sha256"]
            assert v_batch.get("acceptance") and v_batch["jobs"][0].get("purpose")
            validation_results["new_stage1_dc_manifests"][cid] = {"validated": True, "job": prof["job"], "stage": prof["stage"]}
            validation_results["mode1_execution_gate_validate_manifest"][cid] = True
            validation_results["pbs_lf_only_verified"][cid] = True

            rejected_live = False
            try:
                live_mod.validate_g0_manifest(man, man["files"], job, mpath)
            except ValueError:
                rejected_live = True
            assert rejected_live, f"Live controller unexpectedly accepted unregistered manifest {cid}!"
            validation_results["live_rejection"][cid] = True
    finally:
        gate_mod.g0exp5 = orig_gate_g0

    # Backward compatibility on historical G0 R1 DC manifest
    g0_dc_m = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
    g0_man = json.loads(g0_dc_m.read_text(encoding="utf-8"))
    g0_prof = cand_mod.validate_g0_manifest(g0_man, g0_man["files"], g0_man["jobs"][0], g0_dc_m)
    validation_results["backward_compat"][g0_prof["contract_id"]] = True

    summary = {
        "schema": "LANE_B_STAGE1_DATACHECK_CONTROLLER_CANDIDATE_V11_R1",
        "deployment_status": "ISOLATED_NON_EXECUTABLE_CANDIDATE_NOT_DEPLOYED_LIVE",
        "base_live_controller_version": "V10R4_R2_DEPLOYED",
        "stage2_solve_authorized": False,
        "direct_qsub_prohibited": True,
        "required_entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
        "changed_files_count": 3,
        "unchanged_live_files_count": len(UNCHANGED_LIVE_FILES),
        "changed_files": [
            {
                "target": "scripts/hpc/exp_v5_g0_patch_trust_root.py",
                "before_live_sha256": sha256_upper(LIVE_TRUST),
                "after_candidate_sha256": sha256_upper(cand_trust),
                "candidate_path": str(cand_trust.relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_path": str((CAND_DIR / "exp_v5_g0_patch_trust_root.py.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_sha256": sha256_upper(CAND_DIR / "exp_v5_g0_patch_trust_root.py.patch"),
            },
            {
                "target": "scripts/hpc/preflight_package49_authorization.py",
                "before_live_sha256": sha256_upper(LIVE_PREFLIGHT),
                "after_candidate_sha256": sha256_upper(cand_preflight),
                "candidate_path": str(cand_preflight.relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_path": str((CAND_DIR / "preflight_package49_authorization.py.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_sha256": sha256_upper(CAND_DIR / "preflight_package49_authorization.py.patch"),
            },
            {
                "target": ".agents/scripts/Invoke-GuardedSsh.ps1",
                "before_live_sha256": sha256_upper(LIVE_GUARDED_SSH),
                "after_candidate_sha256": sha256_upper(cand_ssh),
                "candidate_path": str(cand_ssh.relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_path": str((CAND_DIR / "Invoke-GuardedSsh.ps1.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
                "patch_sha256": sha256_upper(CAND_DIR / "Invoke-GuardedSsh.ps1.patch"),
            },
        ],
        "unchanged_live_files": {
            rel: sha256_upper(REPO_ROOT / rel) for rel in UNCHANGED_LIVE_FILES
        },
        "registered_stage1_dc_packages": pkg_records,
        "shadow_validation": validation_results,
    }
    (CAND_DIR / "CANDIDATE_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(build_candidate(), indent=2))
