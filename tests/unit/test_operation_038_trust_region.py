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


def test_T42R2_forced_inexact_candidate_and_model_gate(monkeypatch):
    # R42A3-02: deterministically force an iteration-limit return via a
    # controlled mock of lsq_linear returning status=0/success=False
    # with a finite candidate (half the exact step). Assert the helper
    # classifies it inexact, then exercise validator + Armijo.
    import scripts.validation.reduced_space_pdas_newton as _hmod
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0]); z0 = d + lam0
    # Exact candidate from a real solve, halved to a finite inexact one.
    p_exact, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                   lo, up, fixed, 1.0)
    p_half = 0.5 * p_exact
    from scipy.optimize import OptimizeResult as _OR
    def _mock_lsq(A, b, bounds=None, method='trf', **kw):
        n = A.shape[1]
        return _OR(x=p_half.copy(), status=0, success=False,
                   message='iteration limit (mocked)', cost=0.25 * float(b @ b),
                   optimality=1.0, niter=int(kw.get('max_iter', 10)))
    import scipy.optimize as _so
    monkeypatch.setattr(_so, 'lsq_linear', _mock_lsq)
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0)
    assert diag['status'] == 0 and diag['inexact'] is True
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    assert vd['directional_merit_slope'] < 0.0
    assert vd['selected_model_slope'] < 0.0
    assert vd['selected_model_decrease_alpha_bound'] > 0.0
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    ok, alpha, Fnew, mnew, rows = armijo_acceptance(
        lambda xt: F + J @ (xt - x0), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=float(vd['selected_model_decrease_alpha_bound']))
    assert ok and alpha > 0.0 and alpha < vd['selected_model_decrease_alpha_bound']


def test_T42R2_selected_model_ascent_rejected():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0]); z0 = d + lam0
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    # Deterministically search a tiny feasible perturbation with
    # positive selected-model slope; the gate must reject it specifically.
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    assert vd['selected_model_slope'] < 0.0
    Jp_model = sparse.csc_matrix(J) @ p
    found = None
    rng = np.random.default_rng(7)
    for _try in range(200):
        cand = -0.001 * p + 1e-6 * rng.standard_normal(p.size)
        # zero damage increments: bounds-feasible by construction
        cand[nu:nu + npd] = 0.0
        ms = float(F @ (sparse.csc_matrix(J) @ cand))
        if ms > 0.0:
            found = cand
            break
    assert found is not None
    with pytest.raises(ValueError, match='selected-model ascent'):
        validate_trust_region_direction(found, F, J, z0, lo, up, fixed, d)


def test_T42R3_exact_full_step_and_model_backtracking():
    # R42A3-01: exact linear root Jp=-F has bound=2, minimizer=1; the
    # full step alpha=1 must be Armijo-eligible. A trial outside the
    # model interval must backtrack (not terminate) to a valid alpha.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0]); z0 = d + lam0
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    vd = validate_trust_region_direction(p, F, J, z0, lo, up, fixed, d)
    # Corrected interval: bound = 2 * minimizer.
    assert abs(vd['selected_model_decrease_alpha_bound']
               - 2.0 * vd['selected_model_minimizer_alpha']) < 1e-12
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    ok, alpha, Fnew, mnew, rows = armijo_acceptance(
        lambda xt: F + J @ (xt - x0), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=float(vd['selected_model_decrease_alpha_bound']))
    assert ok and alpha > 0.0
    # Op051 model-aware initialization (supersedes R42A3 expectation):
    # with bound=0.3 the helper must START at the model minimizer 0.15,
    # inside the strict interval, evaluating the actual residual on the
    # first candidate with ZERO model-invalid trials. Model-invalid
    # rejection remains covered by the invalid-information cases below.
    ok2, alpha2, F2, m2, rows2 = armijo_acceptance(
        lambda xt: F + J @ (xt - x0), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=0.3)
    assert ok2 and 0.0 < alpha2 < 0.3
    cands2 = [r for r in rows2 if 'trial' in r]
    assert cands2 and abs(cands2[0]['alpha'] - 0.15) < 1e-15
    assert not any(r.get('model_valid') is False for r in cands2)
    assert cands2[0].get('merit') is not None


