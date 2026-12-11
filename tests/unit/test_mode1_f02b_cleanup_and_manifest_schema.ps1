# test_mode1_f02b_cleanup_and_manifest_schema.ps1
#
# Operation METHOD-C-CASE3-EXACT-PHYSICAL-RELEASE-BINDING-20261211-013 focused synthetic suite.
# Demonstrates the F02B_CLEANUP correction (unassigned-suspended-child termination + bounded wait,
# verified ResumeThread) and validates the complete physical Stage A/B production manifest schema
# WITHOUT importing or executing the physical numerical model. No Abaqus, no PBS.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$helper = Join-Path $root 'scripts\validation\Invoke-BoundedAgyProcess.ps1'
. $helper
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
function Assert([bool]$cond, [string]$msg) { if (-not $cond) { throw "ASSERT FAILED: $msg" } }

# ---- 1. F02B_CLEANUP correction present (source-level: the Windows failure path) ----
$src = [System.IO.File]::ReadAllText($helper)
# TerminateProcess P/Invoke declared on the native helper type.
Assert ($src -match 'extern bool TerminateProcess\(IntPtr hProcess, uint uExitCode\)') 'TerminateProcess P/Invoke declared'
# Assignment failure terminates the owned native handle and waits (bounded) before throwing.
Assert ($src -match 'CONTAINMENT_ASSIGN_FAILED') 'assignment-failure branch present'
Assert ($src -match '\[SuspendedProc\]::TerminateProcess\(\$suspended\.ProcessHandle, 1\)') 'assignment-failure terminates owned handle'
Assert ($src -match 'WaitForSingleObject\(\$suspended\.ProcessHandle, 5000\)') 'assignment-failure performs bounded wait'
# ResumeThread result is checked and failure throws (never authenticates a successful launch).
Assert ($src -match '\$resumeResult -eq 4294967295 -or \$resumeResult -eq -1') 'ResumeThread failure is detected (decimal sentinel)'
Assert ($src -match 'CONTAINMENT_RESUME_FAILED') 'resume-failure branch present'
# started is set true before assignment so the finally-block cleanup covers a created-but-unassigned child.
$startedIdx = $src.IndexOf('$started = $true')
$assignIdx = $src.IndexOf('AssignProcessToJobObject($job, $suspended.ProcessHandle)')
Assert ($startedIdx -ge 0 -and $assignIdx -ge 0 -and $startedIdx -lt $assignIdx) 'started=true precedes assignment (cleanup covers unassigned child)'

# ---- 2. Containment positive path still works after the correction ----
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','Write-Output contained_ok') -TimeoutSeconds 10 -EnableContainment
Assert ($r.ExitCode -eq 0) 'contained exit 0 after correction'
Assert ($r.Stdout -match 'contained_ok') 'contained stdout captured after correction'

# ---- 3. Complete production manifest schema validation (no physical model import) ----
$manifestPath = Join-Path $root 'project_coordination\local_execution\method_c_case3_local_stageab_20261211_001.release-manifest.json'
Assert (Test-Path -LiteralPath $manifestPath) 'release manifest exists'
$m = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
$required = @('operation_id','attempt_id','source_commit','file_path','argument_list','workspace','working_directory','python_path','review_handoff_id','environment','timeout_seconds','immutable_bindings','witness_paths','output_directory','evidence_json_path','evidence_manifest_path','reservation_directory','authorization_expiry_utc','expected_scientific_status','runtime_source_hashes')
foreach ($k in $required) {
    $prop = $m.PSObject.Properties[$k]
    Assert ($null -ne $prop) ("manifest missing field: " + $k)
}
# Interpreter / workspace identity are independently authenticated (real verified local paths), never invented.
Assert ([string]$m.file_path -eq 'C:\Users\pruth\AppData\Local\Programs\Python\Python313\python.exe') 'file_path is the verified interpreter'
Assert ([string]$m.python_path -eq 'C:\Users\pruth\AppData\Local\Programs\Python\Python313\python.exe') 'python_path is the verified interpreter'
Assert ([string]$m.workspace -eq 'D:\Master thesis\methodc-local-97f8c363f') 'workspace is the isolated checkout'
Assert ([string]$m.working_directory -eq 'D:\Master thesis\methodc-local-97f8c363f') 'working_directory is the isolated checkout'
Assert ([string]$m.source_commit -eq '97f8c363f0bed43d945a3bc27007fbf1c42eaa3c') 'source_commit pinned'
Assert ([int]$m.timeout_seconds -eq 600) 'timeout_seconds is 600'
Assert ([string]$m.expected_scientific_status -eq 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW') 'expected scientific status'
Assert ([string]$m.evidence_json_path -eq 'increment16_1427568_consistent_coupled_newton_r3.json') 'evidence_json_path matches diagnostic output'
Assert ([string]$m.evidence_manifest_path -eq 'increment16_1427568_consistent_coupled_newton_r3_manifest.json') 'evidence_manifest_path matches diagnostic output'
Assert (@($m.argument_list).Count -eq 1 -and [string]$m.argument_list[0] -eq 'scripts/validation/diagnose_1427568_consistent_coupled_newton.py') 'argument_list is the Stage A/B diagnostic module'
# Eight immutable bindings with the exact pinned SHA-256 identities.
$bindings = @($m.immutable_bindings)
Assert ($bindings.Count -eq 8) ('immutable_bindings count is 8 (got ' + $bindings.Count + ')')
$expected = @{
    'donor_state' = '23BF5B62656EC4CE794F3688585594EDFD61643FC930E6C5147CB7397AB3D3D0'
    'input_deck'  = '49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC'
    'uel'         = '244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696'
    'matching_review_response_archive' = 'A7BE0CE424F991E16D65CC6A5766CC9B9629A4BC5210E8A3D92192D24F870E7C'
}
foreach ($b in $bindings) {
    Assert (-not [string]::IsNullOrWhiteSpace([string]$b.name)) 'binding has a name'
    Assert (-not [string]::IsNullOrWhiteSpace([string]$b.path)) 'binding has a path'
    Assert ([string]$b.sha256 -match '^[0-9A-F]{64}$') ('binding sha256 is 64 hex chars: ' + $b.name)
    if ($expected.ContainsKey([string]$b.name)) {
        Assert ([string]$b.sha256 -eq $expected[[string]$b.name]) ('binding sha256 pinned for ' + $b.name)
    }
}
# Stage A/B-only enforcement: zero Stage C, zero Abaqus, zero PBS.
Assert ([int]$m.limits.maximum_stage_c_solves -eq 0) 'zero Stage C solves'
Assert ([int]$m.limits.maximum_abaqus_invocations -eq 0) 'zero Abaqus'
Assert ([int]$m.limits.maximum_pbs_submissions -eq 0) 'zero PBS'
Assert ([string]$m.status -eq 'COMPLETE_PENDING_AUTHORIZATION') 'manifest status is complete-pending-authorization'

Write-Output 'PASS: F02B_CLEANUP correction + complete production manifest schema (containment positive path + 8 immutable bindings + Stage A/B-only limits)'
