[CmdletBinding()]
param([string]$ManifestPath='', [switch]$VerifyOnly, [switch]$DryRun, [switch]$PrepareOnly, [switch]$AutoQueue, [string]$PreflightReport='', [switch]$StopAfterPreflight, [string]$G0Stage1ReceiptPath='')
$ErrorActionPreference='Stop'
if ($env:ADAPTIVE_REMESHING_OFFLINE_MODE -eq '1' -or $env:OFFLINE_RESEARCH_ONLY -eq '1') {
    throw 'BLOCKED_OFFLINE_MODE: HPC submission and remote execution are disabled during offline research maintenance.'
}
$repo=if($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\models\pandey_kumar_mode1'))){[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))}else{'D:\Master thesis\Adaptive remeshing'}
if(-not $ManifestPath){$ManifestPath=Join-Path $repo 'models/pandey_kumar_mode1/49_method_c_stage_c1_1_nonmatching_transfer/METHOD_C_STAGE_C1_1_AUTHORIZATION.json'}
$ManifestPath=[IO.Path]::GetFullPath($ManifestPath)
if(-not $ManifestPath.StartsWith((Join-Path $repo 'models/pandey_kumar_mode1/'),[StringComparison]::OrdinalIgnoreCase)){throw 'Manifest outside active Mode-I scope'}
$batch=Get-Content $ManifestPath -Raw|ConvertFrom-Json
foreach($property in $batch.files.PSObject.Properties){
 if([IO.Path]::GetFileName($property.Name) -cne $property.Name){throw 'Unsafe filename'}
 if((Get-FileHash (Join-Path (Split-Path -Parent $ManifestPath) $property.Name)).Hash.ToLowerInvariant() -cne $property.Value){throw "Candidate hash mismatch: $($property.Name)"}
}
$hasEntryq = @($batch.jobs | Where-Object { $_.queue -ceq 'entryq' }).Count
if($hasEntryq -gt 0 -and $hasEntryq -ne @($batch.jobs).Count){throw 'Mixed entryq and non-entryq queues in one batch prohibited'}
$selectedQueue = if($hasEntryq -gt 0){'entryq'}else{'entry_imfdfkmq'}
if($AutoQueue){
    $py = (Get-Command python -ErrorAction SilentlyContinue).Source
    if(-not $py){$py='C:\Users\pruth\AppData\Local\Programs\Python\Python313\python.exe'}
    $selector = Join-Path $repo 'scripts/hpc/mode1_queue_selector.py'
    $firstJob = $batch.jobs[0]
    $walltime = if($firstJob.walltime_hours){$firstJob.walltime_hours}else{1.0}
    $evalOutput = & $py $selector --walltime $walltime --json | Out-String | ConvertFrom-Json
    $selectedQueue = $evalOutput.selected_submission_queue
    $targetExecQueue = $evalOutput.selected_execution_queue
    $score = $evalOutput.effective_score
    $forecast = if($evalOutput.dispatch_forecast){$evalOutput.dispatch_forecast}else{'EARLIEST_START_UNDETERMINED'}
    $class = if($evalOutput.classification){$evalOutput.classification}else{'HEURISTIC_RECOMMENDATION_ONLY'}
    Write-Output "AUTO_QUEUE_SELECTION [$class]: selected '$selectedQueue' (target: $targetExecQueue, score: $score, forecast: $forecast, details: $($evalOutput.explanation))"
    if($firstJob.queue -and $firstJob.queue -ne $selectedQueue){
        Write-Output "AUTO_QUEUE_NOTICE: manifest declares queue '$($firstJob.queue)', auto-selected queue is '$selectedQueue'"
    }
}
if($DryRun){
    $autoMsg = if($AutoQueue){"; AutoQueue selected '$selectedQueue'"}else{""}
    Write-Output "DRY_RUN: technical preflight then once-only execution of ready jobs$autoMsg; no human authorization, issuer, grant pin or permit activation"
    return
}
function Compress64([byte[]]$data){$b=New-Object IO.MemoryStream;$g=New-Object IO.Compression.GZipStream($b,[IO.Compression.CompressionMode]::Compress,$true);try{$g.Write($data,0,$data.Length)}finally{$g.Dispose()};$v=[Convert]::ToBase64String($b.ToArray());$b.Dispose();return $v}
$manifestHash=(Get-FileHash $ManifestPath).Hash.ToLowerInvariant()
$payload=@{files=$batch.files;manifest_filename=[IO.Path]::GetFileName($ManifestPath);manifest_sha256=$manifestHash;command_sha256=$batch.jobs[0].command_sha256;submission_queue=$selectedQueue;batch=$batch}|ConvertTo-Json -Depth 30 -Compress
$code64=Compress64 ([IO.File]::ReadAllBytes((Join-Path $repo 'scripts/hpc/preflight_package49_authorization.py')))
$data64=Compress64 ([Text.Encoding]::UTF8.GetBytes($payload))
$preflightScript = '/scratch9/pr21vyci/preflight_package49_authorization.py'
if($batch.remote_run_dir -match '^/scratchtemp/pr21vyci/'){
    $preflightScript = ($batch.remote_run_dir.TrimEnd('/') + '/preflight_package49_authorization.py')
    Push-Location $repo
    try{
        $syncOut=& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $repo 'scripts/hpc/preflight_package49_authorization.py') -RemotePath $preflightScript
        if($LASTEXITCODE -ne 0){throw "Technical preflight deploy failed: $syncOut"}
        if($batch.adapter -eq 'mode1-exp-v5-g0-patch-v1' -and $batch.stage -eq 2){
            $rcptLocal = if($G0Stage1ReceiptPath){[IO.Path]::GetFullPath($G0Stage1ReceiptPath)}else{Join-Path $repo 'project_coordination/g0_stage1_terminal_receipt.json'}
            if(-not (Test-Path -LiteralPath $rcptLocal -PathType Leaf)){throw "G0 Stage-2 missing authenticated local Stage-1 terminal receipt: $rcptLocal"}
            $rcptRemote = ($batch.remote_run_dir.TrimEnd('/') + '/g0_stage1_terminal_receipt.json')
            $rcptSyncOut=& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile $rcptLocal -RemotePath $rcptRemote
            if($LASTEXITCODE -ne 0){throw "G0 Stage-2 Stage-1 terminal receipt upload failed: $rcptSyncOut"}
        }
    }finally{Pop-Location}
}
$remote="python3 $preflightScript $data64"
Push-Location $repo
try {
 $output=& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $remote
 if($LASTEXITCODE -ne 0){throw "Technical preflight failed: $output"}
 $proof=($output|Out-String)|ConvertFrom-Json
 if(-not $proof.passed){throw 'Technical qualification did not pass'}
 if($PreflightReport){
    $reportPath=[IO.Path]::GetFullPath($PreflightReport)
    if(-not $reportPath.StartsWith((Join-Path $repo 'models/pandey_kumar_mode1/'),[StringComparison]::OrdinalIgnoreCase) -or [IO.Path]::GetExtension($reportPath) -ne '.json'){throw 'Unsafe technical proof path'}
    if(Test-Path -LiteralPath $reportPath){throw 'Preserve existing preflight proof; use a distinct qualification receipt'}
    [IO.File]::WriteAllText($reportPath,(($proof|ConvertTo-Json -Depth 30).Replace("`r`n","`n")),[Text.UTF8Encoding]::new($false))
 }

 Write-Output "TECHNICAL_PREFLIGHT_PASS: datachecks=$($proof.datacheck_verified); active jobs=$($proof.active_job_count); login notifications verified; compute delivery=$($proof.compute_node_delivery)"
 if($StopAfterPreflight){Write-Output "PREFLIGHT_STOP_CONDITION_MET: Technical preflight passed; stopping before batch submission per explicit preflight stop condition.";return}
 if($VerifyOnly){Write-Output 'VERIFY_ONLY: no submission or execution-state change';return}
 . (Join-Path $repo 'scripts/hpc/Invoke-Mode1Engine.ps1')
 $request=@{manifest_path=$ManifestPath;preflight=$proof}|ConvertTo-Json -Depth 30 -Compress
 $prepared=Invoke-Mode1Engine -Arguments @('--prepare') -InputJson $request
 if($prepared.decision -eq 'deny'){throw $prepared.reason}
 $key=$prepared.manifest_sha256
 Write-Output 'QUALIFIED_EXECUTION_READY: no human authorization required; prior submissions preserved'
 if($PrepareOnly){return}
 $status=Invoke-Mode1Engine -Arguments @('--status',$key)
 if($status.decision -eq 'deny'){throw $status.reason}
 foreach($blocked in $status.blocked_jobs){Write-Output "SCIENTIFIC_DEPENDENCY: $($blocked.job): $($blocked.reason)"}
 if(-not @($status.ready_jobs).Count){Write-Output 'NO_NEW_JOB_READY: previously submitted jobs preserved; evaluate scientific dependencies';return}
 foreach($job in $status.ready_jobs){& (Join-Path $repo 'scripts/hpc/Submit-Mode1Batch.ps1') -ManifestPath $ManifestPath -Job $job}
} finally {Pop-Location}
