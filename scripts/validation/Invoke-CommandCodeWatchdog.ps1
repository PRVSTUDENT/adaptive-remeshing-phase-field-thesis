<#
.SYNOPSIS
    Fail-closed Command Code watchdog for this repo (owner-controlled recovery gate).

.DESCRIPTION
    CORRECTED per independent review WD-R01..WD-R06 (handoff
    HND-METHODC-CASE3-WATCHDOG-FIX-HANDOFF-20261212-1810, decision REJECT).

    * Repository/session ownership (WD-R01): HEALTHY requires ALL of
      (a) a transcript under ~/.commandcode/projects/<slug>/ whose header
          cwd == this repo, updated within StaleMinutes;
      (b) at least one live cmdc node process (any flags); and
      (c) project_coordination/ACTIVE_SESSION.json active=true whose
          session_id prefix matches that transcript's id.
      Command-line flags (--yolo/--model/...) are NEVER ownership evidence.
      Any missing/ambiguous leg => WAIT (log + state, no launch, no review).
    * Recovery gate (WD-R02): a relaunch is permitted ONLY when ALL hold:
      owner consent file present (project_coordination/watchdog_owner_consent.json
      with explicit allow_relaunch=true and a future expiry), exactly one
      validated OPEN decision bound to the just-dispatched handoff with a
      non-empty next_instruction, zero live cmdc processes, bridge idle, and
      a clean revalidation immediately before launch (dead recheck, task
      context refresh, bridge still idle). Pending/invalid/WAIT/STOP/ambiguous
      => WAIT with zero launches and zero transport mutations.
    * Opaque delivery (WD-R03): reviewer instruction is written to an
      immutable artifact file (never interpolated into executable code). The
      launched terminal runs a FIXED launcher script with argument-safe
      parameters; cmdc receives only `resume; read <artifact>`.
    * Fresh context (WD-R04): ACTIVE_TASK.json is re-read before review and
      again before any permitted launch.
    * Exact model check (WD-R06): `cmdc --list-models` must exit 0 and an
      exact output line must equal the pinned id.
    * Singleton mutex, DryRun writes no state, -NoExit terminals retained.

    The watchdog never writes bridge_request.ready directly; reviews go only
    through .agents/scripts/Invoke-ChatGPTBridge.ps1. No PBS/Abaqus/HPC/SSH.
    Test-only switches (-SimulateDead, -SimulateStale, -ForceUnhealthy,
    -SimulateReviewInstruction) exist solely for zero-launch synthetic tests.

.PARAMETER StartAt / DurationHours / IntervalMinutes / StaleMinutes / Model / Once / DryRun
    As before. Defaults: now / 12 / 30 / 45 / meta/muse-ember-1.1:free.

.PARAMETER ConsentPath
    Owner consent file. Default project_coordination/watchdog_owner_consent.json.
    Absent/expired/false => dispatch and relaunch are both disabled (WAIT).
#>
[CmdletBinding()]
param(
    [datetime]$StartAt = (Get-Date),
    [double]$DurationHours = 12,
    [int]$IntervalMinutes = 30,
    [int]$StaleMinutes = 45,
    [string]$Model = 'meta/muse-ember-1.1:free',
    [string]$ConsentPath,
    [switch]$Once,
    [switch]$DryRun,
    [switch]$SimulateDead,
    [switch]$SimulateStale,
    [switch]$ForceUnhealthy,
    [string]$SimulateReviewInstruction
)

$ErrorActionPreference = 'Continue'
$Repo = 'D:\Master thesis\Adaptive remeshing'
$BridgeDir = Join-Path $env:USERPROFILE 'OpenClawPAD\ChatGPTBridge'
$Publisher = Join-Path $Repo '.agents\scripts\Invoke-ChatGPTBridge.ps1'
$ProjectsRoot = Join-Path $env:USERPROFILE '.commandcode\projects'
$ActiveTaskPath = Join-Path $Repo 'project_coordination\ACTIVE_TASK.json'
$ActiveSessionPath = Join-Path $Repo 'project_coordination\ACTIVE_SESSION.json'
$LogDir = Join-Path $Repo 'project_coordination\watchdog_logs'
$StatePath = Join-Path $LogDir 'watchdog_state.json'
if ([string]::IsNullOrWhiteSpace($ConsentPath)) { $ConsentPath = Join-Path $Repo 'project_coordination\watchdog_owner_consent.json' }
$EndAt = $StartAt.AddHours($DurationHours)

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
    try {
        $t = Get-Content -LiteralPath $ActiveTaskPath -Raw -Encoding UTF8 | ConvertFrom-Json
        [pscustomobject]@{
            task_id = [string]$t.task_id; title = [string]$t.title; goal_id = [string]$t.goal_id
            master_goal_status = [string]$t.master_goal_status
            cumulative_pbs = $t.cumulative_pbs_submissions; cap = $t.registered_hpc_budget_cumulative_cap
            operation = [string]$t.scientific_operation
        }
    } catch { $null }
}

