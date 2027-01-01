$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$d='P1_case2_singlejob_v2d030_reduced_fresh_final_r1_lq64_entryq'
$r='/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_final_r1_lq64_entryq'
$m='M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_FINAL_R1_MANIFEST.json'
$p='submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_FINAL_R1.pbs'
$b='AUTODRV_C2_REDUCED_FRESH_FINAL_R1_BUNDLE.tar.gz'
$n='job_notifications.sh'
$v='PREFLIGHT_VERIFY_REDUCED_CASE2_FRESH_FINAL_R1_20270101.json'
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
Write-Output ("PASS_VERIFYONLY passed="+$j.passed+" datachecks="+$j.datacheck_verified+" active="+$j.active_job_count)
