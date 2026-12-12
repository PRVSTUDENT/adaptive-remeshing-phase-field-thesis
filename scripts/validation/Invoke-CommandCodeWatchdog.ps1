<#
.SYNOPSIS
    12-hour Command Code watchdog for the Adaptive Remeshing master-thesis repo (corrected).

.DESCRIPTION
    Checks every IntervalMinutes (default 30) whether a Command Code session
    FOR THIS REPO is alive and progressing. Health requires BOTH:
      (1) a live cmdc node process whose startup transcript header cwd equals
          this repo, and
      (2) that transcript updated within StaleMinutes (default 45).
    The transcript slug is DISCOVERED from disk under
    %USERPROFILE%\.commandcode\projects\ by matching the transcript header
    cwd - never hard-coded. If no matching transcript directory exists the
    watchdog fails closed (clear ERROR log + state, no reviews, no launches).

    On a death/stale event it dispatches AT MOST ONE guarded completion
    review (per event; re-armed only after a healthy/transient state change).
    Reviews go ONLY through .agents/scripts/Invoke-ChatGPTBridge.ps1, the
    sole sanctioned publisher of bridge_request.ready. A validated response
    is bound to the exact handoff just dispatched (status=OK + outer/inner
    correlation + task + goal verified by the publisher's own validator):
      - COMPLETE  -> watchdog stops (goal achieved).
      - OPEN      -> the reviewer's next_instruction_to_antigravity is passed
                     VERBATIM as the initial prompt to the relaunched session
                     and the raw inner JSON is persisted for the session to
                     re-read before any other work. Nothing is archived unseen.
      - failure   -> transaction preserved, goal stays as recorded in
                     ACTIVE_TASK.json, relaunch uses the safe resume prompt.

    Relaunch (only when no repo-matched cmdc process is alive - never a
    duplicate writer) opens a NEW terminal (-NoExit), sets CMD_ZDR=1 and runs:
        cmdc --yolo --model meta/muse-ember-1.1:free -c "resume ..."
    cmdc --help documents: Usage `cmd [prompt] [options]`, `-c, --continue`
    = continue the most recent session in the current directory, and a
    positional [prompt] starts the session with an initial message. The free
    model id `meta/muse-ember-1.1:free` was verified via `cmdc --list-models`.
    If the model id is absent from live `cmdc --list-models` output the
    watchdog logs FAIL_CLOSED and exits rather than burning paid quota.

    Idle-at-prompt (process alive, transcript stale) never re-dispatches:
    it logs once per stale episode and waits. The watchdog runs no PBS,
    Abaqus, HPC or SSH work and never writes bridge_request.ready directly.

.PARAMETER StartAt
    Local start time. Default: now. (Pass an explicit time only if needed.)

.PARAMETER DurationHours
    Watch window length. Default 12.

.PARAMETER IntervalMinutes
    Health-check interval. Default 30.

.PARAMETER StaleMinutes
    Transcript staleness gate. Default 45.

.PARAMETER Model
    Pinned free model id. Default meta/muse-ember-1.1:free (verified live).

.PARAMETER Once
    Single health check (plus restart path if needed) instead of looping.

.PARAMETER DryRun
    Log what would happen. Never launches cmdc, never publishes a bridge
    request, never writes watchdog_state.json (logs only, marked DRYRUN).

.PARAMETER SimulateDead
    Dry-run only: force the dead path to prove one-review + delivery wiring.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\validation\Invoke-CommandCodeWatchdog.ps1
#>
[CmdletBinding()]
param(
    [datetime]$StartAt = (Get-Date),
    [double]$DurationHours = 12,
    [int]$IntervalMinutes = 30,
    [int]$StaleMinutes = 45,
    [string]$Model = 'meta/muse-ember-1.1:free',
    [switch]$Once,
    [switch]$DryRun,
    [switch]$SimulateDead
)

$ErrorActionPreference = 'Continue'
$Repo = 'D:\Master thesis\Adaptive remeshing'
$BridgeDir = Join-Path $env:USERPROFILE 'OpenClawPAD\ChatGPTBridge'
$Publisher = Join-Path $Repo '.agents\scripts\Invoke-ChatGPTBridge.ps1'
$PublisherContract = Join-Path $Repo '.agents\scripts\Bridge-ResearchContract.ps1'
$ProjectsRoot = Join-Path $env:USERPROFILE '.commandcode\projects'
$ActiveTaskPath = Join-Path $Repo 'project_coordination\ACTIVE_TASK.json'
$LogDir = Join-Path $Repo 'project_coordination\watchdog_logs'
$StatePath = Join-Path $LogDir 'watchdog_state.json'
$EndAt = $StartAt.AddHours($DurationHours)

# --- Singleton (fix 7): second instance exits immediately -------------------
$watchMutex = [Threading.Mutex]::new($false, 'Global\AdaptiveRemeshing.CommandCodeWatchdog')
$mutexHeld = $false
try { $mutexHeld = $watchMutex.WaitOne(0) }
catch [Threading.AbandonedMutexException] { $mutexHeld = $true }
if (-not $mutexHeld) {
    Write-Host "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') Another watchdog instance is already running; exiting."
    exit 0
}

if (-not (Test-Path -LiteralPath $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
$LogFile = Join-Path $LogDir ('watchdog_{0}.log' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))

function Write-WatchLog {
    param([string]$Message)
    $tag = if ($DryRun) { 'DRYRUN ' } else { '' }
    $line = '{0} {1}{2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $tag, $Message
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

function Get-RepoTaskContext {
    # Authoritative identity from ACTIVE_TASK.json (fix 6): never hard-code.
    try {
        $t = Get-Content -LiteralPath $ActiveTaskPath -Raw -Encoding UTF8 | ConvertFrom-Json
        [pscustomobject]@{
            task_id = [string]$t.task_id
            title = [string]$t.title
            goal_id = [string]$t.goal_id
            master_goal_status = [string]$t.master_goal_status
            cumulative_pbs = $t.cumulative_pbs_submissions
            cap = $t.registered_hpc_budget_cumulative_cap
            operation = [string]$t.scientific_operation
        }
    } catch {
        $null
    }
}

function Test-ModelPinned {
    # Fix 5: verify the exact free id exists in live `cmdc --list-models`.
    try {
        $list = (& cmdc --list-models 2>&1 | Out-String)
        if ($list -match [regex]::Escape($Model)) { return $true }
        Write-WatchLog "ERROR FAIL_CLOSED: model '$Model' not found in live cmdc --list-models; refusing to burn paid quota."
        return $false
    } catch {
        Write-WatchLog "ERROR FAIL_CLOSED: cmdc --list-models failed ($($_.Exception.Message)); refusing to launch."
        return $false
    }
}

function Get-RepoSessions {
    # Fix 3: discover slug(s) from disk by transcript-header cwd == this repo.
    $found = @()
    if (-not (Test-Path -LiteralPath $ProjectsRoot)) { return $found }
    foreach ($dir in @(Get-ChildItem -LiteralPath $ProjectsRoot -Directory -ErrorAction SilentlyContinue)) {
        $txs = @(Get-ChildItem -LiteralPath $dir.FullName -Filter '*.jsonl' -File -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -notmatch '\.checkpoints\.jsonl$' } |
            Sort-Object LastWriteTime -Descending)
        foreach ($tx in $txs) {
            try {
                $header = Get-Content -LiteralPath $tx.FullName -TotalCount 1 -Encoding UTF8
                $obj = $header | ConvertFrom-Json
                if ([string]$obj.cwd -eq $Repo) {
                    $found += [pscustomobject]@{
                        Dir = $dir.FullName; Slug = $dir.Name
                        Transcript = $tx.FullName; TxName = $tx.Name
                        SessionId = [string]$obj.id; LastWrite = $tx.LastWriteTime
                    }
                    break
                }
            } catch { continue }
        }
    }
    return $found
}

function Get-LiveCmdcHere {
    # Fix 3 (process side): cmdc node whose parent PowerShell launched it in
    # this repo (VS Code terminal / watchdog terminal), or a cmdc carrying
    # --continue/--resume/--yolo. Bare listeners from other repos excluded.
    $repoQuoted = [regex]::Escape($Repo)
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and
        $_.CommandLine -notmatch '\-\-help|\-\-version|\-\-list-models|^\s*cmd\s+(info|status|whoami|cloud|taste|mods|mcp|skills|acp|login|logout|update|config|providers|learn-taste)\b'
    })
    $mine = @()
    foreach ($p in $all) {
        $hit = $false
        if ($p.CommandLine -match '--continue|--resume|--yolo|--model') { $hit = $true }
        if (-not $hit -and $p.ParentProcessId) {
            $parent = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $p.ParentProcessId) -ErrorAction SilentlyContinue
            if ($parent -and $parent.CommandLine -match $repoQuoted) { $hit = $true }
        }
        if ($hit) { $mine += $p }
    }
    return $mine
}

