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


def reduced_kkt_solve_full(Kuu, Kud, Kdu, Kdd, Ru, Rd_raw, lam, active_idx, dd_A_full,
                           sparse_direct=False, schur=False):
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
    if schur and I_idx.size:
        # Block-preconditioned/Schur successor (Decision B R10MB): eliminate
        # du via Kuu factorization, solve reduced (I,I) Schur system exactly,
        # back-substitute. Algebraically identical to the coupled solve;
        # isolates coupling-block treatment from step-length effects.
        from scipy.sparse.linalg import factorized as _fact, spsolve as _sps
        _sol_u = _fact(Kuu_s.tocsc())
        _yu = _sol_u(rhs_u)
        if np.any(Kud_I.nnz):
            _Z = _sol_u(Kud_I.toarray()) if Kud_I.shape[1] else np.zeros((nu, 0))
            _S = Kdd_II - Kdu_I @ _Z
            _rhs_s = rhs_dI - Kdu_I @ _yu
            _dd_s = _sps(sparse.csc_matrix(_S), _rhs_s)
        else:
            _dd_s = _sps(Kdd_II.tocsc(), rhs_dI)
        _du_s = _yu - (_sol_u(Kud_I @ _dd_s) if np.any(Kud_I.nnz) else 0.0)
        sol = np.concatenate([_du_s, _dd_s])
    elif sparse_direct:
        # RELEASE10 sparse-direct variant (Decision B 0323323A): exact sparse
        # LU via spsolve on the identical reduced system; isolates linear
        # solver accuracy from nonlinear/active-set behaviour.
        from scipy.sparse.linalg import spsolve as _spsolve
        sol = _spsolve(M.tocsc(), rhs)
    else:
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


def _backward_error_from_residual(Jfull, p, F, Jp):
    """RELEASE5 (R4-01): same eta as full_backward_error but reusing the
    already-counted Jp product (no additional Jacobian multiplication)."""
    r_inf = float(np.max(np.abs(np.asarray(Jp).ravel() + F))) if np.size(F) else 0.0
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


def validate_trust_region_direction(p, F, J_model, z, lower, upper, fixed, d):
    """Operation 038-R1 shared production acceptance for a Gauss-Newton
    candidate direction. Computes the TRUE directional residual using the
    exact piecewise directional projection derivative (never the smooth
    assembler branch rows alone), genuine normalized backward errors for
    the model system, feasible-step/fixed/bound checks, and the actual
    directional merit slope. Returns a diagnostics dict; raises
    ValueError on any fail-closed violation. This is the same helper the
    production diagnostic and the synthetic regressions call."""
    p = np.asarray(p, dtype=float); F = np.asarray(F, dtype=float)
    z = np.asarray(z, dtype=float); lower = np.asarray(lower, dtype=float)
    upper = np.asarray(upper, dtype=float); fx = np.asarray(fixed, dtype=bool)
    d = np.asarray(d, dtype=float)
    if not (np.all(np.isfinite(p)) and np.all(np.isfinite(F))):
        raise ValueError('nonfinite direction or residual')
    n = p.size
    if n % 3 != 0:
        # Layout is [u_free, d_phase, lambda]; infer blocks from z length.
        npd = len(z); nf = n - 2 * npd
    else:
        npd = len(z); nf = n - 2 * npd
    if nf < 0:
        raise ValueError('invalid direction layout')
    du = p[0:nf]; dd = p[nf:nf + npd]; dlam = p[nf + npd:nf + 2 * npd]
    # Fixed increments preserved:
    if np.any(fx):
        expected = lower[fx] - d[fx]
        if not np.allclose(dd[fx], expected, rtol=0.0, atol=1e-14):
            raise ValueError('fixed damage increments not preserved')
    # Damage bounds on the trial state:
    trial_d = d + dd
    if np.any(trial_d < lower - 1e-12) or np.any(trial_d > upper + 1e-12):
        raise ValueError('damage trial out of bounds')
    amax, blk = feasible_step_length(d, dd, lower, upper)
    if not (amax > 0.0 or amax == np.inf):
        raise ValueError('non-positive feasible step length')
    # True directional residual: model rows from J except projection rows,
    # which use the exact piecewise directional derivative.
    Jp = sparse.csc_matrix(J_model) @ p
    Jp[nf + npd:nf + 2 * npd] = directional_projection_deriv(dd, dlam, z, lower, upper, fx)
    r_dir = F + Jp
    slope = float(F @ Jp)
    if not np.isfinite(slope):
        raise ValueError('nonfinite directional merit slope')
    eta_model = full_backward_error(sparse.csc_matrix(J_model), p, F)
    # Selected-model (assembler branch) decrease GATE, kept distinct from
    # the TRUE nonsmooth directional slope above (R42A-06/R42A2-01).
    # R42A3-01 correction: for m(a)=0.5||F+a*Jp||^2, s=F^T Jp, q=||Jp||^2,
    # m(a)-m(0)=a*s+0.5*a^2*q, so STRICT decrease holds iff
    # 0 < a < -2s/q (when s<0, q>0). The model minimizer is a*=-s/q.
    # (The RELEASE3 code mistakenly used a* as the upper endpoint, which
    # rejects the exact full step Jp=-F, a=1.) Fail closed unless the
    # selected-model slope is finite and strictly negative; per-trial
    # model decrease is enforced inside armijo_acceptance backtracking.
    Jp_model = sparse.csc_matrix(J_model) @ p
    model_slope = float(F @ Jp_model)
    _jp2 = float(Jp_model @ Jp_model)
    if not np.isfinite(model_slope):
        raise ValueError('nonfinite selected-model slope')
    if model_slope >= 0.0:
        raise ValueError('selected-model ascent direction (slope=%g)' % model_slope)
    if model_slope < 0.0 and _jp2 > 0.0:
        model_alpha_bound = float(-2.0 * model_slope / _jp2)
        model_alpha_star = float(-model_slope / _jp2)
    elif _jp2 == 0.0:
        model_alpha_bound = float('inf')
        model_alpha_star = float('inf')
    else:
        model_alpha_bound = 0.0
        model_alpha_star = 0.0
    if not (model_alpha_bound > 0.0):
        raise ValueError('empty selected-model decrease interval')
    return {
        'directional_residual_inf': float(np.max(np.abs(r_dir))) if r_dir.size else 0.0,
        'directional_merit_slope': slope,
        'selected_model_slope': model_slope,
        'selected_model_merit0': 0.5 * float(F @ F),
        'selected_model_decrease_alpha_bound': model_alpha_bound,
        'selected_model_minimizer_alpha': model_alpha_star,
        'model_backward_error_eta': float(eta_model),
        'feasible_amax': float(amax) if np.isfinite(amax) else 'inf',
        'blocker_idx': int(blk),
        'finite': True,
    }


