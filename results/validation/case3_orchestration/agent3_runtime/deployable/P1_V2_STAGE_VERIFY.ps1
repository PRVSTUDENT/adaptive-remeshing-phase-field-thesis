# P1 V2 atomic stage-verify transaction (FACT34 closure) - DEPLOYABLE FORM.
# Derived from p1_final_runtime_v2/P1_V2_STAGE_VERIFY.ps1.proposed
# (SHA256 1416B29450435DD6CE1F22F7D4234DB0D3071B9B3223EBBA84CDF4E3E9988F3F).
# Runs ONLY under a future Decision A at submission time, before qsub, fused into
# the real admission path (see Invoke-Mode1Execution.ps1 V2 hook). NEVER executed
# in this zero-PBS correction operation.
#
# Runtime correction applied here (transport only, nothing semantic changed):
#  The remote python payloads used to be embedded in DOUBLE-quoted PowerShell
#  strings with escaped inner quotes (python3 -c '...sys.argv[1],\"rb\"...').
#  Under PS5.1 string handling the backslash is not an escape character, so the
#  literal \" reaches the shell and the single-quoted python source is torn apart
#  (quotes stripped / unbalanced). Both remote python payloads are now delivered
#  as BASE64-encoded sources decoded remotely (same pattern already used for the
#  binding deploy in Submit-Mode1Batch_V2): the PowerShell string contains only
#  [A-Za-z0-9+/=] plus plain single quotes, so no quoting can be lost in transit.
#
# FACT34 corrections implemented here:
#  B01 two explicit branches: (T) template validation against manifest files{}
#      template hash; (S) substituted-PBS derivation + staging against the
#      independently established substituted hash. No single-loop equality.
#  B02 derivation check is EXECUTED (Invoke-GuardedSsh call + exit-code gate)
#      using the actual PBS template bytes, authenticated V2 manifest hash and
#      substituted-PBS hash. Zero/multiple placeholders abort.
#  B03 prerequisites staged+verified explicitly: V2 authorization manifest itself,
#      reconstructed DC receipt, private-root P1_F11_DC.dat. Preflight reads
#      RUN/P1_F11_DC.dat (preflight L230 dat_file=RUN/job['datacheck']) so the
#      private-root copy satisfies the generic preflight PASS branch; DC attempt
#      artifacts are READ in place by guard verify-solve-precondition (no writes
#      to the shared root).
# Every failure aborts BEFORE qsub (no PBS consumed). Atomicity: upload to
# <name>.tmp.stage-<pid> in the private root, SHA-256 verify, rename into place,
# re-verify. Post-rename verification failure aborts the whole transaction.
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$RunDir = '/scratchtemp/pr21vyci/runs/mode1_325_prosp/p1_final_runtime',
  [Parameter(Mandatory)][string]$ManifestPath = 'models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/final_runtime_v2/P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json',
  [Parameter(Mandatory)][string]$TemplatePath = 'results/validation/case3_factorial_campaign/p1_final_runtime_v2/submit_P1_F11_SOLVE_V2_TEMPLATE.pbs',
  [Parameter(Mandatory)][string]$SubstitutedPbsSha256,
  [switch]$SkipQsub
)
$ErrorActionPreference = 'Stop'
$repo = 'D:\Master thesis\Adaptive remeshing'
$manifestFull = Join-Path $repo $ManifestPath
$batch = Get-Content $manifestFull -Raw | ConvertFrom-Json
if ($batch.remote_run_dir -cne $RunDir) { throw "remote_run_dir mismatch: $($batch.remote_run_dir) != $RunDir" }
$v2ManifestSha = (Get-FileHash $manifestFull -Algorithm SHA256).Hash.ToUpperInvariant()
$jobDir = Split-Path -Parent $manifestFull
$stageSuffix = ".tmp.stage-$PID"

