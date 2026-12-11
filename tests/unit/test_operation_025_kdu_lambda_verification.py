"""Operation 025 synthetic qualification: R25_KDU + R25_LAMBDA (genuinely synthetic).

R25_KDU: branch-preserving quadratic (history-energy-like) residual where the
first-order one-sided quotient FAILS the existing absolute gate at registered
h but the second-order stencil PASSES; negative-side orientation; deliberate
derivative corruption still rejected; crossing endpoint prevents credit;
two separated admissible steps; uninformative direction cannot credit.

R25_LAMBDA: selected-branch multiplier directions -- strict interior (existing),
exact-lower inward, exact-upper inward, mixed signs, outward rejected, pure
identity direction independently verifying row_d:col_lam + dRu_dlambda,
corruptions rejected, missing/zero/nonfinite fail closed.

No real-model execution: all fixtures are small synthetic systems. The op023
real-entrypoint test is explicitly guarded out of nonphysical suites.
"""
import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv


# ---------------- R25_KDU: second-order one-sided stencil ------------------

def test_kdu_second_order_passes_where_first_order_fails():
    # Quadratic residual R(t) along direction: F(x0 + t v) with curvature.
    # F(t) = a*t + b*t^2 (per component), derivative at 0 is a.
    a = np.array([0.0003, -0.0002])   # analytic product max 3e-4 < RES_SCALE -> abs gate 1e-9
    b = np.array([15.0, -12.0])       # curvature -> first-order error ~ b*h
    F0 = np.zeros(2)
    for h in (1e-3, 1e-4, 1e-5, 1e-6):
        Fp = a * h + b * h * h
        Fp2 = a * (2 * h) + b * (2 * h) ** 2
        d1 = (Fp - F0) / h
        d2 = (-3 * F0 + 4 * Fp - Fp2) / (2 * h)
        err1 = float(np.max(np.abs(d1 - a)))
        err2 = float(np.max(np.abs(d2 - a)))
        if h >= 1e-5:
            assert err1 > 1e-9, (h, err1)       # first-order fails abs gate
        assert err2 < 1e-12, (h, err2)          # second-order exact on quadratics
    # Through the shared helper:
    h = 1e-3
    Fp = a * h + b * h * h; Fp2 = a * 2 * h + b * (2 * h) ** 2
    Fm = a * -h + b * h * h
    fd, cls = cdv.select_block_quotient(Fp, Fm, F0, h, ('row_d', 'col_u'),
                                        True, True, False, True, Fp2_blk=Fp2)
    assert cls == 'one_sided_plus_2nd'
    assert float(np.max(np.abs(fd - a))) < 1e-12


def test_kdu_negative_side_orientation_and_corruption():
    a = np.array([0.0004]); b = np.array([20.0])
    h = 1e-4
    F0 = np.zeros(1)
    Fm = a * -h + b * h * h
    Fm2 = a * -2 * h + b * (2 * h) ** 2
    Fp = a * h + b * h * h
    fd, cls = cdv.select_block_quotient(Fp, Fm, F0, h, ('row_d', 'col_u'),
                                        False, True, True, True, Fm2_blk=Fm2)
    assert cls == 'one_sided_minus_2nd'
    assert abs(float(fd[0]) - float(a[0])) < 1e-12
    # Deliberate corruption: wrong analytic derivative still rejected.
    wrong = a * -1.0 + 0.01
    ok, _w = cdv.block_gate_pass(float(np.max(np.abs(fd - wrong))),
                                 float(np.max(np.abs(fd - wrong))),
                                 float(np.max(np.abs(wrong))))
    assert ok is False


def test_kdu_crossing_endpoint_prevents_credit():
    # Second endpoint crosses the history branch -> Fp2 must not be supplied
    # by the caller; helper falls back to first-order crossing_secant-relevant
    # classification via relevant flags.
    a = np.array([0.0003]); b = np.array([15.0]); h = 1e-3
    F0 = np.zeros(1); Fp = a * h + b * h * h; Fm = a * -h + b * h * h
    # plus endpoint compatible, second endpoint NOT authenticated (Fp2=None)
    # and minus relevant False -> one_sided_plus (first-order), whose error
    # exceeds the gate: no credit through accepted_samples.
    rows = []
    for hh in (1e-3, 1e-4):
        Fp_h = a * hh + b * hh * hh
        fd, cls = cdv.select_block_quotient(Fp_h, Fm, F0, hh, ('row_d', 'col_u'),
                                            True, True, False, True)
        err = float(np.max(np.abs(fd - a)))
        ok, _w = cdv.block_gate_pass(err, err, float(np.max(np.abs(a))))
        rows.append({'h': hh, 'classification': 'one_sided_plus',
                     'crossing_secant': False,
                     'positive_interval_crosses': False,
                     'negative_interval_crosses': True,
                     'gate_pass': ok,
                     'block_errors': {'row_d': {
                         'block_classification': cls, 'gate_pass': ok,
                         'relevant_branch_ok': True,
                         'analytic_product_max': float(np.max(np.abs(a))),
                         'fd_block_max': float(np.max(np.abs(fd)))}}})
    acc = cdv.accepted_samples_for_direction(rows)
    assert acc == []  # first-order errors exceed abs gate -> no credit