function Test-BridgeIdle {
    $req = Join-Path $BridgeDir 'bridge_request.ready'
    $lock = Join-Path $BridgeDir 'bridge.lock'
    return (-not (Test-Path -LiteralPath $req)) -and (-not (Test-Path -LiteralPath $lock))
}

function Get-ValidatedDecision {
    # Parse the publisher's RETURNED validated inner JSON text (fix 1 + 4):
    # it is already identity-bound by Read-BridgeValidatedReply. Returns
    # $null on any mismatch; on success returns the parsed inner object with
    # correlation_id/task/goal re-verified here against the request just sent.
    param([string]$InnerText, [string]$ExpectedId, [string]$ExpectedTask, [string]$ExpectedGoal)
    if ([string]::IsNullOrWhiteSpace($InnerText)) { return $null }
    try {
        $inner = $InnerText | ConvertFrom-Json -ErrorAction Stop
        if ([string]$inner.correlation_id -cne $ExpectedId) {
            Write-WatchLog "Decision correlation mismatch ($($inner.correlation_id) -ne $ExpectedId); discarding."
            return $null
        }
        if ([string]$inner.task_id -cne $ExpectedTask) {
            Write-WatchLog "Decision task mismatch ($($inner.task_id) -ne $ExpectedTask); discarding."
            return $null
        }
        $g = if ($inner.goal_id) { [string]$inner.goal_id } elseif ($inner.next_operation -and $inner.next_operation.goal_id) { [string]$inner.next_operation.goal_id } else { '' }
        if ($g -cne $ExpectedGoal) {
            Write-WatchLog "Decision goal mismatch ($g -ne $ExpectedGoal); discarding."
            return $null
        }
        return $inner
    } catch {
        Write-WatchLog "Decision unparseable ($($_.Exception.Message)); discarding."
        return $null
    }
}