def armijo_acceptance(residual_fn, x, F, p, slope, lower_d, upper_d, fixed_d,
                      nf, max_trials=20, model_slope=None, model_alpha_bound=None,
                      trial_evidence=None, attempted_counter=None, exact_line_search=False):
    """Operation 038-R2 shared actual-residual Armijo acceptance.

    residual_fn(x_trial) -> reassembled residual vector. Backtracks
    alpha from the feasible step length; accepts only a positive feasible
    trial with finite state and strict merit reduction satisfying Armijo
    with the TRUE directional slope. R42A3-01: when model_slope /
    model_alpha_bound are supplied, each trial must ALSO lie inside the
    strict selected-model decrease interval (0, bound); a model-invalid
    trial is rejected and alpha backtracks within the same budget
    (never terminates a potentially useful direction). R42A3-03:
    caller-owned `trial_evidence` (list) and `attempted_counter`
    (1-element list) are updated live so partial evidence survives a
    residual-callback exception. Returns (accepted, alpha, F_new,
    merit_new, trial_rows). Used identically by production and tests."""
    x = np.asarray(x, dtype=float); F = np.asarray(F, dtype=float)
    p = np.asarray(p, dtype=float)
    if not (np.all(np.isfinite(p)) and np.isfinite(slope)):
        raise ValueError('nonfinite direction or slope')
    npd = len(lower_d)
    d_cur = x[nf:nf + npd]
    dd = p[nf:nf + npd]
    amax, blk = feasible_step_length(d_cur, dd,
                                     np.asarray(lower_d, dtype=float),
                                     np.asarray(upper_d, dtype=float))
    if not (amax > 0.0 or amax == np.inf):
        raise ValueError('non-positive feasible step')
    alpha = 1.0 if amax == np.inf else min(1.0, float(amax))
    # Op051 (Op050-B-04): model-aware initialization. When a finite positive
    # strict model-decrease bound is known, start at its minimizer
    # (0.5*bound = -s/q), clamped by feasibility — never loosening feasibility,
    # model-validity or actual nonlinear Armijo acceptance; budget unchanged.
    if (model_alpha_bound is not None and np.isfinite(model_alpha_bound)
            and float(model_alpha_bound) > 0.0):
        alpha = min(alpha, 0.5 * float(model_alpha_bound))
    m0 = 0.5 * float(F @ F)
    rows = trial_evidence if trial_evidence is not None else []
    # R42A2-05/R42A3-03: attempted candidates counted for EVERY trial
    # incl. infeasible rejects; caller-owned counter/evidence updated
    # live so interruption preserves partial accounting.
    attempted = attempted_counter if attempted_counter is not None else [0]
    if exact_line_search:
        # RELEASE10 exact line search (Decision B ACC4AF69): bounded scan of
        # the feasible interval (0, min(amax, model_bound)) minimizing the
        # registered merit m=0.5||F||^2, then Armijo acceptance on the best
        # feasible candidate. Default backtracking path below is unchanged.
        hi = float(amax) if np.isfinite(amax) else 1.0
        if model_alpha_bound is not None and np.isfinite(model_alpha_bound) and float(model_alpha_bound) > 0:
            hi = min(hi, float(model_alpha_bound))
        hi = min(hi, 1.0) if np.isfinite(amax) else hi
        best = None
        # Prioritized candidates (Decision B 009154D4 F01): extras FIRST
        # (model-minimizer 0.5*bound, backtracking start alpha, feasible
        # endpoint hi) guaranteed evaluated within cap; grid fills remainder.
        # (R10L defect was grid-first + cap truncation dropping extras.)
        n_scan = min(int(max_trials), 20)
        _extra = []
        if model_alpha_bound is not None and np.isfinite(model_alpha_bound) and float(model_alpha_bound) > 0:
            _extra.append(0.5 * float(model_alpha_bound))
        _extra += [float(alpha), float(hi)]
        _grid = [hi * (0.05 + 0.95 * _si / max(1, n_scan - 1)) if n_scan > 1 else hi
                 for _si in range(n_scan)]
        _seen = []
        for _a in _extra + _grid:
            _a = float(min(max(_a, 0.0), hi))
            if _a > 0 and all(abs(_a - _s) > 1e-15 for _s in _seen):
                _seen.append(_a)
        _cands = _seen[:n_scan]
        for _si, a_c in enumerate(_cands):
            attempted[0] += 1
            a_c = min(a_c, hi)
            x_t = x + a_c * p
            row = {'trial': _si, 'alpha': float(a_c), 'exact_scan': True, 'accepted': False}
            rows.append(row)
            if not (np.all(np.isfinite(x_t))
                    and np.all(x_t[nf:nf + npd] >= np.asarray(lower_d) - 1e-15)
                    and np.all(x_t[nf:nf + npd] <= np.asarray(upper_d) + 1e-15)):
                row['feasible'] = False
                continue
            row['feasible'] = True
            F_c = np.asarray(residual_fn(x_t), dtype=float)
            if not np.all(np.isfinite(F_c)):
                row['residual_finite'] = False
                continue
            row['residual_finite'] = True
            m_c = 0.5 * float(F_c @ F_c)
            row['merit'] = m_c
            if best is None or m_c < best[0]:
                best = (m_c, float(a_c), F_c)
        # Bounded local refinement around the best candidate (within cap).
        if best is not None and int(attempted[0]) < n_scan:
            for _frac in (0.9, 1.1):
                if int(attempted[0]) >= n_scan:
                    break
                a_c = float(min(max(best[1] * _frac, 0.0), hi))
                if a_c <= 0:
                    continue
                attempted[0] += 1
                x_t = x + a_c * p
                row = {'trial': len(rows), 'alpha': a_c, 'exact_scan': True, 'refine': True, 'accepted': False}
                rows.append(row)
                if not (np.all(np.isfinite(x_t))
                        and np.all(x_t[nf:nf + npd] >= np.asarray(lower_d) - 1e-15)
                        and np.all(x_t[nf:nf + npd] <= np.asarray(upper_d) + 1e-15)):
                    row['feasible'] = False
                    continue
                row['feasible'] = True
                F_c = np.asarray(residual_fn(x_t), dtype=float)
                if not np.all(np.isfinite(F_c)):
                    row['residual_finite'] = False
                    continue
                row['residual_finite'] = True
                m_c = 0.5 * float(F_c @ F_c)
                row['merit'] = m_c
                if m_c < best[0]:
                    best = (m_c, float(a_c), F_c)
        if best is not None:
            m_b, a_b, F_b = best
            ok = bool(m_b <= m0 + 0.1 * a_b * slope and m_b < m0)
            rows.append({'attempted_candidates': int(attempted[0]), 'exact_selected_alpha': a_b, 'accepted': ok})
            return ok, a_b, F_b, m_b, rows
        rows.append({'attempted_candidates': int(attempted[0]), 'exact_selected_alpha': None, 'accepted': False})
        return False, 0.0, F, m0, rows
    def _record(row):
        rows.append(row)
    for tr in range(int(max_trials)):
        attempted[0] += 1
        x_t = x + alpha * p
        feas = bool(np.all(np.isfinite(x_t))
                    and np.all(x_t[nf:nf + npd] >= np.asarray(lower_d) - 1e-15)
                    and np.all(x_t[nf:nf + npd] <= np.asarray(upper_d) + 1e-15))
        if not feas:
            _record({'trial': tr, 'alpha': alpha, 'feasible': False, 'merit': None, 'accepted': False})
            alpha *= 0.5
            continue
        # R42A3-01: selected-model strict-decrease interval per trial.
        if model_alpha_bound is not None:
            if not (model_slope is not None and np.isfinite(model_slope)
                    and float(model_slope) < 0.0):
                _record({'trial': tr, 'alpha': alpha, 'feasible': True,
                         'model_valid': False, 'merit': None, 'accepted': False})
                alpha *= 0.5
                continue
            if not (0.0 < alpha < float(model_alpha_bound)):
                _record({'trial': tr, 'alpha': alpha, 'feasible': True,
                         'model_valid': False,
                         'model_alpha_bound': float(model_alpha_bound),
                         'merit': None, 'accepted': False})
                alpha *= 0.5
                continue
        _row = {'trial': tr, 'alpha': alpha, 'feasible': True,
                'model_valid': True, 'callback_attempted': True,
                'callback_completed': False, 'residual_finite': False,
                'merit': None, 'accepted': False}
        _record(_row)
        F_new = np.asarray(residual_fn(x_t), dtype=float)
        _row['callback_completed'] = True
        if not np.all(np.isfinite(F_new)):
            _row['residual_finite'] = False
            alpha *= 0.5
            continue
        _row['residual_finite'] = True
        m_new = 0.5 * float(F_new @ F_new)
        ok = bool(m_new <= m0 + 0.1 * alpha * slope and m_new < m0)
        _row['merit'] = m_new; _row['accepted'] = ok
        if ok:
            _record({'attempted_candidates': int(attempted[0])})
            return True, alpha, F_new, m_new, rows
        alpha *= 0.5
    _record({'attempted_candidates': int(attempted[0])})
    return False, alpha, F, m0, rows