# Transport-safe remote python helper source (base64-encoded, PS5.1 compatible).
#  R1: hash a remote file, compare to an expected digest.
$rhSrc = 'import hashlib,sys; h=hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest().upper(); assert h==sys.argv[2], "hash mismatch"; print(h)'
#  R2: re-derive the substituted PBS from the staged template and verify it.
$dvSrc = 'import hashlib,pathlib,sys; t=pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"); n=t.count("__FINAL_MANIFEST_SHA256__"); assert n==1, "placeholder count %d" % n; s=t.replace("__FINAL_MANIFEST_SHA256__", sys.argv[2]); assert hashlib.sha256(s.encode("utf-8")).hexdigest().upper()==sys.argv[3], "PBS derivation mismatch"; print("PBS-DERIVATION-OK")'
$rhExec = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($rhSrc))
$dvExec = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($dvSrc))
# exec(base64.b64decode(sys.argv.pop(1))) -> the decoded source sees argv[1..] as its own
# sys.argv[1..], i.e. identical argument positions to the former python3 -c form.
$execPrefix = "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))'"

function Invoke-Remote([string]$Cmd) {
  $out = & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $Cmd
  if ($LASTEXITCODE -ne 0) { throw "Remote command failed (rc=$LASTEXITCODE): $Cmd :: $out" }
  return $out
}
function Invoke-Upload([string]$Local, [string]$RemoteTmp) {
  $out = & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile $Local -RemotePath $RemoteTmp
  if ($LASTEXITCODE -ne 0) { throw "Upload failed: $Local -> $RemoteTmp :: $out" }
}
function Assert-RemoteHash([string]$RemotePath, [string]$Expected, [string]$Label) {
  $cmd = "$execPrefix $rhExec $RemotePath $Expected"
  $null = Invoke-Remote $cmd
  Write-Output "VERIFIED: $Label $Expected"
}
function Stage-Atomic([string]$LocalName, [string]$ExpectedSha, [string]$RemoteName) {
  $local = Join-Path $jobDir $LocalName
  if (-not (Test-Path -LiteralPath $local)) { throw "Missing local staged file: $LocalName" }
  $localSha = (Get-FileHash $local -Algorithm SHA256).Hash.ToUpperInvariant()
  if ($localSha -cne $ExpectedSha) { throw "Local hash mismatch before upload: $LocalName ($localSha != $ExpectedSha)" }
  $tmpRemote = "$RunDir/$RemoteName$stageSuffix"
  Invoke-Upload $local $tmpRemote
  Assert-RemoteHash $tmpRemote $ExpectedSha "STAGE-PRE-RENAME $RemoteName"
  $null = Invoke-Remote "mv $tmpRemote $RunDir/$RemoteName"
  Assert-RemoteHash "$RunDir/$RemoteName" $ExpectedSha "STAGE-POST-RENAME $RemoteName"
  Write-Output "STAGED-VERIFIED: $RemoteName $ExpectedSha"
}

# ---- B03 prerequisites FIRST (manifest, receipt, private DAT) ----
# V2 authorization manifest itself (authenticates every other staged byte).
Stage-Atomic 'P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json' $v2ManifestSha 'P1_F11_SOLVE_AUTHORIZATION_FINAL_V2.json'
# Reconstructed DC receipt (pinned in manifest predecessor block + PBS).
Stage-Atomic 'N2_DATACHECK_RECEIPT_P1_F11.json' $batch.predecessor_datacheck.receipt_sha256.ToUpperInvariant() 'N2_DATACHECK_RECEIPT_P1_F11.json'
# Private-root P1_F11_DC.dat (generic preflight reads RUN/P1_F11_DC.dat at L230).
Stage-Atomic 'P1_F11_DC.dat' $batch.predecessor_datacheck.dat_sha256.ToUpperInvariant() 'P1_F11_DC.dat'

