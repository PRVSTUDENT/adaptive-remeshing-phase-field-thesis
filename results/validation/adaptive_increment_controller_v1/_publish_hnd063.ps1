$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-REDUCED-CASE2-1432481-LIVE-PROGRESS-20261230-063'
$p=Get-Content (Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_REDUCED_CASE2_1432481_LIVE_PROGRESS_20261230_063' -LaunchPad -TimeoutMinutes 30
[IO.File]::WriteAllText((Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