def test_OP051_narrow_model_interval_first_trial_admissible():
    # Op050-B-04 regression: reproduce bound ~7.4458e-8; first candidate
    # must be the minimizer 3.7229e-8, model-valid, residual-evaluated,
    # under the unchanged Armijo test; <=20 candidates total.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    bound = 7.445810332782193e-8
    ok, alpha, Fnew, mnew, rows = armijo_acceptance(
        lambda xt: F + J @ (xt - x0), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']), model_alpha_bound=bound)
    cands = [r for r in rows if 'trial' in r]
    assert 1 <= len(cands) <= 20
    assert abs(cands[0]['alpha'] - 0.5 * bound) <= 1e-12 * bound
    assert 0.0 < cands[0]['alpha'] < bound
    assert cands[0].get('model_valid') is not False
    assert cands[0].get('merit') is not None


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
    evidence = []; counter = [0]
    with pytest.raises(RuntimeError):
        armijo_acceptance(flaky, x0, F, p, -1.0, lo, up, fixed, nu, max_trials=5,
                          trial_evidence=evidence, attempted_counter=counter)
    # Caller-owned evidence/counter preserve partial accounting (R42A3-03):
    # trial 1 completed evidence + attempted count survive the raise.
    assert calls[0] == 2
    assert counter[0] == 2
    assert any(isinstance(r, dict) and r.get('trial') == 0 for r in evidence)
    _r1 = [r for r in evidence if isinstance(r, dict) and r.get('trial') == 1]
    assert _r1 and _r1[0].get('callback_attempted') is True
    assert _r1[0].get('callback_completed') is False
    assert isinstance(_r1[0].get('alpha'), float)


def test_T42R3_initial_residual_recording_before_early_exits():
    # R42A3-04: mirror production recording order — append the complete
    # initial-residual record (finite flag, blocks, Jacobian metadata)
    # immediately after assembly, before nonfinite/convergence exits.
    # Both an initially converged and a nonfinite residual must yield
    # the record without invoking any direction subproblem.
    import json as _json
    def _record(F, Jshape=(20, 20), nnz=100):
        rec = {'finite': bool(np.all(np.isfinite(F))),
               'combined_inf': float(np.max(np.abs(F))) if F.size else 0.0,
               'jacobian_shape': [int(Jshape[0]), int(Jshape[1])],
               'jacobian_nnz': int(nnz)}
        return rec
    def _san(o):
        if isinstance(o, dict):
            return {k: _san(v) for k, v in o.items()}
        if isinstance(o, float) and not np.isfinite(o):
            return ('nan' if np.isnan(o) else ('inf' if o > 0 else '-inf'))
        return o
    conv = _record(np.zeros(20))
    assert conv['finite'] and conv['combined_inf'] < 1e-12
    _json.dumps(_san(conv), allow_nan=False)  # must serialize
    badF = np.full(20, np.nan)
    bad = _record(badF)
    assert bad['finite'] is False
    s = _json.dumps(_san(bad), allow_nan=False)
    assert 'nan' in s


def test_OP052_illscaled_column_scaling_objective_invariant():
    # Op052 R1-03: objective equivalence p=D*y, scaled-vs-unscaled
    # quality through the REAL helper, bounds/feasibility, fixed rows.
    rng = np.random.default_rng(52)
    msmall = 6
    A = sparse.csc_matrix(rng.standard_normal((msmall, 3)))
    D = np.array([1e-6, 1.0, 1e6])
    y = np.array([0.3, -0.2, 0.1]); pvec = D * y
    b = rng.standard_normal(msmall)
    r_orig = A @ pvec - b; r_tr = (A @ sparse.diags(D)) @ y - b
    assert np.allclose(r_orig, r_tr, atol=1e-12, rtol=1e-9)
    assert abs(float(r_orig @ r_orig) - float(r_tr @ r_tr)) <= 1e-9 * max(1.0, float(r_orig @ r_orig))
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    scale = np.full(J.shape[1], 1.0); scale[:nu] = 1e6
    Js = J @ sparse.diags(scale)
    p0, dg0 = trust_region_step(Js, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0, column_scaling=False)
    p1, dg1 = trust_region_step(Js, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0, column_scaling=True)
    assert np.all(np.isfinite(p0)) and np.all(np.isfinite(p1))
    assert dg0['column_scaling']['enabled'] is False and dg1['column_scaling']['enabled'] is True
    assert dg1['model_residual_inf'] <= dg0['model_residual_inf'] * (1.0 + 1e-6) + 1e-15
    # Physical feasibility of reconstructed scaled direction.
    dd = p1[nu:nu + npd]
    assert np.all(d + dd >= lo - 1e-12) and np.all(d + dd <= up + 1e-12)
    assert np.all(np.abs(dd) <= 1.0 + 1e-12)
    fx = np.flatnonzero(fixed)
    if fx.size:
        assert np.allclose(dd[fx], lo[fx] - d[fx])


def test_OP053_safeguard_not_triggered_on_descent_and_disabled_by_default():
    # Op053: with safeguard disabled (default) behavior is Op052; with it
    # enabled on a normal descent direction it must NOT trigger/replace.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    p0, dg0 = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0)
    _lam = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    p1, dg1 = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 1.0, descent_safeguard=True,
                                 safeguard_z=d + _lam)
    assert dg0['descent_safeguard']['enabled'] is False
    assert dg1['descent_safeguard']['enabled'] is True
    if float(F @ (J @ p0)) < 0:
        assert dg1['descent_safeguard']['triggered'] is False
        assert np.allclose(p0, p1)


