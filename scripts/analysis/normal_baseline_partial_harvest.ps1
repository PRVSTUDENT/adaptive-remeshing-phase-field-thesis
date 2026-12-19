<# Snapshot one running normal-benchmark job (not terminal) and extract a provisional curve. #>
param([Parameter(Mandatory=$true)][ValidateSet(2,3,4)][int]$Case,
      [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.mmaster02$')][string]$PbsId,
      [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]{8}_[0-9]{4}$')][string]$Stamp)
$ErrorActionPreference='Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$manifests=@{
 2='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case2/solve/M1_PK_NORM_R3_CASE2R2_36H_EQ_MANIFEST.json';
 3='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case3/solve/M1_PK_NORM_R3_CASE3_36H_EQ_MANIFEST.json';
 4='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case4/solve/M1_PK_NORM_R3_CASE4_36H_EQ_MANIFEST.json'
}
$manifest=Get-Content $manifests[$Case] -Raw|ConvertFrom-Json
$job=$manifest.jobs[0].id;$run=$manifest.remote_run_dir
if($run -notmatch '^/scratchtemp/pr21vyci/runs/mode1_normal_r3_case(2r2|3|4)_36h_solve$'){throw 'Unregistered run directory'}
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1';$number=$PbsId.Split('.')[0]
$ev="models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/partial_case${Case}_${number}_$Stamp"
$result="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_PARTIAL_$Stamp.json"
$csv="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_CURVE_PARTIAL_$Stamp.csv"
$meta="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_CURVE_PARTIAL_$Stamp.json"
foreach($p in @($ev,$result,$csv,$meta)){ if(Test-Path -LiteralPath $p){throw "Refusing to overwrite existing $p"} }
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $PbsId"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$parsed=($q -join "`n") | ConvertFrom-Json;$scheduler=$parsed.Jobs.$PbsId
if(-not $scheduler -or $scheduler.Job_Name -ne $job){throw 'Exact named job not found'}
if($scheduler.job_state -eq 'F'){throw 'Job is terminal; use normal_baseline_terminal_harvest.ps1'}
New-Item -ItemType Directory -Path $ev -Force | Out-Null
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat.json'),($q -join "`n"),[Text.UTF8Encoding]::new($false))
$attempt="$run/attempts/$($job.ToLowerInvariant())_$PbsId"
$files=@(@("$attempt/$job.sta",'solver.sta'),@("$attempt/$job.dat",'solver.dat'))
$missing=@()
foreach($item in $files){
 & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $($item[0])"
 if($LASTEXITCODE -ne 0){$missing+=$item[1];continue}
 $data=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 60 -RemoteCommand "base64 -w 0 $($item[0])"
 if($LASTEXITCODE -ne 0){throw "Transfer failed for $($item[0]); preserve partial harvest"}
 [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $ev) $item[1]),[Convert]::FromBase64String(($data -join '')))
}
$hashes=@{};Get-ChildItem -LiteralPath $ev -File | ForEach-Object {$hashes[$_.Name]=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
$summary=[ordered]@{job=$PbsId;case=$Case;state=$scheduler.job_state;exit_status=$scheduler.Exit_status;queue=$scheduler.queue;
 walltime=$scheduler.resources_used.walltime;cpu=$scheduler.resources_used.cput;missing=$missing;source_hashes=$hashes;
 snapshot_status="PARTIAL_SNAPSHOT_$($scheduler.job_state)_$Stamp";damage_path='MISSING';
 uel='EXP_V5_R3 capacity-only from R2 plus authorized source anchors; parity passed';master_goal_status='OPEN'}
[IO.File]::WriteAllText((Join-Path (Get-Location) $result),($summary|ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
if(-not ($missing -contains 'solver.dat' -or $missing -contains 'solver.sta')){
 $args=@('scripts/analysis/normal_baseline_dat_curve.py',"$ev/solver.dat",$csv,$meta,"$ev/solver.sta","PARTIAL_SNAPSHOT_$($scheduler.job_state)_$Stamp")
 $p=Start-Process -FilePath (Get-Command python).Source -ArgumentList $args -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$ev/curve_stdout.txt" -RedirectStandardError "$ev/curve_stderr.txt"
 if($p.ExitCode -ne 0){throw 'Partial curve extraction failed; preserve snapshot evidence'}
 Get-Content "$ev/curve_stdout.txt"
}
Get-Content $result
