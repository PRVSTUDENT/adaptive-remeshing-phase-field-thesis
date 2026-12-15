# -*- coding: utf-8 -*-
"""C07 pre-launch identity verification (Agent 1, C07CLOSE-B01/B03).

Fail-closed checks executed inside the PBS attempt directory BEFORE the
Abaqus launch. The script never launches Abaqus itself: main() returns 0
only after every identity has been verified, and the PBS shell launches
the watchdog only on exit 0 ("launch-guarded-after-verify").

Every check is a separate function so the offline sentinel test can
tamper exactly one identity at a time and observe that verification fails.
"""

import argparse
import json
import os
import sys

from c07_verify_lib import compute_sha256, compute_sha256_bytes, read_binding_secure

# The single Abaqus command line (kept here only so the real PBS can reuse it;
# it is printed, never executed, by this module).
ABAQUS_COMMAND = ['abaqus', 'job=C3_PROSP_C07_DC', 'input=PK_METHOD_C_CASE3_CYCLE7.inp',
                  'user=f42_mixed_uel.for', 'cpus=1', 'memory=16 gb', 'datacheck', 'interactive']

BINDING_NAME = 'M1_MC_C3_DC_BINDING.json'


def _fail(reasons, msg):
    reasons.append(msg)


def check_binding_identity(binding, cyc, job_name, inp_sha, uel_sha, manifest_sha, reasons):
    """The reservation MUST be the engine-issued one carried in the binding.

    The binding is written by Submit-Mode1Batch.ps1 / mode1_execution_gate
    reserve() as RES-M1C3-N2-<manifest key[:12]>-<job id>; nothing here is
    hardcoded. The manifest pin is the R2 manifest's own sha256, which the
    binding deploy hashes from the very file it reads.
    """
    res = str(binding.get('reservation_id') or '')
    expected_pattern = 'RES-M1C3-N2-%s-%s' % (manifest_sha[:12].upper(), job_name)
    if not res:
        _fail(reasons, 'binding carries no reservation_id')
    if res.upper() != expected_pattern:
        _fail(reasons, 'reservation_id %r is not engine-issued pattern %r' % (res, expected_pattern))
    for field, expected in (('job_id', job_name), ('dc_job', job_name),
                            ('inp_sha256', inp_sha), ('uel_sha256', uel_sha),
                            ('manifest_sha256', manifest_sha)):
        actual = str(binding.get(field) or '').upper() if field != 'dc_job' else str(binding.get(field) or '')
        want = expected.upper() if field != 'dc_job' else expected
        if actual != want:
            _fail(reasons, 'binding %s mismatch (%r != %r)' % (field, actual, want))
    job = [j for j in cyc.get('jobs', []) if j.get('id') == job_name]
    if len(job) != 1:
        _fail(reasons, 'manifest does not contain exactly one job %r' % job_name)
        job = job or [{}]
    job = job[0]
    if job.get('reservation_source') != BINDING_NAME:
        _fail(reasons, 'manifest does not declare binding as reservation source')
    text = json.dumps(cyc)
    if 'RES-C3PROSP' in text or 'RES-M1C3' in text:
        _fail(reasons, 'manifest still hardcodes a reservation identity (must be binding-only)')
    return res


