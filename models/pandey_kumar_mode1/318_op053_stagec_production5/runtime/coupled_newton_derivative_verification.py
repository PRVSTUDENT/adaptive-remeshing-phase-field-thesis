"""Pure verification helpers for coupled Newton derivative qualification.

These functions are intentionally independent of the heavy Case 3 assembler so
unit tests can import them without running the full diagnostic script.

The module provides:
  * exact projection branch classification (including switch points)
  * analytical directional projection derivatives
  * history max() branch masks and directional derivative evaluation
  * a small two-h acceptance helper for one-sided finite differences
"""

from __future__ import division, print_function

import numpy as np


def history_branch_masks(psi_p, hb, exact_tol=1e-12, switching_tol=1e-14):
    """Return (active, switching, exact_switch, inactive).

    active        : psi_p > hb
    switching     : psi_p <= hb and psi_p >= hb - switching_tol*max(1,abs(psi_p))
    exact_switch  : psi_p == hb (nearby values are not exact switches)
    inactive      : not active and not exact_switch

    exact_tol is retained for compatibility; it cannot turn a nearby point into
    a mathematical equality for the purpose of a directional derivative.
    """
    psi_p = np.asarray(psi_p, dtype=np.float64)
    hb = np.asarray(hb, dtype=np.float64)
    active = psi_p > hb
    switching = (psi_p <= hb) & (psi_p >= hb - switching_tol * np.maximum(1.0, np.abs(psi_p)))
    exact_switch = psi_p == hb
    inactive = (~active) & (~exact_switch)
    return active, switching, exact_switch, inactive


def history_directional_derivative(active_mask, exact_switch_mask, dpsi_direction):
    """Evaluate the mathematically consistent directional derivative of
    H(u)=max(H15, psi_plus(u)) for a known direction dpsi_direction on psi_plus.

    active mask          -> derivative = dpsi_direction
    inactive mask        -> derivative = 0
    exact switching mask -> derivative = max(0, dpsi_direction)
    """
    out = np.zeros_like(np.asarray(active_mask, dtype=np.float64))
    dpsi = np.asarray(dpsi_direction, dtype=np.float64)
    out[active_mask] = dpsi[active_mask]
    out[exact_switch_mask] = np.maximum(0.0, dpsi[exact_switch_mask])
    return out


def history_branch_preserved(margin, dpsi, h):
    """Return a bool mask: the history branch H(u)=max(H15, psi_plus(u)) is preserved
    under a positive step h for each Gauss point.

    ``margin = psi_p - H15`` is positive for active points, negative for inactive points
    and zero for exact switches. A step h preserves the strict branch when
    ``sign(margin) == sign(margin + h*dpsi)``; exact switches (margin == 0) are excluded
    here and must be handled through the exact-switch directional derivative.
    """
    margin = np.asarray(margin, dtype=np.float64)
    dpsi = np.asarray(dpsi, dtype=np.float64)
    perturbed = margin + h * np.asarray(dpsi, dtype=np.float64)
    active_preserved = (margin > 0.0) & (perturbed > 0.0)
    inactive_preserved = (margin < 0.0) & (perturbed < 0.0)
    return active_preserved | inactive_preserved


def projection_classify(z, lower, upper, fixed, exact_tol=0.0):
    """Return integer branch codes per DOF.

    0 = interior / free
    1 = lower-bound branch
    2 = upper-bound branch
    3 = fixed near-equality DOF
    4 = exact lower switching point (z == lower)
    5 = exact upper switching point (z == upper)

    Exact switches use mathematical equality. A nonzero tolerance cannot
    redefine a nearby point as an exact switch; it is retained for API compatibility.
    """
    z = np.asarray(z, dtype=np.float64)
    lower = np.asarray(lower, dtype=np.float64)
    upper = np.asarray(upper, dtype=np.float64)
    fixed = np.asarray(fixed, dtype=bool)
    if (z.ndim != 1 or lower.shape != z.shape or upper.shape != z.shape
            or fixed.shape != z.shape or not np.all(np.isfinite(z))
            or not np.all(np.isfinite(lower)) or not np.all(np.isfinite(upper))
            or np.any(lower > upper)):
        raise ValueError('invalid projection bounds or state')

    branch = np.zeros(len(z), dtype=np.int8)
    branch[fixed] = 3

    low_exact = z == lower
    up_exact = z == upper
    branch[(~fixed) & low_exact] = 4
    branch[(~fixed) & up_exact] = 5

    not_fixed = ~fixed
    lower_branch = (z < lower) & not_fixed & (~low_exact)
    upper_branch = (z > upper) & not_fixed & (~up_exact)
    branch[lower_branch] = 1
    branch[upper_branch] = 2
    return branch


def projection_directional_derivative(branch, delta_d, delta_lam, variable):
    """Signed directional derivative of clip(d+lambda, lower, upper)-d.

    Fixed near-equality rows use the solver's lower-d residual. `variable`
    specifies the perturbed block ('d', 'lam', or 'both'); a block-specific
    direction requires the other component to be zero.
    """
    delta_d = np.asarray(delta_d, dtype=np.float64)
    delta_lam = np.asarray(delta_lam, dtype=np.float64)
    branch = np.asarray(branch, dtype=np.int8)
    if (branch.ndim != 1 or delta_d.shape != branch.shape or delta_lam.shape != branch.shape
            or not np.all(np.isfinite(delta_d)) or not np.all(np.isfinite(delta_lam))
            or np.any((branch < 0) | (branch > 5))):
        raise ValueError('invalid projection direction or branch')
    if variable not in ('d', 'lam', 'both'):
        raise ValueError("variable must be 'd', 'lam' or 'both'")
    if (variable == 'd' and np.any(delta_lam)) or (variable == 'lam' and np.any(delta_d)):
        raise ValueError('direction must belong to selected block')
    dz = delta_d + delta_lam
    out = np.zeros_like(dz)
    out[branch == 0] = delta_lam[branch == 0]
    bound = (branch == 1) | (branch == 2) | (branch == 3)
    out[bound] = -delta_d[bound]
    low = branch == 4
    out[low] = np.maximum(0.0, dz[low]) - delta_d[low]
    up = branch == 5
    out[up] = np.minimum(0.0, dz[up]) - delta_d[up]
    return out


