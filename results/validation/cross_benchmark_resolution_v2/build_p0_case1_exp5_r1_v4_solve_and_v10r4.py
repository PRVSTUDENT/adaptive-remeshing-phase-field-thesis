#!/usr/bin/env python3
"""Build P0 Case 1 C00 EXP_V5_R1 Donor V4 SOLVE package + isolated 4-file V10R4 controller candidate.

Reuses authenticated Stage-1 DC 1429325.mmaster02 (PK_C1_C00_EXP5R1_DONOR_V3_DC, Exit_status=0)
on exact unchanged deck PK_C1_C00_EXP5R1_DONOR_V3.inp (FC10EA02...) and EXP_V5_R1 (40D3803C...).

Fixes Submit-Mode1Batch.ps1 Windows CreateProcess 'Access is denied' + pre-reservation ordering bug:
  1. Stages cb_* contract files (batching all <=8192-byte files into ONE atomic SSH call, plus one
     -UploadFile call for >8192-byte cb_obstacle_v1.txt) BEFORE calling qsub-safety-gate.ps1, so
     staging failures never burn a one-shot reservation and rapid-fire powershell.exe spawning stops.
  2. Never touches live scripts/hpc/*, .agents/scripts/Invoke-GuardedSsh.ps1, 1429325 receipt, or
     consumed V3 SOLVE reservation RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001.
"""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import shared_deck_and_pkg_builder_v2 as bld  # noqa: E402
import build_p0_case1_exp5_r1_package as p0v1  # noqa: E402
import build_p0_case1_exp5_r1_v2_package as p0v2  # noqa: E402

V3_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"
V4_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve"
CAND_V4 = HERE / "controller_p0_case1_candidate_v4"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def write_patch(live_path: Path, cand_path: Path, patch_path: Path, rel_label: str) -> str:
    old_lines = live_path.read_text(encoding="utf-8").splitlines(keepends=True)
    new_lines = cand_path.read_text(encoding="utf-8").splitlines(keepends=True)
    diff = "".join(difflib.unified_diff(old_lines, new_lines, fromfile=f"a/{rel_label}", tofile=f"b/{rel_label}"))
    patch_path.write_bytes(diff.encode("utf-8"))
    return sha256_upper(patch_path)


