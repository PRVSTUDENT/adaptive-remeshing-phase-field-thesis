# Owner-authorized liveness watcher (2026-12-12). Replaces PID-only logic.
# Signals: (1) PID alive w/ start verified, (2) repo transcript mtime,
# (3) process CPU delta over the poll window. States:
#   WORKING  transcript fresh (<10min) OR CPU delta > 0.5s in window
#   IDLE     transcript quiet >=10min AND CPU delta ~0 (awaiting prompt)
#   DEAD     PID gone / start mismatch
# Actions: DEAD -> relaunch free-model cmdc (as before).
#          IDLE persisting >= StallMinutes with no CPU/transcript motion
#          -> log STALL_SUSPECTED and, ONLY if -NudgeEnabled, kill the
#          tracked PID (owner opt-in) then relaunch. Default: log + notify
#          file only, never kill. Hard deadline Dec 15 23:59:59.
param(
    [int]$TrackedPid = 23836,
    [string]$TrackedSince = '2026-12-12T17:52:22',
    [string]$Transcript = 'C:\Users\pruth\.commandcode\projects\d-master-thesis-adaptive-remeshing\41e0ab7a-3f8d-4d67-918a-af9480d05337.jsonl',
    [datetime]$Deadline = [datetime]'2026-12-15T23:59:59',
    [int]$PollSeconds = 30,
    [int]$IdleMinutes = 10,
    [int]$StallMinutes = 30,
    [switch]$NudgeEnabled,
    [string]$Repo = 'D:\Master thesis\Adaptive remeshing',
    [string]$Model = 'meta/muse-ember-1.1:free'
)
$ErrorActionPreference = 'Continue'
$logDir = 'D:\Master thesis\Adaptive remeshing\project_coordination\watchdog_logs'
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
$logFile = Join-Path $logDir ('liveness_watcher_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
$noticeFile = Join-Path $logDir 'STALL_NOTICE.txt'
function Log($m) { $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m; Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8; Write-Host $line }
function Relaunch($why) {
    $promptText = "resume and continue the master thesis work. First reconcile actual latest state from artifacts (git HEAD/status, ACTIVE_TASK.json, CURRENT_STATE.md, ACTIVE_SESSION.json, latest bridge archives). Model: muse-ember-1.1 free (meta/muse-ember-1.1:free). PBS 138/142; master OPEN."
    $inner = "Set-Location -LiteralPath '$Repo'; `$env:CMD_ZDR='1'; cmdc --yolo --model $Model -c `"$promptText`""
    Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', $inner) -WorkingDirectory $Repo
    Log "RELAUNCHED ($why) via new terminal with free model."
    Start-Sleep -Seconds 60
    $new = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and $_.CommandLine -notmatch '\-\-help|\-\-list-models' } | Sort-Object CreationDate -Descending)
    if ($new.Count -gt 0) {
        $script:TrackedPid = $new[0].ProcessId
        $np = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
        if ($np) { $script:TrackedSince = $np.StartTime.ToString('yyyy-MM-ddTHH:mm:ss') }
        Log "Now tracking PID $TrackedPid since $TrackedSince."
        return $true
    }
    Log "WARNING: no new cmdc PID after relaunch; will retry next poll."
    return $false
}
Log "Liveness watcher started. PID=$TrackedPid Since=$TrackedSince IdleMin=$IdleMinutes StallMin=$StallMinutes Nudge=$NudgeEnabled Deadline=$Deadline"
$prevCpu = $null
$idleSince = $null
while ((Get-Date) -lt $Deadline) {
    $p = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
    $alive = $false; $cpu = $null
    if ($p) {
        try { $alive = ($p.StartTime.ToString('yyyy-MM-ddTHH:mm:ss') -eq $TrackedSince); $cpu = $p.CPU } catch { $alive = $false }
    }
    if (-not $alive) {
        Log "DEAD: PID $TrackedPid gone/mismatch. Checking for other live cmdc..."
        $any = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and $_.CommandLine -notmatch '\-\-help|\-\-list-models' })
        if ($any.Count -eq 0) { [void](Relaunch 'process-dead'); $prevCpu = $null; $idleSince = $null }
        else {
            $script:TrackedPid = ($any | Sort-Object CreationDate -Descending | Select-Object -First 1).ProcessId
            $np = Get-Process -Id $TrackedPid -ErrorAction SilentlyContinue
            if ($np) { $script:TrackedSince = $np.StartTime.ToString('yyyy-MM-ddTHH:mm:ss'); $prevCpu = $np.CPU }
            Log "Adopted existing PID $TrackedPid (no duplicate). Samples reset."
        }
        Start-Sleep -Seconds $PollSeconds
        continue
    }
    $cpuDelta = if ($null -ne $prevCpu -and $null -ne $cpu) { [math]::Round($cpu - $prevCpu, 3) } else { $null }
    $prevCpu = $cpu
    $txAgeMin = $null
    if (Test-Path -LiteralPath $Transcript) { $txAgeMin = [math]::Round(((Get-Date) - (Get-Item -LiteralPath $Transcript).LastWriteTime).TotalMinutes, 1) }
    $fresh = ($null -ne $txAgeMin -and $txAgeMin -lt $IdleMinutes)
    $busyCpu = ($null -ne $cpuDelta -and $cpuDelta -gt 0.5)
    if ($fresh -or $busyCpu) {
        if ($null -ne $idleSince) { Log "Recovered to WORKING (tx_age_min=$txAgeMin cpu_delta=$cpuDelta)." }
        $idleSince = $null
        Log "WORKING pid=$TrackedPid tx_age_min=$txAgeMin cpu_delta_s=$cpuDelta cpu_total_s=$([math]::Round($cpu,1))"
    } else {
        if ($null -eq $idleSince) { $idleSince = Get-Date }
        $idleFor = [math]::Round(((Get-Date) - $idleSince).TotalMinutes, 1)
        Log "IDLE pid=$TrackedPid tx_age_min=$txAgeMin cpu_delta_s=$cpuDelta idle_for_min=$idleFor (awaiting prompt or stalled)"
        if ($idleFor -ge $StallMinutes) {
            $notice = "STALL_SUSPECTED at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss'): PID $TrackedPid alive but transcript quiet ${txAgeMin}min and CPU delta ${cpuDelta}s for ${idleFor}min. Activity signals: transcript mtime + CPU. If this session is merely waiting for your prompt, type resume in it. Watcher will NOT kill it unless -NudgeEnabled was set at launch."
            [IO.File]::WriteAllText($noticeFile, $notice, [Text.UTF8Encoding]::new($false))
            Log "STALL_SUSPECTED notice written to $noticeFile"
            if ($NudgeEnabled) {
                Log "NudgeEnabled: terminating tracked PID $TrackedPid and relaunching."
                Stop-Process -Id $TrackedPid -Force -ErrorAction SilentlyContinue
                Start-Sleep -Seconds 5
                [void](Relaunch 'stall-nudge')
                $prevCpu = $null; $idleSince = $null
            } else {
                Log "Nudge disabled: NOT killing live PID. Re-checking next poll (owner input expected)."
                $idleSince = Get-Date  # re-arm stall notice after another StallMinutes
            }
        }
    }
    Start-Sleep -Seconds $PollSeconds
}
Log "Deadline reached. Liveness watcher exiting."
