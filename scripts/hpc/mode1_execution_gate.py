"""Technical execution checks and once-only accounting; no permission credentials.

The user removed per-job authorization on 2026-10-16. This module checks
qualified Mode-I manifests, resources, duplicates and scientific dependencies.
Historical controller permits and issuer pins are deliberately not consulted.
"""
import argparse
import base64
import contextlib
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
FROZEN_UEL = 'ce8d5edcd2911dcb018bb15275271f874e7ea62b8fb48cf4a8297469a83acdd6'
EXPERIMENTAL_OFFSET_UEL = 'ef92ed58dbe3ea921b48cb328128ab950ba2cafd698e05381e2b29f61412514d'
EXPERIMENTAL_IRREVERSIBLE_UEL = 'e72e00d338e355b370fc5ebabfe6679f49bc07458d333b642b593c6710b16dad'
EXPERIMENTAL_UNIFIED_12DOF_UEL = 'a33de85124681766ea362f11d28440c55f40dd85f7d80c19186e44c343d9129b'
EXPERIMENTAL_UNIFIED_12DOF_REPAIRED_UEL = 'ab0a5a71335ecb445e91ec13a645e280ff3310b561a5e78aba4a49c8e81dd8ac'
EXPERIMENTAL_STAGGERED_UEL = 'a0ebb58ddc0309d2afc2bf45c2ea3b74a8d2aba5719c05af1b69b57086afa633'
AMOR_SPLIT_UEL = '6778b6857c4acc83ebbb1f921947e089ba09910c8e2361f62863dae61f7491ff'
AMOR_SPLIT_UEL_V2 = '91612e94e7a2e3f30845ae80815ef4337f582044e25e33bed80072e4aec40243'
F1721_STAGGERED_COUPLING_UEL = '2eceb8b3b945d56a53d94b9d853f07d59bc2467901cd26df614d8ba3e5604e5c'
CASE3_COUPLED_UEL = 'df936c9f7d970902a3ba70cce0888c22f382644da9c3b15c4162d951da47e64e'
CASE3_INCR_U_CANDIDATE_UEL = '244b5a2c57f6877cf2e21848769f2a83c35e60d7e1d9727e937d1f5de0fed696'
CASE3_METHODC_ADAPTERS = ('mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1')

# ---------------------------------------------------------------------------
# RC03 V4 STAGE-1 EXACT EXPERIMENTAL QUALIFICATION ADAPTER (isolated revision).
# HND-C22R-ORCH55-20261215-001 W05/W06.  This candidate admits ONLY the exact
# proposed RC03 V4 stage-1 HOLD datacheck classification.  The trust-root and
# reservation binding implementation lives in the sibling isolated module
# rc03v4_stage1_trust_root.py and reuses this module's canonical once-only
# ledger file (project_coordination/MODE1_EXECUTION_LEDGER.json).
# ---------------------------------------------------------------------------
import importlib.util as _rc03v4_importlib_util
_RC03V4_LOCAL = Path(__file__).resolve().parent / 'rc03v4_stage1_trust_root.py'
_RC03V4_TRUST_ROOT_PATH = _RC03V4_LOCAL if _RC03V4_LOCAL.is_file() else (Path(__file__).resolve().parents[4] / 'scripts' / 'hpc' / 'rc03v4_stage1_trust_root.py')
_RC03V4_SPEC = _rc03v4_importlib_util.spec_from_file_location('rc03v4_stage1_trust_root', _RC03V4_TRUST_ROOT_PATH)
rc03v4 = _rc03v4_importlib_util.module_from_spec(_RC03V4_SPEC)
_RC03V4_SPEC.loader.exec_module(rc03v4)
RC03V4_STAGE1_ADAPTER = rc03v4.RC03V4_STAGE1_ADAPTER
RC03V4_STAGE1_TECHNICAL_STAGE = rc03v4.RC03V4_STAGE1_TECHNICAL_STAGE
_G0EXP5_TRUST_ROOT_PATH = Path(__file__).resolve().parent / 'exp_v5_g0_patch_trust_root.py'
_G0EXP5_SPEC = _rc03v4_importlib_util.spec_from_file_location('exp_v5_g0_patch_trust_root', _G0EXP5_TRUST_ROOT_PATH)
g0exp5 = _rc03v4_importlib_util.module_from_spec(_G0EXP5_SPEC)
_G0EXP5_SPEC.loader.exec_module(g0exp5)
G0_EXP5_ADAPTER = g0exp5.G0_ADAPTER
G0_EXP5_TECHNICAL_STAGE = g0exp5.G0_TECHNICAL_STAGE

# Owner-approved benchmark walltime exception; exact G0 contracts remain
# independently hash-pinned by the trust root and preflight.
NORMAL_BASELINE_36H_SOLVE_CONTRACTS = frozenset({
    'NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1',
})

NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS = frozenset({
    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE2R3_LONGQ_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND2_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND2M_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND3_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND4_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND5_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND6_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND7_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND8_SOLVE_V1',
})

def normal_baseline_walltime_limit(batch, job, is_g0_exp5):
    if (is_g0_exp5 and batch.get('stage') == 2 and job.get('job_kind') == 'SOLVE'
            and job.get('cpus') == 1 and job.get('memory_gb') == 16
            and job.get('execution') == 'single-rank serial' and job.get('queue') == 'entryq'):
        if batch.get('g0_qualification_contract') in NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS:
            return 168
        if batch.get('g0_qualification_contract') in NORMAL_BASELINE_36H_SOLVE_CONTRACTS:
            return 36
    return 12

# ---------------------------------------------------------------------------
# Case 3 STANDALONE SOLVE external-predecessor qualification
# (Agent 3, CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1, iter42
#  ORCH42-03 / HND-C22R-C07RECON-20261215-001 clarification 1).
#
# EXPLICIT OPT-IN, EXACT-PINNED CONTRACT. It cannot be activated by an
# arbitrary generic v2 manifest: every pin below is compared for exact
# equality against one authenticated physical predecessor + Decision A
# identity. A manifest that carries the opt-in marker but any mismatching
# field is REJECTED (never silently treated as a generic manifest).
# ---------------------------------------------------------------------------
CASE3_STANDALONE_SOLVE_CONTRACT = 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'
# PBS-side verifier source hash pinned identically in gate, preflight and
# Submit-Mode1Batch.ps1. The verifier module itself does NOT embed its own
# hash (fixed-point impossible); it verifies the attempt-local verifier bytes
# against manifest.files['case3_standalone_solve_binding.py'] instead, and the
# gate/preflight cross-check that manifest entry against this constant.
CASE3_STANDALONE_SOLVE_VERIFIER_FILE = 'case3_standalone_solve_binding.py'
CASE3_STANDALONE_SOLVE_VERIFIER_SHA256 = 'D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0'
CASE3_STANDALONE_SOLVE_PINS = {
    'C07': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'pbs_file': 'submit_C3_PROSP_C07_SOLVE.pbs',
        'authorization_correlation_id': 'HND-C22R-C07B45K-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json',
        'authorization_review_sha256': '75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC',
        'authorization_schema': 'C07_DECISION_A_GRANT_V1',
        'authorization_grant_key': 'C07_forward_solve',
        'authorization_grant_value': 'GRANT',
        'authorization_status_key': 'C07_forward_solve_status',
        'authorization_status_value': 'CONDITIONAL_RELEASE_NOT_YET_EXECUTABLE',
        'external_predecessor_pbs_job_id': '1428732.mmaster02',
        'external_predecessor_reservation': 'RES-C3PROSP-C07-DC-325',
        'external_predecessor_executed_manifest_prefix': 'C0AAB3F7',
        'external_predecessor_executed_manifest_sha256': 'C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D',
        'external_predecessor_executed_manifest_field_form': 'PREFIX',
        'external_predecessor_compliance_classification': 'TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE',
        'predecessor_schema': 'C07_DATACHECK_RECEIPT_JSON_V1',
        'predecessor_receipt_file': 'C3_PROSP_C07_DC_RECEIPT.json',
        'predecessor_receipt_sha256': '3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724',
        'predecessor_dat_sha256': '45F1D8ACBC6538EE4990F76242497BF7C024AAC47DE0B467AF388640761D6052',
        'predecessor_msg_sha256': 'E6CBBBACEE2ADC486A9001D80AD638A3A71EBD40D07D5D3666CDE3FE477A9C15',
        'predecessor_named_job_identity': 'CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::DATACHECK',
        'input_sha256': '684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'allowance_id': 'C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001',
        'allowance_max_submissions': 1,
        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,
        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,
    },
    # B45K fixed-mesh reference forward RIKS SOLVE (ORCH45 next_b45k_contract).
    # Every value is recovered from authenticated canonical records:
    #   Decision A origin     HND-C22R-B45KOUT-20261215-001 (A03C6730...)
    #   Decision A continuation HND-C22R-C07B45K-20261215-001 (75F91323...)
    #   predecessor PBS       1428728.mmaster02
    #   compute reservation   RES-C3B45K-RIKS-DC-B3E249 (exec_record / DC_OUTCOME)
    #   controller reservation RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC (ledger/receipt)
    #   executed manifest     7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016
    #   raw-hash closure      4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E
    #   allowance identity    B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001
    #     derivation: '<KEY>_FORWARD_SOLVE_CONDITIONAL_<correlation of the Decision A
    #     record that granted the one-shot allowance>' (for B45K the granting
    #     record is HND-C22R-B45KOUT-20261215-001: execution_authorization
    #     max_new_pbs_submissions=1, max_forward_solves=1, consumed=0,
    #     remaining=1; continued without new allowance by HND-C22R-C07B45K-20261215-001
    #     additional_B45K_forward_allowance=0). Maximum 1, consumed 0.
    # The manifest digest itself is NEVER pinned: reserve() derives
    # RES-M1C3-N2-<manifest_sha[:12]>-<job_id> from the live bytes.
    'B45K': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE.pbs',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KOUT-20261215-001.validated-response.json',
        'authorization_review_sha256': 'A03C67306FFE0614568B9CA1F5F6119CADDC623787FD9FED036AD1BE558017FB',
        'authorization_schema': 'B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1',
        'authorization_operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V1',
        'authorization_grant_value': 'GRANT',
        'authorization_status_value': 'CONDITIONAL_EXACT_SINGLE_JOB_RELEASE',
        'continuation_authorization_correlation_id': 'HND-C22R-C07B45K-20261215-001',
        'continuation_authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json',
        'continuation_authorization_review_sha256': '75F913236CA25BC9354A4EBA6B75524117A657CB7BD02E2F25C6528F633921EC',
        'continuation_authorization_status_value': 'CONTINUATION_OF_PREVIOUS_SINGLE_JOB_RELEASE_NOT_ADDITIONAL_AUTHORIZATION',
        'external_predecessor_pbs_job_id': '1428728.mmaster02',
        'external_predecessor_reservation': 'RES-C3B45K-RIKS-DC-B3E249',
        'external_predecessor_controller_reservation': 'RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC',
        'external_predecessor_executed_manifest_prefix': '7FC47681',
        'external_predecessor_executed_manifest_sha256': '7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016',
        'external_predecessor_executed_manifest_field_form': 'FULL_SHA256',
        'external_predecessor_compliance_classification': 'TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2',
        'external_predecessor_attempt_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_dc_1428728.mmaster02',
        'predecessor_schema': 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1',
        'predecessor_job_id': 'C3_B45K_RIKS_DC',
        'predecessor_receipt_file': 'B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json',
        'predecessor_receipt_sha256': '4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E',
        'predecessor_outcome_file': 'DC_OUTCOME.json',
        'predecessor_outcome_sha256': '27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C',
        'predecessor_attempt_verification_file': 'DC_ATTEMPT_LOCAL_VERIFICATION.json',
        'predecessor_attempt_verification_sha256': '1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338',
        'predecessor_submission_receipt_file': 'DC_SUBMISSION_RECEIPT.json',
        'predecessor_submission_receipt_sha256': 'A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997',
        'predecessor_executed_pbs_sha256': '299FB71B60557518994FE6B064B76B6190C726D4FBC76379AC9918C398E3D38B',
        'predecessor_command_sha256': 'cad9f054c272dc7ca47a77c8e611daab5e1d0c8cb5e6a738087ccba6fc70fc62',
        'predecessor_dat_sha256': 'F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B',
        'predecessor_msg_sha256': 'D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F',
        'predecessor_stdout_sha256': '8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349',
        'predecessor_exec_record_sha256': '3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3',
        'predecessor_energy_sha256': '378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5',
        'predecessor_named_job_identity': 'CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK',
        'input_sha256': 'B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'job_notifications_sha256': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'n2_execution_guard_sha256': 'E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21',
        'allowance_id': 'B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': CASE3_STANDALONE_SOLVE_VERIFIER_FILE,
        'verifier_sha256': CASE3_STANDALONE_SOLVE_VERIFIER_SHA256,
    },
    'B45K_V6': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE_V4',
        'variant_id': 'C3_B45K_RIKS_V6',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V6.pbs',
        'pbs_sha256': 'DE6D305AED5F0F82F36D1416CAA2323C76F19FE87DF0B450621ECF1AE295157C',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE_V4',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-V4-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KV6-20261216-001',
        'canonical_manifest_relpath': 'models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json',
        'manifest_sha256': '0BAB3D876DA85046AEB0C34FBCBED2BE2E9AB738A95EC0CE111E2847D0B497DD',
        'predecessor_verification_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV6-20261216-001.validated-response.json',
        'authorization_schema': 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1',
        'authorization_operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'external_predecessor_pbs_job_id': '1428728.mmaster02',
        'external_predecessor_reservation': 'RES-C3B45K-RIKS-DC-B3E249',
        'external_predecessor_controller_reservation': 'RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC',
        'external_predecessor_executed_manifest_prefix': '7FC47681',
        'external_predecessor_executed_manifest_sha256': '7FC4768112A3E2B900DF96770D475225D26B5888422024848523AAF3B022B016',
        'external_predecessor_executed_manifest_field_form': 'FULL_SHA256',
        'external_predecessor_compliance_classification': 'TECHNICAL_DATACHECK_PASS_ATTEMPT_LOCAL_IDENTITY_CONSISTENT_ARTIFACT_HASH_CLOSURE_COMPLETE_BOUND_V2',
        'external_predecessor_attempt_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_dc_1428728.mmaster02',
        'predecessor_schema': 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1',
        'predecessor_job_id': 'C3_B45K_RIKS_DC',
        'predecessor_receipt_file': 'B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json',
        'predecessor_receipt_sha256': '4D204188DA6FF44F1A7EDC0AE11C9542CFE2336AE5D8F9C9C6A40BB6A8FADA4E',
        'predecessor_outcome_file': 'DC_OUTCOME.json',
        'predecessor_outcome_sha256': '27F3999575E618B0754D67EBD881835437B8A82C71F7E43CCAAEB8F799AF802C',
        'predecessor_attempt_verification_file': 'DC_ATTEMPT_LOCAL_VERIFICATION.json',
        'predecessor_attempt_verification_sha256': '1AF7C7F879DE983FA684C8FB389AA4A859BEA743B18FDD0896CDBBDAE850D338',
        'predecessor_submission_receipt_file': 'DC_SUBMISSION_RECEIPT.json',
        'predecessor_submission_receipt_sha256': 'A2BD7553AC337C1FA5EBFB20731CEBE265B4DD773895A91AEBC953792E576997',
        'predecessor_executed_pbs_sha256': '299FB71B60557518994FE6B064B76B6190C726D4FBC76379AC9918C398E3D38B',
        'predecessor_command_sha256': 'cad9f054c272dc7ca47a77c8e611daab5e1d0c8cb5e6a738087ccba6fc70fc62',
        'predecessor_dat_sha256': 'F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B',
        'predecessor_msg_sha256': 'D4EE1B7DE2C543CDEBCF11777F30FB7B46DA0E828E7C075F18E1362929FABB0F',
        'predecessor_stdout_sha256': '8EC02E44B6A8FE3B69DF900FE079AC92162AFEFABF21BFDD4BC882F33EE8B349',
        'predecessor_exec_record_sha256': '3E10653666100876FC955BE0407EDA39BE2F282C025F4C58D8E5B98C694A06D3',
        'predecessor_energy_sha256': '378271BB8AB1CB377980B1642752C1E04833B85E86471066B022F7A23ADE7AD5',
        'predecessor_named_job_identity': 'CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK',
        'input_sha256': 'B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9',
        'uel_sha256': 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6',
        'job_notifications_sha256': '41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11',
        'n2_execution_guard_sha256': 'E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21',
        'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV6-20261216-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': 'case3_standalone_solve_binding_v5.py',
        'verifier_sha256': '9C246FB9E2D38174242BADE813038E2932E80E89AC2194B568BB03EE0BC3B82D',
    },
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(command):
    return ' '.join(command.strip().split())


