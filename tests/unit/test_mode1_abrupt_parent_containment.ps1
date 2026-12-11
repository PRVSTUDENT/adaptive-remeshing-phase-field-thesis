# test_mode1_abrupt_parent_containment.ps1
#
# Targeted synthetic verification of kill-on-close process containment (F02) added to
# scripts/validation/Invoke-BoundedAgyProcess.ps1. A disposable wrapper parent launches a
# contained child that spawns a harmless descendant; the wrapper parent is then abruptly
# terminated (only the parent), and the child + descendant must die within 15 seconds via
# JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$helperPath = Join-Path $root 'scripts\validation\Invoke-BoundedAgyProcess.ps1'
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

$tmpRoot = Join-Path $env:TEMP ('mode1contain-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmpRoot -Force | Out-Null
# Copy the helper into the space-free temp dir so it can be passed as a process argument.
$localHelper = Join-Path $tmpRoot 'Invoke-BoundedAgyProcess.ps1'
Copy-Item -LiteralPath $helperPath -Destination $localHelper

function Write-Text([string]$path, [string]$content) {
    [System.IO.File]::WriteAllText($path, $content, [System.Text.UTF8Encoding]::new($false))
}
function Assert([bool]$cond, [string]$msg) { if (-not $cond) { throw "ASSERT FAILED: $msg" } }

$pidsFile = Join-Path $tmpRoot 'pids.txt'
$markerFile = Join-Path $tmpRoot 'child_started.marker'

Write-Text (Join-Path $tmpRoot 'contained_child.ps1') @'
$desc = Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList @('-NoProfile','-Command','Start-Sleep -Seconds 120') -WindowStyle Hidden -PassThru
[System.IO.File]::WriteAllText($env:PIDS_FILE, ("child=" + $PID + "`r`ndescendant=" + $desc.Id), [System.Text.UTF8Encoding]::new($false))
[System.IO.File]::WriteAllText($env:MARKER_FILE, 'started', [System.Text.UTF8Encoding]::new($false))
Start-Sleep -Seconds 120
exit 0
'@

Write-Text (Join-Path $tmpRoot 'wrapper_parent.ps1') @'
param([string]$HelperPath, [string]$ChildPath, [string]$TmpRoot, [string]$PidsFile, [string]$MarkerFile)
. $HelperPath
$env:MODE1_OUTPUT_DIR = $TmpRoot
$env:PIDS_FILE = $PidsFile
$env:MARKER_FILE = $MarkerFile
$null = Invoke-BoundedAgyProcess -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',$ChildPath) -WorkingDirectory $TmpRoot -TimeoutSeconds 300 -EnableContainment
'@

$parent = Start-Process -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $tmpRoot 'wrapper_parent.ps1'),$localHelper,(Join-Path $tmpRoot 'contained_child.ps1'),$tmpRoot,$pidsFile,$markerFile) -WindowStyle Hidden -PassThru

try {
    $deadline = (Get-Date).AddSeconds(30)
    while (-not (Test-Path -LiteralPath $markerFile) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 200 }
    Assert (Test-Path -LiteralPath $markerFile) 'child startup marker was written'

    $pids = Get-Content -Raw -LiteralPath $pidsFile
    $cm = [regex]::Match($pids, 'child=(\d+)')
    $dm = [regex]::Match($pids, 'descendant=(\d+)')
    Assert ($cm.Success -and $dm.Success) 'child and descendant PIDs recorded'
    $childPid = [int]$cm.Groups[1].Value
    $descPid = [int]$dm.Groups[1].Value
    Assert ($null -ne (Get-Process -Id $childPid -ErrorAction SilentlyContinue)) 'child alive before kill'
    Assert ($null -ne (Get-Process -Id $descPid -ErrorAction SilentlyContinue)) 'descendant alive before kill'

    # Abruptly terminate ONLY the wrapper parent (no /T tree-kill).
    $parent.Kill()

    $deadline = (Get-Date).AddSeconds(15)
    $childAlive = $true; $descAlive = $true
    while ((Get-Date) -lt $deadline -and ($childAlive -or $descAlive)) {
        $childAlive = $null -ne (Get-Process -Id $childPid -ErrorAction SilentlyContinue)
        $descAlive = $null -ne (Get-Process -Id $descPid -ErrorAction SilentlyContinue)
        if ($childAlive -or $descAlive) { Start-Sleep -Milliseconds 200 }
    }
    Assert (-not $childAlive) 'child terminated within 15 s after wrapper-parent kill'
    Assert (-not $descAlive) 'descendant terminated within 15 s after wrapper-parent kill'

    Write-Output "PASS: abrupt-parent containment (child and descendant terminated within 15 s of wrapper-parent kill via kill-on-close job object)"
}
finally {
    foreach ($p in @($childPid, $descPid, $parent.Id)) {
        if ($p) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }
    }
    if (Test-Path -LiteralPath $tmpRoot) { Remove-Item -Recurse -Force -LiteralPath $tmpRoot -ErrorAction SilentlyContinue }
}
