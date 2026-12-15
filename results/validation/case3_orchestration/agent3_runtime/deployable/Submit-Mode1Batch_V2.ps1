# PROPOSED V2 deployment diff vs deployed scripts/hpc/Submit-Mode1Batch.ps1
# (SHA256 90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144).
# This file is the PROPOSAL only (FACT34 zero-PBS correction; nothing deployed).
# Change: insert the V2 transactional block immediately BEFORE the final qsub
# invocation ($result=... line, deployed L55). The block is gated on
# final_runtime_package_v2=true so it cannot fire for any other manifest.
# Order inside the transaction (FACT34-B05):
#   1) P1_V2_STAGE_VERIFY transaction (two-branch, executed derivation) --
#      any failure throws BEFORE reservation/binding/qsub (zero PBS consumed).
#   2) Atomic binding deploy to $run/P1_F11_SOLVE_BINDING.json (unique name).
#   3) Existing qsub line runs unchanged.
# The stage-verify script path is pinned by hash in the V2 package record; the
# executor deploys it byte-identical before invoking the qualified entrypoint.
#
# Runtime correction (deployable form, derived from
# p1_final_runtime_v2/Submit-Mode1Batch_V2.ps1.proposed SHA256
# 14EAF30AB0F7534D2E9775F03885A4F92D20FFE4035ECEAED745C9CA6AA9BA27):
#  1) The stage-verify path now points at the real .ps1 (the deployed copy of
#     P1_V2_STAGE_VERIFY.ps1), not the ".ps1.proposed" sandbox name -- a
#     ".proposed" file is not an executable deployment artifact.
#  2) The binding-deploy python is transported base64-encoded (unchanged in
#     intent); the single-quoted here-string style is documented in the record.
# No gate condition, binding field or ordering was changed.
#
# ---- insert after line 54 (`}` closing the R2 bootstrap/methodc block) ----
  if($j.job_kind -eq 'SOLVE' -and $batch.adapter -eq 'mode1-qualified-batch-v2' -and $batch.predecessor_datacheck -and $batch.final_runtime_package_v2 -eq $true){
   $pd=$batch.predecessor_datacheck
   # (1) FACT34-B05: integrated stage-verify transaction BEFORE any reservation/qsub.
   $stageVerify = Join-Path $repo 'results/validation/case3_factorial_campaign/p1_final_runtime_v2/P1_V2_STAGE_VERIFY.ps1'
   if(-not (Test-Path -LiteralPath $stageVerify)){throw 'V2 stage-verify transaction script missing before qsub'}
   # Substituted hash lives in package evidence (never in manifest bytes; B01 trap).
   $idsPath = Join-Path $repo 'results/validation/case3_factorial_campaign/p1_final_runtime_v2/P1_V2_PACKAGE_IDENTITIES.json'
   if(-not (Test-Path -LiteralPath $idsPath)){throw 'V2 package identities missing before qsub'}
   $subSha = ((Get-Content $idsPath -Raw | ConvertFrom-Json).v2_pbs_substituted_sha256).ToUpperInvariant()
   $relManifest = $ManifestPath.Substring($repo.Length + 1) -replace '\\', '/'
   & powershell -NoProfile -ExecutionPolicy Bypass -File $stageVerify -RunDir $run -ManifestPath $relManifest -TemplatePath 'results/validation/case3_factorial_campaign/p1_final_runtime_v2/submit_P1_F11_SOLVE_V2_TEMPLATE.pbs' -SubstitutedPbsSha256 $subSha -SkipQsub
   if($LASTEXITCODE -ne 0){throw 'V2 stage-verify transaction FAILED before reservation/qsub (zero PBS consumed)'}
   # (2) Atomic binding deploy to the per-operation unique filename.
   $bindObj=@{solve_reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$pd.job_id;expected_dc_job=$pd.job_id;expected_dc_pbs_job_id=$pd.pbs_job_id;expected_dc_reservation_id=$pd.reservation_id;expected_dc_receipt_sha256=$pd.receipt_sha256.ToUpper();inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/$Job`_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'V2 SOLVE cryptographic binding deploy failed before qsub (stage-verify already passed; zero PBS consumed)'}
  }
# ---- end insert (then the existing qsub line runs unchanged) ----
