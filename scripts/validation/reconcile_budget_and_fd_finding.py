"""Reconcile ACTIVE_TASK/ACTIVE_SESSION with the registered 4-job HPC budget and the
line-484 FD-gate finding (one-sided exclusion), without bypassing qualification gates.
"""
import json

UPDATE = '2026-12-10T23:05:00Z'
FINDING = (' UPDATE ' + UPDATE + ': independent source inspection of commit 315d74405 identified a '
           'verification-design defect at line 484: the FD acceptance criterion explicitly excludes '
           'every one-sided finite-difference result (requires not one_sided). Since all ten directions '
           'are branch-unstable (one-sided), the gate cannot pass. Kdu/P_d one-sided rel_err (~78%%/~110%%) '
           'is a branch-crossing artifact, NOT proof of analytic incorrectness. Retracted. Next: verify Kdu '
           'with branch-preserving directions + direction-consistent history derivatives; verify P_d with '
           'the exact directional derivative of the piecewise projection law. The 1 authorized Stage A/B '
           'attempt is consumed; a corrected-verification run requires re-authorization.')


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def save(p, d):
    with open(p, 'w', encoding='utf-8-sig') as f:
        json.dump(d, f, indent=4, ensure_ascii=False)
        f.write('\n')


for p in ('project_coordination/ACTIVE_TASK.json', 'project_coordination/ACTIVE_SESSION.json'):
    d = load(p)
    d['registered_hpc_budget_additional'] = 4
    d['registered_hpc_budget_cumulative_cap'] = 142
    d['qualified_pbs_submissions'] = 0
    d['cumulative_pbs_submissions'] = 138
    d['max_new_pbs_submissions'] = 0   # qualified/approved for immediate submission
    d['notes'] = (d.get('notes', '') + FINDING)
    save(p, d)

print('reconciled: registered_hpc_budget_additional=4, qualified_pbs_submissions=0, line-484 finding recorded')
