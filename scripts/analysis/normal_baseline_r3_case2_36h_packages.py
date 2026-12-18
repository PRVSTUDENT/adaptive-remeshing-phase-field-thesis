#!/usr/bin/env python3
"""Build the Case 2 36-hour benchmark package from the reviewed correction package.

The deck, UEL, obstacle and helper scripts stay byte-identical. Only the job
identity, run directory, contract id and SOLVE walltime change, matching the
already approved Case 3/4 36-hour profiles.
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217'
SRC = BASE / 'benchmark_candidates_refined' / 'case2_correction'
DST = BASE / 'benchmark_36h' / 'case2'
DECK = 'PK_NORMAL_R3_CASE2.inp'
UEL = 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
OLD_DECK_SHA = '929C466D44F5D4E2BBD83D72E2995BF4A2E7047AE5BE1A51B180567FC38717B3'

SUBS = [
    ('mode1_normal_r3_case2r2_solve', 'mode1_normal_r3_case2r2_36h_solve'),
    ('mode1_normal_r3_case2r2_dc', 'mode1_normal_r3_case2r2_36h_dc'),
    ('NORMAL_BASELINE_R3_CASE2R2', 'NORMAL_BASELINE_R3_CASE2R2_36H'),
    ('normal_baseline_r3_case2r2', 'normal_baseline_r3_case2r2_36h'),
    ('PK_NORM_R3_CASE2R2_EQ', 'PK_NORM_R3_CASE2R2_36H_EQ'),
    ('pk_norm_r3_case2r2_eq', 'pk_norm_r3_case2r2_36h_eq'),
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
    assert sha(SRC / DECK) == OLD_DECK_SHA.lower() or sha(SRC / DECK).upper() == OLD_DECK_SHA
    audit = json.loads((SRC / 'CANDIDATE_AUDIT.json').read_text(encoding='utf-8'))
    assert audit['deck_sha256'].upper() == OLD_DECK_SHA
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
            pbs = pbs.replace('#PBS -l walltime=12:00:00', '#PBS -l walltime=36:00:00')
            pbs = pbs.replace('--wall-s 42900', '--wall-s 129300')
        else:
            assert '#PBS -l walltime=01:00:00' in pbs
        (new_dir / pbs_name).write_bytes(pbs.encode('utf-8'))

        old_man_path = next(old_dir.glob('*_MANIFEST.json'))
        man = json.loads(sub(old_man_path.read_text(encoding='utf-8')))
        job = man['jobs'][0]
        job['walltime_hours'] = 1 if kind == 'dc' else 36
        job['command'] = sub(job['command'])
        job['command_sha256'] = hashlib.sha256(job['command'].encode()).hexdigest()
        man['controller_entrypoint'] = (
            'powershell -NoProfile -ExecutionPolicy Bypass -File '
            '.\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath '
            + str((new_dir / sub(old_man_path.name)).relative_to(ROOT)).replace('/', '\\'))
        man['purpose'] = (f'Highly refined fixed mesh case2; R3 capacity-only formulation, '
                          f'cosine ramp and Riks; 36h resubmission of the wall-limited '
                          f'12h correction run 1429992 with the identical deck.')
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
    (DST / 'PACKAGE_SUMMARY.json').write_bytes(json.dumps(
        {'case': 'case2', 'status': 'CANDIDATE_ONLY', 'source_package': str(SRC.relative_to(ROOT)).replace('\\', '/'),
         'deck_sha256': OLD_DECK_SHA, 'stages': out}, indent=2).encode('utf-8') + b'\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