def build_projection_direction(branch, z, lower, upper, fixed, component,
                               h_target=1e-3):
    """Margin-aware projection test direction supported on one branch subset.

    Operation 016 (F04): direction support, signs and an admissible step are
    derived from the ACTUAL ``z = d + lambda`` distances to the projection
    bounds, so that a normalized perturbation at ``h_target`` stays on the
    selected branch on every supported DOF. (A unit vector of ones normalized
    over a large subset can still cross a bound; normalization alone gives no
    branch-preservation guarantee.)

    ``component`` is ``'d'`` or ``'lam'``. The returned direction is unit-norm
    over the supported subset and is guaranteed ``h_target``-branch-compatible
    componentwise BEFORE normalization; callers must still verify the actual
    signatures after normalization (the diagnostic does).

    * ``'d'`` on bound rows (strict lower / strict upper / fixed): the selected
      derivative is ``P_d = -1`` there, so the direction is informative; strict
      rows are admitted only with distance ``> h_target`` to the adjacent
      switching bound (``dz = delta_d``); fixed rows (``P_d = -1`` identically)
      are always admitted.
    * ``'lam'`` on interior rows: the selected derivative is ``P_lambda = 1``
      there, informative; rows are admitted only with distance ``> h_target``
      to BOTH bounds (``dz = delta_lam``).

    Returns ``(direction, h_admissible_base, support_mask)`` where
    ``h_admissible_base`` is the largest step (base-units before unit
    normalization) that keeps every supported component on its branch, or
    ``(None, 0.0, support_mask)`` when the subset is empty or uninformative.
    """
    z = np.asarray(z, dtype=np.float64)
    lower = np.asarray(lower, dtype=np.float64)
    upper = np.asarray(upper, dtype=np.float64)
    fixed = np.asarray(fixed, dtype=bool)
    branch = np.asarray(branch, dtype=np.int8)
    if component == 'd':
        dist = np.where(branch == 1, lower - z,        # strict lower: distance up to the switch
                        np.where(branch == 2, z - upper,  # strict upper: distance down to the switch
                                 np.inf))                 # fixed: derivative -1 identically
        support = (branch == 1) | (branch == 2) | (branch == 3)
    elif component == 'lam':
        dist = np.minimum(z - lower, upper - z)  # interior distance to the nearest bound
        support = branch == 0
    else:
        raise ValueError("component must be 'd' or 'lam'")
    empty = np.zeros(len(z), dtype=bool)
    if not np.any(support):
        return None, 0.0, empty
    # Operation 017 (G04): filter INDIVIDUAL components by their actual margin
    # (dist > h_target); one near-bound component no longer discards the whole
    # subset. The admissible step is then computed on the NORMALIZED direction:
    # h_adm = min over supported finite-dist components of dist/|delta_norm|.
    keep = support & (dist > h_target)
    if not np.any(keep):
        return None, 0.0, empty
    raw = np.where(keep, 1.0, 0.0)
    direction = raw / float(np.linalg.norm(raw))
    nz = np.abs(direction) > 0.0
    finite = nz & np.isfinite(dist)
    if np.any(finite):
        h_adm = float(np.min(dist[finite] / np.abs(direction[finite])))
    else:
        h_adm = float('inf')
    return direction, h_adm, keep


def classify_fd_interval(plus_ok, minus_ok):
    """Operation 017 (G02): classify a sampled FD interval by its ACTUAL endpoints.

    ``plus_ok``/``minus_ok`` state whether the +h / -h perturbed state matches the
    selected-branch signature at the base state. Returns:
      'central'          -- both endpoints branch-compatible (2h central difference);
      'one_sided_plus'   -- only + endpoint compatible ((F(x+hv)-F(x))/h);
      'one_sided_minus'  -- only - endpoint compatible ((F(x)-F(x-hv))/h);
      'crossing_secant'  -- neither endpoint compatible (never authenticates).
    """
    if plus_ok and minus_ok:
        return 'central'
    if plus_ok:
        return 'one_sided_plus'
    if minus_ok:
        return 'one_sided_minus'
    return 'crossing_secant'


def block_gate_pass(rel_err, abs_err, analytic_max, res_scale=1e-3,
                    rel_tol=1e-5, abs_tol=1e-9):
    """Operation 017 shared block-acceptance rule (used by the physical diagnostic
    AND the synthetic gate tests, so tests exercise the real production gate).

    Well-resolved nonzero blocks (|Jv|_inf >= res_scale) are judged relatively;
    near-zero blocks absolutely. Returns (gate_pass, well_resolved).
    """
    well = bool(analytic_max >= res_scale)
    if well:
        return bool(rel_err <= rel_tol and np.isfinite(rel_err)), well
    return bool(abs_err <= abs_tol and np.isfinite(abs_err)), well


def structural_zero_pass(analytic_prod_max, fd_block_max, input_informative,
                         sparse_absent, abs_tol=1e-9):
    """Operation 017 (G01): a structural-zero block is verified by an INFORMATIVE
    input perturbation with vanishing analytical AND numerical output -- never by
    requiring the (zero) analytical product to be 'well-resolved'. The operation
    016 gate required ``well_resolved`` (max|Jv| >= 1e-3) for a block whose product
    is identically zero, making a correct block unable to pass.
    """
    return bool(input_informative and sparse_absent
                and analytic_prod_max <= abs_tol
                and np.isfinite(fd_block_max) and fd_block_max <= abs_tol)


def negative_side_projection_expected(branch, delta_d, delta_lam, variable):
    """Operation 018 (H01): expected value of the NEGATIVE-side projection quotient.

    The negative-side finite difference is ``FDminus = (P(x)-P(x-h*v))/h``. Its
    limit is ``-DP(x;-v)`` -- the negative of the directional derivative along the
    NEGATED perturbation -- NOT ``-DP(x;v)``. At a smooth point
    ``DP(x;-v) = -DP(x;v)``, so ``FDminus -> +DP(x;v)``. Operation 017 compared
    against ``-projection_directional_derivative(branch, v)``, which is wrong
    (e.g. interior row, delta_lambda=1: quotient +1 vs expected -1).
    """
    return -projection_directional_derivative(
        branch, -np.asarray(delta_d, dtype=np.float64),
        -np.asarray(delta_lam, dtype=np.float64), variable)


def relevant_branch_ok(block, hist_compatible, proj_compatible):
    """Operation 018 (H04): residual-specific branch relevance.

    ``block`` is a ``(row_name, col_name)`` pair. Smooth blocks (Kuu, Kud, Kdd,
    multiplier identity, structural zeros) need no nonsmooth branch compatibility
    under their corresponding single-column perturbations. Kdu needs history
    compatibility; the projection blocks need projection compatibility.
    """
    row, col = block
    key = row + ':' + col
    if key == 'row_d:col_u':           # Kdu: history-max derivative
        return bool(hist_compatible)
    if row == 'row_lam':               # P_d, P_lambda: projection derivative
        return bool(proj_compatible)
    return True


def _block_class(row, bname):
    """Effective classification of ONE block in a row (op 021 L01).

    Prefers the block's own ``block_classification`` (emitted by the production
    per-block quotient selection); falls back to the row-global
    ``classification`` only for historical fixtures without per-block data.
    """
    ev = row.get('block_errors', {}).get(bname) or {}
    bc = ev.get('block_classification', None)
    if bc is not None:
        return bc
    return row.get('classification', 'crossing_secant')


