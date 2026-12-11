# test_mode1_local_stageab.ps1
#
# Focused synthetic verification of scripts/validation/Invoke-Mode1LocalStageAB.ps1
# under review HND-METHODC-CASE3-LOCAL-STAGEAB-RELEASE-20261211-006 (operation
# METHOD-C-CASE3-MINIMAL-LOCAL-EXECUTION-BINDING-20261211-006).
#
# SYNTHETIC ONLY: no physical model, no Abaqus, no PBS, no numerical solver import.
# The authorization gate is exercised with a THROWAWAY test-local Ed25519 keypair and
# a real signed receipt produced through the existing dispatcher module
# (scripts/controller/review_dispatcher.py packet/canonical) in a scratch workspace.
# The wrapper still performs the full Ed25519 signature + fingerprint verification
# against the workspace public key; nothing here bypasses physical authorization.
# The real bridge public key is never read or used.
#
# Covers the mandatory synthetic wrapper checks:
#   1  missing / mismatched / not-approved authorization rejects launch
#   2  expired authorization rejects launch
#   3  existing reservation or output directory rejects duplicate launch
#   4  valid attempt creates exclusive output dir + durable reservation before launch
#   5  timeout terminates the owned process and its synthetic descendants
#   6  launch interruption preserves failure evidence and never authenticates
#   7  changed immutable input / runtime source prevents a successful result
#   8  nonzero exit / missing / malformed / hash-mismatch cannot authenticate PASS
#   9  exit 0 with nonpassing scientific status remains nonpassing
#  10  terminal evidence records exit, elapsed, stop reason, before/after auth
$ErrorActionPreference = 'Stop'

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$wrapperPath = Join-Path $root 'scripts\validation\Invoke-Mode1LocalStageAB.ps1'
$dispatcherSrc = Join-Path $root 'scripts\controller\review_dispatcher.py'
. $wrapperPath

# Prefer the verified local interpreter; fall back to PATH-resolved python.
$knownPython = 'C:\Users\pruth\AppData\Local\Programs\Python\Python313\python.exe'
if (Test-Path -LiteralPath $knownPython) { $python = $knownPython }
else { $python = (Get-Command python -ErrorAction SilentlyContinue).Source }
if (-not $python -or -not (Test-Path -LiteralPath $python)) { throw "python executable not found: $python" }

$powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
$op = 'localstage_op_0001'
$commit = '1111111111111111111111111111111111111111'

$tmpRoot = Join-Path $env:TEMP ('mode1stgab-' + [guid]::NewGuid().ToString('N'))
$keyDir = Join-Path $tmpRoot 'keys'
$binDir = Join-Path $tmpRoot 'bin'
$checkout = Join-Path $tmpRoot 'checkout'
New-Item -ItemType Directory -Path $keyDir -Force | Out-Null
New-Item -ItemType Directory -Path $binDir -Force | Out-Null
New-Item -ItemType Directory -Path $checkout -Force | Out-Null
$pubKey = Join-Path $keyDir 'public.pem'
$privKey = Join-Path $keyDir 'private.pem'

function Write-Text([string]$path, [string]$content) {
    [System.IO.File]::WriteAllText($path, $content, [System.Text.UTF8Encoding]::new($false))
}
function Assert([bool]$cond, [string]$msg) {
    if (-not $cond) { throw "ASSERT FAILED: $msg" }
}

# --- throwaway Ed25519 keypair (never the real bridge key) ---------------------------
Write-Text (Join-Path $tmpRoot 'gen_keys.py') @'
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
k = Ed25519PrivateKey.generate()
pub = k.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
priv = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
open(sys.argv[1], 'wb').write(pub)
open(sys.argv[2], 'wb').write(priv)
print('KEYS_OK')
'@
& $python (Join-Path $tmpRoot 'gen_keys.py') $pubKey $privKey | Out-Null
if ($LASTEXITCODE -ne 0) { throw "gen_keys.py failed: exit $LASTEXITCODE" }
Assert (Test-Path -LiteralPath $pubKey) 'test public key generated'
Assert (Test-Path -LiteralPath $privKey) 'test private key generated'

