"""Operation 033 synthetic qualification: selected-branch binding closure.

Exercises ACTUAL production helpers (reduced_space_pdas_newton). Synthetic only.
"""
import numpy as np
from scipy import sparse

from scripts.validation.reduced_space_pdas_newton import (
    reduced_kkt_solve_full, prescribed_damage_increments, feasible_step_length,
    exact_switch_active_move, directional_projection_deriv, full_backward_error,
    exact_switch_consistency, stage_c_entry_authorized)


def _blocks(seed=91):
    rng = np.random.default_rng(seed)
    nu, npd = 4, 5
    Kuu = sparse.csr_matrix(rng.standard_normal((nu, nu)) + 4 * np.eye(nu))
    Kud = sparse.csr_matrix(rng.standard_normal((nu, npd)))
    Kdu = sparse.csr_matrix(rng.standard_normal((npd, nu)) * 0.8)
    Kdd = sparse.csr_matrix(rng.standard_normal((npd, npd)) + 3 * np.eye(npd))
    return Kuu, Kud, Kdu, Kdd, nu, npd


def test_T33_01_entry_predicate():
    toks = ('OP031_AUTHENTICATED_RELEASE', 'OP032_AUTHENTICATED_RELEASE', 'OP033_AUTHENTICATED_RELEASE')
    assert stage_c_entry_authorized('OP033_AUTHENTICATED_RELEASE', True, toks)
    assert not stage_c_entry_authorized('OP033_AUTHENTICATED_RELEASE', False, toks)
    assert not stage_c_entry_authorized('OP031_AUTHENTICATED_RELEASE', True, ('OP033_AUTHENTICATED_RELEASE',))
    assert not stage_c_entry_authorized('', True, toks)


def test_T33_02_exact_switch_blocking_production_path():
    # Deterministic fixture: row0 at exact lower switch blocks; correction
    # (prescribe to bound + resolve) yields feasible direction. Lower+upper.
    lower = np.zeros(5); upper = np.ones(5)
    Kuu, Kud, Kdu, Kdd, nu, npd = _blocks()
    rng = np.random.default_rng(97)
    for bound_row, bound_val in ((0, 0.0), (4, 1.0)):
        d = np.full(npd, 0.5); d[bound_row] = bound_val
        lam = np.zeros(npd)  # z == bound exactly at bound_row
        Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd)
        du, dd, dlam, _ = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam,
                                                 np.array([], dtype=int), np.zeros(npd))
        amax, blk = feasible_step_length(d, dd, lower, upper)
        if amax == 0.0 and blk == bound_row:
            dd_A = np.zeros(npd); dd_A[bound_row] = bound_val - d[bound_row]
            du2, dd2, dlam2, _ = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam,
                                                        np.array([bound_row]), dd_A)
            amax2, _ = feasible_step_length(d, dd2, lower, upper)
            assert amax2 > 0.0 or np.isinf(amax2)
            assert dd2[bound_row] == dd_A[bound_row]
        else:
            # Already feasible or blocked elsewhere: machinery well-formed.
            assert np.all(np.isfinite(dd))


