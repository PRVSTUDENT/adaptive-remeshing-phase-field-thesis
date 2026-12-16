#!/usr/bin/env python3
"""Build minimal isolated 3-file V10 controller candidate for non-executable P0 Case 1 C00 EXP_V5_R1.

NEVER modifies live scripts/hpc/* or .agents/scripts/Invoke-GuardedSsh.ps1.
Preserves all 4 historical G0 / G0 R1 profiles, B45K_V6, RC03_V4_R3, and frozen CE8D5EDC untouched.
Changes ONLY 3 isolated files (with Submit-Mode1Batch.ps1, mode1_execution_gate.py, and
Invoke-Mode1Execution.ps1 remaining 100% byte-identical to live V9/V8/V7):
  1. exp_v5_g0_patch_trust_root.py
  2. preflight_package49_authorization.py
  3. Invoke-GuardedSsh.ps1
"""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0_SUM = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor/P0_CASE1_C00_EXP5R1_SUMMARY.json"
CAND_DIR = V2_RES / "controller_p0_case1_candidate"


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest().upper()


def sha256_file(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def write_patch(live_path: Path, cand_path: Path, patch_path: Path, rel_label: str) -> str:
    old_lines = live_path.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines = cand_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = "".join(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{rel_label}", tofile=f"b/{rel_label}"))
    patch_path.write_bytes(diff.encode("utf-8"))
    return sha256_file(patch_path)


def main() -> int:
    s = json.loads(P0_SUM.read_text(encoding="utf-8"))
    CAND_DIR.mkdir(parents=True, exist_ok=True)

    # 1. exp_v5_g0_patch_trust_root.py (from live V9)
    live_tr = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
    tr_txt = live_tr.read_text(encoding="utf-8")

    p0_consts = '''G0_R1_SOLVE_CONTRACT_ID = "EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"
P0_C1_R1_DC_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_DC_EXACT_BINDING_V1"
P0_C1_R1_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_SOLVE_EXACT_BINDING_V1"'''
    assert 'G0_R1_SOLVE_CONTRACT_ID = "EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"' in tr_txt
    tr_txt = tr_txt.replace(
        'G0_R1_SOLVE_CONTRACT_ID = "EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"',
        p0_consts,
        1,
    )

    p0_profiles_snippet = f'''        "predecessor_contract_id": G0_R1_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    }},
    P0_C1_R1_DC_CONTRACT_ID: {{
        "contract_id": P0_C1_R1_DC_CONTRACT_ID,
        "manifest_sha256": "{s['dc_manifest_sha256']}",
        "technical_stage": "P0_CASE1_C00_EXP5R1_ADMISSIBLE_DONOR",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1",
        "stage": 1,
        "stage_kind": "HOLD_DATACHECK",
        "job": "PK_C1_C00_EXP5R1_DONOR_DC",
        "job_kind": "DATACHECK",
        "execution_mode": "DATACHECK",
        "operation": "P0_C1_C00_EXP5R1_DONOR_DC",
        "attempt_id": "P0-C1-C00-EXP5R1-DC-0001",
        "auth_id": "P0-C1-C00-EXP5R1-DC-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-DC-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_DC.pbs",
        "pbs_sha256": "{s['dc_pbs_sha256']}",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc/submit_PK_C1_C00_EXP5R1_DONOR_DC.pbs"',
        "cb_exec_mode_sha256": "{s['dc_cb_exec_mode_sha256']}",
        "cb_attempt_auth_sha256": "{s['dc_cb_attempt_auth_sha256']}",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR.inp",
        "deck_sha256": "{s['deck_sha256']}",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR",
        "mesh_sha256": "{s['canonical_mesh_sha256']}",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 1,
        "obst_txt_sha256": "{s['obst_txt_sha256']}",
        "attempt_prefix": "pk_c1_c00_exp5r1_donor_dc_",
        "abaqus_mode_flag": "datacheck",
    }},
    P0_C1_R1_SOLVE_CONTRACT_ID: {{
        "contract_id": P0_C1_R1_SOLVE_CONTRACT_ID,
        "manifest_sha256": "{s['solve_manifest_sha256']}",
        "technical_stage": "P0_CASE1_C00_EXP5R1_ADMISSIBLE_DONOR",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR.pbs",
        "pbs_sha256": "{s['solve_pbs_sha256']}",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_solve/submit_PK_C1_C00_EXP5R1_DONOR.pbs"',
        "cb_exec_mode_sha256": "{s['solve_cb_exec_mode_sha256']}",
        "cb_attempt_auth_sha256": "{s['solve_cb_attempt_auth_sha256']}",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR.inp",
        "deck_sha256": "{s['deck_sha256']}",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR",
        "mesh_sha256": "{s['canonical_mesh_sha256']}",
        "d_lb_digest": "EFBF2E29EC1089B9",
        "conn_digest": "BC3A71AE5B72C41A",
        "nphys": 2906,
        "nnode": 2988,
        "walltime_hours": 2,
        "obst_txt_sha256": "{s['obst_txt_sha256']}",
        "predecessor_job": "PK_C1_C00_EXP5R1_DONOR_DC",
        "predecessor_contract_id": P0_C1_R1_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    }},'''

    anchor_end = '''        "predecessor_contract_id": G0_R1_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },'''
    assert anchor_end in tr_txt
    tr_txt = tr_txt.replace(anchor_end, p0_profiles_snippet, 1)

    # Parameterize _validate_obstacle_contents and validate_g0_manifest from profile with exact G0 defaults
    old_val_obs = '''def _validate_obstacle_contents(obst_txt: str, expected_anchor_sha: str = EXP_V5_ANCHOR_SHA) -> None:
    lines = [ln.strip() for ln in obst_txt.splitlines() if ln.strip()]
    _req(lines and lines[0] == "A6OBSTACLE v1", "cb_obstacle_v1 header mismatch")
    _req(f"uel_anchor={expected_anchor_sha}" in lines, "cb_obstacle_v1 uel_anchor mismatch")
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
    _req(i_c1 - i_c0 - 1 == G0_NPHYS, f"cb_obstacle_v1 must declare {G0_NPHYS} CONN elements")'''

    new_val_obs = '''def _validate_obstacle_contents(
    obst_txt: str,
    expected_anchor_sha: str = EXP_V5_ANCHOR_SHA,
    *,
    nphys: int = G0_NPHYS,
    nnode: int = G0_NNODE,
    mesh_sha: str = G0_MESH_SHA,
    dlb_digest: str = G0_DLB_DIGEST,
    conn_digest: str = G0_CONN_DIGEST,
) -> None:
    lines = [ln.strip() for ln in obst_txt.splitlines() if ln.strip()]
    _req(lines and lines[0] == "A6OBSTACLE v1", "cb_obstacle_v1 header mismatch")
    _req(f"uel_anchor={expected_anchor_sha}" in lines, "cb_obstacle_v1 uel_anchor mismatch")
    _req(f"nphys={nphys}" in lines and f"nnode={nnode}" in lines, "cb_obstacle_v1 nphys/nnode mismatch")
    _req(f"mesh_sha256={mesh_sha}" in lines, "cb_obstacle_v1 mesh_sha256 mismatch")
    _req(f"d_lb_digest={dlb_digest}" in lines and f"conn_digest={conn_digest}" in lines,
         "cb_obstacle_v1 d_lb/conn digest mismatch")
    try:
        i_lb0, i_lb1 = lines.index("BEGIND_LB"), lines.index("ENDOFD_LB")
        i_c0, i_c1 = lines.index("BEGINCONN"), lines.index("ENDOFCONN")
    except ValueError as exc:
        raise ValueError("cb_obstacle_v1 missing BEGIND_LB/BEGINCONN delimiters") from exc
    _req(i_lb1 - i_lb0 - 1 == nnode, f"cb_obstacle_v1 must declare {nnode} D_LB nodes")
    _req(i_c1 - i_c0 - 1 == nphys, f"cb_obstacle_v1 must declare {nphys} CONN elements")'''
    assert old_val_obs in tr_txt
    tr_txt = tr_txt.replace(old_val_obs, new_val_obs, 1)

    tr_repls = [
        (
            '    _req(batch.get("technical_stage") == G0_TECHNICAL_STAGE, "EXP_V5 G0 technical_stage mismatch")\n'
            '    _req(batch.get("campaign_id") == G0_CAMPAIGN, "EXP_V5 G0 campaign_id mismatch")',
            '    exp_stage = prof.get("technical_stage", G0_TECHNICAL_STAGE)\n'
            '    exp_camp = prof.get("campaign_id", G0_CAMPAIGN)\n'
            '    exp_mesh = prof.get("mesh_sha256", G0_MESH_SHA)\n'
            '    exp_nphys = int(prof.get("nphys", G0_NPHYS))\n'
            '    exp_nnode = int(prof.get("nnode", G0_NNODE))\n'
            '    exp_wall_h = int(prof.get("walltime_hours", 1))\n'
            '    _req(batch.get("technical_stage") == exp_stage, "EXP_V5 G0 technical_stage mismatch")\n'
            '    _req(batch.get("campaign_id") == exp_camp, "EXP_V5 G0 campaign_id mismatch")',
        ),
        (
            '    _req(str(batch.get("canonical_mesh_sha256") or "").upper() == G0_MESH_SHA, "EXP_V5 G0 mesh sha256 mismatch")\n'
            '    _req(int(batch.get("nphys", -1)) == G0_NPHYS and int(batch.get("nnode", -1)) == G0_NNODE,\n'
            '         "EXP_V5 G0 nphys/nnode mismatch")',
            '    _req(str(batch.get("canonical_mesh_sha256") or "").upper() == exp_mesh, "EXP_V5 G0 mesh sha256 mismatch")\n'
            '    _req(int(batch.get("nphys", -1)) == exp_nphys and int(batch.get("nnode", -1)) == exp_nnode,\n'
            '         "EXP_V5 G0 nphys/nnode mismatch")',
        ),
        (
            '    _req(job.get("cpus") == 1 and job.get("memory_gb") == 16 and job.get("walltime_hours") == 1',
            '    _req(job.get("cpus") == 1 and job.get("memory_gb") == 16 and job.get("walltime_hours") == exp_wall_h',
        ),
        (
            '    _validate_obstacle_contents((mdir / "cb_obstacle_v1.txt").read_text(encoding="ascii"), prof["uel_anchor_sha256"])',
            '    _validate_obstacle_contents(\n'
            '        (mdir / "cb_obstacle_v1.txt").read_text(encoding="ascii"),\n'
            '        prof["uel_anchor_sha256"],\n'
            '        nphys=exp_nphys,\n'
            '        nnode=exp_nnode,\n'
            '        mesh_sha=exp_mesh,\n'
            '        dlb_digest=prof.get("d_lb_digest", G0_DLB_DIGEST),\n'
            '        conn_digest=prof.get("conn_digest", G0_CONN_DIGEST),\n'
            '    )',
        ),
        (
            '        "#PBS -l walltime=01:00:00",',
            '        f"#PBS -l walltime={exp_wall_h:02d}:00:00",',
        ),
    ]
    for old, new in tr_repls:
        assert old in tr_txt, f"Missing in trust_root: {old!r}"
        tr_txt = tr_txt.replace(old, new, 1)

    cand_tr = CAND_DIR / "exp_v5_g0_patch_trust_root.py"
    cand_tr.write_bytes(tr_txt.encode("utf-8"))
    tr_patch_sha = write_patch(live_tr, cand_tr, CAND_DIR / "exp_v5_g0_patch_trust_root.py.patch", "scripts/hpc/exp_v5_g0_patch_trust_root.py")

    # 2. preflight_package49_authorization.py (from live V8)
    live_pf = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
    pf_txt = live_pf.read_text(encoding="utf-8")
    pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1',\r\n    },\r\n}"
    if pf_anchor not in pf_txt:
        pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1',\n    },\n}"
    nl = "\r\n" if "\r\n" in pf_anchor else "\n"
    pf_add = (
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1',{nl}"
        f"    }},{nl}"
        f"    'EXP_V5_R1_P0_C1_C00_DC_EXACT_BINDING_V1': {{{nl}"
        f"        'stage': 1, 'job_kind': 'DATACHECK', 'job': 'PK_C1_C00_EXP5R1_DONOR_DC',{nl}"
        f"        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc',{nl}"
        f"        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',{nl}"
        f"        'uel_sha': '{s['uel_sha256']}',{nl}"
        f"        'manifest_sha': '{s['dc_manifest_sha256']}',{nl}"
        f"        'pbs_sha': '{s['dc_pbs_sha256']}',{nl}"
        f"    }},{nl}"
        f"    'EXP_V5_R1_P0_C1_C00_SOLVE_EXACT_BINDING_V1': {{{nl}"
        f"        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR',{nl}"
        f"        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_solve',{nl}"
        f"        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',{nl}"
        f"        'uel_sha': '{s['uel_sha256']}',{nl}"
        f"        'manifest_sha': '{s['solve_manifest_sha256']}',{nl}"
        f"        'pbs_sha': '{s['solve_pbs_sha256']}',{nl}"
        f"        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_DC_EXACT_BINDING_V1',{nl}"
        f"        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-DC-0001',{nl}"
        f"        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_DC',{nl}"
        f"        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc',{nl}"
        f"        'dc_manifest_sha': '{s['dc_manifest_sha256']}',{nl}"
        f"        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_dc_',{nl}"
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR',{nl}"
        f"    }},{nl}"
        f"}}"
    )
    assert pf_anchor in pf_txt
    pf_txt = pf_txt.replace(pf_anchor, pf_add, 1)

    cand_pf = CAND_DIR / "preflight_package49_authorization.py"
    cand_pf.write_bytes(pf_txt.encode("utf-8"))
    pf_patch_sha = write_patch(live_pf, cand_pf, CAND_DIR / "preflight_package49_authorization.py.patch", "scripts/hpc/preflight_package49_authorization.py")

    # 3. .agents/scripts/Invoke-GuardedSsh.ps1 (from live V8)
    live_ssh = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
    ssh_txt = live_ssh.read_text(encoding="utf-8")
    ssh_nl = "\r\n" if "\r\n" in ssh_txt else "\n"
    ssh_old_line = "    $isG0R1SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_EXP5R1_PATCH_EQ_Q1\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_EXP5R1_PATCH_EQ_Q1\\.pbs|M1_EXP5R1_PATCH_EQ_Q1_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    ssh_new_lines = (
        ssh_old_line + ssh_nl
        + "    $isP0C1DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_dc/(?:preflight_package49_authorization\\.py|PK_C1_C00_EXP5R1_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_DC\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_DC_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')" + ssh_nl
        + "    $isP0C1SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    )
    assert ssh_old_line in ssh_txt
    ssh_txt = ssh_txt.replace(ssh_old_line, ssh_new_lines, 1)
    ssh_cond_old = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload) -or"
    ssh_cond_new = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1DcUpload -or $isP0C1SolveUpload) -or"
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
        "schema": "EXP_V5_R1_P0_CASE1_CONTROLLER_CANDIDATE_V10",
        "deployment_status": "ISOLATED_NON_EXECUTABLE_DRAFT_NOT_DEPLOYED_LIVE",
        "hash_basis": "exact_raw_bytes_matching_git_blob_and_Get_FileHash",
        "changed_files_count": 3,
        "unchanged_live_files_count": 3,
        "changed_files": [
            {
                "target": "scripts/hpc/exp_v5_g0_patch_trust_root.py",
                "before_live_v9_sha256": sha256_file(live_tr),
                "after_candidate_sha256": sha256_file(cand_tr),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/exp_v5_g0_patch_trust_root.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/exp_v5_g0_patch_trust_root.py.patch",
                "patch_sha256": tr_patch_sha,
            },
            {
                "target": "scripts/hpc/preflight_package49_authorization.py",
                "before_live_v8_sha256": sha256_file(live_pf),
                "after_candidate_sha256": sha256_file(cand_pf),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/preflight_package49_authorization.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/preflight_package49_authorization.py.patch",
                "patch_sha256": pf_patch_sha,
            },
            {
                "target": ".agents/scripts/Invoke-GuardedSsh.ps1",
                "before_live_v8_sha256": sha256_file(live_ssh),
                "after_candidate_sha256": sha256_file(cand_ssh),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/Invoke-GuardedSsh.ps1",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate/Invoke-GuardedSsh.ps1.patch",
                "patch_sha256": ssh_patch_sha,
            },
        ],
        "unchanged_live_files": unchanged,
        "bound_p0_case1_package_summary": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor/P0_CASE1_C00_EXP5R1_SUMMARY.json",
        "bound_p0_case1_package_summary_sha256": sha256_file(P0_SUM),
    }
    out_sum = CAND_DIR / "CANDIDATE_SUMMARY.json"
    out_sum.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"CANDIDATE_SUMMARY_SHA256={sha256_file(out_sum)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
