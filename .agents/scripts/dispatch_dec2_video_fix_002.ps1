param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-DEC2-VIDEO-FIX-002"
$reportCommitSha = "12e73e1145707bb14d23bb755619fbd6430d6ef1"
$videoCommitSha = "5402af65d139ff7dcc4c8280d30c3ec2ef8774d8"
$priorVideoCommitSha = "b0678336a771ca58ec99f20d48b5e3c2fff30c0c"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-DEC2-VIDEO-FIX"
    goal_id = "METHOD_C_DEC2_MEETING_VIDEO_FIX_V1"
    master_goal_status = "OPEN"
    report_commit_sha = $reportCommitSha
    video_commit_sha = $videoCommitSha
    report_pdf_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v4.pdf"
    report_pdf_sha256 = "A06AA3E7E0387B2B0070BF9D71F8671843D929C07D4E17D88017C037B6841995"
    report_tex_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v4.tex"
    report_tex_sha256 = "805F352CC9F4171478907C91635F0596C3A3F91B0CA888F26B661E6D7C2B5B68"
    meeting_details = @{
        date = "Wednesday 2 December 2026, 13:00 CET"
        attendees = "Prof. Dr.-Ing. Bjoern Kiefer, Dr.-Ing. Stephan Roth, Pruthviraja Reddy Vandavagali"
        research_freeze = "13 December 2026"
        thesis_submission = "13 January 2027"
    }
    research_contract = @{
        goal_id = "METHOD_C_DEC2_MEETING_VIDEO_FIX_V1"
        method = "METHOD_C"
        operation = "dec2_meeting_video_schematic_fixes"
        numerical_uncertainty = "Verification that each corrected schematic matches the committed config/paper values, that no damage/mesh frame and no number changes, and that all 10 report video links resolve."
        expected_numerical_result = "Three first-frame schematics corrected and re-rendered with all simulation frames and all numbers unchanged: Case 5 video without the wrongly-drawn notch; L-Panel video with l0 = 3.125 mm and h_ref = 1.50 mm; Case 1 video with the two bottom labels separated. The other 7 videos unchanged. Report updated to v4 with new commit-pinned URLs for the 3 fixed videos only."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v3.pdf"
        causal_donor_hash = "DBECF6CE9AC53F87E9D3CAD5EEC2B3FB8868BEEF665D599061152B1BE5C54CAF"
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "Corrected first-frame schematics verified against Pandey & Kumar (2025) paper text and configs; 3 re-rendered videos committed at $videoCommitSha; Report v4 committed at $reportCommitSha."
    }
    video_fixes = @(
        @{
            benchmark = "Case 5 (Seven Voids)"
            fix = "Removed wrongly-drawn initial notch and label (Notch a_0 = 0.5 mm at y = 0.5 mm). Paper Sec 4.6 (Table 6) and config f1728_case5_seven_hole.json confirm natural crack initiation with zero initial notch. Preserved all 7 voids, EDGE_PULL, bottom restraint, and material box."
            file = "docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            duration = "25 s"
            bytes = 769885
            sha256 = "9CA7FC8CCA12D857C69FE3D1DB29CE0AAB7806801D80C53C5B41F8A956C4ED3C"
            commit_pinned_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "L-Panel (Dynamic Corridor)"
            fix = "Corrected material box to l_0 = 3.125 mm, h_ref = 1.50 mm (< l_0/2 = 1.5625 mm), E = 25.84 GPa (25,840 N/mm2). Preserved nu = 0.18, G_c = 0.000095 kN/mm, re-entrant corner (250, 250) mm, point loading u_y at (470, 250) mm, and clamped base."
            file = "docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            duration = "25 s"
            bytes = 1647290
            sha256 = "6C8269457FE56FED9700E260BA6A5611E2DFC4E8377D34D49BB065CEEB2914F2"
            commit_pinned_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
        },
        @{
            benchmark = "Case 1 (Mode-I Tension)"
            fix = "Cleanly separated bottom annotations onto two distinct positions: Midpoint pinned at (0.16, -0.08) pointing to center pin; Bottom edge restrained at (0.80, -0.08) pointing to roller. Zero text overlap or leader line collision."
            file = "docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            duration = "15 s"
            bytes = 1217403
            sha256 = "1FC85007CE8D318FBF5B47BA05B016C76774DC9A598A14DB31B3B83BC2CBB442"
            commit_pinned_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
        }
    )
    video_suite = @(
        @{
            benchmark = "Case 1"
            file = "docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            bytes = 1217403
            sha256 = "1FC85007CE8D318FBF5B47BA05B016C76774DC9A598A14DB31B3B83BC2CBB442"
            duration = "15 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 2"
            file = "docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            bytes = 676392
            sha256 = "7637A11826DC20467814B51C18708D4D80D5FBA5F9FBEA2B917F507BEE80EC7B"
            duration = "13 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 3"
            file = "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            bytes = 8902155
            sha256 = "9F536EC487B608B441910764F37F41CC6A8D2742C2B84A04BB1F91E2DFAC1BEF"
            duration = "117 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 5"
            file = "docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            bytes = 769885
            sha256 = "9CA7FC8CCA12D857C69FE3D1DB29CE0AAB7806801D80C53C5B41F8A956C4ED3C"
            duration = "25 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Mode-II"
            file = "docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            bytes = 758380
            sha256 = "13B66FFDF78C8052C659AD73147BB25EA4AE452F71FEEDD1D99A4A496E547CA7"
            duration = "11 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "L-Panel"
            file = "docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            bytes = 1647290
            sha256 = "6C8269457FE56FED9700E260BA6A5611E2DFC4E8377D34D49BB065CEEB2914F2"
            duration = "25 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Novel Narrow-Band"
            file = "docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            bytes = 1351367
            sha256 = "4AF43DFDA0DA9160A69ABD3112391AA2C6640A3DE7F4B9F4D809BA11E07A629D"
            duration = "23 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 1 (Two Holes)"
            file = "docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            bytes = 891134
            sha256 = "A07E1757F66D4DBF7E998BD6467DCD668ABE203262E3A6B2A09D228D71E01582"
            duration = "15 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 2 (Double Notch)"
            file = "docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            bytes = 1127501
            sha256 = "B72D0AEE21DF42DD357A5E660881CFC248A9168FB49FD3847202B19CB2F59171"
            duration = "17 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 3 (Tension+Shear)"
            file = "docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            bytes = 1160344
            sha256 = "9384AEFE777064A5BFB3F885A0508F16341A7BF32C700F3B9FE2E6A553972DCB"
            duration = "21 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha/docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        }
    )
    governance = @{
        new_pbs_jobs_submitted = 0
        cumulative_pbs_jobs = 83
        authorized_budget_ceiling = 95
        cluster_queue_status = "Extended cost chain running autonomously in background; Job 1425139 queued, followed by 5 Method C runs; untouched."
        frozen_uel_sha256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
        master_goal_status = "OPEN"
    }
}

$promptJson = $reviewPayload | ConvertTo-Json -Depth 10

$promptText = @"
[BRIDGE_HANDOFF_ID=$handoffId]
INDEPENDENT_STRUCTURED_REVIEW_V1

$promptJson
"@

if ($DryRun) {
    Write-Host "[DryRun] Assembled Prompt:"
    Write-Host $promptText
    Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-DEC2-VIDEO-FIX" -DryRun
} else {
    Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-DEC2-VIDEO-FIX"
}