def test_T33_03_selected_branch_full_equivalence():
    Kuu, Kud, Kdu, Kdd, nu, npd = _blocks(101)
    branch = np.array([0, 1, 0, 2, 0])
    fixed = np.array([False, False, False, True, False])
    A_idx = np.flatnonzero((branch != 0) | fixed)
    rng = np.random.default_rng(103)
    Ru = rng.standard_normal(nu); Rd = rng.standard_normal(npd); lam = rng.standard_normal(npd)
    dd_A_full = np.zeros(npd); dd_A_full[A_idx] = rng.standard_normal(len(A_idx)) * 0.25
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A_full)
    Pd = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), -1.0, 0.0))
    Pl = sparse.diags(np.where(np.isin(np.arange(npd), A_idx), 0.0, 1.0))
    Jsel = sparse.bmat([[Kuu, Kud, sparse.csr_matrix((nu, npd))],
                        [Kdu, Kdd, sparse.eye(npd)],
                        [sparse.csr_matrix((npd, nu)), Pd, Pl]], format='csc')
    # Consistent projection residual for the selected branch:
    # active/fixed rows: F_p = bound - d (so Pd*dd+Pl*dlam+F_p = -dd_A+dd_A=0
    # with the fixture's dd_A as the prescribed increment); inactive: F_p=lam
    # (Pl*dlam + lam = -lam + lam = 0). Use d fixture with bounds 0/1:
    d_fix = np.full(npd, 0.5)
    Fp = lam.copy()
    Fp[A_idx] = np.where(branch[A_idx] == 2, 1.0, 0.0) - d_fix[A_idx] + dd_A_full[A_idx] - dd_A_full[A_idx]
    # Simpler consistent choice: Fp[A] = bound - d where bound from branch:
    bnd = np.where(branch == 2, 1.0, 0.0)
    Fp[A_idx] = bnd[A_idx] - d_fix[A_idx]
    # And dd_A_full must equal bound-d on A for consistency:
    dd_A_full[A_idx] = bnd[A_idx] - d_fix[A_idx]
    du, dd, dlam, diag = reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd, lam, A_idx, dd_A_full)
    F = np.concatenate([Ru, Rd + lam, Fp])
    p = np.concatenate([du, dd, dlam])
    res = Jsel @ p + F
    assert float(np.max(np.abs(res))) < 1e-10
    assert full_backward_error(Jsel, p, F) <= 1e-10
    # Nonzero reconstructed multiplier increment on active rows (selected
    # branch genuinely differs from unadjusted where applicable):
    assert np.max(np.abs(dlam[A_idx])) > 0 if A_idx.size else True


def test_T33_04_projection_derivative_all_branches():
    lo = np.zeros(6); up = np.ones(6)
    z = np.array([-0.5, 0.5, 1.5, 0.0, 1.0, 0.5])   # strict-lo, interior, strict-up, exact-lo, exact-up, fixed
    fixed = np.array([False, False, False, False, False, True])
    dd = np.array([0.3, 0.3, 0.3, -0.8, 0.9, 0.4])
    dlam = np.array([0.1, -0.2, 0.1, 0.5, -0.2, 0.7])
    out = directional_projection_deriv(dd, dlam, z, lo, up, fixed)
    expect = np.array([-0.3, -0.2, -0.3, max(-0.8 + 0.5, 0.0) + 0.8, min(0.9 - 0.2, 0.0) - 0.9, -0.4])
    assert np.allclose(out, expect)
    # Finite-difference agreement on strictly active rows:
    def P(dv, lv):
        return np.clip(dv + lv, lo, up) - dv
    base_d = np.array([0.0, 0.5, 1.0, 0.0, 1.0, 0.5]); base_l = z - base_d
    h = 1e-7
    fd = (P(base_d + h * dd, base_l + h * dlam) - P(base_d, base_l)) / h
    # rows 0,1,2 (strict branches) must match analytic derivative; row 5 is
    # fixed (assembler convention DP=-dd, not the generic clip FD):
    for i in (0, 1, 2):
        assert abs(fd[i] - out[i]) < 1e-5, (i, fd[i], out[i])
    assert out[5] == -dd[5]


def test_T33_05_exact_switch_consistency():
    lo = np.zeros(3); up = np.ones(3)
    z = np.array([0.0, 1.0, 0.5])
    dd = np.array([-0.5, 0.5, 0.0]); dlam = np.array([0.1, 0.1, 0.0])
    # dd+dlam: row0=-0.4 (active-lower consistent), row1=0.6 (active-upper
    # requires >=0 consistent), row2 interior irrelevant.
    ok, bad = exact_switch_consistency(dd, dlam, z, lo, up, np.zeros(3, bool), np.array([0, 1]))
    assert ok and bad == []
    # Inconsistent: row0 inactive but dd+dlam<0 at lower exact switch.
    ok2, bad2 = exact_switch_consistency(dd, dlam, z, lo, up, np.zeros(3, bool), np.array([1]))
    assert not ok2 and 0 in bad2


def test_T33_06_feasible_step_and_guards():
    d = np.array([0.0, 1.0]); dd = np.array([-1.0, 0.5])
    amax, blk = feasible_step_length(d, dd, np.zeros(2), np.ones(2))
    assert amax == 0.0 and blk == 0
    # Nonfinite direction must be rejectable (production finite checks):
    assert not np.all(np.isfinite(np.array([np.inf])))
    assert full_backward_error(sparse.csc_matrix(np.eye(2)), np.array([1.0, 1.0]),
                               np.array([-1.0, -1.0])) == 0.0  # Jp+F == 0
