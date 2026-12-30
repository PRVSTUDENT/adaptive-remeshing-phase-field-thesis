$ErrorActionPreference='Stop'
Set-Location 'D:\Master thesis\autonomous-driver-v1'
. .\.agents\scripts\Invoke-ChatGPTBridge.ps1
$hid='HND-AUTODRV-C2-CYCLE6-BOUNDARY-DIAGNOSIS-FIX-20261230-067'
$p=Get-Content (Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.request-draft.txt')) -Raw -Encoding UTF8
$resp=Invoke-ChatGPTBridge -PromptText $p -HandoffId $hid -TaskId 'AUTODRV_C2_CYCLE6_BOUNDARY_DIAGNOSIS_FIX_20261230_067' -LaunchPad -TimeoutMinutes 30
[IO.File]::WriteAllText((Join-Path 'project_coordination\bridge_thesis_review' ($hid+'.raw-response.txt')),$resp,[Text.UTF8Encoding]::new($false))
Write-Output ('RESPONSE_RECEIVED length='+$resp.Length)
