"""Record the user overnight-Case-3-HPC-campaign directive in canonical coordination.

Registers the directive as USER-AUTHORIZED but PENDING the scientific-review and
technical-qualification gates. Makes ZERO submissions and fabricates ZERO job IDs.
"""
import json

UPDATE = '2026-12-10T22:05:00Z'
NOTE = (
    ' UPDATE ' + UPDATE + ': USER DIRECTIVE received (overnight Case 3 HPC campaign): '
    'max 4 additional PBS submissions, cumulative cap 142 (from 138), walltime <=12h, '
    'CPU 8/16/32/64, parallel scientifically-distinct qualified experiments. Numerical '
    'strategies: (1) corrected consistent-history semismooth coupled Newton, '
    '(2) reduced-space primal-dual active-set coupled Newton, (3) trust-region/safeguarded '
    'coupled Newton globalization, (4) Abaqus continuation if prerequisites met. '
    'RECORDED AS PENDING: scientific review gate NOT passed (software-preflight review '
    'HND-METHODC-CASE3-1427568-SOFTWARE-PREFLIGHT-20261210-001 returned malformed/off-scope '
    'prose and was REJECTED; no valid APPROVE authorizes any numerical run), strategies 2-4 '
    'are unimplemented, and no qualified HPC manifest exists. ZERO submissions made; ZERO '
    'job IDs. Budget expansion registered as user-authorized but SUBJECT to the review + '
    'qualification gates. No submission until a matching validated independent review '
    'authorizes specific qualified experiments through Invoke-Mode1Execution.ps1.'
)


def load(p):
    with open(p, encoding='utf-8-sig') as f:
        return json.load(f)


def save(p, d):
    with open(p, 'w', encoding='utf-8-sig') as f:
        json.dump(d, f, indent=4, ensure_ascii=False)
        f.write('\n')


for p in ('project_coordination/ACTIVE_TASK.json', 'project_coordination/ACTIVE_SESSION.json'):
    d = load(p)
    d['notes'] = (d.get('notes', '') + NOTE)
    save(p, d)

print('recorded overnight-campaign directive (PENDING gates) in ACTIVE_TASK.json + ACTIVE_SESSION.json')
