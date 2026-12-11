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
    # Admissible scaled step: |h * delta| < dist componentwise on the support.
    finite = np.isfinite(dist[support])
    if not np.any(finite):
        h_base = np.inf
    else:
        h_base = float(np.min(dist[support][finite]))
    if not (h_base > h_target):
        return None, 0.0, empty
    raw = np.where(support, 1.0, 0.0)
    direction = raw / float(np.linalg.norm(raw))
    return direction, h_base, support


def two_h_one_sided_acceptance(per_h_rows, row_name=None, min_h=1e-6, max_h=1e-3):
    """Conservative acceptance rule for one-sided finite differences.

    Returns True only when at least two different h values in [min_h, max_h]
    produce a passing gate for a one-sided row.  This is deliberately stricter
    than the old unconditional rejection; it does not replace analytical branch
    authentication, but it prevents accepting a single noisy one-sided estimate.
    """
    viable = [r for r in per_h_rows
              if (not r.get('branch_stable', False))
              and r.get('one_sided', False)
              and r.get('plus_matches_selected_branches') is True
              and r.get('gate_pass', False)
              and min_h <= r.get('h', -1.0) <= max_h]
    if len(viable) < 2:
        return False
    # Ensure the two accepted h values are separated by at least a factor of 2.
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
