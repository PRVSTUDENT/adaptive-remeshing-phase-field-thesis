$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-C3-REDUCED-1432524-IMAGES-SHUTDOWN-20261230-071'
$p=Get-Content (Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_C3_REDUCED_1432524_IMAGES_SHUTDOWN_20261230_071' -LaunchPad -TimeoutMinutes 30
[IO.File]::WriteAllText((Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
