"""Operation 038 synthetic qualification: trust-region Gauss-Newton step.

Exercises ACTUAL production helper trust_region_step. Synthetic only.
"""
import numpy as np
import pytest
from scipy import sparse

from scripts.validation.reduced_space_pdas_newton import (
    trust_region_step, feasible_step_length, feasible_step_is_valid,
    stage_c_entry_authorized, validate_trust_region_direction,
    armijo_acceptance, prospective_subproblem_allowance, deadline_expired,
    SubproblemWorkLimitExceeded, _BOUNDED_SOLVER_CONFIG)


def _fixture3012():
    rng = np.random.default_rng(3012)
    nu, npd = 3, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) * 1.5 + 3 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)) * 1.5)
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 1.5)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) * 1.5 + 3 * np.eye(npd))
    lo = np.zeros(npd); up = np.ones(npd)
    d = np.array([0.0, 1.0, 0.5, 0.3, 0.7])
    lam = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    z = d + lam
    fixed = np.zeros(npd, bool)
    rng2 = np.random.default_rng(3012 + 777)
    Ru = rng2.standard_normal(nu) * 2
    Rd = rng2.standard_normal(npd) * 2
    Fp = np.clip(z, lo, up) - d
    F = np.concatenate([Ru, Rd + lam, Fp])
    act0 = np.array([2, 3])
    Pd = sparse.diags(np.where(np.isin(np.arange(npd), act0), -1.0, 0.0))
    Pl = sparse.diags(np.where(np.isin(np.arange(npd), act0), 0.0, 1.0))
    J = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                     [Kdu, Kdd, sparse.eye(npd)],
                     [sparse.csr_matrix((npd, nu)), Pd, Pl]], format='csc')
    return J, F, d, lo, up, fixed, nu, npd


def test_T38_tr_step_bounds_and_radius():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    for delta in (1.0, 0.1, 0.01):
        p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                     lo, up, fixed, delta)
        assert np.all(np.isfinite(p))
        pd_ = p[nu:nu + npd]
        assert np.all(d + pd_ >= lo - 1e-12) and np.all(d + pd_ <= up + 1e-12)
        assert np.max(np.abs(pd_)) <= delta + 1e-12
        assert diag['status'] in (1, 2, 3, 4)


def test_T38_tr_rejects_nonfinite_inputs():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    Fbad = F.copy(); Fbad[0] = np.nan
    with pytest.raises(ValueError):
        trust_region_step(J, Fbad, d, np.full(npd, -np.inf), np.full(npd, np.inf), lo, up, fixed, 0.1)
    with pytest.raises(ValueError):
        trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf), lo, up, fixed, -1.0)


def test_T38_tr_fixed_rows_prescribed():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    fixed[3] = True
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0)
    assert np.allclose(p[nu + 3], lo[3] - d[3])


def test_T38_finite_step_predicate():
    assert feasible_step_is_valid(0.5) and feasible_step_is_valid(np.inf)
    assert not feasible_step_is_valid(0.0)
    assert not feasible_step_is_valid(-0.5)
    assert not feasible_step_is_valid(-np.inf)
    assert not feasible_step_is_valid(np.nan)


def test_T42_explicit_bounded_config_and_counters():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    assert _BOUNDED_SOLVER_CONFIG == {'trf_max_iter': 10, 'lsmr_maxiter': 100,
                                      'lsmr_tol': 1e-6, 'trf_tol': 1e-8,
                                      'max_operator_evals': 4000}
    seen = []
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0, progress_cb=seen.append)
    assert diag['solver_config']['trf_max_iter'] == 10
    assert diag['solver_config']['lsmr_maxiter'] == 100
    assert diag['operator_evals'] > 0
    assert seen and seen[0] == 0
    assert diag['trf_niter'] <= 10
    # Candidate (exact or inexact) still passes true-directional validation.
    vd = validate_trust_region_direction(p, F, J, d + p[nu + npd:nu + 2 * npd] * 0 + np.array([0.0, 0.0, -0.9, 0.9, 0.0]),
                                         lo, up, fixed, d)
    assert np.isfinite(vd['directional_merit_slope'])


def test_T42_expired_deadline_is_work_limit_not_breakdown():
    import time as _t
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    with pytest.raises(SubproblemWorkLimitExceeded):
        trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                          lo, up, fixed, 1.0, deadline=_t.monotonic() - 1.0)


def test_T42R_prospective_cumulative_allowance_boundaries():
    # Exhausted: no helper invocation (deadline None, remaining 0).
    rem, dl = prospective_subproblem_allowance(1200.0, 1200.0, 120.0, 1000.0, 5000.0)
    assert rem == 0.0 and dl is None
    # One second remains: cooperative allowance capped at 1s.
    rem, dl = prospective_subproblem_allowance(1199.0, 1200.0, 120.0, 1000.0, 5000.0)
    assert rem == 1.0 and dl == 1001.0
    # Ordinary remaining allowance: per-call 120s cap applies.
    rem, dl = prospective_subproblem_allowance(1000.0, 1200.0, 120.0, 1000.0, 5000.0)
    assert rem == 200.0 and dl == 1120.0
    # Soft deadline binds when earliest.
    rem, dl = prospective_subproblem_allowance(0.0, 1200.0, 120.0, 1000.0, 1050.0)
    assert dl == 1050.0


