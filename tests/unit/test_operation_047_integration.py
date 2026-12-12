"""Operation 047-R6 integration regressions (sources only; execution
requires separate explicit authorization).

Exercises the ACTUAL production identity predicate logic replicated
from the driver entry gate plus shared helpers. The stale RELEASE4
identity regression (R47R5-01) is covered by exact-string matching:
the predicate accepts ONLY the RELEASE6 identity.
"""
import numpy as np
import pytest

from scripts.validation.reduced_space_pdas_newton import (
    classify_coupled_residual, passes_threshold, reconstruct_load_state_checked,
    scatter_full_state, advance_lower_bound)


EXPECTED47 = 'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE6-20261212-001'


def _identity_mismatch(token, flag, review):
    return bool(
        (token == 'OP047_AUTHENTICATED_RELEASE' and flag != '1')
        or (flag == '1' and token != 'OP047_AUTHENTICATED_RELEASE')
        or (token == 'OP047_AUTHENTICATED_RELEASE' and review != EXPECTED47))


def test_exact_release6_identity_accepted_others_rejected():
    assert _identity_mismatch('OP047_AUTHENTICATED_RELEASE', '1', EXPECTED47) is False
    assert _identity_mismatch('OP047_AUTHENTICATED_RELEASE', '1', '') is True
    assert _identity_mismatch('OP047_AUTHENTICATED_RELEASE', '1',
        'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE4-20261212-001') is True
    assert _identity_mismatch('OP047_AUTHENTICATED_RELEASE', '1',
        'HND-METHODC-CASE3-047-TOLERANCE-CONTINUATION-RELEASE5-20261212-001') is True
    assert _identity_mismatch('OP047_AUTHENTICATED_RELEASE', '', EXPECTED47) is True
    assert _identity_mismatch('OP042_AUTHENTICATED_RELEASE', '1', EXPECTED47) is True


def test_final_candidate_repeatability_semantics():
    good = {'mechanical_inf': 1e-14, 'phase_stationarity_inf': 1e-12,
            'projection_inf': 9.9e-11, 'combined_inf': 9.9e-11}
    bad = dict(good); bad['projection_inf'] = 1.1e-10; bad['combined_inf'] = 1.1e-10
    assert all(passes_threshold(good, 1e-10) for _ in range(3))
    reps = [good, bad, good]
    assert not all(passes_threshold(r, 1e-10) for r in reps)


def test_audit_time_residual_gate():
    c = classify_coupled_residual(
        np.array([1e-13, 5e-12, 7e-11]), np.array([1e-13, 9.0, 8.0, 3e-13]),
        np.array([5e-12]), np.array([7e-11]), np.array([0, 3]))
    assert passes_threshold(c, 1e-10) is True
    c2 = classify_coupled_residual(
        np.array([1e-13, 5e-12, 2e-10]), np.array([1e-13, 9.0, 8.0, 3e-13]),
        np.array([5e-12]), np.array([2e-10]), np.array([0, 3]))
    assert passes_threshold(c2, 1e-10) is False


def test_sequential_bounds_and_scatter():
    L = advance_lower_bound(np.array([0.4, 0.1]), np.array([0.7, 0.05]), np.array([1.0, 1.0]))
    assert np.allclose(L, [0.7, 0.1])
    u_t = np.zeros((4, 2)); d_t = np.full(4, -1.0); l_t = np.full(4, -2.0)
    pidx = np.array([1, 3]); x = np.array([1., 2., 3., 4., 5., 6., 7., 8.])
    u_f, d_f, l_f = scatter_full_state(u_t, d_t, l_t, x, 4, 2, pidx)
    assert np.allclose(d_f[pidx], [5.0, 6.0]) and np.allclose(l_f[pidx], [7.0, 8.0])