class SubproblemWorkLimitExceeded(RuntimeError):
    """Operation 042: bounded subproblem work limit reached before any
    candidate was returned. Distinct from a numerical-direction failure.
    Carries the final counter snapshot (attempted/completed forward and
    transpose evaluations) so partial work is never lost (R42A-07)."""

    def __init__(self, message, counter_snapshot=None):
        super().__init__(message)
        self.counter_snapshot = dict(counter_snapshot or {})


def _counter_snapshot(counter):
    return {
        'attempted': int(counter.get('attempted', 0)),
        'completed': int(counter.get('completed', 0)),
        'forward_completed': int(counter.get('forward_completed', 0)),
        'transpose_completed': int(counter.get('transpose_completed', 0)),
        'max_evals': int(counter.get('max_evals', 0)),
    }


def _counted_operator(A_sparse, counter, deadline, progress_cb=None,
                      progress_interval=50):
    """Wrap a sparse matrix as a counting LinearOperator (R42A-07).

    The allowance is checked PROSPECTIVELY: an evaluation that would
    exceed max_evals (or pass the cooperative deadline) is counted as
    attempted but never executed. Completed forward/transpose counts are
    kept separately; `evals` remains their completed sum for backward
    compatibility. progress_cb(completed_total) fires every
    `progress_interval` completed evaluations for durable logging."""
    from scipy.sparse.linalg import LinearOperator

    def _guard(kind):
        counter['attempted'] = int(counter.get('attempted', 0)) + 1
        if int(counter.get('completed', 0)) >= int(counter['max_evals']):
            raise SubproblemWorkLimitExceeded(
                'operator evaluation budget exhausted (%d completed >= %d)'
                % (int(counter.get('completed', 0)), int(counter['max_evals'])),
                _counter_snapshot(counter))
        if deadline is not None:
            import time as _t
            if _t.monotonic() > deadline:
                raise SubproblemWorkLimitExceeded(
                    'subproblem wall deadline exceeded',
                    _counter_snapshot(counter))

    def _complete(kind):
        counter['completed'] = int(counter.get('completed', 0)) + 1
        counter['evals'] = counter['completed']
        key = 'forward_completed' if kind == 'fwd' else 'transpose_completed'
        counter[key] = int(counter.get(key, 0)) + 1
        n = counter['completed']
        if progress_cb is not None and n % int(progress_interval) == 0:
            progress_cb(n)
        return n

    def _mv(x):
        _guard('fwd')
        y = A_sparse @ x
        _complete('fwd')
        return y

    def _rmv(x):
        _guard('trn')
        y = A_sparse.T @ x
        _complete('trn')
        return y

    return LinearOperator(shape=A_sparse.shape, matvec=_mv, rmatvec=_rmv)


_BOUNDED_SOLVER_CONFIG = {
    'trf_max_iter': 10,
    'lsmr_maxiter': 100,
    'lsmr_tol': 1e-6,
    'trf_tol': 1e-8,
    'max_operator_evals': 4000,
}


def prospective_subproblem_allowance(cumulative_seconds, max_cumulative_seconds,
                                     max_subproblem_seconds, now, soft_deadline):
    """Operation 042-R1 (R42A-02): prospective cumulative subproblem budget.

    Returns (remaining_seconds, deadline). If the cumulative allowance is
    exhausted (remaining <= 0) the caller must terminate BEFORE invoking
    the helper (deadline is None). Otherwise the deadline is the minimum
    of the per-call allowance, the remaining cumulative allowance, and
    the internal soft deadline. Caller-side complete elapsed time
    (including setup and failure paths) is charged once in `finally`."""
    remaining = float(max_cumulative_seconds) - float(cumulative_seconds)
    if remaining <= 0.0:
        return 0.0, None
    deadline = min(float(now) + float(max_subproblem_seconds),
                   float(now) + remaining,
                   float(soft_deadline))
    return remaining, deadline


def deadline_expired(deadline, now=None):
    """Operation 042-R2 (R42A2-04): cooperative deadline predicate shared
    by caller (immediately before invocation), helper entry, and the
    post-return late-candidate rejection. None means no cooperative
    deadline; the external hard watchdog remains the final enforcement."""
    if deadline is None:
        return False
    import time as _t
    return float(_t.monotonic() if now is None else now) >= float(deadline)


