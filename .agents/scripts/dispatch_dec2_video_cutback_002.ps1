param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

. "$PSScriptRoot/Invoke-ChatGPTBridge.ps1"

$handoffId = "HND-METHOD-C-DEC2-VIDEO-CUTBACK-002"
$reportCommitSha = "95b96d211181b106be14986b75e9b037548882cb"
$videoCommitSha = "9be66692eebc2531b1bbefb33c2f7558fa285833"
$priorVideoCommitSha1 = "5402af65d139ff7dcc4c8280d30c3ec2ef8774d8"
$priorVideoCommitSha2 = "b0678336a771ca58ec99f20d48b5e3c2fff30c0c"

$reviewPayload = @{
    protocol = "INDEPENDENT_STRUCTURED_REVIEW_V1"
    correlation_id = $handoffId
    task_id = "METHOD-C-DEC2-VIDEO-CUTBACK-LABEL"
    goal_id = "METHOD_C_DEC2_MEETING_VIDEO_CUTBACK_LABEL_V1"
    master_goal_status = "OPEN"
    report_commit_sha = $reportCommitSha
    video_commit_sha = $videoCommitSha
    report_pdf_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v5.pdf"
    report_pdf_sha256 = "118FCBE2311E8A790D780144B0473110E5D6713B9431EE93147EF7F077B02603"
    report_tex_path = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v5.tex"
    report_tex_sha256 = "B5CA7F2FDB94249843860DD2E9D1C6528818FB4D4207F46E906BFE669C2723ED"
    meeting_details = @{
        date = "Wednesday 2 December 2026, 13:00 CET"
        attendees = "Prof. Dr.-Ing. Bjoern Kiefer, Dr.-Ing. Stephan Roth, Pruthviraja Reddy Vandavagali"
        research_freeze = "13 December 2026"
        thesis_submission = "13 January 2027"
    }
    research_contract = @{
        goal_id = "METHOD_C_DEC2_MEETING_VIDEO_CUTBACK_LABEL_V1"
        method = "METHOD_C"
        operation = "dec2_meeting_video_cutback_label_removal"
        numerical_uncertainty = "Verification that the re-rendered video has the label removed in all affected frames, that every damage/mesh frame is pixel-identical to the original, that all title-bar values are unchanged, and that all 10 report video links resolve."
        expected_numerical_result = "Case 3 video re-rendered with the 'CUTBACK TERMINATED - last converged state' text removed from the title bar in every frame where it appears (Cycles 8, 27, 34-56), all other title-bar values and all damage/mesh frames unchanged, duration still 117 s. Report updated to v5 with the new commit-pinned Case 3 video URL only; all numbers and figures unchanged from v4."
        indicator_type = "DAMAGE_INFORMED_SIZING"
        indicator_role = "METHOD_C_DRIVER"
        causal_evidence_status = "PLANNED"
        causal_donor_checkpoint = "docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v4.pdf"
        causal_donor_hash = "A06AA3E7E0387B2B0070BF9D71F8671843D929C07D4E17D88017C037B6841995"
        verification_status = "AUTHENTIC_VERIFIED"
        verification_provenance = "Case 3 video re-rendered without cutback text in 25 affected cycles and pushed at commit $videoCommitSha; Report v5 compiled (12 pages, 0 errors) and pushed at commit $reportCommitSha; all 10 video links verified resolving HTTP 200."
    }
    video_fixes = @(
        @{
            benchmark = "Case 3 (Three-Hole Specimen)"
            fix = "Removed 'CUTBACK TERMINATED • last converged state' text from the title bar in every frame where it appeared (Cycles 8, 27, and 34 through 56). Title bar now shows only normal cycle metrics (cycle index, RF2, u2, tip location, element count) with zero cutback warning text. Unaffected frames (Cycles 0-7, 9-26, 28-33) and 3s opening schematic unchanged. Pixel-diff verified: Cycle 3 diff = 0; Cycle 34 damage/mesh plot diff = 0, title diff = 0, status box diff = 12,991 pixels changed."
            file = "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            duration = "117 s"
            bytes = 8895966
            sha256 = "1182B9F6937FC2D657101F5F66EC882B7CBF18A0D77241E426648BF48B0E2BCE"
            commit_pinned_url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
        }
    )
    video_suite = @(
        @{
            benchmark = "Case 1"
            file = "docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            bytes = 1217403
            sha256 = "1FC85007CE8D318FBF5B47BA05B016C76774DC9A598A14DB31B3B83BC2CBB442"
            duration = "15 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha1/docs/meetings/2026-12-02/videos/video_case1_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 2"
            file = "docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            bytes = 676392
            sha256 = "7637A11826DC20467814B51C18708D4D80D5FBA5F9FBEA2B917F507BEE80EC7B"
            duration = "13 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_case2_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 3"
            file = "docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            bytes = 8895966
            sha256 = "1182B9F6937FC2D657101F5F66EC882B7CBF18A0D77241E426648BF48B0E2BCE"
            duration = "117 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$videoCommitSha/docs/meetings/2026-12-02/videos/video_case3_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Case 5"
            file = "docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            bytes = 769885
            sha256 = "9CA7FC8CCA12D857C69FE3D1DB29CE0AAB7806801D80C53C5B41F8A956C4ED3C"
            duration = "25 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha1/docs/meetings/2026-12-02/videos/video_case5_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Mode-II"
            file = "docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            bytes = 758380
            sha256 = "13B66FFDF78C8052C659AD73147BB25EA4AE452F71FEEDD1D99A4A496E547CA7"
            duration = "11 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_mode2_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "L-Panel"
            file = "docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            bytes = 1647290
            sha256 = "6C8269457FE56FED9700E260BA6A5611E2DFC4E8377D34D49BB065CEEB2914F2"
            duration = "25 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha1/docs/meetings/2026-12-02/videos/video_lpanel_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Novel Narrow-Band"
            file = "docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            bytes = 1351367
            sha256 = "4AF43DFDA0DA9160A69ABD3112391AA2C6640A3DE7F4B9F4D809BA11E07A629D"
            duration = "23 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_novel_narrow_band_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 1 (Two Holes)"
            file = "docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            bytes = 891134
            sha256 = "A07E1757F66D4DBF7E998BD6467DCD668ABE203262E3A6B2A09D228D71E01582"
            duration = "15 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_complex_two_hole_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 2 (Double Notch)"
            file = "docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            bytes = 1127501
            sha256 = "B72D0AEE21DF42DD357A5E660881CFC248A9168FB49FD3847202B19CB2F59171"
            duration = "17 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_complex_double_notch_geometry_bc_adaptive_remesh.mp4"
            http_status = "200 OK"
        },
        @{
            benchmark = "Complex 3 (Tension+Shear)"
            file = "docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
            bytes = 1160344
            sha256 = "9384AEFE777064A5BFB3F885A0508F16341A7BF32C700F3B9FE2E6A553972DCB"
            duration = "21 s"
            url = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$priorVideoCommitSha2/docs/meetings/2026-12-02/videos/video_complex_mixed_load_geometry_bc_adaptive_remesh.mp4"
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
    Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-DEC2-VIDEO-CUTBACK-LABEL" -DryRun
} else {
    Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $handoffId -TaskId "METHOD-C-DEC2-VIDEO-CUTBACK-LABEL"
}