function Invoke-CompletionReview {
    param([pscustomobject]$Ctx, [string]$Why)
    # Returns [pscustomobject]@{ Complete; Instruction; RawInner; Handoff } or $null.
    if (-not (Test-BridgeIdle)) {
        Write-WatchLog 'Bridge transaction pending (request/lock present); skipping review dispatch, preserving transaction.'
        return $null
    }
    $leftover = Join-Path $BridgeDir 'bridge_response.ready'
    if (Test-Path -LiteralPath $leftover) {
        Write-WatchLog 'Unconsumed bridge_response.ready present at dispatch time; publisher will fail closed (BRIDGE_PENDING_RECONCILIATION_REQUIRED). Not archiving unseen; skipping dispatch.'
        return $null
    }
    if (-not (Test-Path -LiteralPath $Publisher)) {
        Write-WatchLog "ERROR bridge publisher missing: $Publisher; skipping review."
        return $null
    }
    $handoff = 'HND-METHODC-CASE3-WATCHDOG-REVIEW-{0}' -f (Get-Date -Format 'yyyyMMdd-HHmmss')
    $head = (& git -C $Repo rev-parse HEAD 2>$null | Select-Object -First 1)
    $req = [ordered]@{
        protocol = 'INDEPENDENT_STRUCTURED_REVIEW_V1'
        correlation_id = $handoff
        task_id = $Ctx.task_id
        title = $Ctx.title
        goal_id = $Ctx.goal_id
        commit_sha = $head
        research_contract = [ordered]@{
            goal_id = $Ctx.goal_id
            method = 'METHOD_C'
            operation = $Ctx.operation
            numerical_uncertainty = 'Whether the prior task predeclared numerical criteria (force/energy continuity, damage irreversibility, donor and message hashes) were met on authentic artifacts rather than narrative claims.'
            expected_numerical_result = 'Matching validated decision bound to this handoff: COMPLETE only with independent acceptance evidence, otherwise OPEN with one bounded next operation.'
            indicator_type = 'SYNTHETIC_TEST'
            indicator_role = 'METHOD_C_DRIVER'
            causal_evidence_status = 'MISSING'
        }
        request = "Watchdog restart review ($Why). Independently verify from repository evidence (ACTIVE_TASK.json, CURRENT_STATE.md, git log, latest validated bridge responses) whether the previous task is complete against its predeclared criteria. Distinguish (A) permission for one bounded diagnostic experiment, (B) scientific acceptance of resulting evidence, (C) overall goal completion; claim only what evidence supports. Model used by watchdog agent: muse-ember-1.1 (free), model id meta/muse-ember-1.1:free."
    }
    $prompt = "INDEPENDENT_STRUCTURED_REVIEW_V1`r`n" + ($req | ConvertTo-Json -Depth 8)
    if ($DryRun) {
        Write-WatchLog "WOULD publish guarded review handoff=$handoff task=$($Ctx.task_id) goal=$($Ctx.goal_id) op=$($Ctx.operation) via $Publisher (reviewer instruction would then be delivered verbatim to the relaunched session)."
        return [pscustomobject]@{ Complete = $false; Instruction = '[DRYRUN-SIMULATED reviewer next_instruction would be delivered here]'; RawInner = $null; Handoff = $handoff }
    }
    Write-WatchLog "Dispatching guarded completion review handoff=$handoff ($Why) ..."
    try {
        . $Publisher
        $replyText = Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $handoff -TaskId $Ctx.task_id -TimeoutMinutes 40
        $inner = Get-ValidatedDecision -InnerText $replyText -ExpectedId $handoff -ExpectedTask $Ctx.task_id -ExpectedGoal $Ctx.goal_id
        if (-not $inner) {
            Write-WatchLog 'No validated decision (publisher returned empty/blocked/unmatched); goal status unchanged from ACTIVE_TASK.json.'
            return $null
        }
        $complete = ([string]$inner.master_goal_status -eq 'COMPLETE')
        Write-WatchLog "Validated decision for $handoff : decision=$($inner.decision) master_goal_status=$($inner.master_goal_status) complete=$complete"
        return [pscustomobject]@{
            Complete = $complete
            Instruction = [string]$inner.next_instruction_to_antigravity
            RawInner = $replyText
            Handoff = $handoff
        }
    } catch {
        Write-WatchLog "Bridge dispatch failed/preserved ($($_.Exception.Message)); NOT claiming completion; status from ACTIVE_TASK.json stands."
        return $null
    }
}

