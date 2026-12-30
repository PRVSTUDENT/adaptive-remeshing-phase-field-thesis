$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand 'mkdir -p /scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq' -TimeoutSeconds 60
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
$od='models\pandey_kumar_mode1\336_autonomous_driver_v1\P1_case3_singlejob_v2d030_reduced_fresh_r1_lq64_entryq'
$rd='/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq'
$files=@('M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json','submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs','AUTODRV_C3_REDUCED_FRESH_R1_BUNDLE.tar.gz','job_notifications.sh')
foreach($f in $files){ & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $od $f) -RemotePath ($rd+'/'+$f) -TimeoutSeconds 300; if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}; Write-Output "UPLOADED $f" }
$mp=Join-Path $od 'M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json'
$rp=Join-Path $od 'PREFLIGHT_VERIFY_REDUCED_CASE3_FRESH_R1_20261230.json'
& powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\hpc\Invoke-Mode1Execution.ps1 -ManifestPath $mp -VerifyOnly -PreflightReport $rp
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
$j=Get-Content $rp -Raw | ConvertFrom-Json; Write-Output ("VERIFY_PASS passed="+$j.passed+" datachecks="+$j.datacheck_verified+" active="+$j.active_job_count)