def accepted_samples_for_direction(per_h_rows, min_h=1e-6, max_h=1e-3):
    """Operation 018 (H05) + 019 (J02) + 021 (L01): ACTUAL accepted samples.

    Acceptance is RESIDUAL-BLOCK-specific using each block's OWN
    ``block_classification`` (falling back to the row-global classification
    only for legacy rows). A block credits only when its gate passes, its
    relevant-branch requirement holds, and its numerical evidence is finite.
    Central route: one admissible sample whose BLOCK classification is
    'central'. One-sided route: per block, at least two separated admissible
    h whose BLOCK classification is the same one-sided orientation. The
    row-global ``crossing_secant`` flag never suppresses a block whose own
    classification is non-crossing (L01/L02); it remains diagnostic metadata.
    """
    def _adm(r):
        return min_h <= r.get('h', -1.0) <= max_h

    def _block_passes(r, bname):
        ev = r.get('block_errors', {}).get(bname)
        if ev is None:
            return False
        if not (ev.get('gate_pass', False) and ev.get('relevant_branch_ok', True)):
            return False
        # Operation 027 (T01/T08): a second-order row credits ONLY when its
        # second endpoint was actually evaluated AND authenticated. On the
        # physical path the per-h row carries first/second-endpoint
        # provenance; legacy/synthetic rows without provenance are governed
        # by their block_classification (a *_2nd classification there already
        # implies the second endpoint residual was supplied).
        _bcls_r = _block_class(r, bname)
        if _bcls_r in ('one_sided_plus_2nd', 'one_sided_minus_2nd'):
            _prov = r.get('endpoint_provenance', {}) or {}
            _side = 'plus' if _bcls_r == 'one_sided_plus_2nd' else 'minus'
            _sp = _prov.get(_side, None)
            if _sp is not None:
                if not (_sp.get('second_evaluated', False)
                        and _sp.get('second_compatible', False)):
                    return False
        # Operation 027 qualification closure (R27R_KDU_GATE_SCOPE_REGRESSION):
        # the strengthened interval-authentication requirement applies to
        # row_d:col_u (Kdu) ONLY, identified by the explicit production
        # column marker. Kdd / row_d:col_lam evidence keeps its existing
        # rules. On the targeted mechanical path (marker present, provenance
        # present), Kdu earns coverage ONLY with explicit true interval
        # qualification matching the credited orientation; first-order and
        # missing/None qualification earn none. Legacy rows without the
        # marker (historical fixtures) are unaffected.
        if bname == 'row_d' and r.get('target_block') == 'row_d:col_u':
            _prov_all = r.get('endpoint_provenance', None)
            # R27S_MISSING_PROVENANCE_FAIL_CLOSED: an explicitly targeted Kdu
            # sample WITHOUT provenance earns no credit (fail closed).
            if _prov_all is None:
                return False
            if _prov_all is not None:
                _iq = _prov_all.get('interval_qualified', None)
                _iqp = _prov_all.get('plus', {}) or {}
                _iqm = _prov_all.get('minus', {}) or {}
                if _bcls_r == 'central':
                    _need = bool(_iq)
                elif _bcls_r == 'one_sided_plus_2nd':
                    _need = bool(_iq and _iqp.get('interval_clean', False))
                elif _bcls_r == 'one_sided_minus_2nd':
                    _need = bool(_iq and _iqm.get('interval_clean', False))
                else:
                    _need = False  # first-order / crossing: no targeted credit
                if not _need:
                    return False
        am = ev.get('analytic_product_max', None)
        fm = ev.get('fd_block_max', None)
        if am is None or fm is None:
            return False  # missing evidence never passes (K03/L04)
        if not (np.isfinite(am) and np.isfinite(fm)) or am < 0 or fm < 0:
            return False
        return True

    block_names = []
    for r in per_h_rows:
        for b in r.get('block_errors', {}):
            if b not in block_names:
                block_names.append(b)

    accepted = []
    def _credit(r, blocks):
        for a in accepted:
            if a.get('_src') is r:
                for b in blocks:
                    if b not in a['accepted_blocks']:
                        a['accepted_blocks'].append(b)
                return
        rr = dict(r)
        rr['_src'] = r
        rr['accepted_blocks'] = list(blocks)
        accepted.append(rr)

    # Central route (per block classification).
    for r in per_h_rows:
        if not _adm(r):
            continue
        credited = [b for b in block_names
                    if _block_class(r, b) == 'central' and _block_passes(r, b)]
        if credited:
            _credit(r, credited)
    # One-sided route (per block classification, same orientation family,
    # separated). Operation 025: *_2nd second-order stencils belong to their
    # orientation family and must participate in a separated admissible pair.
    for orient in ('one_sided_plus', 'one_sided_minus'):
        _family = (orient, orient + '_2nd')
        cands = [r for r in per_h_rows if _adm(r)]
        if len(cands) < 2:
            continue
        for b in block_names:
            good = [r for r in cands if _block_class(r, b) in _family and _block_passes(r, b)]
            if len(good) < 2:
                continue
            hs = sorted({r['h'] for r in good})
            if not any(hs[i] >= 2.0 * hs[i - 1] for i in range(1, len(hs))):
                continue
            for r in good:
                _credit(r, [b])
    for a in accepted:
        a.pop('_src', None)
    return accepted