def build_v4_solve_package() -> dict:
    V4_DIR.mkdir(parents=True, exist_ok=True)
    uel_src = REPO_ROOT / p0v1.EXP_V5_R1_REL
    inp_src = V3_DIR / "dc/PK_C1_C00_EXP5R1_DONOR_V3.inp"
    inp_name = "PK_C1_C00_EXP5R1_DONOR_V3.inp"
    inp_sha_upper = sha256_upper(inp_src)
    assert inp_sha_upper == "FC10EA02B48E24043FC2F7D5D4A94B293A0284A5771D24C26012A7F6E70AFF24"
    assert sha256_upper(uel_src) == p0v1.EXP_V5_R1_SHA256

    shutil.copy2(inp_src, V4_DIR / inp_name)
    shutil.copy2(uel_src, V4_DIR / uel_src.name)
    shutil.copy2(REPO_ROOT / bld.NOTIF_SH_REL, V4_DIR / "job_notifications.sh")
    shutil.copy2(REPO_ROOT / bld.GUARD_PY_REL, V4_DIR / "n2_execution_guard.py")

    bounds, elems = p0v1.parse_p0_mesh_and_bounds()
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve"
    job_id = "PK_C1_C00_EXP5R1_DONOR_V4"
    sv_contract = p0v1.write_p0_contracts(
        V4_DIR,
        job_name=job_id,
        inp_sha256_upper=inp_sha_upper,
        campaign_id="CROSSBENCH_EXP_V5_R1_P0_CASE1_V4",
        operation_id="P0_C1_C00_EXP5R1_DONOR_V4_SOLVE",
        attempt_id="P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        auth_id="P0-C1-C00-EXP5R1-V4-SOLVE-AUTH-0001",
        bounds=bounds,
        elems=elems,
    )

    pbs_path = V4_DIR / f"submit_{job_id}.pbs"
    pbs_sha = p0v1.write_p0_pbs(
        pbs_path,
        job_base=job_id,
        run_dir=run_dir,
        inp_name=inp_name,
        uel_name=uel_src.name,
        walltime_hours=2,
        reservation_id="RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        datacheck=False,
    ).upper()

    v3_dc_man = V3_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
    v3_dc_man_sha_l = sha256_upper(v3_dc_man).lower()
    ckpt_p = HERE / "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json"

    cmd = (
        f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
        f'-RemoteCommand "qsub -q entry_imfdfkmq {run_dir}/{pbs_path.name}"'
    )
    cmd_sha = hashlib.sha256(" ".join(cmd.strip().split()).encode("utf-8")).hexdigest().lower()

    files = {
        inp_name: inp_sha_upper.lower(),
        uel_src.name: p0v1.EXP_V5_R1_SHA256.lower(),
        "job_notifications.sh": sha256_upper(V4_DIR / "job_notifications.sh").lower(),
        "n2_execution_guard.py": sha256_upper(V4_DIR / "n2_execution_guard.py").lower(),
        pbs_path.name: pbs_sha.lower(),
    }
    files.update(sv_contract["contract_files"])

    man = {
        "adapter": "mode1-exp-v5-g0-patch-v1",
        "batch_name": f"M1_P0_C1_C00_EXP5R1_DONOR_V4",
        "scientific_scope": "MODE1",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V4",
        "operation_id": "P0_C1_C00_EXP5R1_DONOR_V4_SOLVE",
        "g0_qualification_contract": "EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1",
        "execution_authorization_status": "NON_EXECUTABLE_CORRECTIVE_CANDIDATE_PENDING_INDEPENDENT_REVIEW",
        "reuses_authenticated_stage1_dc": "1429325.mmaster02 (PK_C1_C00_EXP5R1_DONOR_V3_DC, Exit_status=0, p0_c1_v3_stage1_terminal_receipt.json)",
        "supersedes_pre_qsub_aborted_v3_solve": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001 (0 PBS jobs created; Submit-Mode1Batch.ps1:157 CreateProcess Access denied)",
        "predecessor_dc_job_id": "PK_C1_C00_EXP5R1_DONOR_V3_DC",
        "predecessor_dc_manifest_sha256": v3_dc_man_sha_l,
        "donor_checkpoint_acceptance_contract": {
            "path": "results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json",
            "sha256": sha256_upper(ckpt_p).lower(),
            "selected_checkpoint_step": 1,
            "selected_checkpoint_u2_mm": p0v2.U2_DONOR_MM,
            "equilibration_hold_increments": 50,
        },
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "stage_job_name": job_id,
        "remote_run_dir": run_dir,
        "max_submissions": 1,
        "automatic_retry": False,
        "geometry_and_physics_provenance": {
            "canonical_source_deck": "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_JOB1.inp",
            "canonical_source_sha256": "6E671AB2444A478AEC0129EBF3B3EE44CC91FFC049FF18639CA3733B7AA8DD6A",
            "specimen": "Canonical Case 1 straight edge-notched 1.0 x 1.0 mm plate, 0.5 mm open slit at y = 0.5 mm, NO hole",
            "mesh": "2,988 nodes, 2,818 Q4 + 88 T3 = 2,906 physical elements (0 hanging equations, 11,360 active material history points)",
            "material": "E = 210.0 GPa, nu = 0.30, Gc = 0.0027 kN/mm, l0 = 0.0075 mm, k = 1e-7",
            "loading": "Step-1 RAMP_HOLD_C1_DONOR (0->0.0050->0.008850 mm + 50-inc hold at 0.008850 mm); Step-2 0.008850->0.010000 mm",
        },
        "purpose": "P0 Case 1 C00 Admissible Donor V4 SOLVE: reuses passed 1429325 Stage-1 DC on exact unchanged FC10EA02 deck + EXP_V5_R1 40D3803C after fixing Submit-Mode1Batch.ps1 pre-reservation cb_* staging",
        "acceptance_criteria": [
            "AC-P0C1V4-SOLVE-1: Exit_status=0, zero forrtl errors, 6-gate donor checkpoint audit G_CKPT_01..06 with Q4(4-pt)/T3(1-pt) 11,360 active vs 264 storage history accounting",
        ],
        "acceptance": "Stage-2 SOLVE Exit 0 + 6-gate Q4/T3 donor checkpoint audit",
        "uel_source": p0v1.EXP_V5_R1_REL,
        "uel_sha256": p0v1.EXP_V5_R1_SHA256,
        "uel_content_anchor_sha256": p0v1.EXP_V5_R1_ANCHOR,
        "launched_deck_sha256": inp_sha_upper,
        "canonical_mesh_sha256": sv_contract["mesh_sha256"],
        "nphys": 2906,
        "nnode": 2988,
        "schema": "A6CBSTATE_v3",
        "marker_bytes": 4,
        "attempt_id": "P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V4-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "contract_summary": sv_contract,
        "files": files,
        "jobs": [
            {
                "id": job_id,
                "job_kind": "SOLVE",
                "execution_mode": "SOLVE",
                "datacheck": "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat",
                "input": inp_name,
                "user_subroutine": uel_src.name,
                "pbs": pbs_path.name,
                "command": cmd,
                "command_sha256": cmd_sha,
                "cpus": 1,
                "memory_gb": 16,
                "walltime_hours": 2,
                "queue": "entry_imfdfkmq",
                "execution": "single-rank serial",
                "mpi": False,
                "smp": False,
                "depends_on": [],
                "max_submissions": 1,
                "purpose": f"P0 Case 1 C00 Donor V4 SOLVE: {job_id}",
            }
        ],
    }
    mpath = V4_DIR / f"M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"
    mpath.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")

    summary = {
        "schema": "P0_CASE1_C00_EXP5R1_V4_SOLVE_SUMMARY_V1",
        "execution_status": "NON_EXECUTABLE_CORRECTIVE_DRAFT_PENDING_INDEPENDENT_REVIEW",
        "reuses_stage1_dc_job": "1429325.mmaster02 (PK_C1_C00_EXP5R1_DONOR_V3_DC)",
        "reuses_stage1_receipt_path": "project_coordination/p0_c1_v3_stage1_terminal_receipt.json",
        "reuses_stage1_receipt_file_sha256": sha256_upper(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json"),
        "uel_source": p0v1.EXP_V5_R1_REL,
        "uel_sha256": p0v1.EXP_V5_R1_SHA256,
        "uel_anchor_sha256": p0v1.EXP_V5_R1_ANCHOR,
        "deck_filename": inp_name,
        "deck_sha256": inp_sha_upper,
        "obst_txt_sha256": sv_contract["contract_files"]["cb_obstacle_v1.txt"].upper(),
        "solve_manifest_path": str(mpath.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_manifest_sha256": sha256_upper(mpath),
        "solve_pbs_path": str(pbs_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "solve_pbs_sha256": pbs_sha,
        "solve_reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "solve_command": cmd,
        "solve_command_sha256": cmd_sha.upper(),
        "solve_cb_exec_mode_sha256": sv_contract["contract_files"]["cb_exec_mode_v3.txt"].upper(),
        "solve_cb_attempt_auth_sha256": sv_contract["contract_files"]["cb_attempt_auth_v1.txt"].upper(),
    }
    sum_p = V4_DIR.parent / "P0_CASE1_C00_EXP5R1_V4_SUMMARY.json"
    sum_p.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def build_v10r4_candidate(s: dict) -> dict:
    CAND_V4.mkdir(parents=True, exist_ok=True)

    # 1. Submit-Mode1Batch.ps1 (from live V10R2):
    #    Stage cb_* contract files (1 batched small-file call + 1 >8KB UploadFile) BEFORE
    #    qsub-safety-gate.ps1 so reservation is NEVER burned by CreateProcess/staging failures!
    live_sub = REPO_ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"
    sub_txt = live_sub.read_text(encoding="utf-8")
    sub_nl = "\r\n" if "\r\n" in sub_txt else "\n"
    old_block = (
        f" $payload=@{{toolCall=@{{args=@{{CommandLine=$j.command}}}}}}|ConvertTo-Json -Depth 5 -Compress{sub_nl}"
        f" $decision=$payload|& powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\qsub-safety-gate.ps1|ConvertFrom-Json{sub_nl}"
        f" if($decision.decision -ne 'allow'){{throw $decision.reason}}{sub_nl}"
        f" $digest=(Get-FileHash $ManifestPath).Hash.ToLowerInvariant(){sub_nl}"
        f" $resId=\"RES-M1C3-N2-$($digest.Substring(0,12).ToUpper())-$Job\"{sub_nl}"
        f" # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight/gate scope; SOLVE branch below stays methodc-only.{sub_nl}"
        f" $isBootstrapDc = ($j.job_kind -eq 'DATACHECK_BOOTSTRAP' -and $batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') -and -not $j.depends_on){sub_nl}"
        f" if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred -or $rc03v4Stage1Pred -or $g0Exp5Pred){{{sub_nl}"
        f"  $dcStem = if($j.datacheck){{ $j.datacheck -replace '\\.dat$','' }} else {{ 'PK_C3_STAGE_N2_C1_CONSTR_DC' }}{sub_nl}"
        f"  if($g0Exp5Pred){{{sub_nl}"
        f"   $pythonExe=(Get-Command python -ErrorAction Stop).Source{sub_nl}"
        f"   $g0CheckJson=& $pythonExe $g0TrustPath --verify-ps-routing --manifest $ManifestPath --job $Job --root $repo | Out-String | ConvertFrom-Json{sub_nl}"
        f"   if(-not $g0CheckJson.ok){{throw 'EXP_V5 G0 PS routing/ledger dependency check failed'}}{sub_nl}"
        f"   $pkgDir=[IO.Path]::GetDirectoryName($ManifestPath){sub_nl}"
        f"   $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\")){sub_nl}"
        f"   foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256','cb_obstacle_v1.txt','cb_obstacle_v1.sha256')){{{sub_nl}"
        f"    $cfLocal=Join-Path $pkgDir $cfn{sub_nl}"
        f"    $cfBytes=[IO.File]::ReadAllBytes($cfLocal){sub_nl}"
        f"    if($cfBytes.Length -gt 8192){{{sub_nl}"
        f"     & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -UploadFile $cfLocal -RemotePath \"$run/$cfn\"{sub_nl}"
        f"    }}else{{{sub_nl}"
        f"     $cfb64=[Convert]::ToBase64String($cfBytes){sub_nl}"
        f"     & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/$cfn $cfb64\"{sub_nl}"
        f"    }}{sub_nl}"
        f"    if($LASTEXITCODE -ne 0){{throw \"EXP_V5 G0 contract file deploy failed before qsub: $cfn\"}}{sub_nl}"
        f"   }}{sub_nl}"
        f"   if($j.job_kind -eq 'DATACHECK'){{{{{sub_nl}" if False else ""
    )
    # Build exact old_block accurately cleanly:
    old_anchor_start = " $payload=@{toolCall=@{args=@{CommandLine=$j.command}}}|ConvertTo-Json -Depth 5 -Compress"
    old_anchor_end = "   if($j.job_kind -eq 'DATACHECK'){"
    assert old_anchor_start in sub_txt and old_anchor_end in sub_txt
    i0 = sub_txt.index(old_anchor_start)
    i1 = sub_txt.index(old_anchor_end)
    new_pre_gate = (
        f" if($g0Exp5Pred){{{sub_nl}"
        f"  $pythonExe=(Get-Command python -ErrorAction Stop).Source{sub_nl}"
        f"  $g0CheckJson=& $pythonExe $g0TrustPath --verify-ps-routing --manifest $ManifestPath --job $Job --root $repo | Out-String | ConvertFrom-Json{sub_nl}"
        f"  if(-not $g0CheckJson.ok){{throw 'EXP_V5 G0 PS routing/ledger dependency check failed'}}{sub_nl}"
        f"  $pkgDir=[IO.Path]::GetDirectoryName($ManifestPath){sub_nl}"
        f"  $smallMap=@{{}}{sub_nl}"
        f"  foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256','cb_obstacle_v1.txt','cb_obstacle_v1.sha256')){{{sub_nl}"
        f"   $cfLocal=Join-Path $pkgDir $cfn{sub_nl}"
        f"   $cfBytes=[IO.File]::ReadAllBytes($cfLocal){sub_nl}"
        f"   if($cfBytes.Length -gt 8192){{{sub_nl}"
        f"    & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -UploadFile $cfLocal -RemotePath \"$run/$cfn\"{sub_nl}"
        f"    if($LASTEXITCODE -ne 0){{throw \"EXP_V5 G0 contract file deploy failed before reservation: $cfn\"}}{sub_nl}"
        f"   }}else{{$smallMap[$cfn]=[Convert]::ToBase64String($cfBytes)}}{sub_nl}"
        f"  }}{sub_nl}"
        f"  if($smallMap.Count -gt 0){{{sub_nl}"
        f"   $batchWrite=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,json,os,pathlib,sys; rd=pathlib.Path(sys.argv[1]); m=json.loads(base64.b64decode(sys.argv[2])); [((rd/(k+'.tmp.'+str(os.getpid()))).write_bytes(base64.b64decode(v)), os.replace(rd/(k+'.tmp.'+str(os.getpid())), rd/k)) for k,v in m.items()]\")){sub_nl}"
        f"   $map64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($smallMap|ConvertTo-Json -Compress))){sub_nl}"
        f"   & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $map64\"{sub_nl}"
        f"   if($LASTEXITCODE -ne 0){{throw 'EXP_V5 G0 batched small contract file deploy failed before reservation'}}{sub_nl}"
        f"  }}{sub_nl}"
        f" }}{sub_nl}"
        f" $payload=@{{toolCall=@{{args=@{{CommandLine=$j.command}}}}}}|ConvertTo-Json -Depth 5 -Compress{sub_nl}"
        f" $decision=$payload|& powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\qsub-safety-gate.ps1|ConvertFrom-Json{sub_nl}"
        f" if($decision.decision -ne 'allow'){{throw $decision.reason}}{sub_nl}"
        f" $digest=(Get-FileHash $ManifestPath).Hash.ToLowerInvariant(){sub_nl}"
        f" $resId=\"RES-M1C3-N2-$($digest.Substring(0,12).ToUpper())-$Job\"{sub_nl}"
        f" # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight/gate scope; SOLVE branch below stays methodc-only.{sub_nl}"
        f" $isBootstrapDc = ($j.job_kind -eq 'DATACHECK_BOOTSTRAP' -and $batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') -and -not $j.depends_on){sub_nl}"
        f" if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred -or $rc03v4Stage1Pred -or $g0Exp5Pred){{{sub_nl}"
        f"  $dcStem = if($j.datacheck){{ $j.datacheck -replace '\\.dat$','' }} else {{ 'PK_C3_STAGE_N2_C1_CONSTR_DC' }}{sub_nl}"
        f"  if($g0Exp5Pred){{{sub_nl}"
        f"   $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\")){sub_nl}"
    )
    sub_txt = sub_txt[:i0] + new_pre_gate + sub_txt[i1:]
    cand_sub = CAND_V4 / "Submit-Mode1Batch.ps1"
    cand_sub.write_bytes(sub_txt.encode("utf-8"))
    sub_patch_sha = write_patch(live_sub, cand_sub, CAND_V4 / "Submit-Mode1Batch.ps1.patch", "scripts/hpc/Submit-Mode1Batch.ps1")

    # 2. exp_v5_g0_patch_trust_root.py (from live V10R3)
    live_tr = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
    tr_txt = live_tr.read_text(encoding="utf-8")
    old_c = 'P0_C1_R1_V3_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V3_SOLVE_EXACT_BINDING_V1"'
    new_c = old_c + '\nP0_C1_R1_V4_SOLVE_CONTRACT_ID = "EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1"'
    assert old_c in tr_txt
    tr_txt = tr_txt.replace(old_c, new_c, 1)

    p0_v4_prof = f'''        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    }},
    P0_C1_R1_V4_SOLVE_CONTRACT_ID: {{
        "contract_id": P0_C1_R1_V4_SOLVE_CONTRACT_ID,
        "manifest_sha256": "{s['solve_manifest_sha256']}",
        "technical_stage": "C1-2",
        "campaign_id": "CROSSBENCH_EXP_V5_R1_P0_CASE1_V4",
        "stage": 2,
        "stage_kind": "DONOR_SOLVE",
        "job": "PK_C1_C00_EXP5R1_DONOR_V4",
        "job_kind": "SOLVE",
        "execution_mode": "SOLVE",
        "operation": "P0_C1_C00_EXP5R1_DONOR_V4_SOLVE",
        "attempt_id": "P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "auth_id": "P0-C1-C00-EXP5R1-V4-SOLVE-AUTH-0001",
        "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
        "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve",
        "pbs": "submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs",
        "pbs_sha256": "{s['solve_pbs_sha256']}",
        "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\.agents\\\\scripts\\\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entry_imfdfkmq /scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"',
        "cb_exec_mode_sha256": "{s['solve_cb_exec_mode_sha256']}",
        "cb_attempt_auth_sha256": "{s['solve_cb_attempt_auth_sha256']}",
        "uel_filename": EXP_V5_R1_FILENAME,
        "uel_sha256": EXP_V5_R1_UEL_SHA,
        "uel_anchor_sha256": EXP_V5_R1_ANCHOR_SHA,
        "deck_filename": "PK_C1_C00_EXP5R1_DONOR_V3.inp",
        "deck_sha256": "{s['deck_sha256']}",
        "deck_heading": "EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3",
        "mesh_sha256": "{sha256_v3_mesh() if False else '9F983914FB4026A3FE62D04E1F46D2846353E7DE38433CF6FFCFFF4247D0A8F0'}",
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

    anchor = '''        "predecessor_contract_id": P0_C1_R1_V3_DC_CONTRACT_ID,
        "abaqus_mode_flag": "interactive",
    },'''
    assert anchor in tr_txt
    tr_txt = tr_txt.replace(anchor, p0_v4_prof, 1)
    cand_tr = CAND_V4 / "exp_v5_g0_patch_trust_root.py"
    cand_tr.write_bytes(tr_txt.encode("utf-8"))
    tr_patch_sha = write_patch(live_tr, cand_tr, CAND_V4 / "exp_v5_g0_patch_trust_root.py.patch", "scripts/hpc/exp_v5_g0_patch_trust_root.py")

    # 3. preflight_package49_authorization.py (from live V10R3)
    live_pf = REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"
    pf_txt = live_pf.read_text(encoding="utf-8")
    pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',\r\n    },\r\n}"
    if pf_anchor not in pf_txt:
        pf_anchor = "        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',\n    },\n}"
    nl = "\r\n" if "\r\n" in pf_anchor else "\n"
    v3_dc_man_sha_u = sha256_upper(V3_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json")
    pf_add = (
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',{nl}"
        f"    }},{nl}"
        f"    'EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1': {{{nl}"
        f"        'stage': 2, 'job_kind': 'SOLVE', 'job': 'PK_C1_C00_EXP5R1_DONOR_V4',{nl}"
        f"        'run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve',{nl}"
        f"        'uel_file': 'f42_mixed_uel_committed_obstacle_exp_v5_r1.for',{nl}"
        f"        'uel_sha': '{s['uel_sha256']}',{nl}"
        f"        'manifest_sha': '{s['solve_manifest_sha256']}',{nl}"
        f"        'pbs_sha': '{s['solve_pbs_sha256']}',{nl}"
        f"        'dc_contract_id': 'EXP_V5_R1_P0_C1_C00_V3_DC_EXACT_BINDING_V1',{nl}"
        f"        'dc_reservation_id': 'RES-M1P0-C1-C00-EXP5R1-V3-DC-0001',{nl}"
        f"        'dc_job': 'PK_C1_C00_EXP5R1_DONOR_V3_DC',{nl}"
        f"        'dc_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc',{nl}"
        f"        'dc_manifest_sha': '{v3_dc_man_sha_u}',{nl}"
        f"        'dc_attempt_prefix': 'pk_c1_c00_exp5r1_donor_v3_dc_',{nl}"
        f"        'deck_heading': 'EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3',{nl}"
        f"    }},{nl}"
        f"}}"
    )
    assert pf_anchor in pf_txt
    pf_txt = pf_txt.replace(pf_anchor, pf_add, 1)
    cand_pf = CAND_V4 / "preflight_package49_authorization.py"
    cand_pf.write_bytes(pf_txt.encode("utf-8"))
    pf_patch_sha = write_patch(live_pf, cand_pf, CAND_V4 / "preflight_package49_authorization.py.patch", "scripts/hpc/preflight_package49_authorization.py")

    # 4. .agents/scripts/Invoke-GuardedSsh.ps1 (from live V10R3)
    live_ssh = REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
    ssh_txt = live_ssh.read_text(encoding="utf-8")
    ssh_nl = "\r\n" if "\r\n" in ssh_txt else "\n"
    ssh_old_line = "    $isP0C1V3SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V3\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    ssh_new_lines = (
        ssh_old_line + ssh_nl
        + "    $isP0C1V4SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/(?:preflight_package49_authorization\\.py|g0_stage1_terminal_receipt\\.json|PK_C1_C00_EXP5R1_DONOR_V3\\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\\.for|job_notifications\\.sh|n2_execution_guard\\.py|submit_PK_C1_C00_EXP5R1_DONOR_V4\\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST\\.json|cb_exec_mode_v3\\.(?:txt|sha256)|cb_attempt_auth_v1\\.(?:txt|sha256)|cb_obstacle_v1\\.(?:txt|sha256))$')"
    )
    assert ssh_old_line in ssh_txt
    ssh_txt = ssh_txt.replace(ssh_old_line, ssh_new_lines, 1)
    ssh_cond_old = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1V2DcUpload -or $isP0C1V2SolveUpload -or $isP0C1V3DcUpload -or $isP0C1V3SolveUpload) -or"
    ssh_cond_new = "-not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1V2DcUpload -or $isP0C1V2SolveUpload -or $isP0C1V3DcUpload -or $isP0C1V3SolveUpload -or $isP0C1V4SolveUpload) -or"
    assert ssh_cond_old in ssh_txt
    ssh_txt = ssh_txt.replace(ssh_cond_old, ssh_cond_new, 1)
    cand_ssh = CAND_V4 / "Invoke-GuardedSsh.ps1"
    cand_ssh.write_bytes(ssh_txt.encode("utf-8"))
    ssh_patch_sha = write_patch(live_ssh, cand_ssh, CAND_V4 / "Invoke-GuardedSsh.ps1.patch", ".agents/scripts/Invoke-GuardedSsh.ps1")

    unchanged = {
        "scripts/hpc/mode1_execution_gate.py": sha256_upper(REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"),
        "scripts/hpc/Invoke-Mode1Execution.ps1": sha256_upper(REPO_ROOT / "scripts/hpc/Invoke-Mode1Execution.ps1"),
    }

    csum = {
        "schema": "EXP_V5_R1_P0_CASE1_V4_CONTROLLER_CANDIDATE_V10R4",
        "deployment_status": "ISOLATED_NON_EXECUTABLE_DRAFT_NOT_DEPLOYED_LIVE",
        "base_live_controller_version": "V10R3_APPROVED_HND-C22R-G0EXP5R1-20261216-006",
        "changed_files_count": 4,
        "unchanged_live_files_count": 2,
        "changed_files": [
            {
                "target": "scripts/hpc/Submit-Mode1Batch.ps1",
                "before_live_v10r3_sha256": sha256_upper(live_sub),
                "after_candidate_sha256": sha256_upper(cand_sub),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/Submit-Mode1Batch.ps1",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/Submit-Mode1Batch.ps1.patch",
                "patch_sha256": sub_patch_sha,
            },
            {
                "target": "scripts/hpc/exp_v5_g0_patch_trust_root.py",
                "before_live_v10r3_sha256": sha256_upper(live_tr),
                "after_candidate_sha256": sha256_upper(cand_tr),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/exp_v5_g0_patch_trust_root.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/exp_v5_g0_patch_trust_root.py.patch",
                "patch_sha256": tr_patch_sha,
            },
            {
                "target": "scripts/hpc/preflight_package49_authorization.py",
                "before_live_v10r3_sha256": sha256_upper(live_pf),
                "after_candidate_sha256": sha256_upper(cand_pf),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/preflight_package49_authorization.py",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/preflight_package49_authorization.py.patch",
                "patch_sha256": pf_patch_sha,
            },
            {
                "target": ".agents/scripts/Invoke-GuardedSsh.ps1",
                "before_live_v10r3_sha256": sha256_upper(live_ssh),
                "after_candidate_sha256": sha256_upper(cand_ssh),
                "candidate_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/Invoke-GuardedSsh.ps1",
                "patch_path": "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/Invoke-GuardedSsh.ps1.patch",
                "patch_sha256": ssh_patch_sha,
            },
        ],
        "unchanged_live_files": unchanged,
    }
    cp = CAND_V4 / "CANDIDATE_SUMMARY.json"
    cp.write_text(json.dumps(csum, indent=2) + "\n", encoding="utf-8")
    return csum


def main() -> int:
    s = build_v4_solve_package()
    c = build_v10r4_candidate(s)
    print(json.dumps({"v4_summary": s, "v10r4_candidate": c}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
