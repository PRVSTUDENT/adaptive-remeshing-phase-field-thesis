param(
    [Parameter(Mandatory = $true)]
    [string]$HandoffId,

    [int]$TimeoutMinutes = 15
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path
$DraftPath = Join-Path $RepoRoot "project_coordination\bridge_thesis_review\$HandoffId.request-draft.txt"
if (-not (Test-Path -LiteralPath $DraftPath)) {
    throw "Missing draft request file: $DraftPath"
}

. (Join-Path $RepoRoot ".agents\scripts\Invoke-ChatGPTBridge.ps1")
$promptText = [System.IO.File]::ReadAllText($DraftPath, [System.Text.UTF8Encoding]::new($false))
$replyText = Invoke-ChatGPTBridge -PromptText $promptText -HandoffId $HandoffId -TaskId "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1" -TimeoutMinutes $TimeoutMinutes

$BridgeDir = Join-Path $env:USERPROFILE "OpenClawPAD\ChatGPTBridge"
$ArchiveDir = Join-Path $BridgeDir "archive"
$latestOuter = Get-ChildItem -LiteralPath $ArchiveDir -Filter "response_*_$HandoffId.json" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if (-not $latestOuter) {
    throw "Missing archived outer response for $HandoffId"
}

$OutOuter = Join-Path $RepoRoot "project_coordination\bridge_thesis_review\$HandoffId.validated-response.json"
Copy-Item -LiteralPath $latestOuter.FullName -Destination $OutOuter -Force

$OutInner = Join-Path $RepoRoot "project_coordination\bridge_thesis_review\$HandoffId.validated-inner.json"
$py = "C:\Users\pruth\AppData\Local\Programs\Python\Python313\python.exe"
$env:BR_OUTER = $OutOuter
$env:BR_INNER = $OutInner
$env:BR_HID = $HandoffId
& $py -c "import json, os, pathlib; outer=json.loads(pathlib.Path(os.environ['BR_OUTER']).read_text(encoding='utf-8-sig')); resp=outer.get('response',''); idx=resp.find('{'); inner,_=json.JSONDecoder().raw_decode(resp[idx:]); pathlib.Path(os.environ['BR_INNER']).write_text(json.dumps(inner, indent=2)+'\n', encoding='utf-8'); print(json.dumps({'handoff_id': os.environ['BR_HID'], 'status': outer.get('status'), 'decision': inner.get('decision'), 'action': inner.get('action'), 'correlation_id': inner.get('correlation_id'), 'execution_authorization': inner.get('execution_authorization'), 'review_summary': inner.get('review_summary')}, indent=2))" 2>&1 | Out-String
if ($LASTEXITCODE -ne 0) {
    throw "Python inner JSON extraction failed for $HandoffId"
}
