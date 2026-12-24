[CmdletBinding()]
param([Parameter(Mandatory)][string]$ManifestPath,[Parameter(Mandatory)][string]$Job,[switch]$DryRun)
$ErrorActionPreference='Stop'
$repo=if($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot '..\..\models\pandey_kumar_mode1'))){[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))}else{'D:\Master thesis\Adaptive remeshing'}
$ManifestPath=[IO.Path]::GetFullPath($ManifestPath)
if(-not $ManifestPath.StartsWith((Join-Path $repo 'models/pandey_kumar_mode1/'),[StringComparison]::OrdinalIgnoreCase)){throw 'Manifest outside Mode-I models'}
$batch=Get-Content $ManifestPath -Raw|ConvertFrom-Json
$candidates=@($batch.jobs|Where-Object {$_.id -ceq $Job})
if($candidates.Count -ne 1){throw 'Job absent or ambiguous'}
$j=$candidates[0];$run=$batch.remote_run_dir
if($run -notmatch '^/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+$' -or $run.Contains('..') -or $j.pbs -notmatch '^submit_(?:M1_)?[A-Za-z0-9_]+\.pbs$'){throw 'Unsafe execution path'}
$submitQueue=if($j.queue -ceq 'entryq' -and $batch.PSObject.Properties['adapter'] -and ([string]$batch.adapter) -ceq 'mode1-exp-v5-g0-patch-v1'){'entryq'}else{'entry_imfdfkmq'}
$remote='qsub -q '+$submitQueue+' '+$run+'/'+$j.pbs
$expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "'+$remote+'"'
if($j.command -cne $expected){throw 'Command outside exact guarded adapter'}
if($DryRun){Write-Output "DRY_RUN: $Job; exact command, atomic gate, PBS receipt, dual-channel SUBMITTED; no remote execution";return}
# Case 3 standalone SOLVE external predecessor (iter42 ORCH42-03, extended for
# B45K by B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3 / ORCH45).
# Explicit opt-in, exact-pinned contract. Cannot be activated by an arbitrary
# generic v2 manifest: every pinned field must match exactly or this throws
# before any reservation / binding deployment / qsub.
# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# Explicit opt-in, exact-pinned.  Any manifest that carries the stage-1
# contract marker but mismatches any pinned value throws before reservation,
# contract deployment or qsub; any V4 adapter manifest without the marker
# also throws (fail-closed, no fallback to the generic route).
$rc03v4Stage1Pred=$false
$rc03v4Stage1Binding=$null
if($batch.PSObject.Properties['stage1_qualification_contract'] -and $batch.stage1_qualification_contract){
 $rc03v4Contract=[string]$batch.stage1_qualification_contract
 $rc03Profiles=@{
  'RC03_V4_STAGE1_EXACT_BINDING_V1'=@{op='A6_RC03_V3_CALLBACK_PUBLICATION_AND_NATIVE_RELEASE_CLOSURE_V4';job='c3_c07q_a1_s1_hold_dc';uel='92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F';anchor='05301E727930B63A9026B1E1B4DCCBB87C08BAFE7E884270BA065835512E15BA'}
  'RC03_V4_R3_STAGE1_EXACT_BINDING_V1'=@{op='A6_RC03_V4_R3_TRISTATE_STAGE1_DC';job='c3_c07q_a1_s1_hold_dc_r3';uel='83AB2F60CE8F2713CE54F1CB2FE919B356BA72BCCC89FFBE0771DDF804665AB5';anchor='13EF641127EF45E401139D7514DBA0EFE26F82B6ED63FF657532FD194BF6FC36'}
 }
 if(-not $rc03Profiles.ContainsKey($rc03v4Contract)){throw 'Unknown RC03 V4 stage-1 contract'}
 $rc03P=$rc03Profiles[$rc03v4Contract]
 $rc03Files=$batch.files.PSObject.Properties
 function Get-Rc03FileHash([string]$name){
  $prop=$rc03Files[$name]
  if(-not $prop){return ''}
  return ([string]$prop.Value).ToUpperInvariant()
 }
 $rc03ok = ($batch.adapter -eq 'mode1-rc03v4-stage1-qualification-v1' -and ([string]$batch.technical_stage) -eq 'RC03_V4_STAGE1_HOLD_DATACHECK' -and ([string]$batch.campaign_id) -eq 'C3_C07_HOLD_GATE_QUALIFICATION_V1' -and ([string]$batch.operation_id) -eq $rc03P.op -and ([string]$batch.stage_job_name) -eq $rc03P.job -and $batch.stage -eq 1 -and ([string]$batch.stage_kind) -eq 'HOLD_DATACHECK' -and ([string]$batch.uel_sha256).ToUpperInvariant() -eq $rc03P.uel -and ([string]$batch.uel_content_anchor_sha256).ToUpperInvariant() -eq $rc03P.anchor -and ([string]$batch.source_model_deck_sha256).ToUpperInvariant() -eq '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366' -and ([string]$batch.launched_deck_sha256).ToUpperInvariant() -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and ([string]$batch.canonical_mesh_inventory_sha256).ToUpperInvariant() -eq 'A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97' -and $batch.nphys -eq 16335 -and ([string]$batch.schema) -eq 'A6CBSTATE_v2' -and $batch.marker_bytes -eq 4 -and @($batch.jobs).Count -eq 1 -and $batch.max_submissions -eq 1 -and $batch.automatic_retry -eq $false)
 $rc03j=@($batch.jobs)[0]
 $rc03jobOk = ($rc03j.id -eq $rc03P.job -and $rc03j.job_kind -eq 'DATACHECK' -and $rc03j.cpus -eq 1 -and $rc03j.memory_gb -eq 16 -and $rc03j.walltime_hours -eq 0.5 -and $rc03j.execution -eq 'single-rank serial' -and $rc03j.queue -eq 'entry_imfdfkmq' -and -not $rc03j.depends_on -and $rc03j.max_submissions -eq 1 -and $rc03j.mpi -ne $true -and $rc03j.smp -ne $true)
 $rc03filesOk = ((Get-Rc03FileHash ([string]$rc03j.input)) -eq '64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E' -and (Get-Rc03FileHash ([string]$rc03j.user_subroutine)) -eq $rc03P.uel -and (Get-Rc03FileHash ([string]$rc03j.pbs)) -ne '' -and (Get-Rc03FileHash 'job_notifications.sh') -ne '')
 if($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){$rc03ok=$false}
 if(-not ($rc03ok -and $rc03jobOk -and $rc03filesOk)){throw 'RC03 V4 stage-1 manifest does not match the pinned exact-binding contract'}
 $rc03v4Stage1Pred=$true
 $rc03v4Stage1Binding=@{stage1_contract=$rc03v4Contract;stage=1;job=$rc03P.job;launched_deck_sha256='64450983D6A419C9A31BB4A4A5CF71FFA42AADC39E7367A9A142FDA861D0E20E';source_model_deck_sha256='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel_sha256=$rc03P.uel;mesh_sha256='A53C80B5C749051EFE038DA47B6A27C379E11A3375F1767D75512917D87C2E97'}
}elseif($batch.PSObject.Properties['adapter'] -and ([string]$batch.adapter) -eq 'mode1-rc03v4-stage1-qualification-v1'){
 throw 'RC03 V4 stage-1 contract identifier missing'
}
$g0Exp5Pred=$false
$g0LocalTrust=(Join-Path $PSScriptRoot 'exp_v5_g0_patch_trust_root.py')
$g0TrustPath=if(Test-Path -LiteralPath $g0LocalTrust){$g0LocalTrust}else{Join-Path $repo 'scripts/hpc/exp_v5_g0_patch_trust_root.py'}
$hasExp5File=$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5.for'] -or $batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'] -or $batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r2.for'] -or (@($batch.files.PSObject.Properties | Where-Object { ([string]$_.Value).ToUpperInvariant() -in @('457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D','40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120','3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35') }).Count -gt 0)
$hasExp5File = $hasExp5File -or [bool]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r3.for'] -or (@($batch.files.PSObject.Properties | Where-Object { ([string]$_.Value).ToUpperInvariant() -ceq '0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A' }).Count -gt 0)
if($batch.PSObject.Properties['adapter'] -and ([string]$batch.adapter) -ceq 'mode1-exp-v5-g0-patch-v1'){
 $g0Exp5Ok = $false
 if($batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5.for'] -and ([string]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5.for'].Value).ToUpperInvariant() -ceq '457CBAA00A8D8FC8465A9A8ADA605F69DF410280DA2F9369FC7AB52B565A3E6D'){$g0Exp5Ok = $true}
 if($batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'] -and ([string]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r1.for'].Value).ToUpperInvariant() -ceq '40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120'){$g0Exp5Ok = $true}
 if($batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r2.for'] -and ([string]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r2.for'].Value).ToUpperInvariant() -ceq '3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35'){$g0Exp5Ok = $true}
 if($batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r3.for'] -and ([string]$batch.files.PSObject.Properties['f42_mixed_uel_committed_obstacle_exp_v5_r3.for'].Value).ToUpperInvariant() -ceq '0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A' -and [string]$batch.g0_qualification_contract -cin @('NORMAL_BASELINE_R3_C2_C01_REG_DC_V1','NORMAL_BASELINE_R3_C2_C01_REG_SOLVE_V1','NORMAL_BASELINE_R3_CASE2_DC_V1','NORMAL_BASELINE_R3_CASE2_SOLVE_V1','NORMAL_BASELINE_R3_CASE4_DC_V1','NORMAL_BASELINE_R3_CASE4_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_DC_V1','NORMAL_BASELINE_R3_CASE3_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R_DC_V1','NORMAL_BASELINE_R3_CASE2R_SOLVE_V1','NORMAL_BASELINE_R3_CASE3R_DC_V1','NORMAL_BASELINE_R3_CASE3R_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R2_DC_V1','NORMAL_BASELINE_R3_CASE2R2_SOLVE_V1','NORMAL_BASELINE_R3_CASE4_36H_DC_V1','NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_36H_DC_V1','NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1','NORMAL_BASELINE_R3_CASE1_DC_V1','NORMAL_BASELINE_R3_CASE1_SOLVE_V1','NORMAL_BASELINE_R3_METHODA1_DC_V1','NORMAL_BASELINE_R3_METHODA1_SOLVE_V1','NORMAL_BASELINE_R3_METHODA2_DC_V1','NORMAL_BASELINE_R3_METHODA2_SOLVE_V1','NORMAL_BASELINE_R3_METHODA3_DC_V1','NORMAL_BASELINE_R3_METHODA3_SOLVE_V1','NORMAL_BASELINE_R3_METHODA4_DC_V1','NORMAL_BASELINE_R3_METHODA4_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1','NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1','NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1','NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1','NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R3_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE2R3_LONGQ_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND2_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND2_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND2M_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND3_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND3_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND4_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND4_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND5_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND5_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND6_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND6_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND7_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND7_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_BAND8_DC_V1','NORMAL_BASELINE_R3_CASE3_BAND8_SOLVE_V1')){$g0Exp5Ok = $true}
 if(-not $g0Exp5Ok){throw 'EXP_V5 G0 UEL hash mismatch'}
 if(-not (Test-Path -LiteralPath $g0TrustPath)){throw 'Missing exp_v5_g0_patch_trust_root.py'}
 $g0Exp5Pred=$true
}elseif($hasExp5File -or ($batch.PSObject.Properties['technical_stage'] -and ([string]$batch.technical_stage) -ceq 'G0_EXP5_PATCH_EQ_Q1_QUALIFICATION')){
 throw 'EXP_V5 G0 source prohibited on generic submission route; requires mode1-exp-v5-g0-patch-v1'
}
$standalonePred=$false
$standaloneContract=$null
$standalonePin=$null
if($batch.PSObject.Properties['standalone_solve_contract'] -and $batch.standalone_solve_contract){
 $standaloneContract=[string]$batch.standalone_solve_contract
 if($standaloneContract -ne 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'){throw 'Unknown standalone SOLVE contract'}
 $standaloneKey=[string]$batch.standalone_solve_contract_key
 $verifierFile='case3_standalone_solve_binding.py'
 $verifierSha='D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0'
 $standalonePins=@{
  'C07'=@{adapter='mode1-qualified-batch-v2';pbsFile='submit_C3_PROSP_C07_SOLVE.pbs';correlation='HND-C22R-C07B45K-20261215-001';reviewSha='75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC';pbs='1428732.mmaster02';reservation='RES-C3PROSP-C07-DC-325';executedForm='PREFIX';executedPrefix='C0AAB3F7';executedSha='C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D';classification='TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE';receiptFile='C3_PROSP_C07_DC_RECEIPT.json';receiptSha='3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724';input='684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366';uel='CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6';allowance='C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001';verifierFile=$verifierFile;verifierSha=$verifierSha}
  'B45K'=@{adapter='mode1-qualified-batch-v2';jobId='C3_B45K_RIKS_SOLVE';operationId='B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1';campaignId='CASE3_FIXED_MESH_RIKS_REFERENCE';runDir='/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1';pbsFile='submit_C3_B45K_RIKS_SOLVE.pbs';correlation='HND-C22R-B45KOUT-20261215-001';reviewSha='A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB';continuationCorrelation='HND-C22R-C07B45K-20261215-001';continuationReviewSha='75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC';pbs='1428728.mmaster02';reservation='RES-C3B45K-RIKS-DC-B3E249';controllerReservation='RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC';executedForm='FULL_SHA256';executedPrefix='7FC47681';executedSha='7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016';classification='TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2';receiptFile='B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json';receiptSha='4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E';outcomeFile='DC_OUTCOME.json';outcomeSha='27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C';verificationFile='DC_ATTEMPT_LOCAL_VERIFICATION.json';verificationSha='1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338';submissionReceiptFile='DC_SUBMISSION_RECEIPT.json';submissionReceiptSha='A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997';input='B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9';uel='CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6';notificationsSha='41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11';guardSha='E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21';allowance='B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001';cpus=1;memoryMax=16;walltimeMax=8;verifierFile=$verifierFile;verifierSha=$verifierSha}
  'B45K_V6'=@{adapter='mode1-qualified-batch-v2';jobId='C3_B45K_RIKS_SOLVE_V4';operationId='B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY';campaignId='CASE3_FIXED_MESH_RIKS_REFERENCE';runDir='/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1';pbsFile='submit_C3_B45K_RIKS_SOLVE_V6.pbs';pbsSha='DE6D305AED5F0F82F36D1416CAA2323C76F19FE87DF0B450621ECF1AE295157C';correlation='HND-C22R-B45KV6-20261216-001';predCorrelation='HND-C22R-B45KOUT-20261215-001';pbs='1428728.mmaster02';reservation='RES-C3B45K-RIKS-DC-B3E249';controllerReservation='RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC';executedForm='FULL_SHA256';executedPrefix='7FC47681';executedSha='7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016';classification='TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2';receiptFile='B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json';receiptSha='4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E';outcomeFile='DC_OUTCOME.json';outcomeSha='27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C';verificationFile='DC_ATTEMPT_LOCAL_VERIFICATION.json';verificationSha='1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338';submissionReceiptFile='DC_SUBMISSION_RECEIPT.json';submissionReceiptSha='A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997';input='B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9';uel='CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6';notificationsSha='41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11';guardSha='E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21';allowance='B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001';cpus=1;memoryMax=16;walltimeMax=8;verifierFile='case3_standalone_solve_binding_v5.py';verifierSha='9C246FB9E2D38174242BADE813038E2932E80E89AC2194B568BB03EE0BC3B82D'}
 }
 if(-not $standalonePins.ContainsKey($standaloneKey)){throw 'Unknown standalone SOLVE contract identity'}
 $standalonePin=$standalonePins[$standaloneKey]
 $fileProps=$batch.files.PSObject.Properties
 function Get-PinnedFileHash([string]$name){
  $prop=$fileProps[$name]
  if(-not $prop){return ''}
  return ([string]$prop.Value).ToLowerInvariant()
 }
 $fInput=Get-PinnedFileHash $j.input
 $fUel=Get-PinnedFileHash $j.user_subroutine
 $fReceipt=Get-PinnedFileHash $standalonePin.receiptFile
 $fVerifier=Get-PinnedFileHash $standalonePin.verifierFile
 $jobPropCount=@($batch.jobs).Count
 $jobRetryOk=$true
 if($j.PSObject.Properties['retry'] -and $j.retry -ne $false){$jobRetryOk=$false}
 $ok = ($batch.adapter -eq $standalonePin.adapter -and $jobPropCount -eq 1 -and $j.job_kind -eq 'SOLVE' -and -not $j.depends_on -and $batch.external_predecessor_required -eq $true -and $j.execution -eq 'single-rank serial' -and $j.queue -eq 'entry_imfdfkmq' -and ([string]$batch.external_predecessor_pbs_job_id) -eq $standalonePin.pbs -and ([string]$batch.external_predecessor_reservation) -eq $standalonePin.reservation -and ([string]$batch.external_predecessor_compliance_classification) -eq $standalonePin.classification -and ([string]$batch.external_predecessor_receipt_file) -eq $standalonePin.receiptFile -and ([string]$batch.external_predecessor_receipt_sha256).ToUpperInvariant() -eq $standalonePin.receiptSha -and ([string]$batch.input_sha256).ToLowerInvariant() -eq $standalonePin.input.ToLowerInvariant() -and ([string]$batch.uel_sha256).ToLowerInvariant() -eq $standalonePin.uel.ToLowerInvariant() -and ([string]$batch.authorization_correlation_id) -eq $standalonePin.correlation -and ((-not $standalonePin.ContainsKey('reviewSha')) -or ([string]$batch.authorization_review_sha256).ToUpperInvariant() -eq $standalonePin.reviewSha) -and ([string]$batch.review_correlation_id) -eq $standalonePin.correlation -and ([string]$batch.allowance_id) -eq $standalonePin.allowance -and $batch.allowance_max_submissions -eq 1 -and $batch.max_submissions -eq 1 -and $j.max_submissions -eq 1 -and $batch.automatic_retry -eq $false -and $jobRetryOk -and ([string]$j.pbs) -eq $standalonePin.pbsFile -and $fInput -eq $standalonePin.input.ToLowerInvariant() -and $fUel -eq $standalonePin.uel.ToLowerInvariant() -and $fReceipt -eq $standalonePin.receiptSha.ToLowerInvariant() -and $fVerifier -eq $standalonePin.verifierSha.ToLowerInvariant())
 if($standalonePin.executedForm -eq 'FULL_SHA256'){
  $ok = $ok -and (([string]$batch.external_predecessor_executed_manifest).ToUpperInvariant() -eq $standalonePin.executedSha.ToUpperInvariant())
 }else{
  $ok = $ok -and (([string]$batch.external_predecessor_executed_manifest).ToUpperInvariant() -eq $standalonePin.executedPrefix.ToUpperInvariant())
 }
 if($standalonePin.ContainsKey('controllerReservation')){
  $ok = $ok -and (([string]$batch.external_predecessor_controller_reservation) -eq $standalonePin.controllerReservation)
 }
 if($standalonePin.ContainsKey('outcomeFile')){
  $ok = $ok -and (([string]$batch.external_predecessor_outcome_file) -eq $standalonePin.outcomeFile) -and (([string]$batch.external_predecessor_outcome_sha256).ToUpperInvariant() -eq $standalonePin.outcomeSha.ToUpperInvariant()) -and (([string]$batch.external_predecessor_attempt_verification_file) -eq $standalonePin.verificationFile) -and (([string]$batch.external_predecessor_attempt_verification_sha256).ToUpperInvariant() -eq $standalonePin.verificationSha.ToUpperInvariant()) -and (([string]$batch.external_predecessor_submission_receipt_file) -eq $standalonePin.submissionReceiptFile) -and (([string]$batch.external_predecessor_submission_receipt_sha256).ToUpperInvariant() -eq $standalonePin.submissionReceiptSha.ToUpperInvariant())
  $ok = $ok -and ((Get-PinnedFileHash $standalonePin.outcomeFile) -eq $standalonePin.outcomeSha.ToLowerInvariant()) -and ((Get-PinnedFileHash $standalonePin.verificationFile) -eq $standalonePin.verificationSha.ToLowerInvariant()) -and ((Get-PinnedFileHash $standalonePin.submissionReceiptFile) -eq $standalonePin.submissionReceiptSha.ToLowerInvariant())
 }
 if($standalonePin.ContainsKey('continuationCorrelation')){
  $ok = $ok -and (([string]$batch.continuation_review_correlation_id) -eq $standalonePin.continuationCorrelation) -and (([string]$batch.continuation_authorization_review_sha256).ToUpperInvariant() -eq $standalonePin.continuationReviewSha.ToUpperInvariant())
 }
 if($standalonePin.ContainsKey('jobId')){
  $ok = $ok -and (([string]$j.id) -eq $standalonePin.jobId) -and (([string]$batch.operation_id) -eq $standalonePin.operationId) -and (([string]$batch.campaign_id) -eq $standalonePin.campaignId) -and (([string]$batch.remote_run_dir) -eq $standalonePin.runDir)
 }
 if($standalonePin.ContainsKey('notificationsSha')){
  $ok = $ok -and ((Get-PinnedFileHash 'job_notifications.sh') -eq $standalonePin.notificationsSha.ToLowerInvariant()) -and ((Get-PinnedFileHash 'n2_execution_guard.py') -eq $standalonePin.guardSha.ToLowerInvariant())
 }
 if($standalonePin.ContainsKey('cpus')){
  $ok = $ok -and ($j.cpus -eq $standalonePin.cpus) -and ($j.memory_gb -ge 1) -and ($j.memory_gb -le $standalonePin.memoryMax) -and ($j.walltime_hours -ge 1) -and ($j.walltime_hours -le $standalonePin.walltimeMax)
 }
 if(-not $ok){throw 'Standalone SOLVE manifest does not match the pinned external-predecessor contract'}
 $standalonePred=$true
}elseif($batch.PSObject.Properties['external_predecessor_required'] -and $batch.external_predecessor_required -eq $true){
 throw 'Standalone external predecessor contract identifier missing'
}
Push-Location $repo
try{
 function Invoke-G0TrustRootPy([string]$PyExe,[string]$ScriptPath,[string[]]$ScriptArgs){
  $psi=[Diagnostics.ProcessStartInfo]::new($PyExe)
  $q=@($ScriptPath)+$ScriptArgs|ForEach-Object{'"'+($_.Replace('"','\"'))+'"'}
  $psi.Arguments=($q -join ' ')
  $psi.UseShellExecute=$false;$psi.CreateNoWindow=$true
  $psi.RedirectStandardInput=$true;$psi.RedirectStandardOutput=$true;$psi.RedirectStandardError=$true
  $p=[Diagnostics.Process]::new();$p.StartInfo=$psi
  try{
   if(-not $p.Start()){throw "Failed to start $PyExe"}
   $p.StandardInput.Close()
   $outT=$p.StandardOutput.ReadToEndAsync();$errT=$p.StandardError.ReadToEndAsync()
   if(-not $p.WaitForExit(120000)){$p.Kill();throw "Trust-root helper timeout: $ScriptPath"}
   [Threading.Tasks.Task]::WaitAll($outT,$errT)
   return @{rc=$p.ExitCode;out=$outT.Result.Trim();err=$errT.Result.Trim()}
  }finally{$p.Dispose()}
 }
 # Stage 1 (G0/P0 read-only pre-reservation eligibility + dependency check BEFORE helper or contract staging)
 $traceFile=$env:MODE1_LIFECYCLE_TRACE_PATH
 if($g0Exp5Pred){
  $pythonExe=(Get-Command python -ErrorAction Stop).Source
  $g0PreRes=Invoke-G0TrustRootPy $pythonExe $g0TrustPath @('--verify-pre-reservation','--manifest',$ManifestPath,'--job',$Job,'--root',$repo)
  if($g0PreRes.rc -ne 0 -or -not $g0PreRes.out){throw ("EXP_V5 G0 pre-reservation validation failed: " + $g0PreRes.err)}
  $g0PreJson=$g0PreRes.out|ConvertFrom-Json
  if(-not $g0PreJson.ok){throw 'EXP_V5 G0 pre-reservation validation returned ok=false'}
  if($traceFile){Add-Content -LiteralPath $traceFile -Value '1_PRE_RESERVATION_VALIDATED'}
 }
 # Stage 2a: Install the notification-only helper before staging and reserving the submission slot.
 $helper=[IO.File]::ReadAllText((Join-Path $repo 'scripts/hpc/notify_mode1_submitted.sh')).Replace("`r`n","`n")
 $helper64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($helper))
 $install="import base64,pathlib,sys; p=pathlib.Path(sys.argv[1]); p.write_bytes(base64.b64decode(sys.argv[2])); print('Notification helper ready')"
 $code64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($install))
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $code64 $run/notify_mode1_submitted.sh $helper64"
 if($LASTEXITCODE -ne 0){throw 'Notification helper preparation failed before reservation'}
 if($traceFile){Add-Content -LiteralPath $traceFile -Value '2A_NOTIFICATION_HELPER_READY'}
 if($g0Exp5Pred){
  # Stage 2b: Bounded contract-file staging BEFORE reservation (per-file atomic os.replace for <=8KB chunks with total encoded cmd <16384 chars; guarded -UploadFile for >8KB).
  $pkgDir=[IO.Path]::GetDirectoryName($ManifestPath)
  $expectedHashes=@{}
  $smallItems=@()
  foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256','cb_obstacle_v1.txt','cb_obstacle_v1.sha256')){
   $cfLocal=Join-Path $pkgDir $cfn
   $cfBytes=[IO.File]::ReadAllBytes($cfLocal)
   $expectedHashes[$cfn]=([string]$batch.files.PSObject.Properties[$cfn].Value).ToLowerInvariant()
   if($cfBytes.Length -gt 8192){
    if($traceFile){Add-Content -LiteralPath $traceFile -Value "2B_LARGE_UPLOAD_INVOKE:$cfn"}
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -UploadFile $cfLocal -RemotePath "$run/$cfn"
    if($LASTEXITCODE -ne 0){throw "EXP_V5 G0 large contract file UploadFile failed before reservation: $cfn"}
    if($traceFile){Add-Content -LiteralPath $traceFile -Value "2B_LARGE_UPLOAD_OK:$cfn"}
   }else{$smallItems += @{name=$cfn; b64=[Convert]::ToBase64String($cfBytes)}}
  }
  $batchWrite=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,json,os,pathlib,sys; rd=pathlib.Path(sys.argv[1]); m=json.loads(base64.b64decode(sys.argv[2])); [((rd/(k+'.tmp.'+str(os.getpid()))).write_bytes(base64.b64decode(v)), os.replace(rd/(k+'.tmp.'+str(os.getpid())), rd/k)) for k,v in m.items()]; print('BATCH_STAGED_'+str(len(m)))"))
  $chunk=@{}
  foreach($it in $smallItems){
   $tryChunk=@{}
   foreach($k in $chunk.Keys){$tryChunk[$k]=$chunk[$k]}
   $tryChunk[$it.name]=$it.b64
   $tryMap64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($tryChunk|ConvertTo-Json -Compress)))
   $tryCmd="python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $tryMap64"
   if($chunk.Count -gt 0 -and $tryCmd.Length -ge 16384){
    $map64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($chunk|ConvertTo-Json -Compress)))
    $fullCmd="python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $map64"
    if($fullCmd.Length -ge 16384){throw "EXP_V5 G0 batched small command length exceeded bound: $($fullCmd.Length)"}
    if($traceFile){Add-Content -LiteralPath $traceFile -Value "2C_SMALL_BATCH_INVOKE:len=$($fullCmd.Length)"}
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $fullCmd
    if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 batched small contract file deploy failed before reservation'}
    $chunk=@{$it.name=$it.b64}
   }else{$chunk=$tryChunk}
  }
  if($chunk.Count -gt 0){
   $map64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($chunk|ConvertTo-Json -Compress)))
   $fullCmd="python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $batchWrite $run $map64"
   if($fullCmd.Length -ge 16384){throw "EXP_V5 G0 batched small command length exceeded bound: $($fullCmd.Length)"}
   if($traceFile){Add-Content -LiteralPath $traceFile -Value "2C_SMALL_BATCH_INVOKE:len=$($fullCmd.Length)"}
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $fullCmd
   if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 batched small contract file deploy failed before reservation'}
  }
  # Stage 2d: Verify COMPLETE staged contract-file SHA-256 hashes remotely BEFORE reservation gate.
  $verifyPy=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,hashlib,json,pathlib,sys; rd=pathlib.Path(sys.argv[1]); exp=json.loads(base64.b64decode(sys.argv[2])); bad=[k for k,h in sorted(exp.items()) if not (rd/k).is_file() or hashlib.sha256((rd/k).read_bytes()).hexdigest().lower()!=h]; sys.exit('STAGED_HASH_MISMATCH:'+','.join(bad)) if bad else print('STAGED_HASHES_VERIFIED_'+str(len(exp)))"))
  $exp64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($expectedHashes|ConvertTo-Json -Compress)))
  & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $verifyPy $run $exp64"
  if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 pre-reservation remote staged-byte SHA-256 verification failed'}
  if($traceFile){Add-Content -LiteralPath $traceFile -Value '2D_STAGED_HASHES_VERIFIED'}
 }
 $payload=@{toolCall=@{args=@{CommandLine=$j.command}}}|ConvertTo-Json -Depth 5 -Compress
 $decision=$payload|& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\qsub-safety-gate.ps1|ConvertFrom-Json
 if($decision.decision -ne 'allow'){throw $decision.reason}
 if($traceFile){Add-Content -LiteralPath $traceFile -Value '3_QSUB_SAFETY_GATE_RESERVED'}
 $digest=(Get-FileHash $ManifestPath).Hash.ToLowerInvariant()
 $resId="RES-M1C3-N2-$($digest.Substring(0,12).ToUpper())-$Job"
 # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight/gate scope; SOLVE branch below stays methodc-only.
 $isBootstrapDc = ($j.job_kind -eq 'DATACHECK_BOOTSTRAP' -and $batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-qualified-batch-v2') -and -not $j.depends_on)
 if(($batch.adapter -in @('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')) -or $isBootstrapDc -or $standalonePred -or $rc03v4Stage1Pred -or $g0Exp5Pred){
  $dcStem = if($j.datacheck){ $j.datacheck -replace '\.dat$','' } else { 'PK_C3_STAGE_N2_C1_CONSTR_DC' }
  if($g0Exp5Pred){
   # Stage 4: POST-reservation active-reservation & Stage-2 dependency check before qsub
   $pythonExe=(Get-Command python -ErrorAction Stop).Source
   $g0PostRes=Invoke-G0TrustRootPy $pythonExe $g0TrustPath @('--verify-ps-routing','--manifest',$ManifestPath,'--job',$Job,'--root',$repo)
   if($g0PostRes.rc -ne 0 -or -not $g0PostRes.out){throw ("EXP_V5 G0 post-reservation PS routing check failed: " + $g0PostRes.err)}
   $g0CheckJson=$g0PostRes.out|ConvertFrom-Json
   if(-not $g0CheckJson.ok){throw 'EXP_V5 G0 post-reservation PS routing check returned ok=false'}
   if($traceFile){Add-Content -LiteralPath $traceFile -Value '4_POST_RESERVATION_ROUTING_VERIFIED'}
   if($j.job_kind -eq 'DATACHECK'){
    $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
    $bindObj=@{reservation_id=[string]$batch.reservation_id;controller_reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$dcStem;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
    $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
    & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/M1_G0_DC_BINDING.json $bindB64"
    if($LASTEXITCODE -ne 0){throw 'EXP_V5 G0 DC reservation binding deploy failed before qsub'}
   }
  }elseif($isBootstrapDc){
   $bindObj=@{reservation_id=$resId;manifest_sha256=$digest.ToUpper();job_id=$Job;dc_job=$dcStem;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_DC_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 DC reservation binding deploy failed before qsub'}
  }elseif($rc03v4Stage1Pred){
    # RC03 V4 stage-1: the controller trust root that issued this exact
    # reservation emits the four contract files (descriptor, descriptor digest,
    # attempt authorisation, authorisation digest). They are staged atomically
    # into GETOUTDIR before qsub. The emission fails closed unless the live
    # manifest bytes, the managed issuance record and the exact reservation id
    # all mutually bind.
    $pythonExe=(Get-Command python -ErrorAction Stop).Source
    $trustRootHelper=Join-Path $repo 'scripts/hpc/rc03v4_stage1_trust_root.py'
    $stage1Out=Join-Path ([IO.Path]::GetTempPath()) ('rc03v4_stage1_'+[Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $stage1Out | Out-Null
    try{
     $emit=& $pythonExe $trustRootHelper --emit-contract-files --manifest $ManifestPath --reservation $resId --out-dir $stage1Out --root $repo | Out-String | ConvertFrom-Json
     if(-not $emit.ok){throw 'RC03 V4 stage-1 contract file emission failed'}
     $writeExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
     foreach($cfn in @('cb_exec_mode_v3.txt','cb_exec_mode_v3.sha256','cb_attempt_auth_v1.txt','cb_attempt_auth_v1.sha256')){
      $cfb64=[Convert]::ToBase64String([IO.File]::ReadAllBytes((Join-Path $stage1Out $cfn)))
      & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $writeExec $run/$cfn $cfb64"
      if($LASTEXITCODE -ne 0){throw "RC03 V4 stage-1 contract file deploy failed before qsub: $cfn"}
     }
    } finally {
     if(Test-Path -LiteralPath $stage1Out){Remove-Item -LiteralPath $stage1Out -Recurse -Force}
    }
   }elseif($standalonePred){
   # Standalone Case 3 SOLVE: deploy the uniquely bound
   # M1_MC_C3_SOLVE_BINDING.json and its scientific review evidence atomically
   # BEFORE qsub. The binding carries every accepted-predecessor, review and
   # allowance pin; the PBS verifier rejects missing/stale/unrelated/modified
   # evidence before any solver launch.
   $revPath=Join-Path $repo ([string]$batch.dependency_review_path)
   if(-not (Test-Path -LiteralPath $revPath)){throw 'Missing dependency_review_path before standalone Case 3 SOLVE submission'}
   $revSha=(Get-FileHash -LiteralPath $revPath -Algorithm SHA256).Hash.ToUpperInvariant()
   $revObj=Get-Content -LiteralPath $revPath -Raw -Encoding UTF8|ConvertFrom-Json
   if([string]$revObj.scientific_review -ne 'PASS'){throw 'Standalone SOLVE scientific review has not passed'}
   if(([string]$revObj.batch_manifest_sha256).ToLowerInvariant() -ne $digest){throw 'Standalone SOLVE scientific review manifest binding mismatch'}
   if([string]$revObj.authorization_correlation_id -ne $standalonePin.correlation){throw 'Standalone SOLVE scientific review Decision A correlation mismatch'}
   if([string]$revObj.predecessor_pbs_job_id -ne $standalonePin.pbs){throw 'Standalone SOLVE scientific review predecessor PBS job id mismatch'}
   if([string]$revObj.predecessor_reservation_id -ne $standalonePin.reservation){throw 'Standalone SOLVE scientific review predecessor reservation mismatch'}
   if(([string]$revObj.datacheck_receipt_sha256).ToUpperInvariant() -ne $standalonePin.receiptSha){throw 'Standalone SOLVE scientific review receipt binding mismatch'}
   $revB64=[Convert]::ToBase64String([IO.File]::ReadAllBytes($revPath))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/C3_STANDALONE_SOLVE_REVIEW.json $revB64"
   if($LASTEXITCODE -ne 0){throw 'Standalone Case 3 SOLVE scientific review deploy failed before qsub'}
    $bindObj=@{standalone_contract=$standaloneContract;job_id=$Job;solve_reservation_id=$resId;manifest_sha256=$digest.ToUpper();inp_sha256=([string]$batch.files.PSObject.Properties[$j.input].Value).ToUpper();uel_sha256=([string]$batch.files.PSObject.Properties[$j.user_subroutine].Value).ToUpper();external_predecessor_pbs_job_id=$standalonePin.pbs;external_predecessor_reservation=$standalonePin.reservation;external_predecessor_executed_manifest=$standalonePin.executedPrefix;external_predecessor_receipt_sha256=$standalonePin.receiptSha;expected_scientific_review_sha256=$revSha;authorization_correlation_id=$standalonePin.correlation;allowance_id=$standalonePin.allowance}
    if($standalonePin.ContainsKey('controllerReservation')){$bindObj['external_predecessor_controller_reservation']=$standalonePin.controllerReservation}
    if($standalonePin.ContainsKey('outcomeFile')){$bindObj['external_predecessor_outcome_sha256']=$standalonePin.outcomeSha;$bindObj['external_predecessor_attempt_verification_sha256']=$standalonePin.verificationSha;$bindObj['external_predecessor_submission_receipt_sha256']=$standalonePin.submissionReceiptSha}
    if($standalonePin.ContainsKey('continuationCorrelation')){$bindObj['continuation_authorization_correlation_id']=$standalonePin.continuationCorrelation}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_SOLVE_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Standalone Case 3 SOLVE cryptographic binding deploy failed before qsub'}
  }elseif($j.job_kind -eq 'SOLVE'){
   $revPath=Join-Path $repo $batch.dependency_review_path
   if(-not (Test-Path -LiteralPath $revPath)){throw 'Missing dependency_review_path before Case 3 SOLVE submission'}
   $revSha=(Get-FileHash $revPath).Hash.ToUpperInvariant()
   $revObj=Get-Content $revPath -Raw -Encoding UTF8|ConvertFrom-Json
   $revB64=[Convert]::ToBase64String([IO.File]::ReadAllBytes($revPath))
   $bindExec=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("import base64,os,pathlib,sys; p=pathlib.Path(sys.argv[1]); t=p.with_name(p.name+'.tmp.'+str(os.getpid())); t.write_bytes(base64.b64decode(sys.argv[2])); os.replace(t,p)"))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/N2_DC_SCIENTIFIC_REVIEW.json $revB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 SOLVE scientific review deploy failed before qsub'}
   $bindObj=@{solve_reservation_id=$resId;manifest_sha256=$digest.ToUpper();expected_dc_job=$dcStem;expected_dc_pbs_job_id=$revObj.predecessor_pbs_job_id;expected_dc_reservation_id=$revObj.predecessor_reservation_id;expected_dc_receipt_sha256=$revObj.datacheck_receipt_sha256.ToUpper();expected_scientific_review_sha256=$revSha;inp_sha256=$batch.files.PSObject.Properties[$j.input].Value.ToUpper();uel_sha256=$batch.files.PSObject.Properties[$j.user_subroutine].Value.ToUpper()}
   $bindB64=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($bindObj|ConvertTo-Json -Compress)))
   & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand "python3 -c 'import base64,sys;exec(base64.b64decode(sys.argv.pop(1)))' $bindExec $run/M1_MC_C3_SOLVE_BINDING.json $bindB64"
   if($LASTEXITCODE -ne 0){throw 'Case 3 SOLVE cryptographic binding deploy failed before qsub'}
  }
 }
 if($traceFile){Add-Content -LiteralPath $traceFile -Value '5_QSUB_INVOKE'}
 $result=& powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $remote
 $status=$LASTEXITCODE
 Write-Output $result
 if($status -ne 0){throw 'Submission status uncertain or failed; inspect scheduler and ledger; never repeat automatically'}
 $id=($result|Out-String).Trim()
 if($id -notmatch '^\d+\.mmaster02$'){throw 'Unrecognized scheduler response; reconcile scheduler; no retry'}
 $receipt=Join-Path $repo 'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
 $all=if(Test-Path -LiteralPath $receipt){Get-Content $receipt -Raw|ConvertFrom-Json}else{[pscustomobject]@{}}
 if(-not $all.PSObject.Properties[$digest]){$all|Add-Member -NotePropertyName $digest -NotePropertyValue ([pscustomobject]@{})}
 $entries=$all.PSObject.Properties[$digest].Value
 if($entries.PSObject.Properties[$Job]){throw "PBS accepted $id; previous receipt exists; reconcile without resubmission"}
 $entries|Add-Member -NotePropertyName $Job -NotePropertyValue @{pbs_job_id=$id;reservation_id=$resId;submitted_at=[DateTimeOffset]::UtcNow.ToString('o');command_sha256=$j.command_sha256}
 $tmp=$receipt+'.tmp';[IO.File]::WriteAllText($tmp,($all|ConvertTo-Json -Depth 20),[Text.UTF8Encoding]::new($false));Move-Item -LiteralPath $tmp -Destination $receipt -Force
 $name=[IO.Path]::GetFileNameWithoutExtension($j.pbs).Replace('submit_','')
 Add-Content -LiteralPath (Join-Path $repo 'project_coordination/HPC_JOB_LEDGER.csv') -Value "$id,$name,$run,,$submitQueue,$([DateTimeOffset]::UtcNow.ToString('o')),SUBMITTED,,STANDING_MODE1_V2_ACCEPTED_ONCE,$($batch.files.PSObject.Properties[$j.input].Value)"
 if($traceFile){Add-Content -LiteralPath $traceFile -Value '6_RECEIPT_RECORDED'}
 $notifyCmd=if($submitQueue -ceq 'entryq'){"bash $run/notify_mode1_submitted.sh $run $id $name entryq"}else{"bash $run/notify_mode1_submitted.sh $run $id $name"}
 & powershell -NoProfile -ExecutionPolicy Bypass -File .\.agents\scripts\Invoke-GuardedSsh.ps1 -RemoteCommand $notifyCmd
 if($LASTEXITCODE -ne 0){throw "PBS accepted $id; notification failed; preserve job and retry notification only"}
}finally{Pop-Location}
