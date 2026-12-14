param([switch]$DryRun, [int]$TimeoutMinutes = 40)
$ErrorActionPreference = 'Stop'
. "D:\Master thesis\Adaptive remeshing\.agents\scripts\Invoke-ChatGPTBridge.ps1"
$promptPath = "D:\Master thesis\Adaptive remeshing\project_coordination\bridge_thesis_review\HND-C22R-FACT30-20261214-001.request-draft.txt"
$prompt = [System.IO.File]::ReadAllText($promptPath, [System.Text.UTF8Encoding]::new($false))
$args = @{
    PromptText      = $prompt
    HandoffId       = 'HND-C22R-FACT30-20261214-001'
    TaskId          = 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
    LaunchPad       = $false
    TimeoutMinutes  = $TimeoutMinutes
}
if ($DryRun) { $args['DryRun'] = $true }
$result = Invoke-ChatGPTBridge @args
Write-Output "===BRIDGE_RESULT_START==="
Write-Output $result
Write-Output "===BRIDGE_RESULT_END==="