def aggregate_fd_coverage(direction_results, required_blocks):
    """Operation 018 (H06): measured coverage from accepted samples only.

    ``direction_results`` is an iterable of dicts with keys:
      ``role`` ('mandatory'/'negative_control'), ``col_block``, ``per_h`` (rows
      with classifications/block_errors), ``evidence_rows`` (optional accepted
      rows precomputed by the caller).
    Returns ``(coverage_dict, negative_control_failures, crossing_excluded)``:
      coverage_dict -- {block_key: True} for informative accepted samples only;
      negative_control_failures -- list of (direction_id, h, orientation) for
        crossing intervals that were nevertheless credited (must be empty);
      crossing_excluded -- list of (direction_id, h, orientation) actually
        observed crossing intervals that were excluded from coverage.
    Control directions NEVER contribute positive coverage (declared design).
    """
    coverage = {}
    failures = []
    crossing_excluded = []
    for dr in direction_results:
        per_h = dr.get('per_h', [])
        # Operation 019 (J03) + 021 (L02): record EVERY evaluated crossing with
        # direction, h, orientation AND relevant block. Crossing exclusion is
        # per-block (the block whose own classification is crossing_secant);
        # the row-global crossing_secant flag is diagnostic metadata only and
        # never discards other blocks' accepted evidence.
        for r in per_h:
            if r.get('positive_interval_crosses'):
                crossing_excluded.append((dr.get('id'), r.get('h'), 'positive_interval', None))
            if r.get('negative_interval_crosses'):
                crossing_excluded.append((dr.get('id'), r.get('h'), 'negative_interval', None))
            for _bname in r.get('block_errors', {}):
                if _block_class(r, _bname) == 'crossing_secant':
                    crossing_excluded.append(
                        (dr.get('id'), r.get('h'), 'crossing_secant', _bname))
        if dr.get('role') == 'negative_control':
            # Controls never contribute positive coverage (declared design);
            # a compatible interval on a control direction is not an
            # authenticated crossing (H02/L02).
            continue
        acc = dr.get('evidence_rows')
        if acc is None:
            acc = accepted_samples_for_direction(per_h)
        for r in acc:
            credited = r.get('accepted_blocks')
            for bname, ev in r.get('block_errors', {}).items():
                # Operation 022 (M02): membership FIRST. A block not presented
                # as accepted (excluded crossing) is never a credited-crossing
                # failure -- it belongs only in crossing_excluded. Only a
                # crossing block actually credited would be a failure.
                if credited is not None and bname not in credited:
                    continue
                if _block_class(r, bname) == 'crossing_secant':
                    failures.append((dr.get('id'), r.get('h'), bname))
                    continue
                if not ev.get('gate_pass', False):
                    continue
                if not ev.get('relevant_branch_ok', True):
                    continue
                amax = ev.get('analytic_product_max', None)
                fm = ev.get('fd_block_max', None)
                if amax is None or fm is None:
                    continue
                if not (np.isfinite(amax) and np.isfinite(fm)):
                    continue  # nonfinite evidence never credited (L04)
                if float(amax) > 1e-9:
                    coverage[bname + ':' + dr['col_block']] = True
    return coverage, failures, crossing_excluded


def select_block_quotient(Fp_blk, Fm_blk, F0_blk, h, block, plus_hist_ok,
                          plus_proj_ok, minus_hist_ok, minus_proj_ok,
                          Fp2_blk=None, Fm2_blk=None):
    """Operation 021 (L03) + 025 (R25_KDU): per-block FD quotient selection.

    Returns ``(FD_block, block_classification)`` choosing central / one-sided
    from THIS block's relevant endpoint compatibilities only. Operation 025:
    for the history-dependent Kdu block (row_d:col_u) under a one-sided
    classification, when the second same-side endpoint residual
    (``Fp2_blk`` at +2h / ``Fm2_blk`` at -2h) is supplied, the second-order
    one-sided stencil is used:
      D_plus_2(h)  = [-3F(x) + 4F(x+hv) - F(x+2hv)] / (2h)
      D_minus_2(h) = [3F(x) - 4F(x-hv) + F(x-2hv)] / (2h)
    which cancels the O(h) curvature term of the quadratic history energy on
    a fixed branch segment. Callers must authenticate BOTH same-side
    endpoints against the selected history branch before supplying them.
    """
    _p = relevant_branch_ok(block, plus_hist_ok, plus_proj_ok)
    _m = relevant_branch_ok(block, minus_hist_ok, minus_proj_ok)
    cls = classify_fd_interval(_p, _m)
    if cls == 'central':
        return (Fp_blk - Fm_blk) / (2.0 * h), cls
    if cls == 'one_sided_plus':
        if block == ('row_d', 'col_u') and Fp2_blk is not None:
            # Operation 027 (M05): difference-first evaluation (algebraically
            # identical, less cancellation from common residual offsets).
            return (4.0 * (Fp_blk - F0_blk) - (Fp2_blk - F0_blk)) / (2.0 * h), 'one_sided_plus_2nd'
        return (Fp_blk - F0_blk) / h, cls
    if cls == 'one_sided_minus':
        if block == ('row_d', 'col_u') and Fm2_blk is not None:
            return (4.0 * (F0_blk - Fm_blk) - (F0_blk - Fm2_blk)) / (2.0 * h), 'one_sided_minus_2nd'
        return (F0_blk - Fm_blk) / h, cls
    return (Fp_blk - F0_blk) / h, cls


# Operation 027 (M03): targeted factor-two base-step grid inside the
# registered [1e-6, 1e-3] acceptance interval. The preferred initial pair
# (1e-6, 2e-6) needs same-side endpoints at 1e-6, 2e-6 and 4e-6 (the 2e-6
# endpoint is shared between the two stencils).
TARGETED_H_GRID = (1e-6, 2e-6, 4e-6, 8e-6, 1.6e-5, 3.2e-5, 6.4e-5,
                   0.000128, 0.000256, 0.000512, 0.001)


def stencil_compatible_steps(is_compatible, grid=TARGETED_H_GRID):
    """Operation 027 (M02): which targeted base steps support a second-order
    same-side stencil in one orientation?

    ``is_compatible(t)`` reports whether the state at signed distance ``t``
    (in units of the unit direction) preserves the selected branch signature.
    A base step h supports the positive second-order stencil iff BOTH +h and
    +2h are compatible; analogously for negative. Returns
    ``(plus_steps, minus_steps)``.
    """
    plus_steps, minus_steps = [], []
    for h in grid:
        if is_compatible(h) and is_compatible(2.0 * h):
            plus_steps.append(h)
        if is_compatible(-h) and is_compatible(-2.0 * h):
            minus_steps.append(h)
    return plus_steps, minus_steps


def qualify_mechanical_candidate(kdu_product_max, plus_steps, minus_steps,
                                 central_steps=()):
    """Operation 027 (M02): stencil-aware candidate qualification.

    Returns a dict with ``eligible`` (bool), ``route``
    ('central'|'positive_2nd'|'negative_2nd'|None), ``base_steps`` (the
    selected pair/tuple), and ``interval_width`` (largest compatible
    same-side distance, for ranking). Eligibility requires an informative
    product (>1e-9) AND either a central-compatible endpoint or two
    separated (factor>=2) stencil-supporting base steps in one orientation.
    """
    info = {'eligible': False, 'route': None, 'base_steps': (),
            'interval_width': 0.0, 'kdu_product_max': float(kdu_product_max)}
    if not (np.isfinite(kdu_product_max) and float(kdu_product_max) > 1e-9):
        return info
    if central_steps:
        info.update(eligible=True, route='central',
                    base_steps=(float(central_steps[0]),),
                    interval_width=float(max(central_steps)))
        return info
    for steps, route in ((plus_steps, 'positive_2nd'), (minus_steps, 'negative_2nd')):
        if len(steps) >= 2:
            # Prefer the smallest separated pair (least branch excursion).
            srt = sorted(steps)
            for i in range(len(srt)):
                for j in range(i + 1, len(srt)):
                    if srt[j] >= 2.0 * srt[i]:
                        info.update(eligible=True, route=route,
                                    base_steps=(float(srt[i]), float(srt[j])),
                                    interval_width=float(2.0 * srt[j]))
                        return info
    return info


