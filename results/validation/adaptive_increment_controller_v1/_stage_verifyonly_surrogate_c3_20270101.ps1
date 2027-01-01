$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$d='P3_case3_surrogate_non_equivalent_6p5x12_v1_1_headroom_r1_lq64_entryq'
$r='/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_surrogate_non_equivalent_v1_1_headroom_r1_lq64_entryq'
$m='M1_PK_AUTODRV_C3_SINGLEJOB_EQ_SURROGATE_NON_EQUIVALENT_HEADROOM_R1_MANIFEST.json'
$p='submit_PK_AUTODRV_C3_SINGLEJOB_EQ_SURROGATE_NON_EQUIVALENT_HEADROOM_R1.pbs'
$b='AUTODRV_C3_SURROGATE_NON_EQUIVALENT_V1_1_HEADROOM_R1_BUNDLE.tar.gz'
$n='job_notifications.sh'
$v='PREFLIGHT_VERIFY_SURROGATE_C3_NON_EQUIVALENT_R1_20270101.json'
& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand ('mkdir -p '+$r) -TimeoutSeconds 60
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
$od=Join-Path 'models\pandey_kumar_mode1\336_autonomous_driver_v1' $d
foreach($f in @($m,$p,$b,$n)){
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $od $f) -RemotePath ($r+'/'+$f) -TimeoutSeconds 300
  if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
  Write-Output ("UPLOADED "+$f)
}
$mp=Join-Path $od $m; $rp=Join-Path $od $v
& powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\hpc\Invoke-Mode1Execution.ps1 -ManifestPath $mp -VerifyOnly -PreflightReport $rp
if($LASTEXITCODE -ne 0){ Write-Output "FAIL_VERIFYONLY"; exit 1 }
$j=Get-Content $rp -Raw | ConvertFrom-Json
Write-Output ("PASS_VERIFYONLY SURROGATE_C3 passed="+$j.passed+" datachecks="+$j.datacheck_verified+" active="+$j.active_job_count)
