param(
    [Parameter(Mandatory = $true)][string]$HandoffId,
    [Parameter(Mandatory = $true)][string]$TaskId,
    [Parameter(Mandatory = $true)][string]$DraftPath,
    [int]$TimeoutMinutes = 6,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$repo = 'D:\Master thesis\autonomous-driver-v1'
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
$draftFull = [IO.Path]::GetFullPath((Join-Path $repo $DraftPath))
$prompt = [IO.File]::ReadAllText($draftFull, [Text.Encoding]::UTF8)
if ($DryRun) {
    $reply = Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $HandoffId -TaskId $TaskId -DryRun
    Write-Output ("BRIDGE_DRY_RUN_OK chars={0}" -f ([string]$reply).Length)
    exit 0
}
$reply = Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $HandoffId -TaskId $TaskId -LaunchPad -TimeoutMinutes $TimeoutMinutes
$out = Join-Path $repo ("project_coordination/bridge_thesis_review/{0}.validated-response.txt" -f $HandoffId)
[IO.File]::WriteAllText($out, [string]$reply, [Text.UTF8Encoding]::new($false))
Write-Output ("VALIDATED_REPLY_SAVED {0} length={1}" -f $out, ([string]$reply).Length)
