"""Operation 022 regression: M01-M04 (owner-authorized narrow correction).

  * M01: the production diagnostic finalization order -- `_complete` must be
    assigned before any read (source-order guard over the actual diagnostic
    file, plus the shared complete acceptance exercised end-to-end).
  * M02: the review's explicit counterexample now yields failures == [] while
    row_u credits and row_d is excluded; a genuinely credited crossing still
    fails.
  * M03: complete_fd_acceptance fails closed on missing sparse-absence flags
    and uninformative directions; baseline PASS requires explicit evidence.
  * M04: focused mocked-entrypoint-style checks at the shared-helper level
    (the PowerShell wrapper suite is run separately in qualification).
"""
import pathlib

import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv
from tests.unit.test_operation_019_fd_runtime_release import (
    _full_fixture, REQUIRED, NF, NPD)


def test_m01_production_complete_assignment_precedes_reads():
    src = pathlib.Path(
        'scripts/validation/diagnose_1427568_consistent_coupled_newton.py'
    ).read_text(encoding='utf-8')
    lines = src.splitlines()
    assign = [i for i, l in enumerate(lines) if '_complete = cdv.complete_fd_acceptance(' in l]
    reads = [i for i, l in enumerate(lines) if "_complete.get(" in l]
    assert assign, "complete_fd_acceptance assignment not found"
    assert reads, "no _complete reads found (expected gates)"
    assert min(assign) < min(reads), (assign, reads[:3])


def test_m02_counterexample_failures_empty():
    row = {'h': 1e-4, 'classification': 'crossing_secant', 'crossing_secant': True,
           'positive_interval_crosses': True, 'negative_interval_crosses': True,
           'block_errors': {
               'row_u': {'block_classification': 'central', 'gate_pass': True,
                         'relevant_branch_ok': True,
                         'analytic_product_max': 2.0, 'fd_block_max': 2.0},
               'row_d': {'block_classification': 'crossing_secant', 'gate_pass': False,
                         'relevant_branch_ok': False,
                         'analytic_product_max': 1.5, 'fd_block_max': 1.5}}}
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': [row]}]
    cov, failures, cross = cdv.aggregate_fd_coverage(dirs, ['row_u:col_u', 'row_d:col_u'])
    assert cov.get('row_u:col_u') is True
    assert 'row_d:col_u' not in cov
    assert failures == []  # M02: excluded crossing is NOT a credited failure
    assert any(c[3] == 'row_d' for c in cross)
    # A genuinely CREDITED crossing still fails: simulate by presenting the
    # crossing block as accepted via evidence_rows.
    acc_row = dict(row)
    acc_row['accepted_blocks'] = ['row_u', 'row_d']
    dirs2 = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u',
              'per_h': [row], 'evidence_rows': [acc_row]}]
    _cov2, fail2, _cross2 = cdv.aggregate_fd_coverage(dirs2, ['row_u:col_u'])
    assert ('u_dir', 1e-4, 'row_d') in fail2


def test_m03_missing_sparse_flag_fails_closed():
    dirs, _J, _x = _full_fixture()
    ok = cdv.complete_fd_acceptance(
        dirs, REQUIRED, sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert ok['pass'] is True, ok
    # Missing flags -> False (fail closed), no affirmative default.
    bad = cdv.complete_fd_acceptance(dirs, REQUIRED, sparse_absent={})
    assert bad['pass'] is False and bad['zeros_complete'] is False
    bad2 = cdv.complete_fd_acceptance(
        dirs, REQUIRED, sparse_absent={'dRu_dlambda': True})  # dP_du missing
    assert bad2['pass'] is False
    # Explicit false flag -> FAIL.
    bad3 = cdv.complete_fd_acceptance(
        dirs, REQUIRED, sparse_absent={'dRu_dlambda': False, 'dP_du': True})
    assert bad3['pass'] is False


def test_m03_uninformative_direction_fails():
    dirs, _J, _x = _full_fixture()
    # Zero out the lambda direction vector evidence: informativeness False.
    import copy
    dirs_z = copy.deepcopy(dirs)
    for dr in dirs_z:
        if dr['col_block'] == 'col_lam':
            dr['vector'] = np.zeros(NF + 2 * NPD)
    out = cdv.complete_fd_acceptance(
        dirs_z, REQUIRED, sparse_absent={'dRu_dlambda': True, 'dP_du': True},
        input_informative={'dRu_dlambda': False, 'dP_du': True})
    assert out['pass'] is False
    assert out['zero_blocks'].get('dRu_dlambda') is not True


def test_m04_complete_fixture_isolated_fixture_corruptions_fail():
    # Identical complete fixture: baseline PASS; each single corruption FAIL
    # through the one shared complete acceptance function.
    dirs, _J, _x = _full_fixture()
    base = cdv.complete_fd_acceptance(
        dirs, REQUIRED, sparse_absent={'dRu_dlambda': True, 'dP_du': True})
    assert base['pass'] is True

    def _corrupt_kdu(J):
        J2 = J.copy(); J2[NF:NF + NPD, 0:NF] = J2[NF:NF + NPD, 0:NF] * -1.0 + 0.3; return J2
    d_k, _, _ = _full_fixture(corrupt=_corrupt_kdu)
    assert cdv.complete_fd_acceptance(
        d_k, REQUIRED, sparse_absent={'dRu_dlambda': True, 'dP_du': True})['pass'] is False

    def _corrupt_zero(J):
        J2 = J.copy(); J2[0:NF, NF + NPD:NF + 2 * NPD] = 0.4; return J2
    d_z, _, _ = _full_fixture(corrupt=_corrupt_zero)
    assert cdv.complete_fd_acceptance(
        d_z, REQUIRED, sparse_absent={'dRu_dlambda': True, 'dP_du': True})['pass'] is False
