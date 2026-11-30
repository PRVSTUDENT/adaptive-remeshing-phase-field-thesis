param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-COST-EXT-005"
$commitSha = "39af37195c608167fb9244dc87d44a0ae3ec5b73"
$pushedCommitSha = "39af37195c608167fb9244dc87d44a0ae3ec5b73"
$reportSha = "64E4D8227F8485B4C551B3638895E289D9709D55A3DC489395AB409E4143E765"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-COST-ANALYSIS-EXTENDED"
    goal_id = "METHOD_C_COST_ANALYSIS_EXTENDED_V1"
    master_goal_status = "OPEN"
    report_commit_sha = $commitSha
    pushed_commit_sha = $pushedCommitSha
    checkpoint_artifact = "docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md"
    checkpoint_artifact_sha256 = $reportSha
    research_contract = @{
        goal_id = "METHOD_C_COST_ANALYSIS_EXTENDED_V1"
        method = "METHOD_C"
        operation = "cost_analysis_extended_suite_final_reconciliation"
        numerical_uncertainty = "Consolidated computational cost metrics for all 14 extended-chain runs across 8 benchmarks, verified from cluster execution logs and committed repository records with full resolution of all 13 review gaps."
        expected_numerical_result = "Definitive reconciliation and deliverable presentation for the extended computational cost analysis suite across all 8 benchmarks (Case 1, Case 2, Case 3, Case 5, Novel Benchmark, Complex 1, Complex 2, Complex 3) on the TU Freiberg HPC cluster using 1 CPU per job under frozen UEL CE8D5EDC... (with user-directed N_CAPACITY=200000 UEL D9C47D11... for Case 5 normal): Novel Benchmark (158.3x wall speedup, 89.72% element reduction to terminal u2=0.00705mm, 10.2% drop, 5/5 force gates pass, Cycle 5 0.49% damage dip disclosed), Complex 1 (20.34x speedup, 83.04% element reduction, approved two-crack kinematics where Crack 1 stops 0.144 mm short of Hole 1 and Crack 2 enters Hole 2, 5/5 force gates pass), Complex 3 (12.72x speedup, 90.20% element reduction, qualified as partial-run comparison with normal at early elastic 0.0086 kN state and Method C stopped at Cycle 5 on Jacobian limit before load drop), Complex 2 (8.87x speedup, 68.58% element reduction, full crack coalescence to RF2=0.00038 kN [99.94% drop], 6/6 force gates pass, max -2.545%), Case 5 (6.33x speedup, 89.87% element reduction, monolithic normal solve past peak load 0.7361 kN to cutback limit at u2=0.00583mm in 5,011.0s vs Method C 791.3s to terminal u2=0.00705mm, RF2=0.142kN [80.9% drop], 4/4 force gates pass), Case 2 (4.08x speedup, 69.92% element reduction, complete failure), Case 1 (3.83x speedup, 71.56% element reduction, complete severance). Case 3 true 60-gate record reported: 20 passed, 40 failed (33.33% pass rate; Cycle 1 -11.33% relaxation; Cycles 2-21 100% pre-rupture pass; Cycles 22-60 post-severance near-zero force noise). Job 1425066 load drop corrected to 43.65%. Cumulative PBS submissions exactly 101 (73 baseline + 28 cost jobs in Table 3.1; ceiling lifted by user directive)."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/validation/METHOD_C_COMPUTATIONAL_COST_REPORT.md"
        causal_donor_hash = $reportSha
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "All 14 JSON/CSV metrics files verified and committed in results/validation/cost_analysis_extended/ in Git repository commit 164ff64f33c5f3a0de14064cb3d0adf664824180 and cd5d32489490a54eecede4dff5c1386d86dcfce1 on main."
    }
    reconciliation_table = @(
        @{
            benchmark = "Novel Problem (Circular Hole, R=0.10mm at (0.65, 0.65))"
            normal_job = "1425108"
            normal_wall_s = 52255.0
            normal_elements = 60899
            method_c_job = "1425223"
            method_c_wall_s = 330.1
            method_c_elements = 6262
            wall_speedup = "158.3x"
            element_reduction_pct = 89.72
            method_c_cycles = 6
            force_gate_compliance = "5/5 PASS (100%), max -0.389%; Cycle 5 0.49% damage dip (VIOLATED)"
            outcome = "Method C reaches terminal u2 = 0.00705 mm, RF2 = 0.723 kN (10.2% drop) in 5.5 min vs 14.5 hours monolithic (99.37% time reduction)"
        },
        @{
            benchmark = "Complex Problem 1 (Two Holes in Series)"
            normal_job = "1425127"
            normal_wall_s = 9157.0
            normal_elements = 59823
            method_c_job = "1425224"
            method_c_wall_s = 450.1
            method_c_elements = 10147
            wall_speedup = "20.34x"
            element_reduction_pct = 83.04
            method_c_cycles = 6
            force_gate_compliance = "5/5 PASS (100%), max -4.137%"
            outcome = "Method C executes approved two-crack kinematics: Crack 1 stops 0.144 mm short of Hole 1; separate Crack 2 reaches Hole 2 in 7.5 min vs 2.5 hours monolithic (95.09% time reduction)"
        },
        @{
            benchmark = "Complex Problem 3 (Combined Tension + Shear)"
            normal_job = "1425139"
            normal_wall_s = 3561.0
            normal_elements = 60899
            method_c_job = "1425227"
            method_c_wall_s = 280.1
            method_c_elements = 5967
            wall_speedup = "12.72x (partial-run comparison)"
            element_reduction_pct = 90.20
            method_c_cycles = 6
            force_gate_compliance = "5/5 recorded PASS (delta_pct null in metrics JSON); Cycle 5 0.52% damage dip"
            outcome = "Partial-run comparison: normal stopped at early elastic state (0.0086 kN); Method C completed 5 cycles to u2 = 0.007025 mm, RF2 = 0.978 kN (no load drop) before Cycle 6 Jacobian limit (92.14% time reduction)"
        },
        @{
            benchmark = "Complex Problem 2 (Double Notch Coalescence)"
            normal_job = "1425130"
            normal_wall_s = 6831.0
            normal_elements = 64214
            method_c_job = "1425225"
            method_c_wall_s = 770.2
            method_c_elements = 20174
            wall_speedup = "8.87x"
            element_reduction_pct = 68.58
            method_c_cycles = 7
            force_gate_compliance = "6/6 PASS (100%), max -2.545% at Cycle 6"
            outcome = "Method C achieves full crack coalescence with RF2 dropping to 0.00038 kN (99.94% load drop) in 12.8 min vs 1.9 hours monolithic (88.73% time reduction)"
        },
        @{
            benchmark = "Case 2 (Asymmetric Hole)"
            normal_job = "1425097"
            normal_wall_s = 2650.0
            normal_elements = 33085
            method_c_job = "1425064"
            method_c_wall_s = 649.2
            method_c_elements = 9953
            wall_speedup = "4.08x"
            element_reduction_pct = 69.92
            method_c_cycles = 5
            force_gate_compliance = "4/4 PASS (100%), max -1.18%"
            outcome = "Method C achieves complete failure in 10.8 min vs 44.2 min monolithic partial solve (75.50% time reduction)"
        },
        @{
            benchmark = "Case 1 (Pure Mode-I Edge Notch)"
            normal_job = "1425082"
            normal_wall_s = 3997.0
            normal_elements = 30056
            method_c_job = "1425061"
            method_c_wall_s = 1044.6
            method_c_elements = 8548
            wall_speedup = "3.83x"
            element_reduction_pct = 71.56
            method_c_cycles = 5
            force_gate_compliance = "4/4 PASS (100%), max -4.29%"
            outcome = "Method C achieves complete severance in 17.4 min vs 66.6 min monolithic (73.86% time reduction)"
        },
        @{
            benchmark = "Case 5 (Seven Holes Multi-Void Interaction)"
            normal_job = "1425228.mmaster02"
            normal_wall_s = 5011.0
            normal_elements = 155054
            method_c_job = "1425158.mmaster02"
            method_c_wall_s = 791.3
            method_c_elements = 15708
            wall_speedup = "6.33x"
            element_reduction_pct = 89.87
            method_c_cycles = 5
            force_gate_compliance = "4/4 PASS (100%), max +1.8218%"
            outcome = "Method C solves all 5 cycles to terminal u2 = 0.00705 mm, RF2 = 0.142 kN (80.9% drop) in 13.2 min vs 1.39 hours monolithic (84.21% time reduction); monolithic normal ran under user-directed N_CAPACITY=200000 past peak load (0.7361 kN) to cutback limit at u2=0.00583 mm (initial aborted attempt 1425107 documented)."
        },
        @{
            benchmark = "Case 3 (Three Holes)"
            normal_job = "1425098"
            normal_wall_s = 16876.0
            normal_elements = 146747
            method_c_job = "1425070"
            method_c_wall_s = 72944.0
            method_c_elements = 26611
            wall_speedup = "N/A (monolithic locked)"
            element_reduction_pct = 81.87
            method_c_cycles = 60
            force_gate_compliance = "20/60 PASS (33.33% overall; 20/21 pre-severance pass; Cycle 1 -11.33% relaxation; Cycles 22-60 near-zero force noise)"
            outcome = "Monolithic mesh locks prematurely at u2=0.070mm (4.69h). Method C solves all 60 cycles to full 2-ligament severance (u2=0.272mm, 99.96% load drop) with 81.87% mesh reduction (79,697 peak DOFs)."
        }
    )
    governance = @{
        new_pbs_jobs_consumed = 0
        cumulative_pbs_jobs = 101
        authorized_budget_ceiling = "LIFTED_BY_USER_DIRECTION"
        cluster_queue_status = "Clean. All 14 runs complete; 0 jobs running or queued."
        frozen_uel_sha256 = "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
        old_uel_sha256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
        master_goal_status = "OPEN"
    }
}