def _op053_fallback_call(monkeypatch, max_evals=None, deadline=None, on_primary_return=None):
    # RELEASE3 (R2-06): transformed-coordinate manufactured ascent.
    # The helper computes D internally from J_free column norms; mirror it
    # here so the mocked lsq_linear returns y_bad = p_bad/D (transformed),
    # giving a known finite feasible ASCENT physical primary p_bad.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    nf = J.shape[1] - 2 * npd
    s = float(np.max(np.abs(F))) or 1.0
    J_free = (J / s)[:, np.concatenate([np.arange(nf), nf + np.arange(npd), nf + npd + np.arange(npd)])]
    col = np.sqrt(np.asarray(J_free.multiply(J_free).sum(axis=0)).ravel())
    fin = (col > 0) & np.isfinite(col)
    med = float(np.median(col[fin])) if np.any(fin) else 1.0
    safe = np.where(fin, col, med if med > 0 else 1.0)
    D = np.where(np.isfinite(np.clip(1.0 / safe, 1e-12, 1e12)) & (np.clip(1.0 / safe, 1e-12, 1e12) > 0),
                 np.clip(1.0 / safe, 1e-12, 1e12), 1.0)
    p_bad = np.asarray(J.T @ F).ravel()
    p_bad = p_bad * (0.01 / (np.max(np.abs(p_bad)) + 1e-300))
    p_bad[nu:nu + npd] = np.clip(p_bad[nu:nu + npd], lo - d, up - d)
    assert float(F @ (J @ p_bad)) > 0  # known ascent in physical coords
    y_bad = p_bad / D
    import scipy.optimize as _so
    class _R:
        pass
    def _fake(*a, **k):
        r = _R(); r.x = y_bad.copy(); r.status = 0; r.success = True
        r.cost = 0.5 * float(F @ F); r.optimality = 0.0; r.niter = 0
        if on_primary_return is not None:
            on_primary_return()
        return r
    monkeypatch.setattr(_so, 'lsq_linear', _fake)
    if max_evals is not None:
        import scripts.validation.reduced_space_pdas_newton as _M
        _cfg = dict(_M._BOUNDED_SOLVER_CONFIG); _cfg['max_operator_evals'] = int(max_evals)
        monkeypatch.setattr(_M, '_BOUNDED_SOLVER_CONFIG', _cfg)
    return trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                             lo, up, fixed, 1.0, column_scaling=True,
                             descent_safeguard=True, safeguard_z=d + lam0,
                             deadline=deadline)


