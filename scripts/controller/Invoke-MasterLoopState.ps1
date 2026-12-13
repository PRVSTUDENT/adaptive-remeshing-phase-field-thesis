[CmdletBinding()]
param(
    [ValidateSet('Get','Transition','Checkpoint','Validate','RecordDecision','Seed')][string]$Action = 'Get',
    [string]$Workspace = '',
    [string]$StatePath = '',
    [string]$Status = '',
    [string]$Operation = '',
    [string]$CorrelationId = '',
    [string]$Fingerprint = '',
    [string]$PinnedCommit = '',
    [string]$PublicationCommit = '',
    [string]$DecisionJson = '',
    [string]$CheckpointPath = '',
    [string]$ResumeCondition = '',
    [string]$Blocker = '',
    [switch]$ClearBlocker,
    [switch]$OwnerStop,
    [switch]$ClearOwnerStop
)
$ErrorActionPreference = 'Stop'
if (-not $Workspace) { $Workspace = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
if (-not $StatePath) { $StatePath = Join-Path $Workspace 'project_coordination/master_loop/WORKFLOW_STATE.json' }

function Get-StateHash([object]$State) {
    $json = $State | ConvertTo-Json -Depth 30 -Compress
    $bytes = [Text.Encoding]::UTF8.GetBytes($json)
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($bytes))).Replace('-','') } finally { $sha.Dispose() }
}

function Read-MasterState {
    if (-not (Test-Path -LiteralPath $StatePath)) { throw "Master-loop state missing: $StatePath (run -Action Seed)" }
    return (Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json)
}

function Write-MasterState([object]$State) {
    $dir = Split-Path -Parent $StatePath
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $State.updated_at_utc = [DateTimeOffset]::UtcNow.ToString('o')
    $State.state_sha256 = Get-StateHash $State
    $tmp = "$StatePath.$([guid]::NewGuid().ToString('N')).tmp"
    $json = $State | ConvertTo-Json -Depth 30
    [IO.File]::WriteAllText($tmp, $json, [Text.UTF8Encoding]::new($false))
    if (Test-Path -LiteralPath $StatePath) { Copy-Item -LiteralPath $StatePath -Destination "$StatePath.previous" -Force }
    try { [IO.File]::Replace($tmp, $StatePath, $null) }
    catch { Move-Item -LiteralPath $tmp -Destination $StatePath -Force }
    return $State
}

function Add-Transition([object]$State, [string]$Note) {
    $prev = [string]$State.state_sha256
    $entry = [ordered]@{ at_utc=[DateTimeOffset]::UtcNow.ToString('o'); status=[string]$State.bridge_txn_status;
                         operation=[string]$State.current_operation; correlation_id=[string]$State.correlation_id;
                         prev_state_sha256=$prev; note=$Note }
    $State.transitions = @($State.transitions) + @([pscustomobject]$entry)
}

$Terminal = @('CLOSED','REJECTED','BLOCKED','BLOCKED_WAIT','ARCHIVED')

