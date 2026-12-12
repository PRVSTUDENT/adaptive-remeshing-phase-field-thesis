"""Operation 047 qualification: tests of the ACTUAL production helpers
in scripts/validation/reduced_space_pdas_newton.py (R47-08).

No physical assemblies are performed; assembler contracts are mocked
with synthetic 5-tuples. Execution requires separate authorization
(see QUALIFICATION_ACCOUNTING_20261212_OP047.json).
"""
import numpy as np
import pytest

from scripts.validation.reduced_space_pdas_newton import (
    classify_coupled_residual, passes_threshold, tolerance_classifications,
    reconstruct_load_state, reconstruct_load_state_checked,
    projection_residual_inf, scatter_full_state, advance_lower_bound)


def test_correct_block_indexing_distinct_magnitudes():
    # Actual assembler contract (R47R2-09): F = [Ru[free], Rd+lam, phi]
    # (constrained reactions are NOT in F). Ru full vector carries large
    # constrained entries that must be excluded from mechanical_inf.
    free = np.array([0, 1, 4])
    Ru = np.array([1e-13, 2e-13, 9.0, 8.0, 3e-13])
    F = np.array([1e-13, 2e-13, 3e-13, 5e-12, 7e-11])
    c = classify_coupled_residual(F, Ru, np.array([5e-12]), np.array([7e-11]), free)
    assert c['mechanical_inf'] == pytest.approx(3e-13)
    assert c['phase_stationarity_inf'] == pytest.approx(5e-12)
    assert c['projection_inf'] == pytest.approx(7e-11)
    assert c['combined_inf'] == pytest.approx(7e-11)
    assert passes_threshold(c, 1e-10) is True
    assert passes_threshold(c, 1e-12) is False


def test_strict_vs_experimental_classification_separates():
    c = {'mechanical_inf': 6.003444269486735e-15,
         'phase_stationarity_inf': 1.830975343364839e-12,
         'projection_inf': 9.999956073472867e-11,
         'combined_inf': 9.999956073472867e-11}
    assert passes_threshold(c, 1e-10) is True
    assert passes_threshold(c, 1e-11) is False
    assert passes_threshold(c, 1e-12) is False
    tc = tolerance_classifications(c)
    assert tc['pass_1e-10'] is True and tc['pass_1e-12'] is False


def test_repeatability_failure_blocks_acceptance():
    reps = [{'mechanical_inf': 0.0, 'phase_stationarity_inf': 0.0,
             'projection_inf': v, 'combined_inf': v}
            for v in (9.0e-11, 1.1e-10, 9.5e-11)]
    assert not all(passes_threshold(r, 1e-10) for r in reps)


def test_projection_value_corrected_0p1():
    # R47-07: clip([-0.9,1.9,0.6])-[0,1,0.5] = [0,0,0.1] -> inf norm 0.1.
    lo = np.zeros(3); up = np.ones(3)
    d = np.array([0.0, 1.0, 0.5]); lam = np.array([-0.9, 0.9, 0.1])
    assert projection_residual_inf(d, lam, lo, up) == pytest.approx(0.1)
    # Interior case: residual equals lambda where unclipped.
    assert projection_residual_inf(np.array([0.5]), np.array([0.2]),
                                   np.array([0.0]), np.array([1.0])) == pytest.approx(0.2)


def test_two_distinct_targets_reconstruct_different_prescribed_dofs():
    # R47R2-08 regression: free set DISJOINT from prescribed vertical
    # DOFs (flat indices 2*n+1 for upper nodes 1,2 and RP node 4 ->
    # {3,5,9} excluded). Two targets differ exactly at prescribed DOFs.
    u_template = np.zeros((5, 2))
    free = np.array([0, 1, 2, 4, 6, 7, 8])
    x_free = np.full(len(free), 0.25)
    upper_idx = [1, 2]; rp_idx = 4
    u_a = reconstruct_load_state_checked(u_template, x_free, free,
                                         0.04625080951092959, upper_idx, rp_idx)
    u_b = reconstruct_load_state_checked(u_template, x_free, free,
                                         0.04635080946092959, upper_idx, rp_idx)
    assert u_a[rp_idx, 1] == pytest.approx(0.04625080951092959)
    assert u_b[rp_idx, 1] == pytest.approx(0.04635080946092959)
    assert u_a[upper_idx[0], 1] != u_b[upper_idx[0], 1]
    assert np.allclose(u_a.ravel()[free], u_b.ravel()[free])
    # Overlap must fail closed.
    with pytest.raises(ValueError):
        reconstruct_load_state_checked(u_template, np.zeros(8),
                                       np.array([0, 1, 2, 3, 4, 6, 7, 8]),
                                       0.05, upper_idx, rp_idx)


def test_scatter_noncontiguous_and_lower_bound_recurrence():
    # R47R2-04: full-node scatter with noncontiguous phase indices.
    u_t = np.zeros((6, 2)); d_t = np.full(6, -1.0); l_t = np.full(6, -2.0)
    pidx = np.array([0, 2, 5]); nf = 4; npd = 3
    x = np.array([10., 11., 12., 13., 0.7, 0.2, 0.9, -0.1, 0.3, -0.4])
    u_f, d_f, l_f = scatter_full_state(u_t, d_t, l_t, x, nf, npd, pidx)
    assert d_f.shape == (6,) and l_f.shape == (6,)
    assert np.allclose(d_f[pidx], [0.7, 0.2, 0.9])
    assert np.allclose(l_f[pidx], [-0.1, 0.3, -0.4])
    assert d_f[1] == -1.0 and l_f[3] == -2.0  # non-phase untouched
    # R47R2-03: L_next = min(U, max(L_prev, d_acc)) monotonic.
    L = advance_lower_bound(np.array([0.4]), np.array([0.7]), np.array([1.0]))
    assert L[0] == pytest.approx(0.7)
    L2 = advance_lower_bound(L, np.array([0.5]), np.array([1.0]))
    assert L2[0] == pytest.approx(0.7)  # never decreases


def test_nonfinite_residual_fails_closed():
    c = classify_coupled_residual(np.array([np.nan]), np.array([0.0]),
                                  np.array([0.0]), np.array([0.0]),
                                  np.array([0]))
    assert passes_threshold(c, 1e-10) is False
