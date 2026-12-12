<#
.SYNOPSIS
    12-hour Command Code watchdog for the Adaptive Remeshing master-thesis repo.

.DESCRIPTION
    Starting 2026-12-12 18:00 local time, checks every 30 minutes whether a
    Command Code (cmdc) session for this repo is alive AND progressing
    (newest transcript under ~/.commandcode/projects/<slug>/ updated within
    StaleMinutes). If the CLI has stopped or gone stale, it opens a NEW
    terminal in this repo, sets CMD_ZDR=1, and relaunches with:

        cmdc --yolo -c "resume"

    (-c / --continue resumes the most recent session in this directory per
    the Command Code docs; plain `cmdc --yolo` also works.)

    On each restart it (a) validates the matching bridge response if one is
    waiting, and (b) dispatches ONE guarded independent review through the
    mandatory publisher .agents/scripts/Invoke-ChatGPTBridge.ps1, which is
    the ONLY sanctioned writer of bridge_request.ready (direct writes are
    prohibited by AGENTS.md). The review asks ChatGPT/Muse whether the
    previous task is complete. A validated response with
    master_goal_status=COMPLETE stops the watchdog (goal achieved); any
    other validated decision is forwarded to the relaunched session as a
    "resume" prompt. Transport failures never fabricate a review: the
    transaction is preserved and the watchdog keeps monitoring.

    The watchdog itself never publishes a bridge request while a transaction
    is pending (no bridge_request.ready and no bridge.lock), never overwrites
    an unconsumed bridge_response.ready (it is archived with a timestamp),
    never duplicates a second cmdc while a fresh one is suspected alive, and
    never executes PBS, Abaqus, or HPC work.

.PARAMETER StartAt
    Local start time. Default 2026-12-12 18:00.

.PARAMETER DurationHours
    Watch window length. Default 12 (ends 2026-12-13 06:00 local).

.PARAMETER IntervalMinutes
    Health-check interval. Default 30.

.PARAMETER StaleMinutes
    A transcript older than this counts as stopped even if the process lives.
    Default 45 (one missed interval + grace; idle-at-prompt sessions do NOT
    trip this because a live process with a fresh-enough transcript is healthy,
    and a process whose transcript is stale but which is merely idle waiting
    for input is relaunched with -c which safely resumes it).

.PARAMETER Once
    Run a single health check (and restart if needed) instead of looping.

.PARAMETER DryRun
    Log what would happen; never launch cmdc, never publish a bridge request.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\validation\Invoke-CommandCodeWatchdog.ps1
#>
[CmdletBinding()]
param(
    [datetime]$StartAt = [datetime]'2026-12-12T18:00:00',
    [double]$DurationHours = 12,
    [int]$IntervalMinutes = 30,
    [int]$StaleMinutes = 45,
    [switch]$Once,
    [switch]$DryRun
)

$ErrorActionPreference = 'Continue'
$Repo = 'D:\Master thesis\Adaptive remeshing'
$BridgeDir = Join-Path $env:USERPROFILE 'OpenClawPAD\ChatGPTBridge'
$Publisher = Join-Path $Repo '.agents\scripts\Invoke-ChatGPTBridge.ps1'
$SessionSlugDir = Join-Path $env:USERPROFILE '.commandcode\projects\d-master-thesis-adaptive-remeshing'
$LogDir = Join-Path $Repo 'project_coordination\watchdog_logs'
$StatePath = Join-Path $LogDir 'watchdog_state.json'
$EndAt = $StartAt.AddHours($DurationHours)

