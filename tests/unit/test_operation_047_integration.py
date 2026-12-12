"""Operation 047-R7 integration regressions: exercise ACTUAL production
helpers imported from reduced_space_pdas_newton (no replicated logic).
Execution requires separate explicit authorization.
"""
import numpy as np
import pytest

from scripts.validation.reduced_space_pdas_newton import (
    op047_identity_mismatch, classify_coupled_residual, passes_threshold,
    reconstruct_load_state_checked, scatter_full_state, advance_lower_bound)

EXPECTED47 = 'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE7-20261212-001'
TOK = 'OP047_AUTHENTICATED_RELEASE'
EXPECTED48 = 'HND-METHODC-CASE3-048-TOLERANCE-CONTINUATION-RELEASE2-20261212-001'
TOK48 = 'OP048_AUTHENTICATED_RELEASE'


def test_exact_release7_identity_accepted_others_rejected():
    assert op047_identity_mismatch(TOK, '1', EXPECTED47, EXPECTED47) is False
    assert op047_identity_mismatch(TOK, '1', '', EXPECTED47) is True
    assert op047_identity_mismatch(TOK, '1',
        'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE6-20261212-001', EXPECTED47) is True
    assert op047_identity_mismatch(TOK, '1',
        'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE4-20261212-001', EXPECTED47) is True
    assert op047_identity_mismatch(TOK, '', EXPECTED47, EXPECTED47) is True
    assert op047_identity_mismatch('OP042_AUTHENTICATED_RELEASE', '1', EXPECTED47, EXPECTED47) is True
    # Op048 exact registered combination must PASS the production predicate;
    # stale RELEASE1 identity for Op048 must fail.
    assert op047_identity_mismatch(TOK48, '1', EXPECTED48, EXPECTED48) is False
    assert op047_identity_mismatch(TOK48, '1',
        'HND-METHODC-CASE3-048-TOLERANCE-CONTINUATION-RELEASE1-20261212-001', EXPECTED48) is True
    assert op047_identity_mismatch(TOK48, '', EXPECTED48, EXPECTED48) is True


def test_final_candidate_repeatability_semantics():
    good = {'mechanical_inf': 1e-14, 'phase_stationarity_inf': 1e-12,
            'projection_inf': 9.9e-11, 'combined_inf': 9.9e-11}
    bad = dict(good); bad['projection_inf'] = 1.1e-10; bad['combined_inf'] = 1.1e-10
    assert all(passes_threshold(good, 1e-10) for _ in range(3))
    assert not all(passes_threshold(r, 1e-10) for r in [good, bad, good])


def test_audit_time_residual_gate():
    c = classify_coupled_residual(
        np.array([1e-13, 5e-12, 7e-11]), np.array([1e-13, 9.0, 8.0, 3e-13]),
        np.array([5e-12]), np.array([7e-11]), np.array([0, 3]))
    assert passes_threshold(c, 1e-10) is True
    c2 = classify_coupled_residual(
        np.array([1e-13, 5e-12, 2e-10]), np.array([1e-13, 9.0, 8.0, 3e-13]),
        np.array([5e-12]), np.array([2e-10]), np.array([0, 3]))
    assert passes_threshold(c2, 1e-10) is False


def test_two_targets_disjoint_and_checked():
    u_t = np.zeros((5, 2)); free = np.array([0, 1, 2, 4, 6, 7, 8])
    x_free = np.full(len(free), 0.25)
    a = reconstruct_load_state_checked(u_t, x_free, free, 0.04625080951092959, [1, 2], 4)
    b = reconstruct_load_state_checked(u_t, x_free, free, 0.04635080946092959, [1, 2], 4)
    assert a[4, 1] != b[4, 1]
    assert np.allclose(a.ravel()[free], b.ravel()[free])
    with pytest.raises(ValueError):
        reconstruct_load_state_checked(u_t, np.zeros(8),
                                       np.array([0, 1, 2, 3, 4, 6, 7, 8]), 0.05, [1, 2], 4)


def test_scatter_and_monotonic_bounds():
    L = advance_lower_bound(np.array([0.4, 0.1]), np.array([0.7, 0.05]), np.array([1.0, 1.0]))
    assert np.allclose(L, [0.7, 0.1])
    u_t = np.zeros((6, 2)); d_t = np.full(6, -1.0); l_t = np.full(6, -2.0)
    pidx = np.array([0, 2, 5]); x = np.arange(10, dtype=float)
    _u, d_f, l_f = scatter_full_state(u_t, d_t, l_t, x, 4, 3, pidx)
    assert np.allclose(d_f[pidx], [4.0, 5.0, 6.0])
    assert np.allclose(l_f[pidx], [7.0, 8.0, 9.0])
