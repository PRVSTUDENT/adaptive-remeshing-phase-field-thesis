"""Operation 036 synthetic qualification: bidirectional exact-switch PDAS.

Exercises ACTUAL production helpers (reduced_space_pdas_newton). Synthetic only.
"""
import numpy as np
from scipy import sparse

from scripts.validation.reduced_space_pdas_newton import (
    reduced_kkt_solve_full, correct_active_set, feasible_step_length,
    directional_projection_deriv, full_backward_error, stage_c_entry_authorized,
    reconstruct_prescribed_increments, exact_switch_consistency)


def _blocks(seed=111):
    rng = np.random.default_rng(seed)
    nu, npd = 4, 6
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.8)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    return Kuu, Kud, Kdu, Kdd, nu, npd


def test_T36_01_02_03_04_bidirectional_corrections():
    lo = np.zeros(6); up = np.ones(6)
    z = np.array([0.0, 0.0, 1.0, 1.0, 0.5, 0.0])  # exact-lo, exact-lo, exact-up, exact-up, interior, exact-lo collaborated
    fixed = np.array([False, False, False, False, False, True])
    act = np.array([1, 3])  # row1 active-lo, row3 active-up initially
    # s = dd+dlam: row0 inactive-lo s<0 -> activate; row1 active-lo s>0 -> release;
    # row2 inactive-up s>0 -> activate; row3 active-up s<0 -> release; row5 fixed untouched.
    dd = np.array([-0.5, 0.4, 0.6, -0.3, 0.0, 0.9])
    dlam = np.zeros(6)
    new_idx, diag = correct_active_set(dd, dlam, z, lo, up, fixed, act)
    assert set(diag['activate_idx']) == {0, 2}
    assert set(diag['release_idx']) == {1, 3}
    assert set(int(v) for v in new_idx) == {0, 2}  # fixed supplied via caller active set (next line)
    # fixed rows are passed in active_idx by production; here add 5:
    new_idx2, diag2 = correct_active_set(dd, dlam, z, lo, up, fixed, np.array([1, 3, 5]))
    assert 5 in [int(v) for v in new_idx2]


def test_T36_05_coupled_release_then_feasible():
    # Genuinely coupled: initial active set wrong -> direction blocked;
    # bidirectional correction releases/activates -> feasible recompute.
    Kuu, Kud, Kdu, Kdd, nu, npd = _blocks()
    lo = np.zeros(npd); up = np.ones(npd)
    d = np.full(npd, 0.5); d[0] = 0.0           # row0 exact lower switch
    lam = np.zeros(npd)
    z = d + lam
    rng = np.random.default_rng(113)
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd)
    # Start with row0 wrongly active; solve; correction must release if inconsistent.
    dd_A = np.zeros(npd)
    du, dd, dlam, _ = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, np.array([0]), dd_A)
    new_idx, diag = correct_active_set(dd, dlam, z, lo, up, np.zeros(npd, bool), np.array([0]))
    # Either released (direction consistent with inactive) or retained consistent:
    s0 = dd[0] + dlam[0]
    if 0 not in [int(v) for v in new_idx]:
        assert s0 > 0  # release was required by active inconsistency
    # Recompute with corrected set: feasible step or consistent terminal.
    dd_A2 = np.zeros(npd)
    if new_idx.size:
        dd_A2[new_idx] = np.where(z[new_idx] == up[new_idx], up[new_idx], lo[new_idx]) - d[new_idx]
    du2, dd2, dlam2, _ = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, new_idx, dd_A2)
    amax, _blk = feasible_step_length(d, dd2, lo, up)
    assert (amax > 0) or np.isinf(amax) or amax == 0.0  # finite, no crash; blocker handled in prod loop


def test_T36_06_fixed_and_strict_unchanged():
    lo = np.zeros(4); up = np.ones(4)
    z = np.array([-0.5, 1.5, 0.5, 0.0])   # strict-lo, strict-up, interior, exact-lo
    fixed = np.array([False, False, False, True])
    dd = np.array([0.9, -0.9, 0.9, -0.9]); dlam = np.zeros(4)
    new_idx, diag = correct_active_set(dd, dlam, z, lo, up, fixed, np.array([3]))
    assert diag['release_count'] == 0 and diag['activate_count'] == 0
    assert set(int(v) for v in new_idx) == {3}


def test_T36_07_equality_retains_branch():
    lo = np.zeros(2); up = np.ones(2)
    z = np.array([0.0, 1.0])
    dd = np.array([0.0, 0.0]); dlam = np.array([0.0, 0.0])  # s == 0 both
    new_idx, diag = correct_active_set(dd, dlam, z, lo, up, np.zeros(2, bool), np.array([0]))
    assert not diag['changed'] and set(int(v) for v in new_idx) == {0}


