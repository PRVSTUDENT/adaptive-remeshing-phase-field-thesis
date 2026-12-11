# test_mode1_bounded_process_helper.ps1
#
# Focused regression for the bounded-process helper (scripts/validation/Invoke-BoundedAgyProcess.ps1)
# with and without containment. No physical model, no Abaqus, no PBS.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $root 'scripts\validation\Invoke-BoundedAgyProcess.ps1')
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
function Assert([bool]$cond, [string]$msg) { if (-not $cond) { throw "ASSERT FAILED: $msg" } }

# 1. non-containment: stdout/stderr capture + exit 0
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','Write-Output hello; [Console]::Error.WriteLine("oops")') -TimeoutSeconds 10
Assert ($r.ExitCode -eq 0) 'non-contained exit 0'
Assert ($r.Stdout -match 'hello') 'non-contained stdout captured'
Assert ($r.Stderr -match 'oops') 'non-contained stderr captured'

# 2. non-containment: nonzero exit propagation
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','exit 7') -TimeoutSeconds 10
Assert ($r.ExitCode -eq 7) 'nonzero exit propagated'

# 3. non-containment: timeout
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','Start-Sleep -Seconds 60') -TimeoutSeconds 3
Assert ($r.TimedOut) 'timeout detected'
Assert ($r.StopReason -eq 'WORK_DEADLINE') 'timeout stop reason'

# 4. containment: basic execution completes and captures output
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','Write-Output contained') -TimeoutSeconds 10 -EnableContainment
Assert ($r.ExitCode -eq 0) 'contained exit 0'
Assert ($r.Stdout -match 'contained') 'contained stdout captured'

Write-Output 'PASS: bounded-process helper regression (non-containment stdout/stderr/exit/timeout + containment basic)'
