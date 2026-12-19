#!/usr/bin/env python3
"""Build 168h longq resubmission packages for the three R3 normal benchmarks.

Decks, UEL, obstacle, notifications and execution guard stay byte-identical to
benchmark_36h/case{4,3,2}. Only job identity, run directory, contract id,
SOLVE walltime (168h, 604500s watchdog, entryq -> longq) and manifest purpose
change. The 36h jobs are watchdog-limited, not scientifically complete.
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217'

CASES = {
    'case4': {
        'upper': 'CASE4_36H', 'lower': 'case4_36h',
        'new_upper': 'CASE4_LONGQ', 'new_lower': 'case4_longq',
        'deck': 'PK_NORMAL_R3_CASE4.inp', 'source_pbs': '1430043',
        'label': 'case4',
    },
    'case3': {
        'upper': 'CASE3_36H', 'lower': 'case3_36h',
        'new_upper': 'CASE3_LONGQ', 'new_lower': 'case3_longq',
        'deck': 'PK_NORMAL_R3_CASE3.inp', 'source_pbs': '1430156',
        'label': 'case3',
    },
    'case2': {
        'upper': 'CASE2R2_36H', 'lower': 'case2r2_36h',
        'new_upper': 'CASE2R2_LONGQ', 'new_lower': 'case2r2_longq',
        'deck': 'PK_NORMAL_R3_CASE2.inp', 'source_pbs': '1430228',
        'label': 'case2',
    },
}
UEL = 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
UNCHANGED = (UEL, 'job_notifications.sh', 'n2_execution_guard.py',
             'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def sub(text, cfg):
    text = text.replace('benchmark_36h', 'benchmark_longq')
    text = text.replace(cfg['upper'], cfg['new_upper'])
    text = text.replace(cfg['lower'], cfg['new_lower'])
    return text


def main():
    out_all = {}
    for case, cfg in CASES.items():
        src = BASE / 'benchmark_36h' / case
        dst = BASE / 'benchmark_longq' / case
        if dst.exists():
            raise RuntimeError('Refusing to overwrite ' + str(dst))
        dst.mkdir(parents=True)
        prior_dc = None
        stages = {}
        for kind in ('dc', 'solve'):
            sdir, ddir = src / kind, dst / kind
            ddir.mkdir()
            for fn in (cfg['deck'],) + UNCHANGED:
                shutil.copyfile(sdir / fn, ddir / fn)

            auth_path = ddir / 'cb_attempt_auth_v1.txt'
            auth_path.write_bytes(sub((sdir / 'cb_attempt_auth_v1.txt').read_text(encoding='utf-8'), cfg).encode('utf-8'))
            (ddir / 'cb_attempt_auth_v1.sha256').write_bytes((sha(auth_path) + '\n').encode('utf-8'))

            mode_path = ddir / 'cb_exec_mode_v3.txt'
            mode = sub((sdir / 'cb_exec_mode_v3.txt').read_text(encoding='utf-8'), cfg)
            old_auth = sha(sdir / 'cb_attempt_auth_v1.txt').upper()
            new_auth = sha(auth_path).upper()
            if mode.count(old_auth) != 1:
                raise RuntimeError('auth_sha256 anchor missing in ' + str(sdir))
            mode = mode.replace(old_auth, new_auth)
            mode_path.write_bytes(mode.encode('utf-8'))
            (ddir / 'cb_exec_mode_v3.sha256').write_bytes((sha(mode_path) + '\n').encode('utf-8'))

            pbs_old = next(sdir.glob('submit_*.pbs'))
            pbs_name = sub(pbs_old.name, cfg)
            pbs = sub(pbs_old.read_text(encoding='utf-8'), cfg)
            if kind == 'solve':
                if pbs.count('#PBS -l walltime=36:00:00') != 1 or pbs.count('--wall-s 129300') != 1:
                    raise RuntimeError('solve walltime anchors missing in ' + str(sdir))
                pbs = pbs.replace('#PBS -l walltime=36:00:00', '#PBS -l walltime=168:00:00')
                pbs = pbs.replace('--wall-s 129300', '--wall-s 604500')
            else:
                if '#PBS -l walltime=01:00:00' not in pbs:
                    raise RuntimeError('dc walltime missing in ' + str(sdir))
            (ddir / pbs_name).write_bytes(pbs.encode('utf-8'))

            man_path_old = next(sdir.glob('*_MANIFEST.json'))
            man = json.loads(sub(man_path_old.read_text(encoding='utf-8'), cfg))
            job = man['jobs'][0]
            job['walltime_hours'] = 1 if kind == 'dc' else 168
            job['command'] = sub(job['command'], cfg)
            job['command_sha256'] = hashlib.sha256(job['command'].encode()).hexdigest()
            man['controller_entrypoint'] = (
                'powershell -NoProfile -ExecutionPolicy Bypass -File '
                '.\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath '
                + str((ddir / sub(man_path_old.name, cfg)).relative_to(ROOT)).replace('/', '\\'))
            if kind == 'dc':
                man['purpose'] = (
                    f'Stage-1 DATACHECK for the 168h longq resubmission of the 36h '
                    f'{"Case 4" if case == "case4" else ("Case 3" if case == "case3" else "Case 2")} '
                    f'benchmark {cfg["source_pbs"]}; R3 capacity-only formulation, '
                    'byte-identical deck/UEL/obstacle; completion unproven.')
            else:
                man['purpose'] = (
                    f'168h longq resubmission of the watchdog-limited 36h '
                    f'{"Case 4" if case == "case4" else ("Case 3" if case == "case3" else "Case 2")} '
                    f'benchmark {cfg["source_pbs"]} with byte-identical deck/UEL/obstacle; '
                    'R3 capacity-only formulation, cosine ramp and Riks; completion unproven.')
            job['purpose'] = man['purpose']
            files = [cfg['deck'], UEL, 'job_notifications.sh', 'n2_execution_guard.py', pbs_name,
                     'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt',
                     'cb_attempt_auth_v1.sha256', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
            man['files'] = {fn: sha(ddir / fn) for fn in files}
            man['contract_summary']['contract_files'] = {
                fn: man['files'][fn] for fn in files if fn.startswith('cb_')}
            if kind == 'solve':
                man['predecessor_dc_manifest_sha256'] = prior_dc
            new_man_path = ddir / sub(man_path_old.name, cfg)
            new_man_path.write_bytes((json.dumps(man, indent=2) + '\n').encode('utf-8'))
            if kind == 'dc':
                prior_dc = sha(new_man_path)
            # Byte-identity assertions
            for fn in (cfg['deck'], UEL, 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256',
                       'job_notifications.sh', 'n2_execution_guard.py'):
                assert sha(ddir / fn) == sha(sdir / fn), f'{case}/{kind}/{fn} differs'
            stages[kind] = {
                'manifest': str((ddir / new_man_path.name).relative_to(ROOT)).replace('\\', '/'),
                'sha256': sha(new_man_path), 'job': job['id'], 'run_dir': man['remote_run_dir'],
                'pbs': pbs_name, 'pbs_sha256': sha(ddir / pbs_name),
                'walltime_hours': job['walltime_hours'],
            }
        summary = {
            'case': cfg['label'] + '_longq', 'status': 'CANDIDATE_ONLY',
            'source_package': str(src.relative_to(ROOT)).replace('\\', '/'),
            'source_solve_pbs': cfg['source_pbs'],
            'deck_sha256': sha(dst / 'solve' / cfg['deck']),
            'uel_sha256': sha(dst / 'solve' / UEL),
            'disclosure': 'Byte-identical deck/UEL/obstacle/notifications/guard to the 36h job; only identity, run dir, contract and 168h walltime/watchdog changed.',
            'stages': stages,
        }
        (dst / 'PACKAGE_SUMMARY.json').write_bytes((json.dumps(summary, indent=2) + '\n').encode('utf-8'))
        out_all[case] = stages
    print(json.dumps(out_all, indent=2))


if __name__ == '__main__':
    main()
