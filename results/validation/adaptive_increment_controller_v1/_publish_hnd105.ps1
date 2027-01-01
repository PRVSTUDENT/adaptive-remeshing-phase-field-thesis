$ErrorActionPreference='Stop'
$repo='D:\Master thesis\autonomous-driver-v1'
Set-Location $repo
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-1432656-CANCELLED-C2-FINAL-1432690-SUBMITTED-20270101-105'
$p=Get-Content (Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_1432656_CANCELLED_C2_FINAL_1432690_SUBMITTED_20270101_105' -LaunchPad -TimeoutMinutes 10
[IO.File]::WriteAllText((Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