def load(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        try:return json.load(stream)
        except json.JSONDecodeError as error:raise ValueError('Malformed execution metadata: '+str(path)) from error


def _standalone_executed_manifest_field_matches(value, pin):
    value = str(value or '').upper()
    if pin.get('external_predecessor_executed_manifest_field_form') == 'FULL_SHA256':
        return value == pin['external_predecessor_executed_manifest_sha256'].upper()
    return value == pin['external_predecessor_executed_manifest_prefix'].upper()


def _require_pinned_files(files, pin, standalone):
    marker = 'Standalone SOLVE' if standalone else 'External predecessor'
    for file_key, sha_key, label in (
            ('predecessor_receipt_file', 'predecessor_receipt_sha256', 'accepted predecessor receipt'),
            ('predecessor_outcome_file', 'predecessor_outcome_sha256', 'predecessor outcome record'),
            ('predecessor_attempt_verification_file', 'predecessor_attempt_verification_sha256',
             'predecessor attempt-local verification record'),
            ('predecessor_submission_receipt_file', 'predecessor_submission_receipt_sha256',
             'predecessor submission receipt')):
        if file_key in pin:
            require(files.get(pin[file_key]) == pin[sha_key].lower(),
                    marker + ' ' + label + ' missing or hash mismatch: ' + pin[file_key])
    if 'verifier_file' in pin:
        require(pin['verifier_file'] in (CASE3_STANDALONE_SOLVE_VERIFIER_FILE, 'case3_standalone_solve_binding_v5.py'),
                'Standalone SOLVE verifier file pin mismatch')
        require(files.get(pin['verifier_file']) == pin['verifier_sha256'].lower(),
                'Standalone SOLVE verifier source hash differs from the pinned verifier')
    for sha_key, file_name in (('job_notifications_sha256', 'job_notifications.sh'),
                               ('n2_execution_guard_sha256', 'n2_execution_guard.py')):
        if sha_key in pin:
            require(files.get(file_name) == pin[sha_key].lower(),
                    'Standalone SOLVE pinned support file hash mismatch: ' + file_name)


def case3_standalone_solve_pin(batch):
    """Exact opt-in predicate for the standalone Case 3 SOLVE external predecessor.

    Returns (key, pin) only when the manifest explicitly opts in AND every
    pinned physical/authorization field matches exactly. Returns (None, None)
    for any manifest that does not opt in (existing routes unchanged). Raises
    ValueError whenever opt-in fields are present but wrong or incomplete, so a
    partially/incorrectly marked manifest can never fall back to the generic
    depends_on=[] route.
    """
    contract = batch.get('standalone_solve_contract')
    opted_in = (contract is not None
                or batch.get('external_predecessor_required') is True
                or batch.get('external_predecessor_pbs_job_id') is not None
                or batch.get('external_predecessor_reservation') is not None)
    if not opted_in:
        return None, None
    require(contract == CASE3_STANDALONE_SOLVE_CONTRACT, 'Unknown standalone SOLVE contract')
    key = str(batch.get('standalone_solve_contract_key') or '').strip()
    require(key in CASE3_STANDALONE_SOLVE_PINS, 'Unknown standalone SOLVE contract identity')
    pin = CASE3_STANDALONE_SOLVE_PINS[key]
    jobs = batch.get('jobs') or []
    require(batch.get('adapter') == pin['adapter'] and len(jobs) == 1,
            'Standalone SOLVE requires adapter mode1-qualified-batch-v2 and exactly one job')
    job = jobs[0]
    require(job.get('job_kind') == pin['job_kind'] and job.get('depends_on') == [],
            'Standalone SOLVE job must be SOLVE with depends_on=[]')
    require(batch.get('max_submissions') == 1 and job.get('max_submissions') == 1
            and batch.get('automatic_retry') is False
            and batch.get('allowance_max_submissions') == pin.get('allowance_max_submissions', 1)
            and job.get('retry', False) is False,
            'Standalone SOLVE must be one-shot with automatic_retry=false')
    require(batch.get('external_predecessor_required') is True,
            'Standalone SOLVE requires external_predecessor_required=true')
    require(str(batch.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],
            'Standalone SOLVE Decision A correlation identity mismatch')
    if 'authorization_review_sha256' in pin:
        require(str(batch.get('authorization_review_sha256') or '').upper()
                == pin['authorization_review_sha256'].upper(),
                'Standalone SOLVE Decision A review record hash mismatch')
    require(str(batch.get('external_predecessor_pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'Standalone SOLVE external predecessor PBS job id mismatch')
    require(str(batch.get('external_predecessor_reservation') or '') == pin['external_predecessor_reservation'],
            'Standalone SOLVE external predecessor reservation mismatch')
    if 'external_predecessor_controller_reservation' in pin:
        require(str(batch.get('external_predecessor_controller_reservation') or '')
                == pin['external_predecessor_controller_reservation'],
                'Standalone SOLVE external predecessor controller reservation mismatch')
    require(_standalone_executed_manifest_field_matches(
                batch.get('external_predecessor_executed_manifest'), pin),
            'Standalone SOLVE external predecessor executed-manifest identity mismatch')
    require(str(batch.get('external_predecessor_compliance_classification') or '')
            == pin['external_predecessor_compliance_classification'],
            'Standalone SOLVE external predecessor compliance classification mismatch')
    require(str(batch.get('external_predecessor_receipt_file') or '') == pin['predecessor_receipt_file'],
            'Standalone SOLVE external predecessor receipt file mismatch')
    require(str(batch.get('external_predecessor_receipt_sha256') or '').upper()
            == pin['predecessor_receipt_sha256'].upper(),
            'Standalone SOLVE external predecessor receipt hash mismatch')
    for field, sha_key in (('external_predecessor_outcome_file', 'predecessor_outcome_file'),
                           ('external_predecessor_outcome_sha256', 'predecessor_outcome_sha256'),
                           ('external_predecessor_attempt_verification_file', 'predecessor_attempt_verification_file'),
                           ('external_predecessor_attempt_verification_sha256', 'predecessor_attempt_verification_sha256'),
                           ('external_predecessor_submission_receipt_file', 'predecessor_submission_receipt_file'),
                           ('external_predecessor_submission_receipt_sha256', 'predecessor_submission_receipt_sha256')):
        if sha_key in pin:
            expected = pin[sha_key]
            got = str(batch.get(field) or '')
            if sha_key.endswith('_sha256'):
                got, expected = got.upper(), expected.upper()
            require(got == expected,
                    'Standalone SOLVE external predecessor evidence identity mismatch: ' + field)
    require(str(batch.get('input_sha256') or '').lower() == pin['input_sha256'].lower(),
            'Standalone SOLVE immutable input hash mismatch')
    require(str(batch.get('uel_sha256') or '').lower() == pin['uel_sha256'].lower(),
            'Standalone SOLVE immutable UEL hash mismatch')
    require(str(batch.get('allowance_id') or '') == pin['allowance_id'],
            'Standalone SOLVE one-shot allowance identity mismatch')
    require(str(batch.get('review_correlation_id') or '') == pin['authorization_correlation_id'],
            'Standalone SOLVE review_correlation_id must equal the Decision A correlation identity')
    if 'continuation_authorization_correlation_id' in pin:
        require(str(batch.get('continuation_review_correlation_id') or '')
                == pin['continuation_authorization_correlation_id'],
                'Standalone SOLVE continuation Decision A correlation identity mismatch')
        require(str(batch.get('continuation_authorization_review_sha256') or '').upper()
                == pin['continuation_authorization_review_sha256'].upper(),
                'Standalone SOLVE continuation Decision A review record hash mismatch')
    if 'job_id' in pin:
        require(str(job.get('id') or '') == pin['job_id'],
                'Standalone SOLVE job identity mismatch')
    if 'operation_id' in pin:
        require(str(batch.get('operation_id') or '') == pin['operation_id'],
                'Standalone SOLVE operation identity mismatch')
    if 'campaign_id' in pin:
        require(str(batch.get('campaign_id') or '') == pin['campaign_id'],
                'Standalone SOLVE campaign identity mismatch')
    if 'remote_run_dir' in pin:
        require(str(batch.get('remote_run_dir') or '') == pin['remote_run_dir'],
                'Standalone SOLVE remote run directory mismatch')
    if 'pbs_file' in pin:
        require(str(job.get('pbs') or '') == pin['pbs_file'],
                'Standalone SOLVE PBS script identity mismatch')
    if 'cpus' in pin:
        require(job.get('cpus') == pin['cpus'],
                'Standalone SOLVE resource envelope mismatch: cpus')
    if 'memory_gb_max' in pin:
        require(type(job.get('memory_gb')) is int and 1 <= job['memory_gb'] <= pin['memory_gb_max'],
                'Standalone SOLVE resource envelope mismatch: memory_gb')
    if 'walltime_hours_max' in pin:
        require(type(job.get('walltime_hours')) is int
                and 1 <= job['walltime_hours'] <= pin['walltime_hours_max'],
                'Standalone SOLVE resource envelope mismatch: walltime_hours')
    require(job.get('execution') == 'single-rank serial' and job.get('queue') == 'entry_imfdfkmq',
            'Standalone SOLVE must remain single-rank serial on entry_imfdfkmq')
    # Mirrored per-job predecessor fields (canonical B45K V2 carries both
    # top-level and jobs[0] copies) must never disagree with the top-level pins.
    for field in ('external_predecessor_pbs_job_id', 'external_predecessor_reservation',
                  'external_predecessor_controller_reservation',
                  'external_predecessor_executed_manifest',
                  'external_predecessor_compliance_classification',
                  'external_predecessor_receipt_file', 'external_predecessor_receipt_sha256',
                  'external_predecessor_outcome_file', 'external_predecessor_outcome_sha256',
                  'external_predecessor_attempt_verification_file',
                  'external_predecessor_attempt_verification_sha256',
                  'external_predecessor_submission_receipt_file',
                  'external_predecessor_submission_receipt_sha256'):
        if field in job and batch.get(field) is not None:
            got, top = str(job.get(field) or ''), str(batch.get(field) or '')
            if field.endswith('_sha256') or field == 'external_predecessor_executed_manifest':
                got, top = got.upper(), top.upper()
            require(got == top, 'Standalone SOLVE job/top-level predecessor field mismatch: ' + field)
    for field, pin_key in (('input_sha256', 'input_sha256'), ('uel_sha256', 'uel_sha256')):
        if field in job:
            require(str(job.get(field) or '').lower() == pin[pin_key].lower(),
                    'Standalone SOLVE job-level ' + field + ' mismatch')
    files = batch.get('files') or {}
    require(files.get(job.get('input')) == pin['input_sha256'].lower(),
            'Standalone SOLVE job input hash differs from the pinned immutable deck')
    require(files.get(job.get('user_subroutine')) == pin['uel_sha256'].lower(),
            'Standalone SOLVE UEL hash differs from the pinned frozen UEL')
    _require_pinned_files(files, pin, standalone=True)
    return key, pin


def load_decision_response(path):
    """Parse an authenticated bridge validated-response wrapper (inner JSON)."""
    record = load(path)
    if isinstance(record, dict) and isinstance(record.get('response'), str):
        text = record['response'].strip()
        if text.startswith('```'):
            text = text.split('\n', 1)[1] if '\n' in text else ''
            text = text.rsplit('```', 1)[0]
        record = json.loads(text)
    require(isinstance(record, dict), 'Malformed Decision A review record: ' + str(path))
    return record


def _open_authenticated_review(relpath, expected_sha, root, label):
    review_path = (root / relpath).resolve()
    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),
            label + ' review outside bridge_thesis_review')
    require(review_path.is_file(), label + ' authenticated review record missing')
    require(digest(review_path.read_bytes()).upper() == expected_sha.upper(),
            label + ' authenticated review record bytes differ from the pinned record')
    return load_decision_response(review_path)


def _verify_b45k_decision_a_records(pin, root):
    """B45K Decision A chain: original grant + continuation (ORCH45 contract).

    Original HND-C22R-B45KOUT-20261215-001 granted the one-shot allowance
    (CONDITIONAL_EXACT_SINGLE_JOB_RELEASE, 1 submission, 0 consumed, 1
    remaining, 1 CPU / 16 GB / 8 h / 0 retries). Continuation
    HND-C22R-C07B45K-20261215-001 recognises the same single allowance without
    creating a second one (new_additional_allowance=0). Both exact review
    record byte hashes are pinned; either mismatch fails closed.
    """
    primary = _open_authenticated_review(
        pin['authorization_review_relpath'], pin['authorization_review_sha256'],
        root, 'B45K original Decision A')
    require(str(primary.get('correlation_id') or '') == pin['authorization_correlation_id'],
            'Decision A correlation id mismatch')
    require(primary.get('decision') == 'APPROVE', 'Decision A review decision is not APPROVE')
    require(primary.get('task_id') == 'METHOD_C_CASE3_FIXED_REFERENCE_SEVERANCE_V1'
            and primary.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
            'B45K original Decision A task/goal identity mismatch')
    require(primary.get('decision_A_forward_solve') == pin['authorization_grant_value']
            and primary.get('decision_A_status') == pin['authorization_status_value'],
            'B45K original Decision A does not grant the conditional single forward solve')
    execution = primary.get('execution_authorization') or {}
    require(execution.get('operation_id') == pin['authorization_operation_id']
            and execution.get('authorization_type') == 'CONDITIONAL_SINGLE_EXECUTION',
            'B45K original Decision A execution authorization identity mismatch')
    require(str(execution.get('candidate_input_sha256') or '').upper()
            == pin['input_sha256'].upper()
            and str(execution.get('uel_sha256') or '').upper() == pin['uel_sha256'].upper(),
            'B45K original Decision A immutable input/UEL mismatch')
    require(str(execution.get('predecessor_datacheck_job') or '') == pin['external_predecessor_pbs_job_id']
            and str(execution.get('predecessor_datacheck_reservation') or '')
            == pin['external_predecessor_reservation'],
            'B45K original Decision A predecessor identity mismatch')
    require(execution.get('max_new_pbs_submissions') == 1
            and execution.get('max_forward_solves') == 1
            and execution.get('max_additional_datachecks') == 0
            and execution.get('submissions_consumed_under_this_new_authorization') == 0
            and execution.get('remaining_submissions_under_this_new_authorization') == 1
            and execution.get('cpus') == pin['cpus']
            and execution.get('memory_gb_max') == pin['memory_gb_max']
            and execution.get('walltime_hours_max') == pin['walltime_hours_max']
            and execution.get('automatic_retries') == 0
            and execution.get('retry') is False,
            'B45K original Decision A allowance/resource envelope mismatch')
    continuation = _open_authenticated_review(
        pin['continuation_authorization_review_relpath'],
        pin['continuation_authorization_review_sha256'],
        root, 'B45K continuation Decision A')
    require(str(continuation.get('correlation_id') or '')
            == pin['continuation_authorization_correlation_id'],
            'B45K continuation Decision A correlation id mismatch')
    require(continuation.get('decision') == 'APPROVE',
            'B45K continuation Decision A review decision is not APPROVE')
    require(continuation.get('task_id') == 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
            and continuation.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
            'B45K continuation Decision A task/goal identity mismatch')
    decision_a = continuation.get('decision_A') or {}
    require(decision_a.get('B45K_forward_solve') == pin['authorization_grant_value']
            and decision_a.get('B45K_forward_solve_status')
            == pin['continuation_authorization_status_value'],
            'B45K continuation Decision A does not continue the existing single-job release')
    accounting = continuation.get('accounting_disposition') or {}
    require(accounting.get('additional_B45K_forward_allowance') == 0
            and accounting.get('B45K_existing_single_allowance') == 'PRESERVE_AND_RECONCILE'
            and accounting.get('maximum_total_forward_solve_submissions_across_both_operations') == 2,
            'B45K continuation Decision A accounting disposition mismatch')
    matches = [entry for entry in (continuation.get('execution_authorizations') or [])
               if isinstance(entry, dict)
               and entry.get('operation_id') == pin['authorization_operation_id']]
    require(len(matches) == 1, 'B45K continuation Decision A operation entry missing or ambiguous')
    entry = matches[0]
    require(entry.get('decision_A') == pin['authorization_grant_value']
            and entry.get('authorization_type')
            == 'RECOGNITION_AND_CONTINUATION_OF_EXISTING_SINGLE_JOB_RELEASE'
            and entry.get('original_release') == pin['authorization_correlation_id']
            and str(entry.get('candidate_input_sha256') or '').upper() == pin['input_sha256'].upper()
            and str(entry.get('uel_sha256') or '').upper() == pin['uel_sha256'].upper()
            and str(entry.get('predecessor_datacheck_job') or '')
            == pin['external_predecessor_pbs_job_id']
            and entry.get('maximum_forward_submissions_across_both_review_transactions') == 1
            and entry.get('new_additional_allowance') == 0
            and entry.get('cpus') == pin['cpus']
            and entry.get('memory_gb_max') == pin['memory_gb_max']
            and entry.get('walltime_hours_max') == pin['walltime_hours_max']
            and entry.get('automatic_retries') == 0
            and entry.get('max_additional_datachecks') == 0,
            'B45K continuation Decision A operation entry mismatch')
    return {'primary': primary, 'continuation': continuation}


def _require_hex64_exact(val, expected_upper, label):
    require(isinstance(val, str) and bool(re.fullmatch(r'[A-Fa-f0-9]{64}', val)),
            label + ' must be a mandatory non-empty 64-character hex SHA-256')
    require(val.upper() == str(expected_upper or '').upper(),
            label + ' mismatch vs pinned identity')
    return val.upper()


def _verify_b45k_v4_decision_a_record(batch, pin, root, manifest_path=None):
    # BLOCK-03: require candidate manifest_path and bind exact candidate bytes == canonical V6 manifest.
    require(manifest_path is not None, 'B45K V6 Decision A requires explicit candidate manifest_path')
    cand_path = Path(manifest_path).resolve()
    require(cand_path.is_file(), 'B45K V6 candidate manifest file missing')
    canon_path = (root / pin['canonical_manifest_relpath']).resolve()
    require(canon_path.is_file(), 'B45K V6 canonical manifest file missing')
    cand_bytes = cand_path.read_bytes()
    canon_bytes = canon_path.read_bytes()
    cand_sha = digest(cand_bytes).upper()
    canon_sha = digest(canon_bytes).upper()
    require(cand_path == canon_path and cand_sha == canon_sha == pin['manifest_sha256'].upper(),
            'B45K V6 candidate manifest path or bytes differ from pinned canonical V6 manifest')
    require(json.loads(cand_bytes.decode('utf-8-sig')) == batch,
            'B45K V6 parsed batch differs from candidate manifest bytes')

    # BLOCK-02: require authenticated outer PAD/Tampermonkey validated-response envelope (never bare inner JSON).
    review_path = (root / pin['authorization_review_relpath']).resolve()
    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),
            'B45K V6 Decision A review outside bridge_thesis_review')
    require(review_path.name.endswith('.validated-response.json') and review_path.is_file(),
            'B45K V6 authenticated .validated-response.json missing')
    outer = load(review_path)
    require(isinstance(outer, dict) and 'status' in outer and 'bridge_handoff_id' in outer and 'response' in outer,
            'B45K V6 Decision A requires canonical outer bridge envelope (bare inner JSON rejected)')
    require(outer.get('status') == 'OK', 'B45K V6 bridge transport status is not OK')
    require(outer.get('bridge_handoff_id') == pin['authorization_correlation_id'],
            'B45K V6 bridge handoff correlation mismatch')
    copied_raw = outer.get('copied_at')
    require(isinstance(copied_raw, str) and bool(copied_raw.strip()),
            'B45K V6 outer bridge envelope missing copied_at timestamp')
    try:
        copied_dt = datetime.fromisoformat(copied_raw.strip().replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('B45K V6 outer bridge copied_at malformed: ' + str(exc))
    require(copied_dt.tzinfo is not None and copied_dt >= datetime(2026, 12, 16, 0, 0, tzinfo=timezone.utc),
            'B45K V6 outer bridge copied_at stale or timezone-naive')
    require(isinstance(outer.get('response'), str) and bool(outer['response'].strip()),
            'B45K V6 outer bridge response payload empty')

    record = load_decision_response(review_path)
    require(not record.get('synthetic_test') and not record.get('is_synthetic_fixture'),
            'B45K V6 synthetic test fixture cannot authorize live execution')
    require(record.get('protocol') == 'INDEPENDENT_STRUCTURED_REVIEW_V1',
            'B45K V6 Decision A protocol mismatch')
    require(record.get('correlation_id') == pin['authorization_correlation_id'],
            'B45K V6 Decision A correlation id mismatch')
    require(record.get('task_id') == 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
            and record.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
            'B45K V6 Decision A task/goal identity mismatch')
    require(record.get('master_goal_status') == 'OPEN',
            'B45K V6 Decision A master_goal_status must be OPEN')
    require(record.get('decision') == 'APPROVE', 'B45K V6 Decision A review decision is not APPROVE')

    # BLOCK-01: enforce all 6 exact mandatory execution_authorization fields without optional guards or aliases.
    ex = record.get('execution_authorization')
    require(isinstance(ex, dict), 'B45K V6 Decision A execution_authorization object required')
    require(ex.get('operation_id') == pin['authorization_operation_id'],
            'B45K V6 Decision A operation_id mismatch')
    require(type(ex.get('max_new_pbs_submissions')) is int and ex['max_new_pbs_submissions'] == 1,
            'B45K V6 Decision A max_new_pbs_submissions must be integer 1')
    require(type(ex.get('automatic_retries')) is int and ex['automatic_retries'] == 0,
            'B45K V6 Decision A automatic_retries must be integer 0')
    _require_hex64_exact(ex.get('manifest_sha256'), cand_sha, 'B45K V6 Decision A manifest_sha256')
    _require_hex64_exact(ex.get('pbs_sha256'), pin['pbs_sha256'], 'B45K V6 Decision A pbs_sha256')
    _require_hex64_exact(ex.get('verifier_sha256'), pin['verifier_sha256'], 'B45K V6 Decision A verifier_sha256')
    return record


def verify_decision_a_record(batch, pin, root=ROOT, manifest_path=None):
    """Decision A identity: exact authenticated review bytes + grant of the allowance."""
    if pin.get('authorization_schema') == 'B45K_V6_SINGLE_EXECUTION_RELEASE_V1':
        return _verify_b45k_v4_decision_a_record(batch, pin, root, manifest_path=manifest_path)
    if pin.get('authorization_schema') == 'B45K_SINGLE_EXECUTION_OUTCOME_REVIEW_V1':
        return _verify_b45k_decision_a_records(pin, root)
    review_path = (root / pin['authorization_review_relpath']).resolve()
    require(review_path.is_relative_to((root / 'project_coordination/bridge_thesis_review').resolve()),
            'Decision A review outside bridge_thesis_review')
    require(review_path.is_file(), 'Decision A authenticated review record missing')
    require(digest(review_path.read_bytes()).upper() == pin['authorization_review_sha256'].upper(),
            'Decision A authenticated review record bytes differ from the pinned record')
    record = load_decision_response(review_path)
    require(str(record.get('correlation_id') or '') == pin['authorization_correlation_id'],
            'Decision A correlation id mismatch')
    require(record.get('decision') == 'APPROVE', 'Decision A review decision is not APPROVE')
    require(record.get('task_id') == 'METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1'
            and record.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1',
            'Decision A task/goal identity mismatch')
    decision_a = record.get('decision_A') or {}
    require(decision_a.get(pin['authorization_grant_key']) == pin['authorization_grant_value'],
            'Decision A does not grant the standalone Case 3 forward solve')
    require(decision_a.get(pin['authorization_status_key']) == pin['authorization_status_value'],
            'Decision A forward-solve allowance status mismatch')
    return record


def verify_standalone_pbs_contract(text, pin):
    """Unconditional fail-closed verifier invocation before Abaqus in the PBS body.

    Shared textual contract enforced by gate.validate_manifest and
    preflight_package49_authorization.check on the exact staged PBS bytes
    (ORCH45-A3-08). Any PBS that reaches `abaqus job=` without first invoking
    the pinned binding verifier with every required evidence argument is
    rejected fail-closed.
    """
    require(isinstance(text, str) and 'set -euo pipefail' in text,
            'Standalone SOLVE PBS must run under set -euo pipefail')
    if pin.get('pbs_job_name'):
        require('#PBS -N ' + pin['pbs_job_name'] in text,
                'Standalone SOLVE PBS job name directive mismatch')
    if pin.get('pbs_sha256'):
        require(digest(text.encode('utf-8')).upper() == pin['pbs_sha256'].upper(),
                'Standalone SOLVE PBS script bytes differ from pinned V5 hash')
    if pin.get('pbs_guard_reservation_id'):
        require(pin['pbs_guard_reservation_id'] in text,
                'Standalone SOLVE PBS guard reservation identity missing')
    logical = text.replace('\\\r\n', ' ').replace('\\\n', ' ').splitlines()
    verifier = pin['verifier_file']
    required_flags = ['--attempt-dir', '--manifest', '--binding', '--inp', '--uel',
                      '--review', '--receipt']
    if pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
        required_flags += ['--outcome', '--verification', '--submission-receipt']
    verifier_idx = None
    for idx, line in enumerate(logical):
        if verifier in line and 'python3' in line:
            require(all(flag in line for flag in required_flags),
                    'Standalone SOLVE PBS verifier invocation missing required evidence argument')
            verifier_idx = idx
            break
    require(verifier_idx is not None,
            'Standalone SOLVE PBS must invoke the fail-closed binding verifier before Abaqus')
    abaqus_idx = None
    for idx, line in enumerate(logical):
        stripped = line.strip()
        if stripped.startswith('#'):
            continue
        if ('--' in line and 'abaqus job=' in line) or (
                'n2_execution_guard.py' in line and 'abaqus job=' in line):
            abaqus_idx = idx
            break
    require(abaqus_idx is not None,
            'Standalone SOLVE PBS must contain the guarded Abaqus launch line')
    require(verifier_idx < abaqus_idx,
            'Standalone SOLVE PBS verifier must execute before the Abaqus launch')
    return verifier_idx, abaqus_idx


def manifest_path_for_key(key, root=ROOT, record=None):
    """Live manifest path whose bytes still hash to the ledger key (else None)."""
    record = record or (read_ledger(root).get('batches') or {}).get(key) or {}
    path = record.get('manifest_path')
    if path and Path(path).is_file() and digest(Path(path).read_bytes()) == key:
        return Path(path)
    return None


def validate_manifest(path, root=ROOT):
    path=Path(path).resolve()
    require(path.is_relative_to((root/'models/pandey_kumar_mode1').resolve()), 'Manifest outside Mode-I models')
    batch=load(path)
    require(batch.get('adapter') in ('mode1-qualified-batch-v2', 'mode1-case3-methodc-v1', 'mode1-case3-methodc-incr-u-v1', 'mode1-experimental-offset-v1', 'mode1-continuum-preanalysis-v1', 'mode1-uel-trace-v1', 'mode1-pdas-iterative-v1', 'mode1-experimental-irrev-v1', 'mode1-experimental-12dof-v1', 'mode1-experimental-staggered-v1', 'mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1', 'mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1', RC03V4_STAGE1_ADAPTER, G0_EXP5_ADAPTER) and batch.get('scientific_scope') in ('MODE1', 'FIVE_HOLE'), 'Qualified manifest required')
    require(batch.get('technical_stage') in ('C1-0','C1-1','C1-2','CASE3_METHOD_C_N2','MODE1_BASELINE','EXPERIMENTAL_OFFSET','CONTINUUM_PREANALYSIS','UEL_TRACE','EXPERIMENTAL_IRREVERSIBLE','STAGGERED_SOLVER','FIVE_HOLE_AMOR','FIVE_HOLE_ADAPTED','FIVE_HOLE_CAUSAL_PILOT','PYTHON_COUPLED_NEWTON', RC03V4_STAGE1_TECHNICAL_STAGE, G0_EXP5_TECHNICAL_STAGE), 'Outside active scientific stages')
    require(batch.get('automatic_retry') is False, 'Blind automatic retries disallowed')
    jobs=batch['jobs']
    require(1 <= len(jobs)==batch['max_submissions'] <= 2, 'Batch must contain 1-2 named jobs')
    require(len({j['id'] for j in jobs})==len(jobs), 'Duplicate job IDs')
    run=batch.get('remote_run_dir','')
    require(re.fullmatch(r'/scratch(?:9|temp)/pr21vyci/runs/mode1_[a-z0-9_/]+',run) and '..' not in run,'Unsafe scratch directory')
    files={}
    for name,expected in batch['files'].items():
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*',name) and re.fullmatch(r'[0-9a-f]{64}',expected),'Unsafe filename/digest')
        actual=digest((path.parent/name).read_bytes())
        require(actual==expected,'Candidate hash mismatch: '+name)
        files[name]=actual
    is_experimental = (batch.get('adapter') == 'mode1-experimental-offset-v1' or batch.get('configuration') == 'EXPERIMENTAL_OFFSET')
    is_experimental_irrev = (batch.get('adapter') == 'mode1-experimental-irrev-v1' or batch.get('configuration') == 'STAGGERED_IRREVERSIBLE')
    is_experimental_12dof = (batch.get('adapter') == 'mode1-experimental-12dof-v1' or batch.get('configuration') in ('UNIFIED_12DOF_ACTIVE_SET', 'UNIFIED_12DOF_AUTONOMOUS_ACTIVE_SET'))
    is_experimental_staggered = (batch.get('adapter') == 'mode1-experimental-staggered-v1' or batch.get('configuration') == 'STAGGERED_SOLVER')
    is_five_hole_amor = (batch.get('adapter') in ('mode1-five-hole-amor-v1', 'mode1-five-hole-amor-v2', 'mode1-five-hole-staggered-v1', 'five-hole-qualified-batch-v1') or batch.get('configuration') in ('FIVE_HOLE_AMOR', 'FIVE_HOLE_STAGGERED') or batch.get('technical_stage') in ('FIVE_HOLE_AMOR', 'FIVE_HOLE_ADAPTED', 'FIVE_HOLE_CAUSAL_PILOT') or batch.get('scientific_scope') == 'FIVE_HOLE')
    is_continuum = (batch.get('adapter') == 'mode1-continuum-preanalysis-v1' or batch.get('configuration') == 'CONTINUUM_PREANALYSIS')
    is_trace = batch.get('adapter') == 'mode1-uel-trace-v1'
    is_case3_method_c = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
    is_case3_incr_u = (batch.get('adapter') == 'mode1-case3-methodc-incr-u-v1')
    is_python_cn = (batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'))
    is_method_c_demo = (batch.get('batch_name', '').startswith('MODE1_METHOD_C') or 'demo' in str(path).lower())
    UEL_EXPERIMENTAL_RC03V4 = rc03v4.UEL_SHA.lower()
    is_rc03v4_stage1 = (batch.get('adapter') == RC03V4_STAGE1_ADAPTER)
    # Fail-closed: any RC03 V4 stage-1 marker without the isolated adapter must
    # never fall through to the frozen generic route.
    if (not is_rc03v4_stage1) and (
            batch.get('technical_stage') == RC03V4_STAGE1_TECHNICAL_STAGE
            or batch.get('stage1_qualification_contract') in (rc03v4.RC03V4_STAGE1_CONTRACT_ID, rc03v4.RC03V4_R3_STAGE1_CONTRACT_ID)
            or any(str(name).startswith('f42_mixed_uel_restart_aware_rc03_v4') for name in files)
            or any(h in (UEL_EXPERIMENTAL_RC03V4, rc03v4.RC03V4_R3_UEL_SHA.lower()) for h in [str(v).lower() for v in files.values()])):
        require(False, 'RC03 V4 stage-1 classification requires the isolated experimental qualification adapter')
    is_g0_exp5 = (batch.get('adapter') == G0_EXP5_ADAPTER)
    if (not is_g0_exp5) and (
            batch.get('technical_stage') == G0_EXP5_TECHNICAL_STAGE
            or batch.get('g0_qualification_contract') in tuple(g0exp5.G0_PROFILES)
            or g0exp5.EXP_V5_FILENAME in files
            or any(str(v).lower() == g0exp5.EXP_V5_UEL_SHA.lower() for v in files.values())):
        require(False, 'EXP_V5 G0 experimental source requires isolated adapter mode1-exp-v5-g0-patch-v1')
    if is_rc03v4_stage1:
        require(len(jobs) == 1 and batch.get('max_submissions') == 1,
                'RC03 V4 stage-1 requires exactly one job and one submission')
        rc03v4.validate_stage1_manifest(batch, files, jobs[0], path)
    elif is_g0_exp5:
        require(len(jobs) == 1 and batch.get('max_submissions') == 1, 'EXP_V5 G0 requires exactly one job')
        try:
            g0exp5.validate_g0_manifest(batch, files, jobs[0], path)
        except (ValueError, KeyError, TypeError) as _g0e:
            require(False, str(_g0e))
    elif is_trace:
        require(batch.get('diagnostic_kind')=='NONINVASIVE_HISTORY_CALL_TRACE' and batch.get('hypothesis'), 'Reviewed trace hypothesis required')
        require(files.get('f42_experimental_offset_uel.for')==EXPERIMENTAL_OFFSET_UEL and files.get('job_notifications.sh'), 'Pinned trace parent/notifications required')
        sys.path.insert(0,str(ROOT/'scripts/validation'))
        from probe_mode1_f1597_uel_call_trace import instrument
        require((path.parent/'f42_history_trace_uel.for').read_bytes()==instrument((path.parent/'f42_experimental_offset_uel.for').read_bytes(),absolute_trace=batch.get('instrumentation_revision')==2), 'Only deterministic logging instrumentation is qualified')
        require(len(jobs)==1 and jobs[0].get('user_subroutine')=='f42_history_trace_uel.for' and jobs[0]['id']==('M1_F1597_HISTORY_TRACE_R2' if batch.get('instrumentation_revision')==2 else 'M1_F1597_HISTORY_TRACE_650'), 'Exact trace job/source required')
        require(files.get(jobs[0]['input'])=='58b1e69f40c5a65c7b9f1049e42ad745152ab8b5cf6b0f15547ed3276cd54964' and files.get('offset_state_table.csv')=='87c7954efef0134094bbfb03d7ada03d66f9a84281d0bb50f524ae88dfc65add', 'Authentic unchanged receiver state required')
        require('USER_SUB="f42_history_trace_uel.for"' in (path.parent/jobs[0]['pbs']).read_text(), 'PBS trace source differs')
    elif is_experimental:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for experimental configuration')
        require(files.get('f42_experimental_offset_uel.for')==EXPERIMENTAL_OFFSET_UEL and files.get('job_notifications.sh'), 'Experimental offset UEL and notifications required')
    elif is_experimental_irrev:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for experimental irreversible configuration')
        require(files.get('f42_experimental_irreversible_uel.for')==EXPERIMENTAL_IRREVERSIBLE_UEL and files.get('job_notifications.sh'), 'Experimental irreversible UEL and notifications required')
    elif is_experimental_12dof:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for unified 12-DOF configuration')
        require(files.get('f42_unified_12dof_active_set_uel.for') in (EXPERIMENTAL_UNIFIED_12DOF_UEL, EXPERIMENTAL_UNIFIED_12DOF_REPAIRED_UEL) and files.get('job_notifications.sh'), 'Unified 12-DOF UEL and notifications required')
    elif is_experimental_staggered:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for staggered solver configuration')
        require(files.get('f42_staggered_variant_uel.for')==EXPERIMENTAL_STAGGERED_UEL and files.get('job_notifications.sh'), 'Staggered variant UEL and notifications required')
    elif is_continuum:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for continuum pre-analysis configuration')
        require(files.get('job_notifications.sh'), 'Notifications required for continuum pre-analysis configuration')
    elif is_five_hole_amor:
        require(batch.get('purpose') or any(j.get('purpose') for j in jobs), 'Scientific purpose required for five-hole Amor configuration')
        uel_hash = files.get('f1721_proposed_staggered_coupling_uel.for') or files.get('f42_amor_split_uel_v2.for') or files.get('f42_amor_split_uel.for')
        require(uel_hash in (AMOR_SPLIT_UEL, AMOR_SPLIT_UEL_V2, F1721_STAGGERED_COUPLING_UEL) and files.get('job_notifications.sh'), 'Versioned Amor UEL and notifications required')
    elif is_case3_incr_u:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for isolated Case 3 INCR_U candidate')
        require(files.get('f42_mixed_uel_v3_r2_incr_u.for')==CASE3_INCR_U_CANDIDATE_UEL and files.get('job_notifications.sh'), 'Pinned isolated Case 3 INCR_U UEL and notifications required')
    elif is_case3_method_c:
        require(files.get('f42_mixed_uel_v3_r2.for')==CASE3_COUPLED_UEL and files.get('job_notifications.sh'), 'Frozen Case 3 UEL and notifications required')
    elif is_python_cn:
        require(batch.get('hypothesis'), 'Scientific hypothesis required for standalone Python coupled Newton')
        require(files.get('job_notifications.sh'), 'Notifications required for standalone Python coupled Newton')
        entry = batch.get('python_entrypoint')
        require(entry and entry.endswith('.py') and entry in files, 'Python entrypoint must be a staged .py file')
        require(b'PLACEHOLDER_ENTRYPOINT_SENTINEL' not in (path.parent / entry).read_bytes(),
                'Placeholder entrypoint is not a final execution artifact')
        imm = batch.get('immutable_inputs') or {}
        require(isinstance(imm, dict) and imm, 'Immutable inputs required for standalone Python coupled Newton')
        for name, expected in imm.items():
            require(name == Path(name).name and name in files and re.fullmatch(r'[0-9a-f]{64}', expected)
                    and files[name] == expected, 'Immutable input missing or hash mismatch: ' + name)
        runtime = batch.get('runtime_source_hashes') or {}
        require(isinstance(runtime, dict) and runtime, 'Runtime dependency source-hashes required')
        if batch.get('runtime_execution_model') == 'pinned-git-checkout':
            require(re.fullmatch(r'[0-9a-f]{40}', batch.get('pinned_checkout_commit', '')),
                    'Full immutable checkout commit required')
            require(re.fullmatch(r'/home/pr21vyci/projects/adaptive-remeshing-worktrees/[a-z0-9_-]+',
                                 batch.get('pinned_checkout_path', '')),
                    'Unsafe isolated checkout path')
            require(batch.get('runtime_root') == batch['pinned_checkout_path'],
                    'Runtime root must equal isolated checkout')
            ancestor = subprocess.run(['git', 'merge-base', '--is-ancestor',
                                       batch['pinned_checkout_commit'], 'HEAD'],
                                      cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=30)
            require(ancestor.returncode == 0, 'Pinned commit is not an ancestor of the active checkout')
        else:
            require(not batch.get('runtime_execution_model'), 'Unknown Python runtime model')
            require(batch.get('runtime_root'), 'Python runtime root required')
        for rel, expected in runtime.items():
            require(not Path(rel).is_absolute() and '..' not in Path(rel).parts and rel.endswith('.py')
                    and re.fullmatch(r'[0-9a-f]{64}', expected), 'Unsafe Python runtime source: ' + rel)
            require((root / rel).is_file() and digest((root / rel).read_bytes()) == expected,
                    'Runtime dependency missing or hash mismatch: ' + rel)
            if batch.get('runtime_execution_model') == 'pinned-git-checkout':
                blob = subprocess.run(['git', 'show', batch['pinned_checkout_commit'] + ':' + rel],
                                      cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      timeout=30)
                require(blob.returncode == 0 and digest(blob.stdout) == expected,
                        'Runtime dependency differs from pinned commit: ' + rel)
        for job in jobs:
            require(job.get('input') == entry and job['input'].endswith('.py'), 'Python job input must equal the staged entrypoint')
            require(job.get('dependency_files') and set(job['dependency_files']) <= set(files), 'Python dependency files must be a subset of the staged files')
    else:
        require(files.get('f42_mixed_uel.for')==FROZEN_UEL and files.get('job_notifications.sh'), 'Frozen UEL and notifications required')
    require(batch.get('acceptance') or (is_rc03v4_stage1 and batch.get('acceptance_criteria')),'Scientific acceptance criteria required')
    seen=set()
    for job in jobs:
        if is_rc03v4_stage1:
            require(job['cpus'] == rc03v4.STAGE1_CPUS and job['memory_gb'] == rc03v4.STAGE1_MEMORY_GB
                    and job['walltime_hours'] == rc03v4.STAGE1_WALLTIME_HOURS
                    and job['execution'] == rc03v4.STAGE1_EXECUTION
                    and job['queue'] == rc03v4.STAGE1_QUEUE
                    and job.get('mpi', False) is False and job.get('smp', False) is False,
                    'RC03 V4 stage-1 exact resource envelope mismatch')
        elif is_five_hole_amor:
            require(job['cpus'] in (1, 4) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=32 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=24,'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue']=='entry_imfdfkmq','Single-rank serial or SMP routing required')
        elif is_method_c_demo:
            require(job['cpus'] in (1, 8, 16) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=48 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=72,'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP', '16-cpu shared-memory SMP') and job['queue']=='entry_imfdfkmq','Single-rank serial or SMP routing required')
        else:
            # HPC campaign reconciliation (Decision A B0758A7F, owner Dec15):
            # generic adapter admits qualified multicore Python diagnostics;
            # Abaqus UEL execution stays single-rank serial (NOT SMP/MPI safe).
            allowed_queues = ('entry_imfdfkmq', 'entryq') if is_g0_exp5 else ('entry_imfdfkmq',)
            require(job['cpus'] in (1, 8, 16, 32, 64) and type(job['memory_gb']) is int and 1<=job['memory_gb']<=64 and type(job['walltime_hours']) is int and 1<=job['walltime_hours']<=normal_baseline_walltime_limit(batch, job, is_g0_exp5),'Resource bounds exceeded')
            require(job['execution'] in ('single-rank serial', 'shared-memory SMP') and job['queue'] in allowed_queues,'Serial/SMP routing required (Abaqus UEL: serial only)')
            if job.get('job_kind') == 'SOLVE' and files.get('f42_mixed_uel.for') == FROZEN_UEL:
                require(job['cpus']==1 and job['execution']=='single-rank serial','Abaqus UEL SOLVE must remain single-rank serial')
        require(job['max_submissions']==1 and job.get('purpose') and job.get('input') in files,'Bound input/purpose/once-only limit required')
        require(re.fullmatch(r'submit_(?:M1_)?[A-Za-z0-9_]+[.]pbs',job['pbs']) and job['pbs'] in files,'Unbound/unsafe PBS script')
        sub_q = job['queue'] if (is_g0_exp5 and job['queue'] in ('entry_imfdfkmq', 'entryq')) else 'entry_imfdfkmq'
        expected='powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q '+sub_q+' '+run+'/'+job['pbs']+'"'
        require(job['command']==expected and digest(canonical(expected).encode())==job['command_sha256'],'Command differs from exact guarded manifest')
        require(set(job.get('depends_on',[]))<=seen,'Unknown or cyclic predecessor')
        seen.add(job['id'])
    if is_case3_method_c:
        require(len(jobs)==2 and jobs[0].get('job_kind')=='DATACHECK_BOOTSTRAP' and not jobs[0].get('depends_on'), 'Case 3 adapter requires explicit DATACHECK_BOOTSTRAP first job')
        require(jobs[1].get('job_kind')=='SOLVE' and jobs[1].get('depends_on')==[jobs[0]['id']], 'Case 3 adapter requires explicit SOLVE dependent second job')
    # Case 3 standalone SOLVE external predecessor (explicit opt-in, exact-pinned).
    standalone_key, standalone_pin = case3_standalone_solve_pin(batch)
    if standalone_key is not None:
        job = jobs[0]
        require(job.get('input') in files and files[job['input']] == standalone_pin['input_sha256'].lower(),
                'Standalone SOLVE job input hash differs from the pinned immutable deck')
        require(job.get('user_subroutine') in files
                and files[job['user_subroutine']] == standalone_pin['uel_sha256'].lower(),
                'Standalone SOLVE UEL hash differs from the pinned frozen UEL')
        require(files.get(standalone_pin['predecessor_receipt_file'])
                == standalone_pin['predecessor_receipt_sha256'].lower(),
                'Standalone SOLVE accepted predecessor receipt missing or hash mismatch')
        _require_pinned_files(files, standalone_pin, standalone=True)
        pbs_path = path.parent / job['pbs']
        require(pbs_path.is_file(), 'Standalone SOLVE PBS script missing')
        verify_standalone_pbs_contract(pbs_path.read_text(encoding='utf-8-sig'), standalone_pin)
        require(batch.get('acceptance') and batch.get('dependency_review_path')
                and batch.get('dependency_thresholds') and batch.get('required_state_checks'),
                'Standalone SOLVE scientific dependency evidence required')
        verify_decision_a_record(batch, standalone_pin, root, manifest_path=path)
    return batch,digest(path.read_bytes()),files


