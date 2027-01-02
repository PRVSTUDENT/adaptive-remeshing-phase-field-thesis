$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$d='P1_case2_singlejob_v1_3_r4_void_classification_overhead_resume_c3_lq64_entryq'
$r='/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_3_locality_monitoring_accounting_r1_lq64_entryq'
$m='M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3_MANIFEST.json'
$p='submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3.pbs'
$b='AUTODRV_C2_V1_3_R4_VOID_CLASS_OVERHEAD_RESUME_C3_BUNDLE.tar.gz'
$n='job_notifications.sh'
$v='PREFLIGHT_VERIFY_V1_3_R4_C2_20270102.json'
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
Write-Output ("PASS_VERIFYONLY C2_V13_R4 passed="+$j.passed+" datachecks="+$j.datacheck_verified+" active="+$j.active_job_count)
