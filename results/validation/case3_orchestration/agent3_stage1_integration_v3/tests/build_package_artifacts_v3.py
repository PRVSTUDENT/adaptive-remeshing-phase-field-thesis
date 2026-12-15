#!/usr/bin/env python
"""Build the static release artifacts of the V3 integration package.

OFFLINE ONLY.  Writes only inside
results/validation/case3_orchestration/agent3_stage1_integration_v3/.
Never modifies production scripts, canonical ledgers or immutable inputs.
"""
import difflib
import hashlib
import json
import pathlib

import stage1_manifest_builder_v3 as B

REPO = B.REPO
QDIR = B.QDIR
CAND = QDIR / 'controller_candidate'
V2_DEPL = REPO / 'results/validation/case3_orchestration/agent3_stage1_controller_v2/deployable'

BASELINE_FILES = {
    'scripts/hpc/mode1_execution_gate.py':
        'A859659AA37671B79C69D5EB6A185BABA8D02424BE56F4C455290A72CC2530E8',
    'scripts/hpc/preflight_package49_authorization.py':
        '53763DC70FF575758137770CEB63943FC9E06E6235B879044A7E5E6E6988476F',
    'scripts/hpc/Submit-Mode1Batch.ps1':
        '73982C55697B8F5D1C04B540A2B4AAB6F958578FC8AFDDACBBBA64D391BD5063',
}
UNCHANGED_PROTECTED = {
    'scripts/hpc/Invoke-Mode1Execution.ps1':
        '7C164132409389D4351A5C8FB7BB5676F238DDFD49E18FD2ABFD59484A26D472',
    'scripts/hpc/Invoke-Mode1Engine.ps1':
        'E84D93951E5B96D918F5ABEA9CA057221F4FFA4E70AE6EB3963E096C0C48BF0F',
    'scripts/hpc/case3_standalone_solve_binding.py':
        'D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0',
    'scripts/hpc/notify_mode1_submitted.sh':
        '8ABC7893D5BD3CEC9937DC3FB462CC8C7ACC9CDFC5F9411F02BA3403A778C833',
    '.agents/qsub-safety-gate.ps1':
        'F098A46C4D2F9A093C86B52FF706CB65C3D570055135DEFE782E80B14C61E7EB',
    '.agents/scripts/Invoke-GuardedSsh.ps1':
        '9F6AD37248B422AA42CF3EE6AAB8B75D5817E8CC7C47B76E6E559E92CE189FDB',
}
V2_CANDIDATE_HASHES = {
    'mode1_execution_gate.py': 'D13E766A6BA05F32FB776648D565C5EE2CA803F777D778B0DE3C5807F1277B47',
    'preflight_package49_authorization.py': '4F50C89F80BC6EA8D6B73919EB5F6A684DD9AE848FB858BECD5A4AC95FFC97FF',
    'Submit-Mode1Batch.ps1': '3A66B214688267D016FFB3C4B2FFD912C17DC2059EA996BEFE88E74CED97272E',
    'rc03v4_stage1_trust_root.py': '8E820D3305C5E05FE2C38EB181E6E176EF3502442798694FFFF463AECCAD167E',
}
TARGET_PATHS = {
    'mode1_execution_gate.py': 'scripts/hpc/mode1_execution_gate.py',
    'preflight_package49_authorization.py': 'scripts/hpc/preflight_package49_authorization.py',
    'Submit-Mode1Batch.ps1': 'scripts/hpc/Submit-Mode1Batch.ps1',
    'rc03v4_stage1_trust_root.py': 'scripts/hpc/rc03v4_stage1_trust_root.py',
}


