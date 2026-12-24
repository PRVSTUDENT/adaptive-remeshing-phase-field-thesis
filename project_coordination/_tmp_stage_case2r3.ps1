param([string]$Kind = 'dc')
$repo = 'D:\Master thesis\normal-baselines-20261217'
$src = Join-Path $repo "models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq/case2r3/$Kind"
$run = if ($Kind -eq 'dc') { '/scratchtemp/pr21vyci/runs/mode1_normal_r3_case2r3_longq_dc' } else { '/scratchtemp/pr21vyci/runs/mode1_normal_r3_case2r3_longq_solve' }
$manifest = if ($Kind -eq 'dc') { 'M1_PK_NORM_R3_CASE2R3_LONGQ_EQ_DC_MANIFEST.json' } else { 'M1_PK_NORM_R3_CASE2R3_LONGQ_EQ_MANIFEST.json' }
$pbs = if ($Kind -eq 'dc') { 'submit_PK_NORM_R3_CASE2R3_LONGQ_EQ_DC.pbs' } else { 'submit_PK_NORM_R3_CASE2R3_LONGQ_EQ.pbs' }
$files = @(
  'PK_NORMAL_R3_CASE2.inp',
  'f42_mixed_uel_committed_obstacle_exp_v5_r3.for',
  'job_notifications.sh',
  'n2_execution_guard.py',
  $pbs,
  'cb_exec_mode_v3.txt',
  'cb_exec_mode_v3.sha256',
  'cb_attempt_auth_v1.txt',
  'cb_attempt_auth_v1.sha256',
  'cb_obstacle_v1.txt',
  'cb_obstacle_v1.sha256',
  $manifest
)
if ($Kind -eq 'solve') { $files += 'g0_stage1_terminal_receipt.json' }
$log = Join-Path $repo "project_coordination/logs/stage_case2r3_$Kind.txt"
"START $(Get-Date -Format s)" | Set-Content $log
Set-Location $repo
if ($Kind -eq 'solve') { Copy-Item (Join-Path $repo 'project_coordination/g0_stage1_terminal_receipt_case2r3.json') (Join-Path $src 'g0_stage1_terminal_receipt.json') -Force }
foreach ($f in $files) {
  $out = & powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $src $f) -RemotePath "$run/$f" 2>&1
  Add-Content $log ("{0} rc={1}" -f $f, $LASTEXITCODE)
  if ($LASTEXITCODE -ne 0) { Add-Content $log ($out | Out-String); exit 1 }
}
Add-Content $log 'ALL_STAGED'
