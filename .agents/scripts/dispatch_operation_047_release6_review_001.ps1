$ErrorActionPreference='Stop'
$repo='D:\Master thesis\Adaptive remeshing'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$prompt=[IO.File]::ReadAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE6-20261212-001.request-draft.txt'))
$reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId 'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE6-20261212-001' -TaskId 'METHOD-C-CASE3-047-ISOLATED-TOLERANCE-CONTINUATION-EXECUTABLE-RELEASE' -LaunchPad -TimeoutMinutes 40
[IO.File]::WriteAllText((Join-Path $repo 'project_coordination/bridge_thesis_review/HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE6-20261212-001.validated-response.txt'),$reply,[Text.UTF8Encoding]::new($false))
Write-Output "VALIDATED_REPLY_SAVED length=$($reply.Length)"
