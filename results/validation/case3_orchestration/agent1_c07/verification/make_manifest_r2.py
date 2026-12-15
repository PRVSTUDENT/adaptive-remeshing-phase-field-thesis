# -*- coding: utf-8 -*-
"""Generate C3_PROSP_C07_AUTHORIZATION_R2.json (C07CLOSE-B02).

Deterministic, idempotent: running twice produces byte-identical output.
The manifest carries no self-referential binding pin, so a single pass is
sufficient (the binding pins the manifest self-hash, never the reverse).

manifest_self_sha256 = SHA256 of the canonical JSON of this object with the
manifest_self_sha256 field set to "" (sort_keys, compact separators, ASCII),
so any edit to any other field invalidates the declaration.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..', '..', 'models',
                                         'pandey_kumar_mode1',
                                         '325_c22_restart_investigation', 'prospective_prep'))

DECK = 'PK_METHOD_C_CASE3_CYCLE7.inp'
UEL = 'f42_mixed_uel.for'
PBS = 'submit_C3_PROSP_C07_DC.pbs'
GUARD = 'n2_execution_guard.py'
NOTIF = 'job_notifications.sh'
LIB = 'c07_verify_lib.py'
PRELAUNCH = 'c07_prelaunch_verify.py'
BINDING = 'M1_MC_C3_DC_BINDING.json'
OUT_NAME = 'C3_PROSP_C07_AUTHORIZATION_R2.json'
RUN_DIR = '/scratchtemp/pr21vyci/runs/mode1_325_prosp'
JOB = 'C3_PROSP_C07_DC'
CORRELATION = 'HND-C22R-C07CLOSE-20261215-001'
SUPERSEDES_AUTHORIZATION = '4BDD9518B5AD6446695FE8A9F4A3A342A92D5EBECE651342788EF59D274F64A9'
SUPERSEDES_REVIEWED = 'C0AAB3F73293472AF58837F0DB59BC65A2D5473F2899C3C2858B064488731D0D'


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b''):
            h.update(blk)
    return h.hexdigest().upper()


def sha256_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest().upper()


def build():
    model_dir = os.environ.get('C07_MODEL_DIR', MODEL_DIR)
    verify_dir = os.environ.get('C07_VERIFY_DIR', HERE)
    paths = {
        DECK: os.path.join(model_dir, DECK),
        UEL: os.path.join(model_dir, UEL),
        PBS: os.path.join(model_dir, PBS),
        GUARD: os.path.join(model_dir, GUARD),
        NOTIF: os.path.join(model_dir, NOTIF),
        LIB: os.path.join(verify_dir, LIB),
        PRELAUNCH: os.path.join(verify_dir, PRELAUNCH),
    }
    # mode1_execution_gate.validate_manifest requires lowercase-hex file pins;
    # n2_execution_guard/binding comparisons are case-insensitive (both .upper()).
    files = {name: sha256_file(p).lower() for name, p in paths.items()}
    command = ('powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 '
               '-RemoteCommand "qsub -q entry_imfdfkmq %s/%s"' % (RUN_DIR, PBS))
    manifest = {
        'batch_name': 'M1_C3_PROSP_C07_DC_BATCH_R2',
        'campaign_id': 'CASE3_PROSPECTIVE_VALIDATION',
        'adapter': 'mode1-qualified-batch-v2',
        'execution_entrypoint': 'scripts/hpc/Invoke-Mode1Execution.ps1',
        'scientific_scope': 'MODE1',
        'technical_stage': 'CASE3_METHOD_C_N2',
        'execution_boundary_classification': 'BOUNDED_PROSPECTIVE_C07_DATACHECK_ONLY',
        'automatic_retry': False,
        'max_submissions': 1,
        'remote_run_dir': RUN_DIR,
        'files': files,
        'jobs': [
            {
                'id': JOB,
                'job_kind': 'DATACHECK_BOOTSTRAP',
                'purpose': ('Prospective C07 datacheck ONLY on fresh-receiver deck (1 CPU, 16 GB, 1 h). '
                            'Detector DISABLED. Solve NOT authorized.'),
                'input': DECK,
                'user_subroutine': UEL,
                'pbs': PBS,
                'datacheck': 'C3_PROSP_C07_DC.dat',
                'cpus': 1,
                'memory_gb': 16,
                'walltime_hours': 1,
                'queue': 'entry_imfdfkmq',
                'execution': 'single-rank serial',
                'max_submissions': 1,
                'depends_on': [],
                'command': command,
                'command_sha256': sha256_text(' '.join(command.split())).lower(),
                'reservation_source': BINDING,
                'reservation_consumption': ('PBS reads %s at runtime, verifies job/manifest/deck/UEL identities '
                                            'and passes the genuine engine-issued reservation to the watchdog. '
                                            'No reservation is hardcoded in PBS or manifest.' % BINDING),
                'executed_copy_verification': ('private attempt staging under attempts/<id>/stage + pre-launch '
                                               'c07_prelaunch_verify.py: executed deck/UEL/guard/notifications/'
                                               'manifest/binding identities verified before Abaqus (exit 89).'),
            }
        ],
        'hypothesis': 'Fresh-receiver C07 deck (68489522) passes HPC datacheck.',
        'acceptance': 'ANALYSIS DATACHECK COMPLETE 0 errors, or documented blocker.',
        'submission_authorized': False,
        'datacheck_authorized': False,
        'solve_authorized': False,
        'activation': ('R2 superseding manifest under conditional Decision A %s. Flags stay false until the '
                       'authenticated controller accepts this exact manifest hash; Agent 1 does not submit.'
                       % CORRELATION),
        'review_correlation_id': CORRELATION,
        'decision_record': 'HND-C22R-C07CLOSE-20261215-001 (iter39 conditional GRANT, operation C3_PROSP_C07_FRESH_DATACHECK_V1)',
        'supersedes_manifest_sha256': SUPERSEDES_AUTHORIZATION,
        'supersedes_reviewed_manifest_sha256': SUPERSEDES_REVIEWED,
        'preserved_artifact_untouched': ('C3_PROSP_C07_AUTHORIZATION.json remains byte-identical to '
                                         '%s (superseded, not edited in place)' % SUPERSEDES_AUTHORIZATION),
        'authorized_envelope': {'maximum_pbs_submissions': 1, 'maximum_datachecks': 1,
                                'maximum_forward_solves': 0, 'cpus': 1, 'memory_gb_max': 16,
                                'walltime_seconds_max': 3600, 'automatic_retries': 0,
                                'detector_activations': 0},
        'manifest_self_hash_policy': ('manifest_self_sha256 = SHA256(canonical JSON with manifest_self_sha256 '
                                      'set to ""; sort_keys, separators (",",":"), ensure_ascii=True).'),
        'manifest_self_sha256': '',
    }
    manifest['manifest_self_sha256'] = sha256_text(
        json.dumps(manifest, sort_keys=True, separators=(',', ':'), ensure_ascii=True))
    return manifest


def main():
    manifest = build()
    out = os.environ.get('C07_OUT_DIR', HERE)
    path = os.path.join(out, OUT_NAME)
    text = json.dumps(manifest, indent=2, sort_keys=False) + '\n'
    existing = None
    if os.path.isfile(path):
        existing = open(path, 'rb').read()
    data = text.encode('utf-8')
    if existing == data:
        print(json.dumps({'written': False, 'unchanged': True, 'path': path,
                          'file_sha256': sha256_file(path),
                          'manifest_self_sha256': manifest['manifest_self_sha256']}, indent=2))
        return 0
    with open(path, 'wb') as fh:
        fh.write(data)
    print(json.dumps({'written': True, 'path': path, 'file_sha256': sha256_file(path),
                      'manifest_self_sha256': manifest['manifest_self_sha256']}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
