$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$cases = @(
  @{
    label = 'CASE2'
    d = 'P1_case2_singlejob_v1_1_stop_accept_r1_lq64_entryq'
    r = '/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r1_lq64_entryq'
    m = 'M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1_MANIFEST.json'
    p = 'submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1.pbs'
    b = 'AUTODRV_C2_V1_1_STOP_ACCEPT_R1_BUNDLE.tar.gz'
    v = 'PREFLIGHT_VERIFY_V1_1_STOP_ACCEPT_C2_20270101.json'
  },
  @{
    label = 'CASE1'
    d = 'P0_case1_singlejob_v1_1_stop_accept_r1_lq64_entryq'
    r = '/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_v1_1_stop_accept_r1_lq64_entryq'
    m = 'M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1_MANIFEST.json'
    p = 'submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R1.pbs'
    b = 'AUTODRV_C1_V1_1_STOP_ACCEPT_R1_BUNDLE.tar.gz'
    v = 'PREFLIGHT_VERIFY_V1_1_STOP_ACCEPT_C1_20270101.json'
  }
)
$n = 'job_notifications.sh'
foreach($c in $cases){
  Write-Output ("=== STAGING " + $c.label + " ===")
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand ('mkdir -p ' + $c.r) -TimeoutSeconds 60
  if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
  $od = Join-Path 'models\pandey_kumar_mode1\336_autonomous_driver_v1' $c.d
  foreach($f in @($c.m, $c.p, $c.b, $n)){
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $od $f) -RemotePath ($c.r + '/' + $f) -TimeoutSeconds 300
    if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
    Write-Output ("UPLOADED " + $c.label + " " + $f)
  }
  $mp = Join-Path $od $c.m
  $rp = Join-Path $od $c.v
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\hpc\Invoke-Mode1Execution.ps1 -ManifestPath $mp -VerifyOnly -PreflightReport $rp
  if($LASTEXITCODE -ne 0){ Write-Output ("FAIL_VERIFYONLY " + $c.label); exit 1 }
  $j = Get-Content $rp -Raw | ConvertFrom-Json
  Write-Output ("PASS_VERIFYONLY " + $c.label + " passed=" + $j.passed + " datachecks=" + $j.datacheck_verified + " active=" + $j.active_job_count)
}