function Start-CmdcSession {
    param([string]$Instruction, [string]$Why)
    # Fix 8: documented syntax `cmd --yolo --model <id> -c "<prompt>"`
    # (-c continues the most recent session here; positional prompt opens it).
    $cmdline = "cmdc --yolo --model $Model -c `"$Instruction`""
    if ($DryRun) {
        Write-WatchLog "WOULD launch new terminal (-NoExit): Set-Location '$Repo'; `$env:CMD_ZDR='1'; $cmdline  [$Why]"
        return
    }
    $inner = "Set-Location -LiteralPath '$Repo'; `$env:CMD_ZDR='1'; $cmdline"
    Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-Command', $inner) -WorkingDirectory $Repo
    Write-WatchLog "Launched new terminal (-NoExit) with: $cmdline [$Why]"
    Start-Sleep -Seconds 20
}

function Save-State {
    param([string]$Status, [string]$Detail, [string]$MasterStatus)
    if ($DryRun) {
        Write-WatchLog "DRYRUN state suppressed (status=$Status master_goal_status=$MasterStatus detail=$Detail)"
        return
    }
    $ctxNow = Get-RepoTaskContext
    [ordered]@{
        updated_at = (Get-Date).ToString('o')
        status = $Status
        detail = $Detail
        master_goal_status = $MasterStatus
        task_id = $(if ($ctxNow) { $ctxNow.task_id } else { $null })
        cumulative_pbs_submissions = $(if ($ctxNow) { $ctxNow.cumulative_pbs } else { $null })
        pbs_cap = $(if ($ctxNow) { $ctxNow.cap } else { $null })
        model_pinned = $Model
        log_file = $LogFile
    } | ConvertTo-Json | Set-Content -LiteralPath $StatePath -Encoding UTF8
}

