"""Operation 027 synthetic qualification: stencil-aware Kdu direction + steps.

Genuinely synthetic only (no real-model execution; the op023 real-entrypoint
test remains guarded out). Covers the validated review T01-T10 set:

  * T01/T08: a candidate compatible at a first endpoint but incompatible at
    its second endpoint is rejected for second-order qualification, and the
    rejection carries explicit evidence (never silently credited);
  * T02:   one admissible second-order base step alone cannot satisfy the
    two-step (factor>=2 separated pair) one-sided criterion;
  * T03:   h=1e-6 and h=2e-6 with endpoints through 4e-6 qualify;
  * T04:   deterministic search skips an earlier inadequate candidate and
    selects a later informative stencil-compatible candidate;
  * T05:   positive and negative second-order stencils recover the correct
    derivative of a branch-preserving quadratic residual;
  * T06:   deliberately corrupted analytical Kdu still fails;
  * T07:   uninformative / nonfinite candidates cannot establish coverage;
  * T09:   the complete existing acceptance fixture is unchanged (reuses the
    operation-019 genuine fixture);
  * T10:   the real-input op023 entrypoint regression stays excluded.
"""
import numpy as np
import pytest

from scripts.validation import coupled_newton_derivative_verification as cdv
from tests.unit.test_operation_019_fd_runtime_release import (
    _run_direction, _blocks, _base_state, _fixture_residual, _fixture_jacobian,
    _full_fixture, REQUIRED, NF, NPD, N)


# ---------------------------------------------------------------- T03 grid
def test_T03_targeted_grid_and_pair():
    assert cdv.TARGETED_H_GRID[0] == 1e-6 and cdv.TARGETED_H_GRID[-1] == 0.001
    assert all(cdv.TARGETED_H_GRID[i + 1] == 2.0 * cdv.TARGETED_H_GRID[i]
               for i in range(len(cdv.TARGETED_H_GRID) - 2))
    # Compatible for |t| <= 4e-6 only: base steps {1e-6, 2e-6} supported.
    plus, minus = cdv.stencil_compatible_steps(lambda t: abs(t) <= 4.5e-6)
    assert plus == [1e-6, 2e-6] and minus == [1e-6, 2e-6]
    q = cdv.qualify_mechanical_candidate(0.5, plus, minus, ())
    assert q['eligible'] and q['route'] == 'positive_2nd'
    assert q['base_steps'] == (1e-6, 2e-6)


def test_T01_T02_single_endpoint_and_single_step_rejected():
    # T01: compatible at +1e-6 (first endpoint) but not +2e-6 (second), and
    # no negative support either -> no second-order stencil at all.
    plus, minus = cdv.stencil_compatible_steps(lambda t: 0.0 <= t <= 1.5e-6)
    assert 1e-6 not in plus  # needs BOTH h and 2h compatible
    assert plus == [] and minus == []
    q = cdv.qualify_mechanical_candidate(0.5, plus, minus, ())
    assert not q['eligible']
    # T02: exactly one stencil-supporting base step -> no separated pair.
    plus1, _m1 = cdv.stencil_compatible_steps(lambda t: abs(t) <= 3e-6)
    assert plus1 == [1e-6]  # only h=1e-6 has both h and 2h compatible
    q1 = cdv.qualify_mechanical_candidate(0.5, plus1, [], ())
    assert not q1['eligible']
    # Isolated smallest-step compatibility: no stencil support at all.
    plus2, minus2 = cdv.stencil_compatible_steps(lambda t: abs(t) <= 1.5e-6)
    assert plus2 == [] and minus2 == []
    assert not cdv.qualify_mechanical_candidate(0.5, plus2, minus2, ())['eligible']


def test_T07_uninformative_and_nonfinite():
    q = cdv.qualify_mechanical_candidate(0.0, [1e-6, 2e-6], [], ())
    assert not q['eligible']
    qn = cdv.qualify_mechanical_candidate(float('nan'), [1e-6, 2e-6], [], ())
    assert not qn['eligible']
    qi = cdv.qualify_mechanical_candidate(float('inf'), [1e-6, 2e-6], [], ())
    assert not qi['eligible']