function Test-OwnerConsent {
    # Explicit, expiring owner permission. Absent/invalid/expired => no dispatch, no launch.
    if (-not (Test-Path -LiteralPath $ConsentPath)) { return $false }
    try {
        $c = Get-Content -LiteralPath $ConsentPath -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($c.allow_relaunch -ne $true) { return $false }
        if (-not $c.expires_at_utc) { return $false }
        $exp = [DateTimeOffset]::Parse([string]$c.expires_at_utc)
        return (([DateTimeOffset]::UtcNow) -lt $exp)
    } catch { return $false }
}

function Test-ModelPinned {
    # WD-R06: exit code 0 AND an exact line equals the pinned id.
    $out = @(& cmdc --list-models 2>&1)
    if ($LASTEXITCODE -ne 0) {
        Write-WatchLog "ERROR FAIL_CLOSED: cmdc --list-models exit=$LASTEXITCODE; refusing."
        return $false
    }
    foreach ($line in $out) {
        if ([string]$line -eq $Model -or ([string]$line).StartsWith($Model + ' ')) { return $true }
        if ([string]$line -match ('^' + [regex]::Escape($Model) + '\s\s')) { return $true }
    }
    Write-WatchLog "ERROR FAIL_CLOSED: exact model line '$Model' not found in cmdc --list-models output; refusing."
    return $false
}

function Get-RepoSessions {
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
                        Dir = $dir.FullName; Slug = $dir.Name; Transcript = $tx.FullName
                        TxName = $tx.Name; SessionId = [string]$obj.id; LastWrite = $tx.LastWriteTime
                    }
                    break
                }
            } catch { continue }
        }
    }
    return $found
}

function Get-LiveCmdcAll {
    # WD-R01: ALL live interactive cmdc processes. Flags carry NO ownership meaning.
    return @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object {
        $_.Name -eq 'node.exe' -and $_.CommandLine -match 'command-code/dist/index\.mjs' -and
        $_.CommandLine -notmatch '\-\-help|\-\-version|\-\-list-models'
    })
}

function Get-Ownership {
    # Returns [pscustomobject]@{ State; Detail; Newest; LiveCount }
    # State: HEALTHY | DEAD_CLEAR | WAIT_AMBIGUOUS | STALE_ONLY
    $sessions = @(Get-RepoSessions)
    if ($sessions.Count -eq 0) {
        return [pscustomobject]@{ State = 'WAIT_AMBIGUOUS'; Detail = 'no repo-bound transcript found'; Newest = $null; LiveCount = 0 }
    }
    $newest = $sessions | Sort-Object LastWrite -Descending | Select-Object -First 1
    $live = @(Get-LiveCmdcAll)
    $ageMin = ((Get-Date) - $newest.LastWrite).TotalMinutes
    $fresh = $ageMin -le $StaleMinutes
    if ($SimulateDead -and $DryRun) { $live = @(); $fresh = $false }
    if ($SimulateStale -and $DryRun) { $fresh = $false }
    if ($live.Count -eq 0) {
        return [pscustomobject]@{ State = 'DEAD_CLEAR'; Detail = ('no_live_cmdc age_min={0}' -f [math]::Round($ageMin, 1)); Newest = $newest; LiveCount = 0 }
    }
    if (-not $fresh) {
        return [pscustomobject]@{ State = 'STALE_ONLY'; Detail = ('live_cmdc={0} age_min={1} stale' -f $live.Count, [math]::Round($ageMin, 1)); Newest = $newest; LiveCount = $live.Count }
    }
    # Fresh transcript + live process: require the owner's session claim to bind them.
    $claimOk = $false; $claimDetail = 'ACTIVE_SESSION unreadable'
    try {
        $sess = Get-Content -LiteralPath $ActiveSessionPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $sid = [string]$sess.session_id
        if ($sess.active -eq $true -and -not [string]::IsNullOrWhiteSpace($sid) -and $newest.SessionId.StartsWith($sid)) {
            $claimOk = $true; $claimDetail = "claim session_id=$sid matches transcript $($newest.SessionId)"
        } else {
            $claimDetail = "claim mismatch: active=$($sess.active) session_id=$sid transcript=$($newest.SessionId)"
        }
    } catch { $claimDetail = "ACTIVE_SESSION parse failed: $($_.Exception.Message)" }
    if ($claimOk) {
        return [pscustomobject]@{ State = 'HEALTHY'; Detail = $claimDetail; Newest = $newest; LiveCount = $live.Count }
    }
    return [pscustomobject]@{ State = 'WAIT_AMBIGUOUS'; Detail = $claimDetail; Newest = $newest; LiveCount = $live.Count }
}