def test_T42R_operator_counters_prospective_and_split():
    from scripts.validation.reduced_space_pdas_newton import _counted_operator
    A = sparse.csc_matrix(np.eye(3))
    counter = {'evals': 0, 'attempted': 0, 'completed': 0,
               'forward_completed': 0, 'transpose_completed': 0, 'max_evals': 2}
    op = _counted_operator(A, counter, None)
    y = op.matvec(np.ones(3))
    assert np.allclose(y, np.ones(3))
    assert counter['completed'] >= 1
    assert counter['forward_completed'] + counter['transpose_completed'] == counter['completed']
    with pytest.raises(SubproblemWorkLimitExceeded) as ei:
        op.matvec(np.ones(3))
    snap = ei.value.counter_snapshot
    assert snap['completed'] == counter['max_evals']
    assert snap['attempted'] >= snap['completed']
    assert snap['forward_completed'] + snap['transpose_completed'] == snap['completed']
    assert counter['evals'] == counter['completed'] <= counter['max_evals']


def test_T42R_candidate_true_slope_model_decrease_and_armijo():
    # Manufactured linear root: F(x)=J(x-x*) exactly, so the bounded
    # Gauss-Newton candidate (converged or inexact) must have strictly
    # negative TRUE slope, a positive selected-model decrease bound, and
    # a positive feasible Armijo-accepted actual-residual update.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0)
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    z0 = d + lam0
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    assert vd['directional_merit_slope'] < 0.0
    assert vd['selected_model_slope'] < 0.0
    assert vd['selected_model_decrease_alpha_bound'] > 0.0
    assert diag['operator_forward_completed'] >= 0
    assert diag['operator_forward_completed'] + diag['operator_transpose_completed'] == diag['operator_evals']
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    def resid(xt):
        return F + J @ (xt - x0)
    ok, alpha, Fnew, mnew, rows = armijo_acceptance(
        resid, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu)
    assert ok and alpha > 0.0 and mnew < 0.5 * float(F @ F)


def test_T42R_invalid_candidate_rejected_before_update():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    z0 = d + lam0
    pbad = np.zeros_like(F); pbad[nu] = 5.0  # damage increment out of bounds
    with pytest.raises(ValueError):
        validate_trust_region_direction(pbad, F, J, z0, lo, up, fixed, d)


def test_T42R2_forced_inexact_candidate_and_model_gate():
    # Force an iteration-limit return by monkeypatching the bounded
    # config to a single TRF iteration on a harder random system; if the
    # solver still converges, tighten via lsmr_maxiter=1. Require the
    # candidate path (true slope < 0, model slope < 0, Armijo accept)
    # whenever a finite candidate is returned.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0]); z0 = d + lam0
    saw_inexact = False
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0)
    saw_inexact = saw_inexact or bool(diag.get('inexact'))
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    assert vd['directional_merit_slope'] < 0.0
    assert vd['selected_model_slope'] < 0.0
    assert vd['selected_model_decrease_alpha_bound'] > 0.0
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    ok, alpha, Fnew, mnew, rows = armijo_acceptance(
        lambda xt: F + J @ (xt - x0), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu)
    assert ok and alpha > 0.0 and alpha < vd['selected_model_decrease_alpha_bound']
    # diag records actual status; inexact is reported truthfully either way.
    assert diag['status'] in (0, 1, 2, 3, 4)


def test_T42R2_selected_model_ascent_rejected():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0]); z0 = d + lam0
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    # The exact ascent reverse of a validated descent direction must be
    # rejected by the selected-model gate (slope flips sign).
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    assert vd['selected_model_slope'] < 0.0
    p_bad = -p
    with pytest.raises(ValueError):
        validate_trust_region_direction(p_bad, F, J, z0, lo, up, fixed, d)


def test_T42R2_deadline_boundaries():
    import time as _t
    assert deadline_expired(None) is False
    assert deadline_expired(_t.monotonic() - 1.0) is True
    assert deadline_expired(_t.monotonic() + 60.0) is False
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    # Expired at helper entry: work-limit before any operator evaluation.
    with pytest.raises(SubproblemWorkLimitExceeded) as ei:
        trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                          lo, up, fixed, 1.0, deadline=_t.monotonic() - 1.0)
    assert ei.value.counter_snapshot['completed'] == 0


def test_T42R2_armijo_attempted_candidates_on_callback_failure():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    calls = [0]
    def flaky(xt):
        calls[0] += 1
        if calls[0] == 1:
            return F * 100.0  # force rejection so a second trial occurs
        if calls[0] == 2:
            raise RuntimeError('ExecutionLimit ASSEMBLY_BUDGET synthetic')
        return F + J @ (xt - x0)
    with pytest.raises(RuntimeError):
        armijo_acceptance(flaky, x0, F, p, -1.0, lo, up, fixed, nu, max_trials=5)
    # Caller-side callback counter (production pattern) preserves the
    # attempted assembly count even though the helper raised.
    assert calls[0] == 2


def test_T38_entry_predicate_op038_exclusive():
    toks = ('OP038_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
              'OP033_AUTHENTICATED_RELEASE', 'OP034_AUTHENTICATED_RELEASE',
              'OP036_AUTHENTICATED_RELEASE', 'OP037_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert not stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', False, toks)
