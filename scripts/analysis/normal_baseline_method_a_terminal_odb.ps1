<# Verify, retrieve and hash one terminal Method A ODB without stdin pipes. #>
param([Parameter(Mandatory=$true)][ValidateSet(1,2,3,4)][int]$Case,
      [Parameter(Mandatory=$true)][ValidatePattern('^[0-9]+\.mmaster02$')][string]$PbsId,
      [switch]$Longq)
$ErrorActionPreference='Stop'
Set-Location ([IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..')))
$guard='.\.agents\scripts\Invoke-GuardedSsh.ps1';$number=$PbsId.Split('.')[0]
if($Longq -and $Case -ne 3){throw 'Longq variant is registered only for Case 3'}
$job=if($Longq){"PK_NORM_R3_METHODA${Case}_LONGQ_EQ"}else{"PK_NORM_R3_METHODA${Case}_EQ"}
$run=if($Longq){"mode1_normal_r3_methoda${Case}_longq_solve"}else{"mode1_normal_r3_methoda${Case}_solve"}
$q=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "qstat -xf -F json $PbsId"
if($LASTEXITCODE -ne 0){throw 'Scheduler query failed'}
$j=(($q -join "`n")|ConvertFrom-Json).Jobs.$PbsId
if(-not $j -or $j.job_state -ne 'F' -or $j.Job_Name -ne $job){throw 'Exact named job is not terminal'}
$remote="/scratchtemp/pr21vyci/runs/$run/attempts/$($job.ToLowerInvariant())_$PbsId/$job.odb"
& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "test -f $remote"
if($LASTEXITCODE -ne 0){throw 'Terminal ODB missing'}
$sizeText=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 30 -RemoteCommand "stat -c %s $remote"
if($LASTEXITCODE -ne 0){throw 'ODB size unavailable'}
$size=[Int64]($sizeText|Select-Object -Last 1)
$hashText=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 120 -RemoteCommand "sha256sum $remote"
if($LASTEXITCODE -ne 0){throw 'ODB hash unavailable'}
$expected=(($hashText|Select-Object -Last 1) -split '\s+')[0].ToUpperInvariant()
if($expected -notmatch '^[A-F0-9]{64}$'){throw 'Invalid remote ODB hash'}
$dir="models/pandey_kumar_mode1/normal_baseline_20261217/harvest_20261218/method_a_case${Case}_$number"
if(-not (Test-Path -LiteralPath $dir)){throw 'Terminal text harvest must precede ODB transfer'}
$target=Join-Path (Resolve-Path $dir) "$job.odb.partial";$final=$target -replace '\.partial$',''
if((Test-Path $target) -or (Test-Path $final)){throw 'Preserve existing ODB transfer; reconcile before retry'}
$chunk=33554432;$stream=[IO.File]::Open($target,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
try{
 for($i=0;[Int64]$i*$chunk -lt $size;$i++){
  $offset=[Int64]$i*$chunk
  $read="python3 -c 'import sys,base64;f=open(sys.argv[1],chr(114)+chr(98));f.seek(int(sys.argv[2]));sys.stdout.buffer.write(base64.b64encode(f.read(int(sys.argv[3]))))' $remote $offset $chunk"
  $data=& powershell -NoProfile -ExecutionPolicy Bypass -File $guard -TimeoutSeconds 120 -RemoteCommand $read
  if($LASTEXITCODE -ne 0){throw "ODB chunk $i retrieval failed"}
  $bytes=[Convert]::FromBase64String(($data -join ''));$want=[Math]::Min([Int64]$chunk,$size-$offset)
  if($bytes.Length -ne $want){throw "ODB chunk $i length mismatch"}
  $stream.Write($bytes,0,$bytes.Length);Write-Output "RETRIEVED ODB chunk $i ($($bytes.Length) bytes)"
  $data=$null;$bytes=$null;[GC]::Collect()
 }
}finally{$stream.Dispose()}
$actual=(Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
if($actual -ne $expected){throw "ODB SHA-256 mismatch: remote $expected local $actual"}
Move-Item -LiteralPath $target -Destination $final
Write-Output "ODB_VERIFIED bytes=$size sha256=$actual path=$final"
