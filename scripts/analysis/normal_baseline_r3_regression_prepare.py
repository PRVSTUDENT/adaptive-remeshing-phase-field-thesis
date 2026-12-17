#!/usr/bin/env python3
"""Prepare immutable R3 copies of the solved C01 R2 example, not a submission."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c01_exp5_r2_r125_nols_u0055_entryq'
DST = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/regression_c2_c01'
R3 = DST.parent / 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'
R2_SHA = '3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35'
R3_SHA = '0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A'
R2_ANCHOR = '22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111'
R3_ANCHOR = 'E76B563DAF3817B7392A6194A6CF56056EB9032C0F78C352BF2E13AD715953B5'
OLD = 'PK_C2_C01_R125_NOLS_U0055_EQ'
NEW = 'PK_C2_R3_C01_REG_EQ'
OLD_CAMPAIGN = 'CROSSBENCH_EXP_V5_R2_P1_PK_C2_C01_R125_NOLS_U0055'
NEW_CAMPAIGN = 'NORMAL_BASELINE_R3_C2_C01_REGRESSION'
OLD_SOURCE = 'f42_mixed_uel_committed_obstacle_exp_v5_r2.for'
NEW_SOURCE = 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, content):
    path.write_bytes(content.encode('utf-8'))


def run():
    if DST.exists():
        if sys.argv[1:] != ['--refresh'] or not (DST / 'PREPARATION_SUMMARY.json').is_file():
            raise RuntimeError('Refusing to overwrite an existing candidate without --refresh')
        summary = json.loads((DST / 'PREPARATION_SUMMARY.json').read_text(encoding='utf-8'))
        if summary['status'] != 'CANDIDATE_ONLY_NOT_QUALIFIED':
            raise RuntimeError('Refusing to change an executed or qualified candidate')
        for folder in (DST / 'dc', DST / 'solve'):
            if list(folder.glob('*receipt*')) or (folder / 'evidence').exists():
                raise RuntimeError('Refusing to overwrite candidate with execution evidence')
    assert sha(R3).upper() == R3_SHA
    dc_sha = None
    summaries = {}
    for kind in ('dc', 'solve'):
        source = SRC / kind
        target = DST / kind
        target.mkdir(parents=True, exist_ok=True)
        suffix = '_DC' if kind == 'dc' else ''
        old_job, job = OLD + suffix, NEW + suffix
        old_run = f'/scratchtemp/pr21vyci/runs/mode1_c2_c01_r125_nols_u0055_entryq_{kind}'
        run_dir = f'/scratchtemp/pr21vyci/runs/mode1_normal_baseline_r3_c2_c01_reg_entryq_{kind}'
        old_manifest = source / f'M1_{old_job}_MANIFEST.json'
        man = json.loads(old_manifest.read_text(encoding='utf-8'))
        replacements = [(old_run, run_dir), (OLD_CAMPAIGN, NEW_CAMPAIGN),
                        (old_job.lower(), job.lower()), (old_job, job),
                        (OLD.lower(), NEW.lower()), (OLD, NEW),
                        (OLD_SOURCE, NEW_SOURCE), (R2_SHA, R3_SHA), (R2_ANCHOR, R3_ANCHOR)]

        def sub(text):
            for old, new in replacements:
                text = text.replace(old, new)
            return text

        for name in ('PK_C2_C01_R125_NOLS_U0055.inp', 'job_notifications.sh', 'n2_execution_guard.py'):
            shutil.copyfile(source / name, target / name)
        shutil.copyfile(R3, target / NEW_SOURCE)
        obstacle = sub((source / 'cb_obstacle_v1.txt').read_text(encoding='utf-8'))
        write(target / 'cb_obstacle_v1.txt', obstacle)
        write(target / 'cb_obstacle_v1.sha256', sha(target / 'cb_obstacle_v1.txt') + '\n')
        auth = sub((source / 'cb_attempt_auth_v1.txt').read_text(encoding='utf-8'))
        write(target / 'cb_attempt_auth_v1.txt', auth)
        write(target / 'cb_attempt_auth_v1.sha256', sha(target / 'cb_attempt_auth_v1.txt') + '\n')
        mode = sub((source / 'cb_exec_mode_v3.txt').read_text(encoding='utf-8'))
        old_auth = sha(source / 'cb_attempt_auth_v1.txt').upper()
        mode = mode.replace(old_auth, sha(target / 'cb_attempt_auth_v1.txt').upper())
        assert old_auth not in mode
        write(target / 'cb_exec_mode_v3.txt', mode)
        write(target / 'cb_exec_mode_v3.sha256', sha(target / 'cb_exec_mode_v3.txt') + '\n')
        pbs = sub((source / f'submit_{old_job}.pbs').read_text(encoding='utf-8'))
        pbs_name = f'submit_{job}.pbs'
        write(target / pbs_name, pbs)
        man = json.loads(sub(json.dumps(man)))
        man['g0_qualification_contract'] = f'NORMAL_BASELINE_R3_C2_C01_REG_{kind.upper()}_V1'
        man['uel_source'] = str(R3.relative_to(ROOT)).replace('\\', '/')
        man['uel_sha256'] = R3_SHA
        man['uel_content_anchor_sha256'] = R3_ANCHOR
        man['purpose'] = 'R3 capacity regression against R2 C01 1429893; compare RF2 and max_d at matched states.'
        man['execution_authorization_status'] = 'CANDIDATE_ONLY_PENDING_REGISTRATION_AND_SCIENTIFIC_REVIEW'
        man['transfer_provenance']['step2_mode'] = 'MONOTONIC_STATIC_DT_0.025_LINE_SEARCH_0'
        for name in ('hold_equilibration_design', 'exp_v5_r2_design', 'remediation_note', 'queue_reroute_note'):
            man.pop(name, None)
        files = ['PK_C2_C01_R125_NOLS_U0055.inp', NEW_SOURCE, 'job_notifications.sh',
                 'n2_execution_guard.py', pbs_name, 'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256',
                 'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
        man['files'] = {name: sha(target / name) for name in files}
        man['contract_summary']['contract_files'] = {name: man['files'][name] for name in files if name.startswith('cb_')}
        man['jobs'][0]['pbs'] = pbs_name
        cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {run_dir}/{pbs_name}"'
        man['jobs'][0]['command'] = cmd
        man['jobs'][0]['command_sha256'] = hashlib.sha256(cmd.encode()).hexdigest()
        man['jobs'][0]['purpose'] = man['purpose']
        path = target / f'M1_{job}_MANIFEST.json'
        man['controller_entrypoint'] = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath ' + str(path.relative_to(ROOT)).replace('/', '\\')
        if kind == 'solve':
            man['predecessor_dc_job_id'] = NEW + '_DC'
            man['predecessor_dc_manifest_sha256'] = dc_sha
        write(path, json.dumps(man, indent=2) + '\n')
        if kind == 'dc':
            dc_sha = sha(path)
        assert sha(target / 'PK_C2_C01_R125_NOLS_U0055.inp') == sha(source / 'PK_C2_C01_R125_NOLS_U0055.inp')
        summaries[kind] = {'manifest': str(path.relative_to(ROOT)).replace('\\', '/'), 'sha256': sha(path), 'job': job, 'run_dir': run_dir}
    write(DST / 'PREPARATION_SUMMARY.json', json.dumps({'status': 'CANDIDATE_ONLY_NOT_QUALIFIED', 'reference_solve': '1429893.mmaster02', 'reference_dc': '1429892.mmaster02', 'uel_sha256': R3_SHA, 'anchor': R3_ANCHOR, 'stages': summaries}, indent=2) + '\n')
    print(json.dumps(summaries, indent=2))


if __name__ == '__main__':
    run()
