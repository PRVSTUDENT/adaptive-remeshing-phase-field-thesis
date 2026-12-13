# Offline tests for Invoke-MasterLoopState.ps1 + MasterLoop-Decision.ps1.
# Uses a temp state file only; never touches production WORKFLOW_STATE.json,
# the bridge, or HPC. Run: powershell -File tests/unit/test_master_loop_state.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$cli = Join-Path $root 'scripts/controller/Invoke-MasterLoopState.ps1'
. (Join-Path $root 'scripts/controller/MasterLoop-Decision.ps1')
$tmp = Join-Path $env:TEMP ("masterloop-test-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$state = Join-Path $tmp 'WORKFLOW_STATE.json'
$pass = 0; $fail = 0
function Check([string]$Name, [bool]$Ok) { if ($Ok) { $script:pass++; Write-Output "PASS $Name" } else { $script:fail++; Write-Output "FAIL $Name" } }
function Run-Cli([array]$ArgsList) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $cli -StatePath $state @ArgsList 2>&1
    return @{ out=($out | Out-String); code=$LASTEXITCODE }
}

# Seed
$r = Run-Cli @('-Action','Seed')
Check 'seed succeeds' ($r.code -eq 0)
$r = Run-Cli @('-Action','Validate')
Check 'validate seeded (OPEN/BLOCKED_RECONCILIATION)' ($r.out -match 'VALID')
# Duplicate dispatch while non-terminal must fail closed
$ErrorActionPreference = 'Continue'
$r = Run-Cli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId','HND-dup-test-001')
$ErrorActionPreference = 'Stop'
Check 'duplicate dispatch blocked' ($r.code -ne 0 -and $r.out -match 'DUPLICATE_TRANSACTION')
# Close B7 (simulated terminal), then dispatch allowed
$r = Run-Cli @('-Action','Transition','-Status','REJECTED')
Check 'close to REJECTED' ($r.code -eq 0)
$r = Run-Cli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId','HND-cycle1-001','-Fingerprint','FP1','-Operation','test_op')
Check 'dispatch after terminal allowed' ($r.code -eq 0)
# Checkpoint (CLI resolves repo-relative paths under Workspace; use seeded record)
$r = Run-Cli @('-Action','Checkpoint','-CheckpointPath','project_coordination/sessions/2026-12-13_commandcode_op053_b7_reconciliation.md')
Check 'checkpoint recorded' ($r.code -eq 0)
$s = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
Check 'previous preserved after writes' (Test-Path -LiteralPath "$state.previous")
Check 'transitions hash-chained (>=3)' (@($s.transitions).Count -ge 3 -and $s.transitions[0].prev_state_sha256 -eq '')

# Decision branches
$base = @{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id='METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'; master_goal_status='OPEN' }
$d = [pscustomobject]($base + @{ decision='APPROVE'; action='CONTINUE'; next_instruction_to_antigravity='do next op' })
Check 'APPROVE -> CONTINUE_APPROVED' ((Resolve-MasterLoopDecision $d).branch -eq 'CONTINUE_APPROVED')
$d = [pscustomobject]($base + @{ decision='REJECT'; action='WAIT'; next_instruction_to_antigravity='fix then resubmit' })
Check 'REJECT -> PARK_REJECTED' ((Resolve-MasterLoopDecision $d).branch -eq 'PARK_REJECTED')
$d = [pscustomobject]($base + @{ decision='INSUFFICIENT_EVIDENCE'; action='DIAGNOSE'; next_instruction_to_antigravity='collect X' })
Check 'INSUFFICIENT -> COLLECT_EVIDENCE' ((Resolve-MasterLoopDecision $d).branch -eq 'COLLECT_EVIDENCE')
$d = [pscustomobject]($base + @{ decision='SOMETHING'; action='WAIT'; resume_condition='bridge free' })
Check 'WAIT -> SUSPEND_WAIT' ((Resolve-MasterLoopDecision $d).branch -eq 'SUSPEND_WAIT')
$d = [pscustomobject]($base + @{ decision='REJECT'; action='STOP' })
Check 'STOP without COMPLETE -> BLOCKED_INVALID' ((Resolve-MasterLoopDecision $d).branch -eq 'BLOCKED_INVALID')

# Final confirmation predicates
$f = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id='METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
    master_goal_status='COMPLETE'; decision='APPROVE'; action='STOP'; task_id='T1'; correlation_id='HND-final-001';
    fingerprint='FP'; reviewed_hashes=@{a='1'}; master_goal_acceptance_evidence=@('ev1') }
Check 'final COMPLETE+APPROVE+evidence passes' (Test-MasterLoopFinalConfirmation $f -ExpectedTaskId 'T1' -ExpectedCorrelationId 'HND-final-001' -ExpectedFingerprint 'FP')
$f2 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id='METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
    master_goal_status='COMPLETE'; decision='REJECT'; task_id='T1'; correlation_id='HND-final-001'; fingerprint='FP'; reviewed_hashes=@{a='1'}; evidence=@('ev1') }
Check 'COMPLETE+REJECT rejected' (-not (Test-MasterLoopFinalConfirmation $f2 -ExpectedTaskId 'T1' -ExpectedCorrelationId 'HND-final-001' -ExpectedFingerprint 'FP'))
$f3 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id='METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
    master_goal_status='COMPLETE'; decision='APPROVE'; task_id='T1'; correlation_id='HND-final-001'; fingerprint='FP'; reviewed_hashes=@{a='1'} }
Check 'COMPLETE without evidence rejected' (-not (Test-MasterLoopFinalConfirmation $f3 -ExpectedTaskId 'T1' -ExpectedCorrelationId 'HND-final-001' -ExpectedFingerprint 'FP'))
$f4 = [pscustomobject]@{ reviewer='ChatGPT-independent-review'; author='command-code'; goal_id='WRONG_GOAL'
    master_goal_status='COMPLETE'; decision='APPROVE'; task_id='T1'; correlation_id='HND-final-001'; fingerprint='FP'; reviewed_hashes=@{a='1'}; evidence=@('ev1') }
Check 'wrong goal rejected' (-not (Test-MasterLoopFinalConfirmation $f4 -ExpectedTaskId 'T1' -ExpectedCorrelationId 'HND-final-001' -ExpectedFingerprint 'FP'))

# Three-cycle simulation at the state level (OPEN throughout, then final)
$r = Run-Cli @('-Action','Transition','-Status','CLOSED')
Check 'cycle1 close' ($r.code -eq 0)
$r = Run-Cli @('-Action','Transition','-Status','DISPATCHED','-CorrelationId','HND-cycle2-001')
Check 'cycle2 dispatch' ($r.code -eq 0)
$r = Run-Cli @('-Action','Transition','-Status','RESPONSE_RECEIVED')
Check 'cycle2 response' ($r.code -eq 0)
$r = Run-Cli @('-Action','Transition','-Status','VALIDATED')
Check 'cycle2 validated' ($r.code -eq 0)
$s = Get-Content -LiteralPath $state -Raw | ConvertFrom-Json
Check 'still OPEN after subtask cycles' ($s.master_goal_status -eq 'OPEN')

Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
Write-Output "RESULT pass=$pass fail=$fail"
if ($fail -gt 0) { exit 1 }