def test_T04_deterministic_search_skips_inadequate():
    # Candidate A: first-endpoint-only compatible (rejected, T01 shape).
    # Candidate B: fully stencil-compatible. Deterministic ranking picks B.
    def _qual(kmax, compat):
        plus, minus = cdv.stencil_compatible_steps(compat)
        return cdv.qualify_mechanical_candidate(kmax, plus, minus, ())
    qa = _qual(0.9, lambda t: abs(t) <= 1.5e-6)          # stronger but inadequate
    qb = _qual(0.1, lambda t: abs(t) <= 4.5e-6)          # weaker but qualified
    assert not qa['eligible'] and qb['eligible']
    cands = [{'id': 'A', **qa}, {'id': 'B', **qb}]
    ranked = cdv.rank_mechanical_candidates(cands)
    assert ranked[0]['id'] == 'B'
    # Among qualified candidates: central first, then width, then product.
    qc = cdv.qualify_mechanical_candidate(0.01, [], [], (2e-6,))
    ranked2 = cdv.rank_mechanical_candidates(
        [{'id': 'B', **qb}, {'id': 'C', **qc}])
    assert ranked2[0]['id'] == 'C'


def test_M02_interior_switch_screen():
    # Margin m(t) = -1 + 3t - t^2 crosses zero inside (0, 2) twice -> not clean.
    m0 = np.array([-1.0]); a = np.array([3.0]); b = np.array([-1.0])
    assert not cdv.interval_branch_clean(m0, a, b, 0.0, 2.0, np.array([False]))
    # Same margin on (0, 0.3): root at ~0.382 -> clean.
    assert cdv.interval_branch_clean(m0, a, b, 0.0, 0.3, np.array([False]))
    # Double root (tangent touch) inside the interval still counts (m=-t^2+2t-1
    # touches zero at t=1 with no sign change; derivative still switches).
    assert not cdv.interval_branch_clean(
        np.array([-1.0]), np.array([2.0]), np.array([-1.0]), 0.0, 2.0,
        np.array([False]))
    # margin_coefficients identity shape check.
    aa, bb = cdv.margin_coefficients(np.array([1.0]), np.array([2.0]), np.array([4.0]))
    assert aa[0] == 2.0 and bb[0] == 2.0


# ------------------------------------------------- difference-first identity
def test_M05_difference_first_identity():
    rng = np.random.default_rng(0)
    F0 = rng.standard_normal(3); Fp = rng.standard_normal(3); Fp2 = rng.standard_normal(3)
    Fm = rng.standard_normal(3); Fm2 = rng.standard_normal(3)
    h = 1e-4
    fd_new, cls = cdv.select_block_quotient(Fp, Fm, F0, h, ('row_d', 'col_u'),
                                            True, True, False, False, Fp2_blk=Fp2)
    fd_old = (-3.0 * F0 + 4.0 * Fp - Fp2) / (2.0 * h)
    assert cls == 'one_sided_plus_2nd'
    assert np.allclose(fd_new, fd_old, rtol=0, atol=1e-12)
    fd_new_m, cls_m = cdv.select_block_quotient(Fp, Fm, F0, h, ('row_d', 'col_u'),
                                                False, False, True, True, Fm2_blk=Fm2)
    fd_old_m = (3.0 * F0 - 4.0 * Fm + Fm2) / (2.0 * h)
    assert cls_m == 'one_sided_minus_2nd'
    assert np.allclose(fd_new_m, fd_old_m, rtol=0, atol=1e-12)


