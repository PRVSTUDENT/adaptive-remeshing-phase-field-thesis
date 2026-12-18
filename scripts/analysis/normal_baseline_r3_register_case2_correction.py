#!/usr/bin/env python3
"""Add six exact benchmark profiles to the isolated branch controller."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import pprint
import re

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_candidates_refined'
TRUST = ROOT / 'scripts/hpc/exp_v5_g0_patch_trust_root.py'
PF = ROOT / 'scripts/hpc/preflight_package49_authorization.py'
GUARD = ROOT / '.agents/scripts/Invoke-GuardedSsh.ps1'
SUBMIT = ROOT / 'scripts/hpc/Submit-Mode1Batch.ps1'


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


def main():
    trust, pf = load('bt', TRUST), load('bp', PF)
    profiles, profiles_pf, records = {}, {}, {}
    for case in ('case2',):
        records[case] = {}
        for kind in ('dc', 'solve'):
            folder = BASE / 'case2_correction' / kind
            paths = list(folder.glob('*_MANIFEST.json'))
            assert len(paths) == 1
            path = paths[0]
            m = json.loads(path.read_text(encoding='utf-8'))
            j, cid = m['jobs'][0], m['g0_qualification_contract']
            for name, digest in m['files'].items():
                assert sha(folder / name) == digest.upper(), name
            hdr = (folder / j['input']).open(encoding='utf-8')
            try:
                for line in hdr:
                    if line.strip().upper() == '*HEADING':
                        heading = next(hdr).strip()
                        break
                else:
                    raise ValueError('missing deck heading')
            finally:
                hdr.close()
            t = copy.deepcopy(trust.G0_PROFILES['NORMAL_BASELINE_R3_C2_C01_REG_' + kind.upper() + '_V1'])
            c = m['contract_summary']
            t.update(contract_id=cid, manifest_sha256=sha(path), technical_stage=m['technical_stage'], campaign_id=m['campaign_id'],
                     stage=m['stage'], stage_kind=m['stage_kind'], job=j['id'], operation=m['operation_id'],
                     attempt_id=m['attempt_id'], auth_id=m['auth_id'], reservation_id=m['reservation_id'],
                     run_dir=m['remote_run_dir'], pbs=j['pbs'], pbs_sha256=sha(folder / j['pbs']), command=j['command'],
                     cb_exec_mode_sha256=sha(folder / 'cb_exec_mode_v3.txt'), cb_attempt_auth_sha256=sha(folder / 'cb_attempt_auth_v1.txt'),
                     uel_filename=j['user_subroutine'], uel_sha256=m['uel_sha256'], uel_anchor_sha256=m['uel_content_anchor_sha256'],
                     deck_filename=j['input'], deck_sha256=m['launched_deck_sha256'], deck_heading=heading,
                     mesh_sha256=m['canonical_mesh_sha256'], nphys=m['nphys'], nnode=m['nnode'],
                     d_lb_digest=c['d_lb_digest'], conn_digest=c['conn_digest'], obst_txt_sha256=sha(folder / 'cb_obstacle_v1.txt'),
                     walltime_hours=j['walltime_hours'], queue='entryq')
            if kind == 'dc':
                t['attempt_prefix'] = j['id'].lower() + '_'
            else:
                t['predecessor_job'] = records[case]['dc']['job']
                t['predecessor_contract_id'] = records[case]['dc']['cid']
            q = copy.deepcopy(pf.G0_EXP5_PREFLIGHT_PROFILES['NORMAL_BASELINE_R3_C2_C01_REG_' + kind.upper() + '_V1'])
            q.update(stage=m['stage'], job_kind=j['job_kind'], job=j['id'], run_dir=m['remote_run_dir'],
                     uel_file=j['user_subroutine'], uel_sha=m['uel_sha256'], manifest_sha=sha(path),
                     pbs_sha=sha(folder / j['pbs']), queue='entryq', walltime_hours=j['walltime_hours'])
            if kind == 'solve':
                d = records[case]['dc']
                q.update(dc_contract_id=d['cid'], dc_reservation_id=d['reservation'], dc_job=d['job'], dc_run_dir=d['run_dir'],
                         dc_manifest_sha=d['manifest_sha'], dc_attempt_prefix=d['job'].lower() + '_', deck_heading=heading)
            profiles[cid], profiles_pf[cid] = t, q
            records[case][kind] = {'cid': cid, 'job': j['id'], 'reservation': m['reservation_id'], 'run_dir': m['remote_run_dir'],
                                   'manifest_sha': sha(path), 'pbs': j['pbs'], 'manifest': path.name, 'deck': j['input']}
    def insert(text, marker, addition):
        assert text.count(marker) == 1
        return text.replace(marker, addition + marker, 1)
    ttext = insert(TRUST.read_text(encoding='utf-8'), '\ndef _req(cond: bool, msg: str) -> None:',
                   '\n# Exact R3 fixed benchmark profiles; no preflight or dependency checks removed.\nG0_PROFILES.update(' + pprint.pformat(profiles, width=110, sort_dicts=True) + ')\n')
    ptext = insert(PF.read_text(encoding='utf-8'), '\ndef rc03v4_stage1_preflight_binding(',
                   '\n# Exact R3 fixed benchmark preflight pins.\nG0_EXP5_PREFLIGHT_PROFILES.update(' + pprint.pformat(profiles_pf, width=110, sort_dicts=True) + ')\n')
    gtext = GUARD.read_text(encoding='utf-8')
    defs, variables = [], []
    for case, by_kind in records.items():
        for kind, r in by_kind.items():
            var = '$isNormalR3' + case.capitalize() + 'r2' + kind.capitalize() + 'Upload'
            variables.append(var)
            names = ['preflight_package49_authorization.py', r['deck'], 'f42_mixed_uel_committed_obstacle_exp_v5_r3.for',
                     'job_notifications.sh', 'n2_execution_guard.py', r['pbs'], r['manifest'],
                     'cb_exec_mode_v3.txt', 'cb_exec_mode_v3.sha256', 'cb_attempt_auth_v1.txt', 'cb_attempt_auth_v1.sha256',
                     'cb_obstacle_v1.txt', 'cb_obstacle_v1.sha256']
            if kind == 'solve':
                names.append('g0_stage1_terminal_receipt.json')
            pattern = re.escape(r['run_dir']) + '/(?:' + '|'.join(re.escape(n) for n in names) + ')$'
            defs.append(f"    {var} = ($RemotePath -match '^{pattern}')\n")
    gtext = insert(gtext, '    $isNormalR3DcUpload =', ''.join(defs))
    marker = ' -or $isNormalR3DcUpload -or $isNormalR3SolveUpload'
    assert gtext.count(marker) == 1
    gtext = gtext.replace(marker, marker + ''.join(' -or ' + v for v in variables))
    stext = SUBMIT.read_text(encoding='utf-8')
    old = "@('NORMAL_BASELINE_R3_C2_C01_REG_DC_V1','NORMAL_BASELINE_R3_C2_C01_REG_SOLVE_V1','NORMAL_BASELINE_R3_CASE2_DC_V1','NORMAL_BASELINE_R3_CASE2_SOLVE_V1','NORMAL_BASELINE_R3_CASE4_DC_V1','NORMAL_BASELINE_R3_CASE4_SOLVE_V1','NORMAL_BASELINE_R3_CASE3_DC_V1','NORMAL_BASELINE_R3_CASE3_SOLVE_V1','NORMAL_BASELINE_R3_CASE2R_DC_V1','NORMAL_BASELINE_R3_CASE2R_SOLVE_V1','NORMAL_BASELINE_R3_CASE3R_DC_V1','NORMAL_BASELINE_R3_CASE3R_SOLVE_V1')"
    new = old[:-1] + ''.join(",'" + records[c][k]['cid'] + "'" for c in records for k in ('dc', 'solve')) + ')'
    assert stext.count(old) == 1
    stext = stext.replace(old, new)
    compile(ttext, str(TRUST), 'exec')
    compile(ptext, str(PF), 'exec')
    for path, text in ((TRUST, ttext), (PF, ptext), (GUARD, gtext), (SUBMIT, stext)):
        path.write_bytes(text.replace('\r\n', '\n').encode('utf-8'))
    print(json.dumps(records, indent=2))


if __name__ == '__main__':
    main()
