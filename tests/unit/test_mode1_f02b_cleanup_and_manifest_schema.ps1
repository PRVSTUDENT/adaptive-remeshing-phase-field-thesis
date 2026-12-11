# test_mode1_f02b_cleanup_and_manifest_schema.ps1
#
# Operation METHOD-C-CASE3-FINAL-EXECUTABLE-BINDING-CORRECTION-20261211-014 focused synthetic suite.
# Demonstrates the corrected F02B containment cleanup (native wait-result classification), the
# F01A immutable-manifest lifecycle, F01B manifest-authority workspace/interpreter binding, F01C
# staged-input binding, and F01D dependency closure, WITHOUT importing or executing the physical
# numerical model. No Abaqus, no PBS.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$helper = Join-Path $root 'scripts\validation\Invoke-BoundedAgyProcess.ps1'
$wrapper = Join-Path $root 'scripts\validation\Invoke-Mode1LocalStageAB.ps1'
. $helper
$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
function Assert([bool]$cond, [string]$msg) { if (-not $cond) { throw "ASSERT FAILED: $msg" } }

# ---- 1. F02B correction present (source-level: the Windows failure path) ----
$src = [System.IO.File]::ReadAllText($helper)
Assert ($src -match 'extern bool TerminateProcess\(IntPtr hProcess, uint uExitCode\)') 'TerminateProcess P/Invoke declared'
Assert ($src -match 'CONTAINMENT_ASSIGN_FAILED') 'assignment-failure branch present'
Assert ($src -match '\[SuspendedProc\]::TerminateProcess\(\$suspended\.ProcessHandle, 1\)') 'assignment-failure terminates owned handle'
Assert ($src -match 'WaitForSingleObject\(\$suspended\.ProcessHandle, 5000\)') 'assignment-failure performs bounded wait'
# F02B: native wait result is classified (WAIT_OBJECT_0 confirmed vs TIMEOUT/FAILED) and a distinct
# containment-cleanup failure with process identity is preserved when termination is not confirmed.
Assert ($src -match 'CONFIRMED') 'wait result classified (CONFIRMED)'
Assert ($src -match 'TIMEOUT') 'wait result classified (TIMEOUT)'
Assert ($src -match 'CLEANUP_') 'distinct containment-cleanup failure token'
Assert ($src -match 'CONTAINMENT_CLEANUP_INCOMPLETE') 'finally-block cleanup classification'
Assert ($src -match 'PID_') 'cleanup failure carries process identity'
Assert ($src -match '\$resumeResult -eq 4294967295 -or \$resumeResult -eq -1') 'ResumeThread failure detected (decimal sentinel)'
Assert ($src -match 'CONTAINMENT_RESUME_FAILED') 'resume-failure branch present'
$startedIdx = $src.IndexOf('$started = $true')
$assignIdx = $src.IndexOf('AssignProcessToJobObject($job, $suspended.ProcessHandle)')
Assert ($startedIdx -ge 0 -and $assignIdx -ge 0 -and $startedIdx -lt $assignIdx) 'started=true precedes assignment (cleanup covers unassigned child)'

# ---- 2. F01B: manifest is the workspace/interpreter authority ----
$wsrc = [System.IO.File]::ReadAllText($wrapper)
Assert ($wsrc -match 'RELEASE_MANIFEST_WORKSPACE_MISMATCH') 'F01B workspace mismatch rejection'
Assert ($wsrc -match 'RELEASE_MANIFEST_PYTHON_MISMATCH') 'F01B python mismatch rejection'
Assert ($wsrc -match '\$ws = \$manifestWorkspace') 'F01B manifest workspace as binding authority'
Assert ($wsrc -match '\$PythonPath = \$manifestPython') 'F01B manifest python as binding authority'

# ---- 3. Containment positive path still works after the correction ----
$r = Invoke-BoundedAgyProcess -FilePath $powershell -ArgumentList @('-NoProfile','-Command','Write-Output contained_ok') -TimeoutSeconds 10 -EnableContainment
Assert ($r.ExitCode -eq 0) 'contained exit 0 after correction'
Assert ($r.Stdout -match 'contained_ok') 'contained stdout captured after correction'