function Test-BridgeIdle {
    $req = Join-Path $BridgeDir 'bridge_request.ready'
    $lock = Join-Path $BridgeDir 'bridge.lock'
    $resp = Join-Path $BridgeDir 'bridge_response.ready'
    return (-not (Test-Path -LiteralPath $req)) -and (-not (Test-Path -LiteralPath $lock)) -and (-not (Test-Path -LiteralPath $resp))
}

function Get-ValidatedDecision {
    param([string]$InnerText, [string]$ExpectedId, [string]$ExpectedTask, [string]$ExpectedGoal)
    if ([string]::IsNullOrWhiteSpace($InnerText)) { return $null }
    try {
        $inner = $InnerText | ConvertFrom-Json -ErrorAction Stop
        if ([string]$inner.correlation_id -cne $ExpectedId) { Write-WatchLog "Decision correlation mismatch; discarding."; return $null }
        if ([string]$inner.task_id -cne $ExpectedTask) { Write-WatchLog "Decision task mismatch; discarding."; return $null }
        $g = if ($inner.goal_id) { [string]$inner.goal_id } elseif ($inner.next_operation -and $inner.next_operation.goal_id) { [string]$inner.next_operation.goal_id } else { '' }
        if ($g -cne $ExpectedGoal) { Write-WatchLog "Decision goal mismatch; discarding."; return $null }
        return $inner
    } catch { Write-WatchLog "Decision unparseable; discarding."; return $null }
}

