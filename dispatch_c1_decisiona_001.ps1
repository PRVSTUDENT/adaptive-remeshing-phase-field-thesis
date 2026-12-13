$ErrorActionPreference='Stop'
$repo='C:\Users\pruth\.commandcode\worktrees\Adaptive-remeshing-case1'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$prompt=[IO.File]::ReadAllText((Join-Path $repo 'project_coordination/case1_strict_convergence/HND-C1-STRICT-DECISIONA-20261213-001.request-draft.txt'))
$reply=Invoke-ChatGPTBridge -PromptText $prompt -HandoffId 'HND-C1-STRICT-DECISIONA-20261213-001' -TaskId 'METHOD_C_CASE1_STRICT_CONVERGENCE_V1' -LaunchPad -TimeoutMinutes 40
[IO.File]::WriteAllText((Join-Path $repo 'project_coordination/case1_strict_convergence/HND-C1-STRICT-DECISIONA-20261213-001.validated-response.txt'),$reply,[Text.UTF8Encoding]::new($false))
Write-Output "VALIDATED_REPLY_SAVED length=$($reply.Length)"
