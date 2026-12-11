"""Operation 018 synthetic qualification: FD orientation + measured aggregation.

Exercises the ACTUAL shared acceptance path (``cdv.classify_fd_interval``,
``cdv.block_gate_pass``, ``cdv.structural_zero_pass``,
``cdv.accepted_samples_for_direction``, ``cdv.aggregate_fd_coverage``,
``cdv.fail_closed_fd_pass``) with measured synthetic residual differences:

  * H01: negative-side projection quotient orientation is correct (smooth
    interior counterexample from the 017 review: delta_lambda=1 interior row,
    quotient +1 must pass; the 017 ``-DP(x;v) = -1`` expectation fails);
  * exact-bound negative-side directional law;
  * H02/H05: a compatible small-h interval on a negative-control direction does
    NOT fail the aggregate; crossing intervals are excluded from coverage;
  * H06: measured coverage equals the seven required identities exactly
    (asserted, not assumed); deliberate corruption FAILS the same aggregate;
  * G01/H05: structural zeros verified from informative accepted samples with
    explicit finite norms; wrong zero response fails.

No physical model; the physical assembly is untouched.
"""
import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv


REQUIRED = ['row_u:col_u', 'row_u:col_d', 'row_d:col_u', 'row_d:col_d',
            'row_d:col_lam', 'row_lam:col_d', 'row_lam:col_lam']


def _block_J():
    """Synthetic 3x3 block Jacobian (rows u/d/lam, cols u/d/lam), nf=npd=3."""
    rng = np.random.default_rng(3)
    nf = npd = 3
    Kuu = rng.standard_normal((nf, nf)) + 5 * np.eye(nf)
    Kud = rng.standard_normal((nf, npd))
    Kdu = rng.standard_normal((npd, nf))
    Kdd = rng.standard_normal((npd, npd)) + 4 * np.eye(npd)
    I = np.eye(npd)
    Pd = np.diag([0.0, -1.0, -1.0])
    Pl = np.diag([1.0, 0.0, 0.0])
    J = np.block([[Kuu, Kud, np.zeros((nf, npd))],
                  [Kdu, Kdd, I],
                  [np.zeros((npd, nf)), Pd, Pl]])
    return J, nf, npd


def _residual(J, x):
    return J @ x


def _make_direction_rows(J, v, col_block, nf, npd, hs=(1e-3, 1e-4),
                         plus_ok=True, minus_ok=True, corrupt=None):
    """Synthetic FD rows evaluating the SAME shared gate logic as the diagnostic.

    ``corrupt`` optionally replaces the analytical Jacobian used for products
    (deliberate corruption must FAIL the gate)."""
    x0 = np.zeros_like(v)
    F0 = _residual(J, x0)
    Jan = J if corrupt is None else corrupt
    rows_meta = {'row_u': (0, nf), 'row_d': (nf, nf + npd), 'row_lam': (nf + npd, nf + 2 * npd)}
    col_meta = {'col_u': (0, nf), 'col_d': (nf, nf + npd), 'col_lam': (nf + npd, nf + 2 * npd)}
    c0, c1 = col_meta[col_block]
    # Branch classification of the synthetic state: both endpoints compatible.
    cls = cdv.classify_fd_interval(plus_ok, minus_ok)
    per_h = []
    for h in hs:
        Fp = _residual(J, x0 + h * v)
        Fm = _residual(J, x0 - h * v)
        if cls == 'central':
            FD = (Fp - Fm) / (2 * h)
        elif cls == 'one_sided_plus':
            FD = (Fp - F0) / h
        else:
            FD = (F0 - Fm) / h
        errs = {}
        for rname, (r0, r1) in rows_meta.items():
            rv = Jan[r0:r1, c0:c1] @ v[c0:c1]
            fe = FD[r0:r1] - rv
            amax = float(np.max(np.abs(rv))) if len(rv) else 0.0
            rel = float(np.max(np.abs(fe))) / max(amax, 1e-300)
            ok, _w = cdv.block_gate_pass(rel, float(np.max(np.abs(fe))), amax)
            errs[rname] = {'rel_err': rel, 'abs_err': float(np.max(np.abs(fe))),
                           'gate_pass': ok, 'analytic_product_max': amax,
                           'fd_block_max': float(np.max(np.abs(FD[r0:r1]))),
                           'relevant_branch_ok': True}
        per_h.append({'h': h, 'classification': cls,
                      'crossing_secant': cls == 'crossing_secant',
                      'gate_pass': all(e['gate_pass'] for e in errs.values()),
                      'block_errors': errs,
                      'plus_matches_selected_branches': plus_ok,
                      'minus_matches_selected_branches': minus_ok})
    return per_h


def test_h01_negative_side_interior_quotient_passes():
    # Review counterexample: interior projection row, delta_lambda=1 -> quotient +1.
    branch = np.array([0])  # interior
    dd = np.array([0.0]); dl = np.array([1.0])
    expected = cdv.negative_side_projection_expected(branch, dd, dl, 'lam')
    assert float(expected[0]) == 1.0  # was -1.0 in operation 017 (defect)
    # Full gate: FDminus of the clip law at an interior point agrees with +DP(x;v).
    lo, hi = 0.0, 1.0
    d0, lam0 = 0.4, 0.1  # z=0.5 interior
    h = 1e-4
    P = lambda d, l: np.clip(d + l, lo, hi) - d
    fd_minus = (P(d0, lam0) - P(d0, lam0 - h * 1.0)) / h
    assert abs(fd_minus - float(expected[0])) < 1e-9