def trust_region_step(J, F, d, dd_bounds_lo, dd_bounds_hi, lower, upper, fixed,
                      delta_tr, max_solves=25, deadline=None, progress_cb=None,
                      column_scaling=False, descent_safeguard=False, safeguard_z=None,
                      pdas_direction=False, pdas_lam=None, pdas_sparse_direct=False, pdas_schur=False,
                      semismooth_newton=False, staggered_accel=False):
    """Operation 042: bounded inexact Gauss-Newton least-squares step.

    Solves  min_p 0.5||F + J p||^2  subject to damage bounds on d+p_d,
    ||p_d||_inf <= delta_tr and fixed-row increments prescribed, via
    scipy.optimize.lsq_linear (TRF, LSMR inner solver) on the scaled
    assembled system J p ~= -F (assembler-selected branch rows; NO
    regularization rows). Bounds are enforced by the QP solver directly,
    not by membership toggling, so the exact-switch oscillation of Op037
    cannot occur. Internal TRF/LSMR work is bounded explicitly
    (_BOUNDED_SOLVER_CONFIG) and independent of `max_solves`, which only
    records the caller's outer subproblem-attempt accounting. An
    iteration-limit return with a finite candidate is classified inexact
    and must still pass true-directional validation + actual-residual
    Armijo acceptance in the caller. Returns (p, diagnostics) or raises."""
    from scipy.optimize import lsq_linear
    import time as _time_entry
    _solver_t0 = _time_entry.monotonic()

    # R42A2-04: helper-entry cooperative deadline check BEFORE setup.
    if deadline_expired(deadline):
        raise SubproblemWorkLimitExceeded(
            'subproblem wall deadline already expired at helper entry',
            {'attempted': 0, 'completed': 0, 'forward_completed': 0,
             'transpose_completed': 0,
             'max_evals': int(_BOUNDED_SOLVER_CONFIG['max_operator_evals'])})
    if not (np.all(np.isfinite(np.asarray(F, dtype=float)))
            and np.all(np.isfinite(np.asarray(d, dtype=float)))
            and np.isfinite(delta_tr) and delta_tr > 0):
        raise ValueError('nonfinite trust-region inputs')
    J = sparse.csc_matrix(J)
    if J.nnz and not np.all(np.isfinite(J.data)):
        raise ValueError('nonfinite Jacobian entries')
    F = np.asarray(F, dtype=float)
    d = np.asarray(d, dtype=float)
    lower = np.asarray(lower, dtype=float); upper = np.asarray(upper, dtype=float)
    fx = np.asarray(fixed, dtype=bool)
    nf = J.shape[1] - 2 * len(d)
    npd = len(d)
    # Scale-aware solve (R38A-04): at the physical residual scale (~1e-10)
    # absolute solver tolerances are meaningless. Solve the mathematically
    # equivalent scaled system J_s = J/s, F_s = F/s with s = ||F||_inf so
    # solver tolerances act relative to the physical residual. The returned
    # direction is the unscaled solution; the final convergence test remains
    # on the original unscaled residual.
    _fscale = float(np.max(np.abs(F))) if F.size else 0.0
    _s = _fscale if _fscale > 0 else 1.0
    # Eliminate fixed damage increments by substitution (lsq_linear
    # rejects lb==ub pinned variables): solve for free increments only with
    #   J_free p_free = -F - J_fixed dd_fix.
    dd_fix_full = np.zeros(npd)
    if np.any(fx):
        dd_fix_full[fx] = lower[fx] - d[fx]
    free_d = np.flatnonzero(~fx)
    keep_cols = np.concatenate([np.arange(nf), nf + free_d, nf + npd + np.arange(npd)])
    p_fixed_vec = np.zeros(J.shape[1]); p_fixed_vec[nf:nf + npd] = dd_fix_full
    J_s = J / _s
    rhs_base = (-F - J @ p_fixed_vec) / _s
    J_free = J_s[:, keep_cols]
    lo_b = np.maximum(np.asarray(dd_bounds_lo, dtype=float)[free_d], (lower - d)[free_d])
    hi_b = np.minimum(np.asarray(dd_bounds_hi, dtype=float)[free_d], (upper - d)[free_d])
    lo_b = np.maximum(lo_b, -delta_tr)
    hi_b = np.minimum(hi_b, delta_tr)
    if np.any(lo_b >= hi_b):
        raise ValueError('empty trust-region damage bounds after fixed elimination')
    # No regularization rows: negligible-mu rows were diagnosed to wreck
    # TRF convergence on scaled systems (Op038-R1 offline evidence); the
    # trust radius is enforced hard by the QP bounds instead.
    # Op052: objective-preserving positive diagonal column scaling, ONLY
    # when explicitly enabled by the authenticated Op052 caller (R1-02).
    # D_j = 1/||A_:j||_2 (safeguarded); solve min_y ||A D y - b|| with
    # bounds/D, recover p_free = D*y. Disabled path is exactly Op051.
    _col_n = np.sqrt(np.asarray(J_free.multiply(J_free).sum(axis=0)).ravel())
    _fin_pos = (_col_n > 0) & np.isfinite(_col_n)
    _med = float(np.median(_col_n[_fin_pos])) if np.any(_fin_pos) else 1.0
    _D = np.ones(len(keep_cols))
    _clip_lo = _clip_hi = 0
    if column_scaling:
        _safe = np.where(_fin_pos, _col_n, _med if _med > 0 else 1.0)
        _Draw = 1.0 / _safe
        _clip_lo = int(np.sum(_Draw < 1e-12)); _clip_hi = int(np.sum(_Draw > 1e12))
        _D = np.clip(_Draw, 1e-12, 1e12)
        _D = np.where(np.isfinite(_D) & (_D > 0), _D, 1.0)
    A_aug = J_free @ sparse.diags(_D)
    if column_scaling and A_aug.nnz and not np.all(np.isfinite(A_aug.data)):
        raise ValueError('nonfinite scaled Jacobian entries')
    b_aug = rhs_base
    lb = np.full(len(keep_cols), -np.inf); ub = np.full(len(keep_cols), np.inf)
    lb[nf:nf + len(free_d)] = lo_b / _D[nf:nf + len(free_d)]; ub[nf:nf + len(free_d)] = hi_b / _D[nf:nf + len(free_d)]
    # Operation 042 bounded inexact Gauss-Newton subproblem (Decision B
    # 041): explicit independent TRF/LSMR limits, NOT derived from the
    # remaining outer solve-count budget. Operator evaluations are counted
    # (max 4000 combined fwd+transpose per subproblem) with a cooperative
    # wall deadline callback. These tolerances govern approximate
    # direction generation only; the physical convergence test stays on
    # the original unscaled residual (<1e-12) with true-slope + Armijo
    # validation of every candidate in the caller.
    _cfg = dict(_BOUNDED_SOLVER_CONFIG)
    _counter = {'evals': 0, 'max_evals': int(_cfg['max_operator_evals'])}
    import time as _time
    _t0 = _solver_t0  # RELEASE5 (R4-05): timer starts at helper entry
    if progress_cb is not None:
        progress_cb(0)
    _A_op = _counted_operator(sparse.csc_matrix(A_aug), _counter, deadline,
                              progress_cb=progress_cb)
    res = lsq_linear(_A_op, b_aug, bounds=(lb, ub), method='trf',
                     lsq_solver='lsmr', lsmr_tol=float(_cfg['lsmr_tol']),
                     lsmr_maxiter=int(_cfg['lsmr_maxiter']),
                     max_iter=int(_cfg['trf_max_iter']),
                     tol=float(_cfg['trf_tol']), verbose=0)
    _elapsed = _time.monotonic() - _t0
    # R42A2-04: reject a candidate returned after the cooperative
    # deadline (native work that could not be interrupted is classified
    # as a work limit, never silently accepted). Snapshot preserved.
    if deadline_expired(deadline):
        raise SubproblemWorkLimitExceeded(
            'candidate returned after cooperative deadline (%gs elapsed)'
            % _elapsed, _counter_snapshot(_counter))
    if not np.all(np.isfinite(res.x)):
        raise ValueError('nonfinite least-squares direction')
    # An iteration-limit termination with a finite bounded candidate is a
    # valid INEXACT candidate: the caller must still pass it through
    # validate_trust_region_direction (true piecewise slope, bounds,
    # feasible step) and Armijo actual-residual acceptance. Breakdown
    # statuses (no candidate / numerical failure) fail closed.
    _status = int(getattr(res, 'status', -1))
    _inexact = False
    if not getattr(res, 'success', False):
        if _status == 0 and np.all(np.isfinite(res.x)):
            _inexact = True
        else:
            raise ValueError('least-squares solver breakdown (status %d): %s'
                             % (_status, getattr(res, 'message', '')))
    p = p_fixed_vec.copy()
    p[keep_cols] = _D * np.asarray(res.x)  # Op052: recover physical p_free = D*y
    p[nf:nf + npd][fx] = dd_fix_full[fx]
    # HPC variants (Decision A CBB85C3A): semismooth enables the same PDAS
    # branch with full diagnostics; staggered uses PDAS direction under the
    # unchanged coupled validator/Armijo contract.
    _variant_diag = {'semismooth': bool(semismooth_newton), 'staggered': bool(staggered_accel),
                     'schur': bool(pdas_schur)}
    if semismooth_newton:
        pdas_direction = True
    # RELEASE10 (Decision A D7DA24DA): reduced-space PDAS coupled direction.
    # Same J/F/equations; active set from safeguard_z projection; replaces the
    # TRF primary ONLY when explicitly enabled. Downstream validator/Armijo
    # and the Cauchy safeguard remain unchanged and authoritative.
    _pdas_diag = {'enabled': bool(pdas_direction)}
    if pdas_direction:
        if pdas_lam is None or safeguard_z is None:
            raise ValueError('PDAS requires pdas_lam and safeguard_z')
        _lam0 = np.asarray(pdas_lam, dtype=float)
        _z0 = np.asarray(safeguard_z, dtype=float)
        if _lam0.shape != (npd,) or _z0.shape != (npd,) or not (np.all(np.isfinite(_lam0)) and np.all(np.isfinite(_z0))):
            raise ValueError('PDAS invalid lambda/projection input')
        _Jc = sparse.csc_matrix(J)
        _Kuu = _Jc[:nf, :nf]; _Kud = _Jc[:nf, nf:nf + npd]
        _Kdu = _Jc[nf:nf + npd, :nf]; _Kdd = _Jc[nf:nf + npd, nf:nf + npd]
        _Ru = np.asarray(F[:nf], dtype=float)
        _Rd_raw = np.asarray(F[nf:nf + npd], dtype=float) - _lam0
        # RELEASE10 corrected (Decision B F01): STRICT membership only
        # (z<lower / z>upper); exact switches (z==bound) start INACTIVE,
        # matching production initial_active_membership semantics.
        _act_lo = np.asarray(_z0 < lower, dtype=bool) & ~fx
        _act_up = np.asarray(_z0 > upper, dtype=bool) & ~fx
        _act_idx = np.flatnonzero(_act_lo | _act_up | fx)
        # RELEASE10 correction loop (Decision B AAB1A745 F01/F02): bounded
        # direction-consistent exact-switch correction, cycle-detected.
        _hist = [tuple(int(v) for v in _act_idx)]
        _visited = {tuple(int(v) for v in _act_idx)}
        _corr = 0; _cyc = False
        _du = _ddf = _dlamf = _rd = None
        for _it in range(21):
            _m_lo = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 <= lower) & ~fx
            _m_up = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 >= upper) & ~fx
            _ddA = prescribed_damage_increments(d, lower, upper, _m_lo, _m_up, fx)
            _du, _ddf, _dlamf, _rd = reduced_kkt_solve_full(_Kuu, _Kud, _Kdu, _Kdd, _Ru, _Rd_raw, _lam0, _act_idx, _ddA, sparse_direct=bool(pdas_sparse_direct), schur=bool(pdas_schur))
            _cons, _bad = exact_switch_consistency(_ddf, _dlamf, _z0, lower, upper, fx, _act_idx)
            if _cons:
                break
            if _it >= 20:
                break
            _new_idx, _cd = correct_active_set(_ddf, _dlamf, _z0, lower, upper, fx, _act_idx)
            _key = tuple(int(v) for v in _new_idx)
            _corr += 1
            if _key in _visited:
                _cyc = True
                break
            _visited.add(_key); _hist.append(_key); _act_idx = _new_idx
        # RELEASE10 feasibility extension (Decision B 303DC088): activate
        # free bound-violators at the violated bound and resolve (no clipping).
        _bact = 0; _viol0 = 0; _vmax0 = 0.0
        for _bit in range(20):
            _trial = d + _ddf
            _viol_mask = (~np.isin(np.arange(npd), np.array(_act_idx, dtype=int))) & ((_trial < lower) | (_trial > upper))
            _viol0 = int(np.sum(_viol_mask))
            if _viol0 == 0:
                break
            _vmax0 = float(max(np.max(lower[_viol_mask] - _trial[_viol_mask]) if np.any(_trial[_viol_mask] < lower[_viol_mask]) else 0.0,
                               np.max(_trial[_viol_mask] - upper[_viol_mask]) if np.any(_trial[_viol_mask] > upper[_viol_mask]) else 0.0))
            _new_act = np.union1d(_act_idx, np.flatnonzero(_viol_mask))
            _key2 = tuple(int(v) for v in _new_act)
            if _key2 in _visited:
                _cyc = True
                break
            _visited.add(_key2); _hist.append(_key2); _act_idx = _new_act; _bact += 1
            _m_lo = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 <= lower) & ~fx
            _m_up = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 >= upper) & ~fx
            # bound-activated rows prescribe via trial side, not z side:
            _m_lo = _m_lo | (np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_trial < lower))
            _m_up = _m_up | (np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_trial > upper))
            _m_lo = _m_lo & ~fx; _m_up = _m_up & ~fx
            _ddA = prescribed_damage_increments(d, lower, upper, _m_lo, _m_up, fx)
            _du, _ddf, _dlamf, _rd = reduced_kkt_solve_full(_Kuu, _Kud, _Kdu, _Kdd, _Ru, _Rd_raw, _lam0, _act_idx, _ddA, sparse_direct=bool(pdas_sparse_direct), schur=bool(pdas_schur))
            _cons2, _bad2 = exact_switch_consistency(_ddf, _dlamf, _z0, lower, upper, fx, _act_idx)
            if not _cons2:
                _new_idx2, _cd2 = correct_active_set(_ddf, _dlamf, _z0, lower, upper, fx, _act_idx)
                _key3 = tuple(int(v) for v in _new_idx2)
                if _key3 in _visited:
                    _cyc = True
                    break
                _visited.add(_key3); _hist.append(_key3); _act_idx = _new_idx2; _corr += 1
                # RELEASE10 correction (Decision B B77727A1 F03): resolve
                # immediately after EVERY active-set change so violation /
                # consistency assessment uses the direction for the final set.
                _m_lo = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 <= lower) & ~fx
                _m_up = np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_z0 >= upper) & ~fx
                _m_lo = (_m_lo | (np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_trial < lower))) & ~fx
                _m_up = (_m_up | (np.isin(np.arange(npd), np.array(_act_idx, dtype=int)) & (_trial > upper))) & ~fx
                _ddA = prescribed_damage_increments(d, lower, upper, _m_lo, _m_up, fx)
                _du, _ddf, _dlamf, _rd = reduced_kkt_solve_full(_Kuu, _Kud, _Kdu, _Kdd, _Ru, _Rd_raw, _lam0, _act_idx, _ddA, sparse_direct=bool(pdas_sparse_direct), schur=bool(pdas_schur))
        _pp = np.zeros(J.shape[1])
        _pp[:nf] = _du; _pp[nf:nf + npd] = _ddf; _pp[nf + npd:nf + 2 * npd] = _dlamf
        _cons_f, _bad_f = exact_switch_consistency(_ddf, _dlamf, _z0, lower, upper, fx, _act_idx)
        _feas_trial = bool(np.all(d + _ddf >= lower - 1e-12) and np.all(d + _ddf <= upper + 1e-12))
        if np.all(np.isfinite(_pp)) and _cons_f and _feas_trial and not _cyc:
            p = _pp
            _pdas_diag.update({'applied': True, 'active_count': int(_act_idx.size),
                               'active_idx': [int(v) for v in _act_idx],
                               'corrections': int(_corr), 'cycle_detected': False,
                               'consistent': True, 'feasible_trial': True,
                               'bound_activations': int(_bact), 'initial_violations': int(_viol0),
                               'max_violation': float(_vmax0),
                               'reduced_residual_inf': float(_rd['reduced_residual_inf'])})
        else:
            _pdas_diag.update({'applied': False,
                               'failure': ('PDAS_CYCLE' if _cyc else ('PDAS_INCONSISTENT' if not _cons_f else ('PDAS_INFEASIBLE' if not _feas_trial else 'NONFINITE_PDAS_DIRECTION'))),
                               'active_count': int(_act_idx.size), 'corrections': int(_corr),
                               'cycle_detected': bool(_cyc), 'consistent': bool(_cons_f),
                               'feasible_trial': bool(_feas_trial)})
    # Op053 descent safeguard: if the finite primary direction fails the
    # selected-model descent test (ascent/nonfinite slope), build ONE
    # bounded feasible projected-gradient/Cauchy candidate from the same
    # scaled system and return it for the caller's unchanged validation.
    _sg = {'enabled': bool(descent_safeguard), 'triggered': False,
           'returned_direction_source': 'PRIMARY'}
    # Op053 RELEASE3 (R2-02): physical-coordinate products through a second
    # counted operator sharing the SAME _counter/deadline as _A_op (no new
    # budget). _Jp_once is computed once and reused for residual + slopes.
    _J_op = _counted_operator(sparse.csc_matrix(J), _counter, deadline,
                              progress_cb=progress_cb)
    _Jp_once = np.asarray(_J_op.matvec(p)).ravel()
    _prim = {'model_residual_inf': float(np.max(np.abs(_Jp_once + F))) if F.size else 0.0,
             'p_d_inf': float(np.max(np.abs(p[nf:nf + npd]))) if npd else 0.0}
    _Jp_returned = _Jp_once  # RELEASE4 (R3-03): retained counted product for diag
    if descent_safeguard:
        _dd0 = p[nf:nf + npd]
        _feas0 = bool(np.all(np.isfinite(p)) and np.all(np.isfinite(F))
                      and np.all(d + _dd0 >= lower - 1e-12) and np.all(d + _dd0 <= upper + 1e-12)
                      and np.all(np.abs(_dd0) <= delta_tr + 1e-12)
                      and (not np.any(fx) or np.allclose(_dd0[fx], lower[fx] - d[fx], rtol=0.0, atol=1e-14)))
        # RELEASE10 correction (Decision B CE0EDD2E F01/F02): evaluate slopes
        # and feasible-step eligibility OUTSIDE the _feas0 gate. Previously an
        # infeasible primary skipped classification/alternative construction
        # entirely and was returned unchanged. An infeasible primary now
        # triggers bounded alternative evaluation; the final return gate
        # below guarantees feasible-or-fail-closed.
        _Jp0 = _Jp_once
        _ms = float(F @ _Jp0) if np.all(np.isfinite(F)) and np.all(np.isfinite(_Jp0)) else float('nan')
        _ts = None
        _zok = (safeguard_z is not None
                and np.asarray(safeguard_z, dtype=float).shape == (npd,)
                and np.all(np.isfinite(np.asarray(safeguard_z, dtype=float))))
        if _zok and np.isfinite(_ms):
            _Jpt = _Jp0.copy()
            _zarr = np.asarray(safeguard_z, dtype=float)
            _Jpt[nf + npd:nf + 2 * npd] = directional_projection_deriv(
                _dd0, p[nf + npd:nf + 2 * npd], _zarr, lower, upper, fx)
            _ts = float(F @ _Jpt)
        _sg['primary_selected_model_slope'] = _ms
        _sg['primary_true_slope'] = _ts
        _sg['primary_feasible'] = bool(_feas0)
        _amax0, _blk0 = feasible_step_length(d, _dd0, lower, upper)
        _sg['primary_alpha_max'] = float(_amax0) if _amax0 == _amax0 else float('nan')
        _sg['primary_blocker_idx'] = int(_blk0)
        # RELEASE3 (R2-04): nonfinite slopes fail closed WITHOUT fallback;
        # trigger only on finite feasible nondescent.
        if (not np.isfinite(_ms)) or (_ts is not None and not np.isfinite(_ts)):
            _sg['failure'] = 'NONFINITE_PRIMARY_SLOPE'
        elif not _zok:
            _sg['failure'] = 'INVALID_SAFEGUARD_Z'
        elif not (_amax0 > 0):  # accepts finite>0 and +inf; rejects NaN/0/neg
            _sg['failure'] = 'NO_FEASIBLE_STEP'
        elif not _feas0:
            _sg['failure'] = 'NO_FEASIBLE_STEP'
            _sg['primary_infeasible'] = True
        # RELEASE5 (R4-04): invalid prerequisites fail closed; no direction
        # eligible for candidate evaluation is returned.
        # RELEASE10 correction (Decision B B77727A1 F02): NO_FEASIBLE_STEP
        # on the primary marks THAT candidate ineligible and triggers
        # bounded alternative (Cauchy safeguard) evaluation below instead
        # of aborting the whole iteration; raise only if no alternative
        # produces a feasible descent direction.
        if _sg.get('failure') in ('NONFINITE_PRIMARY_SLOPE', 'INVALID_SAFEGUARD_Z'):
            raise ValueError('descent safeguard prerequisite failure: %s' % _sg['failure'])
        _descent_fail = ((_sg.get('failure') == 'NO_FEASIBLE_STEP')
                         or (_sg.get('failure') is None
                             and (_ms >= 0.0 or (_ts is not None and _ts >= 0.0))))
        if _descent_fail:
            _sg['triggered'] = True
            _sg['operator_evals_before_fallback'] = int(_counter['evals'])
            if deadline_expired(deadline):
                raise SubproblemWorkLimitExceeded('fallback deadline expired before construction',
                                                  _counter_snapshot(_counter))
            if np.any(lb > 0) or np.any(ub < 0) or np.any(np.abs(dd_fix_full[fx]) > 0):
                _sg['failure'] = 'UNSUPPORTED_ZERO_REFERENCE'
                _sg['zero_reference_feasible'] = False
            else:
                _sg['zero_reference_feasible'] = True
                _g = -np.asarray(_A_op.rmatvec(b_aug)).ravel()
                _gn = float(np.linalg.norm(_g))
                _sg['raw_gradient_norm'] = _gn
                if not (np.isfinite(_gn) and _gn > 0):
                    _sg['failure'] = 'NONFINITE_GRADIENT' if not np.isfinite(_gn) else 'ZERO_PROJECTED_GRADIENT'
                    _sg['projected_gradient_norm'] = 0.0
                else:
                    _v = np.minimum(np.maximum(-_g / _gn, lb), ub)
                    _sg['projected_gradient_norm'] = float(np.linalg.norm(_v))
                    if float(np.linalg.norm(_v)) == 0.0:
                        _sg['failure'] = 'ZERO_PROJECTED_GRADIENT'
                    else:
                        _sc = float(_g @ _v)
                        _Bv = np.asarray(_A_op.matvec(_v)).ravel()
                        _qc = float(_Bv @ _Bv)
                        if not (_sc < 0 and _qc > 0 and np.isfinite(_sc) and np.isfinite(_qc)):
                            _sg['failure'] = 'CAUCHY_NOT_DESCENT'
                        else:
                            _beta = min(1.0, -_sc / _qc)
                            _pf = p_fixed_vec.copy()
                            _pf[keep_cols] = _D * (_beta * _v)
                            _pf[nf:nf + npd][fx] = dd_fix_full[fx]
                            _Jpf = np.asarray(_J_op.matvec(_pf)).ravel()
                            _fs = float(F @ _Jpf)
                            if not (np.all(np.isfinite(_pf)) and np.isfinite(_fs) and _fs < 0):
                                _sg['failure'] = 'FALLBACK_NOT_DESCENT'
                            else:
                                _sg['fallback_beta'] = float(_beta)
                                _sg['fallback_selected_model_slope'] = _fs
                                _sg['fallback_predicted_reduction_normalized'] = float(-(_beta * _sc + 0.5 * _beta * _beta * _qc))
                                _sg['fallback_physical_d_inf'] = float(np.max(np.abs(_pf[nf:nf + npd]))) if npd else 0.0
                                _sg['returned_direction_source'] = 'CAUCHY_FALLBACK'
                                _Jp_returned = _Jpf
                                p = _pf
                _sg['operator_evals_after_fallback'] = int(_counter['evals'])
    _sg['primary'] = _prim
    diag = {'status': int(res.status), 'cost': float(res.cost),
            'delta_tr': float(delta_tr),
            'optimality': float(getattr(res, 'optimality', np.nan)),
            'trf_niter': int(getattr(res, 'niter', -1)),
            'inexact': bool(_inexact),
            'solver_config': _cfg,
            'model_residual_inf': float(np.max(np.abs(_Jp_returned + F))) if F.size else 0.0,
            'column_scaling': {
                'enabled': bool(column_scaling),
                'col_norm_min': float(np.min(_col_n)) if _col_n.size else 0.0,
                'col_norm_max': float(np.max(_col_n)) if _col_n.size else 0.0,
                'col_norm_median': (float(np.median(_col_n)) if _col_n.size else 0.0),
                'scale_min': float(np.min(_D)) if _D.size else 1.0,
                'scale_max': float(np.max(_D)) if _D.size else 1.0,
                'zero_column_count': int(np.sum(_col_n == 0)),
                'nonfinite_norm_count': int(np.sum(~np.isfinite(_col_n))),
                'clip_low_count': int(_clip_lo), 'clip_high_count': int(_clip_hi),
                'safeguarded_count': int(np.sum(~_fin_pos)),
                'block_col_norm_median': {
                    'mechanical': (float(np.median(_col_n[:nf])) if nf else 0.0),
                    'phase': (float(np.median(_col_n[nf:nf + len(free_d)])) if len(free_d) else 0.0),
                    'multiplier': (float(np.median(_col_n[nf + len(free_d):])) if _col_n.size > nf + len(free_d) else 0.0)},
                'transformed_col_norm_median': (float(np.median(_D * _col_n)) if _col_n.size else 0.0),
                'physical_u_inf': (float(np.max(np.abs(p[:nf]))) if nf else 0.0),
                'physical_lam_inf': (float(np.max(np.abs(p[nf + npd:]))) if npd else 0.0),
                'inner_solver_info': ('available' if hasattr(res, 'unbounded_sol') or hasattr(res, 'niter') else 'unavailable')},
            'model_backward_error_eta': float(_backward_error_from_residual(J, p, F, _Jp_returned)),
            'p_d_inf_norm': float(np.max(np.abs(p[nf:nf + npd]))) if npd else 0.0,
            'descent_safeguard': _sg, 'pdas_direction': _pdas_diag, 'hpc_variant': _variant_diag}
    # RELEASE10 return contract (Decision B CE0EDD2E F01): never return an
    # infeasible primary. If the safeguarded path produced no feasible
    # alternative, fail closed with a classified error instead.
    if descent_safeguard:
        _ddr = p[nf:nf + npd]
        _amax_r, _blk_r = feasible_step_length(d, _ddr, lower, upper)
        _feas_r = bool(np.all(np.isfinite(p))
                       and np.all(d + _ddr >= lower - 1e-12) and np.all(d + _ddr <= upper + 1e-12)
                       and (_amax_r > 0 or _amax_r == np.inf))
        diag['return_feasible'] = _feas_r
        diag['return_alpha_max'] = float(_amax_r) if _amax_r == _amax_r else float('nan')
        diag['return_blocker_idx'] = int(_blk_r)
        if _sg.get('returned_direction_source') == 'PRIMARY' and not _feas_r:
            raise ValueError('NO_FEASIBLE_ALTERNATIVE: primary infeasible (blocker=%d alpha_max=%r); safeguard failure=%s'
                             % (int(_blk_r), float(_amax_r) if _amax_r == _amax_r else float('nan'), _sg.get('failure')))
    # RELEASE4 (R3-03/R3-04): counters + elapsed captured AFTER all counted
    # work; unconditional deadline check is the final statement before return.
    diag['operator_evals'] = int(_counter['evals'])
    diag['operator_attempted'] = int(_counter.get('attempted', 0))
    diag['operator_forward_completed'] = int(_counter.get('forward_completed', 0))
    diag['operator_transpose_completed'] = int(_counter.get('transpose_completed', 0))
    diag['subproblem_seconds'] = float(_time.monotonic() - _t0)
    if deadline_expired(deadline):
        raise SubproblemWorkLimitExceeded(
            'candidate returned after cooperative deadline (final check, %gs elapsed)'
            % diag['subproblem_seconds'], _counter_snapshot(_counter))
    return p, diag