# ---- 4. Final immutable production manifest schema validation (no physical model import) ----
$manifestPath = Join-Path $root 'project_coordination\local_execution\method_c_case3_local_stageab_20261211_001.release-manifest.json'
Assert (Test-Path -LiteralPath $manifestPath) 'release manifest exists'
$m = Get-Content -Raw -LiteralPath $manifestPath | ConvertFrom-Json
$required = @('operation_id','attempt_id','source_commit','file_path','argument_list','workspace','working_directory','python_path','review_handoff_id','environment','timeout_seconds','immutable_bindings','witness_paths','output_directory','evidence_json_path','evidence_manifest_path','reservation_directory','authorization_expiry_utc','expected_scientific_status','runtime_source_hashes')
foreach ($k in $required) {
    $prop = $m.PSObject.Properties[$k]
    Assert ($null -ne $prop) ("manifest missing field: " + $k)
}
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
# F01A: review_handoff_id and authorization_expiry_utc are pre-reserved (non-empty) so the manifest is immutable.
Assert (-not [string]::IsNullOrWhiteSpace([string]$m.review_handoff_id)) 'F01A review_handoff_id pre-reserved'
Assert ([string]$m.review_handoff_id -eq 'HND-METHODC-CASE3-PHYSICAL-STAGEAB-FINAL-RELEASE-20261211-001') 'F01A reserved correlation identity'
Assert (-not [string]::IsNullOrWhiteSpace([string]$m.authorization_expiry_utc)) 'F01A authorization_expiry_utc pre-reserved'
# F01C: immutable_bindings point to the staged MODE1_INPUT_DIR files actually consumed by the diagnostic.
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
    Assert ([System.IO.Path]::IsPathRooted([string]$b.path)) ('binding path is absolute (staged): ' + $b.name)
    Assert ([string]$b.path -like '*inputs_stageab_20261211_013*') ('binding path points to staged MODE1_INPUT_DIR: ' + $b.name)
    Assert ([string]$b.sha256 -match '^[0-9A-F]{64}$') ('binding sha256 is 64 hex chars: ' + $b.name)
    if ($expected.ContainsKey([string]$b.name)) {
        Assert ([string]$b.sha256 -eq $expected[[string]$b.name]) ('binding sha256 pinned for ' + $b.name)
    }
}
# F01D: controlled dependency closure and environment are bound.
$env = @{}
foreach ($p in $m.environment.PSObject.Properties) { $env[$p.Name] = [string]$p.Value }
Assert ($env.ContainsKey('MODE1_INPUT_DIR')) 'environment binds MODE1_INPUT_DIR'
Assert ($env['MODE1_INPUT_DIR'] -eq 'D:\Master thesis\methodc-local-97f8c363f\inputs_stageab_20261211_013') 'environment MODE1_INPUT_DIR is the staged dir'
Assert ($env.ContainsKey('PYTHONPATH')) 'environment binds PYTHONPATH'
Assert ([string]$m.dependency_closure.numpy_version -eq '2.3.1') 'F01D numpy version recorded'
Assert ([string]$m.dependency_closure.scipy_version -eq '1.16.2') 'F01D scipy version recorded'
# Stage A/B-only enforcement: zero Stage C, zero Abaqus, zero PBS.
Assert ([int]$m.limits.maximum_stage_c_solves -eq 0) 'zero Stage C solves'
Assert ([int]$m.limits.maximum_abaqus_invocations -eq 0) 'zero Abaqus'
Assert ([int]$m.limits.maximum_pbs_submissions -eq 0) 'zero PBS'
Assert ([string]$m.status -eq 'FINAL_IMMUTABLE_PENDING_AUTHORIZATION') 'manifest status is final-immutable-pending-authorization'

Write-Output 'PASS: F02B cleanup classification + F01A immutable manifest + F01B manifest authority + F01C staged inputs + F01D dependency closure (containment positive path + 8 immutable bindings + Stage A/B-only limits)'