def margin_coefficients(margin0, dmargin, d2margin):
    """Operation 027 (M02/M04): per-integration-point quadratic margin coeffs.

    For a pure mechanical direction the tensile history margin along the
    direction is ``m(t) = m0 + a*t + b*t^2`` with ``a = dpsi@v`` and
    ``b = 0.5 * d2psi[v, v]`` on a fixed volumetric branch segment (the
    history energy is quadratic in the displacement perturbation). Returns
    ``(a, b)`` arrays broadcast like ``margin0``.
    """
    a = np.asarray(dmargin, dtype=float)
    b = 0.5 * np.asarray(d2margin, dtype=float)
    return a, b


def interval_branch_clean(margin0, a, b, t_lo, t_hi, active0):
    """Operation 027 (M02): True iff NO history branch switch lies strictly
    inside ``(t_lo, t_hi)`` for any integration point, given the quadratic
    margins ``m(t) = m0 + a*t + b*t^2`` and base activities ``active0``
    (``m0 > 0``). A root exactly at an endpoint is handled by the caller's
    endpoint signature checks; an interior double root (tangent touch with
    no sign change, or a vertex touch) still counts as a switch because the
    selected history derivative changes there.

    This is an exact algebraic screen over the actual piecewise-quadratic
    branch structure, not a linearized margin estimate.
    """
    m0 = np.asarray(margin0, dtype=float)
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    lo = float(min(t_lo, t_hi))
    hi = float(max(t_lo, t_hi))
    if not (hi > lo):
        return True
    eps = 1e-12 * (hi - lo)
    # Roots of b*t^2 + a*t + m0 = 0 (stable form, per point).
    with np.errstate(divide='ignore', invalid='ignore'):
        disc = a * a - 4.0 * b * m0
        sq = np.sqrt(np.where(disc >= 0.0, disc, np.nan))
        q = -0.5 * (a + np.copysign(sq, np.where(a == 0.0, 1.0, a)))
        r1 = np.where(b != 0.0, q / np.where(b == 0.0, np.nan, b),
                      np.where(a != 0.0, -m0 / np.where(a == 0.0, np.nan, a), np.nan))
        r2 = np.where(q != 0.0, m0 / np.where(q == 0.0, np.nan, q), np.nan)
    # Linear degenerate case b == 0, a != 0: single root -m0/a (in r1).
    interior = np.zeros(m0.shape, dtype=bool)
    for r in (r1, r2):
        interior |= np.isfinite(r) & (r > lo + eps) & (r < hi - eps)
    return not bool(np.any(interior))


def exact_margin_coefficients(margin0, dpsi0, dpsi1, r, q, c12):
    """Operation 027 closure (R27_QUADRATIC_MARGIN_MODEL): exact branch-
    consistent quadratic strain coefficients of the history margin.

    With ``psi+ = strain_quadratic + 0.5*c12*pos(tr)^2``, ``g0 = dpsi(u)[v]``,
    ``g1 = dpsi(u+v)[v]``, ``r = tr(u)`` and ``q = dtr[v]``:
      ``a_s = g0 - c12*pos(r)*q``
      ``b_s = 0.5*(g1 - g0 - c12*(pos(r+q)-pos(r))*q)``
    so that exactly
      ``m(t) = m0 + a_s*t + b_s*t^2 + 0.5*c12*(pos(r+t*q)^2 - pos(r)^2)``
    on every volumetric segment. The t=1 derivative difference NEVER
    contaminates b_s with a volumetric branch transition.
    """
    r = np.asarray(r, dtype=float); q = np.asarray(q, dtype=float)
    g0 = np.asarray(dpsi0, dtype=float); g1 = np.asarray(dpsi1, dtype=float)
    pos_r = np.maximum(r, 0.0)
    pos_rq = np.maximum(r + q, 0.0)
    a_s = g0 - c12 * pos_r * q
    b_s = 0.5 * (g1 - g0 - c12 * (pos_rq - pos_r) * q)
    return a_s, b_s


def _quad_roots_interior(m0, a, b, lo, hi):
    """Boolean mask: does b*t^2+a*t+m0 have a root strictly inside (lo,hi)?"""
    eps = 1e-12 * (hi - lo)
    with np.errstate(divide='ignore', invalid='ignore'):
        disc = a * a - 4.0 * b * m0
        sq = np.sqrt(np.where(disc >= 0.0, disc, np.nan))
        qq = -0.5 * (a + np.copysign(sq, np.where(a == 0.0, 1.0, a)))
        r1 = np.where(b != 0.0, qq / np.where(b == 0.0, np.nan, b),
                      np.where(a != 0.0, -m0 / np.where(a == 0.0, np.nan, a), np.nan))
        r2 = np.where(qq != 0.0, m0 / np.where(qq == 0.0, np.nan, qq), np.nan)
    interior = np.zeros(np.shape(m0), dtype=bool)
    for rr in (r1, r2):
        interior |= np.isfinite(rr) & (rr > lo + eps) & (rr < hi - eps)
    return interior