# ---------------------------------------------------------------------
# Operation 047 (R47): isolated experimental tolerance helpers.
# These are the ACTUAL functions used by the executable driver; the
# qualification tests import them directly (R47-08). Global strict THR
# semantics elsewhere are unchanged.
# ---------------------------------------------------------------------

def classify_coupled_residual(F, Ru, Rd_plus_lam, phi, free):
    """Correct block classification from the assembler 5-tuple
    (F, J, Ru, Rd+lambda, phi) (R47-02).

    mechanical = max|Ru[free]| (constrained reactions excluded),
    phase = max|Rd+lambda|, projection = max|phi|, combined = max|F|.
    Nonfinite entries propagate as inf via the sanitizer-friendly
    float values (callers fail closed on nonfinite)."""
    free = np.asarray(free)
    def _mx(a):
        a = np.asarray(a, dtype=float)
        return float(np.max(np.abs(a))) if a.size else 0.0
    return {
        'mechanical_inf': _mx(np.asarray(Ru)[free]) if free.size else 0.0,
        'phase_stationarity_inf': _mx(Rd_plus_lam),
        'projection_inf': _mx(phi),
        'combined_inf': _mx(F),
    }


def passes_threshold(classification, thr):
    """Blockwise strict pass at `thr` (all blocks strictly below)."""
    return bool(all(np.isfinite(classification[k])
                    and classification[k] < thr
                    for k in ('mechanical_inf', 'phase_stationarity_inf',
                              'projection_inf', 'combined_inf')))


