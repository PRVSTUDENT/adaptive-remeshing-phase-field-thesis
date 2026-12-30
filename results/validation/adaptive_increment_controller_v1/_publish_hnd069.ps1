$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-RFU-OVERLAYS-C2-1432481-C3-1432179-20261230-069'
$p=Get-Content (Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_RFU_OVERLAYS_C2_1432481_C3_1432179_20261230_069' -LaunchPad -TimeoutMinutes 30
[IO.File]::WriteAllText((Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