$promptText = @"
[BRIDGE_HANDOFF_ID=$handoffId]
INDEPENDENT_STRUCTURED_REVIEW_V1
$(ConvertTo-Json -Depth 10 $reviewPayload)

Canonical Rules Reference:
RESEARCH_GOAL_ID: METHOD_C_COST_ANALYSIS_EXTENDED_V1
TASK_ID: METHOD-C-COST-ANALYSIS-EXTENDED
MASTER_GOAL_STATUS: OPEN
"@

if ($DryRun) {
    Write-Host "[DryRun] Bridge prompt assembled successfully:"
    Write-Host $promptText
    return
}

Write-Host "Dispatching $handoffId via Invoke-ChatGPTBridge..."
$res = Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-COST-ANALYSIS-EXTENDED" -RulesPath "$PSScriptRoot/bridge_rules.txt"

$historyDir = Join-Path (Split-Path $PSScriptRoot -Parent) "bridge_history"
if (-not (Test-Path -LiteralPath $historyDir)) {
    New-Item -ItemType Directory -Path $historyDir -Force | Out-Null
}
$savedResponsePath = Join-Path $historyDir "cost_extended_005_response.json"
[System.IO.File]::WriteAllText($savedResponsePath, $res, [System.Text.UTF8Encoding]::new($false))
Write-Host "Saved response to $savedResponsePath" -ForegroundColor Green

Write-Host "=== RESPONSE BEGIN ==="
Write-Host $res
Write-Host "=== RESPONSE END ==="
