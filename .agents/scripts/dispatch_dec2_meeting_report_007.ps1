param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-DEC2-REPORT-007"
$commitSha = "7f793565571d130547cc782616da1a4a51c3e02d"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-DEC2-MEETING-REPORT-V3"
    goal_id = "METHOD_C_DEC2_MEETING_REPORT_V3"
    master_goal_status = "OPEN"
    report_commit_sha = $commitSha
    pushed_commit_sha = $commitSha
    report_pdf_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v3.pdf"
    report_pdf_sha256 = "DBECF6CE9AC53F87E9D3CAD5EEC2B3FB8868BEEF665D599061152B1BE5C54CAF"
    report_tex_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v3.tex"
    report_tex_sha256 = "7003F4451A32BCF3113310324D554C0FC1C4A2171AA0659D35AF851A97AD8955"
    meeting_details = @{
        date = "Wednesday 2 December 2026, 13:00 CET"
        attendees = "Prof. Dr.-Ing. Bjoern Kiefer, Dr.-Ing. Stephan Roth, Pruthviraja Reddy Vandavagali"
        research_freeze = "13 December 2026"
        thesis_submission = "13 January 2027"
    }
    research_contract = @{
        goal_id = "METHOD_C_DEC2_MEETING_REPORT_V3"
        method = "METHOD_C"
        operation = "meeting_report_revision_normal_vs_method_c"
        numerical_uncertainty = "Verification of meeting report revision 3 figure legibility, complete absence of text over curves, unclipped labels, and visible full commit-pinned video deliverable URLs in printed text."
        expected_numerical_result = "Revision 3 supervisor report (12 pages, PDF DBECF6CE...) cleanly compiled with zero errors, zero undefined references, all metadata summary boxes moved below axes in GridSpec layout, all labels fully visible and unclipped, Table 3 displaying full video filenames, 64-char SHA-256 hashes, and verified commit-pinned GitHub URLs (HTTP 200)."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v3.pdf"
        causal_donor_hash = "DBECF6CE9AC53F87E9D3CAD5EEC2B3FB8868BEEF665D599061152B1BE5C54CAF"
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "Full 10-benchmark suite with pre-peak ramps, unobscured curves, and visible video URLs in Git repository commit 7f7935655."
    }
    figures_manifest = @(
        @{
            figure = "Figure 1 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig01_method_c_loop_and_theory_v3.png"
            sha256 = "A2B7C7C4736EED294AD9404B2B179FF42EF38F1A24068C9485A282436FD91FF4"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig01_method_c_loop_and_theory_v3.png"
            description = "Method C cyclic architecture with unclipped Step 3 text, widened return loop with Next Cycle badge at x=9.65, expanded narrow-band panel headroom with unclipped Coarse Background badge, and badged crack tip and narrow band"
        },
        @{
            figure = "Figure 2 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig02_case3_walkthrough_v3.png"
            sha256 = "4D8E966F0635E8B873EAA45A88A98324F5E83D113AF0E59C4FD927F1E03CF74D"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig02_case3_walkthrough_v3.png"
            description = "Case 3 primary benchmark: F-u curve starting at (0,0), legend moved to empty sky (bbox (0.58, 0.98)), 99.96% load drop badge above second hump with clean pointer, unobscured crack tip growth and mesh scaling"
        },
        @{
            figure = "Figure 3 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig03_benchmarks_mode1_cases125_v3.png"
            sha256 = "F2245635EA34301EF430074FBBFA8BDEE0F50A8FCCCD1543E7526B438157F6EF"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig03_benchmarks_mode1_cases125_v3.png"
            description = "Mode-I benchmarks (Cases 1, 2, 5) comparing Normal Baselines against Method C from (0,0); summary boxes relocated to lower banner cards below axes via GridSpec, 100% curve visibility"
        },
        @{
            figure = "Figure 4 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig04_benchmarks_mode2_lpanel_novel_v3.png"
            sha256 = "C2E1ACD4EC628CBA44DF1C734187D032950BC97080C0AC21E3916BB1B801EE2B"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig04_benchmarks_mode2_lpanel_novel_v3.png"
            description = "Mode-II shear, L-panel dynamic corridor, and Novel narrow-band benchmark from (0,0); summary boxes relocated to lower banner cards below axes via GridSpec, 100% curve visibility"
        },
        @{
            figure = "Figure 5 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig05_complex_problems_123_v3.png"
            sha256 = "1E1B5842FFB0E411EB3ED9FD0315714C3108D25DDA973C246F34E2CCC6BCAC7D"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig05_complex_problems_123_v3.png"
            description = "Complex multi-defect problems 1, 2, 3 from (0,0); summary boxes relocated to lower banner cards below axes via GridSpec, 100% curve visibility"
        },
        @{
            figure = "Figure 6 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig06_computational_cost_summary_v3.png"
            sha256 = "0762E09AA329258FF6EB4E82F6C48A0646D247DA70FC52D411007A6D7C7E10BB"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig06_computational_cost_summary_v3.png"
            description = "Computational cost analysis speedup chart and active HPC self-chaining pipeline status"
        },
        @{
            figure = "Figure 7 (v3)"
            path = "docs/meetings/2026-12-02/figures/fig07_theory_explainer_bilinear_transfer_v3.png"
            sha256 = "630E57FD9984F955779A5C32373BC43BE38978C08C5424AA46C7A21420551808"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$commitSha/docs/meetings/2026-12-02/figures/fig07_theory_explainer_bilinear_transfer_v3.png"
            description = "Theory explainer: bilinear transfer with element averages and center-node notes on two distinct vertical levels (y=0.420 and y=0.380) with zero text overlap"
        }
    )
    video_suite = @(
        @{
            benchmark = "Case 1"
            file = "docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            bytes = 1215830
            sha256 = "1B27BFC1C650FD681419F1D7DA281D63B912904F56E4190BA7E2BE881436EAC7"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Case 2"
            file = "docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            bytes = 676392
            sha256 = "7637A11826DC20467814B51C18708D4D80D5FBA5F9FBEA2B917F507BEE80EC7B"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Case 3"
            file = "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            bytes = 8902155
            sha256 = "9F536EC487B608B441910764F37F41CC6A8D2742C2B84A04BB1F91E2DFAC1BEF"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Case 5"
            file = "docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            bytes = 772805
            sha256 = "CF0B94D5D33B772A4873E4264294F10151282349531D974D570FDF689A69A308"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Mode-II"
            file = "docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            bytes = 758380
            sha256 = "13B66FFDF78C8052C659AD73147BB25EA4AE452F71FEEDD1D99A4A496E547CA7"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "L-Panel"
            file = "docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            bytes = 1646618
            sha256 = "BDD592D06A16246B91886B84B84AA4B23123A2BAD5CF2C439576D53B12606BF0"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Novel Notch"
            file = "docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            bytes = 1351367
            sha256 = "4AF43DFDA0DA9160A69ABD3112391AA2C6640A3DE7F4B9F4D809BA11E07A629D"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Complex Problem 1"
            file = "docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            bytes = 891134
            sha256 = "A07E1757F66D4DBF7E998BD6467DCD668ABE203262E3A6B2A09D228D71E01582"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Complex Problem 2"
            file = "docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            bytes = 1127501
            sha256 = "B72D0AEE21DF42DD357A5E660881CFC248A9168FB49FD3847202B19CB2F59171"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        },
        @{
            benchmark = "Complex Problem 3"
            file = "docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            bytes = 1160344
            sha256 = "9384AEFE777064A5BFB3F885A0508F16341A7BF32C700F3B9FE2E6A553972DCB"
            github_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/b0678336a771ca58ec99f20d48b5e3c2fff30c0c/docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            http_status = 200
        }
    )
    verification_statement = @{
        independently_verified = @(
            "GAP-DEC2V3-01 Resolved: All 7 publication-quality figures regenerated via scripts/generate_meeting_report_figures_v3.py with zero text overlapping any data curve",
            "Figures 3, 4, 5 implement dedicated multi-row GridSpec layout with metadata summary boxes moved entirely below plot axes into styled lower banner cards",
            "Figure 1 flowchart and narrow-band panels: Step 3 text wrapped preventing boundary clipping, return loop widened with Next Cycle badge at x=9.65, Coarse Background badge placed with unclipped headroom, crack tip and narrow band equipped with solid badges",
            "Figure 2 Case 3 walkthrough: panel (a) legend relocated to empty sky (bbox_to_anchor=(0.58, 0.98)), 99.96% load drop badge positioned at (0.25, 2.0) above second hump with clean leader line",
            "Figure 7 bilinear transfer explainer: element average notes and center-node notes placed on two distinct vertical levels (y=0.420 and y=0.380) with zero overlap",
            "GAP-DEC2V3-02 Resolved: Table 3 in LaTeX report redesigned to print full un-truncated video filenames, full 64-character SHA-256 checksums, and full commit-pinned GitHub URLs (b0678336a771ca58ec99f20d48b5e3c2fff30c0c) as visible breakable text",
            "All 10 commit-pinned GitHub video URLs verified returning HTTP 200 from GitHub",
            "Compiled authoritative 12-page PDF METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v3.pdf (SHA DBECF6CE9AC53F87E9D3CAD5EEC2B3FB8868BEEF665D599061152B1BE5C54CAF) with zero errors, zero undefined references, exactly 12 pages (zero orphan pages)",
            "Git commit 7f793565571d130547cc782616da1a4a51c3e02d pushed live on origin/main",
            "Zero new PBS submissions consumed (cumulative count strictly preserved at 83 of authorized 95 ceiling)",
            "Standing HPC cost-analysis pipeline (Job 1425070 running on mnode098, Job 1425082 queued seed) strictly untouched",
            "Bitwise frozen UEL CE8D5EDC maintained identical"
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
