[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$RequestPath,
    [Parameter(Mandatory)][string]$ResponsePath,
    [ValidateRange(5, 45)][int]$TimeoutMinutes = 25,
    [switch]$LaunchPad,
    [switch]$DryRun
)
$ErrorActionPreference='Stop'
$root=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$request=Get-Content -LiteralPath $RequestPath -Raw|ConvertFrom-Json
if($request.operation_id -notmatch '^[a-z][a-z0-9_]{5,140}$'){throw 'Invalid review operation'}
if(Test-Path -LiteralPath $ResponsePath){
    Write-Host "Preserving existing response: $ResponsePath"
    return
}

# 1. Recovery check: Look for archived response with matching correlation ID
$bridgeArchiveDir = Join-Path $env:USERPROFILE "OpenClawPAD\ChatGPTBridge\archive"
$matchedArchive = $null
if (Test-Path -LiteralPath $bridgeArchiveDir) {
    $matchedArchives = @(Get-ChildItem -Path $bridgeArchiveDir -Filter "*$($request.correlation_id)*.json" | Sort-Object LastWriteTime -Descending)
    if ($matchedArchives.Count -gt 0) {
        $matchedArchive = $matchedArchives[0].FullName
        Write-Host "Recovered response for correlation $($request.correlation_id) from bridge archive: $($matchedArchives[0].Name)" -ForegroundColor Cyan
    }
}

# 2. Dispatch to bridge if not recovered
if (-not $matchedArchive) {
    . (Join-Path $root '.agents/scripts/Invoke-ChatGPTBridge.ps1')
    $author = if ($request.definition.author) { $request.definition.author } else { "gemini-antigravity" }
    $contract=$request.definition.research_contract
    if (-not $contract) { throw 'Definition research_contract required for guarded bridge publication' }
    $taskId=if($request.definition.task_id){$request.definition.task_id}else{$request.operation_id}
    $rulesHash=(Get-FileHash -LiteralPath (Join-Path $root '.agents/scripts/bridge_rules.txt')).Hash
    $wire=[ordered]@{
        protocol='INDEPENDENT_STRUCTURED_REVIEW_V1'
        correlation_id=$request.correlation_id
        task_id=$taskId
        title=$request.definition.title
        goal_id=$contract.goal_id
        canonical_rules_sha256=$rulesHash
        research_contract=$contract
        master_goal_status='OPEN'
        evidence_packet=$request
    }
    $prompt=@"
INDEPENDENT_STRUCTURED_REVIEW_V1
$($wire|ConvertTo-Json -Depth 60)

Review the attached exact scientific evidence packet. Do not infer PASS from summaries or scheduler Exit0.
You must return your decision strictly as a JSON object inside a ```json ``` code block. Do NOT include any conversational preamble or text outside the code block.

Required JSON fields:
- reviewer: "ChatGPT-independent-review"
- author: "$author"
- operation_id: "$($request.operation_id)"
- correlation_id: "$($request.correlation_id)"
- fingerprint: "$($request.fingerprint)"
- reviewed_hashes: exact copy of the hashes dictionary in the request packet
- decision: "APPROVE", "REJECT", or "INSUFFICIENT_EVIDENCE"
- rationale: concise scientific justification based on the evidence
- protocol: "INDEPENDENT_STRUCTURED_REVIEW_V1"
- task_id: "$taskId"
- goal_id: "$($contract.goal_id)"
- canonical_rules_sha256: "$rulesHash"
- master_goal_status: "OPEN"
- next_operation: a valid research_contract for your next recommended operation
- next_instruction_to_antigravity: specific scientific next instruction
- assistant_message_id and conversation_url: DO NOT invent or guess these fields. The Tampermonkey v1.6.0 bridge and attest_review.py capture and verify them directly from the live ChatGPT DOM envelope.

Do not sign or invent provenance; the separate bridge worker verifies and signs the receipt.

"@
    if($DryRun){
        Invoke-ChatGPTBridge -PromptText $prompt -HandoffId $request.correlation_id -TaskId $taskId -DryRun
        return
    }
    $bridgeParams = @{
        PromptText = $prompt
        HandoffId = $request.correlation_id
        TaskId = $taskId
        TimeoutMinutes = $TimeoutMinutes
    }
    if ($LaunchPad) { $bridgeParams['LaunchPad'] = $true }
    $reply = Invoke-ChatGPTBridge @bridgeParams
    $matchedArchives = @(Get-ChildItem -Path $bridgeArchiveDir -Filter "*$($request.correlation_id)*.json" | Sort-Object LastWriteTime -Descending)
    if ($matchedArchives.Count -gt 0) {
        $matchedArchive = $matchedArchives[0].FullName
    } else {
        throw "Bridge finished but no authentic archive file found for correlation $($request.correlation_id)"
    }
}

# 3. Attest and sign through the trusted worker boundary using authentic bridge archive
$attestScript = Join-Path $PSScriptRoot 'attest_review.py'
$attestArgs = @('--request-path', $RequestPath, '--response-path', $ResponsePath, '--bridge-archive', $matchedArchive)
# Large-response transport: if the archived inner decision carries a
# complete_review_artifact pointer, forward the verified local mirror when
# present (attest_review.py fail-closes on pointer-without-file; never
# download sandbox paths in code).
try {
    $archJson = Get-Content -LiteralPath $matchedArchive -Raw | ConvertFrom-Json
    $innerText = [string]$archJson.response
    if ($innerText -match 'complete_review_artifact') {
        $mirror = @(Get-ChildItem -Path $bridgeArchiveDir -Filter "*$($request.correlation_id)*complete*.json" | Sort-Object LastWriteTime -Descending)
        if ($mirror.Count -gt 0) {
            $attestArgs += @('--complete-artifact', $mirror[0].FullName)
            Write-Host "Forwarding complete review artifact mirror: $($mirror[0].Name)" -ForegroundColor Cyan
        } else {
            Write-Host "Review carries complete_review_artifact pointer but no local mirror found; attestation will fail closed" -ForegroundColor Yellow
        }
        $sidecar = @(Get-ChildItem -Path $bridgeArchiveDir -Filter "*$($request.correlation_id)*dom*.json" | Sort-Object LastWriteTime -Descending)
        if ($sidecar.Count -gt 0) { $attestArgs += @('--dom-provenance', $sidecar[0].FullName) }
    }
} catch { Write-Host "Artifact mirror scan skipped: $_" -ForegroundColor Yellow }
& py -3 $attestScript @attestArgs
if ($LASTEXITCODE -ne 0) {
    throw "Review attestation failed: authentic bridge archive could not be attested"
}
