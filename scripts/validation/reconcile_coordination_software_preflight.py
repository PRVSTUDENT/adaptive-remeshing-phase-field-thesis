"""Reconcile canonical coordination state for the software-preflight operation (R09).

Reads the current (dirty) ACTIVE_TASK.json / ACTIVE_SESSION.json, preserves their
history, updates the task identity to the authorized bounded software-correction
operation, and writes back with the same UTF-8 BOM encoding and 4-space indent.
"""
import json

NEW_TASK = 'METHOD-C-CASE3-1427568-CONSISTENT-NEWTON-SOFTWARE-PREFLIGHT-20261210'
RERUN_HANDOFF = 'HND-METHODC-CASE3-1427568-CONSISTENT-COUPLED-NEWTON-RERUN-20261210-001'
UPDATE = ('2026-12-10T21:35:00Z')


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def save(p, d):
    with open(p, 'w', encoding='utf-8-sig') as f:
        json.dump(d, f, indent=4, ensure_ascii=False)
        f.write('\n')


# ---- ACTIVE_TASK.json ----
t = load('project_coordination/ACTIVE_TASK.json')
old_task = t.get('task_id')
t['superseded_task_id'] = old_task
t['task_id'] = NEW_TASK
t['title'] = ('Consistent coupled Newton diagnostic: bounded offline software correction '
              'and synthetic verification (R01-R10) after independent review REJECT')
t['task_status'] = 'IN_PROGRESS_LOCAL_OFFLINE'
t['status'] = 'software_correction_and_synthetic_verification'
t['current_step'] = 'correct_and_synthetically_verify_consistent_newton_diagnostic'
t['assigned_agent'] = 'claude'
t['max_new_pbs_submissions'] = 0
t['additional_pbs_submissions'] = 0
t['cumulative_pbs_submissions'] = 138
t['review_loop_rerun_20261210_001'] = {
    'handoff_id': RERUN_HANDOFF,
    'decision': 'REJECT',
    'approval_scope': 'DETERMINISTIC_STAGE_B_KEYERROR_CORRECTION_ACCEPTED_ONLY',
    'action': 'DIAGNOSE',
    'master_goal_status': 'OPEN',
    'reviewed_commit': '8555279999dbee1351c2f588d2f566e0f1a64ce0',
    'independently_retrieved_main_head': '64d3c317dda9f24579e83bcdca68a7b27aed50eb',
    'findings': 'R01..R10 (assembler 5-tuple unpack, false recurrence, zero-step fall-through, '
                'zero direction + aggregate branch counts, descent-surrogate Armijo, '
                'external-work overstatement, evidence overwrite, accounting persistence, '
                'stale coordination, clipped-donor irreversibility)',
    'authorized_continuation': ('BOUNDED_OFFLINE_IMPLEMENTATION_CORRECTION_AND_SOFTWARE_VERIFICATION; '
                                '1 correction batch, <=3 test runs, <=300s test wall, '
                                '0 full Case 3 executions, 0 PBS, cum 138'),
}
t['notes'] = (t.get('notes', '') + ' UPDATE ' + UPDATE + ': matching review ' + RERUN_HANDOFF +
              ' returned decision=REJECT (line-380 KeyError fix accepted; 10 further source defects '
              'R01-R10 identified). Authorized bounded offline software correction + synthetic '
              'verification. Zero full Case 3 diagnostic executions, zero PBS, cumulative 138.')
save('project_coordination/ACTIVE_TASK.json', t)

# ---- ACTIVE_SESSION.json ----
s = load('project_coordination/ACTIVE_SESSION.json')
s['task_id'] = NEW_TASK
s['notes'] = (s.get('notes', '') + ' UPDATE ' + UPDATE + ': review ' + RERUN_HANDOFF +
              ' returned REJECT (line-380 fix accepted; R01-R10 defects identified). Proceeding with '
              'authorized bounded offline software-correction preflight (0 full Case 3, 0 PBS, cum 138). '
              'Session continues under registered identity "claude" (Claude Code harness; underlying '
              'model reported as deepseek-v4-pro).')
save('project_coordination/ACTIVE_SESSION.json', s)

print('reconciled task_id ->', NEW_TASK)
