# RELEASE10 Amended Index/Shape Audit (static, non-executing)

Model: muse-ember-1.1 (free), id meta/muse-ember-1.1:free. Per Decision B
D29AB076: py_compile + written audit only; NO pytest before the single
authorized qualification.

Fixture: nu=3, npd=5, total n=13. Blocks: du=p[0:3] (3), dd=p[3:8] (5),
dlam=p[8:13] (5). Residual rows: mechanical F[0:3], stationarity F[3:8],
projection F[8:13] (5). Slices used: r[:nu+npd]=r[:8] (mech+stationarity),
F[nu+npd:]=F[8:] (projection, shape (5,) == directional_projection_deriv (5,)).
Wrong slices removed: F[2*npd:]=F[10:] (3,) and F[_nf+npd:]=F[13:] (empty).

Strict active set (z=d+lam=[0,1,-0.4,1.2,0.7], lo=0, up=1):
indices 2 (z<lo) and 3 (z>up) active, count=2; indices 0,1 exact switches
inactive; index 4 interior inactive. Prescribed dd[2]=lo-d=-0.5,
dd[3]=up-d=+0.7. Inactive dlam=-lam on [0,1,4]. exact_switch_consistency
called with actual active [2,3]. Validator descent asserted last.

PDAS matrix mapping (existing tests by name, DIRECTLY_VERIFIED by inspection):
strict lower/upper+inactive+descent = test_OP053R10_pdas_direction...;
invalid inputs = test_OP053R10_pdas_rejects_invalid_inputs;
budget/deadline = test_OP053R4_fallback_budget_and_deadline_fail_closed;
safeguard trigger/descent = test_OP053R2/R3 fallback tests (preserved);
fixed-row handling = fixture fixed=all-False (MISSING dedicated fixed-PDAS
case, declared); H15 immutability = driver-level (prior ops, REPORTED_ONLY
for PDAS branch). Unmapped items are declared MISSING, not claimed PASS.
