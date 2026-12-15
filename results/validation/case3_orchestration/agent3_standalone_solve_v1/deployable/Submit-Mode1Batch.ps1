[CmdletBinding()]
param([Parameter(Mandatory)][string]$ManifestPath,[Parameter(Mandatory)][string]$Job,[switch]$DryRun)
$ErrorActionPreference='Stop'
$repo='D:\Master thesis\Adaptive remeshing'
$ManifestPath=[IO.Path]::GetFullPath($ManifestPath)
if(-not $ManifestPath.StartsWith((Join-Path $repo 'models/pandey_kumar_mode1/'),[StringComparison]::OrdinalIgnoreCase)){throw 'Manifest outside Mode-I models'}
$batch=Get-Content $ManifestPath -Raw|ConvertFrom-Json
$candidates=@($batch.jobs|Where-Object {$_.id -ceq $Job})
if($candidates.Count -ne 1){throw 'Job absent or ambiguous'}
$j=$candidates[0];$run=$batch.remote_run_dir
if($run -notmatch '^/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+$' -or $run.Contains('..') -or $j.pbs -notmatch '^submit_(?:M1_)?[A-Za-z0-9_]+\.pbs$'){throw 'Unsafe execution path'}
$remote='qsub -q entry_imfdfkmq '+$run+'/'+$j.pbs
$expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "'+$remote+'"'
if($j.command -cne $expected){throw 'Command outside exact guarded adapter'}
if($DryRun){Write-Output "DRY_RUN: $Job; exact command, atomic gate, PBS receipt, dual-channel SUBMITTED; no remote execution";return}
# Case 3 standalone SOLVE external predecessor (iter42 ORCH42-03 explicit
# opt-in, exact-pinned contract). Cannot be activated by an arbitrary generic
# v2 manifest: every pinned field must match exactly or this throws before any
# reservation / binding deployment / qsub.
$standalonePred=$false
$standaloneContract=$null
$standalonePin=$null
if($batch.PSObject.Properties['standalone_solve_contract'] -and $batch.standalone_solve_contract){
 $standaloneContract=[string]$batch.standalone_solve_contract
 if($standaloneContract -ne 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'){throw 'Unknown standalone SOLVE contract'}
 $standaloneKey=[string]$batch.standalone_solve_contract_key
 $standalonePins=@{
  'C07'=@{adapter='mode1-qualified-batch-v2';correlation='HND-C22R-C07B45K-20261215-001';pbs='1428732.mmaster02';reservation='RES-C3PROSP-C07-DC-325';executed_prefix='C0AAB3F7';classification='TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE';receipt_file='C3_PROSP_C07_DC_RECEIPT.json';receipt_sha='3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724';input='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel='CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6';allowance='C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001'}
 }
 if(-not $standalonePins.ContainsKey($standaloneKey)){throw 'Unknown standalone SOLVE contract identity'}
 $standalonePin=$standalonePins[$standaloneKey]
 $ok = ($batch.adapter -eq $standalonePin.adapter -and @($batch.jobs).Count -eq 1 -and $j.job_kind -eq 'SOLVE' -and -not $j.depends_on -and $batch.external_predecessor_required -eq $true -and ([string]$batch.external_predecessor_pbs_job_id) -eq $standalonePin.pbs -and ([string]$batch.external_predecessor_reservation) -eq $standalonePin.reservation -and ([string]$batch.external_predecessor_executed_manifest).ToUpperInvariant() -eq $standalonePin.executed_prefix -and ([string]$batch.external_predecessor_compliance_classification) -eq $standalonePin.classification -and ([string]$batch.external_predecessor_receipt_file) -eq $standalonePin.receipt_file -and ([string]$batch.external_predecessor_receipt_sha256).ToUpperInvariant() -eq $standalonePin.receipt_sha -and ([string]$batch.input_sha256).ToLowerInvariant() -eq $standalonePin.input.ToLowerInvariant() -and ([string]$batch.uel_sha256).ToLowerInvariant() -eq $standalonePin.uel.ToLowerInvariant() -and ([string]$batch.authorization_correlation_id) -eq $standalonePin.correlation -and ([string]$batch.allowance_id) -eq $standalonePin.allowance -and $batch.allowance_max_submissions -eq 1 -and $batch.max_submissions -eq 1 -and $j.max_submissions -eq 1 -and $batch.automatic_retry -eq $false -and ([string]$batch.files.PSObject.Properties[$j.input].Value).ToLowerInvariant() -eq $standalonePin.input.ToLowerInvariant() -and ([string]$batch.files.PSObject.Properties[$j.user_subroutine].Value).ToLowerInvariant() -eq $standalonePin.uel.ToLowerInvariant() -and ([string]$batch.files.PSObject.Properties[$standalonePin.receipt_file].Value).ToUpperInvariant() -eq $standalonePin.receipt_sha)
 if(-not $ok){throw 'Standalone SOLVE manifest does not match the pinned external-predecessor contract'}
 $standalonePred=$true
}elseif($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){
 throw 'Standalone external predecessor contract identifier missing'
}
Push-Location $repo
try{
 # Install the notification-only helper before reserving the submission slot.
 $helper=[IO.File]::ReadAllText((Join-Path $repo 'scripts/hpc/notify_mode1_submitted.sh')).Replace("`r`n","`n")
 $helper64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($helper))
 $install="import base64,pathlib,sys; p=pathlib.Path(sys.argv[1]); p.write_bytes(base64.b64decode(sys.argv[2])); print('Notification helper ready')"
 $code64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($install))
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $code64 $run/notify_mode1_submitted.sh $helper64"
 if($LASTEXITCODE -ne 0){throw 'Notification helper preparation failed before reservation'}
 $payload=@{toolCall=@{args=@{CommandLine=$j.command}}}|ConvertTo-Json -Depth 5 -Compress
 $decision=$payload|& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\qsub-safety-gate.ps1|ConvertFrom-Json
 if($decision.decision -ne 'allow'){throw $decision.reason}
 $digest=(Get-FileHash $ManifestPath).Hash.ToLowerInvariant()
 $resId="RES-M1C3-N2-$($digest.Substring(0,12).ToUpper())-$Job"
 # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight/gate scope; SOLVE branch below stays methodc-only.
 $isBootstrapDc = ($j.job_kind -eq 'DATACHECK_BOOTSTRAP' -and $batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') -and -not $j.depends_on)
 if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred){
  $dcStem = if($j.datacheck){ $j.datacheck -replace '\.dat$','' } else { 'PK_C3_STAGE_N2_C1_CONSTR_DC' }
  if($isBootstrapDc){
   $bindObj=@{reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$dcStem;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_DC_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 DC reservation binding deploy failed before qsub'}
  }elseif($standalonePred){
   # Standalone Case 3 SOLVE: deploy the uniquely bound
   # M1_MC_C3_SOLVE_BINDING.json and its scientific review evidence atomically
   # BEFORE qsub. The binding carries every accepted-predecessor, review and
   # allowance pin; the PBS verifier rejects missing/stale/unrelated/modified
   # evidence before any solver launch.
   $revPath=Join-Path $repo ([string]$batch.dependency_review_path)
   if(-not (Test-Path -LiteralPath $revPath)){throw 'Missing dependency_review_path before standalone Case 3 SOLVE submission'}
   $revSha=(Get-FileHash -LiteralPath $revPath -Algorithm SHA256).Hash.ToUpperInvariant()
   $revObj=Get-Content -LiteralPath $revPath -Raw -Encoding UTF8|ConvertFrom-Json
   if([string]$revObj.scientific_review -ne 'PASS'){throw 'Standalone SOLVE scientific review has not passed'}
   if(([string]$revObj.batch_manifest_sha256).ToLowerInvariant() -ne $digest){throw 'Standalone SOLVE scientific review manifest binding mismatch'}
   if([string]$revObj.authorization_correlation_id -ne $standalonePin.correlation){throw 'Standalone SOLVE scientific review Decision A correlation mismatch'}
   if([string]$revObj.predecessor_pbs_job_id -ne $standalonePin.pbs){throw 'Standalone SOLVE scientific review predecessor PBS job id mismatch'}
   if([string]$revObj.predecessor_reservation_id -ne $standalonePin.reservation){throw 'Standalone SOLVE scientific review predecessor reservation mismatch'}
   if(([string]$revObj.datacheck_receipt_sha256).ToUpperInvariant() -ne $standalonePin.receipt_sha){throw 'Standalone SOLVE scientific review receipt binding mismatch'}
   $revB64=[Convert]::ToBase64String([IO.File]::ReadAllBytes($revPath))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/C3_STANDALONE_SOLVE_REVIEW.json $revB64"
   if($LASTEXITCODE -ne 0){throw 'Standalone Case 3 SOLVE scientific review deploy failed before qsub'}
   $bindObj=@{standalone_contract=$standaloneContract;job_id=$Job;solve_reservation_id=$resId;manifest_sha256=$digest.ToUpper();inp_sha256=([string]$batch.files.PSObject.Properties[$j.input].Value).ToUpper();uel_sha256=([string]$batch.files.PSObject.Properties[$j.user_subroutine].Value).ToUpper();external_predecessor_pbs_job_id=$standalonePin.pbs;external_predecessor_reservation=$standalonePin.reservation;external_predecessor_executed_manifest=$standalonePin.executed_prefix;external_predecessor_receipt_sha256=$standalonePin.receipt_sha;expected_scientific_review_sha256=$revSha;authorization_correlation_id=$standalonePin.correlation;allowance_id=$standalonePin.allowance}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_SOLVE_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Standalone Case 3 SOLVE cryptographic binding deploy failed before qsub'}
  }elseif($j.job_kind -eq 'SOLVE'){
   $revPath=Join-Path $repo $batch.dependency_review_path
   if(-not (Test-Path -LiteralPath $revPath)){throw 'Missing dependency_review_path before Case 3 SOLVE submission'}
   $revSha=(Get-FileHash $revPath).Hash.ToUpperInvariant()
   $revObj=Get-Content $revPath -Raw -Encoding UTF8|ConvertFrom-Json
   $revB64=[Convert]::ToBase64String([IO.File]::ReadAllBytes($revPath))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/N2_DC_SCIENTIFIC_REVIEW.json $revB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 SOLVE scientific review deploy failed before qsub'}
   $bindObj=@{solve_reservation_id=$resId;manifest_sha256=$digest.ToUpper();expected_dc_job=$dcStem;expected_dc_pbs_job_id=$revObj.predecessor_pbs_job_id;expected_dc_reservation_id=$revObj.predecessor_reservation_id;expected_dc_receipt_sha256=$revObj.datacheck_receipt_sha256.ToUpper();expected_scientific_review_sha256=$revSha;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_SOLVE_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 SOLVE cryptographic binding deploy failed before qsub'}
  }
 }
 $result=& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $remote
 $status=$LASTEXITCODE
 Write-Output $result
 if($status -ne 0){throw 'Submission status uncertain or failed; inspect scheduler and ledger; never repeat automatically'}
 $id=($result|Out-String).Trim()
 if($id -notmatch '^\d+\.mmaster02$'){throw 'Unrecognized scheduler response; reconcile scheduler; no retry'}
 $receipt=Join-Path $repo 'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
 $all=if(Test-Path -LiteralPath $receipt){Get-Content $receipt -Raw|ConvertFrom-Json}else{[pscustomobject]@{}}
 if(-not $all.PSObject.Properties[$digest]){$all|Add-Member -NotePropertyName $digest -NotePropertyValue ([pscustomobject]@{})}
 $entries=$all.PSObject.Properties[$digest].Value
 if($entries.PSObject.Properties[$Job]){throw "PBS accepted $id; previous receipt exists; reconcile without resubmission"}
 $entries|Add-Member -NotePropertyName $Job -NotePropertyValue @{pbs_job_id=$id;reservation_id=$resId;submitted_at=[DateTimeOffset]::UtcNow.ToString('o');command_sha256=$j.command_sha256}
 $tmp=$receipt+'.tmp';[IO.File]::WriteAllText($tmp,($all|ConvertTo-Json -Depth 20),[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $tmp -Destination $receipt -Force
 $name=[IO.Path]::GetFileNameWithoutExtension($j.pbs).Replace('submit_','')
 Add-Content -LiteralPath (Join-Path $repo 'project_coordination/HPC_JOB_LEDGER.csv') -Value "$id,$name,$run,,entry_imfdfkmq,$([DateTimeOffset]::UtcNow.ToString('o')),SUBMITTED,,STANDING_MODE1_V2_ACCEPTED_ONCE,$($batch.files.PSObject.Properties[$j.input].Value)"
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "bash $run/notify_mode1_submitted.sh $run $id $name"
 if($LASTEXITCODE -ne 0){throw "PBS accepted $id; notification failed; preserve job and retry notification only"}
}finally{Pop-Location}
