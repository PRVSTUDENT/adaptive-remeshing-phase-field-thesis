$ErrorActionPreference = 'Stop'
$repo = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
. (Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1')
. (Join-Path $repo '.agents/scripts/Bridge-ResearchContract.ps1')
$ctx = Get-BridgePolicyContext
$id = 'HND-TEST-THESIS-REVIEW-001'
$task = 'THESIS-CHAPTER3-METHODA-V1'
$goal = 'THESIS_CHAPTER3_METHODA_V1'
function Contract {
    [ordered]@{ goal_id=$goal; method='THESIS_REVIEW'; operation='thesis_chapter_review'; numerical_uncertainty='Reported benchmark values and error-indicator provenance require independent checking.'; expected_numerical_result='Verify reported values against cited committed evidence without running simulations.'; indicator_type='NOT_APPLICABLE'; indicator_role='DOCUMENT_REVIEW'; causal_evidence_status='MISSING' }
}
function Request($contract=(Contract)) {
    $revision=(& git -C $repo rev-parse HEAD).Trim()
    $path='docs/overleaf-thesis/method-a.tex'
    $artifact=[ordered]@{repository_path=$path;sha256=(Get-FileHash (Join-Path $repo $path) -Algorithm SHA256).Hash;github_blob_url="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/$revision/$path"}
    $r=[ordered]@{protocol='INDEPENDENT_STRUCTURED_REVIEW_V1';correlation_id=$id;task_id=$task;title='Chapter 3 document review';research_contract=$contract;commit_sha=$revision;review_artifacts=@($artifact)}
    "INDEPENDENT_STRUCTURED_REVIEW_V1`n"+($r|ConvertTo-Json -Depth 10)
}
function MustFail([scriptblock]$action,[string]$expected) {
    $err=''; try { & $action | Out-Null } catch { $err=$_.Exception.Message }
    if ($err -notmatch [regex]::Escape($expected)) { throw "Expected $expected; got $err" }
    Write-Output "PASS $expected"
}
$packet=New-BridgeCanonicalPrompt -PromptText (Request) -HandoffId $id -TaskId $task
if (-not $packet.text.StartsWith("[BRIDGE_HANDOFF_ID=$id]")) { throw 'Header missing' }
if ($packet.goal_id -cne $goal) { throw 'Wrong packet goal' }
if ([regex]::Matches($packet.text,'(?m)^\s*\[BRIDGE_HANDOFF_ID=(HND-[A-Za-z0-9_-]+)\]\s*$').Count -ne 1) { throw 'Header count' }
Write-Output 'PASS canonical thesis packet'
$c=Contract; $c.goal_id='THESIS_CHAPTER2_THEORY_V1'
if ((New-BridgeCanonicalPrompt (Request $c) $id).goal_id -cne $c.goal_id) { throw 'Future thesis review lane unavailable' }
Write-Output 'PASS future thesis document reviews remain supported'
$bad=(Request).Replace('docs/overleaf-thesis/method-a.tex','docs/overleaf-thesis/missing.tex')
MustFail { New-BridgeCanonicalPrompt $bad $id } 'BRIDGE_THESIS_ARTIFACT_HASH_MISMATCH'
$bad=(Request).Replace('https://github.com/PRVSTUDENT','https://invalid.example/PRVSTUDENT')
MustFail { New-BridgeCanonicalPrompt $bad $id } 'BRIDGE_THESIS_PINNED_URL_REQUIRED'
$c=Contract; $c.goal_id='UNAUTHORIZED_SCIENCE_V1'; MustFail { New-BridgeCanonicalPrompt (Request $c) $id } 'BRIDGE_THESIS_SCOPE_CONFLICT'
$c=Contract; $c.operation='execute_solver'; MustFail { New-BridgeCanonicalPrompt (Request $c) $id } 'BRIDGE_THESIS_SCOPE_CONFLICT'
$c=Contract; $c.indicator_type='NATIVE_ABAQUS_STRESS_RECOVERY_ERROR'; MustFail { New-BridgeCanonicalPrompt (Request $c) $id } 'BRIDGE_THESIS_PROVENANCE_CONFLICT'
$c=Contract; $c.method='METHOD_C'; MustFail { New-BridgeCanonicalPrompt (Request $c) $id } 'BRIDGE_RESEARCH_SCOPE_CONFLICT'
function Response($inner) {
    $body='```json'+"`n"+($inner|ConvertTo-Json -Depth 15)+"`n"+'```'
    [ordered]@{bridge_handoff_id=$id;status='OK';copied_at=[DateTimeOffset]::UtcNow.ToString('o');response_chars=$body.Length;response=$body}|ConvertTo-Json -Depth 20
}
function Inner {
    [ordered]@{protocol=$packet.protocol;correlation_id=$id;task_id=$task;goal_id=$goal;canonical_rules_sha256=$ctx.rules_sha256;decision='INSUFFICIENT_EVIDENCE';master_goal_status='OPEN';next_operation=(Contract);next_instruction_to_antigravity='Review the stated source evidence and correct unsupported chapter claims.'}
}
$at=[DateTimeOffset]::UtcNow.AddSeconds(-1)
$reply=Read-BridgeValidatedReply -Raw (Response (Inner)) -Packet $packet -PublishedAt $at
if (($reply|ConvertFrom-Json).decision -cne 'INSUFFICIENT_EVIDENCE') { throw 'Reply did not unwrap' }
Write-Output 'PASS validated OPEN reply'
$i=Inner; $i.goal_id=$ctx.policy.goal_id; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_POLICY_MISMATCH'
$i=Inner; $i.task_id=''; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_INNER_IDENTITY_MISMATCH'
$i=Inner; $i.next_operation.goal_id=$ctx.policy.goal_id; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_NEXT_GOAL_MISMATCH'
$i=Inner; $i.Remove('next_operation'); MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_NEXT_OPERATION_REQUIRED'
$i=Inner; $i.next_operation='thesis_chapter_correction'; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_NEXT_OPERATION_SCHEMA_INVALID'
$i=Inner; $i.next_operation=@{method='THESIS_REVIEW'}; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_RESPONSE_NEXT_OPERATION_SCHEMA_INVALID'
$i=Inner; $i.next_operation=[ordered]@{research_contract=(Contract)}; $nestedReply=Read-BridgeValidatedReply (Response $i) $packet $at
if ((($nestedReply|ConvertFrom-Json).next_operation.research_contract.goal_id) -cne $goal) { throw 'Nested next_operation.research_contract failed' }
Write-Output 'PASS OPEN next_operation presence, schema, and nested research_contract checks'
if ($ctx.policy.thesis_review_goal_ids -notcontains 'THESIS_THREE_WAY_REVIEW_V1' -or $ctx.policy.thesis_review_goal_ids -notcontains 'THESIS_FULL_REVIEW_V1') { throw 'Policy missing thesis review goal ids' }
if (-not $ctx.rules.Contains('THESIS_FULL_REVIEW_V1') -or -not $ctx.rules.Contains('top-level next_operation')) { throw 'Rules missing full-thesis routing and mandatory OPEN next_operation guidance' }
Write-Output 'PASS policy v20 and canonical rules include THESIS_THREE_WAY_REVIEW_V1 / THESIS_FULL_REVIEW_V1 and mandatory OPEN next_operation'
$i=Inner; $i.master_goal_status='COMPLETE'; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_THESIS_COMPLETION_REQUIRES_APPROVE'
$i.decision='APPROVE'; MustFail { Read-BridgeValidatedReply (Response $i) $packet $at } 'BRIDGE_MASTER_COMPLETION_EVIDENCE_REQUIRED'
$wrapper=[IO.File]::ReadAllText((Join-Path $repo '.agents/scripts/Invoke-ChatGPTBridge.ps1'))
if ($wrapper.IndexOf('# BEGIN PAD_SINGLE_RUNTIME_GUARD') -ge $wrapper.IndexOf('# --- 5. Atomic Plain-Text Request Creation ---')) { throw 'PAD guard must run before publication' }
Write-Output 'PASS PAD singleton is checked before publication'
$dir=Join-Path $env:TEMP ('bridge-thesis-resume-test-'+[guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory((Join-Path $dir 'archive'))
$ready=Join-Path $dir 'bridge_request.ready'
$original=Request
$assembled=(New-BridgeCanonicalPrompt -PromptText $original -HandoffId $id -TaskId $task).text
[IO.File]::WriteAllText($ready,$assembled,[Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $dir "archive/request_fixture_$id.txt"),$assembled,[Text.UTF8Encoding]::new($false))
MustFail { Invoke-ChatGPTBridge -PromptText $original -HandoffId $id -TaskId $task -BridgeDir $dir -Resume -TimeoutMinutes 0 } 'Bridge resume timeout'
if (-not (Test-Path $ready)) { throw 'Resume timeout must preserve original request' }
$badInner=Inner; $badInner.correlation_id='HND-OTHER'
[IO.File]::WriteAllText((Join-Path $dir 'bridge_response.ready'),(Response $badInner),[Text.UTF8Encoding]::new($false))
MustFail { Invoke-ChatGPTBridge -PromptText $original -HandoffId $id -TaskId $task -BridgeDir $dir -Resume -TimeoutMinutes 0 } 'BRIDGE_RESPONSE_INNER_IDENTITY_MISMATCH'
if (-not ((Test-Path $ready) -and (Test-Path (Join-Path $dir 'bridge_response.ready')))) { throw 'Rejected reply must be preserved' }
[IO.File]::WriteAllText((Join-Path $dir 'bridge_response.ready'),(Response (Inner)),[Text.UTF8Encoding]::new($false))
$validated=Invoke-ChatGPTBridge -PromptText $original -HandoffId $id -TaskId $task -BridgeDir $dir -Resume -TimeoutMinutes 0
if (($validated|ConvertFrom-Json).correlation_id -cne $id -or (Test-Path $ready)) { throw 'Valid resume failed' }
Write-Output 'PASS original transaction resumes without republication; invalid evidence remains preserved'
[IO.File]::WriteAllText((Join-Path $dir 'bridge_response.ready'),(Response (Inner)),[Text.UTF8Encoding]::new($false))
$validated=Invoke-ChatGPTBridge -PromptText $original -HandoffId $id -TaskId $task -BridgeDir $dir -Resume -TimeoutMinutes 0
if (($validated|ConvertFrom-Json).correlation_id -cne $id -or (Test-Path (Join-Path $dir 'bridge_response.ready'))) { throw 'Consumed-request resume failed' }
Write-Output 'PASS response resumes against archived request after PAD consumes ready file'
Write-Output 'ALL THESIS BRIDGE TESTS PASS'