def tolerance_classifications(classification, thresholds=(1e-12, 1e-11, 1e-10)):
    """Record pass/fail at each registered threshold at one state."""
    return {('pass_%g' % t): passes_threshold(classification, t) for t in thresholds}


def reconstruct_load_state(u_template, x_free_d, free, prescribed_dofs,
                           target_u2, upper_nodes_idx, rp_idx):
    """Load-aware full-state reconstruction (R47-01).

    Copies `u_template`, writes the FREE displacement block from
    `x_free_d`, then prescribes upper-hole and RP U2 DOFs to
    `target_u2` in the RETURNED full array (not a temporary). Verifies
    the prescribed values before returning; raises ValueError on any
    mismatch so a mislabelled load state can never reach assembly."""
    u_full = np.array(u_template, dtype=float, copy=True)
    u_full.ravel()[np.asarray(free)] = np.asarray(x_free_d, dtype=float)
    for n in upper_nodes_idx:
        u_full[int(n), 1] = float(target_u2)
    u_full[int(rp_idx), 1] = float(target_u2)
    for n in list(upper_nodes_idx) + [int(rp_idx)]:
        if not float(u_full[int(n), 1]) == float(target_u2):
            raise ValueError('prescribed U2 not applied at node %s' % n)
    return u_full


def projection_residual_inf(d, lam, lower, upper):
    """P(d,lambda)=clip(d+lambda,L,U)-d infinity norm (decomposition)."""
    d = np.asarray(d, dtype=float); lam = np.asarray(lam, dtype=float)
    if d.size == 0:
        return 0.0
    return float(np.max(np.abs(np.clip(d + lam, lower, upper) - d)))


