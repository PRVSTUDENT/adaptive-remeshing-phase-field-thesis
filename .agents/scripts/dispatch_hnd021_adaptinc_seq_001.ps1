$ErrorActionPreference='Stop'
$repo='D:\Master thesis\Adaptive remeshing'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$prompt=[IO.File]::ReadAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ-20261217-021.request-draft.txt'))
try {
  $reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId 'HND-C22R-ADAPTINC-SEQ-20261217-021' -TaskId 'METHOD_C_CASE2_SMALLER_STEP_SEQUENCE_AND_C4_V6_AUDIT_20261217' -LaunchPad -TimeoutMinutes 3
  [IO.File]::WriteAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-SEQ-20261217-021.validated-response.txt'),$reply,[Text.UTF8Encoding]::new($false))
  Write-Output "VALIDATED_REPLY_SAVED length=$($reply.Length)"
} catch {
  [IO.File]::WriteAllText((Join-Path $repo 'scratchpad/hnd021_publish_err.txt'), ($_ | Out-String), [Text.UTF8Encoding]::new($false))
  Write-Output "PUBLISH_ERROR: $($_.Exception.Message)"
}