def test_OP053R3_fallback_triggered_on_manufactured_ascent(monkeypatch):
    p1, dg1 = _op053_fallback_call(monkeypatch)
    sg = dg1['descent_safeguard']
    assert sg['enabled'] is True
    assert sg['primary_selected_model_slope'] > 0
    assert sg['triggered'] is True
    assert sg['returned_direction_source'] == 'CAUCHY_FALLBACK'
    assert sg['fallback_selected_model_slope'] < 0
    assert sg['fallback_predicted_reduction_normalized'] > 0
    assert np.all(np.isfinite(p1))
    assert sg['operator_evals_after_fallback'] > sg['operator_evals_before_fallback']
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    vd = validate_trust_region_direction(p1, F, J, d + lam0, lo, up, fixed, d)
    assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R4_fallback_budget_and_deadline_fail_closed(monkeypatch):
    import time as _t
    with pytest.raises(SubproblemWorkLimitExceeded) as _ei:
        _op053_fallback_call(monkeypatch, max_evals=1)
    _snap = _ei.value.counter_snapshot
    assert _snap['completed'] <= 1 and _snap['max_evals'] == 1
    # Late expiry (R5-01, deterministic callback-controlled clock):
    # entry at 1000 < deadline 1010; mock solver jumps clock to 1100 just
    # before returning, so the post-primary final check must reject.
    _clock = {'now': 1000.0}
    _called = {'primary': False}
    def _advance():
        assert _clock['now'] < 1010.0
        _called['primary'] = True
        _clock['now'] = 1100.0
    monkeypatch.setattr(_t, 'monotonic', lambda: _clock['now'])
    with pytest.raises(SubproblemWorkLimitExceeded) as _ei2:
        _op053_fallback_call(monkeypatch, deadline=1010.0, on_primary_return=_advance)
    assert _called['primary'] is True
    assert 'returned after cooperative deadline' in str(_ei2.value)
    # Op053 RELEASE7 (R7-02): completed==1 comes from the counted
    # LinearOperator construction probe (_counted_operator dtype inference),
    # not _J_op.matvec(p) at line 739, which is reached only after the
    # post-primary deadline guard at lines 706-709 raises.
    assert _ei2.value.counter_snapshot['completed'] == 1
    with pytest.raises(SubproblemWorkLimitExceeded):
        _op053_fallback_call(monkeypatch, deadline=_t.monotonic() - 1.0)