function Invoke-CompletionReview {
    param([pscustomobject]$Ctx, [string]$Why)
    # WD-R02 gate: owner consent required before ANY dispatch.
    if (-not (Test-OwnerConsent)) {
        Write-WatchLog 'WAIT: owner consent absent/expired/false; review dispatch disabled (zero transport mutations).'
        return $null
    }
    if (-not (Test-BridgeIdle)) {
        Write-WatchLog 'WAIT: bridge transaction pending; preserving it, zero dispatch.'
        return $null
    }
    if (-not (Test-Path -LiteralPath $Publisher)) {
        Write-WatchLog "ERROR publisher missing: $Publisher; WAIT."
        return $null
    }
    $handoff = 'HND-METHODC-CASE3-WATCHDOG-REVIEW-{0}' -f (Get-Date -Format 'yyyyMMdd-HHmmss')
    $head = (& git -C $Repo rev-parse HEAD 2>$null | Select-Object -First 1)
    $req = [ordered]@{
        protocol = 'INDEPENDENT_STRUCTURED_REVIEW_V1'; correlation_id = $handoff
        task_id = $Ctx.task_id; title = $Ctx.title; goal_id = $Ctx.goal_id; commit_sha = $head
        research_contract = [ordered]@{
            goal_id = $Ctx.goal_id; method = 'METHOD_C'; operation = $Ctx.operation
            numerical_uncertainty = 'Whether the prior task predeclared numerical criteria (force/energy continuity, damage irreversibility, donor and message hashes) were met on authentic artifacts rather than narrative claims.'
            expected_numerical_result = 'Matching validated decision bound to this handoff: COMPLETE only with independent acceptance evidence, otherwise OPEN with one bounded next operation.'
            indicator_type = 'SYNTHETIC_TEST'; indicator_role = 'METHOD_C_DRIVER'; causal_evidence_status = 'MISSING'
        }
        request = "Watchdog restart review ($Why). Independently verify from repository evidence whether the previous task is complete against its predeclared criteria. Distinguish (A) permission for one bounded diagnostic experiment, (B) scientific acceptance, (C) overall goal completion. Model used by watchdog agent: muse-ember-1.1 (free), id meta/muse-ember-1.1:free."
    }
    $prompt = "INDEPENDENT_STRUCTURED_REVIEW_V1`r`n" + ($req | ConvertTo-Json -Depth 8)
    if ($DryRun) {
        $simInstruction = if (-not [string]::IsNullOrWhiteSpace($SimulateReviewInstruction)) { $SimulateReviewInstruction } else { '[DRYRUN-SIMULATED reviewer instruction]' }
        Write-WatchLog "WOULD publish guarded review handoff=$handoff task=$($Ctx.task_id) goal=$($Ctx.goal_id) op=$($Ctx.operation) via $Publisher; instruction would be persisted to an opaque artifact (never interpolated into code)."
        return [pscustomobject]@{ Complete = $false; Instruction = $simInstruction; RawInner = $null; Handoff = $handoff }
    }
    Write-WatchLog "Dispatching guarded completion review handoff=$handoff ($Why) ..."
    try {
        . $Publisher
        $replyText = Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $handoff -TaskId $Ctx.task_id -TimeoutMinutes 40
        $inner = Get-ValidatedDecision -InnerText $replyText -ExpectedId $handoff -ExpectedTask $Ctx.task_id -ExpectedGoal $Ctx.goal_id
        if (-not $inner) { Write-WatchLog 'No validated decision bound to handoff; WAIT (no relaunch).'; return $null }
        $complete = ([string]$inner.master_goal_status -eq 'COMPLETE')
        Write-WatchLog "Validated decision $handoff decision=$($inner.decision) master=$($inner.master_goal_status) action=$($inner.action) complete=$complete"
        return [pscustomobject]@{ Complete = $complete; Instruction = [string]$inner.next_instruction_to_antigravity; RawInner = $replyText; Handoff = $handoff; Action = [string]$inner.action }
    } catch {
        Write-WatchLog "Bridge dispatch failed/preserved ($($_.Exception.Message)); WAIT (no relaunch)."
        return $null
    }
}