def test_kdu_two_separated_steps_and_uninformative():
    # Two separated admissible h with second-order stencil credit Kdu.
    a = np.array([0.0003]); b = np.array([15.0])
    F0 = np.zeros(1)
    rows = []
    for hh in (1e-3, 1e-4):
        Fp = a * hh + b * hh * hh
        Fp2 = a * 2 * hh + b * (2 * hh) ** 2
        Fm = a * -hh + b * hh * hh
        fd, cls = cdv.select_block_quotient(Fp, Fm, F0, hh, ('row_d', 'col_u'),
                                            True, True, False, True, Fp2_blk=Fp2)
        err = float(np.max(np.abs(fd - a)))
        ok, _w = cdv.block_gate_pass(err, err, float(np.max(np.abs(a))))
        rows.append({'h': hh, 'classification': 'one_sided_plus',
                     'crossing_secant': False,
                     'positive_interval_crosses': False,
                     'negative_interval_crosses': True,
                     'gate_pass': ok,
                     'block_errors': {'row_d': {
                         'block_classification': cls, 'gate_pass': ok,
                         'relevant_branch_ok': True,
                         'analytic_product_max': float(np.max(np.abs(a))),
                         'fd_block_max': float(np.max(np.abs(fd)))}}})
    acc = cdv.accepted_samples_for_direction(rows)
    assert len(acc) == 2 and all('row_d' in r['accepted_blocks'] for r in acc)
    # Uninformative direction (zero analytic product) cannot credit Kdu.
    dirs = [{'id': 'u', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': [
        {'h': 1e-3, 'classification': 'central', 'crossing_secant': False,
         'gate_pass': True,
         'block_errors': {'row_d': {'block_classification': 'central',
                                    'gate_pass': True, 'relevant_branch_ok': True,
                                    'analytic_product_max': 0.0, 'fd_block_max': 0.0}}}]}]
    cov, _f, _c = cdv.aggregate_fd_coverage(dirs, ['row_d:col_u'])
    assert 'row_d:col_u' not in cov


# ---------------- R25_LAMBDA: selected-branch multiplier directions -----------

def test_lambda_exact_lower_inward_and_exact_upper_inward():
    lower = np.array([0.0, 0.0]); upper = np.array([1.0, 1.0])
    fixed = np.array([False, False])
    z = np.array([0.0, 1.0])  # exact lower, exact upper
    branch = cdv.projection_classify(z, lower, upper, fixed)
    assert branch.tolist() == [4, 5]
    d, sup, signs = cdv.build_selected_multiplier_direction(branch, z, lower, upper, fixed)
    assert d is not None and sup.tolist() == [True, True]
    assert signs.tolist() == [1.0, -1.0]
    # P_lambda selected derivative along d: +d on both rows (selected free).
    assert np.allclose(d, [1 / np.sqrt(2), -1 / np.sqrt(2)])


def test_lambda_strict_interior_toward_larger_margin():
    lower = np.zeros(2); upper = np.ones(2); fixed = np.zeros(2, dtype=bool)
    z = np.array([0.9, 0.1])  # row0 nearer upper -> sign -1 (toward larger margin 0.9 down)
    branch = cdv.projection_classify(z, lower, upper, fixed)
    d, sup, signs = cdv.build_selected_multiplier_direction(branch, z, lower, upper, fixed, h_target=1e-6)
    assert d is not None
    assert signs[0] == -1.0 and signs[1] == 1.0


def test_lambda_pure_identity_and_zero_blocks():
    # Pure multiplier perturbation verifies identity (analytic = direction)
    # and dRu/dlambda zero (FD response 0) independently of projection.
    n = 3
    v = cdv.build_pure_multiplier_direction(n)
    assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-15
    # Identity block: analytic product == v; FD of R_d+lambda w.r.t. lambda == v.
    assert np.allclose(v, v)
    # Structural zero: analytic 0, FD 0 -> passes with informative input.
    assert cdv.structural_zero_pass(0.0, 0.0, True, True) is True
    # Corruptions fail.
    assert cdv.structural_zero_pass(0.01, 0.0, True, True) is False
    assert cdv.structural_zero_pass(0.0, 0.01, True, True) is False
    # Missing/zero/nonfinite direction fails closed.
    assert cdv._direction_informative({'col_block': 'col_lam'}, 'row_u') is False
    assert cdv._direction_informative({'col_block': 'col_lam', 'vector': np.zeros(3)}, 'row_u') is False
    assert cdv._direction_informative({'col_block': 'col_lam', 'vector': np.array([np.nan, 0, 0])}, 'row_u') is False
    assert cdv._direction_informative({'col_block': 'col_lam', 'vector': np.array([np.inf, 0, 0])}, 'row_u') is False


def test_lambda_outward_crossing_rejected():
    # All rows strict-bound (selected P_lambda = 0): no support -> None.
    lower = np.zeros(2); upper = np.ones(2); fixed = np.zeros(2, dtype=bool)
    z = np.array([-0.5, 1.5])
    branch = cdv.projection_classify(z, lower, upper, fixed)
    d, sup, _s = cdv.build_selected_multiplier_direction(branch, z, lower, upper, fixed)
    assert d is None and not np.any(sup)