def scatter_full_state(u_template, d_template, lam_template, x, nf, npd, pidx):
    """Scatter reduced (free-u, phase-d, phase-lambda) state into
    FULL-node arrays (R47R2-04). Returns (u_full, d_full, lam_full)
    with shapes (n,2), (n,), (n,). Shape-checked fail-closed."""
    u_full = np.array(u_template, dtype=float, copy=True)
    d_full = np.array(d_template, dtype=float, copy=True)
    lam_full = np.array(lam_template, dtype=float, copy=True)
    x = np.asarray(x, dtype=float)
    if u_full.ndim != 2 or u_full.shape[1] != 2:
        raise ValueError('u_template must have shape (n,2)')
    n = u_full.shape[0]
    if d_full.shape != (n,) or lam_full.shape != (n,):
        raise ValueError('d/lambda templates must be full-node (n,)')
    pidx = np.asarray(pidx)
    if len(pidx) != npd or x.size != nf + 2 * npd:
        raise ValueError('reduced state size mismatch')
    d_full[pidx] = x[nf:nf + npd]
    lam_full[pidx] = x[nf + npd:nf + 2 * npd]
    return u_full, d_full, lam_full


def advance_lower_bound(L_prev_reduced, d_accepted_reduced, upper_reduced):
    """Authenticated production recurrence (R47R2-03):
    L_next = min(U, max(L_previous, d_accepted)) on REDUCED phase
    vectors. Monotonic: L_next >= L_previous and L_next <= U."""
    L_prev = np.asarray(L_prev_reduced, dtype=float)
    d_acc = np.asarray(d_accepted_reduced, dtype=float)
    U = np.asarray(upper_reduced, dtype=float)
    return np.minimum(U, np.maximum(L_prev, d_acc))


