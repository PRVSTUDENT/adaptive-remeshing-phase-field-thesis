#!/usr/bin/env python3
"""Build minimal isolated 3-file V10R3 controller candidate for P0 Case 1 C00 EXP_V5_R1 V3.

Builds on live V10R2 (approved in HND-C22R-G0EXP5R1-20261216-005).
Preserves historical V2 profiles & consumed reservation RES-M1P0-C1-C00-EXP5R1-V2-DC-0001 (1429286).
Leaves live scripts/hpc/* and .agents/scripts/Invoke-GuardedSsh.ps1 untouched pending independent review.
Changes ONLY 3 files; Submit-Mode1Batch.ps1 (3741E84D), mode1_execution_gate.py (AE1CE790), and
Invoke-Mode1Execution.ps1 (E82F5850) remain 100% byte-identical.
"""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0_V3_SUM = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/P0_CASE1_C00_EXP5R1_V3_SUMMARY.json"
CAND_DIR = V2_RES / "controller_p0_case1_candidate_v3"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def write_patch(live_path: Path, cand_path: Path, patch_path: Path, rel_label: str) -> str:
    old_lines = live_path.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines = cand_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = "".join(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{rel_label}", tofile=f"b/{rel_label}"))
    patch_path.write_bytes(diff.encode("utf-8"))
    return sha256_file(patch_path)


def main() -> int:
    s = json.loads(P0_V3_SUM.read_text(encoding="utf-8"))
    CAND_DIR.mkdir(parents=True, exist_ok=True)

    # 1. exp_v5_g0_patch_trust_root.py (from live V10R2)
    live_tr = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
    tr_txt = live_tr.read_text(encoding="utf-8")

    old_c = 'P0_C1_R1_V2_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V2_SOLVE_EXACT_BINDING_V1"'
    new_c = (
        old_c
        + '\nP0_C1_R1_V3_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1"'
        + '\nP0_C1_R1_V3_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1"'
    )
    assert old_c in tr_txt
    tr_txt = tr_txt.replace(old_c, new_c, 1)

    p0_v3_profiles = f'''        "predecessor_contract_id": P0_C1_R1_V2_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    }},
    P0_C1_R1_V3_DC_CONTRACT_ID: {{
        "contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "manifest_sha256": "{s['dc_manifest_sha256']}",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V3_DC",
        "attempt_id": "P0-C1-C00-EXP5R1-V3-DC-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V3-DC-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs",
        "pbs_sha256": "{s['dc_pbs_sha256']}",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs"',
        "cb_exec_mode_sha256": "{s['dc_cb_exec_mode_sha256']}",
        "cb_attempt_auth_sha256": "{s['dc_cb_attempt_auth_sha256']}",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "{s['deck_sha256']}",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "{s['canonical_mesh_sha256']}",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 1,
        "obst_txt_sha256": "{s['obst_txt_sha256']}",
        "attempt_prefix": "pk_c1_c00_exp5r1_donor_v3_dc_",
        "abaqus_mode_flag": "datacheck",
    }},
    P0_C1_R1_V3_SOLVE_CONTRACT_ID: {{
        "contract_id": P0_C1_R1_V3_SOLVE_CONTRACT_ID,
        "manifest_sha256": "{s['solve_manifest_sha256']}",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V3",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR_V3",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V3_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V3-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V3.pbs",
        "pbs_sha256": "{s['solve_pbs_sha256']}",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/submit_PK_C1_C00_EXP5R1_DONOR_V3.pbs"',
        "cb_exec_mode_sha256": "{s['solve_cb_exec_mode_sha256']}",
        "cb_attempt_auth_sha256": "{s['solve_cb_attempt_auth_sha256']}",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "{s['deck_sha256']}",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "{s['canonical_mesh_sha256']}",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 2,
        "obst_txt_sha256": "{s['obst_txt_sha256']}",
        "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    }},'''

    anchor = '''        "predecessor_contract_id": P0_C1_R1_V2_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },'''
    assert anchor in tr_txt
    tr_txt = tr_txt.replace(anchor, p0_v3_profiles, 1)

    cand_tr = CAND_DIR / "exp_v5_g0_patch_trust_root.py"
    cand_tr.write_bytes(tr_txt.encode("utf-8"))
    tr_patch_sha = write_patch(live_tr, cand_tr, CAND_DIR / "exp_v5_g0_patch_trust_root.py.patch", "scripts/hpc/exp_v5_g0_patch_trust_root.py")

    # 2. preflight_package49_authorization.py (from live V10R2)
    live_pf = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
    pf_txt = live_pf.read_text(encoding="utf-8")
    pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2',\r\n    },\r\n}"
    if pf_anchor not in pf_txt:
        pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2',\n    },\n}"
    nl = "\r\n" if "\r\n" in pf_anchor else "\n"
    pf_add = (
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V2',{nl}"
        f"    }},{nl}"
        f"    'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1': {{{nl}"
        f"        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',{nl}"
        f"        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',{nl}"
        f"        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',{nl}"
        f"        'uel_sha': '{s['uel_sha256']}',{nl}"
        f"        'manifest_sha': '{s['dc_manifest_sha256']}',{nl}"
        f"        'pbs_sha': '{s['dc_pbs_sha256']}',{nl}"
        f"    }},{nl}"
        f"    'EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1': {{{nl}"
        f"        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR_V3',{nl}"
        f"        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve',{nl}"
        f"        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',{nl}"
        f"        'uel_sha': '{s['uel_sha256']}',{nl}"
        f"        'manifest_sha': '{s['solve_manifest_sha256']}',{nl}"
        f"        'pbs_sha': '{s['solve_pbs_sha256']}',{nl}"
        f"        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1',{nl}"
        f"        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-V3-DC-0001',{nl}"
        f"        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',{nl}"
        f"        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',{nl}"
        f"        'dc_manifest_sha': '{s['dc_manifest_sha256']}',{nl}"
        f"        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_v3_dc_',{nl}"
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',{nl}"
        f"    }},{nl}"
        f"}}"
    )
    assert pf_anchor in pf_txt
    pf_txt = pf_txt.replace(pf_anchor, pf_add, 1)

    cand_pf = CAND_DIR / "preflight_package49_authorization.py"
    cand_pf.write_bytes(pf_txt.encode("utf-8"))
    pf_patch_sha = write_patch(live_pf, cand_pf, CAND_DIR / "preflight_package49_authorization.py.patch", "scripts/hpc/preflight_package49_authorization.py")

    # 3. .agents/scripts/Invoke-GuardedSsh.ps1 (from live V10R2)
    live_ssh = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
    ssh_txt = live_ssh.read_text(encoding="utf-8")
    ssh_nl = "\r\n" if "\r\n" in ssh_txt else "\n"
    ssh_old_line = "    $isP0C1V2SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V2\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V2\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    ssh_new_lines = (
        ssh_old_line + ssh_nl
        + "    $isP0C1V3DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/(?:preflight_package49_authorization\\.py|PK_C1_C00_EXP5R1_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V3_DC\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')" + ssh_nl
        + "    $isP0C1V3SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V3\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    )
    assert ssh_old_line in ssh_txt
    ssh_txt = ssh_txt.replace(ssh_old_line, ssh_new_lines, 1)
    ssh_cond_old = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1V2DcUpload -or $isP0C1V2SolveUpload) -or"
    ssh_cond_new = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1V2DcUpload -or $isP0C1V2SolveUpload -or $isP0C1V3DcUpload -or $isP0C1V3SolveUpload) -or"
    assert ssh_cond_old in ssh_txt
    ssh_txt = ssh_txt.replace(ssh_cond_old, ssh_cond_new, 1)

    cand_ssh = CAND_DIR / "Invoke-GuardedSsh.ps1"
    cand_ssh.write_bytes(ssh_txt.encode("utf-8"))
    ssh_patch_sha = write_patch(live_ssh, cand_ssh, CAND_DIR / "Invoke-GuardedSsh.ps1.patch", ".agents/scripts/Invoke-GuardedSsh.ps1")

    unchanged = {
        "scripts/hpc/Submit-Mode1Batch.ps1": sha256_file(REPO_ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"),
        "scripts/hpc/mode1_execution_gate.py": sha256_file(REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"),
        "scripts/hpc/Invoke-Mode1Execution.ps1": sha256_file(REPO_ROOT / "scripts/hpc/Invoke-Mode1Execution.ps1"),
    }

    summary = {
        "schema": "EXP_V5_R1_P0_CASE1_V3_CONTROLLER_CANDIDATE_V10R3",
        "deployment_status": "ISOLATED_NON_EXECUTABLE_DRAFT_NOT_DEPLOYED_LIVE",
        "base_live_controller_version": "V10R2_APPROVED_HND-C22R-G0EXP5R1-20261216-005",
        "changed_files_count": 3,
        "unchanged_live_files_count": 3,
        "changed_files": [
            {
                "target": "scripts/hpc/exp_v5_g0_patch_trust_root.py",
                "before_live_v10r2_sha256": sha256_file(live_tr),
                "after_candidate_sha256": sha256_file(cand_tr),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/exp_v5_g0_patch_trust_root.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/exp_v5_g0_patch_trust_root.py.patch",
                "patch_sha256": tr_patch_sha,
            },
            {
                "target": "scripts/hpc/preflight_package49_authorization.py",
                "before_live_v10r2_sha256": sha256_file(live_pf),
                "after_candidate_sha256": sha256_file(cand_pf),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/preflight_package49_authorization.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/preflight_package49_authorization.py.patch",
                "patch_sha256": pf_patch_sha,
            },
            {
                "target": ".agents/scripts/Invoke-GuardedSsh.ps1",
                "before_live_v10r2_sha256": sha256_file(live_ssh),
                "after_candidate_sha256": sha256_file(cand_ssh),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/Invoke-GuardedSsh.ps1",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/Invoke-GuardedSsh.ps1.patch",
                "patch_sha256": ssh_patch_sha,
            },
        ],
        "unchanged_live_files": unchanged,
        "bound_p0_case1_v3_package_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/P0_CASE1_C00_EXP5R1_V3_SUMMARY.json",
        "bound_p0_case1_v3_package_summary_sha256": sha256_file(P0_V3_SUM),
    }
    out_sum = CAND_DIR / "CANDIDATE_SUMMARY.json"
    out_sum.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"V10R3_CANDIDATE_SUMMARY_SHA256={sha256_file(out_sum)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
