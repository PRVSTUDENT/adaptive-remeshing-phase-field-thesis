#!/usr/bin/env python
"""Build the machine-readable artifact manifest with complete SHA-256 identities."""
import hashlib
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[5]
QDIR = pathlib.Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def main():
    files = []
    for p in sorted(QDIR.rglob('*')):
        if not p.is_file():
            continue
        if '__pycache__' in p.parts:
            continue
        rel = str(p.relative_to(QDIR)).replace('\\', '/')
        if rel == 'ARTIFACT_MANIFEST.json':
            continue
        files.append({
            'path': str(p.relative_to(REPO)).replace('\\', '/'),
            'package_relative_path': rel,
            'bytes': p.stat().st_size,
            'sha256': sha(p),
        })
    external = {}
    for rel in (
        'scripts/hpc/mode1_execution_gate.py',
        'scripts/hpc/preflight_package49_authorization.py',
        'scripts/hpc/Submit-Mode1Batch.ps1',
        'scripts/hpc/Invoke-Mode1Execution.ps1',
        'scripts/hpc/Invoke-Mode1Engine.ps1',
        'scripts/hpc/case3_standalone_solve_binding.py',
        '.agents/qsub-safety-gate.ps1',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03_v4/f42_mixed_uel_restart_aware_rc03_v4.for',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/hold_only_deck/PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp',
        'models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE7.inp',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_QUAL_V1_STAGE_MANIFESTS_V4_ALT_A1/STAGE1_HOLD_DATACHECK_MANIFEST.json',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS/A6_V4_READINESS_CONTROLLER_TRUST_ROOT_CONTRACT_V1.json',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS/A6_V4_READINESS_NEGATIVE_TEST_MATRIX_V1.json',
        'models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_V4_READINESS/a6_v4_trust_root_validator.py',
        'project_coordination/bridge_thesis_review/HND-C22R-ORCH55-20261215-001.validated-inner.json',
        'project_coordination/MODE1_EXECUTION_LEDGER.json',
        'project_coordination/MODE1_BATCH_SUBMISSIONS.json',
        'project_coordination/HPC_JOB_LEDGER.csv',
    ):
        p = REPO / rel
        external[rel] = {'exists': p.is_file(),
                         'sha256': sha(p) if p.is_file() else None,
                         'bytes': p.stat().st_size if p.is_file() else None}
    doc = {
        'record': 'RC03_V4_STAGE1_CONTROLLER_V2_ARTIFACT_MANIFEST',
        'operation_id': 'A6_RC03_V4_STAGE1_EXACT_BINDING_AND_CONTROLLER_INTEGRATION_CLOSURE_V2',
        'review_authorization': 'HND-C22R-ORCH55-20261215-001',
        'agent': 'AGENT 3 (existing controller owner)',
        'packages_root': str(QDIR.relative_to(REPO)).replace('\\', '/'),
        'self_excluded': 'ARTIFACT_MANIFEST.json cannot contain its own SHA-256; all other package files are listed with complete SHA-256 and byte counts.',
        'file_count': len(files),
        'files': files,
        'read_only_input_identities': external,
        'note_on_corrected_manifest': (
            'Agent 6 corrected versioned stage-1 manifest was not available at qualification time; '
            'no corrected-manifest hash is fabricated. The original historical stage-1 manifest is '
            'listed in read_only_input_identities for lineage only. The controller binds to the live '
            'manifest file digest at prepare/reserve time.'),
    }
    (QDIR / 'ARTIFACT_MANIFEST.json').write_text(
        json.dumps(doc, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print(json.dumps({'file_count': len(files),
                      'manifest_sha256': sha(QDIR / 'ARTIFACT_MANIFEST.json')}, indent=2))


if __name__ == '__main__':
    main()