def interval_branch_clean_piecewise(margin0, a_s, b_s, r, q, c12, t_lo, t_hi):
    """Operation 027 closure: True iff NO history switch (m(t) crossing or
    touching 0, assembler convention active iff m>0) lies strictly inside
    (t_lo, t_hi) for any GP, using the EXACT piecewise margin
    ``m(t)=m0+a_s*t+b_s*t^2+0.5*c12*(pos(r+t*q)^2-pos(r)^2)``.
    The interval is split at every volumetric transition t_v=-r/q; on each
    subinterval m is a plain quadratic (roots checked exactly). Also
    verifies m(t) keeps the base sign on every subinterval sample point
    (endpoints are the caller's signature checks)."""
    m0 = np.asarray(margin0, dtype=float)
    a_s = np.asarray(a_s, dtype=float); b_s = np.asarray(b_s, dtype=float)
    r = np.asarray(r, dtype=float); q = np.asarray(q, dtype=float)
    lo = float(min(t_lo, t_hi)); hi = float(max(t_lo, t_hi))
    if not (hi > lo):
        return True
    if not (np.all(np.isfinite(m0)) and np.all(np.isfinite(a_s))
            and np.all(np.isfinite(b_s)) and np.all(np.isfinite(r))
            and np.all(np.isfinite(q))):
        return False
    pos_r = np.maximum(r, 0.0)
    # Volumetric term coefficient handling per segment (R27_POSITIVE_SEGMENT_
    # CONSTANT corrected): m(t) = m0 + a_s*t + b_s*t^2
    #   + 0.5*c*(pos(r+tq)^2 - pos_r^2).
    #   pos side (r+tq>=0): 0.5*c*((r+tq)^2 - pos_r^2)
    #     -> A2p = b_s + 0.5*c*q^2, A1p = a_s + c*r*q,
    #        A0p = m0 + 0.5*c*(r^2 - pos_r^2)   [== m0 when r>=0; differs when r<0]
    #   neg side (r+tq<=0): 0.5*c*(0 - pos_r^2) (constant)
    #     -> A2n = b_s, A1n = a_s, A0n = m0 - 0.5*c*pos_r^2
    A2p = b_s + 0.5 * c12 * q * q
    A1p = a_s + c12 * r * q
    A0p = m0 + 0.5 * c12 * (r * r - pos_r * pos_r)
    A2n, A1n, A0n = b_s, a_s, m0 - 0.5 * c12 * pos_r * pos_r
    with np.errstate(divide='ignore', invalid='ignore'):
        tv = np.where(q != 0.0, -r / np.where(q == 0.0, np.nan, q), np.nan)
    inside = np.isfinite(tv) & (tv > lo) & (tv < hi)
    # R27_PARTITION_BOUNDARY_ROOT: an interior volumetric partition point is
    # EXCLUDED from both subinterval root checks, so authenticate the exact
    # margin there explicitly. A zero (or base-sign-opposing) margin at any
    # interior partition point rejects the interval (touch contract).
    def _m_at(t_arr):
        t_arr = np.asarray(t_arr, dtype=float)
        return (m0 + a_s * t_arr + b_s * t_arr * t_arr
                + 0.5 * c12 * (np.maximum(r + t_arr * q, 0.0) ** 2 - pos_r * pos_r))
    if np.any(inside):
        _tol = 1e-9 * np.maximum(1.0, np.abs(m0))
        _mv = np.where(inside, _m_at(np.where(inside, tv, 0.0)), np.nan)
        _base_pos = m0 > 0.0
        # R27R_NONFINITE_INTERVAL_AUTHENTICATION: a nonfinite partition-point
        # margin is inconclusive -> unqualified interval (fail closed).
        if bool(np.any(inside & ~np.isfinite(_mv))):
            return False
        _bad_touch = inside & np.isfinite(_mv) & (
            (np.abs(_mv) <= _tol) | (_mv * np.where(_base_pos, 1.0, -1.0) <= 0.0))
        if bool(np.any(_bad_touch)):
            return False
    # Segment partition points per GP differ; check conservatively per GP by
    # evaluating root-interior masks on the two candidate subintervals
    # [lo, tv] (side determined by sign) and [tv, hi]. A GP with tv outside
    # (lo,hi) lies wholly on ONE side: side = sign of r + t*q anywhere inside.
    if np.all(inside == False):  # noqa: E712 - vectorized fast path
        tmid = 0.5 * (lo + hi)
        is_pos = (r + tmid * q) >= 0.0
        A2 = np.where(is_pos, A2p, A2n); A1 = np.where(is_pos, A1p, A1n)
        A0 = np.where(is_pos, A0p, A0n)
        return not bool(np.any(_quad_roots_interior(A0, A1, A2, lo, hi)))
    bad = False
    for idx in np.ndindex(m0.shape):
        lo_i, hi_i, tv_i = lo, hi, float(tv[idx])
        if not (np.isfinite(tv_i) and lo_i < tv_i < hi_i):
            tmid = 0.5 * (lo_i + hi_i)
            is_pos = (float(r[idx]) + tmid * float(q[idx])) >= 0.0
            segs = [(lo_i, hi_i, is_pos)]
        else:
            # side before tv: sign of r+tq just below tv; after tv: opposite.
            before_pos = float(q[idx]) < 0.0  # r+tq>=0 for t<tv iff q<0 (r=-tv*q)
            segs = [(lo_i, tv_i, before_pos), (tv_i, hi_i, not before_pos)]
        for (s_lo, s_hi, is_pos) in segs:
            if is_pos:
                A2, A1, A0 = float(A2p[idx]), float(A1p[idx]), float(A0p[idx])
            else:
                A2, A1, A0 = float(A2n[idx]), float(A1n[idx]), float(A0n[idx])
            hit = _quad_roots_interior(np.array([A0]), np.array([A1]),
                                       np.array([A2]), s_lo, s_hi)
            if bool(np.any(hit)):
                bad = True
                break
        if bad:
            break
    return not bad


def kdu_column_strengths(kdu_sparse):
    """Operation 029 correction (R29_REDUCED_COLUMN_INDEX +
    R29_SIGNED_COLUMN_MAXIMUM): maximum ABSOLUTE magnitude per column of a
    sparse Kdu block, in REDUCED column coordinates (the matrix columns are
    already reduced free-DOF positions). Direct CSC indptr/data traversal;
    empty columns and explicit zeros yield 0.0; nonfinite entries yield
    nan (fail-closed upstream). Returns a 1-D float array."""
    csc = kdu_sparse.tocsc()
    out = np.zeros(csc.shape[1], dtype=float)
    indptr = np.asarray(csc.indptr); data = np.asarray(csc.data, dtype=float)
    for j in range(csc.shape[1]):
        seg = data[indptr[j]:indptr[j + 1]]
        if seg.size:
            out[j] = float(np.max(np.abs(seg))) if np.all(np.isfinite(seg)) else float('nan')
    return out


def margin_aware_direction(grad_psi_free, margin0, strength, free_dofs):
    """Operation 029 correction (R29_MARGIN_AWARE_CONSTRUCTION): one
    genuinely history-margin-informed distributed candidate.

    Weights each free DOF by its Kdu column strength, then suppresses DOFs
    whose directional history sensitivity is large relative to the local
    margin scale: w_i = strength_i / (1 + |dpsi_i| / (median|margin|+eps)).
    DOFs that most threaten the limiting history margins are down-weighted;
    the result is unit-normalized. Deterministic; screening downstream
    remains exact."""
    g = np.asarray(grad_psi_free, dtype=float)
    s = np.asarray(strength, dtype=float)
    m = np.asarray(margin0, dtype=float)
    scale = float(np.median(np.abs(m))) if m.size else 0.0
    if not np.isfinite(scale) or scale <= 0:
        scale = float(np.max(np.abs(m))) if m.size and np.any(np.isfinite(m)) else 1.0
    w = np.where(np.isfinite(s) & np.isfinite(g), s, 0.0) / (
        1.0 + np.abs(np.where(np.isfinite(g), g, 0.0)) / (scale + 1e-300))
    n = float(np.linalg.norm(w))
    return (w / n) if n > 0 else w