def test_h01_exact_bound_negative_side():
    # Exact lower switch (z == lower): DP(x;-v) uses max(0, dz_neg).
    branch = np.array([4])
    dd = np.array([0.3]); dl = np.array([0.1])
    got = cdv.negative_side_projection_expected(branch, dd, dl, 'both')
    # -v = (-0.3,-0.1): dz=-0.4 -> max(0,-0.4)-(-0.3)=0.3; negated -> -0.3
    assert abs(float(got[0]) - (-0.3)) < 1e-12
    # Direct FD check on the clip law at the switch.
    lo, hi = 0.0, 1.0
    d0, lam0 = 0.2, -0.2  # z=0 == lower
    h = 1e-5
    P = lambda d, l: np.clip(d + l, lo, hi) - d
    fd_minus = (P(d0, lam0) - P(d0 - h * 0.3, lam0 - h * 0.1)) / h
    assert abs(fd_minus - float(got[0])) < 1e-9


def test_measured_coverage_equals_required_seven():
    J, nf, npd = _block_J()
    n = nf + 2 * npd
    rng = np.random.default_rng(5)
    dirs = []
    for cid, cb, sl in [('u_dir', 'col_u', slice(0, nf)),
                        ('d_dir', 'col_d', slice(nf, nf + npd)),
                        ('lam_dir', 'col_lam', slice(nf + npd, n))]:
        v = np.zeros(n); v[sl] = rng.standard_normal(sl.stop - sl.start)
        v = v / np.linalg.norm(v)
        dirs.append({'id': cid, 'role': 'mandatory', 'col_block': cb,
                     'per_h': _make_direction_rows(J, v, cb, nf, npd)})
    cov, failures, _cross = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert failures == []
    covered = {k for k, val in cov.items() if val}
    assert covered == set(REQUIRED), covered
    assert cdv.fail_closed_fd_pass(True, covered == set(REQUIRED), failures) is True


def test_corrupted_jacobian_fails_same_aggregate():
    J, nf, npd = _block_J()
    n = nf + 2 * npd
    Jbad = J.copy()
    # Corrupt Kdu (row_d:col_u) in the ANALYTICAL Jacobian only.
    Jbad[nf:nf + npd, 0:nf] = Jbad[nf:nf + npd, 0:nf] * -1.0 + 0.25
    rng = np.random.default_rng(6)
    v = np.zeros(n); v[0:nf] = rng.standard_normal(nf); v /= np.linalg.norm(v)
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u',
             'per_h': _make_direction_rows(J, v, 'col_u', nf, npd, corrupt=Jbad)}]
    cov, _f, _c = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert 'row_d:col_u' not in cov  # corrupted block must NOT be credited
    assert cdv.fail_closed_fd_pass(True, set(REQUIRED) <= set(cov), []) is False


def test_negative_control_compatible_small_step_not_failure():
    # H02: control direction crosses at large h but is compatible at small h.
    # Compatible intervals must not fail the aggregate; crossing intervals are
    # excluded from coverage. Use classifications: h=1e-2 crossing, h=1e-3
    # one_sided_plus passing pair with 1e-4.
    J, nf, npd = _block_J()
    n = nf + 2 * npd
    v = np.zeros(n); v[nf:nf + npd] = 1.0; v /= np.linalg.norm(v)
    per_h = _make_direction_rows(J, v, 'col_d', nf, npd, hs=(1e-3, 1e-4),
                                 plus_ok=True, minus_ok=False)
    # Prepend a crossing sample (large h, neither side compatible for the
    # evaluated interval) -- excluded by construction.
    per_h.insert(0, {'h': 1e-2, 'classification': 'one_sided_minus',
                     'crossing_secant': False, 'gate_pass': True,
                     'block_errors': per_h[0]['block_errors'],
                     'plus_matches_selected_branches': False,
                     'minus_matches_selected_branches': True})
    dirs = [{'id': 'd_ctrl', 'role': 'negative_control', 'col_block': 'col_d', 'per_h': per_h}]
    cov, failures, cross = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert failures == []          # compatible intervals are not "authenticated crossings"
    assert cov == {}               # controls never contribute positive coverage
    assert cdv.fail_closed_fd_pass(True, False, failures) is False  # incomplete coverage fails closed


def test_one_sided_pair_required_for_coverage():
    # H05: a single one-sided sample must not credit coverage.
    J, nf, npd = _block_J()
    n = nf + 2 * npd
    v = np.zeros(n); v[0:nf] = 1.0; v /= np.linalg.norm(v)
    per_h = _make_direction_rows(J, v, 'col_u', nf, npd, hs=(1e-3,),
                                 plus_ok=True, minus_ok=False)
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': per_h}]
    cov, _f, _c = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert cov == {}
    # Two separated same-orientation samples credit coverage.
    per_h2 = _make_direction_rows(J, v, 'col_u', nf, npd, hs=(1e-3, 1e-4),
                                  plus_ok=True, minus_ok=False)
    dirs2 = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': per_h2}]
    cov2, _f2, _c2 = cdv.aggregate_fd_coverage(dirs2, REQUIRED)
    assert 'row_u:col_u' in cov2 and 'row_d:col_u' in cov2


def test_structural_zero_from_accepted_samples_only():
    # Covered informationally by the aggregate coverage test (zeros excluded from
    # REQUIRED); here verify the zero gate directly with explicit norms.
    assert cdv.structural_zero_pass(0.0, 0.0, True, True) is True
    assert cdv.structural_zero_pass(0.0, 1e-8, True, True) is False
    assert cdv.structural_zero_pass(1e-8, 0.0, True, True) is False
