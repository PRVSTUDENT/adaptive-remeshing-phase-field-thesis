<# Preserve terminal evidence and authenticate the unique Method A Case 1 DC. #>
$ErrorActionPreference='Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1'
$id='1430210.mmaster02'
$root='models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case1/candidate/dc'
$ev="$root/evidence/1430210"
if(Test-Path -LiteralPath $ev){throw 'Evidence already exists; preserve and reconcile'}
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $id"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$parsed=($q -join "`n") | ConvertFrom-Json
if($parsed.Jobs.$id.job_state -ne 'F' -or $parsed.Jobs.$id.Exit_status -ne 0){throw 'DC is not terminal Exit 0'}
New-Item -ItemType Directory -Path $ev -Force | Out-Null
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat_terminal.json'),($q -join "`n"),[Text.UTF8Encoding]::new($false))
$normalized=$parsed.Jobs.$id
$normalized | Add-Member -NotePropertyName 'Job_Id' -NotePropertyValue $id
[IO.File]::WriteAllText((Join-Path (Resolve-Path $ev) 'qstat_terminal_normalized.json'),($normalized | ConvertTo-Json -Depth 20),[Text.UTF8Encoding]::new($false))
$attempt='/scratchtemp/pr21vyci/runs/mode1_normal_r3_methoda1_dc/attempts/pk_norm_r3_methoda1_eq_dc_1430210.mmaster02'
$run='/scratchtemp/pr21vyci/runs/mode1_normal_r3_methoda1_dc'
$files=@(@("$attempt/PK_NORM_R3_METHODA1_EQ_DC.dat",'datacheck.dat'),@("$attempt/PK_NORM_R3_METHODA1_EQ_DC_exec_record.json",'exec_record.json'),@("$attempt/G0_EXP5_DATACHECK_RECEIPT.json",'G0_EXP5_DATACHECK_RECEIPT.json'),@("$run/submit_PK_NORM_R3_METHODA1_EQ_DC.log",'notification_raw.txt'))
foreach($item in $files){
    & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $($item[0])"
    if($LASTEXITCODE -ne 0){throw "Required evidence missing: $($item[0])"}
    $data=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "base64 -w 0 $($item[0])"
    if($LASTEXITCODE -ne 0){throw 'Evidence transfer failed'}
    [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $ev) $item[1]),[Convert]::FromBase64String(($data -join '')))
}
$args=@('scripts/hpc/mode1_execution_gate.py','--record-g0-stage1-outcome',
 '--g0-manifest',"$root/M1_PK_NORM_R3_METHODA1_EQ_DC_MANIFEST.json",'--g0-pbs-job-id',$id,'--g0-exit-status','0',
 '--g0-dat-path',"$ev/datacheck.dat",'--g0-scheduler-terminal',"$ev/qstat_terminal_normalized.json",'--g0-exec-record',"$ev/exec_record.json",
 '--g0-notification-evidence',"$ev/notification_raw.txt",'--g0-dc-receipt',"$ev/G0_EXP5_DATACHECK_RECEIPT.json",
 '--g0-receipt-out','project_coordination/NORMAL_BASELINES_METHOD_A_C1_DC_1430210_RECEIPT.json')
$p=Start-Process -FilePath (Get-Command python).Source -ArgumentList $args -NoNewWindow -Wait -PassThru -RedirectStandardOutput project_coordination/methoda_c1_receipt_stdout.tmp -RedirectStandardError project_coordination/methoda_c1_receipt_stderr.tmp
Get-Content project_coordination/methoda_c1_receipt_stdout.tmp
Get-Content project_coordination/methoda_c1_receipt_stderr.tmp
if($p.ExitCode -ne 0){throw 'Receipt validation failed; preserve evidence'}