# --- signed receipt generator (uses the real dispatcher packet/canonical) ------------
Write-Text (Join-Path $tmpRoot 'gen_receipt.py') @'
import sys, base64
from pathlib import Path
from cryptography.hazmat.primitives.serialization import load_pem_private_key

ws = Path(sys.argv[1]); op = sys.argv[2]; priv = Path(sys.argv[3]); mode = sys.argv[4]
sys.path.insert(0, str(ws))
from scripts.controller.review_dispatcher import packet, canonical, sha, atomic

body = packet(ws, op)
manifest_key = sha(ws / body['definition']['manifest']).lower()
decision = {
    'reviewer': 'ChatGPT-independent-review',
    'author': body['definition'].get('author', ''),
    'correlation_id': 'HND-TEST-a1b2c3d4e5f6a7b8',
    'operation_id': op,
    'fingerprint': body['fingerprint'],
    'reviewed_hashes': body['hashes'],
    'decision': 'APPROVE',
    'rationale': 'synthetic wrapper-test fixture',
    'assistant_message_id': 'msg-synthetic-1',
    'conversation_url': 'https://chatgpt.com/c/test-123',
    'approval_scope': 'SYNTHETIC_TEST_ONLY',
    'action': 'DIAGNOSE',
    'master_goal_status': 'OPEN',
}
if mode == 'reject':
    decision['decision'] = 'REJECT'
elif mode == 'mismatch':
    decision['operation_id'] = 'other_operation_xyz'

key = load_pem_private_key(priv.read_bytes(), password=None)
receipt = {'decision': decision, 'signature': base64.b64encode(key.sign(canonical(decision))).decode()}
if mode == 'none':
    print('NO_STATE')
else:
    state_dir = ws / 'project_coordination' / 'review_dispatch'
    state_dir.mkdir(parents=True, exist_ok=True)
    state_path = state_dir / (op + '-' + manifest_key + '.json')
    state = {'operation_id': op, 'status': 'REVIEWED', 'transitions': ['REVIEWED'],
             'fingerprint': body['fingerprint'], 'correlation_id': decision['correlation_id'],
             'review': receipt}
    atomic(state_path, state)
    print('STATE=' + str(state_path))
print('FINGERPRINT=' + body['fingerprint'])
'@

function New-SyntheticWorkspace([string]$mode) {
    $ws = Join-Path $tmpRoot ('ws-' + $mode + '-' + [guid]::NewGuid().ToString('N'))
    $sc = Join-Path $ws 'scripts\controller'; New-Item -ItemType Directory -Path $sc -Force | Out-Null
    Copy-Item -LiteralPath $dispatcherSrc -Destination (Join-Path $sc 'review_dispatcher.py')
    $cfg = Join-Path $ws 'configs\controller'; New-Item -ItemType Directory -Path $cfg -Force | Out-Null
    Copy-Item -LiteralPath $pubKey -Destination (Join-Path $cfg 'review_bridge_public.pem')
    $od = Join-Path $ws 'project_coordination\operation_definitions'; New-Item -ItemType Directory -Path $od -Force | Out-Null
    $md = Join-Path $ws 'project_coordination\manifests'; New-Item -ItemType Directory -Path $md -Force | Out-Null
    Write-Text (Join-Path $od ($op + '.json')) (@{
        operation_id = $op; author = 'test-synthetic-author'; commit_sha = $commit
        manifest = ('project_coordination/manifests/' + $op + '.json'); evidence_sources = @{}
        source_differences = 'synthetic fixture'
    } | ConvertTo-Json)
    Write-Text (Join-Path $md ($op + '.json')) (@{ files = @{}; runtime_source_hashes = @{}; note = 'synthetic fixture' } | ConvertTo-Json)
    & $python (Join-Path $tmpRoot 'gen_receipt.py') $ws $op $privKey $mode | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "gen_receipt.py failed ($mode): exit $LASTEXITCODE" }
    return $ws
}