# ---- Branch T: template validation (all non-PBS files{} entries) ----
foreach ($prop in $batch.files.PSObject.Properties) {
  if ($prop.Name -eq 'submit_P1_F11_SOLVE.pbs') { continue }  # handled in Branch S
  Stage-Atomic $prop.Name $prop.Value.ToUpperInvariant() $prop.Name
}

# ---- Branch S: substituted-PBS derivation (B01+B02, EXECUTED) ----
$templateLocal = Join-Path $repo $TemplatePath
$templateShaExpected = $batch.files.'submit_P1_F11_SOLVE.pbs'.ToUpperInvariant()
$templateShaActual = (Get-FileHash $templateLocal -Algorithm SHA256).Hash.ToUpperInvariant()
if ($templateShaActual -cne $templateShaExpected) { throw "PBS template hash mismatch: $templateShaActual != $templateShaExpected" }
# Derive substituted bytes locally; require EXACTLY ONE placeholder.
$templateText = [IO.File]::ReadAllText($templateLocal)
$placeholderCount = ([regex]::Matches($templateText, [regex]::Escape('__FINAL_MANIFEST_SHA256__'))).Count
if ($placeholderCount -ne 1) { throw "PBS placeholder count $placeholderCount != 1 (refusing derivation)" }
$substitutedText = $templateText.Replace('__FINAL_MANIFEST_SHA256__', $v2ManifestSha)
$substitutedShaLocal = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($substitutedText))).ToUpperInvariant()
if ($substitutedShaLocal -cne $SubstitutedPbsSha256.ToUpperInvariant()) { throw "Substituted PBS hash mismatch: $substitutedShaLocal != $SubstitutedPbsSha256" }
# Stage template remotely, EXECUTE derivation remotely, verify substituted hash.
$tmplRemoteTmp = "$RunDir/submit_P1_F11_SOLVE.pbs.template$stageSuffix"
$tmplRemote = "$RunDir/submit_P1_F11_SOLVE.pbs.template"
Invoke-Upload $templateLocal $tmplRemoteTmp
Assert-RemoteHash $tmplRemoteTmp $templateShaExpected "PBS-TEMPLATE-STAGE"
$null = Invoke-Remote "mv $tmplRemoteTmp $tmplRemote"
Assert-RemoteHash $tmplRemote $templateShaExpected "PBS-TEMPLATE-FINAL"
$derivCmd = "$execPrefix $dvExec $tmplRemote $v2ManifestSha $SubstitutedPbsSha256"
$derivOut = Invoke-Remote $derivCmd
if (($derivOut | Out-String) -notmatch 'PBS-DERIVATION-OK') { throw "PBS derivation check did not confirm OK: $derivOut" }
Write-Output "PBS-DERIVATION-VERIFIED: template $templateShaExpected -> substituted $SubstitutedPbsSha256 (manifest $v2ManifestSha)"
# Stage substituted PBS atomically (local derivation file in jobdir staging copy).
$subLocal = Join-Path $jobDir '.submit_P1_F11_SOLVE.substituted.pbs'
[IO.File]::WriteAllText($subLocal, $substitutedText, [Text.UTF8Encoding]::new($false))
try {
  $subTmp = "$RunDir/submit_P1_F11_SOLVE.pbs$stageSuffix"
  Invoke-Upload $subLocal $subTmp
  Assert-RemoteHash $subTmp $SubstitutedPbsSha256.ToUpperInvariant() "PBS-SUBSTITUTED-STAGE"
  $null = Invoke-Remote "mv $subTmp $RunDir/submit_P1_F11_SOLVE.pbs"
  Assert-RemoteHash "$RunDir/submit_P1_F11_SOLVE.pbs" $SubstitutedPbsSha256.ToUpperInvariant() "PBS-SUBSTITUTED-FINAL"
} finally {
  if (Test-Path -LiteralPath $subLocal) { Remove-Item -LiteralPath $subLocal -Force }
}
Write-Output "STAGE-VERIFY COMPLETE (V2 transaction; qsub only via qualified entrypoint under Decision A)"