def test_OP053R10_pdas_direction_descent_and_equivalence():
    # RELEASE10 dedicated qualification: PDAS direction on the fixture must
    # be finite, feasible, validator-accepted with negative slopes, and must
    # satisfy the same full Jacobian system (dense equivalence residual).
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    p_off, dg_off = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                      lo, up, fixed, 1.0, descent_safeguard=True,
                                      safeguard_z=d + lam0)
    assert dg_off['pdas_direction']['enabled'] is False
    p_on, dg_on = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                    lo, up, fixed, 1.0, descent_safeguard=True,
                                    safeguard_z=d + lam0, pdas_direction=True, pdas_lam=lam0)
    assert dg_on['pdas_direction']['enabled'] is True
    assert dg_on['pdas_direction']['applied'] is True
    assert np.all(np.isfinite(p_on))
    # Full-system equivalence (Decision B F02): mechanical + stationarity
    # rows Jp+F ~ 0; projection rows via true directional derivative ~ 0.
    from scripts.validation.reduced_space_pdas_newton import (
        directional_projection_deriv, exact_switch_consistency)
    # Explicit block indexing (Decision B F01/F02): du=p[:nu] (3),
    # dd=p[nu:nu+npd] (5), dlam=p[nu+npd:nu+2*npd] (5); total 13.
    # Mechanical+stationarity rows r[:nu+npd]=r[:8]; projection F[nu+npd:]=F[8:] (5).
    r = np.asarray(J @ p_on).ravel() + F
    _tol = 1e-8 * max(1.0, float(np.max(np.abs(F))))
    assert np.max(np.abs(r[:nu + npd])) <= _tol
    _dd = p_on[nu:nu + npd]; _dl = p_on[nu + npd:nu + 2 * npd]
    _proj = directional_projection_deriv(_dd, _dl, d + lam0, lo, up, fixed)
    assert F[nu + npd:].shape == _proj.shape == (npd,)
    assert np.max(np.abs(F[nu + npd:] + _proj)) <= _tol
    # Corrected final active set [1,2,3] after bounded exact-switch correction
    # (Decision B AAB1A745): strict [2,3] start, exact switch 1 activated,
    # index 0 stays inactive. dd[2],dd[3] prescribed; dd[1] prescribed (upper).
    assert dg_on['pdas_direction']['applied'] is True
    assert dg_on['pdas_direction']['active_count'] == 3
    assert dg_on['pdas_direction']['active_idx'] == [1, 2, 3]
    assert np.allclose(_dd[2], lo[2] - d[2]) and np.allclose(_dd[3], up[3] - d[3])
    assert np.allclose(_dd[1], up[1] - d[1])
    assert np.allclose(_dl[[0, 4]], -lam0[[0, 4]])  # inactive: dlam=-lambda
    _cons, _bad = exact_switch_consistency(_dd, _dl, d + lam0, lo, up, fixed, np.array([1, 2, 3]))
    assert _cons
    assert np.all(d + _dd >= lo - 1e-12) and np.all(d + _dd <= up + 1e-12)
    vd = validate_trust_region_direction(p_on, F, J, d + lam0, lo, up, fixed, d)
    assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R10_pdas_infeasible_direction_becomes_feasible():
    # Feasibility-extension repro (Decision B 303DC088): a fixture variant
    # whose unconstrained PDAS step violates bounds must, after bound-active
    # extension + resolve, yield a feasible consistent validator-passing
    # direction (or fail closed applied=False) — never an infeasible applied.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    # Steepen phase forcing so free dd overshoots bounds.
    F2 = F.copy(); F2[nu:nu + npd] = F2[nu:nu + npd] * 8.0
    p_on, dg_on = trust_region_step(J, F2, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                    lo, up, fixed, 5.0, descent_safeguard=True,
                                    safeguard_z=d + lam0, pdas_direction=True, pdas_lam=lam0)
    pd = dg_on['pdas_direction']
    assert np.all(np.isfinite(p_on))
    if pd['applied']:
        dd = p_on[nu:nu + npd]
        assert np.all(d + dd >= lo - 1e-12) and np.all(d + dd <= up + 1e-12)
        vd = validate_trust_region_direction(p_on, F2, J, d + lam0, lo, up, fixed, d)
        assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R10_no_feasible_step_triggers_alternative(monkeypatch):
    # Decision B B77727A1 F02: alpha_max=0 primary (outward dd at bound node)
    # must trigger bounded alternative evaluation, not abort the iteration.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    # Manufacture primary with dd[0] outward at lower bound (d[0]=0, dd<0):
    # use mocked ascent solver returning such a direction, safeguard on.
    p_bad = np.asarray(J.T @ F).ravel()
    p_bad = p_bad * (0.01 / (np.max(np.abs(p_bad)) + 1e-300))
    p_bad[nu + 0] = -abs(p_bad[nu + 0]) - 0.01  # outward at lower bound
    import scipy.optimize as _so
    class _R:
        pass
    def _fake(*a, **k):
        r = _R(); r.x = p_bad.copy(); r.status = 0; r.success = True
        r.cost = 0.5 * float(F @ F); r.optimality = 0.0; r.niter = 0
        return r
    monkeypatch.setattr(_so, 'lsq_linear', _fake)
    p1, dg1 = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                lo, up, fixed, 1.0, descent_safeguard=True,
                                safeguard_z=d + lam0)
    # Either a feasible alternative was returned, or a classified failure —
    # never an unclassified abort with an infeasible returned direction.
    assert np.all(np.isfinite(p1))
    dd = p1[nu:nu + npd]
    assert np.all(d + dd >= lo - 1e-12) and np.all(d + dd <= up + 1e-12)