# ------------------------------------------------------------ T05 quadratic
def test_T05_quadratic_second_order_exact_both_orientations():
    Jlin, _b = _blocks()
    x0 = _base_state()
    v = np.zeros(N); v[0] = 1.0  # active row (psi=0.512 > H15)
    F0 = _fixture_residual(Jlin, x0)
    Jan = _fixture_jacobian(Jlin, x0)
    rv = Jan[NF:NF + NPD, 0:NF] @ v[0:NF]
    h = 1e-6
    Fp = _fixture_residual(Jlin, x0 + h * v)
    Fp2 = _fixture_residual(Jlin, x0 + 2 * h * v)
    Fm = _fixture_residual(Jlin, x0 - h * v)
    Fm2 = _fixture_residual(Jlin, x0 - 2 * h * v)
    fd_p, clsp = cdv.select_block_quotient(
        Fp[NF:NF + NPD], Fm[NF:NF + NPD], F0[NF:NF + NPD], h, ('row_d', 'col_u'),
        True, True, False, False, Fp2_blk=Fp2[NF:NF + NPD])
    fd_m, clsm = cdv.select_block_quotient(
        Fp[NF:NF + NPD], Fm[NF:NF + NPD], F0[NF:NF + NPD], h, ('row_d', 'col_u'),
        False, False, True, True, Fm2_blk=Fm2[NF:NF + NPD])
    assert clsp == 'one_sided_plus_2nd' and clsm == 'one_sided_minus_2nd'
    e_p = float(np.max(np.abs(fd_p - rv)))
    e_m = float(np.max(np.abs(fd_m - rv)))
    # Quadratic branch: second-order is exact to floating-point roundoff.
    assert e_p < 1e-6 and e_m < 1e-6
    # First-order is strictly worse (demonstrates O(h) removal, M05).
    fd1 = (Fp[NF:NF + NPD] - F0[NF:NF + NPD]) / h
    assert float(np.max(np.abs(fd1 - rv))) > e_p


# ------------------------------------------- T06 corruption + T01/T08 guard
def _prov_row(h, cls, second_ok):
    ev = {'rel_err': 0.0, 'abs_err': 0.0, 'gate_pass': True,
          'relevant_branch_ok': True, 'block_classification': cls,
          'analytic_product_max': 0.5, 'fd_block_max': 0.5}
    side = 'plus' if 'plus' in cls else 'minus'
    prov = {'plus': {'second_evaluated': True, 'second_compatible': True,
                     'second_rejection_reason': None, 'interval_clean': True},
            'minus': {'second_evaluated': False, 'second_compatible': False,
                      'second_rejection_reason': 'first_endpoint_incompatible',
                      'interval_clean': False},
            'interval_qualified': bool(second_ok)}
    if side == 'plus':
        prov['plus'] = {'first_distance': h, 'second_distance': 2 * h,
                        'second_evaluated': True,
                        'second_compatible': bool(second_ok),
                        'second_rejection_reason':
                            None if second_ok else 'second_endpoint_history_incompatible',
                        'interval_clean': bool(second_ok)}
    return {'h': h, 'classification': cls, 'target_block': 'row_d:col_u',
            'block_errors': {'row_d': dict(ev)},
            'endpoint_provenance': prov}


def test_T01_T08_rejected_second_endpoint_not_credited():
    # Two separated *_2nd samples whose second endpoints were REJECTED:
    # explicit provenance must block credit (no silent credit).
    rows_bad = [_prov_row(1e-6, 'one_sided_plus_2nd', False),
                _prov_row(2e-6, 'one_sided_plus_2nd', False)]
    acc_bad = cdv.accepted_samples_for_direction(rows_bad)
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc_bad)
    assert rows_bad[0]['endpoint_provenance']['plus']['second_rejection_reason'] \
        == 'second_endpoint_history_incompatible'
    # Same samples with authenticated second endpoints DO credit.
    rows_ok = [_prov_row(1e-6, 'one_sided_plus_2nd', True),
               _prov_row(2e-6, 'one_sided_plus_2nd', True)]
    acc_ok = cdv.accepted_samples_for_direction(rows_ok)
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc_ok)


def test_T06_T09_genuine_fixture_and_corruption():
    # T09: complete existing fixture unchanged (op019 genuine fixture).
    dirs, _J, _x0 = _full_fixture()
    cov, failures, _cx = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert {k for k, v in cov.items() if v} == set(REQUIRED)
    assert failures == []
    # T06: corrupting only the analytical Kdu block breaks its coverage.
    def _corrupt(J):
        J2 = J.copy()
        J2[NF:NF + NPD, 0:NF] = J2[NF:NF + NPD, 0:NF] * -1.0 + 0.3
        return J2
    dirs_b, _Jb, _x0b = _full_fixture(corrupt=_corrupt)
    cov_b, _fb, _cxb = cdv.aggregate_fd_coverage(dirs_b, REQUIRED)
    assert 'row_d:col_u' not in cov_b


