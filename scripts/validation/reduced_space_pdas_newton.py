"""Operation 031: reduced-space primal-dual active-set Newton helpers.

Pure linear-algebra helpers shared by the production Stage C path in
diagnose_1427568_consistent_coupled_newton.py and the synthetic
qualification tests. No physical assembly lives here; callers supply the
assembled blocks/residuals from the accepted Stage B implementation.

Reduced system:
  unknowns [delta_u, delta_d_I]; prescribed delta_d_A (active+fixed),
  delta_lambda_I = -lambda_I.
  [[Kuu, Kud[:,I]], [Kdu[I,:], Kdd[I,I]]] [du, dd_I]^T
    = [-Ru - Kud[:,A] dd_A, -Rd_raw_I - Kdd[I,A] dd_A]
  delta_lambda_A = -S_A - Kdu[A,:] du - Kdd[A,I] dd_I - Kdd[A,A] dd_A
Sparse submatrices use genuine Cartesian slicing, never paired advanced
indexing.
"""
import hashlib

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import factorized


def _cartesian(mat, rows, cols):
    m = mat.tocsr() if sparse.issparse(mat) else sparse.csr_matrix(np.asarray(mat))
    if len(rows) == 0 or len(cols) == 0:
        return sparse.csr_matrix((len(rows), len(cols)), dtype=float)
    return m[np.asarray(rows)][:, np.asarray(cols)]


def prescribed_damage_increments(d, lower, upper, active_lower, active_upper, fixed):
    d = np.asarray(d, dtype=float)
    dd = np.zeros_like(d)
    lo = np.asarray(active_lower, dtype=bool); up = np.asarray(active_upper, dtype=bool)
    fx = np.asarray(fixed, dtype=bool)
    dd[lo] = lower[lo] - d[lo]
    dd[up] = upper[up] - d[up]
    dd[fx] = lower[fx] - d[fx]
    return dd


def reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd_raw, lam, active_idx, dd_A_full):
    """One reduced-space PDAS Newton step with explicit active set.

    Returns (du, dd_full, dlam_full, diagnostics)."""
    Kuu_s = sparse.csr_matrix(Kuu); Kud_s = sparse.csr_matrix(Kud)
    Kdu_s = sparse.csr_matrix(Kdu); Kdd_s = sparse.csr_matrix(Kdd)
    Ru = np.asarray(Ru, dtype=float); Rd_raw = np.asarray(Rd_raw, dtype=float)
    lam = np.asarray(lam, dtype=float); dd_A_full = np.asarray(dd_A_full, dtype=float)
    npd = Kdd_s.shape[0]
    A_idx = np.asarray(active_idx, dtype=int)
    I_idx = np.setdiff1d(np.arange(npd), A_idx)
    dd_A = dd_A_full[A_idx] if A_idx.size else np.zeros(0)
    Kud_I = _cartesian(Kud_s, np.arange(Kud_s.shape[0]), I_idx)
    Kdu_I = _cartesian(Kdu_s, I_idx, np.arange(Kdu_s.shape[1]))
    Kdd_II = _cartesian(Kdd_s, I_idx, I_idx)
    nu = Kuu_s.shape[0]
    top = sparse.hstack([Kuu_s, Kud_I], format='csc') if I_idx.size else Kuu_s.tocsc()
    if I_idx.size:
        bot = sparse.hstack([Kdu_I, Kdd_II], format='csc')
        M = sparse.vstack([top, bot], format='csc')
    else:
        M = top
    rhs_u = -Ru - (Kud_s[:, A_idx] @ dd_A if A_idx.size else 0.0)
    rhs_dI = -Rd_raw[I_idx] - (Kdd_s[I_idx][:, A_idx] @ dd_A if A_idx.size else 0.0)
    rhs = np.concatenate([rhs_u, rhs_dI])
    sol = factorized(M)(rhs)
    du = sol[:nu]
    dd_I = sol[nu:] if I_idx.size else np.zeros(0)
    dd_full = np.zeros(npd); dd_full[A_idx] = dd_A; dd_full[I_idx] = dd_I
    S = Rd_raw + lam
    dlam = np.zeros(npd)
    if I_idx.size:
        dlam[I_idx] = -lam[I_idx]
    if A_idx.size:
        dlam[A_idx] = (-S[A_idx] - Kdu_s[A_idx] @ du
                       - (Kdd_s[A_idx][:, I_idx] @ dd_I if I_idx.size else 0.0)
                       - Kdd_s[A_idx][:, A_idx] @ dd_A)
    red_res = M @ sol - rhs
    m_inf = float(sparse.linalg.norm(M, ord=np.inf)) if M.nnz else 0.0
    p_inf = float(np.max(np.abs(sol))) if sol.size else 0.0
    b_inf = float(np.max(np.abs(rhs))) if rhs.size else 0.0
    den = m_inf * p_inf + b_inf
    r_inf = float(np.max(np.abs(red_res))) if np.size(red_res) else 0.0
    eta = (r_inf / den) if den > 0 else r_inf
    diag = {'reduced_residual_inf': r_inf, 'backward_error_eta': float(eta),
            'inactive_idx': I_idx, 'active_idx': A_idx}
    return du, dd_full, dlam, diag


