#!/usr/bin/env python3
"""Register exact 168h longq profiles for the three R3 normal benchmarks.

Adds only NORMAL_BASELINE_R3_CASE{4,3,2R2}_LONGQ_{DC,SOLVE}_V1, exact 168h
walltime exceptions, guarded-upload allowlist entries, submit allowlist entries
and the existing benchmark parallel-execution allowlist. All other pins,
preflight, resource, notification and once-only checks remain unchanged.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pprint
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_longq'
TRUST = ROOT / 'scripts/hpc/exp_v5_g0_patch_trust_root.py'
PF = ROOT / 'scripts/hpc/preflight_package49_authorization.py'
GATE = ROOT / 'scripts/hpc/mode1_execution_gate.py'
GUARD = ROOT / '.agents/scripts/Invoke-GuardedSsh.ps1'
SUBMIT = ROOT / 'scripts/hpc/Submit-Mode1Batch.ps1'

CASES = {
    'case4': {'dir': 'case4', 'guard': 'Case4Longq',
              'tmpl': 'NORMAL_BASELINE_R3_CASE4_36H_{}_V1',
              'new': 'NORMAL_BASELINE_R3_CASE4_LONGQ_{}_V1'},
    'case3': {'dir': 'case3', 'guard': 'Case3Longq',
              'tmpl': 'NORMAL_BASELINE_R3_CASE3_36H_{}_V1',
              'new': 'NORMAL_BASELINE_R3_CASE3_LONGQ_{}_V1'},
    'case2': {'dir': 'case2', 'guard': 'Case2r2Longq',
              'tmpl': 'NORMAL_BASELINE_R3_CASE2R2_36H_{}_V1',
              'new': 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_{}_V1'},
}


def load(name, path):
    s = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest().upper()


def insert(text, marker, addition):
    assert text.count(marker) == 1, marker
    return text.replace(marker, addition + marker, 1)


def main():
    trust, pf = load('tlongq36', TRUST), load('plongq36', PF)
    new_ids = []
    for cfg in CASES.values():
        for kind in ('DC', 'SOLVE'):
            cid = cfg['new'].format(kind)
            assert cid not in trust.G0_PROFILES, cid + ' already registered'
            assert cid not in pf.G0_EXP5_PREFLIGHT_PROFILES, cid + ' already registered in preflight'
            new_ids.append(cid)

    profiles, profiles_pf, records = {}, {}, {}
    for case, cfg in CASES.items():
        records[case] = {}
        for kind in ('dc', 'solve'):
            folder = BASE / cfg['dir'] / kind
            paths = list(folder.glob('*_MANIFEST.json'))
            assert len(paths) == 1, paths
            path = paths[0]
            m = json.loads(path.read_text(encoding='utf-8'))
            j, cid = m['jobs'][0], m['g0_qualification_contract']
            for name, digest in m['files'].items():
                assert sha(folder / name) == digest.upper(), name
            with (folder / j['input']).open(encoding='utf-8') as hdr:
                for line in hdr:
                    if line.strip().upper() == '*HEADING':
                        heading = next(hdr).strip()
                        break
                else:
                    raise ValueError('missing deck heading')

            t = copy.deepcopy(trust.G0_PROFILES[cfg['tmpl'].format(kind.upper())])
            c = m['contract_summary']
            t.update(contract_id=cid, manifest_sha256=sha(path), technical_stage=m['technical_stage'],
                     campaign_id=m['campaign_id'], stage=m['stage'], stage_kind=m['stage_kind'], job=j['id'],
                     operation=m['operation_id'], attempt_id=m['attempt_id'], auth_id=m['auth_id'],
                     reservation_id=m['reservation_id'], run_dir=m['remote_run_dir'], pbs=j['pbs'],
                     pbs_sha256=sha(folder / j['pbs']), command=j['command'],
                     cb_exec_mode_sha256=sha(folder / 'cb_exec_mode_v3.txt'),
                     cb_attempt_auth_sha256=sha(folder / 'cb_attempt_auth_v1.txt'),
                     uel_filename=j['user_subroutine'], uel_sha256=m['uel_sha256'],
                     uel_anchor_sha256=m['uel_content_anchor_sha256'], deck_filename=j['input'],
                     deck_sha256=m['launched_deck_sha256'], deck_heading=heading,
                     mesh_sha256=m['canonical_mesh_sha256'], nphys=m['nphys'], nnode=m['nnode'],
                     d_lb_digest=c['d_lb_digest'], conn_digest=c['conn_digest'],
                     obst_txt_sha256=sha(folder / 'cb_obstacle_v1.txt'),
                     walltime_hours=j['walltime_hours'], queue='entryq')
            if kind == 'dc':
                t['attempt_prefix'] = j['id'].lower() + '_'
            else:
                t['predecessor_job'] = records[case]['dc']['job']
                t['predecessor_contract_id'] = records[case]['dc']['cid']

            q = copy.deepcopy(pf.G0_EXP5_PREFLIGHT_PROFILES[cfg['tmpl'].format(kind.upper())])
            q.update(stage=m['stage'], job_kind=j['job_kind'], job=j['id'], run_dir=m['remote_run_dir'],
                     uel_file=j['user_subroutine'], uel_sha=m['uel_sha256'], manifest_sha=sha(path),
                     pbs_sha=sha(folder / j['pbs']), queue='entryq', walltime_hours=j['walltime_hours'])
            if kind == 'solve':
                d = records[case]['dc']
                q.update(dc_contract_id=d['cid'], dc_reservation_id=d['reservation'], dc_job=d['job'],
                         dc_run_dir=d['run_dir'], dc_manifest_sha=d['manifest_sha'],
                         dc_attempt_prefix=d['job'].lower() + '_', deck_heading=heading)
            profiles[cid], profiles_pf[cid] = t, q
            records[case][kind] = {'cid': cid, 'job': j['id'], 'reservation': m['reservation_id'],
                                   'run_dir': m['remote_run_dir'], 'manifest_sha': sha(path), 'pbs': j['pbs'],
                                   'manifest': path.name, 'deck': j['input']}

    # 1. exp_v5_g0_patch_trust_root.py
    ttext = insert(TRUST.read_text(encoding='utf-8'), '\ndef _req(cond: bool, msg: str) -> None:',
                   '\n# Exact R3 normal benchmark longq (168h) profiles; no preflight or dependency checks removed.\n'
                   'G0_PROFILES.update(' + pprint.pformat(profiles, width=110, sort_dicts=True) + ')\n')
    old_t_limit = (
        '        limit = 168 if prof["contract_id"] in (\n'
        '            "NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1",\n'
        '        ) else (36 if prof["contract_id"] in (\n'
    )
    new_t_limit = (
        '        limit = 168 if prof["contract_id"] in (\n'
        '            "NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1",\n'
        '        ) else (36 if prof["contract_id"] in (\n'
    )
    assert ttext.count(old_t_limit) == 1, 'trust root walltime limit block missing'
    ttext = ttext.replace(old_t_limit, new_t_limit, 1)

    # 2. preflight_package49_authorization.py
    ptext = insert(PF.read_text(encoding='utf-8'), '\ndef rc03v4_stage1_preflight_binding(',
                   '\n# Exact R3 normal benchmark longq (168h) preflight pins.\n'
                   'G0_EXP5_PREFLIGHT_PROFILES.update(' + pprint.pformat(profiles_pf, width=110, sort_dicts=True) + ')\n')
    old_pf_set = (
        "    return adapter == G0_EXP5_ADAPTER and contract_id in {\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1'}\n"
    )
    new_pf_set = (
        "    return adapter == G0_EXP5_ADAPTER and contract_id in {\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1'}\n"
    )
    assert ptext.count(old_pf_set) == 1, 'preflight benchmark_36h_parallel_approved set missing'
    ptext = ptext.replace(old_pf_set, new_pf_set, 1)

    # 3. mode1_execution_gate.py
    ggate = GATE.read_text(encoding='utf-8')
    old_g_set = (
        "NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS = frozenset({\n"
        "    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1',\n"
        "})\n"
    )
    new_g_set = (
        "NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS = frozenset({\n"
        "    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1',\n"
        "    'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',\n"
        "    'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',\n"
        "    'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1',\n"
        "})\n"
    )
    assert ggate.count(old_g_set) == 1, 'gate longq solve contracts set missing'
    ggate = ggate.replace(old_g_set, new_g_set, 1)
    old_g_par = (
        "    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in {\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1'}\n"
    )
    new_g_par = (
        "    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in {\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_36H_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',\n"
        "        'NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1', 'NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1'}\n"
    )
    assert ggate.count(old_g_par) == 1, 'gate benchmark_36h_parallel_approved set missing'
    ggate = ggate.replace(old_g_par, new_g_par, 1)

    # 4. Invoke-GuardedSsh.ps1
    gtext = GUARD.read_text(encoding='utf-8')
    defs, variables = [], []
    for case, cfg in CASES.items():
        for kind in ('dc', 'solve'):
            r = records[case][kind]
            var = '$isNormalR3' + cfg['guard'] + kind.capitalize() + 'Upload'
            variables.append(var)
            names = ['preflight_package49_authorization.py', r['deck'],
                     'f42_mixed_uel_committed_obstacle_exp_v5_r3.for', 'job_notifications.sh',
                     'n2_execution_guard.py', r['pbs'], r['manifest'], 'cb_exec_mode_v3.txt',
                     'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256',
                     'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
            if kind == 'solve':
                names.append('g0_stage1_terminal_receipt.json')
            pattern = re.escape(r['run_dir']) + '/(?:' + '|'.join(re.escape(n) for n in names) + ')$'
            defs.append(f"    {var} = ($RemotePath -match '^{pattern}')\n")
    gtext = insert(gtext, '    $isNormalR3DcUpload =', ''.join(defs))
    marker = ' -or $isNormalR3DcUpload -or $isNormalR3SolveUpload'
    assert gtext.count(marker) == 1
    gtext = gtext.replace(marker, marker + ''.join(' -or ' + v for v in variables))

    # 5. Submit-Mode1Batch.ps1
    stext = SUBMIT.read_text(encoding='utf-8')
    anchor = ",'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'))"
    assert stext.count(anchor) == 1, 'submit allowlist tail anchor missing'
    addition = (",'NORMAL_BASELINE_R3_CASE4_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE4_LONGQ_SOLVE_V1',"
                "'NORMAL_BASELINE_R3_CASE3_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE3_LONGQ_SOLVE_V1',"
                "'NORMAL_BASELINE_R3_CASE2R2_LONGQ_DC_V1','NORMAL_BASELINE_R3_CASE2R2_LONGQ_SOLVE_V1'))")
    stext = stext.replace(anchor, anchor[:-2] + addition)

    for text, path in ((ttext, TRUST), (ptext, PF), (ggate, GATE)):
        compile(text, str(path), 'exec')
    for path, text in ((TRUST, ttext), (PF, ptext), (GATE, ggate), (GUARD, gtext), (SUBMIT, stext)):
        path.write_bytes(text.replace('\r\n', '\n').encode('utf-8'))
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