def rank_mechanical_candidates(candidates):
    """Operation 027 (M04): deterministic ranking of qualified candidates.

    ``candidates`` is an iterable of dicts with keys ``route``,
    ``interval_width`` and ``kdu_product_max`` (plus caller passthrough).
    Central route first, then widest authenticated interval, then strongest
    informative product. Returns a NEW list sorted by that key (stable).
    """
    _rank = {'central': 0, 'positive_2nd': 1, 'negative_2nd': 1}
    def _key(c):
        route = c.get('route') if isinstance(c, dict) else None
        width = float(c.get('interval_width', 0.0)) if isinstance(c, dict) else 0.0
        kmax = float(c.get('kdu_product_max', 0.0)) if isinstance(c, dict) else 0.0
        if not np.isfinite(width):
            width = 0.0
        if not np.isfinite(kmax):
            kmax = 0.0
        return (_rank.get(route, 9), -width, -kmax)
    return sorted(list(candidates), key=_key)


def _direction_informative(direction_result, row_name, row=None):
    """Operation 023 (M03 remainder): SAMPLE-SPECIFIC input informativeness.

    The perturbation direction preserved with THIS accepted sample is the only
    admissible evidence: dRu/dlambda requires a nonempty, finite, nonzero
    lambda-column slice of that sample's own direction; dP/du requires the
    u-column slice. Another direction in the same column can never supply
    informativeness. Missing/zero/nonfinite direction evidence fails closed.
    The direction is read from the row's preserved ``vector`` (production dirs
    and updated fixtures carry it per direction result; per-row ``vector``
    overrides when present).
    """
    vec = None
    if row is not None and row.get('vector', None) is not None:
        vec = row.get('vector')
    elif direction_result is not None:
        vec = direction_result.get('vector', None)
    if vec is None:
        return False
    try:
        v = np.asarray(vec, dtype=np.float64).ravel()
    except Exception:
        return False
    if v.size == 0 or not np.all(np.isfinite(v)):
        return False
    cb = (direction_result or {}).get('col_block', '')
    # Relevant input-column slice of THIS sample's direction.
    if row_name == 'row_u' and cb == 'col_lam':
        # lambda block: last third-sized segment when length is divisible by 3
        # segments is unknown here; use the caller-provided slice if present.
        sl = (direction_result or {}).get('lam_slice', None)
        seg = v[sl] if sl is not None else v
        return bool(seg.size > 0 and np.all(np.isfinite(seg)) and float(np.max(np.abs(seg))) > 0.0)
    if row_name == 'row_lam' and cb == 'col_u':
        sl = (direction_result or {}).get('u_slice', None)
        seg = v[sl] if sl is not None else v
        return bool(seg.size > 0 and np.all(np.isfinite(seg)) and float(np.max(np.abs(seg))) > 0.0)
    return bool(np.max(np.abs(v)) > 0.0)


def complete_fd_acceptance(direction_results, required_blocks,
                           zero_blocks=('dRu_dlambda', 'dP_du'),
                           sparse_absent=None, input_informative=None):
    """Operation 021 (L04) + 022 (M03): the ONE complete acceptance function.

    Combines measured seven-block coverage (exact equality) with explicit
    structural-zero verification from accepted samples, returning a
    machine-readable outcome dict. Used identically by the production
    diagnostic and the synthetic qualification fixture: baseline must PASS;
    every corruption (nonzero block, either zero, missing/nonfinite evidence)
    must FAIL. Operation 022 (M03): sparse-absence and input-informativeness
    evidence must be EXPLICIT -- a missing flag evaluates False (fail closed),
    never affirmative by default.
    """
    sparse_absent = sparse_absent or {}
    input_informative = input_informative or {}
    coverage, failures, crossing = aggregate_fd_coverage(direction_results,
                                                          required_blocks)
    covered = {k for k, v in coverage.items() if v}
    nonzero_ok = bool(covered == set(required_blocks))
    # Structural zeros from accepted mandatory samples, block-specific (K03).
    zero_ok = {}
    for dr in direction_results:
        if dr.get('role') == 'negative_control':
            continue
        acc = dr.get('evidence_rows') or accepted_samples_for_direction(dr.get('per_h', []))
        for r in acc:
            cred = r.get('accepted_blocks') or []
            for rname in ('row_u', 'row_lam'):
                if rname not in cred:
                    continue
                blk = ('dRu_dlambda' if (dr.get('col_block') == 'col_lam' and rname == 'row_u')
                       else ('dP_du' if (dr.get('col_block') == 'col_u' and rname == 'row_lam')
                             else None))
                if blk is None:
                    continue
                ev = r.get('block_errors', {}).get(rname, {})
                am = ev.get('analytic_product_max', None)
                fm = ev.get('fd_block_max', None)
                # Operation 023 (M03 remainder): SAMPLE-SPECIFIC informativeness
                # from THIS sample's preserved direction. A global caller flag
                # may only RESTRICT (explicit False), never supply evidence.
                _sample_ok = _direction_informative(dr, rname, r)
                _global_ok = bool(input_informative.get(blk, True))
                _col_ok = bool(_sample_ok and _global_ok)
                _sa = bool(sparse_absent.get(blk, False))
                if am is None or fm is None or not np.isfinite(am) or not np.isfinite(fm):
                    zero_ok.setdefault(blk, False)
                    continue
                if structural_zero_pass(float(am), float(fm), _col_ok, _sa):
                    zero_ok[blk] = True
                else:
                    zero_ok.setdefault(blk, False)
    zeros_complete = bool(all(zero_ok.get(z) for z in zero_blocks))
    overall = bool(nonzero_ok and zeros_complete and not failures)
    return {'pass': overall, 'nonzero_coverage': sorted(covered),
            'nonzero_exact': nonzero_ok, 'zero_blocks': dict(zero_ok),
            'zeros_complete': zeros_complete,
            'credited_crossing_failures': [list(f) for f in failures],
            'crossing_excluded': [list(c) for c in crossing]}


