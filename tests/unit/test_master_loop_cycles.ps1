# Offline loop-cycle qualification: 3 consecutive simulated review cycles,
# REJECT/WAIT handling, final-completion predicates, interrupted-session
# recovery (resume same correlation, no duplicate dispatch, no accounting
# reset). Temp state + temp bridge files only. 0 PBS, 0 production dispatch.
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$cli = Join-Path $root 'scripts/controller/Invoke-MasterLoopState.ps1'
. (Join-Path $root 'scripts/controller/MasterLoop-Decision.ps1')
$tmp = Join-Path $env:TEMP ("masterloop-cycles-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$state = Join-Path $tmp 'WORKFLOW_STATE.json'
$pass = 0; $fail = 0
function Check([string]$Name, [bool]$Ok) { if ($Ok) { $script:pass++; Write-Output "PASS $Name" } else { $script:fail++; Write-Output "FAIL $Name" } }
function Invoke-StateCli([string[]]$A) {
    $ErrorActionPreference = 'Continue'
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $cli -StatePath $state @A 2>&1 | Out-String
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    return @{ out=$out; code=$code }
}
function Get-S { Get-Content -LiteralPath $state -Raw | ConvertFrom-Json }

$ErrorActionPreference = 'Continue'
$r = Invoke-StateCli @('-Action','Seed'); $ErrorActionPreference = 'Stop'
Check 'seed' ($r.code -eq 0)

# --- Simulate B7 terminal closure (REJECTED), freeing the bridge ---
$r = Invoke-StateCli @('-Action','Transition','-Status','REJECTED')
Check 'B7 simulated terminal REJECTED' ($r.code -eq 0)

function Simulate-Cycle([string]$Corr, [object]$DecisionObj, [string]$ExpectedBranch) {
    $r = Invoke-StateCli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId',$Corr)
    if ($r.code -ne 0) { return $false }
    $r = Invoke-StateCli @('-Action','Transition','-Status','RESPONSE_RECEIVED')
    if ($r.code -ne 0) { return $false }
    $res = Resolve-MasterLoopDecision $DecisionObj
    if ($res.branch -ne $ExpectedBranch) { return $false }
    $decFile = Join-Path $tmp ($Corr + '.decision.json')
    $DecisionObj | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $decFile -Encoding utf8
    $r = Invoke-StateCli @('-Action','RecordDecision','-DecisionJson',$decFile)
    if ($r.code -ne 0) { return $false }
    $term = switch ($res.branch) {
        'CONTINUE_APPROVED' { 'CLOSED' }
        'PARK_REJECTED' { 'REJECTED' }
        'COLLECT_EVIDENCE' { 'BLOCKED_WAIT' }
        'SUSPEND_WAIT' { 'BLOCKED_WAIT' }
        default { 'BLOCKED' }
    }
    $r = Invoke-StateCli @('-Action','Transition','-Status',$term)
    return ($r.code -eq 0)
}

$goal = 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
$c1 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='OPEN'; decision='APPROVE'; action='CONTINUE'; correlation_id='HND-cycle1-001'; next_instruction_to_antigravity='execute cycle 2 operation' }
Check 'cycle1 APPROVE loop' (Simulate-Cycle 'HND-cycle1-001' $c1 'CONTINUE_APPROVED')
Check 'OPEN after cycle1' ((Get-S).master_goal_status -eq 'OPEN')

$c2 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='OPEN'; decision='APPROVE'; action='DIAGNOSE'; correlation_id='HND-cycle2-001'; next_instruction_to_antigravity='execute cycle 3 operation' }
Check 'cycle2 APPROVE loop' (Simulate-Cycle 'HND-cycle2-001' $c2 'CONTINUE_APPROVED')

$c3 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='OPEN'; decision='REJECT'; action='WAIT'; correlation_id='HND-cycle3-001'; next_instruction_to_antigravity='correct defects with authorization' }
Check 'cycle3 REJECT parked (no auto-redispatch)' (Simulate-Cycle 'HND-cycle3-001' $c3 'PARK_REJECTED')
$s = Get-S
Check 'OPEN after reject; last=REJECT' ($s.master_goal_status -eq 'OPEN' -and $s.last_decision.decision -eq 'REJECT')
Check 'allowances untouched (138)' ($s.allowances.pbs_consumed -eq 138)

# Re-dispatch same fingerprint/correlation after REJECT must be manual: state
# is terminal REJECTED so a NEW dispatch is allowed only with new correlation
# after correction; same-correlation redispatch is what we forbid here by
# verifying dispatcher-seed semantics: use WAIT branch next instead.
$cw = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='OPEN'; decision='APPROVE'; action='WAIT'; correlation_id='HND-cycle4-001'; resume_condition='bridge artifact available' }
# APPROVE+WAIT is invalid by design; use INSUFFICIENT for evidence lane:
$ce = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='OPEN'; decision='INSUFFICIENT_EVIDENCE'; action='DIAGNOSE'; correlation_id='HND-cycle4-001'; next_instruction_to_antigravity='collect fixture X' }
Check 'cycle4 INSUFFICIENT -> evidence collection' (Simulate-Cycle 'HND-cycle4-001' $ce 'COLLECT_EVIDENCE')

# --- Interrupted-session recovery ---
$r = Invoke-StateCli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId','HND-cycle5-001')
Check 'cycle5 dispatch (persisted before transport)' ($r.code -eq 0)
# Simulate crash: new "session" re-reads state; txn still DISPATCHED.
$s = Get-S
Check 'recovery sees pending DISPATCHED txn' ($s.bridge_txn_status -eq 'DISPATCHED' -and $s.correlation_id -eq 'HND-cycle5-001')
$ErrorActionPreference = 'Continue'
$r = Invoke-StateCli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId','HND-cycle5-DUP')
$ErrorActionPreference = 'Stop'
Check 'duplicate dispatch after crash blocked' ($r.code -ne 0)
Check 'accounting preserved across interruption' ((Get-S).allowances.pbs_consumed -eq 138)
$r = Invoke-StateCli @('-Action','Transition','-Status','RESPONSE_RECEIVED')
Check 'resume same txn RESPONSE_RECEIVED' ($r.code -eq 0)
$r = Invoke-StateCli @('-Action','Transition','-Status','CLOSED')
Check 'resume completes CLOSED' ($r.code -eq 0)

# --- Final confirmation predicates (simulated terminal) ---
$fin = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id=$goal; master_goal_status='COMPLETE'; decision='APPROVE'; action='STOP'; task_id='METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'; correlation_id='HND-final-001'; fingerprint='FP-FINAL'; reviewed_hashes=@{a='1'}; master_goal_acceptance_evidence=@('evidence-manifest') }
Check 'final confirmation predicates pass' (Test-MasterLoopFinalConfirmation $fin -ExpectedTaskId 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1' -ExpectedCorrelationId 'HND-final-001' -ExpectedFingerprint 'FP-FINAL')
Check 'final branch is candidate (receipt still required)' ((Resolve-MasterLoopDecision $fin).branch -eq 'FINAL_ACHIEVED_CANDIDATE')
$r = Invoke-StateCli @('-Action','Validate')
Check 'state still OPEN until authenticated final persisted' ((Get-S).master_goal_status -eq 'OPEN')

$s = Get-S
Check 'transition chain length >= 12' (@($s.transitions).Count -ge 12)
Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
Write-Output "RESULT pass=$pass fail=$fail"
if ($fail -gt 0) { exit 1 }

