$ErrorActionPreference='Stop'
$repo='D:\Master thesis\autonomous-driver-v1'
Set-Location $repo
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-1432671-C1-SEVERED-HARVEST-20270101-106'
$p=Get-Content (Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_1432671_C1_SEVERED_HARVEST_20270101_106' -LaunchPad -TimeoutMinutes 10
[IO.File]::WriteAllText((Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