def exact_switch_active_move(z, d, lam, lower, upper, fixed):
    """Operation 032 (R31A-01/02): admissible active-set adjustments at
    EXACT projection switches only.

    At a lower exact switch (z == L): the generalized derivative may use
    the active branch (DP = -dd, i.e. delta_d prescribed to reach L) when
    the unconstrained direction would move outward (dd + dlam < 0 giving
    pos part 0). At an upper exact switch analogously. Returns the set of
    row indices to ADD to the active set (prescribed dd to the bound).
    Strictly interior rows are never relabeled.
    """
    z = np.asarray(z, dtype=float); d = np.asarray(d, dtype=float)
    lam = np.asarray(lam, dtype=float)
    lower = np.asarray(lower, dtype=float); upper = np.asarray(upper, dtype=float)
    fixed = np.asarray(fixed, dtype=bool)
    at_lower = (~fixed) & (z == lower)
    at_upper = (~fixed) & (z == upper)
    return at_lower, at_upper


def directional_projection_deriv(dd, dlam, z, lower, upper, fixed):
    """Direction-consistent projection derivative (all six branch classes):
    strict lower/active: -dd; strict upper/active: -dd; strict interior:
    dlam; exact lower: max(dd+dlam,0)-dd; exact upper:
    min(dd+dlam,0)-dd; fixed: -dd (fixed takes precedence)."""
    dd = np.asarray(dd, dtype=float); dlam = np.asarray(dlam, dtype=float)
    z = np.asarray(z, dtype=float); lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float); fx = np.asarray(fixed, dtype=bool)
    out = dlam.copy()
    strict_lo = (z < lower) & (~fx)
    strict_up = (z > upper) & (~fx)
    lo = (z == lower) & (~fx)
    up = (z == upper) & (~fx)
    out[strict_lo] = -dd[strict_lo]
    out[strict_up] = -dd[strict_up]
    out[lo] = np.maximum(dd[lo] + dlam[lo], 0.0) - dd[lo]
    out[up] = np.minimum(dd[up] + dlam[up], 0.0) - dd[up]
    out[fx] = -dd[fx]
    return out


def stage_c_entry_authorized(token, stage_b_pass, accepted_tokens):
    """Shared fail-closed Stage C entry predicate (production + tests):
    authorized iff token is in accepted_tokens AND Stage B passed."""
    return bool(token in set(accepted_tokens) and stage_b_pass)


