#!/usr/bin/env python3
"""Register exact Method A Case 3 longq (168h) profiles in branch-local pins.

Adds only NORMAL_BASELINE_R3_METHODA3_LONGQ_{DC,SOLVE}_V1, guarded-upload
allowlist entries, submit allowlist entries, exact 168h walltime exception for
NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1 only, parallel-approved exact
contracts, and live longq queue verification in preflight when walltime > 36h.
All other pins, preflight, resource, notification and once-only checks remain.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pprint
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case3_longq'
TRUST = ROOT / 'scripts/hpc/exp_v5_g0_patch_trust_root.py'
PF = ROOT / 'scripts/hpc/preflight_package49_authorization.py'
GATE = ROOT / 'scripts/hpc/mode1_execution_gate.py'
GUARD = ROOT / '.agents/scripts/Invoke-GuardedSsh.ps1'
SUBMIT = ROOT / 'scripts/hpc/Submit-Mode1Batch.ps1'
TEMPLATE = 'NORMAL_BASELINE_R3_METHODA3_{}_V1'
NEW_DC = 'NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1'
NEW_SOLVE = 'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'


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
    trust, pf = load('tlongq', TRUST), load('plongq', PF)
    for cid in (NEW_DC, NEW_SOLVE):
        assert cid not in trust.G0_PROFILES, cid + ' already registered'
        assert cid not in pf.G0_EXP5_PREFLIGHT_PROFILES, cid + ' already registered in preflight'

    profiles, profiles_pf, records = {}, {}, {}
    for kind in ('dc', 'solve'):
        folder = BASE / kind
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

        t = copy.deepcopy(trust.G0_PROFILES[TEMPLATE.format(kind.upper())])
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
            t['predecessor_job'] = records['dc']['job']
            t['predecessor_contract_id'] = records['dc']['cid']

        q = copy.deepcopy(pf.G0_EXP5_PREFLIGHT_PROFILES[TEMPLATE.format(kind.upper())])
        q.update(stage=m['stage'], job_kind=j['job_kind'], job=j['id'], run_dir=m['remote_run_dir'],
                 uel_file=j['user_subroutine'], uel_sha=m['uel_sha256'], manifest_sha=sha(path),
                 pbs_sha=sha(folder / j['pbs']), queue='entryq', walltime_hours=j['walltime_hours'])
        if kind == 'solve':
            d = records['dc']
            q.update(dc_contract_id=d['cid'], dc_reservation_id=d['reservation'], dc_job=d['job'],
                     dc_run_dir=d['run_dir'], dc_manifest_sha=d['manifest_sha'],
                     dc_attempt_prefix=d['job'].lower() + '_', deck_heading=heading)
        profiles[cid], profiles_pf[cid] = t, q
        records[kind] = {'cid': cid, 'job': j['id'], 'reservation': m['reservation_id'],
                         'run_dir': m['remote_run_dir'], 'manifest_sha': sha(path), 'pbs': j['pbs'],
                         'manifest': path.name, 'deck': j['input']}

    # 1. exp_v5_g0_patch_trust_root.py
    ttext = insert(TRUST.read_text(encoding='utf-8'), '\ndef _req(cond: bool, msg: str) -> None:',
                   '\n# Exact R3 Method A Case 3 longq (168h) profiles; no preflight or dependency checks removed.\n'
                   'G0_PROFILES.update(' + pprint.pformat(profiles, width=110, sort_dicts=True) + ')\n')
    old_t_limit = (
        '        limit = 36 if prof["contract_id"] in (\n'
        '            "NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1",\n'
        '        ) else 12\n'
    )
    new_t_limit = (
        '        limit = 168 if prof["contract_id"] in (\n'
        '            "NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1",\n'
        '        ) else (36 if prof["contract_id"] in (\n'
        '            "NORMAL_BASELINE_R3_CASE4_36H_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1",\n'
        '            "NORMAL_BASELINE_R3_CASE3_36H_SOLVE_V1",\n'
        '        ) else 12)\n'
    )
    assert ttext.count(old_t_limit) == 1, 'trust root walltime limit block missing'
    ttext = ttext.replace(old_t_limit, new_t_limit, 1)

    # 2. preflight_package49_authorization.py
    ptext = insert(PF.read_text(encoding='utf-8'), '\ndef rc03v4_stage1_preflight_binding(',
                   '\n# Exact R3 Method A Case 3 longq (168h) preflight pins.\n'
                   'G0_EXP5_PREFLIGHT_PROFILES.update(' + pprint.pformat(profiles_pf, width=110, sort_dicts=True) + ')\n')
    old_pf_par = (
        "def method_a_parallel_approved(adapter, contract_id):\n"
        "    contracts = {f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1'\n"
        "                 for case in (1, 2, 3, 4) for stage in ('DC', 'SOLVE')}\n"
        "    return adapter == G0_EXP5_ADAPTER and contract_id in contracts\n"
    )
    new_pf_par = (
        "def method_a_parallel_approved(adapter, contract_id):\n"
        "    contracts = ({f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1'\n"
        "                  for case in (1, 2, 3, 4) for stage in ('DC', 'SOLVE')}\n"
        "                 | {'NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1',\n"
        "                    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'})\n"
        "    return adapter == G0_EXP5_ADAPTER and contract_id in contracts\n"
    )
    assert ptext.count(old_pf_par) == 1, 'preflight method_a_parallel_approved missing'
    ptext = ptext.replace(old_pf_par, new_pf_par, 1)

    old_pf_q = (
        "        max_wt_s = _parse_pbs_walltime_seconds(sq.stdout)\n"
        "        require(max_wt_s is not None and max_wt_s >= 12 * 3600, 'shortq max walltime below 12h')\n"
        "        require(_user_in_acl_groups(sq.stdout), 'User lacks ACL group access for shortq')\n"
    )
    new_pf_q = (
        "        max_wt_s = _parse_pbs_walltime_seconds(sq.stdout)\n"
        "        require(max_wt_s is not None and max_wt_s >= 12 * 3600, 'shortq max walltime below 12h')\n"
        "        require(_user_in_acl_groups(sq.stdout), 'User lacks ACL group access for shortq')\n"
        "        req_wt_h = max(int(j.get('walltime_hours', 0)) for j in (payload.get('batch', {}).get('jobs') or [{}]))\n"
        "        if req_wt_h > 36:\n"
        "            require(re.search(r'\\blongq\\b', query.stdout), 'entryq routing destination longq missing')\n"
        "            lq = subprocess.run(['qstat', '-Qf', 'longq'], stdout=subprocess.PIPE,\n"
        "                                stderr=subprocess.PIPE, universal_newlines=True, timeout=20)\n"
        "            require(lq.returncode == 0, 'longq query failed')\n"
        "            require('queue_type = Execution' in lq.stdout and\n"
        "                    re.search(r'\\benabled\\s*=\\s*True', lq.stdout) and\n"
        "                    re.search(r'\\bstarted\\s*=\\s*True', lq.stdout), 'longq execution queue not active')\n"
        "            lmax_s = _parse_pbs_walltime_seconds(lq.stdout)\n"
        "            require(lmax_s is not None and lmax_s >= req_wt_h * 3600, 'longq max walltime below requested hours')\n"
        "            require(_user_in_acl_groups(lq.stdout), 'User lacks ACL group access for longq')\n"
    )
    assert ptext.count(old_pf_q) == 1, 'preflight shortq block missing'
    ptext = ptext.replace(old_pf_q, new_pf_q, 1)

    # 3. mode1_execution_gate.py
    ggate = GATE.read_text(encoding='utf-8')
    old_g_wt = (
        "def normal_baseline_walltime_limit(batch, job, is_g0_exp5):\n"
        "    if (is_g0_exp5 and batch.get('g0_qualification_contract') in NORMAL_BASELINE_36H_SOLVE_CONTRACTS\n"
        "            and batch.get('stage') == 2 and job.get('job_kind') == 'SOLVE'\n"
        "            and job.get('cpus') == 1 and job.get('memory_gb') == 16\n"
        "            and job.get('execution') == 'single-rank serial' and job.get('queue') == 'entryq'):\n"
        "        return 36\n"
        "    return 12\n"
    )
    new_g_wt = (
        "NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS = frozenset({\n"
        "    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1',\n"
        "})\n\n"
        "def normal_baseline_walltime_limit(batch, job, is_g0_exp5):\n"
        "    if (is_g0_exp5 and batch.get('stage') == 2 and job.get('job_kind') == 'SOLVE'\n"
        "            and job.get('cpus') == 1 and job.get('memory_gb') == 16\n"
        "            and job.get('execution') == 'single-rank serial' and job.get('queue') == 'entryq'):\n"
        "        if batch.get('g0_qualification_contract') in NORMAL_BASELINE_LONGQ_SOLVE_CONTRACTS:\n"
        "            return 168\n"
        "        if batch.get('g0_qualification_contract') in NORMAL_BASELINE_36H_SOLVE_CONTRACTS:\n"
        "            return 36\n"
        "    return 12\n"
    )
    assert ggate.count(old_g_wt) == 1, 'gate walltime limit block missing'
    ggate = ggate.replace(old_g_wt, new_g_wt, 1)

    old_g_par = (
        "def method_a_parallel_approved(batch):\n"
        "    contracts = {f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1'\n"
        "                 for case in (1, 2, 3, 4) for stage in ('DC', 'SOLVE')}\n"
        "    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in contracts\n"
    )
    new_g_par = (
        "def method_a_parallel_approved(batch):\n"
        "    contracts = ({f'NORMAL_BASELINE_R3_METHODA{case}_{stage}_V1'\n"
        "                  for case in (1, 2, 3, 4) for stage in ('DC', 'SOLVE')}\n"
        "                 | {'NORMAL_BASELINE_R3_METHODA3_LONGQ_DC_V1',\n"
        "                    'NORMAL_BASELINE_R3_METHODA3_LONGQ_SOLVE_V1'})\n"
        "    return batch.get('adapter') == G0_EXP5_ADAPTER and batch.get('g0_qualification_contract') in contracts\n"
    )
    assert ggate.count(old_g_par) == 1, 'gate method_a_parallel_approved missing'
    ggate = ggate.replace(old_g_par, new_g_par, 1)

    # 4. Invoke-GuardedSsh.ps1
    gtext = GUARD.read_text(encoding='utf-8')
    defs, variables = [], []
    for kind, r in records.items():
        var = '$isNormalR3Methoda3Longq' + kind.capitalize() + 'Upload'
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
    anchor = ",'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1'))"
    assert stext.count(anchor) == 1, 'submit allowlist tail anchor missing'
    assert 'NORMAL_BASELINE_R3_METHODA3_LONGQ' not in stext
    stext = stext.replace(anchor, ",'NORMAL_BASELINE_R3_CASE2R2_36H_SOLVE_V1',"
                                  f"'{NEW_DC}','{NEW_SOLVE}'))")

    for text, path in ((ttext, TRUST), (ptext, PF), (ggate, GATE)):
        compile(text, str(path), 'exec')
    for path, text in ((TRUST, ttext), (PF, ptext), (GATE, ggate), (GUARD, gtext), (SUBMIT, stext)):
        path.write_bytes(text.replace('\r\n', '\n').encode('utf-8'))
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
