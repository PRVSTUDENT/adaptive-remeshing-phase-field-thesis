$ErrorActionPreference='Stop'
$repo='D:\Master thesis\autonomous-driver-v1'
Set-Location $repo
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-1432696-CANCEL-C1-R2-1432698-20270101-111'
$p=Get-Content (Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_1432696_CANCEL_C1_R2_1432698_20270101_111' -LaunchPad -TimeoutMinutes 10
[IO.File]::WriteAllText((Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