try {
    Write-WatchLog "Watchdog starting. StartAt=$StartAt EndAt=$EndAt Once=$Once DryRun=$DryRun SimulateDead=$SimulateDead Model=$Model Log=$LogFile"

    $ctx = Get-RepoTaskContext
    if (-not $ctx -or [string]::IsNullOrWhiteSpace($ctx.task_id)) {
        Write-WatchLog 'ERROR FAIL_CLOSED: ACTIVE_TASK.json unreadable or missing task_id; exiting without reviews or launches.'
        Save-State 'FAIL_CLOSED_NO_TASK' 'ACTIVE_TASK.json unreadable' 'UNKNOWN'
        exit 2
    }
    Write-WatchLog "Task context: task_id=$($ctx.task_id) goal_id=$($ctx.goal_id) op=$($ctx.operation) master=$($ctx.master_goal_status) pbs=$($ctx.cumulative_pbs)/$($ctx.cap)"

    if (-not (Test-ModelPinned)) {
        Save-State 'FAIL_CLOSED_MODEL' "model $Model not verified in live list" $ctx.master_goal_status
        exit 3
    }
    Write-WatchLog "Model pin verified in live cmdc --list-models: $Model"

    $sessions = @(Get-RepoSessions)
    if ($sessions.Count -eq 0) {
        Write-WatchLog "ERROR FAIL_CLOSED: no transcript under $ProjectsRoot is bound to cwd=$Repo; exiting without reviews or launches."
        Save-State 'FAIL_CLOSED_NO_TRANSCRIPT' 'no repo-bound transcript found' $ctx.master_goal_status
        exit 4
    }
    foreach ($s in $sessions) {
        Write-WatchLog "Repo session matched: slug=$($s.Slug) session=$($s.SessionId) tx=$($s.TxName) updated=$($s.LastWrite)"
    }

    Save-State 'STARTED' 'watchdog started' $ctx.master_goal_status

    # Fix 2: one review per death/stale EPISODE. Re-armed only by a healthy check.
    $reviewArmed = $true
    $staleEpisodeLogged = $false
    $restarts = 0

    while ($true) {
        $now = Get-Date
        if (-not $Once -and $now -lt $StartAt) {
            Write-WatchLog "Waiting until $StartAt (now $now). Sleeping 60s."
            Start-Sleep -Seconds 60
            continue
        }
        if (-not $Once -and $now -ge $EndAt) {
            Write-WatchLog "Watch window ended ($EndAt). Exiting."
            Save-State 'WINDOW_ENDED' 'window elapsed' $ctx.master_goal_status
            break
        }

        $sessionsNow = @(Get-RepoSessions)
        $newest = $sessionsNow | Sort-Object LastWrite -Descending | Select-Object -First 1
        $live = @(Get-LiveCmdcHere)
        $ageMin = if ($newest) { ($now - $newest.LastWrite).TotalMinutes } else { $null }
        $procAlive = $live.Count -gt 0
        $txFresh = ($null -ne $ageMin) -and ($ageMin -le $StaleMinutes)
        $healthy = $procAlive -and $txFresh
        if ($SimulateDead -and $DryRun) { $procAlive = $false; $healthy = $false }
        Write-WatchLog ("check: live_repo_cmdc={0} slug={1} tx={2} age_min={3} healthy={4} review_armed={5}" -f $live.Count, $(if($newest){$newest.Slug}else{'<none>'}), $(if($newest){$newest.TxName}else{'<none>'}), $(if($null -ne $ageMin){[math]::Round($ageMin,1)}else{'n/a'}), $healthy, $reviewArmed)

        if ($healthy) {
            $reviewArmed = $true
            $staleEpisodeLogged = $false
            Save-State 'HEALTHY' 'repo cmdc alive with fresh transcript' $ctx.master_goal_status
        } else {
            $dead = -not $procAlive
            $staleOnly = $procAlive -and -not $txFresh
            if ($staleOnly) {
                if (-not $staleEpisodeLogged) {
                    Write-WatchLog "Idle/stale episode: cmdc alive but transcript age $([math]::Round($ageMin,1))min > ${StaleMinutes}min; logging once, waiting; NO review, NO duplicate spawn."
                    Save-State 'STALE_IDLE' 'process alive, transcript stale; waiting without review' $ctx.master_goal_status
                    $staleEpisodeLogged = $true
                }
            } elseif ($dead) {
                $instruction = $null
                $rawInner = $null
                if ($reviewArmed) {
                    $reviewArmed = $false
                    $res = Invoke-CompletionReview -Ctx $ctx -Why 'cmdc process for this repo not alive'
                    if ($res) {
                        if ($res.Complete) {
                            Write-WatchLog "Validated COMPLETE bound to handoff $($res.Handoff). Goal achieved; watchdog stopping."
                            Save-State 'GOAL_COMPLETE' "validated COMPLETE $($res.Handoff)" 'COMPLETE'
                            break
                        }
                        $instruction = $res.Instruction
                        $rawInner = $res.RawInner
                        if ($rawInner) {
                            $persistPath = Join-Path $LogDir ("watchdog_decision_{0}.json" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
                            if ($DryRun) {
                                Write-WatchLog "DRYRUN would persist validated inner JSON to $persistPath for the relaunched session to read first."
                            } else {
                                [IO.File]::WriteAllText($persistPath, $rawInner, [Text.UTF8Encoding]::new($false))
                                Write-WatchLog "Persisted validated inner JSON: $persistPath (relaunched session must read it before other work)."
                            }
                        }
                        if ([string]::IsNullOrWhiteSpace([string]$instruction)) {
                            $instruction = 'resume and continue: read and obey the validated bridge decision persisted by the watchdog before any other work; reconcile actual latest state from artifacts first.'
                        }
                        Write-WatchLog "Reviewer instruction bound to handoff $($res.Handoff) will be delivered verbatim to the relaunched session."
                    } else {
                        Write-WatchLog "No validated decision this death episode; relaunching with safe resume prompt (goal status unchanged)."
                    }
                } else {
                    Write-WatchLog 'Death episode already reviewed once; not re-dispatching. Relaunching with safe resume prompt.'
                }
                if ([string]::IsNullOrWhiteSpace([string]$instruction)) {
                    $instruction = 'resume and continue: reconcile actual latest state from repository artifacts (ACTIVE_TASK.json, CURRENT_STATE.md, ACTIVE_SESSION.json, latest bridge archives) before any other work; preserve all evidence and accounting; master goal remains ' + $ctx.master_goal_status + '.'
                }
                Save-State 'RESTARTING' "death episode; handoff=$($res.Handoff)" $ctx.master_goal_status
                Start-CmdcSession -Instruction $instruction -Why 'no live repo-matched cmdc'
                $restarts++
            }
        }

        if ($Once) { break }
        Start-Sleep -Seconds ($IntervalMinutes * 60)
    }

    Write-WatchLog "Watchdog exiting. Restarts issued: $restarts. Log: $LogFile"
} finally {
    if ($mutexHeld) { try { $watchMutex.ReleaseMutex() } catch {} }
    try { $watchMutex.Dispose() } catch {}
}