@contextlib.contextmanager
def locked(root=ROOT):
    # An OS lock outside coordination avoids committing a runtime lock artifact.
    lockpath=Path(tempfile.gettempdir())/('mode1-execution-'+digest(str(root.resolve()).encode())[:20]+'.lock')
    with lockpath.open('a+b') as stream:
        if os.name=='nt':
            import msvcrt
            if stream.tell()==0:stream.write(b'0');stream.flush()
            stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_LOCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX)
        try:yield
        finally:
            if os.name=='nt':stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)


def ledger_path(root):
    return root/'project_coordination/MODE1_EXECUTION_LEDGER.json'


def read_ledger(root):
    return load(ledger_path(root)) if ledger_path(root).is_file() else {'version':1,'batches':{}}


def save_ledger(data,root):
    path=ledger_path(root);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+str(uuid.uuid4())+'.tmp.json')
    with temp.open('x',encoding='utf-8') as stream:
        json.dump(data,stream,indent=2);stream.flush();os.fsync(stream.fileno())
    try:
        os.replace(temp,path)
    except (PermissionError, OSError):
        with path.open('w',encoding='utf-8') as stream:
            json.dump(data,stream,indent=2);stream.flush();os.fsync(stream.fileno())
        if temp.exists():
            try: temp.unlink()
            except OSError: pass


