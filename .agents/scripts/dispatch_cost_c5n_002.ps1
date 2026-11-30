param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-COST-C5N-002"
$commitSha = "cd5d324890d9f05a1e2f759cbbbe7213d8ee279a"
$pushedCommitSha = "9a5d1ccad3b26c71c4c92015ae32d4334b071a93"
$reportSha = "B2FA7C32DEAC2D7068A3B701A72264530C360D4D23521ED31D426023E3FFAB21"
$newUelSha = "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
$oldUelSha = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
$metricsJsonSha = "7C439862F634F4CC6894E870F0B658D3EC55D5A9D80ACDCB240FF231264EB854"
$metricsCsvSha = "DC23CF1C857296C613B9BA240FA59FDEF6022CA1E551B75408FA2E42946DEA76"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-COST-CASE5-N-CAPACITY"
    goal_id = "METHOD_C_COST_ANALYSIS_CASE5_N_CAPACITY_V1"
    master_goal_status = "OPEN"
    report_commit_sha = $commitSha
    pushed_commit_sha = $pushedCommitSha
    checkpoint_artifact = "docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md"
    checkpoint_artifact_sha256 = $reportSha
    job_id = "1425228.mmaster02"
    old_uel_sha256 = $oldUelSha
    new_uel_sha256 = $newUelSha
    metrics_json_sha256 = $metricsJsonSha
    metrics_csv_sha256 = $metricsCsvSha
    research_contract = @{
        goal_id = "METHOD_C_COST_ANALYSIS_CASE5_N_CAPACITY_V1"
        method = "METHOD_C"
        operation = "case5_normal_resubmission_raised_capacity"
        numerical_uncertainty = "Verification of Case 5 normal monolithic area-refined metrics with raised UEL capacity limit (Job 1425228: 155,054 elements, wall time 5,011.0s, 121 increments, peak RF2 0.7361 kN, terminal RF2 0.6010 kN before cutback floor), delivering a genuine 6.33x speedup and 89.87% element reduction against Method C (791.3s, 15,708 elements, 100% transfer gates pass)."
        expected_numerical_result = "Case 5 normal resubmission PK_COST_EXT_C5_N executed on 1 CPU under raised capacity PARAMETER(N_CAPACITY=200000) (UEL SHA D9C47D11..., 100% bitwise formulation preserved) to completion of 121 increments in 5,011.0s wall time (1.39 hours, 4,990.0s CPU time), reaching peak load 0.7361 kN and softening to 0.6010 kN (18.36% load drop) before cutback limit. Method C (791.3s wall time, 15,708 elements, terminal u2=0.00705mm, 80.9% load drop, 100% transfer gate compliance) delivers a genuine 6.33x wall-clock speedup (84.21% wall time reduction) and an 89.87% element reduction. Report docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md [B2FA7C32...] and metrics committed at cd5d32489 on main. Exactly 1 new PBS job consumed (Job 1425228), bringing cumulative submissions to 101."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md"
        causal_donor_hash = $reportSha
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "Job 1425228 PBS output and metrics JSON/CSV committed in results/validation/cost_analysis_extended/ at cd5d32489 on main."
    }
    case5_speedup_reconciliation = @{
        benchmark = "Case 5 (Seven Holes Multi-Void Interaction)"
        monolithic_job = "1425228.mmaster02"
        monolithic_elements = 155054
        monolithic_dofs = 417752
        monolithic_wall_s = 5011.0
        monolithic_cpu_s = 4990.0
        monolithic_increments = 121
        monolithic_iterations = 635
        monolithic_peak_rf2_kn = 0.736124
        monolithic_terminal_disp_mm = 0.005829
        monolithic_terminal_rf2_kn = 0.600987
        monolithic_load_drop_pct = 18.36
        monolithic_outcome = "Solved 121 incs past peak load (0.7361 kN) into softening (0.6010 kN); terminated at minimum time increment limit"
        method_c_job = "1425158.mmaster02"
        method_c_elements = 15708
        method_c_dofs = 47124
        method_c_wall_s = 791.3
        method_c_cpu_s = 741.0
        method_c_increments = 214
        method_c_cycles = 5
        method_c_peak_rf2_kn = 0.7458
        method_c_terminal_disp_mm = 0.007047
        method_c_terminal_rf2_kn = 0.1423
        method_c_load_drop_pct = 80.9
        method_c_force_gates = "4/4 PASS (100%), max +1.8218%"
        method_c_damage_monotonicity = "PASS (monotonically non-decreasing)"
        method_c_outcome = "Method C solved all 5 adaptive cycles to terminal u2 = 0.00705 mm, RF2 = 0.142 kN (80.9% load drop) with 100% gate pass"
        wall_speedup = "6.33x"
        wall_time_reduction_pct = 84.21
        element_reduction_pct = 89.87
        uel_capacity_raised = "PARAMETER(N_CAPACITY=200000) in lines 65, 171, 845; mathematical formulation 100% bitwise preserved"
    }
    governance = @{
        new_pbs_jobs_consumed = 1
        cumulative_pbs_jobs = 101
        authorized_budget_ceiling = "LIFTED_BY_USER_DIRECTION"
        cluster_queue_status = "Clean. Job 1425228 finished; 0 jobs running or queued."
        old_uel_sha256 = $oldUelSha
        new_uel_sha256 = $newUelSha
        master_goal_status = "OPEN"
    }
}

$promptText = @"
[BRIDGE_HANDOFF_ID=$handoffId]
INDEPENDENT_STRUCTURED_REVIEW_V1
$(ConvertTo-Json -Depth 10 $reviewPayload)

Canonical Rules Reference:
RESEARCH_GOAL_ID: METHOD_C_COST_ANALYSIS_CASE5_N_CAPACITY_V1
TASK_ID: METHOD-C-COST-CASE5-N-CAPACITY
MASTER_GOAL_STATUS: OPEN
"@

if ($DryRun) {
    Write-Host "[DryRun] Bridge prompt assembled successfully:"
    Write-Host $promptText
    return
}

Write-Host "Dispatching $handoffId via Invoke-ChatGPTBridge..."
$res = Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-COST-CASE5-N-CAPACITY" -RulesPath "$PSScriptRoot/bridge_rules.txt"

$historyDir = Join-Path (Split-Path $PSScriptRoot -Parent) "bridge_history"
if (-not (Test-Path -LiteralPath $historyDir)) {
    New-Item -ItemType Directory -Path $historyDir -Force | Out-Null
}
$savedResponsePath = Join-Path $historyDir "cost_c5n_002_response.json"
[System.IO.File]::WriteAllText($savedResponsePath, $res, [System.Text.UTF8Encoding]::new($false))
Write-Host "Saved response to $savedResponsePath" -ForegroundColor Green

Write-Host "=== RESPONSE BEGIN ==="
Write-Host $res
Write-Host "=== RESPONSE END ==="
