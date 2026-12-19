<# Preserve terminal normal-benchmark text evidence and full accepted RP history. #>
param([Parameter(Mandatory=$true)][ValidateSet(2,3,4)][int]$Case,
      [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.mmaster02$')][string]$PbsId,
      [string]$ManifestOverride='',
      [string]$EvidenceName='',
      [switch]$Longq)
$ErrorActionPreference='Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$manifests=@{
 2='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case2/solve/M1_PK_NORM_R3_CASE2R2_36H_EQ_MANIFEST.json';
 3='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case3/solve/M1_PK_NORM_R3_CASE3_36H_EQ_MANIFEST.json';
 4='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case4/solve/M1_PK_NORM_R3_CASE4_36H_EQ_MANIFEST.json'
}
if($Longq){
 $manifests=@{
  2='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case2/solve/M1_PK_NORM_R3_CASE2R2_LONGQ_EQ_MANIFEST.json';
  3='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case3/solve/M1_PK_NORM_R3_CASE3_LONGQ_EQ_MANIFEST.json';
  4='models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case4/solve/M1_PK_NORM_R3_CASE4_LONGQ_EQ_MANIFEST.json'
 }
}
$manifestPath = if($ManifestOverride){$ManifestOverride}else{$manifests[$Case]}
$manifest=Get-Content $manifestPath -Raw|ConvertFrom-Json
$job=$manifest.jobs[0].id;$run=$manifest.remote_run_dir
if($run -notmatch '^/scratchtemp/pr21vyci/runs/mode1_normal_r3_case(2r2|2r2_36h|2r2_longq|3_36h|3_longq|4_36h|4_longq)_solve$'){throw 'Unregistered run directory'}
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1';$number=$PbsId.Split('.')[0]
$ev="models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/$(if($EvidenceName){$EvidenceName}else{"normal_case${Case}_$number"})"
if(Test-Path -LiteralPath $ev){throw 'Evidence already exists; preserve and reconcile'}
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $PbsId"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$parsed=($q -join "`n") | ConvertFrom-Json;$scheduler=$parsed.Jobs.$PbsId
if(-not $scheduler -or $scheduler.job_state -ne 'F' -or $scheduler.Job_Name -ne $job){throw 'Exact named job is not terminal'}
New-Item -ItemType Directory -Path $ev -Force | Out-Null
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat.json'),($q -join "`n"),[Text.UTF8Encoding]::new($false))
$attempt="$run/attempts/$($job.ToLowerInvariant())_$PbsId"
$files=@(@("$attempt/$job.dat",'solver.dat'),@("$attempt/$job.sta",'solver.sta'),@("$attempt/$job.msg",'solver.msg'),@("$attempt/${job}_exec_record.json",'exec_record.json'))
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
 walltime=$scheduler.resources_used.walltime;cpu=$scheduler.resources_used.cput;missing=$missing;source_hashes=$hashes;damage_path='MISSING';
 uel='EXP_V5_R3 capacity-only from R2 plus authorized source anchors; parity passed';model_used='Antigravity (Gemini)';master_goal_status='OPEN'}
$result="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_TERMINAL_20261218.json"
[IO.File]::WriteAllText((Join-Path (Get-Location) $result),($summary|ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
if((Test-Path "$ev/solver.dat") -and (Test-Path "$ev/solver.sta")){
 $csv="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_CURVE_20261218.csv"
 $meta="project_coordination/NORMAL_BASELINES_R3_CASE${Case}_${number}_CURVE_20261218.json"
 $args=@('scripts/analysis/normal_baseline_dat_curve.py',"$ev/solver.dat",$csv,$meta,"$ev/solver.sta",'TERMINAL_PBS_F')
 $p=Start-Process -FilePath (Get-Command python).Source -ArgumentList $args -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$ev/curve_stdout.txt" -RedirectStandardError "$ev/curve_stderr.txt"
 if($p.ExitCode -ne 0){throw 'Curve extraction failed; preserve terminal evidence'}
 Get-Content "$ev/curve_stdout.txt"
}
Get-Content $result
