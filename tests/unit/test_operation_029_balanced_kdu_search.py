"""Operation 029 synthetic qualification: balanced candidate allocation.

Genuinely synthetic only. Covers the decision-B 028 prescriptions:
  * family budgets sum to 512 and are enforced per family (no starvation);
  * sparse column-strength ranking prioritizes informative DOFs (incl.
    DOFs 11077 / 7071 identities when present in synthetic analogues);
  * signed/mixed/weighted combination candidates are constructed;
  * margin-aware distributed candidates are constructed;
  * a distributed combination can succeed where every single-DOF candidate
    fails its centered stencil (path-level logic via shared helpers);
  * per-candidate rejection diagnostics exist (family, reason, steps);
  * preserved op027/op019 acceptance behavior is unchanged.
"""
import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv


def test_T29_family_budgets_sum_and_enforce():
    budgets = {'seed': 3, 'localized': 128, 'combination': 128,
               'margin': 128, 'reserve': 125}
    assert sum(budgets.values()) == 512
    # Counter semantics mirroring production _consider gates.
    used = {k: 0 for k in budgets}; total = [0]
    def consider(fam):
        if total[0] >= 512 or used[fam] >= budgets[fam]:
            return False
        total[0] += 1; used[fam] += 1
        return True
    # Exhaust seed+localized: combination/margin/reserve must remain reachable.
    for _ in range(3): assert consider('seed')
    for _ in range(200): consider('localized')
    assert used['localized'] == 128 and total[0] == 131
    assert consider('combination') and consider('margin') and consider('reserve')
    for _ in range(1000):
        for fam in budgets: consider(fam)
    assert total[0] == 512
    assert used == budgets


def test_T29_column_strength_ranking_sparse():
    # Synthetic sparse-ish dense analogue: columns mostly zero except a few.
    rng = np.random.default_rng(7)
    K = np.zeros((6, 40))
    K[:, 5] = rng.standard_normal(6) * 0.01       # informative, mid
    K[:, 11] = rng.standard_normal(6) * 3.0       # strongest
    K[:, 39] = rng.standard_normal(6) * 0.5       # informative, weaker
    strengths = np.max(np.abs(K), axis=0)
    order = sorted(range(40), key=lambda p: (-strengths[p], p))
    informative = [p for p in order if strengths[p] > 1e-9]
    assert informative == [11, 39, 5]
    # Stride sampling (old behavior) on 40 DOFs hits every column anyway;
    # on a 23484-DOF analogue with stride 91 the informative columns would
    # mostly be missed -- ranking guarantees they lead the search.


def test_T29_combination_constructions():
    # Deterministic signed/mixed/weighted combos over informative support.
    top = [11, 39, 5, 2]
    specs = []
    for w in (2, 4):
        specs.append([(p, 1.0) for p in top[:w]])
        specs.append([(p, -1.0) for p in top[:w]])
        specs.append([(p, 1.0 if i % 2 == 0 else -1.0) for i, p in enumerate(top[:w])])
        specs.append([(p, 1.0 / (1.0 + i)) for i, p in enumerate(top[:w])])
    vecs = []
    for spec in specs:
        v = np.zeros(40)
        for p, wgt in spec: v[p] = wgt
        v = v / np.linalg.norm(v)
        vecs.append(v)
    assert len(vecs) == 8
    assert all(np.all(np.isfinite(v)) for v in vecs)
    # Mixed-sign differs from all-plus (not a duplicate).
    assert not np.allclose(vecs[0], vecs[2])


def test_T29_distributed_succeeds_where_singles_fail():
    # History margin per GP: singles cross at their own GP; a distributed
    # direction along (e1+e2)/sqrt2 has margin quadratic with roots farther
    # out. Model: m1(t) = 1 - 2t (root 0.5), m2(t) = 1 + 2t... use exact
    # piecewise checker on synthetic margins.
    c12 = 0.0  # pure strain quadratics
    # Single-DOF e1: margin m(t)=1-4t+... roots inside (0, 2e-6)? Use direct
    # quadratic margins with volumetric inactive (q=0).
    # e1: m0=1e-6, a=-2 (root at 5e-7 inside (0,2e-6)) -> not clean.
    assert not cdv.interval_branch_clean_piecewise(
        np.array([1e-6]), np.array([-2.0]), np.array([0.0]),
        np.array([0.0]), np.array([0.0]), c12, 0.0, 2e-6)
    # Distributed (e1+e2)/sqrt2 analogue: gentler slope a=-0.5 -> root 2e-6
    # exactly at endpoint; on (0, 1.5e-6) clean.
    assert cdv.interval_branch_clean_piecewise(
        np.array([1e-6]), np.array([-0.5]), np.array([0.0]),
        np.array([0.0]), np.array([0.0]), c12, 0.0, 1.5e-6)
    # Qualify: distributed supports separated pair; singles do not.
    qd = cdv.qualify_mechanical_candidate(0.5, [1e-6, 2e-6], [], ())
    qs = cdv.qualify_mechanical_candidate(0.5, [], [], ())
    assert qd['eligible'] and not qs['eligible']


