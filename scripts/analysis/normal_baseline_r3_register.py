#!/usr/bin/env python3
"""Register only the two exact local R3 regression candidates; no submission."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pprint

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/regression_c2_c01'
TRUST = ROOT / 'scripts/hpc/exp_v5_g0_patch_trust_root.py'
PREFLIGHT = ROOT / 'scripts/hpc/preflight_package49_authorization.py'
GUARD = ROOT / '.agents/scripts/Invoke-GuardedSsh.ps1'
OLD = {'dc': 'PK_C2_C01_R125_NOLS_U0055_EQ_DC_EXACT_BINDING_V1',
       'solve': 'PK_C2_C01_R125_NOLS_U0055_EQ_EXACT_BINDING_V1'}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def insert_once(text, marker, new):
    if text.count(marker) != 1:
        raise ValueError(f'expected unique insertion marker: {marker}')
    return text.replace(marker, new + marker, 1)


def main():
    trust, pf = load_module('baseline_trust', TRUST), load_module('baseline_preflight', PREFLIGHT)
    profiles, profiles_pf, records = {}, {}, {}
    for kind in ('dc', 'solve'):
        folder = BASE / kind
        paths = list(folder.glob('*_MANIFEST.json'))
        assert len(paths) == 1
        path = paths[0]
        m = json.loads(path.read_text(encoding='utf-8'))
        j = m['jobs'][0]
        for name, digest in m['files'].items():
            assert hashfile(folder / name) == digest.upper(), name
        cid = m['g0_qualification_contract']
        t = copy.deepcopy(trust.G0_PROFILES[OLD[kind]])
        t.update(contract_id=cid, manifest_sha256=hashfile(path), technical_stage=m['technical_stage'],
                 campaign_id=m['campaign_id'], stage=m['stage'], stage_kind=m['stage_kind'],
                 job=j['id'], operation=m['operation_id'], attempt_id=m['attempt_id'], auth_id=m['auth_id'],
                 reservation_id=m['reservation_id'], run_dir=m['remote_run_dir'], pbs=j['pbs'],
                 pbs_sha256=hashfile(folder / j['pbs']), command=j['command'],
                 cb_exec_mode_sha256=hashfile(folder / 'cb_exec_mode_v3.txt'),
                 cb_attempt_auth_sha256=hashfile(folder / 'cb_attempt_auth_v1.txt'),
                 uel_filename=j['user_subroutine'], uel_sha256=m['uel_sha256'],
                 uel_anchor_sha256=m['uel_content_anchor_sha256'],
                 obst_txt_sha256=hashfile(folder / 'cb_obstacle_v1.txt'))
        if kind == 'dc':
            t['attempt_prefix'] = j['id'].lower() + '_'
        else:
            t['predecessor_job'] = records['dc']['job']
            t['predecessor_contract_id'] = records['dc']['cid']
        q = copy.deepcopy(pf.G0_EXP5_PREFLIGHT_PROFILES[OLD[kind]])
        q.update(stage=m['stage'], job_kind=j['job_kind'], job=j['id'], run_dir=m['remote_run_dir'],
                 uel_file=j['user_subroutine'], uel_sha=m['uel_sha256'], manifest_sha=hashfile(path),
                 pbs_sha=hashfile(folder / j['pbs']), queue='entryq', walltime_hours=j['walltime_hours'])
        if kind == 'solve':
            d = records['dc']
            q.update(dc_contract_id=d['cid'], dc_reservation_id=d['reservation'], dc_job=d['job'],
                     dc_run_dir=d['run_dir'], dc_manifest_sha=d['manifest_sha'], dc_attempt_prefix=d['job'].lower() + '_')
        profiles[cid], profiles_pf[cid] = t, q
        records[kind] = {'cid': cid, 'job': j['id'], 'reservation': m['reservation_id'],
                         'run_dir': m['remote_run_dir'], 'manifest_sha': hashfile(path), 'pbs': j['pbs'],
                         'manifest': path.name}
    marker = '\ndef _req(cond: bool, msg: str) -> None:'
    txt = TRUST.read_text(encoding='utf-8')
    comment = '\n# Exact R3 capacity-regression contracts, scoped to this worktree.\n'
    if comment in txt:
        start, end = txt.index(comment), txt.index(marker)
        txt = txt[:start] + txt[end:]
    txt = insert_once(txt, marker, '\n# Exact R3 capacity-regression contracts, scoped to this worktree.\nG0_PROFILES.update(' + pprint.pformat(profiles, width=110, sort_dicts=True) + ')\n')
    ptxt = PREFLIGHT.read_text(encoding='utf-8')
    comment = '\n# Exact R3 capacity-regression preflight pins.\n'
    end_marker = '\ndef rc03v4_stage1_preflight_binding('
    if comment in ptxt:
        start, end = ptxt.index(comment), ptxt.index(end_marker)
        ptxt = ptxt[:start] + ptxt[end:]
    ptxt = insert_once(ptxt, '\ndef rc03v4_stage1_preflight_binding(', '\n# Exact R3 capacity-regression preflight pins.\nG0_EXP5_PREFLIGHT_PROFILES.update(' + pprint.pformat(profiles_pf, width=110, sort_dicts=True) + ')\n')
    guard = GUARD.read_text(encoding='utf-8')
    guard = ''.join(line for line in guard.splitlines(keepends=True)
                    if not line.lstrip().startswith(('$isNormalR3DcUpload =', '$isNormalR3SolveUpload =')))
    guard = guard.replace(' -or $isNormalR3DcUpload -or $isNormalR3SolveUpload', '')
    lines = []
    for kind in ('dc', 'solve'):
        rec = records[kind]
        names = ['preflight_package49_authorization.py', 'PK_C2_C01_R125_NOLS_U0055.inp',
                 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for', 'job_notifications.sh',
                 'n2_execution_guard.py', rec['pbs'], rec['manifest'],
                 'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt',
                 'cb_attempt_auth_v1.sha256', 'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
        if kind == 'solve':
            names.append('g0_stage1_terminal_receipt.json')
        import re
        pattern = re.escape(rec['run_dir']) + '/(?:' + '|'.join(re.escape(n) for n in names) + ')$'
        lines.append("    $isNormalR3" + kind.capitalize() + "Upload = ($RemotePath -match '^" + pattern + "')\n")
    guard = insert_once(guard, '    $isLaneBC2C01R125NolsDcUpload =', ''.join(lines))
    marker = ' -or $isLaneBC2C01R125NolsDcUpload -or $isLaneBC2C01R125NolsSolveUpload'
    assert guard.count(marker) == 1
    guard = guard.replace(marker, marker + ' -or $isNormalR3DcUpload -or $isNormalR3SolveUpload')
    # Validate in memory before writing any controller file.
    compile(txt, str(TRUST), 'exec')
    compile(ptxt, str(PREFLIGHT), 'exec')
    for p, content in ((TRUST, txt), (PREFLIGHT, ptxt), (GUARD, guard)):
        p.write_bytes(content.replace('\r\n', '\n').encode('utf-8'))
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
