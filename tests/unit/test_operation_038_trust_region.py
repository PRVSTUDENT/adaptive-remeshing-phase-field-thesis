"""Operation 038 synthetic qualification: trust-region Gauss-Newton step.

Exercises ACTUAL production helper trust_region_step. Synthetic only.
"""
import numpy as np
import pytest
from scipy import sparse

from scripts.validation.reduced_space_pdas_newton import (
    trust_region_step, feasible_step_length, feasible_step_is_valid,
    stage_c_entry_authorized, validate_trust_region_direction,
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


def test_T38_entry_predicate_op038_exclusive():
    toks = ('OP038_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
              'OP033_AUTHENTICATED_RELEASE', 'OP034_AUTHENTICATED_RELEASE',
              'OP036_AUTHENTICATED_RELEASE', 'OP037_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert not stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', False, toks)
