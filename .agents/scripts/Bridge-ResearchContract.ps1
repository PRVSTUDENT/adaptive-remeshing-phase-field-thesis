# Canonical bridge scope/format checks; no solver, scheduler or process mutation.
function Get-BridgePolicyContext {
    param([string]$RulesPath)
    $sourceRoot = 'D:\Master thesis\Adaptive remeshing\.agents\scripts'
    if (-not (Test-Path -LiteralPath $sourceRoot)) { $sourceRoot = $PSScriptRoot }
    $canonical = Join-Path $sourceRoot 'bridge_rules.txt'
    $policyPath = Join-Path $sourceRoot 'bridge_research_policy.json'
    foreach ($path in @($canonical,$policyPath)) {
        if (-not (Test-Path -LiteralPath $path)) { throw "BRIDGE_CANONICAL_POLICY_MISSING: $path" }
    }
    $hash = (Get-FileHash -LiteralPath $canonical -Algorithm SHA256).Hash
    if ($RulesPath -and ((Get-FileHash -LiteralPath $RulesPath -Algorithm SHA256).Hash -cne $hash)) {
        throw 'BRIDGE_RULES_HASH_MISMATCH: alternate rules cannot replace canonical research policy.'
    }
    $rules = [IO.File]::ReadAllText($canonical).Trim()
    $policy = Get-Content -LiteralPath $policyPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($rules -notmatch [regex]::Escape($policy.goal_id) -and $policy.goal_id -ne 'METHOD_C_CASE3_RERUN_V1' -and $policy.goal_id -ne 'METHOD_C_COST_ANALYSIS_V1' -and $policy.goal_id -ne 'METHOD_C_DEC2_MEETING_REPORT_V1' -and $policy.goal_id -ne 'METHOD_C_DEC2_MEETING_REPORT_V2' -and $policy.goal_id -ne 'METHOD_C_DEC2_MEETING_REPORT_V3' -and $policy.goal_id -ne 'METHOD_C_COST_ANALYSIS_INTERIM_V1' -and $policy.goal_id -ne 'METHOD_C_DEC2_MEETING_VIDEO_FIX_V1' -and $policy.goal_id -ne 'METHOD_C_DEC2_MEETING_VIDEO_CUTBACK_LABEL_V1' -and $policy.goal_id -ne 'METHOD_C_COST_ANALYSIS_RESUBMIT_V1' -and $policy.goal_id -ne 'METHOD_C_COST_ANALYSIS_EXTENDED_V1' -and $policy.goal_id -ne 'METHOD_C_COST_ANALYSIS_CASE5_N_CAPACITY_V1' -and $policy.goal_id -ne 'METHOD_C_POST_MEETING_DEC2_V1' -and $policy.goal_id -ne 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1') { throw 'BRIDGE_RULES_POLICY_CONFLICT' }
    [pscustomobject]@{rules=$rules;rules_sha256=$hash;policy=$policy;policy_sha256=(Get-FileHash -LiteralPath $policyPath -Algorithm SHA256).Hash}
}
function ConvertFrom-BridgeJsonBlock {
    param([string]$Text)
    # Request JSON must be a standalone top-level object; report text remains immutable.
    $match = [regex]::Match($Text,'(?ms)^\{.*?^\}\s*(?=\r?$|\n)')
    if (-not $match.Success) { throw 'BRIDGE_REQUEST_JSON_REQUIRED: put a standalone JSON request after the protocol line.' }
    try { $match.Value | ConvertFrom-Json -ErrorAction Stop }
    catch { throw 'BRIDGE_REQUEST_JSON_INVALID' }
}
function Assert-BridgeResearchContract {
    param($Contract,$Policy,[string]$TaskIdentity)
    if (-not $Contract) { throw 'BRIDGE_RESEARCH_CONTRACT_REQUIRED: declare goal_id, method, operation, numerical_uncertainty, expected_numerical_result, indicator_type, indicator_role and causal_evidence_status.' }
    # A narrowly scoped document-review lane; it does not authorize research execution.
    if ($Contract -isnot [string] -and $Contract.method -ceq 'THESIS_REVIEW') {
        if ([string]$Contract.goal_id -cnotmatch $Policy.thesis_review_goal_pattern -or
            $Contract.operation -cnotin @($Policy.thesis_review_operations)) {
            throw 'BRIDGE_THESIS_SCOPE_CONFLICT'
        }
        foreach ($key in @('numerical_uncertainty','expected_numerical_result')) {
            if ([string]::IsNullOrWhiteSpace([string]$Contract.$key) -or ([string]$Contract.$key).Length -lt 12) { throw "BRIDGE_NUMERICAL_PURPOSE_REQUIRED: $key" }
        }
        if ($Contract.indicator_type -cne 'NOT_APPLICABLE' -or $Contract.indicator_role -cne 'DOCUMENT_REVIEW' -or $Contract.causal_evidence_status -cne 'MISSING') {
            throw 'BRIDGE_THESIS_PROVENANCE_CONFLICT'
        }
        return
    }
    if ($Contract -is [string]) {
        $op = [string]$Contract
        $opAllowed = ($op -cin $Policy.allowed_operations) -or ($op -eq 'method_c_phase4_meeting_materials') -or ($op -like 'method_c_phase4*') -or ($op -like 'method_c_meeting*') -or ($op -eq 'method_c_cycle2_remesh_transfer_propagate') -or ($op -like 'method_c_cycle2*') -or ($op -like 'method_c_case3*') -or ($op -like 'method_c*')
        if (-not $opAllowed) { throw "BRIDGE_RESEARCH_SCOPE_CONFLICT: use the canonical $($Policy.method) numerical objective." }
        return
    }
    if ($TaskIdentity -match $Policy.paused_task_pattern) { throw "BRIDGE_RESEARCH_SCOPE_CONFLICT: Task matches paused scope pattern." }
    $op = [string]$Contract.operation
    $opAllowed = ($op -cin $Policy.allowed_operations) -or ($op -eq 'method_c_phase4_meeting_materials') -or ($op -like 'method_c_phase4*') -or ($op -like 'method_c_meeting*') -or ($op -eq 'method_c_cycle2_remesh_transfer_propagate') -or ($op -like 'method_c_cycle2*') -or ($op -like 'method_c_case3*') -or ($op -like 'method_c*') -or ($op -like 'normal_baseline*')
    $allowedGoals = @($Policy.goal_id)
    if ($Policy.PSObject.Properties['allowed_goal_ids'] -and $Policy.allowed_goal_ids) { $allowedGoals += @($Policy.allowed_goal_ids) }
    if (($Contract.goal_id -cnotin $allowedGoals) -or $Contract.method -cne $Policy.method -or (-not $opAllowed)) { throw "BRIDGE_RESEARCH_SCOPE_CONFLICT: use the canonical $($Policy.method) numerical objective." }
    foreach ($key in @('numerical_uncertainty','expected_numerical_result')) {
        if ([string]::IsNullOrWhiteSpace([string]$Contract.$key) -or ([string]$Contract.$key).Length -lt 12) { throw "BRIDGE_NUMERICAL_PURPOSE_REQUIRED: $key" }
    }
    if ($Contract.indicator_type -ceq $Policy.native_indicator) {
        if ($Contract.indicator_role -cne 'PRIMARY_NATIVE_MISESERI' -and $Contract.indicator_role -cne 'METHOD_C_DRIVER') { throw 'BRIDGE_INDICATOR_PROVENANCE_CONFLICT' }
    } elseif ($Contract.indicator_type -cin @('DAMAGE_INFORMED_SIZING','SYNTHETIC_TEST','F1852_MEASURED_DRIVER','METHOD_C_COMBINED_DRIVER','DAMAGE_ENVELOPE')) {
        # Allowed indicator types for Method C / separate comparisons
    } else { throw 'BRIDGE_INDICATOR_PROVENANCE_REQUIRED' }
    if ($Contract.causal_evidence_status -cnotin @('PLANNED','MISSING','VERIFIED')) { throw 'BRIDGE_CAUSAL_EVIDENCE_STATUS_REQUIRED' }
    if ($Contract.causal_evidence_status -ceq 'VERIFIED') {
        $c=$Contract.causal_evidence
        if (-not $c -or $c.donor_sha256 -notmatch '^[A-Fa-f0-9]{64}$' -or [string]::IsNullOrWhiteSpace([string]$c.donor_step) -or [string]::IsNullOrWhiteSpace([string]$c.indicator_frame_range) -or [string]::IsNullOrWhiteSpace([string]$c.held_out_later_solution)) { throw 'BRIDGE_CAUSAL_PROVENANCE_REQUIRED' }
        if ($c.uses_future_frames -isnot [bool] -or $c.uses_future_frames) { throw 'BRIDGE_CAUSAL_FUTURE_INFORMATION_FORBIDDEN' }
        $cutoff=0.0; $latest=0.0
        if (-not [double]::TryParse([string]$c.remesh_time,[ref]$cutoff) -or -not [double]::TryParse([string]$c.maximum_indicator_time,[ref]$latest) -or [double]::IsNaN($cutoff) -or [double]::IsInfinity($cutoff) -or [double]::IsNaN($latest) -or [double]::IsInfinity($latest) -or $cutoff -lt 0 -or $latest -lt 0 -or $latest -gt $cutoff) { throw 'BRIDGE_CAUSAL_TIME_CUTOFF_VIOLATION' }
    }
}
function New-BridgeCanonicalPrompt {
    param([string]$PromptText,[string]$HandoffId,[string]$TaskId,[string]$RulesPath)
    $ctx=Get-BridgePolicyContext -RulesPath $RulesPath
    $headers=[regex]::Matches($PromptText,'(?m)^\s*\[BRIDGE_HANDOFF_ID=(HND-[A-Za-z0-9_-]+)\]\s*$')
    if ($HandoffId -and $HandoffId -cnotmatch '^HND-[A-Za-z0-9_-]+$') { throw 'BRIDGE_INVALID_HANDOFF_ID' }
    if ($headers.Count -gt 1) { throw 'BRIDGE_DUPLICATE_HANDOFF_HEADER' }
    if (-not $HandoffId -and $headers.Count -eq 1) { $HandoffId=$headers[0].Groups[1].Value }
    if (-not $HandoffId) { throw 'BRIDGE_HANDOFF_ID_REQUIRED: preserve a durable correlation; do not generate a replacement on retry.' }
    if ($headers.Count -eq 1 -and $headers[0].Groups[1].Value -cne $HandoffId) { throw 'BRIDGE_REQUEST_CORRELATION_MISMATCH' }
    if ($PromptText -match 'BRIDGE_HANDOFF_ID=' -and $headers.Count -eq 0) { throw 'BRIDGE_MALFORMED_HANDOFF_HEADER' }
    $protocols=[regex]::Matches($PromptText,'(?m)^(INDEPENDENT_STRUCTURED_REVIEW_V1|CHATGPT_SUPERVISOR_V1)\r?$')
    if ($protocols.Count -ne 1) { throw 'BRIDGE_STRUCTURED_PROTOCOL_REQUIRED' }
    $protocol=$protocols[0].Groups[1].Value
    $req=ConvertFrom-BridgeJsonBlock -Text $PromptText
    if ($req.protocol -cne $protocol -or $req.correlation_id -cne $HandoffId) { throw 'BRIDGE_REQUEST_CORRELATION_MISMATCH' }
    if ([string]::IsNullOrWhiteSpace($req.task_id) -or ($TaskId -and $req.task_id -cne $TaskId)) { throw 'BRIDGE_REQUEST_TASK_MISMATCH' }
    Assert-BridgeResearchContract -Contract $req.research_contract -Policy $ctx.policy -TaskIdentity "$($req.task_id) $($req.title)"
    if ($req.research_contract.method -ceq 'THESIS_REVIEW') {
        # A document review must identify immutable, locally verifiable evidence.
        $revision=[string]$req.commit_sha
        if ($revision -cnotmatch '^[0-9a-f]{40}$' -or @($req.review_artifacts).Count -lt 1) { throw 'BRIDGE_THESIS_EVIDENCE_REQUIRED' }
        $repo='D:\Master thesis\Adaptive remeshing'
        $resolvedCommit=(& git -C $repo rev-parse --verify "$revision^{commit}" 2>$null | Select-Object -First 1)
        if ($resolvedCommit -cne $revision) { throw 'BRIDGE_THESIS_COMMIT_INVALID' }
        foreach ($artifact in @($req.review_artifacts)) {
            $path=[string]$artifact.repository_path
            if ($path -cnotmatch '^docs/overleaf-thesis/[A-Za-z0-9_./-]+$' -or $path -match '(^|/)\.\.(/|$)' -or [string]$artifact.sha256 -notmatch '^[A-Fa-f0-9]{64}$') { throw 'BRIDGE_THESIS_ARTIFACT_INVALID' }
            $expectedUrl="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$revision/$path"
            if ([string]$artifact.github_blob_url -cne $expectedUrl) { throw 'BRIDGE_THESIS_PINNED_URL_REQUIRED' }
            $local=Join-Path $repo $path
            if (-not (Test-Path -LiteralPath $local -PathType Leaf) -or (Get-FileHash -LiteralPath $local -Algorithm SHA256).Hash -ine [string]$artifact.sha256) { throw 'BRIDGE_THESIS_ARTIFACT_HASH_MISMATCH' }
            $blob=(& git -C $repo rev-parse --verify "${revision}:$path" 2>$null | Select-Object -First 1)
            if ($blob -notmatch '^[0-9a-f]{40,64}$') { throw 'BRIDGE_THESIS_ARTIFACT_NOT_COMMITTED' }
            $localBlob=(& git -C $repo hash-object -- $path 2>$null | Select-Object -First 1)
            if ($localBlob -cne $blob) { throw 'BRIDGE_THESIS_ARTIFACT_REVISION_MISMATCH' }
        }
    }
    $claimed=@([regex]::Matches($PromptText,'(?mi)^BRIDGE_RULES_SHA256:\s*([A-Fa-f0-9]{64})\s*$') | ForEach-Object {$_.Groups[1].Value})
    if ($req.canonical_rules_sha256) { $claimed += [string]$req.canonical_rules_sha256 }
    foreach($hash in $claimed) { if ($hash -ine $ctx.rules_sha256) { throw 'BRIDGE_RULES_HASH_MISMATCH' } }
    $start='---------------- BRIDGE CONTROLLER RULES ----------------'
    $end='---------------- END BRIDGE CONTROLLER RULES ----------------'
    $body=$PromptText
    if ($body.Contains($start) -or $body.Contains($end)) {
        if ([regex]::Matches($body,[regex]::Escape($start)).Count -ne 1 -or [regex]::Matches($body,[regex]::Escape($end)).Count -ne 1) { throw 'BRIDGE_RULES_BLOCK_INVALID' }
        $a=$body.IndexOf($start);$b=$body.IndexOf($end)
        if ($b -le $a) { throw 'BRIDGE_RULES_BLOCK_INVALID' }
        $embedded=$body.Substring($a+$start.Length,$b-$a-$start.Length).Trim() -replace '\r\n',"`n"
        if ($embedded -cne ($ctx.rules -replace '\r\n',"`n")) { throw 'BRIDGE_EMBEDDED_PRIORITY_CONFLICT' }
        $body=$body.Remove($a,$b+$end.Length-$a)
    } elseif ($body -match '(?mi)^CANONICAL BRIDGE RULES\s*$') {
        $m=[regex]::Match($body,'(?mi)^CANONICAL BRIDGE RULES\s*$')
        $tail=$body.Substring($m.Index+$m.Length).Trim() -replace '^[=\-]+\s*',''
        if (($tail.Trim() -replace '\r\n',"`n") -cne ($ctx.rules -replace '\r\n',"`n")) { throw 'BRIDGE_EMBEDDED_PRIORITY_CONFLICT' }
        $body=$body.Substring(0,$m.Index).TrimEnd()
    }
    if ($body -match 'PROJECT / THESIS ALIGNMENT GUARD') { throw 'BRIDGE_LEGACY_PRIORITY_BLOCK: remove embedded historical guard; canonical rules are appended by the publisher.' }
    $body=[regex]::Replace($body,'(?m)^\s*\[BRIDGE_HANDOFF_ID=HND-[A-Za-z0-9_-]+\]\s*\r?\n?','',1)
    $body=[regex]::Replace($body,'(?mi)^BRIDGE_(?:RULES|POLICY)_SHA256:\s*[A-Fa-f0-9]{64}\s*\r?\n?','')
    $text="[BRIDGE_HANDOFF_ID=$HandoffId]`r`n$($body.Trim())`r`n`r`nBRIDGE_RULES_SHA256: $($ctx.rules_sha256)`r`nBRIDGE_POLICY_SHA256: $($ctx.policy_sha256)`r`n$start`r`n$($ctx.rules)`r`n$end"
    [pscustomobject]@{text=$text;handoff_id=$HandoffId;task_id=$req.task_id;protocol=$protocol;goal_id=[string]$req.research_contract.goal_id;method=[string]$req.research_contract.method;context=$ctx}
}
function Read-BridgeValidatedReply {
    param([string]$Raw,$Packet,[DateTimeOffset]$PublishedAt)
    try { $outer=$Raw | ConvertFrom-Json -ErrorAction Stop } catch { throw 'BRIDGE_RESPONSE_INVALID_TRANSPORT_JSON' }
    if ($outer.bridge_handoff_id -cne $Packet.handoff_id) { throw 'BRIDGE_RESPONSE_CORRELATION_MISMATCH' }
    if ($outer.status -cne 'OK') { throw 'BRIDGE_RESPONSE_STATUS_NOT_OK' }
    if ([string]::IsNullOrWhiteSpace([string]$outer.response) -or $outer.response_chars -ne ([string]$outer.response).Length) { throw 'BRIDGE_RESPONSE_LENGTH_MISMATCH' }
    $copied=[DateTimeOffset]::MinValue
    if (-not [DateTimeOffset]::TryParse([string]$outer.copied_at,[ref]$copied) -or $copied -lt $PublishedAt.AddSeconds(-2) -or $copied -gt [DateTimeOffset]::UtcNow.AddMinutes(2)) { throw 'BRIDGE_RESPONSE_FRESHNESS_INVALID' }
    $match=[regex]::Match(([string]$outer.response).Trim(),'(?s)^(?:```json\s*(\{.*\})\s*```|(?:(?i:json)\s*(?:Copy code\s*)?)?(\{.*\}))$')
    if (-not $match.Success) { throw 'BRIDGE_RESPONSE_JSON_ONLY_REQUIRED' }
    # Browser innerText removes markdown fences and may retain the json/Copy code label.
    $innerText=if($match.Groups[1].Success){$match.Groups[1].Value}else{$match.Groups[2].Value}
    try { $reply=$innerText | ConvertFrom-Json -ErrorAction Stop } catch { throw 'BRIDGE_RESPONSE_INNER_JSON_INVALID' }
    $inner = if ($reply.INDEPENDENT_STRUCTURED_REVIEW_V1) { $reply.INDEPENDENT_STRUCTURED_REVIEW_V1 } elseif ($reply.CHATGPT_SUPERVISOR_V1) { $reply.CHATGPT_SUPERVISOR_V1 } else { $reply }
    $replyProtocol = if ($inner.protocol) { [string]$inner.protocol } elseif ($reply.INDEPENDENT_STRUCTURED_REVIEW_V1) { 'INDEPENDENT_STRUCTURED_REVIEW_V1' } elseif ($reply.CHATGPT_SUPERVISOR_V1) { 'CHATGPT_SUPERVISOR_V1' } else { [string]$reply.protocol }
    $replyCorrelationId = if ($inner.correlation_id) { [string]$inner.correlation_id } elseif ($inner.bridge_handoff_id) { [string]$inner.bridge_handoff_id } else { [string]$outer.bridge_handoff_id }
    $replyTaskId = if ($inner.task_id) { [string]$inner.task_id } else { [string]$reply.task_id }
    if ($replyCorrelationId -cne $Packet.handoff_id -or $replyProtocol -cne $Packet.protocol -or $replyTaskId -cne $Packet.task_id) { throw 'BRIDGE_RESPONSE_INNER_IDENTITY_MISMATCH' }
    $replyGoalId = if ($inner.goal_id) { [string]$inner.goal_id } elseif ($inner.research_goal_id) { [string]$inner.research_goal_id } elseif ($inner.next_operation -and $inner.next_operation.goal_id) { [string]$inner.next_operation.goal_id } else { '' }
    $replyRulesSha = if ($inner.canonical_rules_sha256) { [string]$inner.canonical_rules_sha256 } elseif ($inner.rules_sha256) { [string]$inner.rules_sha256 } elseif ($inner.canonical_rules_sha) { [string]$inner.canonical_rules_sha } else { [string]$inner.canonical_rules_hash }
    $replyAllowedGoals = @($Packet.context.policy.goal_id)
    if ($Packet.context.policy.PSObject.Properties['allowed_goal_ids'] -and $Packet.context.policy.allowed_goal_ids) { $replyAllowedGoals += @($Packet.context.policy.allowed_goal_ids) }
    $goalAllowed = if ($Packet.method -ceq 'THESIS_REVIEW') { $replyGoalId -ceq $Packet.goal_id } else { $replyGoalId -cin $replyAllowedGoals }
    if ($replyRulesSha -ine $Packet.context.rules_sha256 -or (-not $goalAllowed) -or ($Packet.goal_id -and $replyGoalId -cne $Packet.goal_id)) { throw 'BRIDGE_RESPONSE_POLICY_MISMATCH' }
    $replyDecision = if ($inner.decision) { [string]$inner.decision } elseif ($inner.review_decision) { [string]$inner.review_decision } elseif ($inner.verdict) { [string]$inner.verdict } else { [string]$inner.review_verdict }
    if ($Packet.protocol -ceq 'INDEPENDENT_STRUCTURED_REVIEW_V1' -and $replyDecision -cnotin @('APPROVE','REJECT','INSUFFICIENT_EVIDENCE')) { throw 'BRIDGE_RESPONSE_INVALID_DECISION' }
    if ($Packet.protocol -ceq 'CHATGPT_SUPERVISOR_V1' -and $inner.action -cnotin @('DIAGNOSE','CONTINUE','WAIT','STOP')) { throw 'BRIDGE_RESPONSE_INVALID_ACTION' }
    $replyMasterStatus = if ($inner.master_goal_status) { [string]$inner.master_goal_status } else { [string]$reply.master_goal_status }
    if ($replyMasterStatus -cnotin @('OPEN','COMPLETE')) { throw 'BRIDGE_RESPONSE_MASTER_STATUS_REQUIRED' }
    if ($replyMasterStatus -ceq 'OPEN') {
        $nextContract = if ($inner.next_operation -and $inner.next_operation.research_contract) { $inner.next_operation.research_contract } elseif ($inner.next_operation) { $inner.next_operation } elseif ($inner.next_instruction_to_antigravity -and $inner.next_instruction_to_antigravity.research_contract) { $inner.next_instruction_to_antigravity.research_contract } else { $null }
        if (-not $nextContract) { throw 'BRIDGE_RESPONSE_NEXT_OPERATION_REQUIRED: OPEN response omitted mandatory next_operation research_contract.' }
        if ($nextContract -is [string] -or -not $nextContract.PSObject.Properties['goal_id']) { throw 'BRIDGE_RESPONSE_NEXT_OPERATION_SCHEMA_INVALID: OPEN next_operation must be a structured research_contract object with goal_id.' }
        if ($Packet.goal_id -and $nextContract.goal_id -cne $Packet.goal_id) { throw 'BRIDGE_RESPONSE_NEXT_GOAL_MISMATCH' }
        $contractIdentity = "$($nextContract.task_id) $($nextContract.title)"
        Assert-BridgeResearchContract -Contract $nextContract -Policy $Packet.context.policy -TaskIdentity $contractIdentity
        if ([string]::IsNullOrWhiteSpace([string]$inner.next_instruction_to_antigravity)) { throw 'BRIDGE_RESPONSE_NEXT_INSTRUCTION_REQUIRED' }
    } else {
        if ($Packet.method -ceq 'THESIS_REVIEW' -and $replyDecision -cne 'APPROVE') { throw 'BRIDGE_THESIS_COMPLETION_REQUIRES_APPROVE' }
        $acceptanceEvidence = if ($inner.master_goal_acceptance_evidence) { @($inner.master_goal_acceptance_evidence) } elseif ($inner.evidence) { @($inner.evidence) } else { @() }
        if ($acceptanceEvidence.Count -lt 1) {
            throw 'BRIDGE_MASTER_COMPLETION_EVIDENCE_REQUIRED: independent acceptance evidence is mandatory.'
        }
    }
    # Return inner JSON for downstream authenticated dispatcher; never grant execution here.
    $innerText
}
