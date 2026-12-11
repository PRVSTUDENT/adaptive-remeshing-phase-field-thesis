"""Operation 015 synthetic qualification: branch-aware derivative-verification helpers.

Pure verification-function tests only (no physical model import, no physical assembly).
Covers the history max-law, the projection clip-law, the margin-preservation screen, the
one-sided acceptance rule, uninformative-direction rejection and fail-closed aggregation.
"""
import numpy as np
import pytest

from scripts.validation import coupled_newton_derivative_verification as cdv


# ---- history max-law: H(u) = max(H15, psi_plus(u)) ----
def test_history_masks_strict_and_near_switch():
    psi = np.array([1.0, -1.0, 0.0, -1e-16])
    hb = np.array([0.0, 0.0, 0.0, 0.0])
    active, switching, exact, inactive = cdv.history_branch_masks(psi, hb)
    assert active.tolist() == [True, False, False, False]
    assert exact.tolist() == [False, False, True, False]
    # switching includes the exact switch (psi == hb) and near-but-not-exact points (psi = -1e-16)
    assert switching.tolist() == [False, False, True, True]
    assert inactive.tolist() == [False, True, False, True]


def test_history_directional_derivative_max_law():
    active = np.array([True, False, False, False])
    exact = np.array([False, False, True, False])
    dpsi = np.array([2.0, 3.0, -4.0, 5.0])
    out = cdv.history_directional_derivative(active, exact, dpsi)
    # active -> dpsi; inactive -> 0; exact switch -> max(0, dpsi)
    assert out.tolist() == [2.0, 0.0, 0.0, 0.0]


def test_history_branch_preserved_strict_sides():
    margin = np.array([1.0, -1.0, 2.0, -2.0])
    dpsi = np.array([10.0, -10.0, -10.0, 10.0])
    h = 1e-2
    preserved = cdv.history_branch_preserved(margin, dpsi, h)
    # active + positive dpsi -> preserved; inactive + negative dpsi -> preserved;
    # active + negative dpsi (h*dpsi = -0.1 > -1) -> preserved; inactive + positive dpsi (0.1 < 2) -> preserved
    assert preserved.tolist() == [True, True, True, True]


def test_history_branch_crossing_detected():
    # active point with small margin crossed by a large negative step
    margin = np.array([1e-3])
    dpsi = np.array([-1.0])
    preserved = cdv.history_branch_preserved(margin, dpsi, 1e-2)
    assert preserved.tolist() == [False]


# ---- projection clip-law: F_lambda = clip(d+lambda, lower, upper) - d ----
def test_projection_classify_all_branches():
    lower = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    upper = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
    fixed = np.array([False, False, False, False, False, True])
    z = np.array([0.5, -0.2, 1.2, 0.0, 1.0, 0.0])
    br = cdv.projection_classify(z, lower, upper, fixed)
    # interior, strict-lower, strict-upper, exact-lower-switch, exact-upper-switch, fixed
    assert br.tolist() == [0, 1, 2, 4, 5, 3]


def test_projection_directional_derivative_interior_and_bound():
    branch = np.array([0, 1, 2, 3])
    delta_d = np.array([0.5, 0.5, 0.5, 0.5])
    delta_lam = np.array([0.2, 0.2, 0.2, 0.2])
    out_d = cdv.projection_directional_derivative(branch, delta_d, np.zeros(4), 'd')
    assert out_d.tolist() == [0.0, -0.5, -0.5, -0.5]
    out_lam = cdv.projection_directional_derivative(branch, np.zeros(4), delta_lam, 'lam')
    assert out_lam.tolist() == [0.2, 0.0, 0.0, 0.0]


def test_projection_directional_derivative_exact_switch():
    branch = np.array([4, 5])  # exact lower, exact upper
    delta_d = np.array([0.3, 0.3])
    delta_lam = np.array([0.1, -0.1])
    out = cdv.projection_directional_derivative(branch, delta_d, delta_lam, 'both')
    # exact lower: max(0, dz)-delta_d = max(0, 0.4)-0.3 = 0.1
    # exact upper: min(0, dz)-delta_d = min(0, 0.2)-0.3 = -0.3
    assert np.allclose(out, [0.1, -0.3])


def test_projection_directional_derivative_rejects_block_mix():
    with pytest.raises(ValueError):
        cdv.projection_directional_derivative(np.array([0]), np.array([0.1]), np.array([0.1]), 'd')


# ---- one-sided acceptance (two distinct separated h values) ----
def _row(h, stable, one_sided, plus_match, gate):
    return {'h': h, 'branch_stable': stable, 'one_sided': one_sided,
            'plus_matches_selected_branches': plus_match, 'gate_pass': gate}


def test_two_h_one_sided_acceptance_two_separated_h():
    rows = [
        _row(1e-3, False, True, True, True),
        _row(5e-4, False, True, True, True),
    ]
    assert cdv.two_h_one_sided_acceptance(rows) is True


def test_two_h_one_sided_acceptance_rejects_single_h():
    rows = [_row(1e-3, False, True, True, True)]
    assert cdv.two_h_one_sided_acceptance(rows) is False


def test_two_h_one_sided_acceptance_rejects_non_matching_branch():
    rows = [_row(1e-3, False, True, False, True), _row(5e-4, False, True, False, True)]
    assert cdv.two_h_one_sided_acceptance(rows) is False


# ---- uninformative-direction rejection ----
def test_is_uninformative_direction():
    assert cdv.is_uninformative_direction(np.array([])) is True
    assert cdv.is_uninformative_direction(np.array([0.0, 0.0])) is True
    assert cdv.is_uninformative_direction(np.array([np.nan, 1.0])) is True
    assert cdv.is_uninformative_direction(np.array([0.0, 1.0])) is False


# ---- fail-closed aggregate ----
def test_fail_closed_fd_pass_requires_all():
    assert cdv.fail_closed_fd_pass(True, True, []) is True
    assert cdv.fail_closed_fd_pass(False, True, []) is False  # no compatible free direction
    assert cdv.fail_closed_fd_pass(True, False, []) is False  # incomplete coverage
    assert cdv.fail_closed_fd_pass(True, True, ['nc']) is False  # negative control authenticated


def test_deliberate_wrong_derivative_rejected():
    # A wrong analytic derivative must not pass the gate (relative error check is the
    # caller's gate; here we verify the helper primitives used to build that gate).
    branch = np.array([0])
    good = cdv.projection_directional_derivative(branch, np.array([0.0]), np.array([1.0]), 'lam')
    wrong = np.array([-1.0])
    assert not np.allclose(good, wrong)
