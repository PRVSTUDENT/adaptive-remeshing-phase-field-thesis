$ErrorActionPreference='Stop'
$repo='D:\Master thesis\Adaptive remeshing'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$prompt=[IO.File]::ReadAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C4SEV-20261218-028.request-draft.txt'))
try {
  $reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId 'HND-C22R-ADAPTINC-C4SEV-20261218-028' -TaskId 'METHOD_C_CASE4_C06_SEVERANCE_20261218' -LaunchPad -TimeoutMinutes 8
  [IO.File]::WriteAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-C22R-ADAPTINC-C4SEV-20261218-028.validated-response.txt'),$reply,[Text.UTF8Encoding]::new($false))
  Write-Output "VALIDATED_REPLY_SAVED length=$($reply.Length)"
} catch {
  [IO.File]::WriteAllText((Join-Path $repo 'scratchpad/hnd028_publish_err.txt'), ($_ | Out-String), [Text.UTF8Encoding]::new($false))
  Write-Output "PUBLISH_ERROR: $($_.Exception.Message)"
}
