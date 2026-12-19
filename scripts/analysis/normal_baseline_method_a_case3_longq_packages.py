#!/usr/bin/env python3
"""Build the Method A Case 3 longq (168h) resubmission package from the reviewed candidate.

The deck, UEL, obstacle and helper scripts stay byte-identical to
method_a_r3/case3/candidate (job 1430217, watchdog-killed at 11h55m on shortq).
Only job identity, run directory, contract id and SOLVE walltime (168h, 604500s
watchdog, entryq -> longq) change.
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3'
SRC = BASE / 'case3' / 'candidate'
DST = BASE / 'case3_longq'
DECK = 'PK_NORMAL_R3_METHODA3.inp'
UEL = 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
OLD_DECK_SHA = '09CF66658387B9F3EB10B99BF36FC3F0EDE476E2BF8B7187A9F017E53ECFA1A3'

SUBS = [
    ('mode1_normal_r3_methoda3_solve', 'mode1_normal_r3_methoda3_longq_solve'),
    ('mode1_normal_r3_methoda3_dc', 'mode1_normal_r3_methoda3_longq_dc'),
    ('NORMAL_BASELINE_R3_METHODA3', 'NORMAL_BASELINE_R3_METHODA3_LONGQ'),
    ('normal_baseline_r3_methoda3', 'normal_baseline_r3_methoda3_longq'),
    ('PK_NORM_R3_METHODA3_EQ', 'PK_NORM_R3_METHODA3_LONGQ_EQ'),
    ('pk_norm_r3_methoda3_eq', 'pk_norm_r3_methoda3_longq_eq'),
]


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def sub(text):
    for a, b in SUBS:
        text = text.replace(a, b)
    return text


def main():
    if DST.exists():
        raise RuntimeError('Refusing to overwrite ' + str(DST))
    assert sha(SRC / 'solve' / DECK).upper() == OLD_DECK_SHA
    DST.mkdir(parents=True)

    prior_dc = None
    out = {}
    for kind in ('dc', 'solve'):
        old_dir, new_dir = SRC / kind, DST / kind
        new_dir.mkdir()
        for fn in (DECK, UEL, 'job_notifications.sh', 'n2_execution_guard.py',
                   'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256'):
            shutil.copyfile(old_dir / fn, new_dir / fn)

        auth = sub((old_dir / 'cb_attempt_auth_v1.txt').read_text(encoding='utf-8'))
        (new_dir / 'cb_attempt_auth_v1.txt').write_bytes(auth.encode('utf-8'))
        (new_dir / 'cb_attempt_auth_v1.sha256').write_bytes(
            (sha(new_dir / 'cb_attempt_auth_v1.txt') + '\n').encode('utf-8'))

        mode = sub((old_dir / 'cb_exec_mode_v3.txt').read_text(encoding='utf-8'))
        mode = mode.replace(sha(old_dir / 'cb_attempt_auth_v1.txt').upper(),
                            sha(new_dir / 'cb_attempt_auth_v1.txt').upper())
        (new_dir / 'cb_exec_mode_v3.txt').write_bytes(mode.encode('utf-8'))
        (new_dir / 'cb_exec_mode_v3.sha256').write_bytes(
            (sha(new_dir / 'cb_exec_mode_v3.txt') + '\n').encode('utf-8'))

        pbs_old = next(old_dir.glob('submit_*.pbs'))
        pbs_name = sub(pbs_old.name)
        pbs = sub(pbs_old.read_text(encoding='utf-8'))
        if kind == 'solve':
            assert pbs.count('#PBS -l walltime=12:00:00') == 1
            assert pbs.count('--wall-s 42900') == 1
            pbs = pbs.replace('#PBS -l walltime=12:00:00', '#PBS -l walltime=168:00:00')
            pbs = pbs.replace('--wall-s 42900', '--wall-s 604500')
        else:
            assert '#PBS -l walltime=01:00:00' in pbs
        (new_dir / pbs_name).write_bytes(pbs.encode('utf-8'))

        old_man_path = next(old_dir.glob('*_MANIFEST.json'))
        man = json.loads(sub(old_man_path.read_text(encoding='utf-8')))
        job = man['jobs'][0]
        job['walltime_hours'] = 1 if kind == 'dc' else 168
        job['command'] = sub(job['command'])
        job['command_sha256'] = hashlib.sha256(job['command'].encode()).hexdigest()
        man['controller_entrypoint'] = (
            'powershell -NoProfile -ExecutionPolicy Bypass -File '
            '.\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath '
            + str((new_dir / sub(old_man_path.name)).relative_to(ROOT)).replace('/', '\\'))
        man['purpose'] = (
            'F1852 Case 3 unchanged adapted mesh, R3 UEL, R2 donor ramp plus fixed-mesh '
            'continuation; 168h longq resubmission of watchdog-killed 12h run 1430217 '
            'with byte-identical deck; geometry difference disclosed, severance unproven.')
        job['purpose'] = man['purpose']
        files = [DECK, UEL, 'job_notifications.sh', 'n2_execution_guard.py', pbs_name,
                 'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt',
                 'cb_attempt_auth_v1.sha256', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
        man['files'] = {fn: sha(new_dir / fn) for fn in files}
        man['contract_summary']['contract_files'] = {
            fn: man['files'][fn] for fn in files if fn.startswith('cb_')}
        if kind == 'solve':
            man['predecessor_dc_manifest_sha256'] = prior_dc
        new_man_path = new_dir / sub(old_man_path.name)
        new_man_path.write_bytes((json.dumps(man, indent=2) + '\n').encode('utf-8'))
        if kind == 'dc':
            prior_dc = sha(new_man_path)
        out[kind] = {'job': job['id'], 'run_dir': man['remote_run_dir'],
                     'manifest': new_man_path.name, 'manifest_sha256': sha(new_man_path),
                     'pbs': pbs_name, 'pbs_sha256': sha(new_dir / pbs_name),
                     'walltime_hours': job['walltime_hours']}

    for kind in ('dc', 'solve'):
        assert sha(DST / kind / DECK) == sha(SRC / kind / DECK)
        assert sha(DST / kind / UEL) == sha(SRC / kind / UEL)
        assert sha(DST / kind / 'cb_obstacle_v1.txt') == sha(SRC / kind / 'cb_obstacle_v1.txt')
    (DST / 'PACKAGE_SUMMARY.json').write_bytes(json.dumps(
        {'case': 'methoda3_longq', 'status': 'CANDIDATE_ONLY',
         'source_package': str(SRC.relative_to(ROOT)).replace('\\', '/'),
         'deck_sha256': OLD_DECK_SHA, 'stages': out}, indent=2).encode('utf-8') + b'\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