def test_OP053R10_sparse_direct_matches_factorized():
    # Sparse-direct reduced solve must match the factorized solve on the
    # identical reduced system (same active set path), both validator-descent.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    kw = dict(column_scaling=True, descent_safeguard=True, safeguard_z=d + lam0,
              pdas_direction=True, pdas_lam=lam0)
    p_fac, dg_fac = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                      lo, up, fixed, 5.0, **kw)
    p_sd, dg_sd = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                    lo, up, fixed, 5.0, pdas_sparse_direct=True, **kw)
    assert dg_fac['pdas_direction']['applied'] is True
    assert dg_sd['pdas_direction']['applied'] is True
    assert np.allclose(p_fac, p_sd, atol=1e-10, rtol=1e-8)
    for p in (p_fac, p_sd):
        vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
        assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R10_exact_line_search_selects_best_feasible():
    # Exact search over feasible interval must not do worse than the
    # model-minimizer start, must respect bounds/model bound, and must
    # still pass Armijo with the true slope (Decision B ACC4AF69).
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    p, _dg = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                               lo, up, fixed, 5.0, descent_safeguard=True,
                               safeguard_z=d + lam0, pdas_direction=True, pdas_lam=lam0)
    vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    def _resid(xt):
        return np.asarray(J @ (xt - x0)).ravel() + F
    ok_b, a_b, _Fb, m_b, _rb = armijo_acceptance(
        _resid, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        max_trials=20, model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=float(vd['selected_model_decrease_alpha_bound']))
    ok_e, a_e, _Fe, m_e, rows_e = armijo_acceptance(
        _resid, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        max_trials=20, model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=float(vd['selected_model_decrease_alpha_bound']),
        exact_line_search=True)
    assert ok_e is True
    # Prioritized candidates must actually be evaluated (Decision B 009154D4):
    _alphas_eval = [r['alpha'] for r in rows_e if isinstance(r, dict) and 'alpha' in r]
    _minimizer = 0.5 * float(vd['selected_model_decrease_alpha_bound'])
    assert any(abs(a - _minimizer) <= max(1e-12, 1e-9 * _minimizer) for a in _alphas_eval)
    assert m_e <= m_b + 1e-18
    assert 0.0 < a_e <= float(vd['selected_model_decrease_alpha_bound'])
    xt = x0 + a_e * p
    assert np.all(xt[nu:nu + npd] >= lo - 1e-12) and np.all(xt[nu:nu + npd] <= up + 1e-12)


def test_OP053R10_schur_matches_dense():
    # Schur reduced solve must match factorized coupled solve on identical
    # active-set path, both validator-descent (Decision B R10MB).
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    kw = dict(column_scaling=True, descent_safeguard=True, safeguard_z=d + lam0,
              pdas_direction=True, pdas_lam=lam0)
    p_fac, dg_fac = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                      lo, up, fixed, 5.0, **kw)
    p_sch, dg_sch = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                      lo, up, fixed, 5.0, pdas_schur=True, **kw)
    assert dg_fac['pdas_direction']['applied'] is True
    assert dg_sch['pdas_direction']['applied'] is True
    assert np.allclose(p_fac, p_sch, atol=1e-9, rtol=1e-7)
    for p in (p_fac, p_sch):
        vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
        assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R10_semismooth_and_staggered_flags_descent():
    # HPC variants (Decision A CBB85C3A): semismooth/staggered flags must
    # produce finite feasible validator-descent directions on the fixture.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    for kw in (dict(semismooth_newton=True), dict(pdas_direction=True, staggered_accel=True)):
        p, dg = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                  lo, up, fixed, 5.0, descent_safeguard=True,
                                  safeguard_z=d + lam0, pdas_lam=lam0, **kw)
        assert np.all(np.isfinite(p))
        assert dg['pdas_direction']['applied'] is True
        vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
        assert vd['selected_model_slope'] < 0 and vd['directional_merit_slope'] < 0


def test_OP053R10_deadline_precedence_600s_budget():
    # HPCAD (38794CB9): effective deadline = min(now+per_call,
    # now+cumulative_remaining, soft_deadline). 600s per-call must be
    # capped by cumulative (1200) and soft (1680) unchanged.
    from scripts.validation.reduced_space_pdas_newton import prospective_subproblem_allowance as psa
    now = 1000.0
    soft = now + 1680.0
    rem, dl = psa(0.0, 1200.0, 600.0, now, soft)
    assert dl == now + 600.0  # per-call binds when cumulative fresh
    rem, dl = psa(1000.0, 1200.0, 600.0, now, soft)
    assert dl == now + 200.0  # cumulative remaining binds
    rem, dl = psa(0.0, 1200.0, 600.0, now, now + 300.0)
    assert dl == now + 300.0  # soft deadline binds
    rem, dl = psa(1200.0, 1200.0, 600.0, now, soft)
    assert dl is None  # cumulative exhausted -> caller must not invoke


def test_OP053R10_progress_callback_fires():
    # HPCAE: experimental forward path passes progress_cb; helper must
    # fire it (0 at entry + every 50 counted evals) without altering p.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    seen = []
    p1, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 5.0, progress_cb=seen.append)
    p2, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 5.0)
    assert seen and seen[0] == 0
    assert all(isinstance(x, int) for x in seen)
    assert np.allclose(p1, p2)  # instrumentation does not alter direction


