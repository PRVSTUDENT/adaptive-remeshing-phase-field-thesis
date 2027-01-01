$ErrorActionPreference='Stop'
$repo='D:\Master thesis\autonomous-driver-v1'
Set-Location $repo
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-V42-SUBMIT-1432649-1432640-STATUS-20270101-092'
$p=Get-Content (Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_V42_SUBMIT_1432649_1432640_STATUS_20270101_092' -LaunchPad -TimeoutMinutes 10
[IO.File]::WriteAllText((Join-Path "$repo\project_coordination\bridge_thesis_review" ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