def build_selected_multiplier_direction(branch, z, lower, upper, fixed,
                                        h_target=1e-3):
    """Operation 025 (R25_LAMBDA): informative pure-multiplier direction from
    the SELECTED free projection derivative.

    The production assembler selects P_lambda=1 on every nonfixed DOF with
    lower <= z <= upper (including exact switches), and 0 on strict-bound or
    fixed rows. This constructor follows that selected derivative:
      * strict-interior rows: sign toward the LARGER interior margin;
      * exact-lower rows (z==lower): +1 (toward interior);
      * exact-upper rows (z==upper): -1 (toward interior).
    A component is admitted only if the normalized perturbation at h_target
    in its chosen sign stays on the selected branch (strict interior: does
    not cross the bound in that direction; exact switches: moves inward).
    Returns ``(direction, support_mask, signs)`` or ``(None, empty, signs)``
    when no informative support exists. The identity block (row_d:col_lam)
    and structural zero (dRu/dlambda) verify against the SAME direction;
    P_lambda authenticates only the one-sided selected-branch quotient.
    """
    z = np.asarray(z, dtype=np.float64)
    lower = np.asarray(lower, dtype=np.float64)
    upper = np.asarray(upper, dtype=np.float64)
    fixed = np.asarray(fixed, dtype=bool)
    branch = np.asarray(branch, dtype=np.int8)
    n = len(z)
    signs = np.zeros(n)
    admissible = np.zeros(n, dtype=bool)
    # Exact switches: inward signs (always admissible for small h).
    ex_lo = (branch == 4)
    ex_up = (branch == 5)
    signs[ex_lo] = 1.0
    signs[ex_up] = -1.0
    admissible[ex_lo | ex_up] = True
    # Strict interior: sign toward larger margin; admissible if the
    # normalized step (unknown until support known) fits -- screened here
    # with the unnormalized unit step as a necessary condition, then the
    # caller verifies actual endpoint classifications.
    interior = (branch == 0)
    if np.any(interior):
        d_lo = z - lower
        d_up = upper - z
        toward_up = d_up >= d_lo
        signs[interior] = np.where(toward_up[interior], 1.0, -1.0)
        # distance in the chosen direction
        dist = np.where(toward_up, d_up, d_lo)
        admissible[interior] = dist[interior] > 0.0
    support = admissible & (signs != 0.0) & (~fixed)
    # Selected P_lambda is 1 exactly on nonfixed selected-free rows; bound
    # rows (1,2) and fixed (3) carry derivative 0 -> never support.
    support &= (branch == 0) | (branch == 4) | (branch == 5)
    if not np.any(support):
        return None, np.zeros(n, dtype=bool), signs
    raw = np.where(support, signs, 0.0)
    direction = raw / float(np.linalg.norm(raw))
    # Final normalized admissibility at h_target for strict-interior rows:
    # h*|delta| must not cross the bound in the chosen direction.
    keep = support.copy()
    inter_idx = np.flatnonzero(interior & support)
    if len(inter_idx):
        d_lo = z - lower; d_up = upper - z
        dist = np.where(signs > 0, d_up, d_lo)
        ok = h_target * np.abs(direction[inter_idx]) < dist[inter_idx]
        keep[inter_idx[~ok]] = False
    if not np.any(keep):
        return None, np.zeros(n, dtype=bool), signs
    direction = np.where(keep, direction, 0.0)
    direction = direction / float(np.linalg.norm(direction))
    return direction, keep, signs


def build_pure_multiplier_direction(n):
    """Operation 025 (R25_LAMBDA fallback): informative pure multiplier
    direction for the smooth identity / structural-zero blocks when no
    projection-sensitive direction is attainable. Unit vector on the first
    DOF is NOT used (could be bound/fixed); caller selects support. This
    helper returns the all-ones normalized direction over all DOFs, to be
    masked by the caller to selected-free rows."""
    v = np.ones(int(n))
    return v / float(np.linalg.norm(v))


def two_h_one_sided_acceptance(per_h_rows, row_name=None, min_h=1e-6, max_h=1e-3):
    """Conservative acceptance rule for one-sided finite differences (op 017 G02).

    Operation 016's rule was unreachable: it required ``branch_stable == False``
    (both endpoints compatible) AND ``gate_pass``, while the diagnostic set
    ``gate_pass`` only when stable. Here a row is a viable one-sided sample iff
    its ACTUAL sampled interval is classified ``one_sided_plus``/``one_sided_minus``
    by :func:`classify_fd_interval` (or carries the legacy compatible flags) AND
    its block gates pass. Returns True only when at least two admissible h values
    separated by a factor >= 2 pass -- preventing acceptance of a single noisy
    one-sided estimate.
    """
    viable = []
    for r in per_h_rows:
        if not r.get('gate_pass', False):
            continue
        if not (min_h <= r.get('h', -1.0) <= max_h):
            continue
        cls = r.get('classification', '')
        if cls in ('one_sided_plus', 'one_sided_minus'):
            viable.append(r)
        elif (r.get('one_sided', False) and not r.get('branch_stable', False)
              and r.get('plus_matches_selected_branches') is True
              and not r.get('crossing_secant', False)):
            viable.append(r)
    if len(viable) < 2:
        return False
    hs = sorted({v['h'] for v in viable})
    return any(hs[i] >= 2.0 * hs[i - 1] for i in range(1, len(hs)))


def is_uninformative_direction(vec):
    """True when a candidate direction is empty, nonfinite or zero-norm.

    R01 requires rejecting zero, nonfinite or otherwise uninformative mandatory
    directions rather than silently accepting a degenerate one.
    """
    v = np.asarray(vec, dtype=np.float64)
    if v.size == 0 or not np.all(np.isfinite(v)):
        return True
    return float(np.linalg.norm(v)) <= 0.0


def first_order_compatible(dpsi_direction, exact_inactive_history_switch,
                           dtr_direction, exact_volumetric_switch):
    """First-order history-branch-preservation check (necessary, not sufficient).

    At exact history equality (``psi_p == floor``) the inactive history branch is
    selected by the assembly (``act = psi_p > floor``), so a compatible positive
    direction must satisfy ``Dpsi_plus <= 0`` there. The volumetric strain trace
    is deliberately NOT gated (operation 016 F07): ``max(tr,0)**2`` is C1 at
    ``tr=0`` and the implemented mechanical stress uses the full elastic tensor,
    so an exact volumetric switch is proximity evidence, never a rejection;
    ``dtr_direction``/``exact_volumetric_switch`` are retained in the signature
    for call-site compatibility and diagnostics. This remains a first-order
    screen; actual perturbed signatures are the decisive compatibility test.
    """
    dpsi = np.asarray(dpsi_direction, dtype=np.float64)
    hist_sw = np.asarray(exact_inactive_history_switch, dtype=bool)
    if not np.all(np.isfinite(dpsi)):
        return False
    ok_hist = bool(np.all(dpsi[hist_sw] <= 0.0)) if np.any(hist_sw) else True
    return bool(ok_hist)


def fail_closed_fd_pass(free_direction_available, coverage_complete,
                        negative_controls_authenticated):
    """Fail-closed aggregate directional-FD acceptance (R01/R02).

    A positive result requires (a) a nonzero branch-compatible free-DOF direction,
    (b) complete required selected-block coverage, and (c) no declared incompatible
    negative control having authenticated the selected Jacobian. Unexpected
    negative-control authentication always fails the gate; it is never silently
    dropped from the acceptance expression.
    """
    return bool(free_direction_available and coverage_complete
                and not negative_controls_authenticated)
