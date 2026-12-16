import json
import os
import sys
import tempfile
import time

HERE = 'results/validation/case3_orchestration/watchdog_sta_path_defect_v1'
sys.path.insert(0, HERE)
import n2_execution_guard_D4_CORRECTED as g

HDR = ' Abaqus/Standard 2023\n SUMMARY OF JOB INFORMATION:\n'


def row(s, i, att='1'):
    return '  %d  %d  %s  0  3  3  0.02  0.02  0.02\n' % (s, i, att)


def mk(d, n, rows=None):
    os.makedirs(os.path.dirname(d), exist_ok=True)
    with open(d, 'w') as fh:
        fh.write(HDR)
        for r in (rows if rows is not None else range(1, n + 1)):
            fh.write(row(1, r) if isinstance(r, int) else r)


base = tempfile.mkdtemp()
attempt = os.path.join(base, 'attempts', 'c3b45k_riks_solve_1428866.mmaster02')
stage = os.path.join(attempt, 'stage')
os.makedirs(stage)
launch = time.time()

# Scenario: stale parent STA coexists with fresh solver STA
mk(os.path.join(attempt, 'C3_B45K_RIKS_SOLVE.sta'), 3)
os.utime(os.path.join(attempt, 'C3_B45K_RIKS_SOLVE.sta'), (launch - 5000, launch - 5000))
mk(os.path.join(stage, 'C3_B45K_RIKS_SOLVE.sta'), 9)
b = g.resolve_authoritative_sta_path(stage, 'C3_B45K_RIKS_SOLVE', sta_path=os.path.join(attempt, 'C3_B45K_RIKS_SOLVE.sta'), attempt_id=os.path.basename(attempt), launch_epoch=launch)
print('1 stale parent + fresh solver ->', b['status'], os.path.basename(os.path.dirname(b['resolved_path'] or '')), 'reasons:', len(b['reasons']))
print('   parent verdict:', [c['verdict'] for c in b['candidates'] if 'CONFIGURED' in c['roles']])

# Scenario: only stale parent exists, workdir STA absent
base2 = tempfile.mkdtemp()
a2 = os.path.join(base2, 'attempts', 'A1')
s2 = os.path.join(a2, 'stage')
os.makedirs(s2)
mk(os.path.join(a2, 'JOB.sta'), 3)
os.utime(os.path.join(a2, 'JOB.sta'), (launch - 5000, launch - 5000))
b2 = g.resolve_authoritative_sta_path(s2, 'JOB', sta_path=os.path.join(a2, 'JOB.sta'), attempt_id='A1', launch_epoch=launch)
print('2 only stale parent ->', b2['status'], b2['resolved_path'])

# Scenario: multiple conflicting candidates in workdir
base3 = tempfile.mkdtemp()
w3 = os.path.join(base3, 'work')
os.makedirs(w3)
mk(os.path.join(w3, 'JOB.sta'), 4)
mk(os.path.join(w3, 'OTHER.sta'), 7)
b3 = g.resolve_authoritative_sta_path(w3, 'JOB', sta_path=os.path.join(w3, 'OTHER.sta'), attempt_id='A', launch_epoch=launch)
print('3 conflicting in workdir ->', b3['status'], b3['resolved_path'], b3['reasons'][-1][:100])

# Scenario: ambiguous - two trusted same-dir streams
base4 = tempfile.mkdtemp()
w4 = os.path.join(base4, 'work')
os.makedirs(w4)
mk(os.path.join(w4, 'JOB.sta'), 4)
mk(os.path.join(w4, 'alt.sta'), 7)
b4 = g.resolve_authoritative_sta_path(w4, 'JOB', sta_path=os.path.join(w4, 'alt.sta'), attempt_id='A', launch_epoch=launch)
print('4 ambiguous ->', b4['status'])

# Scenario: foreign job identity configured
base5 = tempfile.mkdtemp()
w5 = os.path.join(base5, 'work')
os.makedirs(w5)
mk(os.path.join(w5, 'WRONG.sta'), 4)
b5 = g.resolve_authoritative_sta_path(w5, 'JOB', sta_path=os.path.join(w5, 'WRONG.sta'), attempt_id='A', launch_epoch=launch)
print('5 foreign configured ->', b5['status'], 'foreign flag:', [c['verdict'] for c in b5['candidates'] if 'CONFIGURED' in c['roles']])

# Scenario: delayed creation
base6 = tempfile.mkdtemp()
w6 = os.path.join(base6, 'work')
os.makedirs(w6)
b6a = g.resolve_authoritative_sta_path(w6, 'JOB', sta_path=os.path.join(w6, 'JOB.sta'), attempt_id='A', launch_epoch=time.time())
time.sleep(0.05)
mk(os.path.join(w6, 'JOB.sta'), 2)
b6b = g.resolve_authoritative_sta_path(w6, 'JOB', sta_path=os.path.join(w6, 'JOB.sta'), attempt_id='A', launch_epoch=time.time())
print('6 delayed ->', b6a['status'], '->', b6b['status'])