def receipts(root,key):
    path=root/'project_coordination/MODE1_BATCH_SUBMISSIONS.json'
    return load(path).get(key,{}) if path.is_file() else {}


def named_job_identity(batch, job):
    """Durable once-only identity independent of manifest hash (Dec 2026 fix).

    Identity = campaign :: variant :: kind, derived from stable manifest
    fields with fallbacks to job id parsing. Editing a manifest (new hash)
    must never mint fresh submission authority for a consumed named job.
    """
    campaign = str(batch.get('campaign_id') or batch.get('batch_name') or '').strip()
    job_id = str(job.get('id') or '')
    kind = str(job.get('job_kind') or '')
    if not kind:
        kind = 'DATACHECK' if job_id.endswith('_DC') else 'SOLVE'
    # Normalize kind so relabeling (e.g. DATACHECK_BOOTSTRAP <-> DATACHECK)
    # cannot evade once-only accounting.
    kind_up = kind.upper()
    if 'DATACHECK' in kind_up or kind_up == 'DC':
        kind = 'DATACHECK'
    elif 'SOLVE' in kind_up:
        kind = 'SOLVE'
    variant = str(job.get('variant_id') or batch.get('variant_id') or '').strip()
    if not variant:
        # Derive variant token from job id, e.g. M1_C22V3_P20_DC -> P20,
        # M1_C22_V2_F111 -> F111, M1_MC_C3_N2_RES_R3_SOLVE -> (whole id).
        stem = job_id[:-3] if job_id.endswith('_DC') else job_id
        for suffix in ('_SOLVE', '_DC'):
            if stem.endswith(suffix):
                stem = stem[:-len(suffix)]
                break
        variant = stem
    if not campaign:
        campaign = variant
    return f"{campaign}::{variant}::{kind}"


