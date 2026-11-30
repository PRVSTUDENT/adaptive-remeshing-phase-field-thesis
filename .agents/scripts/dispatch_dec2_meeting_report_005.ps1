param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-DEC2-REPORT-005"
$commitSha = "fd2ade8a92025fb8f24b194c2934e5b2aa978857"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-DEC2-MEETING-REPORT-V2"
    goal_id = "METHOD_C_DEC2_MEETING_REPORT_V2"
    master_goal_status = "OPEN"
    report_commit_sha = $commitSha
    pushed_commit_sha = $commitSha
    report_pdf_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v2.pdf"
    report_pdf_sha256 = "D290472F8607A3611334BA266B2A62BE1EF44BB946553AED86954AB928A397D4"
    report_tex_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v2.tex"
    report_tex_sha256 = "8199C33888D5923DD37A1515011E097321B035979FBDC3E4B7D87783F3AB0202"
    meeting_details = @{
        date = "Wednesday 2 December 2026, 13:00 CET"
        attendees = "Prof. Dr.-Ing. Bjoern Kiefer, Dr.-Ing. Stephan Roth, Pruthviraja Reddy Vandavagali"
        research_freeze = "13 December 2026"
        thesis_submission = "13 January 2027"
    }
    research_contract = @{
        goal_id = "METHOD_C_DEC2_MEETING_REPORT_V2"
        method = "METHOD_C"
        operation = "meeting_report_revision_normal_vs_method_c"
        numerical_uncertainty = "Verification of meeting report revision 2 numerical consistency, (0,0) pre-peak loading curves, Normal vs Method C comparisons, and explainer theory diagrams across all 10 benchmarks."
        expected_numerical_result = "Revision 2 supervisor report (12 pages, PDF D290472F...) cleanly compiled, all RF curves starting at (0,0), zero literature curves plotted, Case 3 normal load drop corrected to 43.65%, terminal displacement reconciled to u2 = 0.3456 mm, crack tip growth depicted, and Fig 7 text layout overlap eliminated."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v2.pdf"
        causal_donor_hash = "D290472F8607A3611334BA266B2A62BE1EF44BB946553AED86954AB928A397D4"
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "Full 10-benchmark suite with pre-peak ramps, authentic Normal baselines, and video catalog verified in Git repository commit fd2ade8a9."
    }
    figures_manifest = @(
        @{
            figure = "Figure 1 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig01_method_c_loop_and_theory_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig01_method_c_loop_and_theory_v2.png"
            description = "Method C six-step cyclic architecture, narrow band sizing h_ref < l0/2, and nodal/Gauss history transfer"
        },
        @{
            figure = "Figure 2 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig02_case3_walkthrough_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig02_case3_walkthrough_v2.png"
            description = "Case 3 primary benchmark: F-u curve starting at (0,0) with pre-peak ramp, Normal baseline Job 1425066 locking at u2=0.058 mm (43.65% load drop), reconciled terminal u2=0.3456 mm, crack tip growth on panel (c), mesh scaling to 28,697 el, and Fix 3 jump at Cycle 49"
        },
        @{
            figure = "Figure 3 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig03_benchmarks_mode1_cases125_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig03_benchmarks_mode1_cases125_v2.png"
            description = "Mode-I benchmarks (Cases 1, 2, 5) comparing Normal Baselines against Method C from (0,0) with <=2.12% force continuity gates"
        },
        @{
            figure = "Figure 4 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig04_benchmarks_mode2_lpanel_novel_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig04_benchmarks_mode2_lpanel_novel_v2.png"
            description = "Mode-II shear, L-panel dynamic corridor, and Novel narrow-band benchmark from (0,0)"
        },
        @{
            figure = "Figure 5 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig05_complex_problems_123_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig05_complex_problems_123_v2.png"
            description = "Complex multi-defect problems 1, 2, 3 from (0,0) with Normal baselines declared pending on HPC"
        },
        @{
            figure = "Figure 6 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig06_computational_cost_summary_v2.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig06_computational_cost_summary_v2.png"
            description = "Computational cost analysis speedup chart and active HPC self-chaining pipeline status (Job 1425066 43.65% load drop stated)"
        },
        @{
            figure = "Figure 7 (v2)"
            path = "docs/meetings/2026-12-02/figures/fig07_theory_explainer_bilinear_transfer.png"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig07_theory_explainer_bilinear_transfer.png"
            description = "Theory explainer: bilinear 1-to-4 interpolation (0.90/0.80/0.70/0.60 corners), 3x3 16-node grid, 'One to four is NOT a rule' tag, Case 3 ratio 14 (~200 elements per coarse area) strip, and layout overlap resolved"
        }
    )
    video_suite = @(
        @{
            benchmark = "Case 1"
            file = "docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            bytes = 1215830
            sha256 = "1B27BFC1C650FD681419F1D7DA281D63B912904F56E4190BA7E2BE881436EAC7"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Case 2"
            file = "docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            bytes = 676392
            sha256 = "7637A11826DC20467814B51C18708D4D80D5FBA5F9FBEA2B917F507BEE80EC7B"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Case 3"
            file = "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            bytes = 8902155
            sha256 = "9F536EC487B608B441910764F37F41CC6A8D2742C2B84A04BB1F91E2DFAC1BEF"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Case 5"
            file = "docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            bytes = 772805
            sha256 = "CF0B94D5D33B772A4873E4264294F10151282349531D974D570FDF689A69A308"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Mode-II"
            file = "docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            bytes = 758380
            sha256 = "13B66FFDF78C8052C659AD73147BB25EA4AE452F71FEEDD1D99A4A496E547CA7"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "L-Panel"
            file = "docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            bytes = 1646618
            sha256 = "BDD592D06A16246B91886B84B84AA4B23123A2BAD5CF2C439576D53B12606BF0"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Novel Notch"
            file = "docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            bytes = 1351367
            sha256 = "4AF43DFDA0DA9160A69ABD3112391AA2C6640A3DE7F4B9F4D809BA11E07A629D"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Complex Problem 1"
            file = "docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            bytes = 891134
            sha256 = "A07E1757F66D4DBF7E998BD6467DCD668ABE203262E3A6B2A09D228D71E01582"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Complex Problem 2"
            file = "docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            bytes = 1127501
            sha256 = "B72D0AEE21DF42DD357A5E660881CFC248A9168FB49FD3847202B19CB2F59171"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Complex Problem 3"
            file = "docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            bytes = 1160344
            sha256 = "9384AEFE777064A5BFB3F885A0508F16341A7BF32C700F3B9FE2E6A553972DCB"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
        }
    )
    verification_statement = @{
        independently_verified = @(
            "Every Pandey & Kumar comparison curve removed from all plots; all 10 benchmarks strictly compare Normal Baseline against Method C Adaptive",
            "Every reaction-force curve begins strictly at (0,0) and incorporates authentic within-cycle pre-peak loading increments from Abaqus .dat solver output",
            "Theory section upgraded with high-resolution explainer diagrams: six-step loop, narrow band h_ref < l0/2 sizing, bilinear 1-to-4 interpolation with corner/midpoint/center averages, ratio 14 strip (~200 elements per coarse area), 3x3 16-node grid, and cKDTree transfer",
            "Case 3 peak force note retained as a brief text comparison (4.332 kN vs paper ~0.7 kN as a recognized modeling definition difference, standard PFM F1859 also giving 4.3333 kN), with zero literature curves plotted",
            "Normal Baseline in Case 3 (Job 1425066) plotted up to its premature locking point at u2=0.05816 mm (2.4410 kN, 43.65% load drop) caused by unadapted mesh distortion",
            "Case 3 terminal displacement reconciled to authentic u2 = 0.3456 mm (0.345606 mm), agreeing across Figure 2 panel (a) plot, panel (d) text, and Table 1 milestone records across all 54 cycles (0-53, s = 63.2282 mm, terminal RF2 = 0.001694 kN, 99.961% drop)",
            "Figure 2 panel (c) damage evolution augmented with secondary right axis showing crack tip spatial growth (x_tip from 10.5 mm to 65.0 mm); Figure 7 layout overlap completely eliminated with 0.07 vertical clearance",
            "Authoritative LaTeX source METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v2.tex (SHA 8199C338...) and compiled 12-page PDF METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v2.pdf (SHA D290472F...) committed and pushed to origin/main",
            "All 10 benchmark videos in docs/meetings/2026-12-02/videos/ verified and accessible via commit-pinned GitHub links",
            "Zero PBS submissions consumed (cumulative count 81/83 strictly preserved)",
            "Bitwise frozen UEL CE8D5EDC preserved"
        )
        not_independently_verified_or_pending = @(
            "Case 5 15.08x speedup is cross-platform, NOT a 1-CPU HPC benchmark",
            "Normal baselines for Novel problem and Complex Problems 1, 2, 3 are pending on the HPC cluster under autonomous goal METHOD_C_COST_ANALYSIS_EXTENDED_V1",
            "Unit test pass claims are REPORTED_ONLY"
        )
    }
}

$jsonText = $reviewPayload | ConvertTo-Json -Depth 10

$prompt = @"
[BRIDGE_HANDOFF_ID=$handoffId]
INDEPENDENT_STRUCTURED_REVIEW_V1
$jsonText
"@

if ($DryRun) {
    Write-Host "Running in DryRun mode..." -ForegroundColor Cyan
    Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $handoffId -DryRun
} else {
    Write-Host "Publishing bridge handoff $handoffId..." -ForegroundColor Green
    Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $handoffId
}
