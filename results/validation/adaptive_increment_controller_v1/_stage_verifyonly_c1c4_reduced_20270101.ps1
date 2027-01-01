$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$items=@(
 @{k='case1_reduced_r1'; d='P0_case1_singlejob_v2d030_reduced_fresh_r1_lq64_entryq'; r='/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_v2d030_reduced_fresh_r1_lq64_entryq'; m='M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json'; p='submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs'; b='AUTODRV_C1_REDUCED_FRESH_R1_BUNDLE.tar.gz'; n='job_notifications.sh'; v='PREFLIGHT_VERIFY_REDUCED_CASE1_FRESH_R1_20270101.json'},
 @{k='case4_reduced_r1'; d='P2_case4_singlejob_v2d030_reduced_fresh_r1_lq64_entryq'; r='/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_v2d030_reduced_fresh_r1_lq64_entryq'; m='M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json'; p='submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs'; b='AUTODRV_C4_REDUCED_FRESH_R1_BUNDLE.tar.gz'; n='job_notifications.sh'; v='PREFLIGHT_VERIFY_REDUCED_CASE4_FRESH_R1_20270101.json'}
)
foreach($it in $items){
 Write-Output ("=== STAGE+VERIFYONLY "+$it.k+" ===")
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand ('mkdir -p '+$it.r) -TimeoutSeconds 60
 if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
 $od=Join-Path 'models\pandey_kumar_mode1\336_autonomous_driver_v1' $it.d
 foreach($f in @($it.m,$it.p,$it.b,$it.n)){
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $od $f) -RemotePath ($it.r+'/'+$f) -TimeoutSeconds 300
  if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
  Write-Output ("UPLOADED "+$it.k+' '+$f)
 }
 $mp=Join-Path $od $it.m; $rp=Join-Path $od $it.v
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\hpc\Invoke-Mode1Execution.ps1 -ManifestPath $mp -VerifyOnly -PreflightReport $rp
 if($LASTEXITCODE -ne 0){ Write-Output ("FAIL "+$it.k); exit 1 }
 $j=Get-Content $rp -Raw | ConvertFrom-Json
 Write-Output ("PASS "+$it.k+" passed="+$j.passed+" datachecks="+$j.datacheck_verified+" active="+$j.active_job_count)
}
Write-Output 'ALL_C1C4_REDUCED_VERIFYONLY_PASS'