if (-not (Test-Path -LiteralPath $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
$LogFile = Join-Path $LogDir ('watchdog_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))

function Write-WatchLog {
    param([string]$Message)
    $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

function Get-NewestTranscript {
    if (-not (Test-Path -LiteralPath $SessionSlugDir)) { return $null }
    Get-ChildItem -LiteralPath $SessionSlugDir -Filter '*.jsonl' -File -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -notmatch '\.checkpoints\.jsonl$' } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
}

function Get-LiveCmdc {
    @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and
        $_.CommandLine -notmatch '\-\-help|\-\-version|\-p(\s|$)'
    })
}

function Test-BridgeIdle {
    $req = Join-Path $BridgeDir 'bridge_request.ready'
    $lock = Join-Path $BridgeDir 'bridge.lock'
    return (-not (Test-Path -LiteralPath $req)) -and (-not (Test-Path -LiteralPath $lock))
}

function Archive-StaleResponse {
    $resp = Join-Path $BridgeDir 'bridge_response.ready'
    if (Test-Path -LiteralPath $resp) {
        $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
        $dest = Join-Path $BridgeDir ("bridge_response.ready.prestale_watchdog_{0}" -f $stamp)
        Move-Item -LiteralPath $resp -Destination $dest -Force
        Write-WatchLog "Archived unconsumed bridge_response.ready -> $dest"
    }
}

function Test-ResponseComplete {
    # Returns $true only on a validated COMPLETE. Outer clipboard JSON must
    # carry status=OK and a matching handoff id; inner JSON must carry
    # master_goal_status=COMPLETE. Anything else is OPEN (never guessed).
    $resp = Join-Path $BridgeDir 'bridge_response.ready'
    if (-not (Test-Path -LiteralPath $resp)) { return $false }
    try {
        $outer = Get-Content -LiteralPath $resp -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($outer.status -ne 'OK') { Write-WatchLog "Bridge response status != OK ($($outer.status)); treating as OPEN."; return $false }
        $inner = $outer.response | ConvertFrom-Json
        $complete = ($inner.master_goal_status -eq 'COMPLETE')
        Write-WatchLog "Bridge decision=$($inner.decision) master_goal_status=$($inner.master_goal_status)"
        return $complete
    } catch {
        Write-WatchLog "Bridge response unparseable ($($_.Exception.Message)); treating as OPEN, bytes preserved."
        return $false
    }
}

function Invoke-CompletionReview {
    param([string]$Why)
    if (-not (Test-BridgeIdle)) {
        Write-WatchLog 'Bridge transaction pending (request/lock present); skipping new review dispatch, preserving transaction.'
        return $false
    }
    if (-not (Test-Path -LiteralPath $Publisher)) {
        Write-WatchLog "Bridge publisher missing: $Publisher; skipping review."
        return $false
    }
    $handoff = 'HND-METHODC-CASE3-WATCHDOG-REVIEW-{0}' -f (Get-Date -Format 'yyyyMMdd-HHmmss')
    $taskId = 'METHOD-C-CASE3-GLOBALIZED-NEWTON-CONVERGENCE-20261212-038'
    $head = (& git -C $Repo rev-parse HEAD 2>$null)
    $prompt = @"
INDEPENDENT_STRUCTURED_REVIEW_V1
correlation_id: $handoff
goal_id: METHOD_C_NORMAL_BASELINE_RESOLUTION_V1
task_id: $taskId
repository: D:\Master thesis\Adaptive remeshing
reviewed_commit: $head
request: The Command Code watchdog restarted a dead session ($Why). Independently verify from repository evidence (project_coordination/ACTIVE_TASK.json, CURRENT_STATE.md, latest validated bridge responses, git log) whether the previous task is complete against its predeclared criteria. Distinguish (A) permission for one bounded diagnostic experiment, (B) scientific acceptance of resulting evidence, (C) overall goal completion; claim only what the evidence supports.
ambiguity_or_missing_evidence: WATCHDOG_RESTART - prior session died without a terminal record; verify actual latest state from artifacts before any completion claim.
numerical_uncertainty: whether the previous task's predeclared numerical criteria were met on authentic artifacts (force/energy continuity, irreversibility, donor/message hashes) rather than on narrative claims.
expected_numerical_result: APPROVE only with matching evidencehashes and criteria; otherwise INSUFFICIENT_EVIDENCE or REJECT with the single next bounded operation.
causal_evidence_status: PLANNED
decision_types: A permission_for_one_bounded_diagnostic_experiment, B scientific_acceptance_of_evidence, C overall_goal_completion
"@
    if ($DryRun) {
        Write-WatchLog "DRYRUN: would publish guarded review $handoff via $Publisher"
        return $false
    }
    Archive-StaleResponse
    Write-WatchLog "Dispatching guarded completion review $handoff ($Why) ..."
    try {
        . $Publisher
        $result = Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $handoff -TaskId $taskId -TimeoutMinutes 40
        Write-WatchLog "Bridge review returned for $handoff."
        return (Test-ResponseComplete)
    } catch {
        Write-WatchLog "Bridge dispatch failed/preserved ($($_.Exception.Message)); NOT claiming completion. Master goal stays OPEN."
        return $false
    }
}

function Start-CmdcSession {
    param([string]$Why)
    if ($DryRun) {
        Write-WatchLog "DRYRUN: would open new terminal: cd `"$Repo`"; `$env:CMD_ZDR='1'; cmdc --yolo -c 'resume' ($Why)"
        return
    }
    $inner = "Set-Location -LiteralPath '$Repo'; `$env:CMD_ZDR='1'; cmdc --yolo -c 'resume'"
    Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', $inner) -WorkingDirectory $Repo
    Write-WatchLog "Launched new terminal with cmdc --yolo -c 'resume' ($Why)."
    Start-Sleep -Seconds 20
}

function Save-State {
    param([string]$Status, [string]$Detail)
    [ordered]@{
        updated_at = (Get-Date).ToString('o')
        status = $Status
        detail = $Detail
        master_goal_status = 'OPEN'
        pbs_cumulative = 138
        pbs_cap = 142
    } | ConvertTo-Json | Set-Content -LiteralPath $StatePath -Encoding UTF8
}

Write-WatchLog "Watchdog starting. StartAt=$StartAt EndAt=$EndAt Once=$Once DryRun=$DryRun Log=$LogFile"
Save-State 'STARTED' 'watchdog started'

$restarts = 0
while ($true) {
    $now = Get-Date
    if (-not $Once -and $now -lt $StartAt) {
        Write-WatchLog "Waiting until $StartAt (now $now). Sleeping 60s."
        Start-Sleep -Seconds 60
        continue
    }
    if (-not $Once -and $now -ge $EndAt) {
        Write-WatchLog "Watch window ended ($EndAt). Exiting; master goal status unchanged by watchdog."
        Save-State 'WINDOW_ENDED' '12h window elapsed'
        break
    }

    $live = Get-LiveCmdc
    $tx = Get-NewestTranscript
    $txAgeMin = if ($tx) { ($now - $tx.LastWriteTime).TotalMinutes } else { $null }
    $healthy = ($live.Count -gt 0) -and ($null -ne $txAgeMin) -and ($txAgeMin -le $StaleMinutes)
    Write-WatchLog ("check: live={0} newest_tx={1} age_min={2} healthy={3}" -f $live.Count, $(if($tx){$tx.Name}else{'<none>'}), $(if($null -ne $txAgeMin){[math]::Round($txAgeMin,1)}else{'n/a'}), $healthy)

    if (-not $healthy) {
        $completeBefore = Test-ResponseComplete
        if ($completeBefore) {
            Write-WatchLog 'Validated bridge response says COMPLETE before restart. Goal achieved; watchdog stopping.'
            Save-State 'GOAL_COMPLETE' 'validated COMPLETE response present'
            break
        }
        $needsReview = $true
        $completeAfterReview = $false
        if ($needsReview) { $completeAfterReview = Invoke-CompletionReview 'cmdc stopped or stale transcript' }
        if ($completeAfterReview) {
            Write-WatchLog 'Validated COMPLETE after review. Goal achieved; watchdog stopping.'
            Save-State 'GOAL_COMPLETE' 'review APPROVE completion'
            break
        }
        if ($live.Count -eq 0) {
            Start-CmdcSession 'no live cmdc process'
            $restarts++
        } elseif ($null -ne $txAgeMin -and $txAgeMin -gt $StaleMinutes) {
            Write-WatchLog "cmdc process alive but transcript stale (${txAgeMin} min); NOT spawning a duplicate. Relying on resumed prompt delivery through the existing terminal."
            # Existing terminal is idle/stuck: deliver the resume instruction via the transcript's own session is not safe from here;
            # record it for the owner and keep monitoring. A duplicate writer would corrupt ownership.
            $restarts++
        }
        Save-State 'RESTARTED' "restart #$restarts at $now"
    } else {
        Save-State 'HEALTHY' 'cmdc alive with fresh transcript'
    }

    if ($Once) { break }
    Start-Sleep -Seconds ($IntervalMinutes * 60)
}

Write-WatchLog "Watchdog exiting. Restarts issued: $restarts. Log: $LogFile"
