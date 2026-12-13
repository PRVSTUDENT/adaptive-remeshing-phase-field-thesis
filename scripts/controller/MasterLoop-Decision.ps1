# MasterLoop-Decision.ps1 — pure decision branching for the PAD-native loop.
# Dot-source this file; call Resolve-MasterLoopDecision with the validated
# inner review JSON (already identity/hash/provenance-checked by the bridge
# contract + attestation layers). Returns a hashtable describing the next
# controller branch. No file I/O, no dispatch, no execution here: PAD (via
# Invoke-MasterLoopState.ps1) applies the branch to persistent state.
#
# Decision semantics (registered goal METHOD_C_NORMAL_BASELINE_RESOLUTION_V1):
#   APPROVE            -> CONTINUE_APPROVED (exact operation only; never allocates PBS)
#   REJECT             -> PARK_REJECTED (preserve; correct only if authorized+budget)
#   INSUFFICIENT_EVIDENCE -> COLLECT_EVIDENCE (bounded, specific items)
#   action WAIT        -> SUSPEND_WAIT (resume condition required)
#   COMPLETE+APPROVE+evidence -> FINAL_ACHIEVED_CANDIDATE (caller still requires
#                        authenticated receipt validation before persisting ACHIEVED)
#   anything else      -> BLOCKED_INVALID (fail closed, OPEN retained)

function Resolve-MasterLoopDecision {
    param(
        [Parameter(Mandatory)][object]$Decision,
        [string]$ExpectedGoalId = 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
    )
    $dec    = [string]$Decision.decision
    $action = [string]$Decision.action
    $goal   = [string]$Decision.goal_id
    $status = [string]$Decision.master_goal_status
    $evidence = @()
    if ($Decision.PSObject.Properties['master_goal_acceptance_evidence'] -and $Decision.master_goal_acceptance_evidence) {
        $evidence = @($Decision.master_goal_acceptance_evidence)
    } elseif ($Decision.PSObject.Properties['evidence'] -and $Decision.evidence) {
        $evidence = @($Decision.evidence)
    }
    $instr = ''
    if ($Decision.PSObject.Properties['next_instruction_to_antigravity']) { $instr = [string]$Decision.next_instruction_to_antigravity }
    $resume = ''
    foreach ($f in @('resume_condition','resume_conditions','wait_resume_condition')) {
        if ($Decision.PSObject.Properties[$f] -and $Decision[$f]) { $resume = [string]$Decision[$f]; break }
    }
    if (-not $resume -and $instr) { $resume = $instr }

    $invalid = {
        param([string]$Reason)
        return @{ branch='BLOCKED_INVALID'; decision=$dec; action=$action; execution_authorized=$false;
                 goal_complete=$false; resume_condition=''; next_instruction=$instr; reason=$Reason }
    }

    if ($goal -and $goal -ne $ExpectedGoalId) { return (& $invalid "GOAL_MISMATCH: $goal") }

    if ($status -eq 'COMPLETE') {
        if ($dec -ne 'APPROVE') { return (& $invalid 'COMPLETE_WITHOUT_APPROVE') }
        if ($evidence.Count -lt 1) { return (& $invalid 'COMPLETE_WITHOUT_EVIDENCE') }
        return @{ branch='FINAL_ACHIEVED_CANDIDATE'; decision=$dec; action=$action;
                 execution_authorized=$false; goal_complete=$true;
                 resume_condition=''; next_instruction=$instr;
                 reason='All final-confirmation predicates present; caller must still validate authenticated receipt (Ed25519, fingerprint, hashes, DOM) before persisting ACHIEVED' }
    }

    if ($action -eq 'STOP' -and $status -ne 'COMPLETE') { return (& $invalid 'STOP_WITHOUT_VALIDATED_FINAL_CONFIRMATION') }

    switch ($dec) {
        'APPROVE' {
            if ($action -in @('WAIT','STOP')) { return (& $invalid "APPROVE_WITH_$action") }
            return @{ branch='CONTINUE_APPROVED'; decision=$dec; action=$action;
                     execution_authorized=$true; goal_complete=$false;
                     resume_condition=''; next_instruction=$instr;
                     reason='Proceed with exact approved operation only, subject to existing gates and once-only accounting' }
        }
        'REJECT' {
            return @{ branch='PARK_REJECTED'; decision=$dec; action=$action;
                     execution_authorized=$false; goal_complete=$false;
                     resume_condition=$resume; next_instruction=$instr;
                     reason='Preserve rejected evidence; correction only when authorized with remaining budget; never redispatch unchanged candidate' }
        }
        'INSUFFICIENT_EVIDENCE' {
            if (-not $instr) { return (& $invalid 'INSUFFICIENT_WITHOUT_INSTRUCTION') }
            return @{ branch='COLLECT_EVIDENCE'; decision=$dec; action=$action;
                     execution_authorized=$false; goal_complete=$false;
                     resume_condition=$resume; next_instruction=$instr;
                     reason='Collect specifically requested missing evidence within existing authorization; do not invent results or relax criteria' }
        }
        default {
            if ($action -eq 'WAIT') {
                return @{ branch='SUSPEND_WAIT'; decision=$dec; action=$action;
                         execution_authorized=$false; goal_complete=$false;
                         resume_condition=$resume; next_instruction=$instr;
                         reason='Suspend blocked operation with recorded resume condition; continue independent authorized lanes if available' }
            }
            if ($action -eq 'STOP') { return (& $invalid 'STOP_WITHOUT_VALIDATED_FINAL_CONFIRMATION') }
            return (& $invalid "UNRECOGNIZED_DECISION_ACTION: $dec/$action")
        }
    }
}

# Final-confirmation predicate bundle (defense in depth at the PAD boundary).
# Returns $true only when every mandatory criterion holds on the VALIDATED
# decision object. Receipt/signature verification itself stays in
# attest_review.py + review_dispatcher.verify_receipt.
function Test-MasterLoopFinalConfirmation {
    param(
        [Parameter(Mandatory)][object]$Decision,
        [string]$ExpectedGoalId = 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
        [string]$ExpectedTaskId = '',
        [string]$ExpectedCorrelationId = '',
        [string]$ExpectedFingerprint = ''
    )
    $r = Resolve-MasterLoopDecision -Decision $Decision -ExpectedGoalId $ExpectedGoalId
    if ($r.branch -ne 'FINAL_ACHIEVED_CANDIDATE') { return $false }
    if ($ExpectedTaskId -and [string]$Decision.task_id -ne $ExpectedTaskId) { return $false }
    if ($ExpectedCorrelationId -and [string]$Decision.correlation_id -ne $ExpectedCorrelationId) { return $false }
    if ($ExpectedFingerprint -and [string]$Decision.fingerprint -ne $ExpectedFingerprint) { return $false }
    if (-not $Decision.reviewed_hashes) { return $false }
    if ([string]$Decision.reviewer -ne 'ChatGPT-independent-review') { return $false }
    if ([string]$Decision.author -eq [string]$Decision.reviewer) { return $false }
    if ([string]$Decision.master_goal_status -ne 'COMPLETE') { return $false }
    return $true
}
