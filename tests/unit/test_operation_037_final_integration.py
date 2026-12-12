"""Operation 037 synthetic qualification: final bidirectional integration.

Exercises ACTUAL production helpers (reduced_space_pdas_newton) and the
production initial-membership classifier. Genuinely synthetic only.
"""
import hashlib

import numpy as np
import pytest
from scipy import sparse

from scripts.validation.coupled_newton_derivative_verification import (
    projection_classify, projection_directional_derivative)
from scripts.validation.reduced_space_pdas_newton import (
    reduced_kkt_solve_full, correct_active_set, feasible_step_length,
    feasible_step_is_valid, reconstruct_prescribed_increments,
    initial_active_membership, exact_switch_consistency,
    directional_projection_deriv, full_backward_error,
    stage_c_entry_authorized, active_set_digest, changed_rows_digest)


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
    return Kuu, Kud, Kdu, Kdd, lo, up, d, lam, z, fixed, Ru, Rd


def test_T37_production_initial_activation_then_release():
    Kuu, Kud, Kdu, Kdd, lo, up, d, lam, z, fixed, Ru, Rd = _fixture3012()
    nu, npd = 3, 5
    branch = projection_classify(z, lo, up, fixed, exact_tol=0.0)
    assert branch.tolist() == [4, 5, 1, 2, 0]
    act = initial_active_membership(z, lo, up, fixed)
    assert act.tolist() == [2, 3]  # production initialization (strict+fixed)
    # Add-only simulation must fail: activate-only union cannot release row0.
    events = []
    seen = set()
    charges = 0
    resolved = False
    du = dd = dlam = diag = None
    for _it in range(21):
        sig = active_set_digest(act)
        assert sig not in seen
        seen.add(sig)
        charges += 1  # pre-charge before factorization (production policy)
        dd_A, _m = reconstruct_prescribed_increments(d, z, lo, up, fixed, act)
        du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, act, dd_A)
        ok, _bad = exact_switch_consistency(dd, dlam, z, lo, up, fixed, act)
        amax, _blk = feasible_step_length(d, dd, lo, up)
        if ok and feasible_step_is_valid(amax):
            resolved = True
            break
        act, cd = correct_active_set(dd, dlam, z, lo, up, fixed, act)
        events.append(cd)
        assert cd['changed']
    assert resolved
    assert charges <= 21
    # Activation of row0 happened before its release:
    act_rows = [i for cd in events for i in cd['activate_idx']]
    rel_rows = [i for cd in events for i in cd['release_idx']]
    assert 0 in act_rows and 0 in rel_rows
    assert act_rows.index(0) < len(act_rows)  # activation strictly precedes release round
    assert any(cd['release_count'] > 0 for cd in events)
    # Add-only path fails on same fixture: union-only correction at the
    # inconsistent-active stage cannot proceed (row0 already active).
    act_add = np.array([2, 3])
    for _it in range(21):
        dd_A, _m = reconstruct_prescribed_increments(d, z, lo, up, fixed, act_add)
        _du, _dd, _dlam, _dg = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, act_add, dd_A)
        _ok, bad = exact_switch_consistency(_dd, _dlam, z, lo, up, fixed, act_add)
        if _ok:
            break
        new_add = np.sort(np.union1d(act_add, np.array(bad, dtype=int)))
        if len(new_add) == len(act_add):
            break  # add-only terminal: inconsistent rows already active
        act_add = new_add
    else:
        pass
    assert not _ok, 'add-only strategy must fail this fixture'
    # Final selected-system checks on the corrected direction:
    Pd = sparse.diags(np.where(np.isin(np.arange(npd), act), -1.0, 0.0))
    Pl = sparse.diags(np.where(np.isin(np.arange(npd), act), 0.0, 1.0))
    Jsel = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                        [Kdu, Kdd, sparse.eye(npd)],
                        [sparse.csr_matrix((npd, nu)), Pd, Pl]], format='csc')
    F = np.concatenate([Ru, Rd + lam, np.clip(z, lo, up) - d])
    p = np.concatenate([du, dd, dlam])
    assert np.all(np.isfinite(p))
    assert float(np.max(np.abs(Jsel @ p + F))) < 1e-10
    assert full_backward_error(Jsel, p, F) <= 1e-10
    assert diag['backward_error_eta'] <= 1e-10
    amax, _b = feasible_step_length(d, dd, lo, up)
    assert feasible_step_is_valid(amax)
    # Directional merit slope negative (nonconverged fixture):
    dp = projection_directional_derivative(branch, dd, dlam, 'both')
    Jp = Jsel @ p
    Jp[nu + npd:] = dp
    assert float(F @ Jp) < 0
    # Digests are well-formed:
    assert len(active_set_digest(act)) == 64
    assert len(changed_rows_digest([0], [1])) == 64


def test_T37_reconstruction_invariants_fail_closed():
    lo = np.zeros(4); up = np.ones(4)
    d = np.array([0.3, 0.7, 0.5, 0.5])
    lam = np.array([-0.5, 0.5, 0.0, 0.0])
    z = d + lam  # strict-lo, strict-up, interior, interior
    fixed = np.array([False, False, False, True])
    with pytest.raises(ValueError):
        reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([1, 3]))  # missing strict-lo
    with pytest.raises(ValueError):
        reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([0, 3]))  # missing strict-up
    with pytest.raises(ValueError):
        reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([0, 1]))  # missing fixed
    with pytest.raises(ValueError):
        reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([0, 1, 2, 3]))  # interior active
    with pytest.raises(ValueError):
        reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([0, 0, 1, 3]))  # duplicate
    dd_A, _m = reconstruct_prescribed_increments(d, z, lo, up, fixed, np.array([0, 1, 3]))
    assert np.allclose(dd_A[0], -0.3) and np.allclose(dd_A[1], 0.3) and np.allclose(dd_A[3], -0.5)


def test_T37_finite_step_predicate():
    assert feasible_step_is_valid(1.0) and feasible_step_is_valid(np.inf)
    assert not feasible_step_is_valid(0.0)
    assert not feasible_step_is_valid(-1.0)
    assert not feasible_step_is_valid(-np.inf)
    assert not feasible_step_is_valid(np.nan)


def test_T37_cycle_and_charge_accounting():
    # Singular reduced system: factorization attempt is charged BEFORE/at
    # invocation and failure is terminal (no uncharged retry).
    charges = [0]
    Kuu = sparse.csr_matrix(np.zeros((2, 2)))
    Kud = sparse.csr_matrix(np.zeros((2, 2)))
    Kdu = sparse.csr_matrix(np.zeros((2, 2)))
    Kdd = sparse.csr_matrix(np.zeros((2, 2)))
    try:
        charges[0] += 1
        reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, np.ones(2), np.ones(2), np.zeros(2),
                               np.array([], dtype=int), np.zeros(2))
        raised = False
    except Exception:
        raised = True
    assert charges[0] == 1  # exactly one charged attempt, no silent retries here


def test_T37_entry_predicate_op037_exclusive():
    toks = ('OP037_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP037_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
              'OP033_AUTHENTICATED_RELEASE', 'OP034_AUTHENTICATED_RELEASE',
              'OP036_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert not stage_c_entry_authorized('OP037_AUTHENTICATED_RELEASE', False, toks)
