#!/usr/bin/env python3
"""Prepare unqualified benchmark DC/SOLVE candidates from the audited R3 regression template."""
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217'
REF = BASE / 'regression_c2_c01'
OLD_JOB = 'PK_C2_R3_C01_REG_EQ'
OLD_CAMP = 'NORMAL_BASELINE_R3_C2_C01_REGRESSION'
OLD_DECK = 'PK_C2_C01_R125_NOLS_U0055.inp'
OLD_MESH = '14C60A224F9A1E81DA958B9DCB58A53807DEFC2266C2B92762FC8F40D126744E'
OLD_DECK_SHA = '083BE44EDF287C050E3FE05B3E447E66CE911C36EB8DDDEB5E945B0868A79121'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def write(path, text):
    path.write_bytes(text.encode('utf-8'))


def main():
    for case in sys.argv[1:] or ('case2', 'case4', 'case3'):
        candidate = BASE / 'benchmark_candidates_refined' / 'case2_correction'
        audit = json.loads((candidate / 'CANDIDATE_AUDIT.json').read_text(encoding='utf-8'))
        assert audit['status'] == 'OFFLINE_CANDIDATE_NOT_QUALIFIED'
        deck = f'PK_NORMAL_R3_{case.upper()}.inp'
        assert sha(candidate / deck) == audit['deck_sha256']
        lines = (candidate / 'cb_obstacle_v1.txt').read_text(encoding='ascii').splitlines()[:8]
        obs = dict(line.split('=', 1) for line in lines[1:7])
        job_base = f'PK_NORM_R3_{case.upper()}R2_EQ'
        camp = f'NORMAL_BASELINE_R3_{case.upper()}R2'
        prior_dc = None
        output = {}
        for kind in ('dc', 'solve'):
            target = candidate / kind
            if target.exists():
                raise RuntimeError(f'Refusing to overwrite {target}')
            target.mkdir()
            old = REF / kind
            old_paths = list(old.glob('*_MANIFEST.json'))
            assert len(old_paths) == 1
            man0 = json.loads(old_paths[0].read_text(encoding='utf-8'))
            suffix = '_DC' if kind == 'dc' else ''
            old_job, job = OLD_JOB + suffix, job_base + suffix
            old_run = man0['remote_run_dir']
            run = f'/scratchtemp/pr21vyci/runs/mode1_normal_r3_{case}r2_{kind}'
            repl = [(old_run, run), (OLD_CAMP, camp), (old_job.lower(), job.lower()),
                    (old_job, job), (OLD_JOB.lower(), job_base.lower()), (OLD_JOB, job_base),
                    (OLD_DECK, deck), (OLD_DECK_SHA, audit['deck_sha256'].upper()),
                    (OLD_MESH, audit['mesh_connectivity_sha256'])]

            def sub(text):
                for a, b in repl:
                    text = text.replace(a, b)
                return text

            for fn in ('f42_mixed_uel_committed_obstacle_exp_v5_r3.for', 'job_notifications.sh', 'n2_execution_guard.py'):
                shutil.copyfile(old / fn, target / fn)
            shutil.copyfile(candidate / deck, target / deck)
            shutil.copyfile(candidate / 'cb_obstacle_v1.txt', target / 'cb_obstacle_v1.txt')
            shutil.copyfile(candidate / 'cb_obstacle_v1.sha256', target / 'cb_obstacle_v1.sha256')
            auth = sub((old / 'cb_attempt_auth_v1.txt').read_text(encoding='utf-8'))
            write(target / 'cb_attempt_auth_v1.txt', auth)
            write(target / 'cb_attempt_auth_v1.sha256', sha(target / 'cb_attempt_auth_v1.txt') + '\n')
            mode = sub((old / 'cb_exec_mode_v3.txt').read_text(encoding='utf-8'))
            mode = mode.replace('nphys=2983\n', f'nphys={audit["nphys"]}\n')
            mode = mode.replace(sha(old / 'cb_attempt_auth_v1.txt').upper(), sha(target / 'cb_attempt_auth_v1.txt').upper())
            write(target / 'cb_exec_mode_v3.txt', mode)
            write(target / 'cb_exec_mode_v3.sha256', sha(target / 'cb_exec_mode_v3.txt') + '\n')
            pbs_name = f'submit_{job}.pbs'
            pbs = sub((old / f'submit_{old_job}.pbs').read_text(encoding='utf-8'))
            if kind == 'solve':
                assert '#PBS -l walltime=02:00:00' in pbs and '--wall-s 6900' in pbs
                pbs = pbs.replace('#PBS -l walltime=02:00:00', '#PBS -l walltime=12:00:00').replace('--wall-s 6900', '--wall-s 42900')
            write(target / pbs_name, pbs)
            man = json.loads(sub(json.dumps(man0)))
            man['g0_qualification_contract'] = f'NORMAL_BASELINE_R3_{case.upper()}R2_{kind.upper()}_V1'
            man['stage_kind'] = 'NORMAL_BASELINE_DATACHECK' if kind == 'dc' else 'NORMAL_BASELINE_SOLVE'
            man['nphys'], man['nnode'] = audit['nphys'], audit['nnode']
            man['canonical_mesh_sha256'] = audit['mesh_connectivity_sha256']
            man['launched_deck_sha256'] = audit['deck_sha256'].upper()
            man['purpose'] = f'Highly refined fixed mesh {case}; R3 capacity-only formulation, cosine ramp and Riks; completion unproven.'
            man['execution_authorization_status'] = 'CANDIDATE_ONLY_PENDING_SCIENTIFIC_AND_TECHNICAL_QUALIFICATION'
            man.pop('transfer_provenance', None)
            man['deck_stats'] = {'n_nodes': audit['nnode'], 'n_phys': audit['nphys'], 'inp_sha256': audit['deck_sha256'], 'restart_read': False}
            man['contract_summary'].update(nnode=audit['nnode'], nphys=audit['nphys'], mesh_sha256=audit['mesh_connectivity_sha256'],
                                           d_lb_digest=obs['d_lb_digest'], conn_digest=obs['conn_digest'], d_lb_min=0.0, d_lb_max=0.0)
            files = [deck, 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for', 'job_notifications.sh', 'n2_execution_guard.py', pbs_name,
                     'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
            man['files'] = {fn: sha(target / fn) for fn in files}
            man['contract_summary']['contract_files'] = {fn: man['files'][fn] for fn in files if fn.startswith('cb_')}
            j = man['jobs'][0]
            j.update(id=job, datacheck=job_base + '_DC.dat', input=deck, pbs=pbs_name, purpose=man['purpose'], walltime_hours=1 if kind == 'dc' else 12)
            cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {run}/{pbs_name}"'
            j['command'], j['command_sha256'] = cmd, hashlib.sha256(cmd.encode()).hexdigest()
            path = target / f'M1_{job}_MANIFEST.json'
            man['controller_entrypoint'] = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath ' + str(path.relative_to(ROOT)).replace('/', '\\')
            if kind == 'solve':
                man['predecessor_dc_job_id'] = job_base + '_DC'
                man['predecessor_dc_manifest_sha256'] = prior_dc
            write(path, json.dumps(man, indent=2) + '\n')
            if kind == 'dc':
                prior_dc = sha(path)
            output[kind] = {'manifest': str(path.relative_to(ROOT)).replace('\\', '/'), 'sha256': sha(path), 'job': job, 'run_dir': run}
        write(candidate / 'PACKAGE_SUMMARY.json', json.dumps({'case': case, 'status': 'CANDIDATE_ONLY', 'stages': output}, indent=2) + '\n')
        print(case, output, flush=True)


if __name__ == '__main__':
    main()
