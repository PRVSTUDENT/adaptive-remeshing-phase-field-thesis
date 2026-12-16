#!/usr/bin/env python3
"""Build isolated V10R4-R2 controller candidate (controller_p0_case1_candidate_v4_r2/) closing P0-V4-R01..R04.

Preserves unchanged:
  - Live V10R3 scripts/hpc/* & .agents/scripts/Invoke-GuardedSsh.ps1
  - Historical controller_p0_case1_candidate_v4/ & test_p0_case1_exp5r1_v4_candidate.py
  - Approved P0 V4 physical solve package (3B5981F1 manifest, 5DF9EB11 PBS, FC10EA02 deck, 40D3803C UEL, 21930AC3 obstacle)
  - Approved V10R4 preflight_package49_authorization.py (38C8D88B) & Invoke-GuardedSsh.ps1 (12B9A6CA)
Changes only vs V10R4:
  - Submit-Mode1Batch.ps1: read-only --verify-pre-reservation BEFORE helper/staging, bounded encoded command length
    (<16384 chars) per-file atomic os.replace batching + guarded -UploadFile for >8KB, complete remote staged-byte
    SHA-256 verification BEFORE qsub-safety-gate.ps1, then POST-reservation --verify-ps-routing BEFORE qsub.
  - exp_v5_g0_patch_trust_root.py: adds read-only --verify-pre-reservation CLI while keeping --verify-ps-routing
    strictly requiring an active exact reservation in MODE1_EXECUTION_LEDGER.json.
"""
from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path
import shutil

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
CAND_V4 = V2_RES / "controller_p0_case1_candidate_v4"
CAND_V4_R2 = V2_RES / "controller_p0_case1_candidate_v4_r2"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def unified_diff(old_txt: str, new_txt: str, rel: str) -> str:
    return "".join(
        difflib.unified_diff(
            old_txt.splitlines(keepends=True),
            new_txt.splitlines(keepends=True),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
        )
    )