def named_job_ledger(data, root=ROOT):
    """Return (and lazily backfill) the durable named-job consumption map.

    Backfill is append-only reconciliation: existing batch attempts/audit
    events and submission receipts are imported; nothing is deleted or
    reset. Historical overruns (V1/V2 repeats) become visible as counts>1
    but historical records are preserved verbatim.
    """
    named = data.setdefault('named_jobs', {})
    if data.get('named_jobs_backfilled'):
        return named
    for key, record in data.get('batches', {}).items():
        # Collect consumed job ids from attempts, audit reservations, receipts.
        consumed = {}
        for jid, n in (record.get('attempts') or {}).items():
            try:
                consumed[jid] = max(consumed.get(jid, 0), int(n))
            except Exception:
                consumed[jid] = max(consumed.get(jid, 0), 1)
        for ev in record.get('audit', []) or []:
            if ev.get('event') == 'SUBMISSION_RESERVED' and ev.get('job'):
                jid = ev['job']
                consumed[jid] = max(consumed.get(jid, 0), 1)
        for jid in receipts(root, key):
            consumed[jid] = max(consumed.get(jid, 0), 1)
        if not consumed:
            continue
        # Batch context for identity derivation.
        batch_ctx = {}
        mpath = record.get('manifest_path')
        if mpath and Path(mpath).is_file() and digest(Path(mpath).read_bytes()) == key:
            try:
                batch_ctx = load(mpath)
            except Exception:
                batch_ctx = {}
        for jid, n in consumed.items():
            job_stub = {'id': jid}
            # Enrich kind/variant from live batch when available.
            for j in batch_ctx.get('jobs', []) or []:
                if j.get('id') == jid:
                    job_stub = j
                    break
            ident = named_job_identity(batch_ctx, job_stub)
            entry = named.setdefault(ident, {'count': 0, 'job_ids': [], 'manifest_keys': [], 'events': []})
            entry['count'] = max(entry['count'], n) if jid not in entry['job_ids'] else entry['count'] + n
            if jid not in entry['job_ids']:
                entry['job_ids'].append(jid)
            if key not in entry['manifest_keys']:
                entry['manifest_keys'].append(key)
            entry['events'].append({'job': jid, 'count': n, 'source': 'backfill', 'manifest_key': key})
    data['named_jobs_backfilled'] = True
    return named


def require_named_job_fresh(batch, root=ROOT, manifest_key=None):
    """Fail closed if a consumed named identity is re-qualified under a NEW manifest hash.

    Re-preflight (``prepare``) of the *same* manifest hash must remain
    allowed (refresh does not reset attempts; ``reserve`` still enforces
    once-only). The loophole is an edited manifest — new hash, same
    campaign/variant/kind — minting fresh authority. That is blocked here.
    """
    data = read_ledger(root)
    named = named_job_ledger(data, root)
    for job in batch.get('jobs', []):
        ident = named_job_identity(batch, job)
        entry = named.get(ident)
        if not entry or entry.get('count', 0) <= 0:
            continue
        if manifest_key is not None and manifest_key in entry.get('manifest_keys', []):
            continue  # Same-hash refresh; reserve() enforces once-only.
        raise ValueError(
            f'Named job already consumed (once-only): {ident} count={entry["count"]} '
            f'jobs={entry.get("job_ids")} — manifest edits do not mint new authority')