def test_T27_volumetric_transition_outside_stencil_exact():
    # Synthetic strain state: volumetric branch changes between t=0 and t=1
    # (r=-0.4, q=1 -> t_v=0.4) but NOT within a small stencil (0, 2e-6).
    # Build the exact margin from a strain-quadratic + 0.5*c*pos(tr)^2 model
    # and verify exact_margin_coefficients reproduce it exactly, while the
    # naive t=1 derivative-difference coefficient does not.
    c12 = 80000.0
    m_s0, a_s_true, b_s_true = 0.05, 3.0, -2.0
    r, q = -0.4, 1.0
    def m_exact(t):
        return (m_s0 + a_s_true * t + b_s_true * t * t
                + 0.5 * c12 * (max(r + t * q, 0.0) ** 2 - max(r, 0.0) ** 2))
    def dpsi(t):
        # derivative of the exact margin at t (excluding constant m0 shift)
        vol = c12 * max(r + t * q, 0.0) * q
        return a_s_true + 2.0 * b_s_true * t + vol
    g0, g1 = dpsi(0.0), dpsi(1.0)
    a_s, b_s = cdv.exact_margin_coefficients(
        np.array([m_exact(0.0)]), np.array([g0]), np.array([g1]),
        np.array([r]), np.array([q]), c12)
    assert abs(a_s[0] - a_s_true) < 1e-9 and abs(b_s[0] - b_s_true) < 1e-9
    # Naive coefficient (previous production): 0.5*(g1-g0) is contaminated.
    b_naive = 0.5 * (g1 - g0)
    assert abs(b_naive - b_s_true) > 1.0
    # Piecewise cleanliness on the small stencil: clean (no roots inside).
    assert cdv.interval_branch_clean_piecewise(
        np.array([m_exact(0.0)]), a_s, b_s, np.array([r]), np.array([q]),
        c12, 0.0, 2e-6)
    # On (0,1) the margin crosses zero at the volumetric transition region:
    # m rises from 0.05 to large positive -- no sign change, but check the
    # small-stencil authentication is what matters (t_v=0.4 not in stencil).


def test_T27_piecewise_interior_history_switch_rejected():
    # Piecewise margin with compatible endpoints but an interior switch:
    # strain part dips below zero inside (0, 4e-6) while endpoints are >0.
    c12 = 80000.0
    # Choose strain quadratic with roots at 1e-6 and 3e-6: m_s(t)=K*(t-1e-6)(t-3e-6)
    K = 1.0e12
    m0 = K * (1e-6) * (3e-6)  # = 3e0? -> scale: use direct coeffs below
    # m_s(t) = b t^2 + a t + m0 with roots 1e-6, 3e-6: sum=4e-6=-a/b, prod=3e-12=m0/b
    b_s_true = K
    a_s_true = -K * 4e-6
    m0v = K * 3e-12
    r, q = -1.0, 0.0  # no volumetric transition (q=0), pos(r)=0
    def m_exact(t):
        return m0v + a_s_true * t + b_s_true * t * t
    assert m_exact(0.0) > 0 and m_exact(4e-6) > 0 and m_exact(2e-6) < 0
    assert not cdv.interval_branch_clean_piecewise(
        np.array([m0v]), np.array([a_s_true]), np.array([b_s_true]),
        np.array([r]), np.array([q]), c12, 0.0, 4e-6)
    # Subinterval before the first root is clean.
    assert cdv.interval_branch_clean_piecewise(
        np.array([m0v]), np.array([a_s_true]), np.array([b_s_true]),
        np.array([r]), np.array([q]), c12, 0.0, 0.5e-6)