def sha_file(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def write_json(path, obj):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return path


def unified_diff(old_text, new_text, fromfile, tofile):
    return ''.join(difflib.unified_diff(
        old_text.splitlines(keepends=True), new_text.splitlines(keepends=True),
        fromfile=fromfile, tofile=tofile, n=3))


def build():
    manifest_path = QDIR / 'manifest' / 'STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json'
    pbs_path = QDIR / 'staged' / B.PBS_NAME
    manifest_sha = sha_file(manifest_path)
    pbs_sha = sha_file(pbs_path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))

    # ---- scientific manifest reference ------------------------------------
    a6, a6_sha = B.load_scientific_manifest()
    write_json(QDIR / 'manifest' / 'SCIENTIFIC_MANIFEST_REFERENCE_V1.json', {
        'record': 'RC03_V4_STAGE1_SCIENTIFIC_MANIFEST_REFERENCE_V1',
        'operation_id': B.PREPARED_BY,
        'immutable': True,
        'scientific_manifest': {
            'path': B.SCIENTIFIC_MANIFEST_REL,
            'sha256': a6_sha,
            'record': a6.get('record'),
            'record_version': a6.get('record_version'),
            'package_id': a6.get('package_id'),
            'preserved_byte_unchanged': sha_file(REPO / B.SCIENTIFIC_MANIFEST_REL) == a6_sha,
        },
        'scientific_package_artifact_manifest': {
            'path': ('models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_STAGE1_CLOSURE_V2/'
                     'A6_S1V2_ARTIFACT_MANIFEST_V1.json'),
            'sha256': B.SCIENTIFIC_PACKAGE_SHA,
            'preserved_byte_unchanged':
                sha_file(REPO / 'models/pandey_kumar_mode1/329_agent6_c00_pipeline/'
                               'A6_STAGE1_CLOSURE_V2/A6_S1V2_ARTIFACT_MANIFEST_V1.json')
                == B.SCIENTIFIC_PACKAGE_SHA,
        },
        'controller_binding_fields_record': {
            'path': B.CONTROLLER_FIELDS_RECORD_REL,
            'sha256': B.CONTROLLER_FIELDS_RECORD_SHA,
            'preserved_byte_unchanged': sha_file(REPO / B.CONTROLLER_FIELDS_RECORD_REL)
            == B.CONTROLLER_FIELDS_RECORD_SHA,
        },
        'derived_bindings_carried_into_controller_manifest': {
            'acceptance_criteria_count': len(manifest.get('acceptance_criteria') or []),
            'required_files_four': manifest['execution_mode_contract']['required_files_four'],
            'experimental_identity_sha256':
                manifest['experimental_identity']['sha256'],
            'uel_content_anchor_sha256':
                manifest['experimental_identity']['uel_anchor_sha256'],
            'launched_input_deck_sha256':
                manifest['input_identity']['launched_input_deck']['sha256'],
            'source_model_deck_sha256':
                manifest['input_identity']['source_model_deck']['sha256'],
            'canonical_mesh_inventory_sha256':
                manifest['c07_receiver_mesh']['canonical_inventory_sha256'],
            'nphys': manifest['nphys'],
            'marker_bytes': manifest['marker_bytes'],
        },
        'controller_manifest_reference': {
            'path': ('results/validation/case3_orchestration/agent3_stage1_integration_v3/'
                     'manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json'),
            'sha256': manifest_sha,
        },
        'authority': ('the scientific manifest is referenced by exact digest only; this '
                      'package never edits Agent 6 files'),
    })

    # ---- staged-file hash inventory --------------------------------------
    staged_rows = [
        {'name': B.HOLD_NAME, 'role': 'LAUNCHED_HOLD_ONLY_INPUT_DECK',
         'source_path': B.HOLD_DECK_REL, 'sha256': B.HOLD_DECK_SHA,
         'source_is_immutable_repository_file': True,
         'note': 'launched input; authorization binds these exact bytes'},
        {'name': B.V4_NAME, 'role': 'EXPERIMENTAL_RC03_V4_USER_SUBROUTINE',
         'source_path': B.V4_SOURCE_REL, 'sha256': B.UEL_SHA,
         'source_is_immutable_repository_file': True,
         'note': 'single V4 identity for all four stages; source unchanged'},
        {'name': B.PBS_NAME, 'role': 'OFFLINE_GENERATED_PBS_SCRIPT',
         'source_path': ('results/validation/case3_orchestration/agent3_stage1_integration_v3/'
                         'staged/' + B.PBS_NAME),
         'sha256': pbs_sha, 'source_is_immutable_repository_file': False,
         'note': 'generated by tests/stage1_manifest_builder_v3.py; carries the explicit '
                 'datacheck argv; not staged or submitted'},
        {'name': B.NOTIFY_NAME, 'role': 'NOTIFICATION_HELPER',
         'source_path': B.NOTIFY_REL, 'sha256': sha_file(REPO / B.NOTIFY_REL),
         'source_is_immutable_repository_file': True,
         'note': 'staged under the contracted name job_notifications.sh'},
    ]
    for row in staged_rows:
        row['sha256_lower'] = row['sha256'].lower()
        row['bytes'] = (REPO / row['source_path']).stat().st_size if row['source_path'].startswith(
            ('models/', 'scripts/')) else (QDIR / 'staged' / B.PBS_NAME).stat().st_size
        row['declared_in_manifest_files'] = manifest['files'].get(row['name'])
        row['declared_matches_actual'] = (
            str(row['declared_in_manifest_files']).lower() == row['sha256'].lower())
    write_json(QDIR / 'staged' / 'STAGED_FILE_HASH_INVENTORY_V1.json', {
        'record': 'RC03_V4_STAGE1_STAGED_FILE_HASH_INVENTORY_V1',
        'operation_id': B.PREPARED_BY,
        'manifest_path': ('results/validation/case3_orchestration/agent3_stage1_integration_v3/'
                          'manifest/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V1.json'),
        'manifest_sha256': manifest_sha,
        'staged_files': staged_rows,
        'controller_written_contract_files_excluded_from_staging': list(B.CONTRACT_FILES),
        'controller_written_note': ('the four contract files are written by the controller '
                                    'into GETOUTDIR before launch and are NOT staged in files{}'),
        'staging_layout_rule': (
            'the manifest and these four staged files must be placed together in ONE directory '
            'under models/pandey_kumar_mode1/ (the gate refuses a manifest outside that subtree '
            'and resolves every files{} entry relative to the manifest directory); manifest '
            'directory bytes and every staged digest must match this inventory before prepare'),
        'source_model_deck_lineage_only': {
            'path': B.SOURCE_DECK_REL, 'sha256': B.SOURCE_DECK_SHA,
            'staged': False,
            'note': 'NEVER launched and never bound as deck_sha256; lineage provenance only',
        },
        'frozen_production_uel_refused': {'path': B.FROZEN_UEL_REL, 'sha256': B.FROZEN_SHA,
                                          'staged': False},
        'staged_status': 'NOT_STAGED__NOT_DEPLOYED__NOT_SUBMITTED',
    })

    # ---- correction diff + candidate identity manifest --------------------
    v2_trust = V2_DEPL / 'rc03v4_stage1_trust_root.py'
    corrected_trust = CAND / 'rc03v4_stage1_trust_root.py'
    trust_diff = unified_diff(
        v2_trust.read_text(encoding='utf-8'),
        corrected_trust.read_text(encoding='utf-8'),
        'a/scripts/hpc/rc03v4_stage1_trust_root.py (V2 candidate 8E820D33)',
        'b/scripts/hpc/rc03v4_stage1_trust_root.py (V3 candidate)')
    corr_path = CAND / 'CORRECTION_TRUST_ROOT_V2_TO_V3.diff'
    corr_path.write_text(trust_diff, encoding='utf-8')

    correction_log = {
        'record': 'RC03_V4_STAGE1_CONTROLLER_CORRECTION_LOG_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'preferred_outcome': 'preserve the four V2 candidate hashes unchanged',
        'observed_necessity': ('integrated acceptance tests I05 (missing/incorrect datacheck '
                               'mode) and I07 (non-integer marker_bytes) and ORCH56-INT-08 '
                               '(conflicting duplicated identity fields) FAILED against the '
                               'unmodified V2 candidate; see '
                               'evidence/pre_correction_integrated_failures.json'),
        'files_changed': [{
            'target_path': 'scripts/hpc/rc03v4_stage1_trust_root.py',
            'v2_candidate_sha256': V2_CANDIDATE_HASHES['rc03v4_stage1_trust_root.py'],
            'v3_candidate_sha256': sha_file(corrected_trust),
            'diff_file': ('controller_candidate/CORRECTION_TRUST_ROOT_V2_TO_V3.diff'),
            'diff_sha256': sha_file(corr_path),
            'corrections': [
                {'id': 'C1', 'orid': 'ORCH56-INT-06 / I05 / I04',
                 'change': ('verify_stage1_pbs_contract(): the staged PBS script must carry '
                            'exactly one Abaqus invocation equal to the pinned datacheck argv '
                            '(explicit datacheck, pinned hold-only input, pinned RC03 V4 '
                            'source, cpus=1, memory=16 gb, interactive); solve/restart-like '
                            'arguments refused; identity checks and directives required.'),
                 'invoked_from': ('validate_stage1_manifest() when the manifest path is '
                                  'supplied (mode1_execution_gate.validate_manifest, gate.prepare, '
                                  'gate.reserve, trust_root.emit_contract_files, '
                                  'trust_root.verify_stage1_staged_package)')},
                {'id': 'C2', 'orid': 'ORCH56-INT-08',
                 'change': ('_stage1_identity_values() + resolve_stage1_binding_fields(): every '
                            'populated duplicate representation of campaign, operation, stage '
                            'job name, UEL source, content anchor, launched deck, source model '
                            'deck and canonical mesh must equal one canonical value; conflicts '
                            'are refused fail-closed. prepared_by_operation stays distinct '
                            'preparation provenance (INT-02).'),
                 'invoked_from': 'validate_stage1_manifest()'},
                {'id': 'C3', 'orid': 'ORCH56-INT-04 / INT-05',
                 'change': ('required_files_four (scientific inventory) must agree with '
                            'required_files (controller inventory); optional resources.cpus / '
                            'resources.memory_gb aliases must equal the validated ncpus / '
                            'memory_gb_max (documentation-vs-implementation reconciliation '
                            'without weakening validation).')},
                {'id': 'C4', 'orid': 'ORCH56 / I07',
                 'change': ('marker_bytes must be the integer 4 at the manifest interface '
                            '(type is int) and at the descriptor interface (T2 requires int 4); '
                            'native code 66 behaviour of the unchanged RC03 V4 UEL is preserved '
                            'and never suppressed.')},
            ],
        }],
        'files_unchanged_from_v2_candidate': {
            'mode1_execution_gate.py': V2_CANDIDATE_HASHES['mode1_execution_gate.py'],
            'preflight_package49_authorization.py':
                V2_CANDIDATE_HASHES['preflight_package49_authorization.py'],
            'Submit-Mode1Batch.ps1': V2_CANDIDATE_HASHES['Submit-Mode1Batch.ps1'],
        },
        'why_gate_and_ps_need_no_change': (
            'mode1_execution_gate.validate_manifest already calls '
            'rc03v4.validate_stage1_manifest(batch, files, jobs[0], path) with the manifest '
            'path, so the PBS contract and duplicate-consistency corrections are enforced by '
            'the unchanged gate; Submit-Mode1Batch.ps1 requires an ISSUED trust-root '
            'authorization bound to the exact manifest bytes and reservation, which only '
            'gate.reserve issues after validate_stage1_manifest succeeded.'),
    }
    write_json(CAND / 'CORRECTION_LOG_V1.json', correction_log)

    # ---- deployment diff (production baseline -> candidate) ---------------
    diff_chunks = []
    for name in ('mode1_execution_gate.py', 'preflight_package49_authorization.py',
                 'Submit-Mode1Batch.ps1'):
        target = TARGET_PATHS[name]
        base = (REPO / target).read_text(encoding='utf-8')
        cand = (CAND / name).read_text(encoding='utf-8')
        diff_chunks.append(unified_diff(base, cand, 'a/' + target, 'b/' + target))
    diff_chunks.append(
        unified_diff('', corrected_trust.read_text(encoding='utf-8'),
                     '/dev/null', 'b/scripts/hpc/rc03v4_stage1_trust_root.py'))
    deploy_diff = ''.join(diff_chunks)
    dep_diff_path = CAND / 'DEPLOYMENT.diff'
    dep_diff_path.write_text(deploy_diff, encoding='utf-8')

    # ---- candidate controller identity manifest --------------------------
    managed = []
    for name, target in TARGET_PATHS.items():
        path = CAND / name
        base_sha = BASELINE_FILES.get(target)
        entry = {
            'candidate_path': ('results/validation/case3_orchestration/'
                               'agent3_stage1_integration_v3/controller_candidate/' + name),
            'target_path': target,
            'status': 'MODIFIED' if base_sha else 'NEW_FILE',
            'baseline_sha256': base_sha,
            'production_sha256_now': sha_file(REPO / target) if (REPO / target).is_file() else None,
            'candidate_sha256': sha_file(path),
            'candidate_bytes': path.stat().st_size,
            'v2_candidate_sha256': V2_CANDIDATE_HASHES[name],
            'preserved_from_v2': sha_file(path) == V2_CANDIDATE_HASHES[name],
            'correction_applied': sha_file(path) != V2_CANDIDATE_HASHES[name],
        }
        managed.append(entry)
    write_json(CAND / 'CONTROLLER_CANDIDATE_IDENTITY_MANIFEST_V1.json', {
        'record': 'RC03_V4_STAGE1_CONTROLLER_CANDIDATE_IDENTITY_MANIFEST_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'agent': 'AGENT 3 (existing controller owner)',
        'production_deployment': False,
        'managed_files': managed,
        'files_unchanged_from_v2_candidate': 3,
        'files_corrected': 1,
        'correction_log_file': 'controller_candidate/CORRECTION_LOG_V1.json',
        'correction_diff_file': 'controller_candidate/CORRECTION_TRUST_ROOT_V2_TO_V3.diff',
        'deployment_diff_file': 'controller_candidate/DEPLOYMENT.diff',
        'deployment_diff_sha256': sha_file(dep_diff_path),
        'unchanged_protected_files_now': {
            rel: {'expected': sha, 'actual': sha_file(REPO / rel) if (REPO / rel).is_file() else None}
            for rel, sha in UNCHANGED_PROTECTED.items()},
    })

    # ---- deployment and rollback procedure -------------------------------
    write_json(CAND / 'DEPLOYMENT_AND_ROLLBACK_V1.json', {
        'record': 'RC03_V4_STAGE1_INTEGRATED_DEPLOYMENT_AND_ROLLBACK_V1',
        'operation_id': B.PREPARED_BY,
        'review_basis': 'HND-C22R-ORCH56-20261215-001',
        'deployment_performed': False,
        'status': 'PROPOSED__NOT_DEPLOYED__AWAITING_ONE_COMBINED_RELEASE_DECISION',
        'managed_files': [
            {'target_path': m['target_path'], 'status': m['status'],
             'baseline_sha256': m['baseline_sha256'],
             'candidate_sha256': m['candidate_sha256'],
             'candidate_bytes': m['candidate_bytes']}
            for m in managed],
        'deployment_diff_file': 'controller_candidate/DEPLOYMENT.diff',
        'deployment_diff_sha256': sha_file(dep_diff_path),
        'deployment_rule': ('byte copy of the four candidate files onto the target paths, '
                            'then re-hash every target against candidate_sha256; nothing else '
                            'changes (no ledger, manifest, deck, UEL or model file)'),
        'preconditions': [
            'one independent combined deployment-and-stage1 release decision naming the exact '
            'controller hashes, manifest sha256 and PBS sha256 of this package',
            'no live preflight or reservation is valid before deployment bytes are re-hashed',
        ],
        'rollback_procedure': {
            'preconditions': [
                'if any stage-1 reservation/authorization/attempt exists, preserve every '
                'ledger, receipt and accounting row verbatim; roll back source files only',
            ],
            'steps': [
                '1. Read controller_candidate/CONTROLLER_CANDIDATE_IDENTITY_MANIFEST_V1.json and '
                'verify baseline_sha256/candidate_sha256 against current repository bytes.',
                '2. Restore scripts/hpc/mode1_execution_gate.py to baseline '
                + BASELINE_FILES['scripts/hpc/mode1_execution_gate.py'] + '.',
                '3. Restore scripts/hpc/preflight_package49_authorization.py to baseline '
                + BASELINE_FILES['scripts/hpc/preflight_package49_authorization.py'] + '.',
                '4. Restore scripts/hpc/Submit-Mode1Batch.ps1 to baseline '
                + BASELINE_FILES['scripts/hpc/Submit-Mode1Batch.ps1'] + '.',
                '5. Delete scripts/hpc/rc03v4_stage1_trust_root.py (new file; absent before).',
                '6. Re-hash the three restored files and confirm exact equality with the '
                'baseline SHA-256 values; record a rollback receipt. Never delete or rewrite '
                'accounting state.',
            ],
            'byte_exact_verification': ('isolated-filesystem deployment+rollback test I11 in '
                                        'evidence/isolated_deployment_rollback_receipt.json'),
        },
        'deployment_receipt_template': {
            'record': 'RC03_V4_STAGE1_INTEGRATED_DEPLOYMENT_RECEIPT',
            'required_fields': [
                'deployment_id', 'deployed_at_utc', 'deployed_by',
                'independent_review_correlation_id', 'diff_sha256',
                'files[{target_path,status,baseline_sha256,replacement_sha256,deployed_sha256,bytes}]',
                'post_deployment_rehash_verified', 'production_ledgers_untouched',
                'rollback_available'],
        },
    })

    write_json(CAND / 'DEPLOYMENT_RECEIPT_TEMPLATE.json', {
        'record': 'RC03_V4_STAGE1_INTEGRATED_DEPLOYMENT_RECEIPT',
        'operation_id': B.PREPARED_BY,
        'deployment_id': '',
        'deployed_at_utc': '',
        'deployed_by': '',
        'independent_review_correlation_id': '',
        'diff_sha256': sha_file(dep_diff_path),
        'files': [
            {'target_path': m['target_path'], 'status': m['status'],
             'baseline_sha256': m['baseline_sha256'],
             'replacement_sha256': m['candidate_sha256'],
             'deployed_sha256': '', 'bytes': m['candidate_bytes']}
            for m in managed],
        'post_deployment_rehash_verified': False,
        'production_ledgers_untouched': True,
        'rollback_available': True,
        'notes': '',
    })

    return {
        'manifest_sha256': manifest_sha,
        'pbs_sha256': pbs_sha,
        'deployment_diff_sha256': sha_file(dep_diff_path),
        'correction_diff_sha256': sha_file(corr_path),
        'candidate_hashes': {m['target_path']: m['candidate_sha256'] for m in managed},
    }


if __name__ == '__main__':
    print(json.dumps(build(), indent=2, sort_keys=True))
