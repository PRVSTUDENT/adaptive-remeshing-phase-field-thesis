<# Read and hash one terminal Method A run; never submit or alter a cluster job. #>
param([Parameter(Mandatory=$true)][ValidateSet(1,2,3,4)][int]$Case,
      [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.mmaster02$')][string]$PbsId,
      [switch]$Longq)
$ErrorActionPreference='Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1'
$number=$PbsId.Split('.')[0]
if($Longq -and $Case -ne 3){throw 'Longq variant is registered only for Case 3'}
$job=if($Longq){"PK_NORM_R3_METHODA${Case}_LONGQ_EQ"}else{"PK_NORM_R3_METHODA${Case}_EQ"}
$run=if($Longq){"mode1_normal_r3_methoda${Case}_longq_solve"}else{"mode1_normal_r3_methoda${Case}_solve"}
$ev="models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/method_a_case${Case}_$number"
if(Test-Path -LiteralPath $ev){throw 'Evidence already exists; preserve and reconcile'}
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $PbsId"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$parsed=($q -join "`n") | ConvertFrom-Json
$scheduler=$parsed.Jobs.$PbsId
if(-not $scheduler -or $scheduler.job_state -ne 'F' -or $scheduler.Job_Name -ne $job){throw 'Exact named job is not terminal'}
New-Item -ItemType Directory -Path $ev -Force | Out-Null
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat.json'),($q -join "`n"),[Text.UTF8Encoding]::new($false))
$attempt="/scratchtemp/pr21vyci/runs/$run/attempts/$($job.ToLowerInvariant())_$PbsId"
$files=@(@("$attempt/$job.dat",'solver.dat'),@("$attempt/$job.sta",'solver.sta'),@("$attempt/$job.msg",'solver.msg'),@("$attempt/${job}_exec_record.json",'exec_record.json'))
$missing=@()
foreach($item in $files){
    & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $($item[0])"
    if($LASTEXITCODE -ne 0){$missing+=$item[1];continue}
    $data=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 60 -RemoteCommand "base64 -w 0 $($item[0])"
    if($LASTEXITCODE -ne 0){throw "Transfer failed for $($item[0]); preserve partial harvest"}
    [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $ev) $item[1]),[Convert]::FromBase64String(($data -join '')))
}
$hashes=@{}
Get-ChildItem -LiteralPath $ev -File | ForEach-Object {$hashes[$_.Name]=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash}
$summary=[ordered]@{job=$PbsId;case=$Case;state=$scheduler.job_state;exit_status=$scheduler.Exit_status;queue=$scheduler.queue;
 walltime=$scheduler.resources_used.walltime;cpu=$scheduler.resources_used.cput;missing=$missing;source_hashes=$hashes;
 damage_path='MISSING';uel='EXP_V5_R3 capacity-only from R2 plus authorized source anchors; parity passed';
 model_used='Antigravity (Gemini)';master_goal_status='OPEN'}
$result="project_coordination/NORMAL_BASELINES_METHOD_A_C${Case}_${number}_TERMINAL_20261218.json"
[IO.File]::WriteAllText((Join-Path (Get-Location) $result),($summary|ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
if((Test-Path "$ev/solver.dat") -and (Test-Path "$ev/solver.sta")){
 $csv="project_coordination/NORMAL_BASELINES_METHOD_A_C${Case}_${number}_CURVE_20261218.csv"
 $meta="project_coordination/NORMAL_BASELINES_METHOD_A_C${Case}_${number}_CURVE_20261218.json"
 $args=@('scripts/analysis/normal_baseline_dat_curve.py',"$ev/solver.dat",$csv,$meta,"$ev/solver.sta",'TERMINAL_PBS_F')
 $p=Start-Process -FilePath (Get-Command python).Source -ArgumentList $args -NoNewWindow -Wait -PassThru -RedirectStandardOutput "$ev/curve_stdout.txt" -RedirectStandardError "$ev/curve_stderr.txt"
 if($p.ExitCode -ne 0){throw 'Curve extraction failed; preserve terminal evidence'}
 Get-Content "$ev/curve_stdout.txt"
}
Get-Content $result
