<# Harvest a terminal G0 datacheck and record its authenticated Stage-1 receipt. #>
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-z0-9_]+$')][string]$RunStem,
    [Parameter(Mandatory = $true)][ValidatePattern('^[A-Za-z0-9_]+$')][string]$JobName,
    [Parameter(Mandatory = $true)][ValidatePattern('^[0-9]+\.mmaster02$')][string]$PbsId,
    [Parameter(Mandatory = $true)][string]$ManifestPath,
    [Parameter(Mandatory = $true)][string]$ReceiptOut,
    [Parameter(Mandatory = $true)][string]$EvidenceDir
)
$ErrorActionPreference = 'Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$guard = '.\.agents\scripts\Invoke-GuardedSsh.ps1'
$runDir = "/scratchtemp/pr21vyci/runs/$RunStem"
$number = $PbsId.Split('.')[0]
$attempt = "$runDir/attempts/$($JobName.ToLowerInvariant())_$PbsId"
if (Test-Path -LiteralPath $EvidenceDir) { throw 'Evidence already exists; preserve and reconcile' }
New-Item -ItemType Directory -Path $EvidenceDir -Force | Out-Null

$q = & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $PbsId"
if ($LASTEXITCODE -ne 0) { throw 'Scheduler query failed' }
$parsed = ($q -join "`n") | ConvertFrom-Json
$sch = $parsed.Jobs.$PbsId
if (-not $sch -or $sch.job_state -ne 'F' -or $sch.Job_Name -ne $JobName) { throw 'Exact named datacheck is not terminal' }
if ($sch.Exit_status -ne 0) { throw "Datacheck Exit_status=$($sch.Exit_status); no receipt recorded" }
# Preserve the raw qstat wrapper and emit the normalized job object the
# Stage-1 recorder validates (it requires an explicit Job_Id field).
[IO.File]::WriteAllText((Join-Path (Resolve-Path $EvidenceDir) 'qstat_raw.json'), ($q -join "`n"), [Text.UTF8Encoding]::new($false))
$sch | Add-Member -NotePropertyName 'Job_Id' -NotePropertyValue $PbsId -Force
[IO.File]::WriteAllText((Join-Path (Resolve-Path $EvidenceDir) 'qstat_terminal.json'),
    ($sch | ConvertTo-Json -Depth 20), [Text.UTF8Encoding]::new($false))

$pairs = @(
    @("$attempt/$JobName.dat", 'datacheck.dat'),
    @("$attempt/${JobName}_exec_record.json", 'exec_record.json'),
    @("$attempt/G0_EXP5_DATACHECK_RECEIPT.json", 'G0_EXP5_DATACHECK_RECEIPT.json'),
    @("$runDir/submit_$JobName.log", 'notification_raw.txt')
)
foreach ($p in $pairs) {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $($p[0])"
    if ($LASTEXITCODE -ne 0) { throw "Missing required datacheck output: $($p[0])" }
    $data = & powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 120 -RemoteCommand "base64 -w 0 $($p[0])"
    if ($LASTEXITCODE -ne 0) { throw "Transfer failed for $($p[0])" }
    [IO.File]::WriteAllBytes((Join-Path (Resolve-Path $EvidenceDir) $p[1]), [Convert]::FromBase64String(($data -join '')))
    Write-Output "RETRIEVED $($p[1])"
}

$ev = (Resolve-Path $EvidenceDir).Path
$py = (Get-Command python).Source
$q1 = { param($v) '"' + $v + '"' }
$args = @('scripts/hpc/mode1_execution_gate.py', '--record-g0-stage1-outcome',
    '--g0-manifest', (& $q1 (Resolve-Path $ManifestPath).Path),
    '--g0-pbs-job-id', $PbsId, '--g0-exit-status', '0',
    '--g0-dat-path', (& $q1 (Join-Path $ev 'datacheck.dat')),
    '--g0-scheduler-terminal', (& $q1 (Join-Path $ev 'qstat_terminal.json')),
    '--g0-exec-record', (& $q1 (Join-Path $ev 'exec_record.json')),
    '--g0-notification-evidence', (& $q1 (Join-Path $ev 'notification_raw.txt')),
    '--g0-dc-receipt', (& $q1 (Join-Path $ev 'G0_EXP5_DATACHECK_RECEIPT.json')),
    '--g0-receipt-out', (& $q1 $ReceiptOut))
$p = Start-Process -FilePath $py -ArgumentList $args -NoNewWindow -Wait -PassThru `
    -RedirectStandardOutput (Join-Path $ev 'record_stdout.txt') -RedirectStandardError (Join-Path $ev 'record_stderr.txt')
Get-Content (Join-Path $ev 'record_stdout.txt')
if ($p.ExitCode -ne 0) { Get-Content (Join-Path $ev 'record_stderr.txt'); throw 'Stage-1 receipt recording failed' }
"RECEIPT_SHA256=$((Get-FileHash -LiteralPath $ReceiptOut -Algorithm SHA256).Hash)"