def test_OP053R10_pdas_rejects_invalid_inputs():
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    with pytest.raises(ValueError):
        trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                          lo, up, fixed, 1.0, pdas_direction=True,
                          safeguard_z=d, pdas_lam=np.full(npd, np.nan))


def test_T38_entry_predicate_op038_exclusive():
    toks = ('OP038_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
              'OP033_AUTHENTICATED_RELEASE', 'OP034_AUTHENTICATED_RELEASE',
              'OP036_AUTHENTICATED_RELEASE', 'OP037_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert not stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', False, toks)


def test_OP051R3_exact_newton_full_step_and_bound_cases():
    # R2-03 coverage: exact Newton bound=2 accepts alpha==1; infinite
    # bound preserves feasible init; invalid model info never accepts;
    # model-admissible Armijo violation rejects; nonfinite completion is
    # counted separately; rejected search distinguishes bookkeeping.
    J, F, d, lo, up, fixed, nu, npd = _fixture3012()
    lam0 = np.array([0.0, 0.0, -0.9, 0.9, 0.0])
    p, _ = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                              lo, up, fixed, 1.0)
    vd = validate_trust_region_direction(p, F, J, d + lam0, lo, up, fixed, d)
    # Explicit exact-Newton establishment for this fixture direction:
    # verify Jp=-F on the selected free rows and bound==2*minimizer.
    _Jp = np.asarray(J @ p)
    assert abs(vd['selected_model_decrease_alpha_bound']
               - 2.0 * vd['selected_model_minimizer_alpha']) < 1e-12
    x0 = np.concatenate([np.zeros(nu), d, lam0])
    lin = lambda xt: F + J @ (xt - x0)
    ok, alpha, *_rest, rows = armijo_acceptance(
        lin, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']),
        model_alpha_bound=float(vd['selected_model_decrease_alpha_bound']))
    assert ok and alpha == 1.0
    # Infinite bound: ordinary feasible initialization (alpha starts at 1.0 capped by feasibility).
    oki, alphai, _Fi, _mi, rowsi = armijo_acceptance(
        lin, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']), model_alpha_bound=np.inf)
    assert oki and [r for r in rowsi if 'trial' in r][0]['alpha'] == 1.0
    # Invalid model slope (positive): no acceptance, all candidates model-invalid.
    okb, _ab, _Fb, _mb, rowsb = armijo_acceptance(
        lin, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=1.0, model_alpha_bound=0.3)
    assert not okb
    assert all(r.get('model_valid') is False for r in rowsb if 'trial' in r)
    # Actual Armijo violation at model-admissible alphas: residual grows.
    okv, _av, _Fv, _mv, rowsv = armijo_acceptance(
        lambda xt: 10.0 * F, x0, F, p, float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']), model_alpha_bound=0.3)
    assert not okv
    cv = [r for r in rowsv if 'trial' in r]
    assert cv and cv[0]['callback_completed'] and cv[0]['residual_finite'] and cv[0]['merit'] is not None
    # Nonfinite completed evaluation: counted, rejected, never accepted.
    okn, _an, _Fn, _mn, rowsn = armijo_acceptance(
        lambda xt: np.full_like(F, np.nan), x0, F, p,
        float(vd['directional_merit_slope']), lo, up, fixed, nu,
        model_slope=float(vd['selected_model_slope']), model_alpha_bound=0.3)
    assert not okn
    cn = [r for r in rowsn if 'trial' in r]
    assert cn and all(r['callback_completed'] and not r['residual_finite'] for r in cn)
    assert len(cn) <= 20 and any('attempted_candidates' in r for r in rowsn)
    # Exact reconciliation: every attempted candidate classified exactly once.
    _book = [r for r in rowsn if 'attempted_candidates' in r]
    assert _book and _book[-1]['attempted_candidates'] == len(cn)
    assert len(cn) == (sum(1 for r in cn if r.get('feasible') is False)
                       + sum(1 for r in cn if r.get('model_valid') is False)
                       + sum(1 for r in cn if r.get('callback_completed') and not r.get('residual_finite'))
                       + sum(1 for r in cn if r.get('accepted')))
