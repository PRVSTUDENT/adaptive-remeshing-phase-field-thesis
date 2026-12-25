param([string]$Kind = 'dc')
$repo = 'D:\Master thesis\normal-baselines-20261217'
$src = Join-Path $repo "models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/rerun_r2/$Kind"
$run = if ($Kind -eq 'dc') { '/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_dc' } else { '/scratchtemp/pr21vyci/runs/f1859_j2c3_rerun_r2_solve' }
$pbs = if ($Kind -eq 'dc') { 'submit_F1859_J2_C3_RERUN_R2_DC.pbs' } else { 'submit_F1859_J2_C3_RERUN_R2_SOLVE.pbs' }
$files = @('PK_F1859_J2_C3_RERUN.inp', 'f42_native_miseseri_interface_v1.for', 'job_notifications.sh', $pbs)
$log = Join-Path $repo "project_coordination/logs/stage_j2c3_r2_$Kind.txt"
"START $(Get-Date -Format s)" | Set-Content $log
Set-Location $repo
foreach ($f in $files) {
  $out = & powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -TimeoutSeconds 180 -UploadFile (Join-Path $src $f) -RemotePath "$run/$f" 2>&1
  Add-Content $log ("{0} rc={1}" -f $f, $LASTEXITCODE)
  if ($LASTEXITCODE -ne 0) { Add-Content $log ($out | Out-String); exit 1 }
}
Add-Content $log 'ALL_STAGED'