def require_python_review(batch, key, root=ROOT):
    """Require dispatcher-verified provenance and exact Stage A/B binding."""
    operation = batch.get('independent_review_operation', '')
    require(re.fullmatch(r'[a-z][a-z0-9_]{5,140}', operation) is not None,
            'Python Stage A/B review operation required')
    import importlib.util
    path = root / 'scripts/controller/review_dispatcher.py'
    require(path.is_file(), 'Authenticated review dispatcher missing')
    spec = importlib.util.spec_from_file_location('mode1_review_dispatcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    state = module.approved_review(root, operation)
    decision = state['review']['decision']
    # Dispatcher-verified provenance is required, not just a decision dict: the
    # review must be in the verified REVIEWED state, carry the authenticated
    # reviewer identity and a well-formed correlation id bound to the manifest.
    require(state.get('status') == 'REVIEWED',
            'Review provenance must be in verified REVIEWED state')
    require(decision.get('reviewer') == 'ChatGPT-independent-review',
            'Authenticated reviewer identity required')
    corr = str(decision.get('correlation_id') or '')
    require(bool(corr) and re.fullmatch(r'HND-[A-Za-z0-9_-]+', corr),
            'Review correlation id missing or malformed')
    declared = batch.get('review_correlation_id')
    if declared:
        require(str(declared) == corr,
                'Review correlation id does not match manifest declaration')
    require(decision.get('approval_scope') == 'STAGE_A_B_REEXECUTION_ONLY'
            and decision.get('reauthorizes_consumed_attempt') is True
            and decision.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
            and decision.get('task_id') == batch.get('review_task_id')
            and decision.get('reviewed_commit') == batch.get('pinned_checkout_commit')
            and str(decision.get('manifest_sha256', '')).lower() == key.lower(),
            'Review does not explicitly authorize this consumed Stage A/B attempt')
    limits = {'maximum_wall_seconds': 600, 'maximum_assembly_calls': 200,
              'maximum_phase_preflight_iterations': 500, 'phase_release_batch_size': 128,
              'maximum_stage_c_iterations': 0, 'maximum_coupled_newton_solves': 0}
    require(decision.get('execution_limits') == limits and batch.get('stage_ab_limits') == limits,
            'Review Stage A/B limits mismatch')
    job = batch['jobs'][0]
    resources = {'cpus': job['cpus'], 'memory_gb': job['memory_gb'],
                 'walltime_hours': job['walltime_hours'], 'execution': job['execution']}
    require(len(batch['jobs']) == 1 and resources == {'cpus': 1, 'memory_gb': 16,
            'walltime_hours': 4, 'execution': 'single-rank serial'}
            and decision.get('resources') == resources,
            'Review resource binding mismatch')
    require(decision.get('immutable_inputs') == batch.get('immutable_inputs'),
            'Review immutable input binding mismatch')


def require_stagec_review(batch, key, root=ROOT):
    """HPCAH (E626949D): dedicated Stage C Python adapter review binding.

    Distinct from require_python_review (Stage A/B re-execution only,
    preserved unchanged). Requires dispatcher REVIEWED state with scope
    STAGE_C_FORWARD_DIAGNOSTIC for THIS manifest, bounded Stage C limits
    (600s per-subproblem is a driver config value, recorded here for
    binding), 8CPU/32GB envelope, and exact immutable-input match."""
    operation = batch.get('independent_review_operation', '')
    require(re.fullmatch(r'[a-z][a-z0-9_]{5,140}', operation) is not None,
            'Stage C review operation required')
    import importlib.util
    path = root / 'scripts/controller/review_dispatcher.py'
    require(path.is_file(), 'Authenticated review dispatcher missing')
    spec = importlib.util.spec_from_file_location('mode1_review_dispatcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    state = module.approved_review(root, operation)
    decision = state['review']['decision']
    require(state.get('status') == 'REVIEWED',
            'Stage C review provenance must be REVIEWED')
    require(decision.get('reviewer') == 'ChatGPT-independent-review',
            'Authenticated reviewer identity required')
    corr = str(decision.get('correlation_id') or '')
    require(bool(corr) and re.fullmatch(r'HND-[A-Za-z0-9_-]+', corr),
            'Stage C review correlation missing or malformed')
    # HPCAJ mandatory bindings: correlation is REQUIRED (not optional),
    # attempt identity must be exact nonempty, reviewed commit pinned.
    declared = batch.get('review_correlation_id')
    require(bool(declared), 'Stage C manifest correlation binding required')
    require(str(declared) == corr, 'Stage C correlation mismatch')
    ident = str(batch.get('single_attempt_identity') or '')
    require(bool(ident) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{7,127}', ident),
            'Stage C attempt identity missing or malformed')
    require(str(decision.get('single_attempt_identity') or '') == ident,
            'Stage C attempt identity mismatch')
    reviewed_commit = str(batch.get('pinned_checkout_commit') or '')
    require(re.fullmatch(r'[0-9a-f]{40}', reviewed_commit),
            'Stage C reviewed runtime commit required (40-hex)')
    require(str(decision.get('reviewed_commit') or '') == reviewed_commit,
            'Stage C reviewed commit mismatch')
    require(decision.get('approval_scope') == 'STAGE_C_FORWARD_DIAGNOSTIC'
            and decision.get('goal_id') == 'METHOD_C_NORMAL_BASELINE_RESOLUTION_V1'
            and decision.get('task_id') == batch.get('review_task_id')
            and decision.get('single_attempt_identity') == batch.get('single_attempt_identity')
            and str(decision.get('manifest_sha256', '')).lower() == key.lower(),
            'Stage C review does not authorize this exact manifest')
    limits = {'maximum_wall_seconds': 14400, 'maximum_assembly_calls': 2000,
              'maximum_subproblem_wall_seconds': 600,
              'maximum_cumulative_subproblem_seconds': 1200,
              'maximum_operator_evals_per_subproblem': 4000,
              'maximum_stage_c_iterations': 100,
              'internal_soft_deadline_seconds_from_start': 1680,
              'external_wall_seconds': 1800}
    require(decision.get('execution_limits') == limits and batch.get('stage_c_limits') == limits,
            'Stage C execution limits mismatch')
    job = batch['jobs'][0]
    resources = {'cpus': job['cpus'], 'memory_gb': job['memory_gb'],
                 'walltime_hours': job['walltime_hours'], 'execution': job['execution']}
    require(len(batch['jobs']) == 1 and resources == {'cpus': 8, 'memory_gb': 32,
            'walltime_hours': 4, 'execution': 'shared-memory SMP'}
            and decision.get('resources') == resources,
            'Stage C resource binding mismatch')
    require(decision.get('immutable_inputs') == batch.get('immutable_inputs'),
            'Stage C immutable input binding mismatch')


def method_a_parallel_approved(batch):
    contracts = ({f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1'
                  for case in (1, 2, 3, 4) for stage in ('DC', 'SOLVE')}
                 | {'NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1',
                    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'})
    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in contracts


def benchmark_36h_parallel_approved(batch):
    # Owner 18 Dec instruction: no job-count limit for the reviewed normal
    # baselines. Only these exact registered contracts may run alongside four
    # active jobs; queue, resource, identity and once-only checks are unchanged.
    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in {
        'NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1',
        'NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',
        'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',
        'NORMAL_BASELINE_R3_CASE3_BAND_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND_SOLVE_V1',
        'NORMAL_BASELINE_R3_CASE3_BAND2_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND2_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND3_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND3_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND4_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND4_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND5_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND5_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND6_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND6_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND7_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND7_SOLVE_V1',
    'NORMAL_BASELINE_R3_CASE3_BAND8_DC_V1', 'NORMAL_BASELINE_R3_CASE3_BAND8_SOLVE_V1',
        'NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1',
 'NORMAL_BASELINE_R3_CASE2R3_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE2R3_LONGQ_SOLVE_V1'}


def prepare(request,root=ROOT):
    batch,key,files=validate_manifest(request['manifest_path'],root)
    if batch.get('adapter') == 'mode1-python-coupled-newton-v1':
        require_python_review(batch, key, root)
    if batch.get('adapter') == 'mode1-python-stagec-v1':
        require_stagec_review(batch, key, root)
    proof=request['preflight']
    require(all(proof.get(k) is True for k in ('passed','pbs_email_verified','telegram_verified')),'Actual notification preflight failed')
    require(proof.get('candidate_manifest_sha256')==key and proof.get('file_hashes')==files,'Preflight is not bound to current manifest/files')
    require(proof.get('batch_spec_sha256')==digest(json.dumps(batch,sort_keys=True,separators=(',',':')).encode()),'Preflight batch mismatch')
    require(-30 <= (datetime.now(timezone.utc)-datetime.fromisoformat(proof['checked_at'])).total_seconds()<300,'Refresh technical preflight')
    # HPC reconciliation: resource-aware concurrency (was 1 for Case3 adapters).
    # Per-operation once-only reservations/identities still enforced downstream.
    max_active_limit = 12 if batch.get('adapter') in CASE3_METHODC_ADAPTERS else 12
    require(type(proof.get('active_job_count')) is int and 0<=proof['active_job_count'] and
            (method_a_parallel_approved(batch) or benchmark_36h_parallel_approved(batch)
             or proof['active_job_count']<max_active_limit),'Live scheduler resource count required')
    is_c3mc = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
    standalone_key, standalone_pin = case3_standalone_solve_pin(batch)
    for job in batch['jobs']:
        dc=proof.get('datachecks',{}).get(job['id'],{})
        # R2 job-scoped bootstrap predicate (iter30 APPROVE): mirrors preflight scope.
        is_bootstrap_dc = (job.get('job_kind')=='DATACHECK_BOOTSTRAP' and (batch.get('adapter') in CASE3_METHODC_ADAPTERS or batch.get('adapter')=='mode1-qualified-batch-v2') and not job.get('depends_on'))
        if standalone_pin is not None and job.get('job_kind') == 'SOLVE' and not job.get('depends_on'):
            # Case 3 standalone SOLVE: the predecessor datacheck was executed
            # outside this manifest; preflight must have verified the staged
            # accepted predecessor receipt against the pinned identity.
            require(dc.get('status') == 'EXTERNAL_PREDECESSOR_ACCEPTED'
                    and dc.get('external_predecessor') is True
                    and dc.get('input_sha256') == files[job['input']],
                    'Accepted external predecessor preflight required')
            require(str(dc.get('dat_sha256', '')).lower() == standalone_pin['predecessor_dat_sha256'].lower(),
                    'External predecessor DAT hash mismatch')
            require(str(dc.get('receipt_sha256', '')).upper() == standalone_pin['predecessor_receipt_sha256'].upper(),
                    'External predecessor receipt hash mismatch')
            require(dc.get('receipt_reservation_id') == standalone_pin['external_predecessor_reservation']
                    and dc.get('receipt_pbs_job_id') == standalone_pin['external_predecessor_pbs_job_id'],
                    'External predecessor receipt identity mismatch')
        elif batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
            rc03v4.require_stage1_preflight_proof(batch, proof, dc, files, job)
        elif batch.get('adapter') == G0_EXP5_ADAPTER:
            try:
                g0exp5.validate_g0_preflight(batch, proof, dc, files, job)
            except (ValueError, KeyError, TypeError) as _g0pe:
                require(False, str(_g0pe))
        elif batch.get('adapter') in ('mode1-python-coupled-newton-v1', 'mode1-python-stagec-v1'):
            require(dc.get('status')=='PYTHON_ENV_PASS' and dc.get('input_sha256')==files[job['input']], 'Python environment verification required')
            require(all(dc.get('dependency_hashes',{}).get(d)==files[d] for d in job.get('dependency_files',[])), 'Python dependency source-hash mismatch')
        elif is_bootstrap_dc:
            require(dc.get('status') in ('BOOTSTRAP_READY','PASS') and dc.get('input_sha256')==files[job['input']], 'Bootstrap datacheck input mismatch')
        elif is_c3mc and dc.get('status')=='PENDING_PREDECESSOR_DATACHECK' and job.get('depends_on'):
            require(dc.get('input_sha256')==files[job['input']], 'Pending solve input mismatch')
        else:
            require(dc.get('status')=='PASS' and dc.get('input_sha256')==files[job['input']] and re.fullmatch(r'[0-9a-f]{64}',dc.get('dat_sha256','')),'Input-bound datacheck required')
        for name in job.get('additional_datachecks', []):
            require(name.endswith('.dat') and Path(name).name == name, 'Unsafe additional datacheck')
            extra=dc.get('additional',{}).get(name,{})
            require(extra.get('status')=='PASS' and extra.get('input_sha256')==files.get(name[:-4]+'.inp') and
                    re.fullmatch(r'[0-9a-f]{64}',extra.get('dat_sha256','')), 'Additional input-bound datacheck required')
        if batch.get('adapter')=='mode1-uel-trace-v1':
            require(dc.get('source_sha256')==files[job['user_subroutine']] and proof.get('trace_datacheck_binding')=='PASS','Source-bound trace datacheck required')
    with locked(root):
        # Durable named-job once-only: a consumed (campaign,variant,kind)
        # can never be re-qualified by editing the manifest (new hash).
        # Same-hash refresh remains allowed; reserve() enforces once-only.
        require_named_job_fresh(batch, root, manifest_key=key)
        data=read_ledger(root)
        named_job_ledger(data, root)
        if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
            rc03v4.assert_no_prior_stage1_attempt(data, manifest_key=key, batch=batch)
        record=data['batches'].setdefault(key,{'manifest_path':str(Path(request['manifest_path']).resolve()),'attempts':{},'audit':[]})
        for jobid,item in receipts(root,key).items():
            require(any(j['id']==jobid and j['command_sha256']==item.get('command_sha256') for j in batch['jobs']),'Receipt command mismatch')
            require(re.fullmatch(r'\d+[.]mmaster02',item.get('pbs_job_id','')),'Malformed actual PBS receipt')
            # Import existing accepted jobs; never rerun after removing permits.
            record['attempts'][jobid]=max(1,record['attempts'].get(jobid,0))
        record['preflight']=proof
        record['qualified_at']=datetime.now(timezone.utc).isoformat()
        save_ledger(data,root)
    return key


def _pinned_evidence_json(mpath, pin, file_key, sha_key):
    path = mpath.parent / pin[file_key]
    require(path.is_file(), 'Standalone SOLVE predecessor evidence missing locally: ' + pin[file_key])
    raw = path.read_bytes()
    require(digest(raw).upper() == pin[sha_key].upper(),
            'Standalone SOLVE predecessor evidence bytes differ from the pinned record: ' + pin[file_key])
    record = json.loads(raw.decode('utf-8'))
    require(isinstance(record, dict), 'Malformed pinned predecessor evidence: ' + pin[file_key])
    return record


def _verify_b45k_predecessor_evidence(mpath, pin, job):
    """B45K canonical predecessor evidence bundle (ORCH45 Q45-01/Q45-06).

    Resolves the accepted attempt-local raw-hash closure, outcome record,
    attempt-local verification record and submission receipt against the exact
    pinned immutable deck / frozen UEL / predecessor job / reservation identity.
    """
    closure = _pinned_evidence_json(mpath, pin, 'predecessor_receipt_file',
                                    'predecessor_receipt_sha256')
    require(str(closure.get('job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'B45K raw-hash closure PBS job id mismatch')
    require(str(closure.get('verdict') or '') == 'CLOSED',
            'B45K raw-hash closure verdict is not CLOSED')
    require(str(closure.get('attempt_dir') or '').rstrip('/')
            == pin['external_predecessor_attempt_dir'].rstrip('/'),
            'B45K raw-hash closure attempt dir mismatch')
    matches = closure.get('matches_expected') or {}
    require(matches.get(job['input']) is True and matches.get(job['user_subroutine']) is True,
            'B45K raw-hash closure deck/UEL expected-hash match not affirmative')
    shas = closure.get('sha256') or {}
    for name, expected, label in (
            (job['input'], pin['input_sha256'], 'immutable deck'),
            (job['user_subroutine'], pin['uel_sha256'], 'frozen UEL'),
            ('C3_B45K_RIKS_DC.dat', pin['predecessor_dat_sha256'], 'predecessor DAT'),
            ('C3_B45K_RIKS_DC.msg', pin['predecessor_msg_sha256'], 'predecessor MSG'),
            ('C3_B45K_RIKS_DC_stdout.log', pin['predecessor_stdout_sha256'], 'predecessor stdout'),
            ('C3_B45K_RIKS_DC_exec_record.json', pin['predecessor_exec_record_sha256'],
             'predecessor exec record'),
            ('uel_energy_balance.csv', pin['predecessor_energy_sha256'], 'predecessor energy')):
        require(str(shas.get(name) or '').lower() == expected.lower(),
                'B45K raw-hash closure ' + label + ' hash mismatch')
    outcome = _pinned_evidence_json(mpath, pin, 'predecessor_outcome_file',
                                    'predecessor_outcome_sha256')
    require(str(outcome.get('pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'B45K predecessor outcome PBS job id mismatch')
    require(outcome.get('job_state') == 'F' and outcome.get('exit_status') == 0
            and outcome.get('verdict') == 'PASS',
            'B45K predecessor outcome is not an accepted completed datacheck')
    oev = outcome.get('evidence') or {}
    require('ANALYSIS DATACHECK COMPLETE' in str(oev.get('dat') or ''),
            'B45K predecessor outcome DAT completion banner missing')
    require(str(oev.get('stdout') or '').find('Abaqus JOB C3_B45K_RIKS_DC COMPLETED') >= 0,
            'B45K predecessor outcome stdout completion banner missing')
    require(('reservation_id ' + pin['external_predecessor_reservation'])
            in str(oev.get('exec_record') or ''),
            'B45K predecessor outcome compute reservation identity mismatch')
    verification = _pinned_evidence_json(mpath, pin, 'predecessor_attempt_verification_file',
                                         'predecessor_attempt_verification_sha256')
    require(str(verification.get('job') or '') == pin['external_predecessor_pbs_job_id'],
            'B45K attempt-local verification PBS job id mismatch')
    require(str(verification.get('attempt_dir') or '').rstrip('/')
            == pin['external_predecessor_attempt_dir'].rstrip('/'),
            'B45K attempt-local verification attempt dir mismatch')
    require(str(verification.get('correlation') or '') == pin.get('predecessor_verification_correlation_id', pin['authorization_correlation_id']),
            'B45K attempt-local verification Decision A correlation mismatch')
    require(str(verification.get('decision_B') or '') == 'ACCEPT'
            and str(verification.get('decision_A') or '').upper().startswith('GRANT'),
            'B45K attempt-local verification Decision A/B acceptance missing')
    require(verification.get('match') is True
            and verification.get('datacheck_completed') is True
            and verification.get('datacheck_repeated') is False
            and verification.get('error_lines') == 0,
            'B45K attempt-local verification outcome false or datacheck repeated')
    executed_hashes = verification.get('executed_hashes') or {}
    require(str(executed_hashes.get(job['input']) or '').lower() == pin['input_sha256'].lower()
            and str(executed_hashes.get(job['user_subroutine']) or '').lower()
            == pin['uel_sha256'].lower(),
            'B45K attempt-local executed deck/UEL hash mismatch')
    expected_hashes = verification.get('expected_hashes') or {}
    require(str(expected_hashes.get('inp') or '').upper() == pin['input_sha256'].upper()
            and str(expected_hashes.get('uel') or '').upper() == pin['uel_sha256'].upper(),
            'B45K attempt-local expected deck/UEL hash mismatch')
    artifacts = set(verification.get('artifacts_present') or [])
    require({'C3_B45K_RIKS_DC.dat', 'C3_B45K_RIKS_DC.msg',
             'C3_B45K_RIKS_DC_exec_record.json', 'C3_B45K_RIKS_DC_stdout.log'} <= artifacts,
            'B45K attempt-local required predecessor artifacts missing')
    submission = _pinned_evidence_json(mpath, pin, 'predecessor_submission_receipt_file',
                                       'predecessor_submission_receipt_sha256')
    require(str(submission.get('pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'B45K predecessor submission receipt PBS job id mismatch')
    require(str(submission.get('candidate_sha256') or '').lower() == pin['input_sha256'].lower()
            and str(submission.get('uel_sha256') or '').lower() == pin['uel_sha256'].lower(),
            'B45K predecessor submission receipt deck/UEL hash mismatch')
    require(str(submission.get('pbs_sha256') or '').upper()
            == pin['predecessor_executed_pbs_sha256'].upper(),
            'B45K predecessor submission receipt PBS hash mismatch')
    return None


def verify_standalone_external_predecessor(batch, key, job, pin, root=ROOT, proof=None, record=None):
    """Scientific dependency verification for the standalone Case 3 SOLVE.

    Replaces the generic depends_on=[] early exit for this explicit opt-in
    predicate. Requires the accepted external predecessor evidence (exact
    pinned bytes and identities), the reconciled consumed predecessor ledger
    identity, the authenticated Decision A record, scientific review evidence
    bound to this manifest and the unconsumed one-shot forward allowance.
    """
    require(job.get('depends_on') == [], 'Standalone SOLVE must not declare in-manifest dependencies')
    require(proof is not None, 'Preflight proof required for standalone Case 3 SOLVE')
    dc = (proof.get('datachecks') or {}).get(job['id'], {})
    require(dc.get('status') == 'EXTERNAL_PREDECESSOR_ACCEPTED' and dc.get('external_predecessor') is True,
            'Preflight did not accept the external predecessor')
    require(dc.get('input_sha256') == pin['input_sha256'].lower(), 'Accepted predecessor input hash mismatch')
    require(str(dc.get('dat_sha256', '')).lower() == pin['predecessor_dat_sha256'].lower(),
            'Accepted predecessor DAT hash mismatch')
    require(str(dc.get('receipt_sha256', '')).upper() == pin['predecessor_receipt_sha256'].upper(),
            'Accepted predecessor receipt hash mismatch')
    require(dc.get('receipt_reservation_id') == pin['external_predecessor_reservation']
            and dc.get('receipt_pbs_job_id') == pin['external_predecessor_pbs_job_id'],
            'Accepted predecessor receipt identity mismatch')
    require((proof.get('file_hashes') or {}).get(pin['predecessor_receipt_file'])
            == pin['predecessor_receipt_sha256'].lower(),
            'Preflight did not bind the accepted predecessor receipt file')
    mpath = manifest_path_for_key(key, root, record)
    require(mpath is not None, 'Live qualified manifest path missing for standalone SOLVE')
    if pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
        _verify_b45k_predecessor_evidence(mpath, pin, job)
    else:
        receipt_path = mpath.parent / pin['predecessor_receipt_file']
        require(receipt_path.is_file(), 'Accepted predecessor receipt missing locally: ' + pin['predecessor_receipt_file'])
        raw = receipt_path.read_bytes()
        require(digest(raw).upper() == pin['predecessor_receipt_sha256'].upper(),
                'Accepted predecessor receipt bytes differ from the pinned receipt')
        receipt = json.loads(raw.decode('utf-8'))
        require(str(receipt.get('pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
                'Accepted predecessor PBS job id mismatch')
        ev = receipt.get('evidence') or {}
        require(str(ev.get('reservation') or '') == pin['external_predecessor_reservation'],
                'Accepted predecessor reservation identity mismatch')
        require(str(receipt.get('deck_sha256') or '').lower() == pin['input_sha256'].lower(),
                'Accepted predecessor deck hash mismatch')
        require(str(receipt.get('uel_sha256') or '').lower() == pin['uel_sha256'].lower(),
                'Accepted predecessor UEL hash mismatch')
        executed = receipt.get('executed_package') or {}
        require(str(executed.get('manifest_sha256') or '').upper()
                == pin['external_predecessor_executed_manifest_sha256'].upper(),
                'Accepted predecessor executed manifest mismatch')
        require(str(ev.get('dat_sha256') or '').lower() == pin['predecessor_dat_sha256'].lower(),
                'Accepted predecessor DAT evidence hash mismatch')
        require(str(ev.get('msg_sha256') or '').lower() == pin['predecessor_msg_sha256'].lower(),
                'Accepted predecessor MSG evidence hash mismatch')
        require(ev.get('rc') == 0 and ev.get('banner') == 'ANALYSIS DATACHECK COMPLETE',
                'Accepted predecessor receipt is not an accepted datacheck')
        require('DATACHECK_PASSED' in str(receipt.get('classification') or ''),
                'Accepted predecessor datacheck classification missing')
        require((receipt.get('accounting') or {}).get('ledger_reconciled') is True,
                'Accepted predecessor receipt is not reconciled')
    # Reconciled consumed predecessor identity + unconsumed one-shot allowance.
    ledger = read_ledger(root)
    named = ledger.get('named_jobs') or {}
    pred = named.get(pin['predecessor_named_job_identity']) or {}
    require(pred.get('count') == 1, 'Consumed predecessor named-job identity missing or count != 1')
    if pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
        require(pin['predecessor_job_id'] in (pred.get('job_ids') or []),
                'Consumed predecessor ledger job id mismatch')
        keys = [str(k).lower() for k in (pred.get('manifest_keys') or [])]
        require(pin['external_predecessor_executed_manifest_sha256'].lower() in keys,
                'Consumed predecessor ledger executed-manifest key mismatch')
        require(any(str(ev.get('reservation_id') or '')
                    == pin['external_predecessor_controller_reservation']
                    for ev in (pred.get('events') or [])),
                'Consumed predecessor ledger controller reservation mismatch')
        predecessor_receipts = receipts(root, pin['external_predecessor_executed_manifest_sha256'].lower())
        entry = predecessor_receipts.get(pin['predecessor_job_id']) or {}
        require(str(entry.get('pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
                'Consumed predecessor PBS receipt missing or PBS job id mismatch')
        require(str(entry.get('reservation_id') or '')
                == pin['external_predecessor_controller_reservation'],
                'Consumed predecessor PBS receipt controller reservation mismatch')
        require(str(entry.get('command_sha256') or '').lower()
                == pin['predecessor_command_sha256'].lower(),
                'Consumed predecessor PBS receipt command hash mismatch')
    else:
        require(any(str(e.get('pbs_job_id') or '') == pin['external_predecessor_pbs_job_id']
                    and str(e.get('reservation_id') or '') == pin['external_predecessor_reservation']
                    for e in (pred.get('events') or [])),
                'Consumed predecessor ledger evidence does not match the pinned PBS/reservation identity')
    ident = named_job_identity(batch, job)
    require(not (named.get(ident) or {}).get('count', 0),
            'Standalone SOLVE named job already consumed (once-only): ' + ident)
    allowances = ledger.get('allowances') or {}
    require(not (allowances.get(pin['allowance_id']) or {}).get('count', 0),
            'Standalone SOLVE one-shot allowance already consumed: ' + pin['allowance_id'])
    # Scientific review evidence bound to this exact manifest + predecessor.
    path = (root / batch['dependency_review_path']).resolve()
    require(path.is_relative_to((root / 'project_coordination').resolve()), 'Review outside coordination')
    require(path.is_file(), 'Predecessor scientific review pending')
    review = load(path)
    require(review.get('scientific_review') == 'PASS', 'Predecessor scientific review has not passed')
    require(review.get('batch_manifest_sha256') == key, 'Scientific review manifest binding mismatch')
    require(review.get('terminal_exit_status') == 0, 'Scientific review terminal status invalid')
    require(review.get('reviewed_by') and review.get('evidence_report'), 'Incomplete predecessor review')
    require(str(review.get('authorization_correlation_id') or '') == pin['authorization_correlation_id'],
            'Scientific review Decision A correlation mismatch')
    if 'predecessor_verification_correlation_id' in pin:
        require(str(review.get('predecessor_verification_correlation_id') or '') == pin['predecessor_verification_correlation_id'],
                'Scientific review predecessor verification correlation mismatch')
    require(str(review.get('predecessor_pbs_job_id') or '') == pin['external_predecessor_pbs_job_id'],
            'Scientific review predecessor PBS job id mismatch')
    require(str(review.get('predecessor_reservation_id') or '') == pin['external_predecessor_reservation'],
            'Scientific review predecessor reservation mismatch')
    require(str(review.get('datacheck_receipt_sha256') or '').upper()
            == pin['predecessor_receipt_sha256'].upper(),
            'Scientific review not bound to the exact accepted predecessor receipt hash')
    require(str(review.get('external_predecessor_executed_manifest') or '').upper()
            == pin['external_predecessor_executed_manifest_prefix'],
            'Scientific review executed-manifest identity mismatch')
    require(batch.get('dependency_thresholds') and batch.get('required_state_checks'), 'Scientific gates missing')
    metrics = review.get('metrics') or {}
    for name, limit in batch['dependency_thresholds'].items():
        value = float(metrics[name])
        require(math.isfinite(value) and 0 <= value <= float(limit), 'Failed quantitative criterion: ' + name)
    require(all(review.get('state_checks', {}).get(name) is True for name in batch['required_state_checks']),
            'State preservation unverified')
    hashes = review.get('evidence_hashes') or {}
    require(hashes and all(re.fullmatch(r'[0-9a-fA-F]{64}', str(h)) for h in hashes.values()),
            'Actual hashed evidence required')
    require(str(hashes.get('inp', '')).lower() == pin['input_sha256'].lower(), 'Review inp hash mismatch')
    require(str(hashes.get('uel', '')).lower() == pin['uel_sha256'].lower(), 'Review uel hash mismatch')
    require(str(hashes.get('dat', '')).lower() == pin['predecessor_dat_sha256'].lower(), 'Review dat hash mismatch')
    require(str(hashes.get('receipt', '')).lower() == pin['predecessor_receipt_sha256'].lower(),
            'Review receipt hash mismatch')
    for lk, lp_rel in (review.get('local_evidence_paths') or {}).items():
        lp = (root / lp_rel).resolve()
        require(lp.is_relative_to(root.resolve()) and lp.is_file(), 'Missing local review evidence file: ' + lk)
        require(digest(lp.read_bytes()).lower() == str(hashes.get(lk, '')).lower(),
                'Reopened local review evidence byte mismatch: ' + lk)
    return None


def dependency_error(batch,key,job,root=ROOT,proof=None,record=None):
    if batch.get('adapter') == 'mode1-python-coupled-newton-v1':
        try:
            require_python_review(batch, key, root)
        except Exception as error:
            return 'Python Stage A/B independent review invalid: ' + str(error)
    if batch.get('adapter') == 'mode1-python-stagec-v1':
        try:
            require_stagec_review(batch, key, root)
        except Exception as error:
            return 'Python Stage C independent review invalid: ' + str(error)
    try:
        standalone_key, standalone_pin = case3_standalone_solve_pin(batch)
    except (ValueError, KeyError, TypeError) as error:
        return 'Standalone SOLVE contract invalid: ' + str(error)
    if standalone_pin is not None:
        try:
            verify_standalone_external_predecessor(batch, key, job, standalone_pin,
                                                   root=root, proof=proof, record=record)
        except (ValueError, KeyError, TypeError, OSError) as error:
            return 'Standalone external predecessor invalid: ' + str(error)
        return None
    if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
        try:
            rc03v4.assert_dependency_ready(batch, key, job, read_ledger(root))
        except (ValueError, KeyError, TypeError) as error:
            return 'RC03 V4 stage-1 qualification invalid: ' + str(error)
        return None
    if batch.get('adapter') == G0_EXP5_ADAPTER:
        try:
            g0exp5.assert_g0_dependency_ready(batch, read_ledger(root), proof=proof, root=root)
        except (ValueError, KeyError, TypeError) as error:
            return 'EXP_V5 G0 dependency/reservation invalid: ' + str(error)
        return None
    if not job.get('depends_on'):return None
    try:
        is_c3mc = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)
        if is_c3mc:
            require(proof is not None, 'Preflight proof required for Case 3 dependent SOLVE')
            dc = proof.get('datachecks',{}).get(job['id'],{})
            require(dc.get('status')=='PASS' and re.fullmatch(r'[0-9a-f]{64}',dc.get('dat_sha256','')), 'Predecessor datacheck not completed/verified on scratch')
            require(re.fullmatch(r'[0-9a-fA-F]{64}', str(dc.get('receipt_sha256',''))), 'Missing compute-side N2_DATACHECK_RECEIPT hash')
            require(bool(dc.get('receipt_reservation_id')), 'Missing compute-side datacheck reservation_id')
        path=(root/batch['dependency_review_path']).resolve()
        require(path.is_relative_to((root/'project_coordination').resolve()),'Review outside coordination')
        require(path.is_file(),'Predecessor scientific review pending')
        review=load(path)
        require(review.get('scientific_review')=='PASS','Predecessor scientific review has not passed')
        require(review.get('batch_manifest_sha256')==key and review.get('terminal_exit_status')==0 and review.get('reviewed_by') and review.get('evidence_report'),'Incomplete predecessor review')
        actual=receipts(root,key)
        for predecessor in job['depends_on']:
            require(actual.get(predecessor,{}).get('pbs_job_id')==review.get('predecessor_pbs_job_id') and re.fullmatch(r'\d+[.]mmaster02',review.get('predecessor_pbs_job_id','')),'Actual predecessor PBS receipt missing')
            if is_c3mc:
                pred_res = actual.get(predecessor,{}).get('reservation_id') or (record or {}).get('reservations',{}).get(predecessor)
                require(bool(pred_res) and review.get('predecessor_reservation_id')==pred_res, 'Predecessor reservation_id mismatch with review')
                require(dc.get('receipt_reservation_id')==pred_res, 'Compute receipt reservation_id does not match predecessor reservation')
                require(str(review.get('datacheck_receipt_sha256','')).upper()==str(dc.get('receipt_sha256','')).upper(), 'Scientific review not bound to exact N2_DATACHECK_RECEIPT SHA-256')
                require(bool(str(dc.get('receipt_pbs_job_id') or '').strip()) and dc.get('receipt_pbs_job_id')==review.get('predecessor_pbs_job_id'), 'Compute receipt missing/mismatched pbs_job_id')
        require(batch.get('dependency_thresholds') and batch.get('required_state_checks'),'Scientific gates missing')
        for name,limit in batch['dependency_thresholds'].items():
            value=float(review['metrics'][name]);require(math.isfinite(value) and 0<=value<=limit,'Failed quantitative criterion: '+name)
        require(all(review.get('state_checks',{}).get(name) is True for name in batch['required_state_checks']),'State preservation unverified')
        hashes=review.get('evidence_hashes',{})
        require(hashes and all(re.fullmatch(r'[0-9a-fA-F]{64}',h) for h in hashes.values()),'Actual hashed evidence required')
        if is_c3mc:
            art_hashes = dc.get('artifact_hashes') or {}
            require(art_hashes.get('dat','')==str(hashes.get('dat','')).lower(), 'Review dat hash mismatches compute receipt dat')
            require(art_hashes.get('msg','')==str(hashes.get('msg','')).lower(), 'Review msg hash mismatches compute receipt msg')
            require(art_hashes.get('inp','')==str(hashes.get('inp','')).lower(), 'Review inp hash mismatches compute receipt inp')
            require(art_hashes.get('uel','')==str(hashes.get('uel','')).lower(), 'Review uel hash mismatches compute receipt uel')
            local_ev = review.get('local_evidence_paths') or {}
            for lk, lp_rel in local_ev.items():
                lp = (root / lp_rel).resolve()
                require(lp.is_relative_to(root.resolve()) and lp.is_file(), 'Missing local review evidence file: ' + lk)
                require(digest(lp.read_bytes()).lower() == str(hashes.get(lk,'')).lower(), 'Reopened local review evidence byte mismatch: ' + lk)
    except (ValueError,KeyError,TypeError) as error:return str(error)
    return None


def reserve(command,root=ROOT):
    with locked(root):
        data=read_ledger(root)
        for key,record in data['batches'].items():
            path=Path(record['manifest_path'])
            if not path.is_file() or digest(path.read_bytes())!=key:continue  # Superseded frozen revision, audit retained.
            try:
                candidate_batch=load(path)
            except Exception:
                continue
            matches=[j for j in candidate_batch.get('jobs',[]) if canonical(j.get('command',''))==canonical(command)]
            if not matches:continue
            batch,livekey,_=validate_manifest(record['manifest_path'],root)
            require(livekey==key,'Manifest changed; refresh technical preflight')
            require(len(matches)==1,'Ambiguous job command')
            job=matches[0]
            proof=record['preflight']
            checked=datetime.fromisoformat(proof['checked_at'])
            reservations=sum(1 for b in data['batches'].values() for event in b.get('audit',[]) if event.get('event')=='SUBMISSION_RESERVED' and datetime.fromisoformat(event['at'])>=checked)
            if batch.get('adapter') in CASE3_METHODC_ADAPTERS:
                require(proof['active_job_count']+reservations==0,'Case 3 single-job scheduler exclusivity violated: active job or pending reservation exists')
            else:
                # Owner 18 Dec: narrowly exempt the two exact registered Method A
                # R3 contracts; named-job once-only accounting follows.
                require(method_a_parallel_approved(batch) or benchmark_36h_parallel_approved(batch) or proof['active_job_count']+reservations<32,'Project job count exceeds the owner-authorized internal ceiling (32); PBS schedules the real capacity')
            require(record['attempts'].get(job['id'],0)==0 and job['id'] not in receipts(root,key),'Job already submitted/reserved; reconcile scheduler; no duplicate')
            # Durable named-job check across ALL manifest-hash revisions.
            named=named_job_ledger(data, root)
            ident=named_job_identity(batch, job)
            require(not (named.get(ident) or {}).get('count',0),'Named job already consumed (once-only, hash-independent): '+ident)
            error=dependency_error(batch,key,job,root,proof=proof,record=record);require(error is None,error)
            standalone_key, standalone_pin = case3_standalone_solve_pin(batch)
            if standalone_pin is not None:
                allowances=data.setdefault('allowances',{})
                require(not (allowances.get(standalone_pin['allowance_id']) or {}).get('count',0),
                        'Standalone SOLVE one-shot allowance already consumed: '+standalone_pin['allowance_id'])
            res_id = 'RES-M1C3-N2-%s-%s' % (key[:12].upper(), job['id'])
            stage1_auth_record = None
            if batch.get('adapter') == RC03V4_STAGE1_ADAPTER:
                # Reuse the existing locked ledger transaction: reservation +
                # named-job consumption + audit + trust-root authorization are
                # committed together or not at all.
                stage1_auth_record = rc03v4.issue_stage1_authorization(data, key, batch, job, res_id)
            if batch.get('adapter') == G0_EXP5_ADAPTER:
                g0exp5.record_g0_reservation(data, batch, key, res_id)
            record.setdefault('reservations', {})[job['id']] = res_id
            record['attempts'][job['id']]=1
            now_iso=datetime.now(timezone.utc).isoformat()
            audit_event={'job':job['id'],'event':'SUBMISSION_RESERVED','reservation_id':res_id,'at':now_iso,'command_sha256':job['command_sha256']}
            if stage1_auth_record is not None:
                _s1p = rc03v4.resolve_stage1_profile_for_batch(batch)
                audit_event['stage1_authorization_id'] = stage1_auth_record['auth_id']
                audit_event['stage1_attempt'] = stage1_auth_record['attempt']
                audit_event['stage1_operation'] = _s1p['operation']
                audit_event['stage1_uel_sha256'] = _s1p['uel_sha256']
                audit_event['stage1_launched_deck_sha256'] = rc03v4.HOLD_DECK_SHA
                audit_event['stage1_mesh_sha256'] = rc03v4.MESH_INVENTORY_SHA
                audit_event['stage1_contract_file_sha256'] = stage1_auth_record['contract_file_sha256']
            if standalone_pin is not None:
                audit_event['allowance_id']=standalone_pin['allowance_id']
                audit_event['authorization_correlation_id']=standalone_pin['authorization_correlation_id']
                if standalone_pin.get('continuation_authorization_correlation_id'):
                    audit_event['continuation_authorization_correlation_id'] = \
                        standalone_pin['continuation_authorization_correlation_id']
                if standalone_pin.get('external_predecessor_controller_reservation'):
                    audit_event['predecessor_controller_reservation'] = \
                        standalone_pin['external_predecessor_controller_reservation']
                allowance_entry = {
                    'count':1,'manifest_sha256':key,'job':job['id'],'reservation_id':res_id,
                    'consumed_at':now_iso,
                    'authorization_correlation_id':standalone_pin['authorization_correlation_id'],
                    'predecessor_pbs_job_id':standalone_pin['external_predecessor_pbs_job_id'],
                    'predecessor_reservation':standalone_pin['external_predecessor_reservation'],
                    'predecessor_receipt_sha256':standalone_pin['predecessor_receipt_sha256'],
                    'allowance_maximum': standalone_pin.get('allowance_max_submissions', 1)}
                if standalone_pin.get('external_predecessor_controller_reservation'):
                    allowance_entry['predecessor_controller_reservation'] = \
                        standalone_pin['external_predecessor_controller_reservation']
                    allowance_entry['predecessor_executed_manifest_sha256'] = \
                        standalone_pin['external_predecessor_executed_manifest_sha256']
                allowances[standalone_pin['allowance_id']]=allowance_entry
            record['audit'].append(audit_event)
            entry=named.setdefault(ident,{'count':0,'job_ids':[],'manifest_keys':[],'events':[]})
            entry['count']=entry.get('count',0)+1
            if job['id'] not in entry['job_ids']: entry['job_ids'].append(job['id'])
            if key not in entry['manifest_keys']: entry['manifest_keys'].append(key)
            entry['events'].append({'job':job['id'],'count':1,'event':'SUBMISSION_RESERVED','reservation_id':res_id,'at':now_iso,'manifest_key':key})
            save_ledger(data,root);return res_id
        raise ValueError('No matching technically qualified manifest; run Invoke-Mode1Execution.ps1')


def record_g0_stage1_outcome(
    manifest_path,
    pbs_job_id,
    exit_status,
    dat_path,
    scheduler_terminal_path,
    exec_record_path,
    notification_evidence_path,
    dc_guard_receipt_path=None,
    receipt_out_path=None,
    root=ROOT,
):
    """Genuine controller API recording & authenticating Stage-1 G0 terminal outcome."""
    with locked(root):
        data = read_ledger(root)
        rec = g0exp5.record_g0_stage1_terminal_outcome(
            data,
            root=Path(root),
            manifest_path=Path(manifest_path),
            pbs_job_id=pbs_job_id,
            exit_status=exit_status,
            dat_path=Path(dat_path),
            scheduler_terminal_path=Path(scheduler_terminal_path),
            exec_record_path=Path(exec_record_path),
            notification_evidence_path=Path(notification_evidence_path),
            dc_guard_receipt_path=Path(dc_guard_receipt_path) if dc_guard_receipt_path else None,
            receipt_out_path=Path(receipt_out_path) if receipt_out_path else None,
        )
        save_ledger(data, root)
        return rec


def status(key,root=ROOT):
    data=read_ledger(root);record=data['batches'][key];batch,actual,_=validate_manifest(record['manifest_path'],root)
    require(actual==key,'Manifest changed; refresh preflight')
    proof=record.get('preflight')
    ready=[];blocked=[]
    for job in batch['jobs']:
        if record['attempts'].get(job['id'],0) or job['id'] in receipts(root,key):continue
        error=dependency_error(batch,key,job,root,proof=proof,record=record)
        if error:blocked.append({'job':job['id'],'reason':error})
        else:ready.append(job['id'])
    return {'ready_jobs':ready,'blocked_jobs':blocked,'attempts':record['attempts']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--prepare',action='store_true');parser.add_argument('--command64');parser.add_argument('--status')
    parser.add_argument('--record-g0-stage1-outcome',action='store_true')
    parser.add_argument('--g0-manifest');parser.add_argument('--g0-pbs-job-id');parser.add_argument('--g0-exit-status',type=int)
    parser.add_argument('--g0-dat-path');parser.add_argument('--g0-scheduler-terminal');parser.add_argument('--g0-exec-record');parser.add_argument('--g0-notification-evidence');parser.add_argument('--g0-dc-receipt');parser.add_argument('--g0-receipt-out')
    args=parser.parse_args()
    try:
        if args.prepare:
            incoming=sys.stdin.read().lstrip('\ufeff\xef\xbb\xbf')
            require(bool(incoming.strip()),'Empty technical preflight transport')
            try:
                if not incoming.lstrip().startswith('{'):incoming=base64.b64decode(incoming.strip(),validate=True).decode('utf-8')
                request=json.loads(incoming)
            except json.JSONDecodeError as error:raise ValueError('Invalid technical preflight JSON transport') from error
            print(json.dumps({'manifest_sha256':prepare(request)}))
        elif args.record_g0_stage1_outcome:
            rec = record_g0_stage1_outcome(
                args.g0_manifest, args.g0_pbs_job_id, args.g0_exit_status,
                args.g0_dat_path, args.g0_scheduler_terminal, args.g0_exec_record,
                args.g0_notification_evidence, args.g0_dc_receipt, args.g0_receipt_out, root=ROOT
            )
            print(json.dumps({'recorded': True, 'receipt_sha256': rec['receipt_sha256'], 'dat_sha256': rec['dat_sha256']}))
        elif args.status:print(json.dumps(status(args.status)))
        elif args.command64:
            res_id=reserve(base64.b64decode(args.command64,validate=True).decode());print(json.dumps({'decision':'allow','reservation_id':res_id}))
        else:raise ValueError('Missing technical execution action')
    except Exception as error:
        print(json.dumps({'decision':'deny','reason':str(error)}));return 1
    return 0

if __name__=='__main__':sys.exit(main())
