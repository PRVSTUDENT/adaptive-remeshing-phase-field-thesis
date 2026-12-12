$ErrorActionPreference='Stop'
$repo='C:\Users\pruth\.commandcode\worktrees\Adaptive-remeshing-b3010a4c01e2\prep+parallel-orchestration-v1'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$prompt=[IO.File]::ReadAllText((Join-Path $repo 'project_coordination/parallel_orchestration_prep/HND-PREP-PARALLEL-ORCH-R10MB-20261212-001.request-draft.txt'))
$reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId 'HND-PREP-PARALLEL-ORCH-R10MB-20261212-001' -TaskId 'METHOD_C_CASE3_ACCELERATED_HPC_CAMPAIGN_V1' -LaunchPad -TimeoutMinutes 40
[IO.File]::WriteAllText((Join-Path $repo 'project_coordination/parallel_orchestration_prep/HND-PREP-PARALLEL-ORCH-R10MB-20261212-001.validated-response.txt'),$reply,[Text.UTF8Encoding]::new($false))
Write-Output "VALIDATED_REPLY_SAVED length=$($reply.Length)"
