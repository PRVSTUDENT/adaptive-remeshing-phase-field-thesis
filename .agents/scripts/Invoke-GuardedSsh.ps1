<#
.SYNOPSIS
    Guarded, non-interactive SSH execution wrapper with stdin isolation,
    safety validation, and bounded per-command timeout.
#>
[CmdletBinding(DefaultParameterSetName = 'Command')]
param(
    [Parameter(Mandatory = $true, ParameterSetName = 'Command')]
    [ValidateNotNullOrEmpty()]
    [string]$RemoteCommand,

    [Parameter(Mandatory = $true, ParameterSetName = 'Upload')]
    [string]$UploadFile,
    [Parameter(Mandatory = $true, ParameterSetName = 'Upload')]
    [string]$RemotePath,

    [string]$HostAlias = 'tu_freiberg',

    [string]$ConfigPath = "$env:USERPROFILE\.ssh\codex_config",

    [int]$TimeoutSeconds = 120
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# ------------------------------------------------------------
# 1. FAIL-CLOSED PREFLIGHT VALIDATION
# ------------------------------------------------------------
if ($env:ADAPTIVE_REMESHING_OFFLINE_MODE -eq '1' -or $env:OFFLINE_RESEARCH_ONLY -eq '1') {
    [Console]::Error.WriteLine('FAIL_CLOSED_OFFLINE_MODE: Cluster SSH and remote execution are disabled during offline mode.')
    exit 72
}
if ($PSCmdlet.ParameterSetName -eq 'Upload') {
    $repoBase = if ($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\models\pandey_kumar_mode1'))) { [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..')) } else { 'D:\Master thesis\Adaptive remeshing' }
    $root = [IO.Path]::GetFullPath($repoBase).TrimEnd('\') + '\'
    $source = [IO.Path]::GetFullPath($UploadFile)
    $isLegacyScratch9 = ($RemotePath -match '^/scratch9/pr21vyci/runs/(?:mode1_)?[a-z0-9_/]+/[A-Za-z0-9_.\-/]+$')
    $isG0DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/(?:preflight_package49_authorization\.py|PK_EXP5_PATCH_EQ_Q1\.inp|f42_mixed_uel_committed_obstacle_exp_v5\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5_PATCH_EQ_Q1_DC\.pbs|M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isG0SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_EXP5_PATCH_EQ_Q1\.inp|f42_mixed_uel_committed_obstacle_exp_v5\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5_PATCH_EQ_Q1\.pbs|M1_EXP5_PATCH_EQ_Q1_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isG0R1DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc/(?:preflight_package49_authorization\.py|PK_EXP5R1_PATCH_EQ_Q1\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_EQ_Q1_DC\.pbs|M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isG0R1SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_EXP5R1_PATCH_EQ_Q1\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_EQ_Q1\.pbs|M1_EXP5R1_PATCH_EQ_Q1_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V2DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R1_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V2_DC\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V2SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v2_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V2\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V3DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V3_DC\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V3SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V3\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V4SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V4\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBRestartV1DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_dc/(?:preflight_package49_authorization\.py|PK_EXP5R1_PATCH_RESTART_V1\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_RESTART_V1_DC\.pbs|M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R1_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_DC\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V4EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V4_EQ\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V4_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBRestartV1EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v1_entryq_dc/(?:preflight_package49_authorization\.py|PK_EXP5R1_PATCH_RESTART_V1\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC\.pbs|M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R1_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_EQ_DC\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C00_EXP5R1_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_EQ\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R1_SEVENHOLE_DONOR\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R1_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBRestartV2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_dc/(?:preflight_package49_authorization\.py|PK_EXP5R1_PATCH_RESTART_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC\.pbs|M1_PK_EXP5R1_PATCH_RESTART_V2_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V5EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R1_DONOR_V5\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ_DC\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v2_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C00_EXP5R1_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V2_EQ\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V2_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v2_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R1_SEVENHOLE_DONOR_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBRestartV2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_exp5r1_restart_parity_v2_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_EXP5R1_PATCH_RESTART_V2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_EXP5R1_PATCH_RESTART_V2_EQ\.pbs|M1_PK_EXP5R1_PATCH_RESTART_V2_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V5EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v5_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V5\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V5_EQ\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V5_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V6EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R1_DONOR_V6\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ_DC\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V3EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V3EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R1_SEVENHOLE_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V6EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V6\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V6_EQ\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V6_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V3EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C00_EXP5R1_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V3_EQ\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V3_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V3EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r1_sevenhole_v3_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R1_SEVENHOLE_DONOR_V3\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ\.pbs|M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_V3_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V3NolsEqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R1_DONOR_V3_NOLS\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V6NolsEqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R1_DONOR_V6_NOLS\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V3NolsEqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r1_donor_v3_nols_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C00_EXP5R1_DONOR_V3_NOLS\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ\.pbs|M1_PK_C2_C00_EXP5R1_DONOR_V3_NOLS_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V6NolsEqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v6_nols_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R1_DONOR_V6_NOLS\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r1\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ\.pbs|M1_P0_C1_C00_EXP5R1_DONOR_V6_NOLS_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V4R2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C00_EXP5R2_DONOR_V4\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC\.pbs|M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2V4R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c00_exp5r2_donor_v4_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C00_EXP5R2_DONOR_V4\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C00_EXP5R2_DONOR_V4_EQ\.pbs|M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V7R2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C00_EXP5R2_DONOR_V7\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ_DC\.pbs|M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V4R2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V4\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isP0C1V7R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r2_donor_v7_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C00_EXP5R2_DONOR_V7\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C00_EXP5R2_DONOR_V7_EQ\.pbs|M1_P0_C1_C00_EXP5R2_DONOR_V7_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V4R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v4_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R2_SEVENHOLE_DONOR_V4\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V4_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V5R2EqDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V5\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01EarlyU0055DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C01_EXP5R2_EARLY_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC\.pbs|M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V5R2EqSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v5_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R2_SEVENHOLE_DONOR_V5\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V5_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01EarlyU0055SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C01_EXP5R2_EARLY_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ\.pbs|M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01ConfU0055DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C01_EXP5R2_CONF_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC\.pbs|M1_PK_C2_C01_EXP5R2_CONF_U0055_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01ConfU0055SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C01_EXP5R2_CONF_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_CONF_U0055_EQ\.pbs|M1_PK_C2_C01_EXP5R2_CONF_U0055_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01ConfU0055R2DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C01_EXP5R2_CONF_U0055_R2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC\.pbs|M1_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01ConfU0055R2SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_conf_u0055_r2_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C01_EXP5R2_CONF_U0055_R2\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ\.pbs|M1_PK_C2_C01_EXP5R2_CONF_U0055_R2_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C02ConfU0058DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C02_EXP5R2_CONF_U0058\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC\.pbs|M1_PK_C2_C02_EXP5R2_CONF_U0058_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C02ConfU0058SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c02_exp5r2_conf_u0058_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C02_EXP5R2_CONF_U0058\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C02_EXP5R2_CONF_U0058_EQ\.pbs|M1_PK_C2_C02_EXP5R2_CONF_U0058_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C03ConfDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C03_EXP5R2_CONF\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C03_EXP5R2_CONF_EQ_DC\.pbs|M1_PK_C2_C03_EXP5R2_CONF_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C03ConfSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c03_exp5r2_conf_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C03_EXP5R2_CONF\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C03_EXP5R2_CONF_EQ\.pbs|M1_PK_C2_C03_EXP5R2_CONF_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V6CosineDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01R125DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C01_R125_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_R125_U0055_EQ_DC\.pbs|M1_PK_C2_C01_R125_U0055_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V6CosineSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v6_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_COSINE\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V6_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01R125SolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_u0055_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C01_R125_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_R125_U0055_EQ\.pbs|M1_PK_C2_C01_R125_U0055_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C01_R125_NOLS_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_R125_NOLS_U0055_EQ_DC\.pbs|M1_PK_C2_C01_R125_NOLS_U0055_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C01R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C01_R125_NOLS_U0055\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C01_R125_NOLS_U0055_EQ\.pbs|M1_PK_C2_C01_R125_NOLS_U0055_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C02R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C02_R125_NOLS_U00565\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C02_R125_NOLS_U00565_EQ_DC\.pbs|M1_PK_C2_C02_R125_NOLS_U00565_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C02R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c02_r125_nols_u00565_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C02_R125_NOLS_U00565\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C02_R125_NOLS_U00565_EQ\.pbs|M1_PK_C2_C02_R125_NOLS_U00565_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C03R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C03_R125_NOLS_U0058\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C03_R125_NOLS_U0058_EQ_DC\.pbs|M1_PK_C2_C03_R125_NOLS_U0058_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C03R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c03_r125_nols_u0058_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C03_R125_NOLS_U0058\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C03_R125_NOLS_U0058_EQ\.pbs|M1_PK_C2_C03_R125_NOLS_U0058_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C04R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C04_R125_NOLS_U0061\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C04_R125_NOLS_U0061_EQ_DC\.pbs|M1_PK_C2_C04_R125_NOLS_U0061_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C04R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c04_r125_nols_u0061_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C04_R125_NOLS_U0061\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C04_R125_NOLS_U0061_EQ\.pbs|M1_PK_C2_C04_R125_NOLS_U0061_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05_r125_nols_u0064_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C05_R125_NOLS_U0064\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05_R125_NOLS_U0064_EQ_DC\.pbs|M1_PK_C2_C05_R125_NOLS_U0064_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05_r125_nols_u0064_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C05_R125_NOLS_U0064\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05_R125_NOLS_U0064_EQ\.pbs|M1_PK_C2_C05_R125_NOLS_U0064_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05BR125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C05B_R125_NOLS_U00617\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05B_R125_NOLS_U00617_EQ_DC\.pbs|M1_PK_C2_C05B_R125_NOLS_U00617_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05BR125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05b_r125_nols_u00617_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C05B_R125_NOLS_U00617\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05B_R125_NOLS_U00617_EQ\.pbs|M1_PK_C2_C05B_R125_NOLS_U00617_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05CR125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05c_r125_nols_u0064_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C05C_R125_NOLS_U0064\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05C_R125_NOLS_U0064_EQ_DC\.pbs|M1_PK_C2_C05C_R125_NOLS_U0064_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C05CR125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c05c_r125_nols_u0064_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C05C_R125_NOLS_U0064\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C05C_R125_NOLS_U0064_EQ\.pbs|M1_PK_C2_C05C_R125_NOLS_U0064_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C06R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c06_r125_nols_u0067_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C06_R125_NOLS_U0067\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C06_R125_NOLS_U0067_EQ_DC\.pbs|M1_PK_C2_C06_R125_NOLS_U0067_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C06R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c06_r125_nols_u0067_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C06_R125_NOLS_U0067\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C06_R125_NOLS_U0067_EQ\.pbs|M1_PK_C2_C06_R125_NOLS_U0067_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C07R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c07_r125_nols_u0070_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C07_R125_NOLS_U0070\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C07_R125_NOLS_U0070_EQ_DC\.pbs|M1_PK_C2_C07_R125_NOLS_U0070_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C07R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c07_r125_nols_u0070_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C07_R125_NOLS_U0070\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C07_R125_NOLS_U0070_EQ\.pbs|M1_PK_C2_C07_R125_NOLS_U0070_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C08R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_dc/(?:preflight_package49_authorization\.py|PK_C2_C08_R125_NOLS_U0073\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C08_R125_NOLS_U0073_EQ_DC\.pbs|M1_PK_C2_C08_R125_NOLS_U0073_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC2C08R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c2_c08_r125_nols_u0073_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C2_C08_R125_NOLS_U0073\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C2_C08_R125_NOLS_U0073_EQ\.pbs|M1_PK_C2_C08_R125_NOLS_U0073_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V7DcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V7\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V7BDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V7B\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7B_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7B_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V7CDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_dc/(?:preflight_package49_authorization\.py|PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBC4V7CSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c4_exp5r2_sevenhole_v7c_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ\.pbs|M1_PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C01R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C01_R125_NOLS_U00693\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C01_R125_NOLS_U00693_EQ_DC\.pbs|M1_PK_C1_C01_R125_NOLS_U00693_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C01R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c01_r125_nols_u00693_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C01_R125_NOLS_U00693\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C01_R125_NOLS_U00693_EQ\.pbs|M1_PK_C1_C01_R125_NOLS_U00693_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C02R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c02_r125_nols_u00723_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C02_R125_NOLS_U00723\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C02_R125_NOLS_U00723_EQ_DC\.pbs|M1_PK_C1_C02_R125_NOLS_U00723_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C02R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c02_r125_nols_u00723_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C02_R125_NOLS_U00723\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C02_R125_NOLS_U00723_EQ\.pbs|M1_PK_C1_C02_R125_NOLS_U00723_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C03R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c03_r125_nols_u00753_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C03_R125_NOLS_U00753\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C03_R125_NOLS_U00753_EQ_DC\.pbs|M1_PK_C1_C03_R125_NOLS_U00753_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C03R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c03_r125_nols_u00753_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C03_R125_NOLS_U00753\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C03_R125_NOLS_U00753_EQ\.pbs|M1_PK_C1_C03_R125_NOLS_U00753_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C04R125NolsDcUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c04_r125_nols_u00783_entryq_dc/(?:preflight_package49_authorization\.py|PK_C1_C04_R125_NOLS_U00783\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C04_R125_NOLS_U00783_EQ_DC\.pbs|M1_PK_C1_C04_R125_NOLS_U00783_EQ_DC_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    $isLaneBP0C1C04R125NolsSolveUpload = ($RemotePath -match '^/scratchtemp/pr21vyci/runs/mode1_c1_c04_r125_nols_u00783_entryq_solve/(?:preflight_package49_authorization\.py|g0_stage1_terminal_receipt\.json|PK_C1_C04_R125_NOLS_U00783\.inp|f42_mixed_uel_committed_obstacle_exp_v5_r2\.for|job_notifications\.sh|n2_execution_guard\.py|submit_PK_C1_C04_R125_NOLS_U00783_EQ\.pbs|M1_PK_C1_C04_R125_NOLS_U00783_EQ_MANIFEST\.json|cb_exec_mode_v3\.(?:txt|sha256)|cb_attempt_auth_v1\.(?:txt|sha256)|cb_obstacle_v1\.(?:txt|sha256))$')
    if (-not $source.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $source -PathType Leaf) -or
        -not ($isLegacyScratch9 -or $isG0DcUpload -or $isG0SolveUpload -or $isG0R1DcUpload -or $isG0R1SolveUpload -or $isP0C1V2DcUpload -or $isP0C1V2SolveUpload -or $isP0C1V3DcUpload -or $isP0C1V3SolveUpload -or $isP0C1V4SolveUpload -or $isLaneBRestartV1DcUpload -or $isLaneBC2DcUpload -or $isLaneBC4DcUpload -or $isP0C1V4EqSolveUpload -or $isLaneBRestartV1EqDcUpload -or $isLaneBC2EqDcUpload -or $isLaneBC4EqDcUpload -or $isLaneBC2EqSolveUpload -or $isLaneBC4EqSolveUpload -or $isLaneBC2V2EqDcUpload -or $isLaneBC4V2EqDcUpload -or $isLaneBRestartV2EqDcUpload -or $isP0C1V5EqDcUpload -or $isLaneBC2V2EqSolveUpload -or $isLaneBC4V2EqSolveUpload -or $isLaneBRestartV2EqSolveUpload -or $isP0C1V5EqSolveUpload -or $isP0C1V6EqDcUpload -or $isLaneBC2V3EqDcUpload -or $isLaneBC4V3EqDcUpload -or $isP0C1V6EqSolveUpload -or $isLaneBC2V3EqSolveUpload -or $isLaneBC4V3EqSolveUpload -or $isLaneBC2V3NolsEqDcUpload -or $isP0C1V6NolsEqDcUpload -or $isLaneBC2V3NolsEqSolveUpload -or $isP0C1V6NolsEqSolveUpload -or $isLaneBC2V4R2EqDcUpload -or $isLaneBC2V4R2EqSolveUpload -or $isP0C1V7R2EqDcUpload -or $isLaneBC4V4R2EqDcUpload -or $isP0C1V7R2EqSolveUpload -or $isLaneBC4V4R2EqSolveUpload -or $isLaneBC4V5R2EqDcUpload -or $isLaneBC2C01EarlyU0055DcUpload -or $isLaneBC4V5R2EqSolveUpload -or $isLaneBC2C01EarlyU0055SolveUpload -or $isLaneBC2C01ConfU0055DcUpload -or $isLaneBC2C01ConfU0055SolveUpload -or $isLaneBC2C01ConfU0055R2DcUpload -or $isLaneBC2C01ConfU0055R2SolveUpload -or $isLaneBC2C02ConfU0058DcUpload -or $isLaneBC2C02ConfU0058SolveUpload -or $isLaneBC2C03ConfDcUpload -or $isLaneBC2C03ConfSolveUpload -or $isLaneBC4V6CosineDcUpload -or $isLaneBC2C01R125DcUpload -or $isLaneBC4V6CosineSolveUpload -or $isLaneBC2C01R125SolveUpload -or $isLaneBC2C01R125NolsDcUpload -or $isLaneBC2C01R125NolsSolveUpload -or $isLaneBC2C02R125NolsDcUpload -or $isLaneBC2C02R125NolsSolveUpload -or $isLaneBC2C03R125NolsDcUpload -or $isLaneBC2C03R125NolsSolveUpload -or $isLaneBC2C04R125NolsDcUpload -or $isLaneBC2C04R125NolsSolveUpload -or $isLaneBC2C05R125NolsDcUpload -or $isLaneBC2C05R125NolsSolveUpload -or $isLaneBC2C05BR125NolsDcUpload -or $isLaneBC2C05BR125NolsSolveUpload -or $isLaneBC2C05CR125NolsDcUpload -or $isLaneBC2C05CR125NolsSolveUpload -or $isLaneBC2C06R125NolsDcUpload -or $isLaneBC2C06R125NolsSolveUpload -or $isLaneBC2C07R125NolsDcUpload -or $isLaneBC2C07R125NolsSolveUpload -or $isLaneBC2C08R125NolsDcUpload -or $isLaneBC2C08R125NolsSolveUpload -or $isLaneBC4V7DcUpload -or $isLaneBC4V7BDcUpload -or $isLaneBC4V7CDcUpload -or $isLaneBC4V7CSolveUpload -or $isLaneBP0C1C01R125NolsDcUpload -or $isLaneBP0C1C01R125NolsSolveUpload -or $isLaneBP0C1C02R125NolsDcUpload -or $isLaneBP0C1C02R125NolsSolveUpload -or $isLaneBP0C1C03R125NolsDcUpload -or $isLaneBP0C1C03R125NolsSolveUpload -or $isLaneBP0C1C04R125NolsDcUpload -or $isLaneBP0C1C04R125NolsSolveUpload) -or
        $RemotePath.Contains('..') -or -not (Test-Path -LiteralPath $ConfigPath)) {
        throw 'FAIL_CLOSED_UNSAFE_UPLOAD: explicit workspace file and bounded Mode-I scratch destination required'
    }
    $scp = (Get-Command scp.exe -ErrorAction Stop).Source
    $argsText = '-O -B -o BatchMode=yes -o ConnectTimeout=20 -F "' + $ConfigPath + '" "' + $source + '" ' + $HostAlias + ':' + $RemotePath
    $uploadInfo = [Diagnostics.ProcessStartInfo]::new($scp, $argsText)
    $uploadInfo.UseShellExecute = $false
    $uploadInfo.CreateNoWindow = $true
    $uploadInfo.RedirectStandardInput = $true
    $uploadInfo.RedirectStandardOutput = $true
    $uploadInfo.RedirectStandardError = $true
    $upload = [Diagnostics.Process]::Start($uploadInfo)
    $upload.StandardInput.Close()
    $uploadOut = $upload.StandardOutput.ReadToEndAsync()
    $uploadErr = $upload.StandardError.ReadToEndAsync()
    if (-not $upload.WaitForExit($TimeoutSeconds * 1000)) {
        Stop-Process -Id $upload.Id -Force
        throw 'GUARDED_UPLOAD_TIMEOUT: only the spawned transfer process was terminated'
    }
    [Threading.Tasks.Task]::WaitAll($uploadOut, $uploadErr)
    if ($upload.ExitCode -ne 0) { throw ('GUARDED_UPLOAD_FAILED: ' + $uploadErr.Result) }
    Write-Output 'GUARDED_UPLOAD_COMPLETE'
    exit 0
}
$trimmedCmd = $RemoteCommand.Trim()
if ([string]::IsNullOrWhiteSpace($trimmedCmd)) {
    [Console]::Error.WriteLine('FAIL_CLOSED_EMPTY_REMOTE_COMMAND: refusing to open interactive SSH session.')
    exit 64
}

if (-not (Test-Path -LiteralPath $ConfigPath)) {
    [Console]::Error.WriteLine("SSH_CONFIG_NOT_FOUND: $ConfigPath")
    exit 66
}

# Rule: Ban nested bash -c / sh -c
if ($trimmedCmd -match '(?i)\b(?:bash|sh)\s+-[a-z]*c\b') {
    [Console]::Error.WriteLine('FAIL_CLOSED_NESTED_BASH_C: Nested bash -c / sh -c is prohibited in SSH commands. Pass the remote command directly.')
    exit 67
}

# Rule: Ban unbounded recursive grep without explicit exclusions
if ($trimmedCmd -match '(?i)\bgrep\b\s+(?:-[a-z]*[rR]\b|--recursive\b)' -and $trimmedCmd -notmatch '(?i)(--exclude|--exclude-dir)') {
    [Console]::Error.WriteLine("FAIL_CLOSED_UNBOUNDED_GREP: Recursive grep across cluster paths must explicitly exclude binary artifacts (e.g. --exclude='*.odb' --exclude-dir='runs').")
    exit 69
}

# Rule: Ban whole-tree find/sha256sum over cluster project directories
if ($trimmedCmd -match '(?i)\bfind\s+(?:/home/pr21vyci/projects/adaptive-remeshing|~|/home/pr21vyci)[^;|&]*\s+-exec\s+sha256sum' -or 
    $trimmedCmd -match '(?i)\bsha256sum\s+(?:/home/pr21vyci/projects/adaptive-remeshing/|\./|\*)\*\s*') {
    [Console]::Error.WriteLine("FAIL_CLOSED_UNBOUNDED_HASH_SEARCH: Whole-tree find/sha256sum over cluster storage (1.3 TB) is prohibited. Target specific files or check ARTIFACT_REGISTRY.csv.")
    exit 70
}

# Rule: Ban bare stdin consumers without explicit arguments
if ($trimmedCmd -match '(?i)\b(?<prog>tail|cat|head)\b(?<rest>[^;&|]*)') {
    $prog = $Matches['prog'].ToLower()
    $rest = $Matches['rest'].Trim().TrimEnd("'", '"')
    $tokens = @($rest -split '\s+' | Where-Object { $_ -ne "" })
    
    $sawDoubleDash = $false
    $hasFileArg = $false
    for ($i = 0; $i -lt $tokens.Count; $i++) {
        $tok = [string]$tokens[$i]
        if ($tok -eq '--') {
            $sawDoubleDash = $true
            continue
        }
        if ($sawDoubleDash) {
            $hasFileArg = $true
            break
        }
        if ($tok -like '-*') {
            if ($tok -match '^-[nc]' -and ($i + 1 -lt $tokens.Count) -and ($tokens[$i+1] -match '^[0-9]+$')) {
                $i++
            }
            continue
        }
        $hasFileArg = $true
        break
    }
    if (-not $hasFileArg) {
        [Console]::Error.WriteLine("FAIL_CLOSED_BARE_STDIN_CONSUMER: Program '$prog' has no file argument and would wait on stdin indefinitely.")
        exit 68
    }
}

# ------------------------------------------------------------
# 2. RESOLVE SSH EXECUTABLE
# ------------------------------------------------------------
$sshCommand = Get-Command ssh.exe -ErrorAction Stop
$sshPath = $sshCommand.Source

# ------------------------------------------------------------
# 3. BUILD ARGUMENTS (Enforcing -n -T, BatchMode, and remote timeout)
# ------------------------------------------------------------
$remoteWrappedCmd = "timeout --preserve-status ${TimeoutSeconds}s $trimmedCmd"
$argStr = "-n -T -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=30 -o ServerAliveCountMax=2 -F `"$ConfigPath`" $HostAlias `"$remoteWrappedCmd`""

$psi = [System.Diagnostics.ProcessStartInfo]::new($sshPath, $argStr)
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.CreateNoWindow = $true

# ------------------------------------------------------------
# 4. EXECUTE WITH BOUNDED TIMEOUT
# ------------------------------------------------------------
try {
    $proc = [System.Diagnostics.Process]::Start($psi)
} catch {
    [Console]::Error.WriteLine("SSH_SPAWN_FAILED: $($_.Exception.Message)")
    exit 71
}

# Read streams asynchronously or via ReadToEnd
$stdoutTask = $proc.StandardOutput.ReadToEndAsync()
$stderrTask = $proc.StandardError.ReadToEndAsync()

$timeoutMs = $TimeoutSeconds * 1000
$finished = $proc.WaitForExit($timeoutMs)

if (-not $finished) {
    # Timed out! Terminate ONLY this spawned SSH process
    try {
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    } catch {}
    [Console]::Error.WriteLine("SSH_COMMAND_TIMEOUT: Remote command timed out after $TimeoutSeconds seconds (PID $($proc.Id)). Terminated process.")
    exit 124
}

[System.Threading.Tasks.Task]::WaitAll($stdoutTask, $stderrTask)

$stdout = $stdoutTask.Result
$stderr = $stderrTask.Result

# Filter out harmless SSH notices
if (-not [string]::IsNullOrEmpty($stdout)) {
    [Console]::Out.Write($stdout)
}

if (-not [string]::IsNullOrEmpty($stderr)) {
    $filteredErr = ($stderr -split "`r?`n" | Where-Object { 
        $_ -notmatch 'post-quantum key exchange' -and $_.Trim() -ne ''
    }) -join "`r`n"
    if ($filteredErr.Trim().Length -gt 0) {
        [Console]::Error.WriteLine($filteredErr.Trim())
    }
}

exit $proc.ExitCode
