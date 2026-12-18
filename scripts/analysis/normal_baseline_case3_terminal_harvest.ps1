<# Read-only, exact-path harvest of the existing Case 3 solve, only after PBS F. #>
$ErrorActionPreference='Stop'
$repo=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
Set-Location $repo
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1'
$id='1429990.mmaster02'
$ev='models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/1429990_terminal'
if(Test-Path -LiteralPath $ev){throw 'Preserve existing terminal harvest; reconcile before retry'}
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $id"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$obj=($q -join "`n")|ConvertFrom-Json
$job=$obj.Jobs.$id
if(-not $job -or $job.job_state -ne 'F'){throw 'Job is not terminal; no files harvested'}
New-Item -ItemType Directory -Path $ev|Out-Null
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat.json'),($q -join "`n"),[Text.UTF8Encoding]::new($false))
$attempt='/scratchtemp/pr21vyci/runs/mode1_normal_r3_case3r_solve/attempts/pk_norm_r3_case3r_eq_1429990.mmaster02'
$jobname='PK_NORM_R3_CASE3R_EQ'
$pairs=@(@("$jobname.dat",'solver.dat'),@("$jobname.sta",'solver.sta'),@("${jobname}_exec_record.json",'exec_record.json'),@("$jobname.msg",'solver.msg'))
foreach($pair in $pairs){
    $remote="$attempt/$($pair[0])"
    & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $remote"
    if($LASTEXITCODE -ne 0){throw "Required terminal output missing: $remote"}
    $data=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "base64 -w 0 $remote"
    if($LASTEXITCODE -ne 0){throw "Failed to retrieve $remote"}
    [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $ev) $pair[1]),[Convert]::FromBase64String(($data -join '')))
    Write-Output "RETRIEVED $($pair[1])"
}
$a=@('scripts/analysis/normal_baseline_dat_curve.py',"$ev/solver.dat",'project_coordination/NORMAL_BASELINES_R3_CASE3_1429990_TERMINAL_CURVE_20261218.csv','project_coordination/NORMAL_BASELINES_R3_CASE3_1429990_TERMINAL_CURVE_20261218.json',"$ev/solver.sta",'TERMINAL')
$p=Start-Process -FilePath (Get-Command python).Source -ArgumentList $a -NoNewWindow -Wait -PassThru -RedirectStandardOutput (Join-Path $ev 'curve_stdout.txt') -RedirectStandardError (Join-Path $ev 'curve_stderr.txt')
if($p.ExitCode -ne 0){throw 'Curve extraction failed; preserve inputs and inspect stderr'}
Get-Content (Join-Path $ev 'curve_stdout.txt')
Get-FileHash (Join-Path $ev '*') -Algorithm SHA256 | Select-Object Path,Hash
