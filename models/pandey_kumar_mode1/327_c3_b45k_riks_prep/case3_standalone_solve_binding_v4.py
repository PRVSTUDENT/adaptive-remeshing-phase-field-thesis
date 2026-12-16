# -*- coding: utf-8 -*-
"""PBS-side verifier for the Case 3 STANDALONE SOLVE external-predecessor binding.

Agent 3, CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_BINDING_V1 extended by
B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_CLOSURE_V3 (ORCH45 ORCH45-A3-02/05/08).

The PBS launch path calls this module BEFORE the solver launch and aborts
(exit 89, fail-closed) on any missing, stale, unrelated or modified evidence:

  * the engine-deployed ``M1_MC_C3_SOLVE_BINDING.json`` is opened O_NOFOLLOW
    and parsed from the same descriptor that was hashed;
  * the binding must be the one produced for EXACTLY this manifest
    (``manifest_sha256``), this job id and the engine reservation pattern
    ``RES-M1C3-N2-<manifest[:12]>-<job_id>`` (derived dynamically from the
    actual staged manifest bytes; no manifest digest is hard-coded);
  * the executed attempt deck/UEL/verifier copies must hash to the manifest
    pins, the frozen UEL ``CE8D5EDC...`` and the exact staged verifier bytes;
  * the accepted external predecessor evidence must hash to the pinned
    records and carry the pinned PBS job id, compute reservation, executed
    manifest identity and accepted datacheck evidence. Two pin schemas exist:
      - C07_DATACHECK_RECEIPT_JSON_V1: single canonical DC receipt JSON;
      - B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1: canonical attempt-local
        raw-hash closure + outcome record + attempt-local verification record
        + submission receipt, all pinned by exact SHA-256;
  * the scientific review evidence bytes must hash to the binding's
    ``expected_scientific_review_sha256`` and be bound to this exact manifest,
    the Decision A correlation and the same accepted predecessor;
  * the one-shot allowance identity and every external-predecessor pin must
    agree across manifest, binding, evidence and review AND against the exact
    pins compiled into this module (a crafted manifest cannot relax them).

Pure standard library so the identical module runs in the PBS bash runtime and
under the offline qualification harness. It contains NO abaqus launch code.
"""

import argparse
import hashlib
import json
import os
import stat
import sys

FROZEN_UEL = 'CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6'
STANDALONE_CONTRACT = 'CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1'
# Small JSON evidence files (manifest/binding/review/receipt) are bounded at
# 1 MiB; executed deck/UEL attempt copies are bounded at 512 MiB.
MAX_DOC_BYTES = 1024 * 1024
MAX_ARTIFACT_BYTES = 512 * 1024 * 1024

# Exact pinned predecessor contracts. Identical to
# mode1_execution_gate.CASE3_STANDALONE_SOLVE_PINS except that the verifier
# module cannot embed its own SHA-256 (fixed point); the gate and preflight
# pin that hash and the PBS verifier instead checks the attempt-local verifier
# bytes against manifest.files['case3_standalone_solve_binding.py'].
STANDALONE_PINS = {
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
        'verifier_file': 'case3_standalone_solve_binding.py',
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
        'verifier_file': 'case3_standalone_solve_binding.py',
    },
    'B45K_V4': {
        'adapter': 'mode1-qualified-batch-v2',
        'job_kind': 'SOLVE',
        'job_id': 'C3_B45K_RIKS_SOLVE_V4',
        'operation_id': 'B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY',
        'campaign_id': 'CASE3_FIXED_MESH_RIKS_REFERENCE',
        'remote_run_dir': '/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1',
        'pbs_file': 'submit_C3_B45K_RIKS_SOLVE_V5.pbs',
        'pbs_sha256': '94E303067A44E1BA0A311F100BD781725D8405107B87E79CB7F2370F97FA3B3D',
        'pbs_job_name': 'C3_B45K_RIKS_SOLVE_V4',
        'pbs_guard_reservation_id': 'RES-C3B45K-RIKS-SOLVE-V4-B3E249',
        'authorization_correlation_id': 'HND-C22R-B45KV5-20261216-001',
        'predecessor_verification_correlation_id': 'HND-C22R-B45KOUT-20261215-001',
        'authorization_review_relpath': 'project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.validated-response.json',
        'authorization_schema': 'B45K_V5_SINGLE_EXECUTION_RELEASE_V1',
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
        'allowance_id': 'B45K_FORWARD_SOLVE_V4_RECOVERY_HND-C22R-B45KV5-20261216-001',
        'allowance_max_submissions': 1,
        'cpus': 1,
        'memory_gb_max': 16,
        'walltime_hours_max': 8,
        'verifier_file': 'case3_standalone_solve_binding_v4.py',
    },
}