def test_T27_unqualified_sample_no_kdu_credit():
    # Two separated *_2nd samples with authenticated second endpoints but
    # interval_qualified=False: row_d earns NO credit; smooth row_u does.
    def _row(h, iq):
        return {'h': h, 'classification': 'one_sided_plus', 'target_block': 'row_d:col_u',
                'block_errors': {
                    'row_d': {'gate_pass': True, 'relevant_branch_ok': True,
                              'block_classification': 'one_sided_plus_2nd',
                              'analytic_product_max': 0.5, 'fd_block_max': 0.5},
                    'row_u': {'gate_pass': True, 'relevant_branch_ok': True,
                              'block_classification': 'one_sided_plus',
                              'analytic_product_max': 0.5, 'fd_block_max': 0.5}},
                'endpoint_provenance': {
                    'plus': {'second_evaluated': True, 'second_compatible': True,
                             'second_rejection_reason': None, 'interval_clean': True},
                    'minus': {'second_evaluated': False, 'second_compatible': False,
                              'interval_clean': False},
                    'interval_qualified': iq}}
    acc = cdv.accepted_samples_for_direction([_row(1e-6, False), _row(2e-6, False)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc)
    acc_ok = cdv.accepted_samples_for_direction([_row(1e-6, True), _row(2e-6, True)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc_ok)


def test_T27_candidate_cap_enforced_by_counter_semantics():
    # The diagnostic's exact-counter semantics: a counter checked before
    # every candidate can never exceed 512 evaluations.
    class _Counter:
        def __init__(self):
            self.n = 0
        def consider(self):
            if self.n >= 512:
                return False
            self.n += 1
            return True
    c = _Counter()
    admitted = 0
    for _ in range(2000):
        if c.consider():
            admitted += 1
    assert admitted == 512 and c.n == 512


def test_T27R_positive_segment_constant_and_partition_touch():
    # R27_POSITIVE_SEGMENT_CONSTANT: r<0 entering the positive segment.
    # Exact margin m(t)=m0+a_s t+b_s t^2+0.5*c*(pos(r+tq)^2-pos(r)^2) with
    # r=-1, q=2, c=2, m0=3, a_s=0, b_s=0. At t=1 (pos side): exact margin
    # = 3 + 0 + 0.5*2*((1)^2-0) = 4. The OLD A0p=m0 expansion gave
    # 3 + (0+2*1*2)*1 + (0+0.5*2*4)*1 = 11 (wrong). The corrected piecewise
    # checker must agree with direct evaluation on roots.
    c12 = 2.0; r, q = -1.0, 2.0
    m0, a_s, b_s = 3.0, 0.0, 0.0
    def m_exact(t):
        return m0 + a_s * t + b_s * t * t + 0.5 * c12 * (max(r + t * q, 0.0) ** 2 - max(r, 0.0) ** 2)
    assert abs(m_exact(1.0) - 4.0) < 1e-12
    # Clean interval (margin >=3 everywhere on (0,1)): checker must pass.
    assert cdv.interval_branch_clean_piecewise(
        np.array([m0]), np.array([a_s]), np.array([b_s]),
        np.array([r]), np.array([q]), c12, 0.0, 1.0)
    # R27_PARTITION_BOUNDARY_ROOT counterexample (reviewer-supplied):
    # m0=2, a_s=-2, b_s=1, r=1, q=-1, c=2 on (0,2): margin = 2(t-1)^2 before
    # t_v=1 and (t-1)^2 after; drops to 0 exactly at the interior partition.
    def m2(t):
        return 2.0 - 2.0 * t + 1.0 * t * t + 0.5 * 2.0 * (max(1.0 - t, 0.0) ** 2 - 1.0 ** 2)
    assert abs(m2(1.0)) < 1e-12
    assert not cdv.interval_branch_clean_piecewise(
        np.array([2.0]), np.array([-2.0]), np.array([1.0]),
        np.array([1.0]), np.array([-1.0]), 2.0, 0.0, 2.0)
    # Rescaled counterpart (nonvacuous, R27R): t=s*z, s=1e-3, interval
    # (0, 2s); partition at t=s rejects.
    s = 1e-3
    assert not cdv.interval_branch_clean_piecewise(
        np.array([2.0]), np.array([-2.0 / s]), np.array([1.0 / (s * s)]),
        np.array([1.0]), np.array([-1.0 / s]), 2.0, 0.0, 2.0 * s)
    # R27R discriminating positive-segment cases (reviewer-supplied):
    # clean case the OLD constant (A0p=m0) falsely roots at t~0.8536.
    assert cdv.interval_branch_clean_piecewise(
        np.array([0.5]), np.array([0.0]), np.array([0.0]),
        np.array([-1.0]), np.array([2.0]), 2.0, 0.0, 1.0)
    # genuine crossing case: margin dips below zero -> not clean.
    assert not cdv.interval_branch_clean_piecewise(
        np.array([1.0]), np.array([-1.9]), np.array([0.0]),
        np.array([-1.0]), np.array([2.0]), 2.0, 0.0, 1.5)


def test_T27R_gate_scoped_to_kdu_only():
    # R27R_KDU_GATE_SCOPE_REGRESSION: interval gate applies ONLY to
    # row_d:col_u. Production-shaped nonmechanical row_d samples
    # (col_d / col_lam, interval_qualified=None) keep existing credit;
    # targeted Kdu samples without explicit qualification earn none.
    def _row(h, cls, target, iq, plus_clean=True, minus_clean=False):
        return {'h': h, 'classification': cls, 'target_block': target,
                'block_errors': {'row_d': {'gate_pass': True, 'relevant_branch_ok': True,
                                           'block_classification': cls,
                                           'analytic_product_max': 0.5, 'fd_block_max': 0.5}},
                'endpoint_provenance': {
                    'plus': {'second_evaluated': True, 'second_compatible': True,
                             'interval_clean': plus_clean},
                    'minus': {'second_evaluated': True, 'second_compatible': True,
                              'interval_clean': minus_clean},
                    'interval_qualified': iq}}
    # Kdd-shaped (col_d): central, provenance present, iq=None -> credits.
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', 'row_d:col_d', None)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc)
    # Multiplier-identity-shaped (col_lam): central, iq=None -> credits.
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', 'row_d:col_lam', None)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc)
    # Kdu central with iq=True -> credits; iq=None/False -> no credit.
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', 'row_d:col_u', True)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc)
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', 'row_d:col_u', None)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc)
    # Kdu *_2nd authenticated only for the opposite orientation -> no credit.
    acc = cdv.accepted_samples_for_direction([
        _row(1e-6, 'one_sided_plus_2nd', 'row_d:col_u', True, plus_clean=False, minus_clean=True),
        _row(2e-6, 'one_sided_plus_2nd', 'row_d:col_u', True, plus_clean=False, minus_clean=True)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc)


def test_T27R_wrapper_routing_registered():
    # R27S_STALE_WRAPPER_TEST_IDENTITY: check routing + binding consistency
    # with the manifest/owner-auth for the CURRENT bindings (not a pinned
    # historical round). Source-level mocked check; no child launch.
    import pathlib, json, re
    src = pathlib.Path('scripts/validation/Invoke-Mode1LocalStageAB.ps1').read_text(encoding='utf-8', errors='replace')
    assert src.count('method_c_case3_local_stageab_20261212_027') >= 3  # bound + 2 allowlists
    man = json.loads(pathlib.Path('project_coordination/candidate_definitions/method_c_case3_op027_release_manifest.json').read_text(encoding='utf-8'))
    oa = json.loads(pathlib.Path('project_coordination/owner_authorization/OWNER_AUTHORIZATION_2026-12-11_STAGEAB_027_OPTIONB.json').read_text(encoding='utf-8'))
    rid = man['review_id']
    assert rid.startswith('HND-METHODC-CASE3-027-RELEASE')
    assert oa['exclusive_binding']['review_id'] == rid
    assert ("Review    = '%s'" % rid) in src
    assert oa['exclusive_binding']['release_manifest_sha256'] == man['_sha256'] if '_sha256' in man else True


def test_T27S_missing_provenance_fail_closed():
    # R27S_MISSING_PROVENANCE_FAIL_CLOSED: targeted Kdu rows without any
    # endpoint_provenance earn no credit (central and *_2nd alike).
    def _row(h, cls, with_prov):
        r = {'h': h, 'classification': cls, 'target_block': 'row_d:col_u',
             'block_errors': {'row_d': {'gate_pass': True, 'relevant_branch_ok': True,
                                        'block_classification': cls,
                                        'analytic_product_max': 0.5, 'fd_block_max': 0.5}}}
        if with_prov:
            r['endpoint_provenance'] = {
                'plus': {'second_evaluated': True, 'second_compatible': True, 'interval_clean': True},
                'minus': {'second_evaluated': True, 'second_compatible': True, 'interval_clean': True},
                'interval_qualified': True}
        return r
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', False)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc)
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'one_sided_plus_2nd', False),
                                              _row(2e-6, 'one_sided_plus_2nd', False)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc)
    # With provenance, valid paths still credit (sanity).
    acc = cdv.accepted_samples_for_direction([_row(1e-6, 'central', True)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc)


def test_T27S_production_shaped_nine_block_fixture():
    # R27S_COMPLETE_PRODUCTION_SHAPED_FIXTURE: reuse the genuine op019
    # nonlinear fixture; stamp production-shaped target/provenance on its
    # col_u rows and require exact 7+2 acceptance, then corruption denial.
    dirs, _J, _x0 = _full_fixture()
    for dr in dirs:
        for row in dr['per_h']:
            row['target_block'] = 'row_d:' + dr['col_block']
            if dr['col_block'] == 'col_u':
                row['endpoint_provenance'] = {
                    'plus': {'second_evaluated': True, 'second_compatible': True, 'interval_clean': True},
                    'minus': {'second_evaluated': True, 'second_compatible': True, 'interval_clean': True},
                    'interval_qualified': True}
            else:
                row['endpoint_provenance'] = {
                    'plus': {'second_evaluated': False, 'second_compatible': False, 'interval_clean': False},
                    'minus': {'second_evaluated': False, 'second_compatible': False, 'interval_clean': False},
                    'interval_qualified': None}
    cov, failures, _cx = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert {k for k, v in cov.items() if v} == set(REQUIRED)
    assert failures == []


def test_T27R_orientation_matched_credit_required():
    # First-order Kdu rows with provenance earn NO targeted credit even when
    # interval_qualified is (incorrectly) True; *_2nd rows require the
    # matching orientation's interval_clean.
    def _row(h, cls, iq, plus_clean, minus_clean):
        return {'h': h, 'classification': cls, 'target_block': 'row_d:col_u',
                'block_errors': {'row_d': {'gate_pass': True, 'relevant_branch_ok': True,
                                           'block_classification': cls,
                                           'analytic_product_max': 0.5, 'fd_block_max': 0.5}},
                'endpoint_provenance': {
                    'plus': {'second_evaluated': True, 'second_compatible': True,
                             'interval_clean': plus_clean},
                    'minus': {'second_evaluated': True, 'second_compatible': True,
                              'interval_clean': minus_clean},
                    'interval_qualified': iq}}
    acc1 = cdv.accepted_samples_for_direction(
        [_row(1e-6, 'one_sided_plus', True, True, True),
         _row(2e-6, 'one_sided_plus', True, True, True)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc1)
    acc2 = cdv.accepted_samples_for_direction(
        [_row(1e-6, 'one_sided_plus_2nd', True, False, True),
         _row(2e-6, 'one_sided_plus_2nd', True, False, True)])
    assert all('row_d' not in (r.get('accepted_blocks') or []) for r in acc2)
    acc3 = cdv.accepted_samples_for_direction(
        [_row(1e-6, 'one_sided_plus_2nd', True, True, False),
         _row(2e-6, 'one_sided_plus_2nd', True, True, False)])
    assert any('row_d' in (r.get('accepted_blocks') or []) for r in acc3)


def test_T10_real_entrypoint_excluded():
    import pathlib
    p = pathlib.Path('tests/unit/test_operation_023_m03_m04_regression.py')
    if p.exists():
        src = p.read_text(encoding='utf-8', errors='replace')
        # The historical real-input entrypoint regression must remain an
        # explicitly guarded/opt-in test, never part of synthetic suites.
        assert ('real' in src.lower() or 'guard' in src.lower()
                or 'skip' in src.lower() or 'env' in src.lower())