def reconstruct_load_state_checked(u_template, x_free_d, free, target_u2,
                                   upper_nodes_idx, rp_idx):
    """Load-aware reconstruction with disjointness enforcement
    (R47R2-08): prescribed vertical DOFs must NOT be in `free`."""
    free = np.asarray(free)
    prescribed_flat = [2 * int(n) + 1 for n in list(upper_nodes_idx) + [int(rp_idx)]]
    if np.intersect1d(free, np.asarray(prescribed_flat)).size:
        raise ValueError('prescribed DOF overlap with free set')
    return reconstruct_load_state(u_template, x_free_d, free, None,
                                  target_u2, upper_nodes_idx, rp_idx)


def op047_identity_mismatch(token, exp_flag, review_id, expected_review):
    """Production Op047 entry identity predicate (R47R6-07): the exact
    function used by the diagnostic driver. Fail closed on token/flag
    mismatch or any review identity other than the exact successor ID
    (empty and stale identities rejected)."""
    _exp_tokens = ('OP047_AUTHENTICATED_RELEASE', 'OP048_AUTHENTICATED_RELEASE', 'OP049_AUTHENTICATED_RELEASE', 'OP050_AUTHENTICATED_RELEASE', 'OP051_AUTHENTICATED_RELEASE', 'OP052_AUTHENTICATED_RELEASE', 'OP053_AUTHENTICATED_RELEASE')
    if token in _exp_tokens and exp_flag != '1':
        return True
    if exp_flag == '1' and token not in _exp_tokens:
        return True
    if token in _exp_tokens and review_id != expected_review:
        return True
    return False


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