def main() -> int:
    CAND_V4_R2.mkdir(parents=True, exist_ok=True)

    # 1. exp_v5_g0_patch_trust_root.py: start from V10R4 candidate (which equals live V10R3 + P0 V4 profile)
    # and add --verify-pre-reservation read-only CLI while preserving --verify-ps-routing post-reservation semantics.
    live_tr_p = REPO_ROOT / "scripts/hpc/exp_v5_g0_patch_trust_root.py"
    v4_tr_p = CAND_V4 / "exp_v5_g0_patch_trust_root.py"
    live_tr_txt = live_tr_p.read_text(encoding="utf-8")
    v4_tr_txt = v4_tr_p.read_text(encoding="utf-8")

    old_main_anchor = "def main() -> int:\n"
    i_m = v4_tr_txt.index(old_main_anchor)
    new_main = '''def verify_pre_reservation_readonly(manifest_path: Path, job_id: str, root: Path) -> dict:
    """Read-only pre-reservation validation for G0/P0 packages; creates NO reservation."""
    mpath = manifest_path.resolve()
    batch = json.loads(mpath.read_text(encoding="utf-8"))
    files = batch.get("files") or {}
    jobs = [j for j in batch.get("jobs", []) if j.get("id") == job_id]
    _req(len(jobs) == 1, "Job missing/ambiguous in G0 manifest")
    prof = validate_g0_manifest(batch, files, jobs[0], mpath)

    lpath = Path(root) / "project_coordination" / "MODE1_EXECUTION_LEDGER.json"
    _req(lpath.is_file(), "MODE1_EXECUTION_LEDGER.json missing for pre-reservation validation")
    data = json.loads(lpath.read_text(encoding="utf-8"))

    ctrl_res_id = f"RES-M1C3-N2-{prof['manifest_sha256'][:12]}-{prof['job']}"
    ctrl_res_map = data.get("reservations") or {}
    _req(ctrl_res_id not in ctrl_res_map, f"Conflicting or consumed controller reservation: {ctrl_res_id}")

    sub_path = Path(root) / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json"
    if sub_path.is_file():
        sub_all = json.loads(sub_path.read_text(encoding="utf-8"))
        dk = prof["manifest_sha256"]
        existing_sub = ((sub_all.get(dk.lower()) or sub_all.get(dk) or {}).get(prof["job"]))
        _req(existing_sub is None, f"Submission receipt already exists for {prof['job']} ({dk[:12]})")

    # assert_g0_dependency_ready verifies prof['reservation_id'] is NOT in g0_exp5_reservations
    # and, for Stage 2, authenticates the Stage-1 terminal receipt & MODE1_BATCH_SUBMISSIONS binding.
    shadow_data = json.loads(json.dumps(data))
    assert_g0_dependency_ready(batch, shadow_data, root=Path(root))
    return {
        "ok": True,
        "mode": "pre_reservation_read_only",
        "stage": prof["stage"],
        "job": prof["job"],
        "reservation_id": prof["reservation_id"],
        "controller_reservation_id": ctrl_res_id,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-pre-reservation", action="store_true")
    parser.add_argument("--verify-ps-routing", action="store_true")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--job", required=True)
    parser.add_argument("--root", required=True)
    args = parser.parse_args()
    if args.verify_pre_reservation:
        out = verify_pre_reservation_readonly(Path(args.manifest), args.job, Path(args.root))
        print(json.dumps(out))
        return 0
    if args.verify_ps_routing:
        mpath = Path(args.manifest).resolve()
        batch = json.loads(mpath.read_text(encoding="utf-8"))
        files = batch.get("files") or {}
        jobs = [j for j in batch.get("jobs", []) if j.get("id") == args.job]
        _req(len(jobs) == 1, "Job missing/ambiguous in G0 manifest")
        prof = validate_g0_manifest(batch, files, jobs[0], mpath)
        lpath = Path(args.root) / "project_coordination" / "MODE1_EXECUTION_LEDGER.json"
        _req(lpath.is_file(), "MODE1_EXECUTION_LEDGER.json missing for G0 PS routing")
        data = json.loads(lpath.read_text(encoding="utf-8"))
        res_map = data.get("g0_exp5_reservations") or {}
        rrec = res_map.get(prof["reservation_id"])
        _req(isinstance(rrec, dict) and str(rrec.get("manifest_sha256") or "").upper() == prof["manifest_sha256"],
             f"G0 reservation {prof['reservation_id']} not active in ledger")
        if prof["stage"] == 2:
            shadow = dict(data)
            shadow["g0_exp5_reservations"] = {}
            assert_g0_dependency_ready(batch, shadow, root=Path(args.root))
        print(json.dumps({"ok": True, "mode": "post_reservation_active", "stage": prof["stage"], "job": prof["job"], "reservation_id": prof["reservation_id"]}))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''
    cand_tr_txt = v4_tr_txt[:i_m] + new_main
    cand_tr_p = CAND_V4_R2 / "exp_v5_g0_patch_trust_root.py"
    cand_tr_p.write_text(cand_tr_txt, encoding="utf-8")
    cand_tr_patch_p = CAND_V4_R2 / "exp_v5_g0_patch_trust_root.py.patch"
    cand_tr_patch_p.write_text(unified_diff(live_tr_txt, cand_tr_txt, "scripts/hpc/exp_v5_g0_patch_trust_root.py"), encoding="utf-8")

    # 2. Submit-Mode1Batch.ps1: build cleanly from LIVE V10R3 Submit-Mode1Batch.ps1!
    live_sub_p = REPO_ROOT / "scripts/hpc/Submit-Mode1Batch.ps1"
    live_sub_txt = live_sub_p.read_text(encoding="utf-8")
    anchor_start = " # Install the notification-only helper before reserving the submission slot."
    anchor_end = " $payload=@{toolCall=@{args=@{CommandLine=$j.command}}}|ConvertTo-Json -Depth 5 -Compress\n"
    if anchor_start not in live_sub_txt:
        anchor_start = " $helper=[IO.File]::ReadAllText((Join-Path $repo 'scripts/hpc/notify_mode1_submitted.sh')).Replace(\"`r`n\",\"`n\")"
    i0 = live_sub_txt.index(anchor_start)
    i1 = live_sub_txt.index(anchor_end)

    pre_res_block = (
        " function Invoke-G0TrustRootPy([string]$PyExe,[string]$ScriptPath,[string[]]$ScriptArgs){\n"
        "  $psi=[Diagnostics.ProcessStartInfo]::new($PyExe)\n"
        "  $q=@($ScriptPath)+$ScriptArgs|ForEach-Object{'\"'+($_.Replace('\"','\\\"'))+'\"'}\n"
        "  $psi.Arguments=($q -join ' ')\n"
        "  $psi.UseShellExecute=$false;$psi.CreateNoWindow=$true\n"
        "  $psi.RedirectStandardInput=$true;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true\n"
        "  $p=[Diagnostics.Process]::new();$p.StartInfo=$psi\n"
        "  try{\n"
        "   if(-not $p.Start()){throw \"Failed to start $PyExe\"}\n"
        "   $p.StandardInput.Close()\n"
        "   $outT=$p.StandardOutput.ReadToEndAsync();$errT=$p.StandardError.ReadToEndAsync()\n"
        "   if(-not $p.WaitForExit(120000)){$p.Kill();throw \"Trust-root helper timeout: $ScriptPath\"}\n"
        "   [Threading.Tasks.Task]::WaitAll($outT,$errT)\n"
        "   return @{rc=$p.ExitCode;out=$outT.Result.Trim();err=$errT.Result.Trim()}\n"
        "  }finally{$p.Dispose()}\n"
        " }\n"
        " # Stage 1 (G0/P0 read-only pre-reservation eligibility + dependency check BEFORE helper or contract staging)\n"
        " $traceFile=$env:MODE1_LIFECYCLE_TRACE_PATH\n"
        " if($g0Exp5Pred){\n"
        "  $pythonExe=(Get-Command python -ErrorAction Stop).Source\n"
        "  $g0PreRes=Invoke-G0TrustRootPy $pythonExe $g0TrustPath @('--verify-pre-reservation','--manifest',$ManifestPath,'--job',$Job,'--root',$repo)\n"
        "  if($g0PreRes.rc -ne 0 -or -not $g0PreRes.out){throw (\"EXP_V5 G0 pre-reservation validation failed: \" + $g0PreRes.err)}\n"
        "  $g0PreJson=$g0PreRes.out|ConvertFrom-Json\n"
        "  if(-not $g0PreJson.ok){throw 'EXP_V5 G0 pre-reservation validation returned ok=false'}\n"
        "  if($traceFile){Add-Content -LiteralPath $traceFile -Value '1_PRE_RESERVATION_VALIDATED'}\n"
        " }\n"
        " # Stage 2a: Install the notification-only helper before staging and reserving the submission slot.\n"
        " $helper=[IO.File]::ReadAllText((Join-Path $repo 'scripts/hpc/notify_mode1_submitted.sh')).Replace(\"`r`n\",\"`n\")\n"
        " $helper64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($helper))\n"
        " $install=\"import base64,pathlib,sys; p=pathlib.Path(sys.argv[1]); p.write_bytes(base64.b64decode(sys.argv[2])); print('Notification helper ready')\"\n"
        " $code64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($install))\n"
        " & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $code64 $run/notify_mode1_submitted.sh $helper64\"\n"
        " if($LASTEXITCODE -ne 0){throw 'Notification helper preparation failed before reservation'}\n"
        " if($traceFile){Add-Content -LiteralPath $traceFile -Value '2A_NOTIFICATION_HELPER_READY'}\n"
        " if($g0Exp5Pred){\n"
        "  # Stage 2b: Bounded contract-file staging BEFORE reservation (per-file atomic os.replace for <=8KB chunks with total encoded cmd <16384 chars; guarded -UploadFile for >8KB).\n"
        "  $pkgDir=[IO.Path]::GetDirectoryName($ManifestPath)\n"
        "  $expectedHashes=@{}\n"
        "  $smallItems=@()\n"
        "  foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256','cb_obstacle_v1.txt','cb_obstacle_v1.sha256')){\n"
        "   $cfLocal=Join-Path $pkgDir $cfn\n"
        "   $cfBytes=[IO.File]::ReadAllBytes($cfLocal)\n"
        "   $expectedHashes[$cfn]=([string]$batch.files.PSObject.Properties[$cfn].Value).ToLowerInvariant()\n"
        "   if($cfBytes.Length -gt 8192){\n"
        "    if($traceFile){Add-Content -LiteralPath $traceFile -Value \"2B_LARGE_UPLOAD_INVOKE:$cfn\"}\n"
        "    & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -UploadFile $cfLocal -RemotePath \"$run/$cfn\"\n"
        "    if($LASTEXITCODE -ne 0){throw \"EXP_V5 G0 large contract file UploadFile failed before reservation: $cfn\"}\n"
        "    if($traceFile){Add-Content -LiteralPath $traceFile -Value \"2B_LARGE_UPLOAD_OK:$cfn\"}\n"
        "   }else{$smallItems += @{name=$cfn; b64=[Convert]::ToBase64String($cfBytes)}}\n"
        "  }\n"
        "  $batchWrite=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,json,os,pathlib,sys; rd=pathlib.Path(sys.argv[1]); m=json.loads(base64.b64decode(sys.argv[2])); [((rd/(k+'.tmp.'+str(os.getpid()))).write_bytes(base64.b64decode(v)), os.replace(rd/(k+'.tmp.'+str(os.getpid())), rd/k)) for k,v in m.items()]; print('BATCH_STAGED_'+str(len(m)))\"))\n"
        "  $chunk=@{}\n"
        "  foreach($it in $smallItems){\n"
        "   $tryChunk=@{}\n"
        "   foreach($k in $chunk.Keys){$tryChunk[$k]=$chunk[$k]}\n"
        "   $tryChunk[$it.name]=$it.b64\n"
        "   $tryMap64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($tryChunk|ConvertTo-Json -Compress)))\n"
        "   $tryCmd=\"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $tryMap64\"\n"
        "   if($chunk.Count -gt 0 -and $tryCmd.Length -ge 16384){\n"
        "    $map64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($chunk|ConvertTo-Json -Compress)))\n"
        "    $fullCmd=\"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $map64\"\n"
        "    if($fullCmd.Length -ge 16384){throw \"EXP_V5 G0 batched small command length exceeded bound: $($fullCmd.Length)\"}\n"
        "    if($traceFile){Add-Content -LiteralPath $traceFile -Value \"2C_SMALL_BATCH_INVOKE:len=$($fullCmd.Length)\"}\n"
        "    & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand $fullCmd\n"
        "    if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 batched small contract file deploy failed before reservation'}\n"
        "    $chunk=@{$it.name=$it.b64}\n"
        "   }else{$chunk=$tryChunk}\n"
        "  }\n"
        "  if($chunk.Count -gt 0){\n"
        "   $map64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($chunk|ConvertTo-Json -Compress)))\n"
        "   $fullCmd=\"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $map64\"\n"
        "   if($fullCmd.Length -ge 16384){throw \"EXP_V5 G0 batched small command length exceeded bound: $($fullCmd.Length)\"}\n"
        "   if($traceFile){Add-Content -LiteralPath $traceFile -Value \"2C_SMALL_BATCH_INVOKE:len=$($fullCmd.Length)\"}\n"
        "   & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand $fullCmd\n"
        "   if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 batched small contract file deploy failed before reservation'}\n"
        "  }\n"
        "  # Stage 2d: Verify COMPLETE staged contract-file SHA-256 hashes remotely BEFORE reservation gate.\n"
        "  $verifyPy=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,hashlib,json,pathlib,sys; rd=pathlib.Path(sys.argv[1]); exp=json.loads(base64.b64decode(sys.argv[2])); bad=[k for k,h in sorted(exp.items()) if not (rd/k).is_file() or hashlib.sha256((rd/k).read_bytes()).hexdigest().lower()!=h]; sys.exit('STAGED_HASH_MISMATCH:'+','.join(bad)) if bad else print('STAGED_HASHES_VERIFIED_'+str(len(exp)))\"))\n"
        "  $exp64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($expectedHashes|ConvertTo-Json -Compress)))\n"
        "  & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $verifyPy $run $exp64\"\n"
        "  if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 pre-reservation remote staged-byte SHA-256 verification failed'}\n"
        "  if($traceFile){Add-Content -LiteralPath $traceFile -Value '2D_STAGED_HASHES_VERIFIED'}\n"
        " }\n"
    )

    # Now find the old $g0Exp5Pred block AFTER qsub-safety-gate.ps1 and replace it cleanly with post-reservation --verify-ps-routing + DC binding!
    old_post_gate_g0 = (
        "  if($g0Exp5Pred){\n"
        "   $pythonExe=(Get-Command python -ErrorAction Stop).Source\n"
        "   $g0CheckJson=& $pythonExe $g0TrustPath --verify-ps-routing --manifest $ManifestPath --job $Job --root $repo | Out-String | ConvertFrom-Json\n"
        "   if(-not $g0CheckJson.ok){throw 'EXP_V5 G0 PS routing/ledger dependency check failed'}\n"
        "   $pkgDir=[IO.Path]::GetDirectoryName($ManifestPath)\n"
        "   $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\"))\n"
        "   foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256','cb_obstacle_v1.txt','cb_obstacle_v1.sha256')){\n"
        "    $cfLocal=Join-Path $pkgDir $cfn\n"
        "    $cfBytes=[IO.File]::ReadAllBytes($cfLocal)\n"
        "    if($cfBytes.Length -gt 8192){\n"
        "     & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -UploadFile $cfLocal -RemotePath \"$run/$cfn\"\n"
        "    }else{\n"
        "     $cfb64=[Convert]::ToBase64String($cfBytes)\n"
        "     & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/$cfn $cfb64\"\n"
        "    }\n"
        "    if($LASTEXITCODE -ne 0){throw \"EXP_V5 G0 contract file deploy failed before qsub: $cfn\"}\n"
        "   }\n"
        "   if($j.job_kind -eq 'DATACHECK'){\n"
        "    $bindObj=@{reservation_id=[string]$batch.reservation_id;controller_reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$dcStem;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}\n"
        "    $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))\n"
        "    & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/M1_G0_DC_BINDING.json $bindB64\"\n"
        "    if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 DC reservation binding deploy failed before qsub'}\n"
        "   }\n"
    )
    tail_raw = live_sub_txt[i1:]
    # Trace reservation creation immediately after gate allow
    gate_allow_anchor = " if($decision.decision -ne 'allow'){throw $decision.reason}\n"
    assert gate_allow_anchor in tail_raw
    tail_raw = tail_raw.replace(
        gate_allow_anchor,
        gate_allow_anchor + " if($traceFile){Add-Content -LiteralPath $traceFile -Value '3_QSUB_SAFETY_GATE_RESERVED'}\n",
        1,
    )
    assert old_post_gate_g0 in tail_raw, "Could not locate post-gate $g0Exp5Pred block in live Submit-Mode1Batch.ps1"
    new_post_gate_g0 = (
        "  if($g0Exp5Pred){\n"
        "   # Stage 4: POST-reservation active-reservation & Stage-2 dependency check before qsub\n"
        "   $pythonExe=(Get-Command python -ErrorAction Stop).Source\n"
        "   $g0PostRes=Invoke-G0TrustRootPy $pythonExe $g0TrustPath @('--verify-ps-routing','--manifest',$ManifestPath,'--job',$Job,'--root',$repo)\n"
        "   if($g0PostRes.rc -ne 0 -or -not $g0PostRes.out){throw (\"EXP_V5 G0 post-reservation PS routing check failed: \" + $g0PostRes.err)}\n"
        "   $g0CheckJson=$g0PostRes.out|ConvertFrom-Json\n"
        "   if(-not $g0CheckJson.ok){throw 'EXP_V5 G0 post-reservation PS routing check returned ok=false'}\n"
        "   if($traceFile){Add-Content -LiteralPath $traceFile -Value '4_POST_RESERVATION_ROUTING_VERIFIED'}\n"
        "   if($j.job_kind -eq 'DATACHECK'){\n"
        "    $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(\"import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)\"))\n"
        "    $bindObj=@{reservation_id=[string]$batch.reservation_id;controller_reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$dcStem;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}\n"
        "    $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))\n"
        "    & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/M1_G0_DC_BINDING.json $bindB64\"\n"
        "    if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 DC reservation binding deploy failed before qsub'}\n"
        "   }\n"
    )
    tail_raw = tail_raw.replace(old_post_gate_g0, new_post_gate_g0, 1)

    qsub_anchor = " $result=& powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand $remote\n"
    assert qsub_anchor in tail_raw
    tail_raw = tail_raw.replace(qsub_anchor, " if($traceFile){Add-Content -LiteralPath $traceFile -Value '5_QSUB_INVOKE'}\n" + qsub_anchor, 1)

    notif_anchor = " & powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand \"bash $run/notify_mode1_submitted.sh $run $id $name\"\n"
    assert notif_anchor in tail_raw
    tail_raw = tail_raw.replace(notif_anchor, " if($traceFile){Add-Content -LiteralPath $traceFile -Value '6_RECEIPT_RECORDED'}\n" + notif_anchor, 1)

    cand_sub_txt = live_sub_txt[:i0] + pre_res_block + tail_raw
    cand_sub_p = CAND_V4_R2 / "Submit-Mode1Batch.ps1"
    cand_sub_p.write_text(cand_sub_txt, encoding="utf-8")
    cand_sub_patch_p = CAND_V4_R2 / "Submit-Mode1Batch.ps1.patch"
    cand_sub_patch_p.write_text(unified_diff(live_sub_txt, cand_sub_txt, "scripts/hpc/Submit-Mode1Batch.ps1"), encoding="utf-8")

    # 3 & 4. Copy unchanged preflight & Invoke-GuardedSsh + patches from CAND_V4 verbatim
    for fn in ("preflight_package49_authorization.py", "preflight_package49_authorization.py.patch",
               "Invoke-GuardedSsh.ps1", "Invoke-GuardedSsh.ps1.patch"):
        shutil.copy2(CAND_V4 / fn, CAND_V4_R2 / fn)

    changed_entries = [
        {
            "target": "scripts/hpc/Submit-Mode1Batch.ps1",
            "before_live_v10r3_sha256": sha256_upper(live_sub_p),
            "prior_rejected_v10r4_sha256": sha256_upper(CAND_V4 / "Submit-Mode1Batch.ps1"),
            "after_candidate_sha256": sha256_upper(cand_sub_p),
            "candidate_path": str(cand_sub_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_path": str(cand_sub_patch_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_sha256": sha256_upper(cand_sub_patch_p),
        },
        {
            "target": "scripts/hpc/exp_v5_g0_patch_trust_root.py",
            "before_live_v10r3_sha256": sha256_upper(live_tr_p),
            "prior_rejected_v10r4_sha256": sha256_upper(CAND_V4 / "exp_v5_g0_patch_trust_root.py"),
            "after_candidate_sha256": sha256_upper(cand_tr_p),
            "candidate_path": str(cand_tr_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_path": str(cand_tr_patch_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_sha256": sha256_upper(cand_tr_patch_p),
        },
        {
            "target": "scripts/hpc/preflight_package49_authorization.py",
            "before_live_v10r3_sha256": sha256_upper(REPO_ROOT / "scripts/hpc/preflight_package49_authorization.py"),
            "prior_rejected_v10r4_sha256": sha256_upper(CAND_V4 / "preflight_package49_authorization.py"),
            "after_candidate_sha256": sha256_upper(CAND_V4_R2 / "preflight_package49_authorization.py"),
            "identical_to_v10r4": True,
            "candidate_path": str((CAND_V4_R2 / "preflight_package49_authorization.py").relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_path": str((CAND_V4_R2 / "preflight_package49_authorization.py.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_sha256": sha256_upper(CAND_V4_R2 / "preflight_package49_authorization.py.patch"),
        },
        {
            "target": ".agents/scripts/Invoke-GuardedSsh.ps1",
            "before_live_v10r3_sha256": sha256_upper(REPO_ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"),
            "prior_rejected_v10r4_sha256": sha256_upper(CAND_V4 / "Invoke-GuardedSsh.ps1"),
            "after_candidate_sha256": sha256_upper(CAND_V4_R2 / "Invoke-GuardedSsh.ps1"),
            "identical_to_v10r4": True,
            "candidate_path": str((CAND_V4_R2 / "Invoke-GuardedSsh.ps1").relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_path": str((CAND_V4_R2 / "Invoke-GuardedSsh.ps1.patch").relative_to(REPO_ROOT)).replace("\\", "/"),
            "patch_sha256": sha256_upper(CAND_V4_R2 / "Invoke-GuardedSsh.ps1.patch"),
        },
    ]

    summary = {
        "schema": "EXP_V5_R1_P0_CASE1_V4_R2_CONTROLLER_CANDIDATE_V10R4_R2",
        "deployment_status": "ISOLATED_NON_EXECUTABLE_DRAFT_NOT_DEPLOYED_LIVE",
        "base_live_controller_version": "V10R3_APPROVED_HND-C22R-G0EXP5R1-20261216-006",
        "closes_hnd007_findings": ["P0-V4-R01", "P0-V4-R02", "P0-V4-R03", "P0-V4-R04"],
        "preserves_unchanged_p0_v4_solve_package": {
            "manifest_sha256": sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"),
            "pbs_sha256": sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"),
            "deck_sha256": sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/PK_C1_C00_EXP5R1_DONOR_V3.inp"),
            "uel_sha256": sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"),
            "obstacle_sha256": sha256_upper(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/cb_obstacle_v1.txt"),
            "stage1_dc_receipt_sha256": sha256_upper(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json"),
        },
        "changed_files_count": 4,
        "unchanged_live_files_count": 2,
        "changed_files": changed_entries,
        "unchanged_live_files": {
            "scripts/hpc/mode1_execution_gate.py": sha256_upper(REPO_ROOT / "scripts/hpc/mode1_execution_gate.py"),
            "scripts/hpc/Invoke-Mode1Execution.ps1": sha256_upper(REPO_ROOT / "scripts/hpc/Invoke-Mode1Execution.ps1"),
        },
    }
    (CAND_V4_R2 / "CANDIDATE_SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
