"""Operation 038-R1 synthetic qualification: directional Gauss-Newton closure.

Exercises ACTUAL production helpers (trust_region_step + validator).
Genuinely synthetic only.
"""
import numpy as np
import pytest
from scipy import sparse

from scripts.validation.coupled_newton_derivative_verification import (
    projection_classify, projection_directional_derivative)
from scripts.validation.reduced_space_pdas_newton import (
    trust_region_step, validate_trust_region_direction,
    directional_projection_deriv, feasible_step_is_valid,
    stage_c_entry_authorized)


def _coupled(scale_seed=7, res_scale=1e-10):
    rng = np.random.default_rng(scale_seed)
    nu, npd = 3, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.5)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    lo = np.zeros(npd); up = np.ones(npd)
    xstar_d = np.array([0.0, 1.0, 0.4, 0.6, 0.5])
    d = xstar_d + np.array([0.0, 0.0, 0.01, -0.01, 0.005])
    lam = np.zeros(npd)
    z = d + lam
    fixed = np.zeros(npd, bool)
    act0 = np.array([2, 3, 4])
    Pd = sparse.diags(np.where(np.isin(np.arange(npd), act0), -1.0, 0.0))
    Pl = sparse.diags(np.where(np.isin(np.arange(npd), act0), 0.0, 1.0))
    J = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                     [Kdu, Kdd, sparse.eye(npd)],
                     [sparse.csr_matrix((npd, nu)), Pd, Pl]], format='csc')
    dx = np.concatenate([np.zeros(nu), d - xstar_d, np.zeros(npd)])
    F = (J @ dx) * res_scale / 1e-10 * 1e-10  # ~1e-10 scale fixture (res_scale applied below)
    F = (J @ dx) * (res_scale / max(1e-300, float(np.max(np.abs(J @ dx))))) * 1e-10 / 1e-10
    # Simpler: scale so ||F||_inf == res_scale exactly:
    F = (J @ dx)
    F = F * (res_scale / float(np.max(np.abs(F))))
    return J, F, d, lam, z, lo, up, fixed, nu, npd


def test_T38R1_01_directional_derivative_fd():
    lo = np.zeros(2); up = np.ones(2)
    z = np.array([0.0, 1.0])
    fixed = np.zeros(2, bool)
    branch = projection_classify(z, lo, up, fixed, exact_tol=0.0)
    assert branch.tolist() == [4, 5]
    for dd_, dlam_ in ((np.array([-0.5, 0.7]), np.array([0.1, -0.2])),
                       (np.array([0.8, -0.9]), np.array([0.3, 0.4]))):
        out = directional_projection_deriv(dd_, dlam_, z, lo, up, fixed)
        ref = projection_directional_derivative(branch, dd_, dlam_, 'both')
        assert np.allclose(out, ref)
        # FD agreement on the exact-switch rows:
        def Pres(dv, lv):
            return np.clip(dv + lv, lo, up) - dv
        base_d = np.array([0.0, 1.0]); base_l = z - base_d
        h = 1e-7
        fd = (Pres(base_d + h * dd_, base_l + h * dlam_) - Pres(base_d, base_l)) / h
        assert np.allclose(fd, out, atol=1e-5)


def test_T38R1_02_small_residual_accepted_step():
    J, F, d, lam, z, lo, up, fixed, nu, npd = _coupled(res_scale=1e-10)
    assert abs(float(np.max(np.abs(F))) - 1e-10) < 1e-12
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 0.05, max_solves=100)
    assert diag['status'] in (1, 2, 3, 4)
    v = validate_trust_region_direction(p, F, J, z, lo, up, fixed, d)
    assert v['directional_merit_slope'] < 0
    # Armijo on the true directional model (linear fixture): merit decreases.
    m0 = 0.5 * float(F @ F)
    r_dir_inf = v['directional_residual_inf']
    assert r_dir_inf < float(np.max(np.abs(F)))
    assert np.max(np.abs(p[nu:nu + npd])) <= 0.05 + 1e-12
    assert np.all(d + p[nu:nu + npd] >= lo - 1e-12) and np.all(d + p[nu:nu + npd] <= up + 1e-12)


def test_T38R1_03_backward_error_not_aliased():
    J, F, d, lam, z, lo, up, fixed, nu, npd = _coupled(res_scale=1e-10)
    p, diag = trust_region_step(J, F, d, np.full(npd, -np.inf), np.full(npd, np.inf),
                                 lo, up, fixed, 0.05, max_solves=100)
    # Genuine eta is normalized and distinct from the absolute model residual.
    assert 'model_backward_error_eta' in diag
    assert diag['model_backward_error_eta'] != diag['model_residual_inf']
    assert np.isfinite(diag['model_backward_error_eta'])


def test_T38R1_04_rejects_invalid_directions():
    J, F, d, lam, z, lo, up, fixed, nu, npd = _coupled(res_scale=1e-10)
    p_bad = np.full(J.shape[1], np.nan)
    with pytest.raises(ValueError):
        validate_trust_region_direction(p_bad, F, J, z, lo, up, fixed, d)
    assert not feasible_step_is_valid(np.nan)
    assert not feasible_step_is_valid(-np.inf)
    assert not feasible_step_is_valid(-1.0)
    assert not feasible_step_is_valid(0.0)
    assert feasible_step_is_valid(1.0) and feasible_step_is_valid(np.inf)


def test_T38R1_05_entry_predicate_op038_exclusive():
    toks = ('OP038_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP038_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP036_AUTHENTICATED_RELEASE',
              'OP037_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