def exact_switch_consistency(dd, dlam, z, lower, upper, fixed, active_idx):
    """Verify every exact-switch row's selected branch against the
    recomputed direction: selected-active lower requires dd+dlam<=0;
    selected-active upper requires dd+dlam>=0; inactive selections the
    opposite inequalities (equality permits either). Returns
    (consistent: bool, offending_idx list)."""
    dd = np.asarray(dd, dtype=float); dlam = np.asarray(dlam, dtype=float)
    z = np.asarray(z, dtype=float); fx = np.asarray(fixed, dtype=bool)
    act = np.zeros(z.shape, dtype=bool); act[np.asarray(active_idx, dtype=int)] = True
    s = dd + dlam
    bad = []
    for i in range(z.size):
        if fx[i]:
            continue
        if z[i] == lower[i]:
            if act[i] and s[i] > 0:
                bad.append(i)
            elif (not act[i]) and s[i] < 0:
                bad.append(i)
        elif z[i] == upper[i]:
            if act[i] and s[i] < 0:
                bad.append(i)
            elif (not act[i]) and s[i] > 0:
                bad.append(i)
    return (len(bad) == 0), bad


def full_backward_error(Jfull, p, F):
    """eta = ||Jp+F||_inf / (||J||_inf||p||_inf + ||F||_inf), zero-safe."""
    r_inf = float(np.max(np.abs(Jfull @ p + F))) if np.size(F) else 0.0
    m_inf = float(sparse.linalg.norm(Jfull, ord=np.inf)) if sparse.issparse(Jfull) and Jfull.nnz else 0.0
    p_inf = float(np.max(np.abs(p))) if np.size(p) else 0.0
    f_inf = float(np.max(np.abs(F))) if np.size(F) else 0.0
    den = m_inf * p_inf + f_inf
    return (r_inf / den) if den > 0 else r_inf


def correct_active_set(dd, dlam, z, lower, upper, fixed, active_idx):
    """Operation 036: simultaneous bidirectional exact-switch correction.

    A_next = (A_current - R) union B where R = inconsistent ACTIVE
    exact-switch rows requiring release, B = inconsistent INACTIVE
    exact-switch rows requiring activation. Equality (s==0) retains the
    current branch. Fixed and strict rows never change. Returns
    (new_active_idx, release_idx, activate_idx, diagnostics)."""
    dd = np.asarray(dd, dtype=float); dlam = np.asarray(dlam, dtype=float)
    z = np.asarray(z, dtype=float); lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float); fx = np.asarray(fixed, dtype=bool)
    act = np.zeros(z.shape, dtype=bool)
    act[np.asarray(active_idx, dtype=int)] = True
    s = dd + dlam
    release, activate = [], []
    max_viol_lo = max_viol_up = 0.0
    for i in range(z.size):
        if fx[i]:
            continue
        if z[i] == lower[i]:
            if act[i] and s[i] > 0:
                release.append(i); max_viol_lo = max(max_viol_lo, float(s[i]))
            elif (not act[i]) and s[i] < 0:
                activate.append(i); max_viol_lo = max(max_viol_lo, float(-s[i]))
        elif z[i] == upper[i]:
            if act[i] and s[i] < 0:
                release.append(i); max_viol_up = max(max_viol_up, float(-s[i]))
            elif (not act[i]) and s[i] > 0:
                activate.append(i); max_viol_up = max(max_viol_up, float(s[i]))
    keep = act.copy()
    keep[release] = False
    keep[activate] = True
    new_idx = np.flatnonzero(keep)
    diag = {'release_count': len(release), 'activate_count': len(activate),
            'release_idx': [int(v) for v in release],
            'activate_idx': [int(v) for v in activate],
            'max_violation_lower': float(max_viol_lo),
            'max_violation_upper': float(max_viol_up),
            'changed': bool(release or activate)}
    return new_idx, diag