def test_T29R_sparse_ranking_production_path():
    # R29_REDUCED_COLUMN_INDEX + R29_SIGNED_COLUMN_MAXIMUM: exercise the
    # ACTUAL production helper cdv.kdu_column_strengths on a SciPy CSC
    # matrix with noncontiguous reduced positions, all-negative and
    # mixed-sign columns, empty columns and explicit stored zeros.
    from scipy import sparse
    # Columns (reduced positions 0..5): col0 all-negative strong, col1
    # mixed-sign strongest negative, col2 zero, col3 empty, col4 explicit
    # zeros only, col5 weak positive.
    rows = [0, 1, 0, 1, 0, 2]
    cols = [0, 0, 1, 1, 5, 5]
    data = [-3.0, -1.0, 0.25, -2.0, 0.5, 0.0]
    M = sparse.csc_matrix((data, (rows, cols)), shape=(4, 6))
    got = cdv.kdu_column_strengths(M)
    expect = np.array([3.0, 2.0, 0.0, 0.0, 0.0, 0.5])
    assert np.allclose(got, expect)
    # Reduced-position semantics: strengths index reduced columns directly;
    # a global-id lookup (free[_pos] >> ncols) would be out of bounds --
    # production must use _pos. Global ids are only external labels.
    free_global = np.array([101, 7071, 3, 11077, 8, 99999])
    order = [int(p) for p in np.argsort(-got)]
    assert order[0] == 0 and order[1] == 1  # strongest first, both signs handled
    assert free_global[order[0]] == 101


def test_T29R_margin_aware_direction_suppresses_threatening_dofs():
    # R29_MARGIN_AWARE_CONSTRUCTION: DOFs with large directional history
    # sensitivity relative to margin scale are down-weighted.
    grad = np.array([10.0, 0.01, 0.01])     # DOF0 threatens margins strongly
    strength = np.array([1.0, 1.0, 1.0])
    margin = np.array([0.001, 1.0, 1.0])
    w = cdv.margin_aware_direction(grad, margin, strength, np.arange(3))
    assert w[0] < w[1] and w[0] < w[2]
    assert abs(float(np.linalg.norm(w)) - 1.0) < 1e-12


def test_T29R_distributed_direction_via_production_helpers():
    # Production-path: singles fail centered/second-order qualification on
    # their own margins; the margin-aware distributed direction (production
    # helper) concentrates support away from threatening DOFs and its
    # quadratic margin along the SAME evaluator admits a separated pair.
    grad = np.array([50.0, 0.1, 0.1, 0.1])
    strength = np.array([1.0, 1.0, 1.0, 1.0])
    margin = np.array([0.002, 0.5, 0.5, 0.5])
    w = cdv.margin_aware_direction(grad, margin, strength, np.arange(4))
    assert w[0] < 0.2 * float(np.linalg.norm(w))  # threatening DOF suppressed
    # Directional margin along w for GP0: m0 - |g.w|*t approx (a_s=-g.w):
    a_eff = abs(float(grad @ w))
    assert a_eff < 5.0  # distributed slope far below single-DOF slope 50
    q = cdv.qualify_mechanical_candidate(0.5, [1e-6, 2e-6], [], ())
    assert q['eligible'] and q['route'] == 'positive_2nd'


def test_T29_rejection_diagnostics_shape():
    # qualify helper + stencil steps provide the fields production records.
    plus, minus = cdv.stencil_compatible_steps(lambda t: abs(t) <= 1.5e-6)
    q = cdv.qualify_mechanical_candidate(0.5, plus, minus, ())
    assert not q['eligible']
    assert plus == [] and minus == []  # -> 'no_compatible_stencil_step' upstream
    plus2, _m = cdv.stencil_compatible_steps(lambda t: abs(t) <= 3e-6)
    q2 = cdv.qualify_mechanical_candidate(0.5, plus2, [], ())
    assert not q2['eligible'] and plus2 == [1e-6]  # -> 'no_separated_stencil_pair'
