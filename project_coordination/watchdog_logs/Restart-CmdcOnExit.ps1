# Owner-authorized active restart watcher (2026-12-12).
# Tracks ONE exact cmdc PID; if that process truly exits, relaunches
# cmdc on the free model until the hard deadline. Never duplicates
# while the tracked process (or any new cmdc) is alive.
param(
    [int]$TrackedPid = 23836,
    [string]$TrackedSince = '2026-12-12T17:52:22',
    [datetime]$Deadline = [datetime]'2026-12-15T23:59:59',
    [int]$PollSeconds = 30,
    [string]$Repo = 'D:\Master thesis\Adaptive remeshing',
    [string]$Model = 'meta/muse-ember-1.1:free'
)
$ErrorActionPreference = 'Continue'
$logDir = 'D:\Master thesis\Adaptive remeshing\project_coordination\watchdog_logs'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
$logFile = Join-Path $logDir ('restart_watcher_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
function Log($m) { $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8; Write-Host $line }
Log "Watcher started. TrackedPid=$TrackedPid Since=$TrackedSince Deadline=$Deadline Poll=${PollSeconds}s Model=$Model"
$relaunched = $false
while ((Get-Date) -lt $Deadline) {
    $p = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
    $alive = $false
    if ($p) {
        try { $alive = ($p.StartTime.ToString('yyyy-MM-ddTHH:mm:ss') -eq $TrackedSince) } catch { $alive = $false }
    }
    if ($alive) {
        if (-not $relaunched) { Log "Tracked PID $TrackedPid alive (start verified); monitoring." }
        Start-Sleep -Seconds $PollSeconds
        continue
    }
    Log "Tracked PID $TrackedPid gone (or start-time mismatch). Checking for any live cmdc child..."
    $anyCmdc = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and $_.CommandLine -notmatch '\-\-help|\-\-list-models' })
    if ($anyCmdc.Count -gt 0) {
        Log "Another cmdc already alive (PIDs: $($anyCmdc.ProcessId -join ',')). Adopting monitoring, no duplicate launch."
        # Track the newest such PID from now on.
        $TrackedPid = ($anyCmdc | Sort-Object CreationDate -Descending | Select-Object -First 1).ProcessId
        $np = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
        if ($np) { $TrackedSince = $np.StartTime.ToString('yyyy-MM-ddTHH:mm:ss') }
        Log "Now tracking PID $TrackedPid since $TrackedSince."
        Start-Sleep -Seconds $PollSeconds
        continue
    }
    Log "No live cmdc. Relaunching in a new terminal: cmdc --yolo --model $Model -c resume-prompt"
    $promptText = "resume and continue the master thesis work. First reconcile actual latest state from artifacts (git HEAD/status, ACTIVE_TASK.json, CURRENT_STATE.md, ACTIVE_SESSION.json, latest bridge archives). Model: muse-ember-1.1 free (meta/muse-ember-1.1:free). PBS 138/142; master OPEN."
    $inner = "Set-Location -LiteralPath '$Repo'; `$env:CMD_ZDR='1'; cmdc --yolo --model $Model -c `"$promptText`""
    Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', $inner) -WorkingDirectory $Repo
    Log "Relaunched. Waiting 60s for new session PID to appear..."
    $relaunched = $true
    Start-Sleep -Seconds 60
    $new = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and $_.CommandLine -notmatch '\-\-help|\-\-list-models' } | Sort-Object CreationDate -Descending)
    if ($new.Count -gt 0) {
        $TrackedPid = $new[0].ProcessId
        $np = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
        if ($np) { $TrackedSince = $np.StartTime.ToString('yyyy-MM-ddTHH:mm:ss') }
        Log "Tracking new PID $TrackedPid since $TrackedSince."
    } else {
        Log "WARNING: no new cmdc PID seen after relaunch; will retry next poll."
    }
    Start-Sleep -Seconds $PollSeconds
}
Log "Deadline reached ($Deadline). Watcher exiting."