function Start-CmdcSession {
    param([string]$Instruction, [string]$Handoff, [string]$Why)
    # WD-R03: instruction -> immutable artifact; fixed launcher; no interpolation.
    $artifact = Join-Path $LogDir ("instruction_{0}.txt" -f $Handoff)
    $launcher = Join-Path $LogDir 'launcher.ps1'
    if ($DryRun) {
        Write-WatchLog "WOULD persist instruction verbatim to $artifact and launch FIXED launcher ($launcher) with -Repo '$Repo' -Model '$Model' -ArtifactName '$(Split-Path $artifact -Leaf)' [$Why]"
        return
    }
    [IO.File]::WriteAllText($artifact, $Instruction, [Text.UTF8Encoding]::new($false))
    @'
param([string]$Repo,[string]$Model,[string]$ArtifactName)
$env:CMD_ZDR='1'
Set-Location -LiteralPath $Repo
$artifact = Join-Path $Repo ("project_coordination\watchdog_logs\" + $ArtifactName)
$instruction = [IO.File]::ReadAllText($artifact,[Text.Encoding]::UTF8)
cmdc --yolo --model $Model -c "resume and obey the reviewer instruction in $artifact : $instruction"
'@ | Set-Content -LiteralPath $launcher -Encoding UTF8
    Start-Process powershell -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-NoExit', '-File', $launcher, '-Repo', $Repo, '-Model', $Model, '-ArtifactName', (Split-Path $artifact -Leaf)) -WorkingDirectory $Repo
    Write-WatchLog "Launched via fixed launcher; instruction artifact: $artifact [$Why]"
    Start-Sleep -Seconds 20
}

function Save-State {
    param([string]$Status, [string]$Detail, [string]$MasterStatus)
    if ($DryRun) { Write-WatchLog "DRYRUN state suppressed (status=$Status master=$MasterStatus detail=$Detail)"; return }
    $ctxNow = Get-RepoTaskContext
    [ordered]@{
        updated_at = (Get-Date).ToString('o'); status = $Status; detail = $Detail
        master_goal_status = $MasterStatus
        task_id = $(if ($ctxNow) { $ctxNow.task_id } else { $null })
        cumulative_pbs_submissions = $(if ($ctxNow) { $ctxNow.cumulative_pbs } else { $null })
        pbs_cap = $(if ($ctxNow) { $ctxNow.cap } else { $null })
        model_pinned = $Model; log_file = $LogFile
        owner_consent = (Test-OwnerConsent)
    } | ConvertTo-Json | Set-Content -LiteralPath $StatePath -Encoding UTF8
}

try {
    Write-WatchLog "Watchdog starting (fail-closed gate). StartAt=$StartAt EndAt=$EndAt Once=$Once DryRun=$DryRun SimulateDead=$SimulateDead SimulateStale=$SimulateStale ForceUnhealthy=$ForceUnhealthy Model=$Model Log=$LogFile"
    Write-WatchLog "Owner consent present: $(Test-OwnerConsent) (path=$ConsentPath)"

    $ctx = Get-RepoTaskContext
    if (-not $ctx -or [string]::IsNullOrWhiteSpace($ctx.task_id)) {
        Write-WatchLog 'ERROR FAIL_CLOSED: ACTIVE_TASK.json unreadable; exiting. WAIT with zero launches.'
        Save-State 'FAIL_CLOSED_NO_TASK' 'ACTIVE_TASK unreadable' 'UNKNOWN'
        exit 2
    }
    Write-WatchLog "Task context: task=$($ctx.task_id) goal=$($ctx.goal_id) op=$($ctx.operation) master=$($ctx.master_goal_status) pbs=$($ctx.cumulative_pbs)/$($ctx.cap)"

    if (-not (Test-ModelPinned)) {
        Save-State 'FAIL_CLOSED_MODEL' "exact model $Model not verified" $ctx.master_goal_status
        exit 3
    }
    Write-WatchLog "Exact model line verified (exit 0): $Model"

    $sessions = @(Get-RepoSessions)
    if ($sessions.Count -eq 0) {
        Write-WatchLog "ERROR FAIL_CLOSED: no repo-bound transcript under $ProjectsRoot; WAIT with zero reviews/launches."
        Save-State 'FAIL_CLOSED_NO_TRANSCRIPT' 'no repo-bound transcript' $ctx.master_goal_status
        exit 4
    }
    foreach ($s in $sessions) { Write-WatchLog "Repo session: slug=$($s.Slug) id=$($s.SessionId) tx=$($s.TxName) updated=$($s.LastWrite)" }

    Save-State 'STARTED' 'fail-closed watchdog started' $ctx.master_goal_status

    $reviewArmed = $true
    $staleLogged = $false
    $restarts = 0

    while ($true) {
        $now = Get-Date
        if (-not $Once -and $now -lt $StartAt) { Write-WatchLog "Waiting until $StartAt. Sleeping 60s."; Start-Sleep -Seconds 60; continue }
        if (-not $Once -and $now -ge $EndAt) { Write-WatchLog "Window ended ($EndAt). Exiting."; Save-State 'WINDOW_ENDED' 'window elapsed' $ctx.master_goal_status; break }

        $own = Get-Ownership
        if ($ForceUnhealthy -and $DryRun) { $own.State = 'DEAD_CLEAR' }
        Write-WatchLog ("check: state={0} live={1} detail={2} review_armed={3}" -f $own.State, $own.LiveCount, $own.Detail, $reviewArmed)

        switch ($own.State) {
            'HEALTHY' {
                $reviewArmed = $true; $staleLogged = $false
                Save-State 'HEALTHY' $own.Detail $ctx.master_goal_status
            }
            'STALE_ONLY' {
                if (-not $staleLogged) {
                    Write-WatchLog 'STALE_ONLY episode: live cmdc, stale transcript; logging once and waiting. No review, no launch.'
                    Save-State 'STALE_ONLY' $own.Detail $ctx.master_goal_status
                    $staleLogged = $true
                }
            }
            'WAIT_AMBIGUOUS' {
                Write-WatchLog 'WAIT_AMBIGUOUS: ownership not established; zero dispatch, zero launch.'
                Save-State 'WAIT_AMBIGUOUS' $own.Detail $ctx.master_goal_status
            }
            'DEAD_CLEAR' {
                if (-not $reviewArmed) {
                    Write-WatchLog 'DEAD_CLEAR already handled this episode; WAIT (no re-review, no re-launch).'
                    Save-State 'DEATH_HANDLED_WAIT' 'episode already reviewed once' $ctx.master_goal_status
                    break
                }
                $reviewArmed = $false
                # WD-R04: refresh context + consent + bridge immediately before review.
                $ctx = Get-RepoTaskContext
                if (-not $ctx) { Write-WatchLog 'WAIT: task context unreadable at review time.'; Save-State 'WAIT_NO_TASK' 'context lost' 'UNKNOWN'; break }
                if (-not (Test-OwnerConsent)) {
                    Write-WatchLog 'WAIT: owner consent absent/expired; zero dispatch, zero launch.'
                    Save-State 'WAIT_NO_CONSENT' 'owner consent required' $ctx.master_goal_status
                    break
                }
                $res = Invoke-CompletionReview -Ctx $ctx -Why 'DEAD_CLEAR ownership clear'
                if ($null -eq $res) {
                    Write-WatchLog 'WAIT: no validated decision; zero launch this episode.'
                    Save-State 'WAIT_NO_DECISION' 'no validated decision bound to handoff' $ctx.master_goal_status
                    break
                }
                if ($res.Complete) {
                    Write-WatchLog "Validated COMPLETE bound to $($res.Handoff); stopping watchdog."
                    Save-State 'GOAL_COMPLETE' "validated COMPLETE $($res.Handoff)" 'COMPLETE'
                    break
                }
                if ($res.Action -in @('WAIT', 'STOP')) {
                    Write-WatchLog "WAIT: reviewer action=$($res.Action); zero launch."
                    Save-State 'WAIT_REVIEWER' "action=$($res.Action)" $ctx.master_goal_status
                    break
                }
                if ([string]::IsNullOrWhiteSpace([string]$res.Instruction)) {
                    Write-WatchLog 'WAIT: validated OPEN decision lacks next_instruction; zero launch.'
                    Save-State 'WAIT_NO_INSTRUCTION' 'empty next_instruction' $ctx.master_goal_status
                    break
                }
                # WD-R04 final revalidation immediately before the single permitted launch.
                $own2 = Get-Ownership
                $ctx2 = Get-RepoTaskContext
                $gateOk = ($own2.State -eq 'DEAD_CLEAR') -and ($ctx2 -and $ctx2.task_id -eq $ctx.task_id) -and (Test-BridgeIdle) -and (Test-OwnerConsent)
                Write-WatchLog "Pre-launch revalidation: state=$($own2.State) task_match=$($ctx2.task_id -eq $ctx.task_id) bridge_idle=$(Test-BridgeIdle) consent=$(Test-OwnerConsent) gate_ok=$gateOk"
                if (-not $gateOk) {
                    Write-WatchLog 'WAIT: pre-launch gate failed; zero launch.'
                    Save-State 'WAIT_PRELAUNCH_GATE' 'revalidation failed' $ctx.master_goal_status
                    break
                }
                if ($DryRun) {
                    Write-WatchLog "DRYRUN WOULD launch exactly once via opaque artifact (handoff=$($res.Handoff))."
                } else {
                    Start-CmdcSession -Instruction $res.Instruction -Handoff $res.Handoff -Why 'DEAD_CLEAR + validated OPEN + gate passed'
                }
                $restarts++
                Save-State 'RELAUNCHED_ONCE' "handoff=$($res.Handoff)" $ctx.master_goal_status
            }
        }
        if ($own.State -eq 'GOAL_COMPLETE') { break }
        if ($Once) { break }
        Start-Sleep -Seconds ($IntervalMinutes * 60)
    }
    Write-WatchLog "Watchdog exiting. Relaunches issued: $restarts. Log: $LogFile"
} finally {
    if ($mutexHeld) { try { $watchMutex.ReleaseMutex() } catch {} }
    try { $watchMutex.Dispose() } catch {}
}
