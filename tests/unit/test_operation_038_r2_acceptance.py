"""Operation 038-R2 synthetic qualification: actual-residual acceptance.

Self-consistent coupled residual with known root; production TR +
validator + shared Armijo helpers exercised end-to-end. Synthetic only.
"""
import numpy as np
import pytest
from scipy import sparse

from scripts.validation.coupled_newton_derivative_verification import projection_classify
from scripts.validation.reduced_space_pdas_newton import (
    trust_region_step, validate_trust_region_direction, armijo_acceptance,
    feasible_step_is_valid, stage_c_entry_authorized)


def _system():
    rng = np.random.default_rng(42)
    nu, npd = 3, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.5)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    lo = np.zeros(npd); up = np.ones(npd)
    fixed = np.zeros(npd, bool); fixed[4] = True
    ustar = np.array([0.1, -0.2, 0.3])
    dstar = np.array([0.0, 1.0, 0.4, 0.6, 0.0])
    lamstar = np.zeros(npd)
    bu = Kuu @ ustar + Kud @ dstar
    bd = Kdu @ ustar + Kdd @ dstar

    def resid(x):
        u = x[:nu]; d = x[nu:nu + npd]; lam = x[nu + npd:]
        return np.concatenate([Kuu @ u + Kud @ d - bu,
                               Kdu @ u + Kdd @ d + lam - bd,
                               np.clip(d + lam, lo, up) - d])

    def jac(x):
        d = x[nu:nu + npd]; lam = x[nu + npd:]; z = d + lam
        br = projection_classify(z, lo, up, fixed, exact_tol=0.0)
        Pd = np.where((br == 1) | (br == 2) | (br == 3), -1.0, 0.0)
        Pl = np.where(br == 0, 1.0, 0.0)
        J = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                         [Kdu, Kdd, sparse.eye(npd)],
                         [sparse.csr_matrix((npd, nu)), sparse.diags(Pd), sparse.diags(Pl)]], format='csc')
        return J, br

    pert = rng.standard_normal(nu + 2 * npd); pert[nu + 4] = 0.0; pert[nu + npd + 4] = 0.0
    xstar = np.concatenate([ustar, dstar, lamstar])
    x0 = xstar + 1e-10 * pert
    x0[nu + 4] = dstar[4]
    return resid, jac, x0, lo, up, fixed, nu, npd


def test_T38R2_self_consistent_accepted_convergence():
    resid, jac, x, lo, up, fixed, nu, npd = _system()
    F = resid(x)
    f0 = float(np.max(np.abs(F)))
    assert 1e-11 < f0 < 1e-9  # ~1e-10 physical scale
    accepted = 0
    for _it in range(30):
        J, _br = jac(x)
        p, _diag = trust_region_step(J, F, x[nu:nu + npd], np.full(npd, -np.inf),
                                      np.full(npd, np.inf), lo, up, fixed, 0.05, max_solves=100)
        z = x[nu:nu + npd] + x[nu + npd:]
        v = validate_trust_region_direction(p, F, J, z, lo, up, fixed, x[nu:nu + npd])
        assert v['directional_merit_slope'] < 0
        ok, alpha, Fnew, _m, _rows = armijo_acceptance(
            resid, x, F, p, v['directional_merit_slope'], lo, up, fixed, nu, max_trials=20)
        assert ok and alpha > 0
        x = x + alpha * p
        F = Fnew
        accepted += 1
        if float(np.max(np.abs(F))) < 1e-12:
            break
    assert float(np.max(np.abs(F))) < 1e-12
    assert accepted >= 1


def test_T38R2_rejects_bad_directions():
    resid, jac, x, lo, up, fixed, nu, npd = _system()
    F = resid(x)
    J, _br = jac(x)
    z = x[nu:nu + npd] + x[nu + npd:]
    with pytest.raises(ValueError):
        validate_trust_region_direction(np.full(J.shape[1], np.nan), F, J, z, lo, up, fixed, x[nu:nu + npd])
    # Ascent direction (negated descent) must fail the slope gate via helper semantics:
    p, _d = trust_region_step(J, F, x[nu:nu + npd], np.full(npd, -np.inf), np.full(npd, np.inf),
                               lo, up, fixed, 0.05, max_solves=100)
    v = validate_trust_region_direction(p, F, J, z, lo, up, fixed, x[nu:nu + npd])
    assert v['directional_merit_slope'] < 0
    with pytest.raises(ValueError):
        validate_trust_region_direction(-p, F, J, z, lo, up, fixed, x[nu:nu + npd])


def test_T38R2_entry_exclusive_and_step_predicate():
    toks = ('OP038_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP036_AUTHENTICATED_RELEASE',
              'OP037_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert feasible_step_is_valid(1.0) and feasible_step_is_valid(np.inf)
    assert not feasible_step_is_valid(np.nan) and not feasible_step_is_valid(-np.inf)