def check_manifest_self_hash(manifest_path, manifest, reasons):
    declared = str(manifest.get('manifest_self_sha256') or '').upper()
    if not declared:
        _fail(reasons, 'manifest declares no manifest_self_sha256')
        return ''
    clone = dict(manifest)
    clone['manifest_self_sha256'] = ''
    canonical = json.dumps(clone, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    actual = compute_sha256_bytes(canonical.encode('utf-8'))
    if actual != declared:
        _fail(reasons, 'manifest_self_sha256 mismatch (%s != %s)' % (actual, declared))
    return actual


def check_manifest_pins(manifest, attempt_dir, inp_name, uel_name, reasons):
    pins = manifest.get('files') or {}
    checked = {}
    for name in (inp_name, uel_name, 'n2_execution_guard.py', 'job_notifications.sh', 'c07_verify_lib.py',
                 'c07_prelaunch_verify.py'):
        path = os.path.join(attempt_dir, name)
        if name not in pins:
            _fail(reasons, 'manifest has no pin for %s' % name)
            continue
        if not os.path.isfile(path):
            _fail(reasons, 'missing attempt file %s' % path)
            continue
        actual = compute_sha256(path)
        checked[name] = actual
        if actual != str(pins[name]).upper():
            _fail(reasons, 'attempt %s hash %s != manifest pin %s' % (name, actual, pins[name]))
    return checked


def check_notifications(attempt_dir, manifest, reasons):
    path = os.path.join(attempt_dir, 'job_notifications.sh')
    if not os.path.isfile(path):
        _fail(reasons, 'notification helper missing in attempt')
        return
    pin = str((manifest.get('files') or {}).get('job_notifications.sh') or '').upper()
    if compute_sha256(path) != pin:
        _fail(reasons, 'notification helper hash mismatch')
    text = open(path, 'r', encoding='utf-8', errors='replace').read()
    if 'notification_install_terminal_trap' not in text or 'notify_start' not in text:
        _fail(reasons, 'notification helper lacks required trap/start functions')


def check_guard(attempt_dir, manifest, reasons):
    path = os.path.join(attempt_dir, 'n2_execution_guard.py')
    if not os.path.isfile(path):
        _fail(reasons, 'execution guard missing in attempt')
        return
    pin = str((manifest.get('files') or {}).get('n2_execution_guard.py') or '').upper()
    if compute_sha256(path) != pin:
        _fail(reasons, 'execution guard hash mismatch')
    text = open(path, 'r', encoding='utf-8', errors='replace').read()
    for token in ('def monitor_hpc_command_with_unique_increment_watchdog', 'def verify_executed_attempt_copies',
                  'def verify_hpc_datacheck_strict'):
        if token not in text:
            _fail(reasons, 'execution guard missing %s' % token)


def run_verification(attempt_dir, manifest_path, inp_name, uel_name):
    reasons = []
    manifest = json.load(open(manifest_path, 'r', encoding='utf-8'))
    cyc = manifest
    self_sha = check_manifest_self_hash(manifest_path, manifest, reasons)
    binding_path = os.path.join(attempt_dir, BINDING_NAME)
    try:
        binding, binding_sha = read_binding_secure(binding_path)
    except (OSError, ValueError) as exc:
        return {'ok': False, 'reservation_id': None, 'reasons': reasons + ['binding unreadable: %s' % exc]}
    inp_path = os.path.join(attempt_dir, inp_name)
    uel_path = os.path.join(attempt_dir, uel_name)
    inp_sha = compute_sha256(inp_path) if os.path.isfile(inp_path) else ''
    uel_sha = compute_sha256(uel_path) if os.path.isfile(uel_path) else ''
    if not inp_sha:
        _fail(reasons, 'attempt input missing')
    if not uel_sha:
        _fail(reasons, 'attempt UEL missing')
    res = check_binding_identity(binding, cyc, 'C3_PROSP_C07_DC', inp_sha, uel_sha, self_sha, reasons)
    pins = check_manifest_pins(manifest, attempt_dir, inp_name, uel_name, reasons)
    check_notifications(attempt_dir, manifest, reasons)
    check_guard(attempt_dir, manifest, reasons)
    return {'ok': len(reasons) == 0, 'reservation_id': res, 'binding_sha256': binding_sha,
            'manifest_self_sha256': self_sha, 'attempt_pins': pins, 'reasons': reasons}


def main(argv=None):
    ap = argparse.ArgumentParser(description='C07 pre-launch identity verification (no launch)')
    ap.add_argument('--attempt-dir', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--inp', required=True)
    ap.add_argument('--uel', required=True)
    ap.add_argument('--identity-out', default=None)
    args = ap.parse_args(argv)
    result = run_verification(args.attempt_dir, args.manifest, args.inp, args.uel)
    result['abaqus_command_that_would_run'] = ABAQUS_COMMAND
    text = json.dumps(result, indent=2, sort_keys=True)
    if args.identity_out:
        with open(args.identity_out, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(text + '\n')
    print(text)
    if not result['ok']:
        return 89
    print('C07_IDENTITY_VERIFIED reservation=%s' % result['reservation_id'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