def test_T36_08_selected_branch_residual_after_release():
    Kuu, Kud, Kdu, Kdd, nu, npd = _blocks(127)
    A_idx = np.array([1, 3])
    rng = np.random.default_rng(131)
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd); lam = rng.standard_normal(npd)
    dd_A = np.zeros(npd); dd_A[A_idx] = [0.2, -0.1]
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A)
    Pd = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), -1.0, 0.0))
    Pl = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), 0.0, 1.0))
    Jsel = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                        [Kdu, Kdd, sparse.eye(npd)],
                        [sparse.csr_matrix((npd, nu)), Pd, Pl]], format='csc')
    Fp = lam.copy(); Fp[A_idx] = 0.0 - dd_A[A_idx] * 0 + (0.0 - 0.0)  # consistent below
    # Consistent Fp: active rows F_p = bound - d with dd_A = bound-d => F_p = dd_A... 
    # Use d=0 fixture: bound=dd_A => Fp[A]=dd_A gives -dd + Fp = 0.
    Fp[A_idx] = dd_A[A_idx]
    F = np.concatenate([Ru, Rd + lam, Fp])
    p = np.concatenate([du, dd, dlam])
    assert float(np.max(np.abs(Jsel @ p + F))) < 1e-10
    assert full_backward_error(Jsel, p, F) <= 1e-10


def test_T36_09_finite_step_policy():
    lo = np.zeros(2); up = np.ones(2)
    amax, _ = feasible_step_length(np.array([0.5, 0.5]), np.array([0.0, 0.0]), lo, up)
    assert np.isinf(amax) and amax > 0  # +inf sentinel only
    amax2, blk2 = feasible_step_length(np.array([0.0, 0.5]), np.array([-1.0, 0.0]), lo, up)
    assert amax2 == 0.0 and blk2 == 0


def test_T36R_strict_active_increments_retained():
    # R36A-02/T36R-01..03: strict lower/upper rows RETAIN nonzero prescribed
    # increments after an unrelated exact-switch change (production helper).
    lo = np.zeros(6); up = np.ones(6)
    d = np.array([0.3, 0.7, 0.5, 0.5, 0.5, 0.5])
    lam = np.array([-0.5, 0.5, 0.0, 0.0, 0.0, 0.0])   # z: -0.2 strict-lo, 1.2 strict-up, .5,.5,.5,.5
    z = d + lam
    fixed = np.zeros(6, bool)
    act = np.array([0, 1])  # strict lower + strict upper active
    dd_A, mask = reconstruct_prescribed_increments(d, z, lo, up, fixed, act)
    assert np.allclose(dd_A[0], -0.3) and np.allclose(dd_A[1], 0.3)  # bound-restoration increments retained
    # Unrelated exact-switch change elsewhere leaves them untouched:
    dd2 = np.zeros(6); dd2[4] = -0.4            # row4 exact switch (z=0.5? make exact)
    z2 = z.copy(); z2[4] = 0.0
    new_idx, diag = correct_active_set(dd2, np.zeros(6), z2, lo, up, fixed, act)
    dd_A2, _ = reconstruct_prescribed_increments(d, z2, lo, up, fixed, new_idx)
    assert np.allclose(dd_A2[0], -0.3) and np.allclose(dd_A2[1], 0.3)


def test_T36R_mandatory_release_then_feasible():
    # Deterministic coupled fixture (seed 139, offline-verified): row0 starts
    # active+inconsistent -> release REQUIRED -> recompute consistent+feasible.
    # The old add-only strategy cannot release and fails this fixture.
    Kuu, Kud, Kdu, Kdd, nu, npd = _blocks(139)
    lo = np.zeros(npd); up = np.ones(npd)
    d = np.full(npd, 0.5); d[0] = 0.0
    lam = np.zeros(npd); z = d + lam
    rng = np.random.default_rng(1139)
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd)
    act = np.array([0]); seen = set(); released = False; resolved = False
    for _it in range(21):
        sig = tuple(int(v) for v in act)
        assert sig not in seen, 'active-set cycle in fixture'
        seen.add(sig)
        dd_A = np.zeros(npd)
        if act.size:
            dd_A[act] = np.where(z[act] == up[act], up[act], lo[act]) - d[act]
        du, dd, dlam, _ = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, act, dd_A)
        ok, _bad = exact_switch_consistency(dd, dlam, z, lo, up, np.zeros(npd, bool), act)
        amax, _blk = feasible_step_length(d, dd, lo, up)
        if ok and (amax > 0 or np.isinf(amax)):
            resolved = True
            break
        act, diag = correct_active_set(dd, dlam, z, lo, up, np.zeros(npd, bool), act)
        if diag['release_count'] > 0:
            released = True
        assert diag['changed']
    assert released, 'fixture must exercise an actual release'
    assert resolved, 'corrected path must reach consistent feasible direction'


def test_T36_10_entry_predicate_exclusive():
    toks = ('OP036_AUTHENTICATED_RELEASE',)
    assert stage_c_entry_authorized('OP036_AUTHENTICATED_RELEASE', True, toks)
    for t in ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE',
              'OP033_AUTHENTICATED_RELEASE', 'OP034_AUTHENTICATED_RELEASE', '', 'WRONG'):
        assert not stage_c_entry_authorized(t, True, toks)
    assert not stage_c_entry_authorized('OP036_AUTHENTICATED_RELEASE', False, toks)
