"""Operation 021 qualification: shared per-block acceptance integration (L01-L04).

  * The review's explicit counterexample: a globally-crossing row whose row_u
    block_classification is 'central' must be accepted for row_u while row_d
    (crossing) is excluded -- through accepted_samples_for_direction AND
    aggregate_fd_coverage.
  * Complete acceptance (cdv.complete_fd_acceptance): unmodified genuine
    nonlinear fixture PASS (exact 7 + both zeros); identical fixture with only
    Kdu / only dRu_dlambda / only dP_du corrupted, zero evidence removed, or
    numerical evidence made nonfinite -> FAIL. All unconditional assertions.
  * Per-block independence on genuine states: smooth Kuu credits centrally
    while the history-relevant Kdu positive interval crosses.
"""
import copy

import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv
from tests.unit.test_operation_019_fd_runtime_release import (
    _full_fixture, _run_direction, _blocks, _base_state, REQUIRED, NF, NPD, N)


def test_l01_counterexample_smooth_block_accepted():
    row = {'h': 1e-4, 'classification': 'crossing_secant', 'crossing_secant': True,
           'positive_interval_crosses': True, 'negative_interval_crosses': True,
           'block_errors': {
               'row_u': {'block_classification': 'central', 'gate_pass': True,
                         'relevant_branch_ok': True,
                         'analytic_product_max': 2.0, 'fd_block_max': 2.0},
               'row_d': {'block_classification': 'crossing_secant', 'gate_pass': False,
                         'relevant_branch_ok': False,
                         'analytic_product_max': 1.5, 'fd_block_max': 1.5}}}
    acc = cdv.accepted_samples_for_direction([row])
    assert len(acc) == 1
    assert acc[0]['accepted_blocks'] == ['row_u']
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': [row]}]
    cov, failures, cross = cdv.aggregate_fd_coverage(dirs, ['row_u:col_u', 'row_d:col_u'])
    assert cov.get('row_u:col_u') is True
    assert 'row_d:col_u' not in cov
    # Crossing evidence identifies block row_d explicitly.
    assert any(c[3] == 'row_d' for c in cross)


def test_l04_complete_baseline_pass_and_each_corruption_fail():
    dirs, _J, _x = _full_fixture()
    base = cdv.complete_fd_acceptance(dirs, REQUIRED,
                                      sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert base['pass'] is True, base
    assert base['nonzero_coverage'] == sorted(REQUIRED)
    assert base['zero_blocks'] == {'dRu_dlambda': True, 'dP_du': True}

    # Kdu-only corruption on the identical complete fixture.
    def _corrupt_kdu(J):
        J2 = J.copy()
        J2[NF:NF + NPD, 0:NF] = J2[NF:NF + NPD, 0:NF] * -1.0 + 0.3
        return J2
    dirs_k, _, _ = _full_fixture(corrupt=_corrupt_kdu)
    out_k = cdv.complete_fd_acceptance(dirs_k, REQUIRED,
                                       sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert out_k['pass'] is False and 'row_d:col_u' not in out_k['nonzero_coverage']

    # Each structural zero corrupted in the ANALYTICAL Jacobian only.
    def _corrupt_dru(J):  # dRu/dlambda nonzero
        J2 = J.copy(); J2[0:NF, NF + NPD:N] = 0.4; return J2
    def _corrupt_dpu(J):  # dP/du nonzero
        J2 = J.copy(); J2[NF + NPD:N, 0:NF] = 0.4; return J2
    for corrupt in (_corrupt_dru, _corrupt_dpu):
        d_bad, _, _ = _full_fixture(corrupt=corrupt)
        out_b = cdv.complete_fd_acceptance(d_bad, REQUIRED,
                                           sparse_absent={'dRu_dlambda': True, 'dP_du': True})
        assert out_b['pass'] is False, out_b

    # Zero evidence removed.
    dirs_m = copy.deepcopy(dirs)
    for dr in dirs_m:
        for r in dr['per_h']:
            for bname in ('row_u', 'row_lam'):
                if bname in r['block_errors']:
                    r['block_errors'][bname].pop('fd_block_max', None)
    out_m = cdv.complete_fd_acceptance(dirs_m, REQUIRED,
                                       sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert out_m['pass'] is False

    # Numerical evidence made nonfinite.
    dirs_n = copy.deepcopy(dirs)
    for dr in dirs_n:
        for r in dr['per_h']:
            for ev in r['block_errors'].values():
                ev['fd_block_max'] = float('nan')
    out_n = cdv.complete_fd_acceptance(dirs_n, REQUIRED,
                                       sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert out_n['pass'] is False


def test_l02_smooth_credits_while_history_crosses_genuine():
    Jlin, _b = _blocks()
    x0 = _base_state()
    x0[1] = np.sqrt(0.30 / 0.8)  # exact history switch on u1
    v = np.zeros(N); v[1] = 1.0
    out = _run_direction(Jlin, x0, v, 'col_u', hs=(1e-3, 1e-4))
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': out['per_h']}]
    cov, _f, cross = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    # Smooth Kuu credits centrally despite the history crossing (L01/L02).
    assert cov.get('row_u:col_u') is True
    # The positive history interval crosses (recorded with direction/h), and
    # the history-relevant Kdu block earns no coverage on this direction
    # (its active-branch product is zero at the switch and its crossing
    # orientation is excluded) -- per-block independence on genuine states.
    assert any(c[2] == 'positive_interval' for c in cross)
    assert 'row_d:col_u' not in cov
    # And the complete acceptance reflects the genuine fixture honestly.
    comp = cdv.complete_fd_acceptance(dirs, REQUIRED,
                                      sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert 'row_u:col_u' in comp['nonzero_coverage']