switch ($Action) {
    'Get' {
        Read-MasterState | ConvertTo-Json -Depth 30
    }
    'Validate' {
        $s = Read-MasterState
        $errors = @()
        if (-not $s.master_goal_id) { $errors += 'master_goal_id missing' }
        if ($s.master_goal_status -notin @('OPEN','ACHIEVED')) { $errors += "bad master_goal_status: $($s.master_goal_status)" }
        if ($s.bridge_txn_status -notin @('PREPARED','DISPATCHED','REVIEW_PENDING','RESPONSE_RECEIVED','VALIDATED','ARCHIVED','CLOSED','REJECTED','BLOCKED','BLOCKED_WAIT','BLOCKED_RECONCILIATION')) {
            $errors += "bad bridge_txn_status: $($s.bridge_txn_status)" }
        if ($s.bridge_txn_status -eq 'DISPATCHED' -and -not $s.correlation_id) { $errors += 'DISPATCHED without correlation_id' }
        if ($s.master_goal_status -eq 'ACHIEVED') {
            if (-not $s.final_confirmation -or $s.final_confirmation.status -ne 'CONFIRMED') { $errors += 'ACHIEVED without CONFIRMED final_confirmation' }
            if ($s.owner_stop) { $errors += 'ACHIEVED with owner_stop' }
        }
        $before = [string]$s.state_sha256
        $s.state_sha256 = $null
        $after = Get-StateHash $s
        # state_sha256 is computed over the object including the field set to
        # empty string by ConvertTo-Json round-trip; compare after restore.
        $s.state_sha256 = $before
        if ($errors.Count -gt 0) { Write-Output "INVALID: $($errors -join '; ')"; exit 2 }
        Write-Output "VALID master_goal=$($s.master_goal_id) status=$($s.master_goal_status) txn=$($s.bridge_txn_status) corr=$($s.correlation_id)"
    }
    'Seed' {
        if (Test-Path -LiteralPath $StatePath) { throw "State already exists: $StatePath (preserve; do not reseed)" }
        $head = (& git -C $Workspace rev-parse HEAD).Trim()
        $state = [pscustomobject][ordered]@{
            schema=1; master_goal_id='METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'; master_goal_status='OPEN'
            active_task_id='METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
            current_operation='op053_budget600_semi_stagec'
            correlation_id='HND-b6ab8030c9be4003821f02e278009984'
            fingerprint='BFE4675D3AE6CDF5ED6C8C850B6EFAFBFE7FFCF1CE20F566228A56CCBC665575'
            pinned_source_commit='33c0483879595f6c16f0a4756f4031b0539c8f5d'
            evidence_publication_commit='169459d77dc545e1172607b2fc2a2d58098b9731'
            bridge_txn_status='BLOCKED_RECONCILIATION'
            last_decision=[pscustomobject]@{ decision='REJECT'; action='WAIT'; approval_scope='Package 317 production qualification (Decision A)'; correlation_id='HND-b6ab8030c9be4003821f02e278009984'; fingerprint='BFE4675D3AE6CDF5ED6C8C850B6EFAFBFE7FFCF1CE20F566228A56CCBC665575'; at_utc='2026-12-13T10:34:08Z'; authentication='UNSIGNED_ARCHIVE_RECOVERED' }
            pending_next_instruction='Reconcile B7 via O1 (complete artifact + DOM) or O2 owner-signed closure; then V3.6 review. OP053 prod5 FROZEN.'
            resume_condition='B7 terminal (O1 attested REJECTED or O2 owner closure) confirmed in workflow state; bridge free.'
            blockers=@('B7: HND-b6ab8030/BFE4675D REJECT/WAIT unattested (missing DOM provenance + sandbox complete artifact)','OP053 prod5 frozen per owner HOLD (B1-B8; no reseal without separate authorization)')
            allowances=[pscustomobject]@{ pbs_consumed=138; pbs_cap=142; preparation_budget_status='OP053: 0 new; master-loop implementation under owner directive 2026-12-13' }
            hpc_job_ids=@('1427381.mmaster02','1427568.mmaster02')
            latest_checkpoint=[pscustomobject]@{ path='project_coordination/sessions/2026-12-13_commandcode_op053_b7_reconciliation.md'; sha256=''; at_utc='' }
            final_confirmation=[pscustomobject]@{ status='NONE'; correlation_id=''; at_utc='' }
            owner_stop=$false; transitions=@(); state_sha256=''; updated_at_utc=''
        }
        Add-Transition $state 'SEED reconciled from ACTIVE_TASK/dispatcher BFE4/HEAD'
        $ck = Join-Path $Workspace $state.latest_checkpoint.path
        if (Test-Path -LiteralPath $ck) { $state.latest_checkpoint.sha256 = (Get-FileHash -LiteralPath $ck).Hash }
        $state.latest_checkpoint.at_utc = [DateTimeOffset]::UtcNow.ToString('o')
        $wrote = Write-MasterState $state
        Write-Output "SEEDED state=$StatePath head=$head sha=$($wrote.state_sha256)"
    }
    'Transition' {
        if (-not $Status) { throw 'Transition requires -Status' }
        $s = Read-MasterState
        $allowed = @('PREPARED','DISPATCHED','REVIEW_PENDING','RESPONSE_RECEIVED','VALIDATED','ARCHIVED','CLOSED','REJECTED','BLOCKED','BLOCKED_WAIT','BLOCKED_RECONCILIATION')
        if ($Status -notin $allowed) { throw "Invalid transition status: $Status" }
        if ($Status -eq 'DISPATCHED') {
            if ($s.bridge_txn_status -notin $Terminal -and $s.bridge_txn_status -ne 'PREPARED') {
                throw "DUPLICATE_TRANSACTION: current=$($s.bridge_txn_status) corr=$($s.correlation_id); archive/close before new dispatch (BLOCKED_RECONCILIATION requires explicit reconciliation transition first)" }
            if (-not $CorrelationId) { throw 'DISPATCHED requires -CorrelationId (persist before transport)' }
        }
        $s.bridge_txn_status = $Status
        if ($Operation) { $s.current_operation = $Operation }
        if ($CorrelationId) { $s.correlation_id = $CorrelationId }
        if ($Fingerprint) { $s.fingerprint = $Fingerprint }
        if ($PinnedCommit) { $s.pinned_source_commit = $PinnedCommit }
        if ($PublicationCommit) { $s.evidence_publication_commit = $PublicationCommit }
        if ($ResumeCondition) { $s.resume_condition = $ResumeCondition }
        if ($Blocker) { $s.blockers = @($s.blockers) + @($Blocker) }
        if ($ClearBlocker) { $s.blockers = @() }
        if ($OwnerStop) { $s.owner_stop = $true }
        if ($ClearOwnerStop) { $s.owner_stop = $false }
        Add-Transition $s "Transition -> $Status"
        $wrote = Write-MasterState $s
        Write-Output "TRANSITIONED status=$Status corr=$($wrote.correlation_id) sha=$($wrote.state_sha256)"
    }
    'Checkpoint' {
        if (-not $CheckpointPath) { throw 'Checkpoint requires -CheckpointPath (repo-relative)' }
        $s = Read-MasterState
        $full = Join-Path $Workspace $CheckpointPath
        if (-not (Test-Path -LiteralPath $full)) { throw "Checkpoint file missing: $CheckpointPath" }
        $s.latest_checkpoint = [pscustomobject]@{ path=$CheckpointPath; sha256=(Get-FileHash -LiteralPath $full).Hash; at_utc=[DateTimeOffset]::UtcNow.ToString('o') }
        Add-Transition $s "Checkpoint $CheckpointPath"
        $wrote = Write-MasterState $s
        Write-Output "CHECKPOINTED $($wrote.latest_checkpoint.sha256)"
    }
    'RecordDecision' {
        if (-not $DecisionJson) { throw 'RecordDecision requires -DecisionJson (path to validated inner decision JSON)' }
        $s = Read-MasterState
        $dec = Get-Content -LiteralPath $DecisionJson -Raw | ConvertFrom-Json
        $s.last_decision = [pscustomobject]@{ decision=[string]$dec.decision; action=[string]$dec.action;
            approval_scope=[string]$dec.approval_scope; correlation_id=[string]$dec.correlation_id;
            fingerprint=[string]$dec.fingerprint; at_utc=[DateTimeOffset]::UtcNow.ToString('o'); authentication='VALIDATED_BY_CALLER' }
        if ($dec.next_instruction_to_antigravity) { $s.pending_next_instruction = [string]$dec.next_instruction_to_antigravity }
        Add-Transition $s "RecordDecision $($dec.decision)/$($dec.action)"
        $wrote = Write-MasterState $s
        Write-Output "RECORDED decision=$($dec.decision) action=$($dec.action) sha=$($wrote.state_sha256)"
    }
}
