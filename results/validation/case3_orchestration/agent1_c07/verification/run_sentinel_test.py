# -*- coding: utf-8 -*-
"""C07 sentinel test (offline): genuine binding -> 1 launch, any tampering -> 0.

Uses the REAL verification functions from c07_prelaunch_verify.py and the REAL
n2_execution_guard.run-watchdog CLI (with an inert sentinel instead of abaqus)
against the REAL staged bytes (deck/UEL/guard/notifications/verification code).
Everything happens in throwaway temp directories: the repository artifacts are
only ever read (hashes recorded before/after and compared).

The launch counter is incremented by the sentinel itself, so it measures what
would actually have been launched, not what the test assumes.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import hashlib

MODEL = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', '..',
                                     'models', 'pandey_kumar_mode1', '325_c22_restart_investigation',
                                     'prospective_prep'))
VERIFY = os.path.dirname(os.path.abspath(__file__))
MANIFEST = os.path.join(MODEL, 'C3_PROSP_C07_AUTHORIZATION_R2.json')
BINDING = os.path.join(MODEL, 'M1_MC_C3_DC_BINDING.json')
DECK = 'PK_METHOD_C_CASE3_CYCLE7.inp'
UEL = 'f42_mixed_uel.for'
STAGED = [DECK, UEL, 'n2_execution_guard.py', 'job_notifications.sh', 'c07_verify_lib.py', 'c07_prelaunch_verify.py']
PROTECTED = [DECK, UEL, UEL, 'job_notifications.sh', 'n2_execution_guard.py', 'submit_C3_PROSP_C07_DC.pbs',
             'C3_PROSP_C07_AUTHORIZATION.json', 'C3_PROSP_C07_AUTHORIZATION_R2.json', 'M1_MC_C3_DC_BINDING.json']

SENTINEL = '''# Inert sentinel standing in for abaqus: counts launches, does nothing else.
import os, sys
with open(os.environ["SENTINEL_LOG"], "a", encoding="utf-8") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(0)
'''


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b''):
            h.update(blk)
    return h.hexdigest().upper()


def protected_hashes():
    return {name: sha256(os.path.join(MODEL, name)) for name in sorted(set(PROTECTED))}


def stage(tmp):
    stage_dir = os.path.join(tmp, 'stage')
    os.makedirs(stage_dir)
    for name in STAGED:
        shutil.copy2(os.path.join(MODEL, name), os.path.join(stage_dir, name))
    shutil.copy2(BINDING, os.path.join(stage_dir, 'M1_MC_C3_DC_BINDING.json'))
    shutil.copy2(MANIFEST, os.path.join(tmp, 'C3_PROSP_C07_AUTHORIZATION_R2.json'))
    return stage_dir


def run_case(tmp, name, mutate=None):
    """mutate(stage_dir, manifest_path) tampers one identity. Returns launch count."""
    case = os.path.join(tmp, name)
    os.makedirs(case)
    stage_dir = stage(case)
    manifest_path = os.path.join(case, 'C3_PROSP_C07_AUTHORIZATION_R2.json')
    sentinel = os.path.join(case, 'sentinel_abaqus.py')
    sentinel_log = os.path.join(case, 'launches.log')
    with open(sentinel, 'w', newline='\n') as fh:
        fh.write(SENTINEL)
    open(sentinel_log, 'w').close()
    if mutate:
        mutate(stage_dir, manifest_path)

    sys.path.insert(0, stage_dir)
    for mod in ('c07_verify_lib', 'c07_prelaunch_verify'):
        sys.modules.pop(mod, None)
    from c07_prelaunch_verify import run_verification  # noqa: E402
    result = run_verification(stage_dir, manifest_path, DECK, UEL)
    res_id = result.get('reservation_id') or ''

    if result['ok']:
        env = dict(os.environ, SENTINEL_LOG=sentinel_log, PATH=case + os.pathsep + os.environ['PATH'])
        guard = subprocess.run(
            [sys.executable, os.path.join(stage_dir, 'n2_execution_guard.py'), 'run-watchdog',
             '--work-dir', stage_dir, '--stdout-log', os.path.join(case, 'stdout.log'),
             '--sta-path', os.path.join(case, 'job.sta'), '--inactivity-s', '60', '--wall-s', '120',
             '--exec-record', os.path.join(case, 'exec_record.json'), '--attempt-id', name,
             '--reservation-id', res_id,
             '--', sys.executable, sentinel, 'job=C3_PROSP_C07_DC', 'datacheck', 'interactive'],
            cwd=stage_dir, env=env, timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        guard_rc = guard.returncode
    else:
        guard_rc = None
    launches = len([ln for ln in open(sentinel_log, encoding='utf-8').read().splitlines() if ln.strip()])
    sys.path.remove(stage_dir)
    return {'case': name, 'verify_ok': result['ok'], 'reservation_consumed': res_id,
            'launches': launches, 'guard_rc': guard_rc, 'verify_reasons': result['reasons']}


# ---- mutations (each tampers exactly one identity) ----
def mutate_binding(binding_edit):
    def _m(stage_dir, manifest_path):
        p = os.path.join(stage_dir, 'M1_MC_C3_DC_BINDING.json')
        obj = json.load(open(p))
        binding_edit(obj)
        with open(p, 'w', newline='\n') as fh:
            json.dump(obj, fh)
    return _m


def mutate_manifest(edit):
    def _m(stage_dir, manifest_path):
        obj = json.load(open(manifest_path))
        edit(obj)
        with open(manifest_path, 'w', newline='\n') as fh:
            json.dump(obj, fh, indent=2)
    return _m


def mutate_bytes(name, append=b'#tamper\n'):
    def _m(stage_dir, manifest_path):
        with open(os.path.join(stage_dir, name), 'ab') as fh:
            fh.write(append)
    return _m


def main():
    before = protected_hashes()
    results = []
    with tempfile.TemporaryDirectory(prefix='c07_sentinel_') as tmp:
        results.append(run_case(tmp, '00_genuine'))
        results.append(run_case(tmp, '01_tampered_reservation',
                                mutate_binding(lambda b: b.__setitem__('reservation_id', 'RES-C3PROSP-C07-DC-325'))))
        results.append(run_case(tmp, '02_tampered_binding_manifest',
                                mutate_binding(lambda b: b.__setitem__('manifest_sha256', '0' * 64))))
        results.append(run_case(tmp, '03_tampered_binding_job',
                                mutate_binding(lambda b: b.__setitem__('job_id', 'C3_PROSP_C06_DC'))))
        results.append(run_case(tmp, '04_tampered_binding_inp',
                                mutate_binding(lambda b: b.__setitem__('inp_sha256', '0' * 64))))
        results.append(run_case(tmp, '05_tampered_binding_uel',
                                mutate_binding(lambda b: b.__setitem__('uel_sha256', '0' * 64))))
        results.append(run_case(tmp, '06_tampered_manifest_field',
                                mutate_manifest(lambda m: m.__setitem__('acceptance', 'anything'))))
        results.append(run_case(tmp, '07_tampered_deck', mutate_bytes(DECK)))
        results.append(run_case(tmp, '08_tampered_uel', mutate_bytes(UEL)))
        results.append(run_case(tmp, '09_tampered_guard', mutate_bytes('n2_execution_guard.py')))
        results.append(run_case(tmp, '10_tampered_notifications', mutate_bytes('job_notifications.sh')))
        results.append(run_case(tmp, '11_missing_binding',
                                lambda sd, mp: os.remove(os.path.join(sd, 'M1_MC_C3_DC_BINDING.json'))))
    after = protected_hashes()
    summary = {
        'genuine_launches': [r['launches'] for r in results if r['case'] == '00_genuine'],
        'tampered_launches_max': max(r['launches'] for r in results if r['case'] != '00_genuine'),
        'tampered_cases': len(results) - 1,
        'protected_hashes_unchanged': before == after,
        'protected_hashes': after,
        'results': results,
    }
    out = os.path.join(VERIFY, '..', 'SENTINEL_TEST_RESULTS.json')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(summary, fh, indent=2)
        fh.write('\n')
    print(json.dumps({'genuine_launches': summary['genuine_launches'],
                      'tampered_launches_max': summary['tampered_launches_max'],
                      'tampered_cases': summary['tampered_cases'],
                      'protected_hashes_unchanged': summary['protected_hashes_unchanged']}, indent=2))
    ok = summary['genuine_launches'] == [1] and summary['tampered_launches_max'] == 0 and summary['protected_hashes_unchanged']
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