# --- synthetic child processes (harmless; only write files / sleep / exit) ------------
Write-Text (Join-Path $binDir 'child_pass.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$dirExists = (Test-Path -LiteralPath $out -PathType Container)
[System.IO.File]::WriteAllText((Join-Path $out 'child_started_marker.txt'), ("dir_exists=" + $dirExists), [System.Text.UTF8Encoding]::new($false))
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'; immutable_inputs_unchanged_final = $true }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $out 'result.json')).Hash.ToLower()
$man = @{ evidence_json_sha256 = $h; status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_status_nonpass.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$ev = @{ status = 'JACOBIAN_VERIFICATION_INCONCLUSIVE'; immutable_inputs_unchanged_final = $true }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $out 'result.json')).Hash.ToLower()
$man = @{ evidence_json_sha256 = $h; status = 'JACOBIAN_VERIFICATION_INCONCLUSIVE' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_malformed.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), 'this is not json', [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_missing.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
[System.IO.File]::WriteAllText((Join-Path $out 'child_ran.txt'), 'ran', [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_nonzero.ps1') @'
exit 7
'@

Write-Text (Join-Path $binDir 'child_hash_mismatch.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'; immutable_inputs_unchanged_final = $true }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$man = @{ evidence_json_sha256 = ('0' * 64); status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_timeout.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$desc = Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList @('-NoProfile','-Command','Start-Sleep -Seconds 300') -WindowStyle Hidden -PassThru
[System.IO.File]::WriteAllText((Join-Path $out 'pids.txt'), ("parent=" + $PID + "`r`ndescendant=" + $desc.Id), [System.Text.UTF8Encoding]::new($false))
Start-Sleep -Seconds 300
exit 0
'@

Write-Text (Join-Path $binDir 'child_mutate.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
Add-Content -LiteralPath $env:TEST_WITNESS -Value 'mutated' -Encoding ASCII
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'; immutable_inputs_unchanged_final = $true }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $out 'result.json')).Hash.ToLower()
$man = @{ evidence_json_sha256 = $h; status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_no_manifest.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'; immutable_inputs_unchanged_final = $true }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_imm_missing.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $out 'result.json')).Hash.ToLower()
$man = @{ evidence_json_sha256 = $h; status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

Write-Text (Join-Path $binDir 'child_imm_string.ps1') @'
$out = $env:MODE1_OUTPUT_DIR
$ev = @{ status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'; immutable_inputs_unchanged_final = 'true' }
[System.IO.File]::WriteAllText((Join-Path $out 'result.json'), ($ev | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
$h = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $out 'result.json')).Hash.ToLower()
$man = @{ evidence_json_sha256 = $h; status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW' }
[System.IO.File]::WriteAllText((Join-Path $out 'result_manifest.json'), ($man | ConvertTo-Json), [System.Text.UTF8Encoding]::new($false))
exit 0
'@

# --- immutable input + witness fixtures ----------------------------------------------
$immA = Join-Path $checkout 'imm_input_a.txt'
$immB = Join-Path $checkout 'imm_input_b.txt'
$witness = Join-Path $checkout 'witness.txt'
Write-Text $immA 'immutable-content-a'
Write-Text $immB 'immutable-content-b'
Write-Text $witness 'witness-original-content'
$immAHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $immA).Hash
$immBHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $immB).Hash
$immStd = @(
    @{ Name = 'imm_a'; Path = $immA; Sha256 = $immAHash },
    @{ Name = 'imm_b'; Path = $immB; Sha256 = $immBHash }
)

function Invoke-Test([string]$ws, [string]$attempt, [string]$outDir, [string]$childName,
                     [object[]]$immutable = @(), [string[]]$witness = @(), [hashtable]$extra = @{}) {
    $p = @{
        AttemptId = $attempt
        OperationId = $op
        SourceCommit = $commit
        OutputDirectory = $outDir
        FilePath = $powershell
        ArgumentList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $binDir $childName))
        Workspace = $ws
        WorkingDirectory = $binDir
        PythonPath = $python
        ImmutableBindings = $immutable
        WitnessPaths = $witness
    }
    foreach ($k in $extra.Keys) { $p[$k] = $extra[$k] }
    return Invoke-Mode1LocalStageAB @p
}

$passCount = 0
try {
    $wsNone = New-SyntheticWorkspace 'none'
    $wsReject = New-SyntheticWorkspace 'reject'
    $wsMismatch = New-SyntheticWorkspace 'mismatch'
    $wsValid = New-SyntheticWorkspace 'valid'

    # ---- Check 1: missing / mismatched / not-approved authorization ------------------
    $r = Invoke-Test -ws $wsNone -attempt ('A1N-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1'
    Assert (-not $r.binding_authenticated) '1a: missing authorization must not authenticate'
    Assert ($r.stage -eq 'AUTHORIZATION') '1a: stage'
    Assert ($r.failure_reason -eq 'AUTHORIZATION_MISSING_OR_STALE') ('1a: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsReject -attempt ('A1R-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1'
    Assert (-not $r.binding_authenticated) '1b: REJECT must not authenticate'
    Assert ($r.failure_reason -eq 'AUTHORIZATION_NOT_APPROVED') ('1b: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsMismatch -attempt ('A1M-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1'
    Assert (-not $r.binding_authenticated) '1c: mismatched authorization must not authenticate'
    Assert ($r.failure_reason -eq 'AUTHORIZATION_UNTRUSTED') ('1c: reason=' + $r.failure_reason)
    $passCount += 3

    # ---- Check 2: expired authorization ---------------------------------------------
    $r = Invoke-Test -ws $wsValid -attempt ('A2E-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -extra @{ AuthorizationExpiryUtc = '2000-01-01T00:00:00Z' }
    Assert (-not $r.binding_authenticated) '2: expired authorization must not authenticate'
    Assert ($r.failure_reason -eq 'AUTHORIZATION_EXPIRED') ('2: reason=' + $r.failure_reason)
    $passCount += 1

    # ---- Check 3: existing reservation / output directory (duplicate launch) ---------
    $a3 = 'A3R-' + [guid]::NewGuid().ToString('N')
    $resDir = Join-Path $wsValid 'project_coordination\local_execution'
    New-Item -ItemType Directory -Path $resDir -Force | Out-Null
    Write-Text (Join-Path $resDir ($a3 + '.reservation.json')) '{"state":"TERMINAL"}'
    $r = Invoke-Test -ws $wsValid -attempt $a3 -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1'
    Assert (-not $r.binding_authenticated) '3a: pre-existing reservation must not authenticate'
    Assert ($r.failure_reason -eq 'RESERVATION_ALREADY_EXISTS_OR_CONSUMED') ('3a: reason=' + $r.failure_reason)

    $out3b = Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $out3b | Out-Null
    $r = Invoke-Test -ws $wsValid -attempt ('A3O-' + [guid]::NewGuid().ToString('N')) -outDir $out3b -childName 'child_pass.ps1'
    Assert (-not $r.binding_authenticated) '3b: pre-existing output dir must not authenticate'
    Assert ($r.failure_reason -eq 'OUTPUT_DIRECTORY_ALREADY_EXISTS') ('3b: reason=' + $r.failure_reason)
    $passCount += 2

    # ---- Check 4 + 10: valid attempt (exclusive dir + reservation + terminal evidence)
    $a4 = 'A4P-' + [guid]::NewGuid().ToString('N')
    $out4 = Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))
    $r4 = Invoke-Test -ws $wsValid -attempt $a4 -outDir $out4 -childName 'child_pass.ps1' -immutable $immStd -witness @($witness)
    Assert ($r4.binding_authenticated) ('4: valid attempt should authenticate (reason=' + $r4.failure_reason + ')')
    Assert ($r4.stage -eq 'COMPLETE') '4: stage'
    Assert ($r4.scientific_status -eq 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW') '4: scientific status'
    Assert (Test-Path -LiteralPath (Join-Path $out4 'terminal_evidence.json')) '10: terminal evidence written'
    $te = Get-Content -Raw -LiteralPath (Join-Path $out4 'terminal_evidence.json') | ConvertFrom-Json
    Assert ($te.binding_authenticated -eq $true) '10: terminal binding_authenticated'
    Assert ($te.process.exit_code -eq 0) '10: exit 0'
    Assert ($te.process.stop_reason -eq 'PROCESS_EXIT') '10: stop reason'
    Assert ($te.process.duration_seconds -gt 0) '10: elapsed recorded'
    Assert ($te.hpc_sentinel_preserved -eq $true) '10: sentinel preserved'
    Assert ($null -eq $te.pbs_job_id) '10: no fabricated PBS id'
    Assert ($te.before_authentication.Count -eq 3) '10: before auth rows'
    Assert ($te.after_authentication.Count -eq 3) '10: after auth rows'
    Assert ($te.inputs_unchanged -eq $true) '10: inputs unchanged'
    $resPath = Join-Path $wsValid ('project_coordination\local_execution\' + $a4 + '.reservation.json')
    Assert (Test-Path -LiteralPath $resPath) '4: durable reservation exists'
    $resState = Get-Content -Raw -LiteralPath $resPath | ConvertFrom-Json
    Assert ($resState.state -eq 'TERMINAL') '4: reservation terminal'
    $marker = Get-Content -Raw -LiteralPath (Join-Path $out4 'child_started_marker.txt')
    Assert ($marker -match 'dir_exists=True') '4: output dir created before child launch'
    $passCount += 2

    # ---- Check 5: timeout terminates owned process and descendants -------------------
    $out5 = Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))
    $r5 = Invoke-Test -ws $wsValid -attempt ('A5T-' + [guid]::NewGuid().ToString('N')) -outDir $out5 -childName 'child_timeout.ps1' -immutable $immStd -witness @($witness) -extra @{ TimeoutSeconds = 2 }
    Assert (-not $r5.binding_authenticated) '5: timeout must not authenticate'
    Assert ($r5.failure_reason -eq 'PROCESS_TIMEOUT') ('5: reason=' + $r5.failure_reason)
    Assert ($r5.process.timed_out -eq $true) '5: timed_out'
    Assert ($r5.process.stop_reason -eq 'WORK_DEADLINE') '5: stop reason'
    $pids = Get-Content -Raw -LiteralPath (Join-Path $out5 'pids.txt')
    $dm = [regex]::Match($pids, 'descendant=(\d+)')
    Assert ($dm.Success) '5: descendant pid recorded'
    $descPid = [int]$dm.Groups[1].Value
    Assert ($null -eq (Get-Process -Id $descPid -ErrorAction SilentlyContinue)) '5: descendant terminated'
    $pm = [regex]::Match($pids, 'parent=(\d+)')
    if ($pm.Success) { Assert ($null -eq (Get-Process -Id ([int]$pm.Groups[1].Value) -ErrorAction SilentlyContinue)) '5: parent terminated' }
    Assert (Test-Path -LiteralPath (Join-Path $out5 'terminal_evidence.json')) '6: timeout failure evidence preserved'
    $passCount += 2

    # ---- Check 6: launch interruption preserves failure evidence ---------------------
    $out6 = Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))
    $a6 = 'A6X-' + [guid]::NewGuid().ToString('N')
    $r6 = Invoke-Mode1LocalStageAB -AttemptId $a6 -OperationId $op -SourceCommit $commit -OutputDirectory $out6 `
        -FilePath (Join-Path $tmpRoot 'no_such_child.exe') -ArgumentList @('-none') -Workspace $wsValid -WorkingDirectory $binDir -PythonPath $python
    Assert (-not $r6.binding_authenticated) '6: launch exception must not authenticate'
    Assert ($r6.failure_reason -eq 'PROCESS_LAUNCH_EXCEPTION') ('6: reason=' + $r6.failure_reason)
    Assert (Test-Path -LiteralPath (Join-Path $out6 'terminal_evidence.json')) '6: failure evidence preserved'
    Assert (Test-Path -LiteralPath (Join-Path $wsValid ('project_coordination\local_execution\' + $a6 + '.reservation.json'))) '6: durable reservation on interruption'
    $passCount += 1

    # ---- Check 7: changed immutable input / runtime source prevents success ----------
    $badImm = @(@{ Name = 'imm_a'; Path = $immA; Sha256 = ('0' * 64) })
    $r = Invoke-Test -ws $wsValid -attempt ('A7A-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -immutable $badImm
    Assert (-not $r.binding_authenticated) '7a: immutable mismatch must not authenticate'
    Assert ($r.failure_reason -eq 'INPUT_AUTHENTICATION_FAILED') ('7a: reason=' + $r.failure_reason)

    $witnessB = Join-Path $checkout ('witness_b_' + [guid]::NewGuid().ToString('N') + '.txt')
    Write-Text $witnessB 'witness-original-b'
    $r = Invoke-Test -ws $wsValid -attempt ('A7B-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_mutate.ps1' -immutable $immStd -witness @($witnessB) -extra @{ Environment = @{ TEST_WITNESS = $witnessB } }
    Assert (-not $r.binding_authenticated) '7b: source mutation must not authenticate'
    Assert ($r.failure_reason -eq 'INPUT_MUTATED_AFTER_RUN') ('7b: reason=' + $r.failure_reason)
    Assert ($r.inputs_unchanged -eq $false) '7b: inputs_unchanged false'
    $passCount += 2

    # ---- Check 8: nonzero / missing / malformed / hash-mismatch cannot PASS ----------
    $r = Invoke-Test -ws $wsValid -attempt ('A8A-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_nonzero.ps1' -immutable $immStd -witness @($witness)
    Assert ($r.failure_reason -eq 'PROCESS_NONZERO_EXIT') ('8a: reason=' + $r.failure_reason)
    $r = Invoke-Test -ws $wsValid -attempt ('A8B-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_missing.ps1' -immutable $immStd -witness @($witness)
    Assert ($r.failure_reason -eq 'EVIDENCE_MISSING') ('8b: reason=' + $r.failure_reason)
    $r = Invoke-Test -ws $wsValid -attempt ('A8C-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_malformed.ps1' -immutable $immStd -witness @($witness)
    Assert ($r.failure_reason -eq 'EVIDENCE_MALFORMED') ('8c: reason=' + $r.failure_reason)
    $r = Invoke-Test -ws $wsValid -attempt ('A8D-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_hash_mismatch.ps1' -immutable $immStd -witness @($witness)
    Assert ($r.failure_reason -eq 'EVIDENCE_HASH_MISMATCH') ('8d: reason=' + $r.failure_reason)
    $passCount += 4

    # ---- Check 9: exit 0 with nonpassing scientific status ---------------------------
    $r = Invoke-Test -ws $wsValid -attempt ('A9S-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_status_nonpass.ps1' -immutable $immStd -witness @($witness)
    Assert (-not $r.binding_authenticated) '9: nonpassing status must not authenticate'
    Assert ($r.failure_reason -eq 'EVIDENCE_STATUS_NONPASSING') ('9: reason=' + $r.failure_reason)
    Assert ($r.scientific_status -eq 'JACOBIAN_VERIFICATION_INCONCLUSIVE') '9: status recorded faithfully'
    $passCount += 1

    # ---- Check 11: manifest binding enforcement (F01) -------------------------------
    $badBinding = @{ file_path = (Join-Path $binDir 'child_nonzero.ps1') }
    $r = Invoke-Test -ws $wsValid -attempt ('A11-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -extra @{ ManifestBinding = $badBinding }
    Assert (-not $r.binding_authenticated) '11: mismatched manifest binding must not authenticate'
    Assert ($r.failure_reason -like 'MANIFEST_BINDING_INVALID*') ('11: reason=' + $r.failure_reason)
    $passCount += 1

    # ---- Check 12: mandatory evidence manifest (F03) --------------------------------
    $r = Invoke-Test -ws $wsValid -attempt ('A12A-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -extra @{ EvidenceManifestPath = '' }
    Assert ($r.failure_reason -eq 'EVIDENCE_MANIFEST_PATH_EMPTY') ('12a: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsValid -attempt ('A12B-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -extra @{ EvidenceManifestPath = '..\escape_manifest.json' }
    Assert ($r.failure_reason -eq 'EVIDENCE_MANIFEST_OUTSIDE_OUTPUT') ('12b: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsValid -attempt ('A12C-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_no_manifest.ps1'
    Assert ($r.failure_reason -eq 'EVIDENCE_MANIFEST_MISSING') ('12c: reason=' + $r.failure_reason)
    $passCount += 3

    # ---- Check 13: mandatory complete manifest binding (F01) ------------------------
    $r = Invoke-Mode1LocalStageAB -AttemptId ('A13A-' + [guid]::NewGuid().ToString('N')) -OperationId $op -SourceCommit $commit -OutputDirectory (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $binDir 'child_pass.ps1')) -Workspace $wsValid -WorkingDirectory $binDir -PythonPath $python -RequireManifestBinding
    Assert ($r.failure_reason -eq 'MANIFEST_BINDING_INVALID:EMPTY_BINDING') ('13a empty binding: reason=' + $r.failure_reason)

    $r = Invoke-Mode1LocalStageAB -AttemptId ('A13B-' + [guid]::NewGuid().ToString('N')) -OperationId $op -SourceCommit $commit -OutputDirectory (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -FilePath $powershell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $binDir 'child_pass.ps1')) -Workspace $wsValid -WorkingDirectory $binDir -PythonPath $python -RequireManifestBinding -ManifestBinding @{ file_path = $powershell }
    Assert ($r.failure_reason -like 'MANIFEST_BINDING_INVALID:MISSING_FIELD*') ('13b partial binding: reason=' + $r.failure_reason)

    $a13c = 'A13C-' + [guid]::NewGuid().ToString('N')
    $o13c = Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))
    $arg13c = @('-NoProfile','-ExecutionPolicy','Bypass','-File',(Join-Path $binDir 'child_pass.ps1'))
    $fullBinding = @{
        attempt_id = $a13c; operation_id = $op; source_commit = $commit
        output_directory = $o13c; file_path = $powershell; argument_list = $arg13c
        workspace = $wsValid; working_directory = $binDir; python_path = $python
        review_handoff_id = ''; environment = @{}; timeout_seconds = '600'
        immutable_bindings = @(); witness_paths = @()
        expected_scientific_status = 'STAGE_A_B_JACOBIAN_PASS_PENDING_REVIEW'
        evidence_json_path = 'result.json'; evidence_manifest_path = 'result_manifest.json'
        reservation_directory = ''; authorization_expiry_utc = ''
    }
    $r = Invoke-Mode1LocalStageAB -AttemptId $a13c -OperationId $op -SourceCommit $commit -OutputDirectory $o13c -FilePath $powershell -ArgumentList $arg13c -Workspace $wsValid -WorkingDirectory $binDir -PythonPath $python -RequireManifestBinding -ManifestBinding $fullBinding
    Assert ($r.binding_authenticated) ('13c complete binding: reason=' + $r.failure_reason)
    $passCount += 3

    # ---- Check 14: strict evidence validation (F03) ---------------------------------
    $r = Invoke-Test -ws $wsValid -attempt ('A14A-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_pass.ps1' -extra @{ EvidenceJsonPath = '..\escape.json' }
    Assert ($r.failure_reason -eq 'EVIDENCE_PATH_OUTSIDE_OUTPUT') ('14a evidence path outside: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsValid -attempt ('A14B-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_imm_missing.ps1'
    Assert ($r.failure_reason -eq 'DIAGNOSTIC_IMMUTABLE_FINAL_MISSING') ('14b immutable missing: reason=' + $r.failure_reason)

    $r = Invoke-Test -ws $wsValid -attempt ('A14C-' + [guid]::NewGuid().ToString('N')) -outDir (Join-Path $tmpRoot ('out-' + [guid]::NewGuid().ToString('N'))) -childName 'child_imm_string.ps1'
    Assert ($r.failure_reason -eq 'DIAGNOSTIC_IMMUTABLE_FINAL_NOT_BOOL') ('14c immutable non-bool: reason=' + $r.failure_reason)
    $passCount += 3

    Write-Output ("PASS: " + $passCount + " synthetic wrapper checks passed (authorization, expiry, replay, reservation, output-dir, timeout descendant kill, interruption, mutation, malformed/nonpassing evidence, terminal evidence, manifest binding, mandatory evidence manifest, complete binding, strict evidence validation)")
}
finally {
    if (Test-Path -LiteralPath $tmpRoot) { Remove-Item -Recurse -Force -LiteralPath $tmpRoot -ErrorAction SilentlyContinue }
}