def sha256_upper(data):
    return hashlib.sha256(data).hexdigest().upper()


def _read_regular(path, max_bytes=MAX_DOC_BYTES):
    """O_NOFOLLOW regular-file read: hash and parse the same bytes."""
    flags = os.O_RDONLY | getattr(os, 'O_CLOEXEC', 0)
    if hasattr(os, 'O_BINARY'):
        flags |= os.O_BINARY
    if hasattr(os, 'O_NOFOLLOW'):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise ValueError('not a regular file: %s' % path)
        if st.st_size > max_bytes:
            raise ValueError('file exceeds %d bytes: %s' % (max_bytes, path))
        chunks = []
        total = 0
        while True:
            block = os.read(fd, 1024 * 1024)
            if not block:
                break
            total += len(block)
            if total > max_bytes:
                raise ValueError('file grew beyond limit: %s' % path)
            chunks.append(block)
        return b''.join(chunks)
    finally:
        os.close(fd)


def _load_json(path, max_bytes=MAX_DOC_BYTES):
    raw = _read_regular(path, max_bytes)
    return json.loads(raw.decode('utf-8')), raw, sha256_upper(raw)


def verify(attempt_dir, manifest_path, binding_path, inp_path, uel_path, review_path,
           receipt_path, outcome_path=None, verification_path=None, submission_receipt_path=None):
    """Fail-closed verification; returns {'ok': bool, 'reasons': [...]}."""
    reasons = []

    def fail(message):
        reasons.append(message)

    result = {'ok': False, 'reasons': reasons, 'reservation_id': None,
              'binding_sha256': None, 'manifest_sha256': None,
              'review_sha256': None, 'receipt_sha256': None,
              'outcome_sha256': None, 'verification_sha256': None,
              'submission_receipt_sha256': None,
              'inp_sha256': None, 'uel_sha256': None, 'verifier_sha256': None,
              'attempt_dir': attempt_dir}

    try:
        manifest, _mraw, manifest_sha = _load_json(manifest_path)
    except Exception as exc:  # noqa: BLE001 - fail closed on any read error
        fail('staged manifest unreadable: %s' % exc)
        return result
    result['manifest_sha256'] = manifest_sha
    if not isinstance(manifest, dict):
        fail('staged manifest is not a JSON object')
        return result

    try:
        binding, _braw, binding_sha = _load_json(binding_path)
    except Exception as exc:  # noqa: BLE001
        fail('binding missing or unreadable: %s' % exc)
        return result
    result['binding_sha256'] = binding_sha
    if not isinstance(binding, dict):
        fail('binding is not a JSON object')
        return result

    contract = manifest.get('standalone_solve_contract')
    contract_key = str(manifest.get('standalone_solve_contract_key') or '').strip()
    if contract != STANDALONE_CONTRACT:
        fail('manifest does not opt in to the standalone SOLVE contract')
        return result
    if contract_key not in STANDALONE_PINS:
        fail('manifest standalone_solve_contract_key is not a pinned contract identity')
        return result
    pin = STANDALONE_PINS[contract_key]

    jobs = manifest.get('jobs') or []
    if len(jobs) != 1:
        fail('manifest does not contain exactly one job')
        return result
    job = jobs[0]
    job_id = str(job.get('id') or '')
    if job.get('job_kind') != 'SOLVE' or job.get('depends_on') != []:
        fail('manifest job is not a standalone SOLVE with depends_on=[]')
    if manifest.get('adapter') != pin['adapter']:
        fail('manifest adapter is not mode1-qualified-batch-v2')
    if manifest.get('external_predecessor_required') is not True:
        fail('manifest external_predecessor_required is not true')
    if manifest.get('max_submissions') != 1 or job.get('max_submissions') != 1 \
            or manifest.get('automatic_retry') is not False \
            or manifest.get('allowance_max_submissions') != pin.get('allowance_max_submissions', 1) \
            or job.get('retry', False) is not False:
        fail('manifest is not one-shot with automatic_retry=false')
    if job.get('execution') != 'single-rank serial' or job.get('queue') != 'entry_imfdfkmq':
        fail('manifest job is not single-rank serial on entry_imfdfkmq')
    if 'job_id' in pin and job_id != pin['job_id']:
        fail('manifest job id mismatch')
    if 'operation_id' in pin and str(manifest.get('operation_id') or '') != pin['operation_id']:
        fail('manifest operation_id mismatch')
    if 'campaign_id' in pin and str(manifest.get('campaign_id') or '') != pin['campaign_id']:
        fail('manifest campaign_id mismatch')
    if 'remote_run_dir' in pin and str(manifest.get('remote_run_dir') or '') != pin['remote_run_dir']:
        fail('manifest remote_run_dir mismatch')
    if 'pbs_file' in pin and str(job.get('pbs') or '') != pin['pbs_file']:
        fail('manifest PBS script identity mismatch')
    if 'cpus' in pin and job.get('cpus') != pin['cpus']:
        fail('manifest cpus outside pinned envelope')
    if 'memory_gb_max' in pin and not (
            isinstance(job.get('memory_gb'), int) and 1 <= job['memory_gb'] <= pin['memory_gb_max']):
        fail('manifest memory_gb outside pinned envelope')
    if 'walltime_hours_max' in pin and not (
            isinstance(job.get('walltime_hours'), int) and 1 <= job['walltime_hours'] <= pin['walltime_hours_max']):
        fail('manifest walltime_hours outside pinned envelope')

    # ---- Attempt copy hashes (executed deck / UEL / verifier) --------------
    try:
        inp_sha = sha256_upper(_read_regular(inp_path, MAX_ARTIFACT_BYTES))
        uel_sha = sha256_upper(_read_regular(uel_path, MAX_ARTIFACT_BYTES))
    except Exception as exc:  # noqa: BLE001
        fail('attempt input/UEL unreadable: %s' % exc)
        return result
    result['inp_sha256'] = inp_sha
    result['uel_sha256'] = uel_sha

    files = manifest.get('files') or {}
    verifier_name = pin.get('verifier_file')
    if not verifier_name:
        fail('pinned verifier file name missing')
    else:
        manifest_verifier_sha = str(files.get(verifier_name) or '').upper()
        if len(manifest_verifier_sha) != 64:
            fail('manifest files pin for the verifier source missing')
        try:
            attempt_verifier_sha = sha256_upper(_read_regular(
                os.path.join(attempt_dir, verifier_name), MAX_DOC_BYTES))
        except Exception as exc:  # noqa: BLE001
            fail('attempt verifier source unreadable: %s' % exc)
            attempt_verifier_sha = ''
        result['verifier_sha256'] = attempt_verifier_sha or None
        if attempt_verifier_sha != manifest_verifier_sha:
            fail('attempt verifier source differs from the manifest files pin')

    if inp_sha != pin['input_sha256'].upper():
        fail('attempt input hash differs from the pinned immutable deck')
    if inp_sha != str(manifest.get('input_sha256') or '').upper():
        fail('attempt input hash differs from manifest input_sha256 pin')
    if str(files.get(job.get('input')) or '').upper() != inp_sha:
        fail('attempt input hash differs from manifest files pin')
    if uel_sha != FROZEN_UEL:
        fail('attempt UEL is not the frozen CE8D5EDC UEL')
    if uel_sha != pin['uel_sha256'].upper():
        fail('attempt UEL hash differs from the pinned UEL')
    if uel_sha != str(manifest.get('uel_sha256') or '').upper():
        fail('attempt UEL hash differs from manifest uel_sha256 pin')
    if str(files.get(job.get('user_subroutine')) or '').upper() != uel_sha:
        fail('attempt UEL hash differs from manifest files pin')

    # ---- Pinned manifest fields / files -----------------------------------
    if str(manifest.get('authorization_correlation_id') or '') != pin['authorization_correlation_id']:
        fail('manifest authorization_correlation_id mismatch')
    if 'authorization_review_sha256' in pin:
        if str(manifest.get('authorization_review_sha256') or '').upper() != pin['authorization_review_sha256'].upper():
            fail('manifest authorization_review_sha256 mismatch')
    if str(manifest.get('review_correlation_id') or '') != pin['authorization_correlation_id']:
        fail('manifest review_correlation_id mismatch')
    if str(manifest.get('allowance_id') or '') != pin['allowance_id']:
        fail('manifest allowance_id mismatch')
    if str(binding.get('allowance_id') or '') != pin['allowance_id']:
        fail('binding allowance_id mismatch')
    if str(manifest.get('external_predecessor_pbs_job_id') or '') != pin['external_predecessor_pbs_job_id']:
        fail('manifest external_predecessor_pbs_job_id mismatch')
    if str(manifest.get('external_predecessor_reservation') or '') != pin['external_predecessor_reservation']:
        fail('manifest external_predecessor_reservation mismatch')
    if str(manifest.get('external_predecessor_executed_manifest') or '').upper() != (
            pin['external_predecessor_executed_manifest_sha256'].upper()
            if pin.get('external_predecessor_executed_manifest_field_form') == 'FULL_SHA256'
            else pin['external_predecessor_executed_manifest_prefix'].upper()):
        fail('manifest external_predecessor_executed_manifest mismatch')
    if str(manifest.get('external_predecessor_compliance_classification') or '') \
            != pin['external_predecessor_compliance_classification']:
        fail('manifest external predecessor compliance classification mismatch')
    if str(manifest.get('external_predecessor_receipt_file') or '') != pin['predecessor_receipt_file']:
        fail('manifest external predecessor receipt file mismatch')
    if str(manifest.get('external_predecessor_receipt_sha256') or '').upper() \
            != pin['predecessor_receipt_sha256'].upper():
        fail('manifest external predecessor receipt hash mismatch')
    if str(files.get(pin['predecessor_receipt_file']) or '').upper() \
            != pin['predecessor_receipt_sha256'].upper():
        fail('manifest files pin for the accepted predecessor receipt mismatch')
    for field, pin_file, pin_sha in (
            ('external_predecessor_outcome_file', 'predecessor_outcome_file', 'predecessor_outcome_sha256'),
            ('external_predecessor_outcome_sha256', 'predecessor_outcome_file', 'predecessor_outcome_sha256'),
            ('external_predecessor_attempt_verification_file', 'predecessor_attempt_verification_file',
             'predecessor_attempt_verification_sha256'),
            ('external_predecessor_attempt_verification_sha256', 'predecessor_attempt_verification_file',
             'predecessor_attempt_verification_sha256'),
            ('external_predecessor_submission_receipt_file', 'predecessor_submission_receipt_file',
             'predecessor_submission_receipt_sha256'),
            ('external_predecessor_submission_receipt_sha256', 'predecessor_submission_receipt_file',
             'predecessor_submission_receipt_sha256')):
        if pin_sha in pin and pin_file in pin:
            expected = pin[pin_file] if not field.endswith('_sha256') else pin[pin_sha]
            got = str(manifest.get(field) or '')
            if field.endswith('_sha256'):
                got, expected = got.upper(), expected.upper()
            if got != expected:
                fail('manifest pinned predecessor evidence identity mismatch: ' + field)
            if str(files.get(pin[pin_file]) or '').upper() != pin[pin_sha].upper():
                fail('manifest files pin mismatch: ' + pin[pin_file])
    if 'external_predecessor_controller_reservation' in pin:
        if str(manifest.get('external_predecessor_controller_reservation') or '') \
                != pin['external_predecessor_controller_reservation']:
            fail('manifest external_predecessor_controller_reservation mismatch')
    if 'continuation_authorization_correlation_id' in pin:
        if str(manifest.get('continuation_review_correlation_id') or '') \
                != pin['continuation_authorization_correlation_id']:
            fail('manifest continuation_review_correlation_id mismatch')
        if str(manifest.get('continuation_authorization_review_sha256') or '').upper() \
                != pin['continuation_authorization_review_sha256'].upper():
            fail('manifest continuation_authorization_review_sha256 mismatch')
    if 'job_notifications_sha256' in pin and str(files.get('job_notifications.sh') or '').upper() \
            != pin['job_notifications_sha256'].upper():
        fail('manifest job_notifications.sh pin mismatch')
    if 'n2_execution_guard_sha256' in pin and str(files.get('n2_execution_guard.py') or '').upper() \
            != pin['n2_execution_guard_sha256'].upper():
        fail('manifest n2_execution_guard.py pin mismatch')

    # ---- Binding identity / reservation anchor -----------------------------
    if binding.get('standalone_contract') != STANDALONE_CONTRACT:
        fail('binding standalone_contract mismatch')
    if str(binding.get('manifest_sha256') or '').upper() != manifest_sha:
        fail('binding manifest_sha256 does not match the staged manifest bytes')
    if str(binding.get('job_id') or '') != job_id:
        fail('binding job_id does not match the manifest job')
    expected_reservation = 'RES-M1C3-N2-%s-%s' % (manifest_sha[:12].upper(), job_id)
    if str(binding.get('solve_reservation_id') or '') != expected_reservation:
        fail('binding solve_reservation_id is not the engine-issued reservation for this manifest/job')
    result['reservation_id'] = str(binding.get('solve_reservation_id') or '') or None
    if str(binding.get('inp_sha256') or '').upper() != inp_sha:
        fail('binding inp_sha256 mismatch')
    if str(binding.get('uel_sha256') or '').upper() != uel_sha:
        fail('binding uel_sha256 mismatch')
    if str(binding.get('authorization_correlation_id') or '') != pin['authorization_correlation_id']:
        fail('binding authorization_correlation_id mismatch')
    if str(binding.get('external_predecessor_pbs_job_id') or '') != pin['external_predecessor_pbs_job_id']:
        fail('binding external_predecessor_pbs_job_id mismatch')
    if str(binding.get('external_predecessor_reservation') or '') != pin['external_predecessor_reservation']:
        fail('binding external_predecessor_reservation mismatch')
    if str(binding.get('external_predecessor_executed_manifest') or '').upper() \
            != pin['external_predecessor_executed_manifest_prefix'].upper():
        fail('binding external_predecessor_executed_manifest mismatch')
    if str(binding.get('external_predecessor_receipt_sha256') or '').upper() \
            != pin['predecessor_receipt_sha256'].upper():
        fail('binding external_predecessor_receipt_sha256 mismatch')
    if 'external_predecessor_controller_reservation' in pin and str(
            binding.get('external_predecessor_controller_reservation') or '') \
            != pin['external_predecessor_controller_reservation']:
        fail('binding external_predecessor_controller_reservation mismatch')
    for binding_key, pin_key in (
            ('external_predecessor_outcome_sha256', 'predecessor_outcome_sha256'),
            ('external_predecessor_attempt_verification_sha256', 'predecessor_attempt_verification_sha256'),
            ('external_predecessor_submission_receipt_sha256', 'predecessor_submission_receipt_sha256')):
        if pin_key in pin and str(binding.get(binding_key) or '').upper() != pin[pin_key].upper():
            fail('binding ' + binding_key + ' mismatch')

    if pin.get('predecessor_schema') == 'B45K_ATTEMPT_LOCAL_RAW_HASH_CLOSURE_V1':
        # ---- B45K canonical attempt-local raw-hash closure + evidence ------
        try:
            closure, _craw, closure_sha = _load_json(receipt_path)
        except Exception as exc:  # noqa: BLE001
            fail('B45K raw-hash closure missing or unreadable: %s' % exc)
            return result
        result['receipt_sha256'] = closure_sha
        if closure_sha != pin['predecessor_receipt_sha256'].upper():
            fail('B45K raw-hash closure bytes differ from the pinned record')
        if str(closure.get('job_id') or '') != pin['external_predecessor_pbs_job_id']:
            fail('B45K raw-hash closure PBS job id mismatch')
        if str(closure.get('verdict') or '') != 'CLOSED':
            fail('B45K raw-hash closure verdict is not CLOSED')
        if str(closure.get('attempt_dir') or '').rstrip('/') \
                != pin['external_predecessor_attempt_dir'].rstrip('/'):
            fail('B45K raw-hash closure attempt dir mismatch')
        matches = closure.get('matches_expected') or {}
        if matches.get(job.get('input')) is not True or matches.get(job.get('user_subroutine')) is not True:
            fail('B45K raw-hash closure deck/UEL expected-hash match not affirmative')
        closure_shas = closure.get('sha256') or {}
        for name, expected in (
                (job.get('input'), pin['input_sha256']),
                (job.get('user_subroutine'), pin['uel_sha256']),
                ('C3_B45K_RIKS_DC.dat', pin['predecessor_dat_sha256']),
                ('C3_B45K_RIKS_DC.msg', pin['predecessor_msg_sha256']),
                ('C3_B45K_RIKS_DC_stdout.log', pin['predecessor_stdout_sha256']),
                ('C3_B45K_RIKS_DC_exec_record.json', pin['predecessor_exec_record_sha256']),
                ('uel_energy_balance.csv', pin['predecessor_energy_sha256'])):
            if str(closure_shas.get(name) or '').upper() != expected.upper():
                fail('B45K raw-hash closure artifact hash mismatch: %s' % name)
        if not outcome_path or not verification_path or not submission_receipt_path:
            fail('B45K pinned predecessor evidence paths missing on verifier command line')
            return result
        try:
            outcome, _oraw, outcome_sha = _load_json(outcome_path)
        except Exception as exc:  # noqa: BLE001
            fail('B45K predecessor outcome record missing or unreadable: %s' % exc)
            return result
        result['outcome_sha256'] = outcome_sha
        if outcome_sha != pin['predecessor_outcome_sha256'].upper():
            fail('B45K predecessor outcome record differs from the pinned record')
        if str(outcome.get('pbs_job_id') or '') != pin['external_predecessor_pbs_job_id'] \
                or outcome.get('job_state') != 'F' or outcome.get('exit_status') != 0 \
                or outcome.get('verdict') != 'PASS':
            fail('B45K predecessor outcome record is not an accepted completed datacheck')
        oev = outcome.get('evidence') or {}
        if 'ANALYSIS DATACHECK COMPLETE' not in str(oev.get('dat') or ''):
            fail('B45K predecessor outcome DAT completion banner missing')
        if 'Abaqus JOB C3_B45K_RIKS_DC COMPLETED' not in str(oev.get('stdout') or ''):
            fail('B45K predecessor outcome stdout completion banner missing')
        if ('reservation_id ' + pin['external_predecessor_reservation']) not in str(oev.get('exec_record') or ''):
            fail('B45K predecessor outcome compute reservation mismatch')
        try:
            verification, _vraw, verification_sha = _load_json(verification_path)
        except Exception as exc:  # noqa: BLE001
            fail('B45K attempt-local verification record missing or unreadable: %s' % exc)
            return result
        result['verification_sha256'] = verification_sha
        if verification_sha != pin['predecessor_attempt_verification_sha256'].upper():
            fail('B45K attempt-local verification record differs from the pinned record')
        if str(verification.get('job') or '') != pin['external_predecessor_pbs_job_id'] \
                or str(verification.get('attempt_dir') or '').rstrip('/') \
                != pin['external_predecessor_attempt_dir'].rstrip('/') \
                or str(verification.get('correlation') or '') != pin.get('predecessor_verification_correlation_id', pin['authorization_correlation_id']):
            fail('B45K attempt-local verification identity mismatch')
        if verification.get('match') is not True \
                or verification.get('datacheck_completed') is not True \
                or verification.get('datacheck_repeated') is not False \
                or verification.get('error_lines') != 0 \
                or str(verification.get('decision_B') or '') != 'ACCEPT' \
                or not str(verification.get('decision_A') or '').upper().startswith('GRANT'):
            fail('B45K attempt-local verification outcome invalid')
        eh = verification.get('executed_hashes') or {}
        if str(eh.get(job.get('input')) or '').upper() != pin['input_sha256'].upper() \
                or str(eh.get(job.get('user_subroutine')) or '').upper() != pin['uel_sha256'].upper():
            fail('B45K attempt-local executed deck/UEL hash mismatch')
        artifacts = set(verification.get('artifacts_present') or [])
        if not {'C3_B45K_RIKS_DC.dat', 'C3_B45K_RIKS_DC.msg',
                'C3_B45K_RIKS_DC_exec_record.json', 'C3_B45K_RIKS_DC_stdout.log'} <= artifacts:
            fail('B45K attempt-local required predecessor artifacts missing')
        try:
            submission, _sraw, submission_sha = _load_json(submission_receipt_path)
        except Exception as exc:  # noqa: BLE001
            fail('B45K predecessor submission receipt missing or unreadable: %s' % exc)
            return result
        result['submission_receipt_sha256'] = submission_sha
        if submission_sha != pin['predecessor_submission_receipt_sha256'].upper():
            fail('B45K predecessor submission receipt differs from the pinned record')
        if str(submission.get('pbs_job_id') or '') != pin['external_predecessor_pbs_job_id'] \
                or str(submission.get('candidate_sha256') or '').upper() != pin['input_sha256'].upper() \
                or str(submission.get('uel_sha256') or '').upper() != pin['uel_sha256'].upper() \
                or str(submission.get('pbs_sha256') or '').upper() != pin['predecessor_executed_pbs_sha256'].upper():
            fail('B45K predecessor submission receipt identity/hash mismatch')
        receipt_sha = closure_sha
    else:
        # ---- C07 accepted external predecessor receipt ---------------------
        try:
            receipt, _rraw, receipt_sha = _load_json(receipt_path)
        except Exception as exc:  # noqa: BLE001
            fail('accepted predecessor receipt missing or unreadable: %s' % exc)
            return result
        result['receipt_sha256'] = receipt_sha
        if receipt_sha != pin['predecessor_receipt_sha256'].upper():
            fail('accepted predecessor receipt bytes differ from the pinned receipt')
        if receipt_sha != str(manifest.get('external_predecessor_receipt_sha256') or '').upper():
            fail('accepted predecessor receipt bytes differ from the manifest pin')
        if str(binding.get('external_predecessor_receipt_sha256') or '').upper() != receipt_sha:
            fail('binding external_predecessor_receipt_sha256 mismatch')
        ev = receipt.get('evidence') or {}
        pbs_pin = pin['external_predecessor_pbs_job_id']
        res_pin = pin['external_predecessor_reservation']
        executed = receipt.get('executed_package') or {}
        if str(receipt.get('pbs_job_id') or '') != pbs_pin:
            fail('accepted predecessor receipt PBS job id mismatch')
        if str(ev.get('reservation') or '') != res_pin:
            fail('accepted predecessor receipt reservation mismatch')
        if str(receipt.get('deck_sha256') or '').upper() != inp_sha:
            fail('accepted predecessor receipt deck hash mismatch')
        if str(receipt.get('uel_sha256') or '').upper() != uel_sha:
            fail('accepted predecessor receipt UEL hash mismatch')
        if str(executed.get('manifest_sha256') or '').upper() \
                != pin['external_predecessor_executed_manifest_sha256'].upper():
            fail('accepted predecessor receipt executed manifest mismatch')
        if str(ev.get('dat_sha256') or '').upper() != pin['predecessor_dat_sha256'].upper():
            fail('accepted predecessor receipt DAT evidence hash mismatch')
        if ev.get('rc') != 0 or ev.get('banner') != 'ANALYSIS DATACHECK COMPLETE':
            fail('accepted predecessor receipt is not an accepted datacheck')
        if 'DATACHECK_PASSED' not in str(receipt.get('classification') or ''):
            fail('accepted predecessor datacheck classification missing')
        if (receipt.get('accounting') or {}).get('ledger_reconciled') is not True:
            fail('accepted predecessor receipt is not reconciled')

    # ---- Scientific review evidence ---------------------------------------
    try:
        review, _vraw, review_sha = _load_json(review_path)
    except Exception as exc:  # noqa: BLE001
        fail('scientific review evidence missing or unreadable: %s' % exc)
        return result
    result['review_sha256'] = review_sha
    if str(binding.get('expected_scientific_review_sha256') or '').upper() != review_sha:
        fail('scientific review bytes differ from the binding expected_scientific_review_sha256')
    if review.get('scientific_review') != 'PASS':
        fail('scientific review has not passed')
    if str(review.get('batch_manifest_sha256') or '').lower() != manifest_sha.lower():
        fail('scientific review is not bound to this exact manifest')
    if review.get('terminal_exit_status') != 0:
        fail('scientific review terminal exit status invalid')
    if not review.get('reviewed_by') or not review.get('evidence_report'):
        fail('scientific review provenance incomplete')
    corr = pin['authorization_correlation_id']
    if str(review.get('authorization_correlation_id') or '') != corr:
        fail('scientific review Decision A correlation mismatch')
    pred_corr = pin.get('predecessor_verification_correlation_id', corr)
    if 'predecessor_verification_correlation_id' in pin and str(review.get('predecessor_verification_correlation_id') or '') != pred_corr:
        fail('scientific review predecessor verification correlation mismatch')
    if str(review.get('predecessor_pbs_job_id') or '') != pin['external_predecessor_pbs_job_id']:
        fail('scientific review predecessor PBS job id mismatch')
    if str(review.get('predecessor_reservation_id') or '') != pin['external_predecessor_reservation']:
        fail('scientific review predecessor reservation mismatch')
    if str(review.get('datacheck_receipt_sha256') or '').upper() != receipt_sha:
        fail('scientific review is not bound to the accepted predecessor receipt hash')
    if not str(review.get('external_predecessor_executed_manifest') or '').upper().startswith(
            pin['external_predecessor_executed_manifest_prefix'].upper()):
        fail('scientific review executed-manifest identity mismatch')
    thresholds = manifest.get('dependency_thresholds') or {}
    metrics = review.get('metrics') or {}
    if not thresholds:
        fail('manifest declares no scientific dependency thresholds')
    for name, limit in thresholds.items():
        try:
            value = float(metrics[name])
        except (KeyError, TypeError, ValueError):
            fail('scientific review metric missing: %s' % name)
            continue
        if value != value or value in (float('inf'), float('-inf')) or value < 0 or value > float(limit):
            fail('failed quantitative criterion: %s' % name)
    required_state = manifest.get('required_state_checks') or []
    if not required_state:
        fail('manifest declares no required state checks')
    for name in required_state:
        if (review.get('state_checks') or {}).get(name) is not True:
            fail('state preservation unverified: %s' % name)
    hashes = review.get('evidence_hashes') or {}
    if not hashes:
        fail('scientific review carries no hashed evidence')
    expected_hashes = {
        'inp': inp_sha,
        'uel': uel_sha,
        'dat': pin['predecessor_dat_sha256'].upper(),
        'receipt': receipt_sha,
    }
    for key, expected in expected_hashes.items():
        if str(hashes.get(key) or '').upper() != expected:
            fail('scientific review evidence_hashes[%s] mismatch' % key)

    result['ok'] = len(reasons) == 0
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Case 3 standalone SOLVE external-predecessor binding verifier (no launch)')
    parser.add_argument('--attempt-dir', required=True)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--binding', required=True)
    parser.add_argument('--inp', required=True)
    parser.add_argument('--uel', required=True)
    parser.add_argument('--review', required=True)
    parser.add_argument('--receipt', required=True)
    parser.add_argument('--outcome', default=None)
    parser.add_argument('--verification', default=None)
    parser.add_argument('--submission-receipt', default=None)
    parser.add_argument('--identity-out', default=None)
    args = parser.parse_args(argv)
    result = verify(args.attempt_dir, args.manifest, args.binding, args.inp,
                    args.uel, args.review, args.receipt, args.outcome,
                    args.verification, args.submission_receipt)
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.identity_out:
        tmp = args.identity_out + '.tmp'
        with open(tmp, 'w', encoding='utf-8', newline='\n') as stream:
            stream.write(text + '\n')
        os.replace(tmp, args.identity_out)
    print(text)
    if not result['ok']:
        print('C3_STANDALONE_SOLVE_BINDING_REJECTED reasons=%d' % len(result['reasons']))
        return 89
    print('C3_STANDALONE_SOLVE_BINDING_VERIFIED reservation=%s' % result['reservation_id'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