def reconstruct_prescribed_increments(d, z, lower, upper, fixed, active_idx):
    """Operation 036 final closure (R36A-02): prescribed damage increments
    for EVERY retained active row -- strict-active (z<lower / z>upper),
    exact-switch-active (z==bound) and fixed rows -- using the complete
    updated membership, never exact-switch masks alone. Returns
    (dd_A_full, active_mask). Enforces fail-closed membership invariants:
    every active row has exactly one prescribed category, every fixed and
    strictly active row is present, and no strict-interior row is active."""
    d = np.asarray(d, dtype=float); z = np.asarray(z, dtype=float)
    lower = np.asarray(lower, dtype=float); upper = np.asarray(upper, dtype=float)
    fx = np.asarray(fixed, dtype=bool)
    if z.ndim != 1 or d.shape != z.shape or lower.shape != z.shape or upper.shape != z.shape or fx.shape != z.shape:
        raise ValueError('invalid reconstruction shapes')
    if not (np.all(np.isfinite(d)) and np.all(np.isfinite(z))
            and np.all(np.isfinite(lower)) and np.all(np.isfinite(upper))
            and np.all(lower <= upper)):
        raise ValueError('nonfinite or invalid reconstruction bounds/state')
    act_idx = np.asarray(active_idx, dtype=int)
    if act_idx.ndim != 1 or np.any(act_idx < 0) or np.any(act_idx >= z.size):
        raise ValueError('invalid active indices')
    if len(np.unique(act_idx)) != len(act_idx):
        raise ValueError('duplicate active indices')
    act_mask = np.zeros(z.shape, dtype=bool)
    act_mask[act_idx] = True
    active_lower = act_mask & (~fx) & (z <= lower)
    active_upper = act_mask & (~fx) & (z >= upper)
    strict_lower = (~fx) & (z < lower)
    strict_upper = (~fx) & (z > upper)
    strict_interior = (~fx) & (z > lower) & (z < upper)
    if np.any(strict_lower & ~act_mask):
        raise ValueError('strict lower-active row omitted from membership')
    if np.any(strict_upper & ~act_mask):
        raise ValueError('strict upper-active row omitted from membership')
    if np.any(fx & ~act_mask):
        raise ValueError('fixed row omitted from membership')
    if np.any(strict_interior & act_mask):
        raise ValueError('strict interior row illegally active')
    category_count = active_lower.astype(int) + active_upper.astype(int) + fx.astype(int)
    if np.any(act_mask & (category_count != 1)):
        raise ValueError('active row without exactly one prescribed category')
    dd = prescribed_damage_increments(d, lower, upper, active_lower, active_upper, fx)
    if not np.all(np.isfinite(dd)):
        raise ValueError('nonfinite prescribed damage increments')
    return dd, act_mask


def active_set_digest(active_idx):
    """Deterministic full-membership digest for one correction record."""
    idx = np.asarray(active_idx, dtype='<i8')
    return hashlib.sha256(idx.tobytes()).hexdigest()


def changed_rows_digest(release_idx, activate_idx):
    """Deterministic digest over the complete changed-row sets."""
    rel = np.asarray(release_idx, dtype='<i8')
    act = np.asarray(activate_idx, dtype='<i8')
    return hashlib.sha256(rel.tobytes() + b'|' + act.tobytes()).hexdigest()


def initial_active_membership(z, lower, upper, fixed):
    """Production Stage C initialization membership: strict projection
    branches (codes 1/2) plus fixed rows; exact switches start inactive."""
    z = np.asarray(z, dtype=float); lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float); fx = np.asarray(fixed, dtype=bool)
    return np.flatnonzero(fx | ((~fx) & ((z < lower) | (z > upper))))


def feasible_step_is_valid(amax):
    """Finite-step policy: only positive finite values or +inf are valid."""
    return bool(np.isfinite(amax) and amax > 0.0 or amax == np.inf)


def feasible_step_length(d, dd, lower, upper):
    """Maximum alpha>=0 with lower <= d+alpha*dd <= upper (per-row ratios).

    Returns (alpha_max, blocker_idx) with blocker -1 when alpha_max>=1 or
    unbounded; alpha_max==0 identifies a zero-distance blocker at blocker_idx."""
    d = np.asarray(d, dtype=float); dd = np.asarray(dd, dtype=float)
    ratios = np.full(d.shape, np.inf)
    pos = dd > 0
    neg = dd < 0
    ratios[pos] = (upper[pos] - d[pos]) / dd[pos]
    ratios[neg] = (lower[neg] - d[neg]) / dd[neg]
    j = int(np.argmin(ratios)) if ratios.size else -1
    amax = float(ratios[j]) if j >= 0 else np.inf
    return amax, j
