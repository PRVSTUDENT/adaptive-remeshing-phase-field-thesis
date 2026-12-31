$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
$receipt=Get-Content 'results\validation\adaptive_increment_controller_v1\CASE3_C9CONT_CONFIG_PACKAGE_BUILD_20261231.json' -Raw | ConvertFrom-Json
foreach($j in $receipt.jobs){
  $od=Join-Path 'models\pandey_kumar_mode1\336_autonomous_driver_v1' $j.out_dir
  $rd=$j.run_dir
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand ("mkdir -p "+$rd) -TimeoutSeconds 60
  if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
  $files=@($j.manifest_name,$j.pbs_name,$j.bundle_name,'job_notifications.sh')
  foreach($f in $files){
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile (Join-Path $od $f) -RemotePath ($rd+'/'+$f) -TimeoutSeconds 300
    if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
    Write-Output ("UPLOADED "+$j.key+" "+$f)
  }
  $mp=Join-Path $od $j.manifest_name
  $rp=Join-Path $od ("PREFLIGHT_VERIFY_"+$j.key.ToUpper()+"_20261231.json")
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\hpc\Invoke-Mode1Execution.ps1 -ManifestPath $mp -VerifyOnly -PreflightReport $rp
  if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
  $q=Get-Content $rp -Raw | ConvertFrom-Json
  Write-Output ("VERIFY_RESULT "+$j.key+" passed="+$q.passed+" datachecks="+$q.datacheck_verified+" active="+$q.active_job_count)
}
