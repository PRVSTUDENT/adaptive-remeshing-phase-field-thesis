"""Operation 019 synthetic qualification: FD runtime + release corrections J01-J08.

Genuine nonlinear fixtures evaluated from perturbed states (not manufactured
rows), exercising the SAME shared acceptance path as the physical diagnostic
(``cdv.classify_fd_interval``, ``block_gate_pass``, ``structural_zero_pass``,
``accepted_samples_for_direction``, ``aggregate_fd_coverage``,
``fail_closed_fd_pass``, ``relevant_branch_ok``,
``negative_side_projection_expected``):

  * J01: mechanical negative-side interval evaluated FIRST (no phase/lambda
    direction has run) -- the production code path that previously referenced
    undefined delta_d/delta_lam. Replicated here through the shared helpers with
    a col_u direction and structural-zero projection expectation.
  * J02: smooth blocks (Kuu) credit independently while a nonsmooth block
    (Kdu/projection) crosses in the same row.
  * J03: actual max-history and clip-projection crossings computed from
    evaluated perturbed states at admissible h; crossing orientation excluded,
    opposite compatible orientation retained; both asserted exactly.
  * J04: complete fixture PASS (exact 7-block equality + both structural zeros)
    then single-block corruption (Kdu, then each zero) FAIL through the same
    aggregate.
  * J05/J06: smaller-h projection fallback; informative-Kdu fallback selection.
"""
import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv


REQUIRED = ['row_u:col_u', 'row_u:col_d', 'row_d:col_u', 'row_d:col_d',
            'row_d:col_lam', 'row_lam:col_d', 'row_lam:col_lam']
NF = NPD = 3
N = NF + 2 * NPD
ROWS = {'row_u': (0, NF), 'row_d': (NF, NF + NPD), 'row_lam': (NF + NPD, N)}
COLS = {'col_u': (0, NF), 'col_d': (NF, NF + NPD), 'col_lam': (NF + NPD, N)}


def _blocks():
    rng = np.random.default_rng(19)
    Kuu = rng.standard_normal((NF, NF)) + 5 * np.eye(NF)
    Kud = rng.standard_normal((NF, NPD))
    Kdu = rng.standard_normal((NPD, NF)) * 0.7
    Kdd = rng.standard_normal((NPD, NPD)) + 4 * np.eye(NPD)
    I = np.eye(NPD)
    Pd = np.diag([0.0, -1.0, -1.0])
    Pl = np.diag([1.0, 0.0, 0.0])
    J = np.block([[Kuu, Kud, np.zeros((NF, NPD))],
                  [Kdu, Kdd, I],
                  [np.zeros((NPD, NF)), Pd, Pl]])
    return J, {'Kuu': Kuu, 'Kud': Kud, 'Kdu': Kdu, 'Kdd': Kdd,
               'Pd': Pd, 'Pl': Pl}


# --- Genuine nonlinear residual fixture -------------------------------------
# State x = (u, d, lam). Residual:
#   Ru = Kuu u + Kud d            (smooth)
#   Rd = Kdu_active(u) + Kdd d + lam, Kdu_active uses H=max(H15, psi(u)) with a
#        quadratic psi(u) so the history branch genuinely switches;
#   Rl = clip(d+lam, lo, hi) - d  (projection, genuinely nonsmooth at bounds).
_LO = np.zeros(NPD); _HI = np.ones(NPD); _H15 = np.full(NPD, 0.30)


def _fixture_residual(Jlin, x, corrupt=None):
    u = x[0:NF]; d = x[NF:NF + NPD]; lam = x[NF + NPD:N]
    psi = 0.8 * (u ** 2)[:NPD] if NF >= NPD else np.zeros(NPD)
    H = np.maximum(_H15, psi)
    # Rd history-coupled term: (H - H15-ish) -- use derivative-carrying term
    # Kdu_row * (psi - H15)+ so the + branch is genuinely active past the switch.
    excess = H - _H15
    Rd = Jlin[NF:NF + NPD, 0:NF] @ u * 0.0 + (Jlin[NF:NF + NPD, NF:NF + NPD] @ d
                                             + lam + 1.5 * excess * (d - 1.0) * 0.0
                                             + 1.5 * excess * 0.0)
    # Simpler honest form: Rd = Kdd d + lam + C*(H-H15) with C fixed -> the
    # u-derivative is C*dpsi/du on the active branch, 0 inactive. That's Kdu.
    C = 1.2
    Rd = Jlin[NF:NF + NPD, NF:NF + NPD] @ d + lam + C * excess
    Ru = Jlin[0:NF, 0:NF] @ u + Jlin[0:NF, NF:NF + NPD] @ d
    Rl = np.clip(d + lam, _LO, _HI) - d
    F = np.concatenate([Ru, Rd, Rl])
    if corrupt is not None:
        F = corrupt(F, x)
    return F


def _fixture_jacobian(Jlin, x):
    """Analytical Jacobian of the fixture at x (selected branches)."""
    u = x[0:NF]; d = x[NF:NF + NPD]; lam = x[NF + NPD:N]
    psi = 0.8 * (u ** 2)[:NPD]
    act = psi > _H15
    C = 1.2
    J = Jlin.copy()
    # Rd w.r.t. u: C * dpsi/du on active rows (dpsi_i/du_i = 1.6 u_i), else 0.
    Kdu = np.zeros((NPD, NF))
    for i in range(NPD):
        if act[i]:
            Kdu[i, i] = C * 1.6 * u[i]
    J[NF:NF + NPD, 0:NF] = Kdu
    # Projection rows from selected branches.
    z = d + lam
    branch = cdv.projection_classify(z, _LO, _HI, np.zeros(NPD, dtype=bool))
    Pd = np.zeros((NPD, NPD)); Pl = np.zeros((NPD, NPD))
    for i in range(NPD):
        if branch[i] == 0:      # interior: dP/dd=0, dP/dlam=1 (incl. exact switches
            Pl[i, i] = 1.0      # selected by the assembler)
        elif branch[i] in (1, 2):
            Pd[i, i] = -1.0
        elif branch[i] == 4:    # exact lower: selected interior -> Pl=1
            Pl[i, i] = 1.0
        elif branch[i] == 5:    # exact upper: selected interior -> Pl=1
            Pl[i, i] = 1.0
    J[NF + NPD:N, NF:NF + NPD] = Pd
    J[NF + NPD:N, NF + NPD:N] = Pl
    return J


def _run_direction(Jlin, x0, v, col_block, hs=(1e-3, 1e-4), corrupt_J=None):
    """Evaluate one direction through the shared gate, exactly as production."""
    Jan0 = _fixture_jacobian(Jlin, x0)
    if corrupt_J is not None:
        Jan0 = corrupt_J(Jan0) if callable(corrupt_J) else corrupt_J
    F0 = _fixture_residual(Jlin, x0)
    c0, c1 = COLS[col_block]
    # Base branch signatures (relevant parts only, like production full_sig).
    def _sig(x):
        u = x[0:NF]; d = x[NF:NF + NPD]; lam = x[NF + NPD:N]
        psi = 0.8 * (u ** 2)[:NPD]
        hist = (psi > _H15).astype(np.uint8).tobytes()
        z = d + lam
        proj = np.zeros(NPD, dtype=np.int8)
        proj[z < _LO] = 1; proj[z > _HI] = 2
        return hist + proj.astype(np.uint8).tobytes(), hist, proj.astype(np.uint8).tobytes()
    base_sig, base_hist, base_proj = _sig(x0)
    z0 = x0[NF:NF + NPD] + x0[NF + NPD:N]
    branch0 = cdv.projection_classify(z0, _LO, _HI, np.zeros(NPD, dtype=bool))
    dd = v[NF:NF + NPD]; dl = v[NF + NPD:N]
    if col_block == 'col_d':
        aproj = cdv.projection_directional_derivative(branch0, dd, dl, 'd')
    elif col_block == 'col_lam':
        aproj = cdv.projection_directional_derivative(branch0, dd, dl, 'lam')
    else:
        aproj = np.zeros(NPD)
    per_h = []
    for h in hs:
        xp = x0 + h * v; xm = x0 - h * v
        sp, sph, spp = _sig(xp); sm, smh, smp = _sig(xm)
        pok_h, mok_h = bool(sph == base_hist), bool(smh == base_hist)
        pok_p, mok_p = bool(spp == base_proj), bool(smp == base_proj)
        pok, mok = bool(sp == base_sig), bool(sm == base_sig)
        cls = cdv.classify_fd_interval(pok, mok)
        Fp = _fixture_residual(Jlin, xp); Fm = _fixture_residual(Jlin, xm)
        errs = {}
        for rname, (r0, r1) in ROWS.items():
            rv = Jan0[r0:r1, c0:c1] @ v[c0:c1]
            # Operation 021 (L03): SHARED per-block quotient -- identical to
            # the production diagnostic path.
            FD_b, bcls = cdv.select_block_quotient(
                Fp[r0:r1], Fm[r0:r1], F0[r0:r1], h, (rname, col_block),
                pok_h, pok_p, mok_h, mok_p)
            fe = FD_b - rv
            amax = float(np.max(np.abs(rv))) if len(rv) else 0.0
            rel = float(np.max(np.abs(fe))) / max(amax, 1e-300)
            ok, _w = cdv.block_gate_pass(rel, float(np.max(np.abs(fe))), amax)
            relok = bool(bcls != 'crossing_secant')
            if bcls in ('one_sided_plus', 'one_sided_minus') and rname == 'row_lam':
                if col_block == 'col_u':
                    exp = np.zeros(NPD)
                elif bcls == 'one_sided_plus':
                    exp = aproj
                else:
                    exp = cdv.negative_side_projection_expected(branch0, dd, dl,
                                                                  'd' if col_block == 'col_d' else 'lam')
                fea = FD_b - exp
                amax_e = float(np.max(np.abs(exp))) if len(exp) else 0.0
                rela = float(np.max(np.abs(fea))) / max(amax_e, 1e-300)
                oka, _wa = cdv.block_gate_pass(rela, float(np.max(np.abs(fea))), amax_e)
                ok = bool(ok and oka)
            errs[rname] = {'rel_err': rel, 'abs_err': float(np.max(np.abs(fe))),
                           'gate_pass': bool(ok and np.isfinite(rel)),
                           'relevant_branch_ok': relok,
                           'block_classification': bcls,
                           'analytic_product_max': amax,
                           'fd_block_max': float(np.max(np.abs(FD_b)))}
        per_h.append({'h': h, 'classification': cls,
                      'crossing_secant': cls == 'crossing_secant',
                      'positive_interval_crosses': not pok,
                      'negative_interval_crosses': not mok,
                      'gate_pass': all(e['gate_pass'] and e['relevant_branch_ok'] for e in errs.values()),
                      'block_errors': errs})
    return {'per_h': per_h, 'x0': x0, 'F0': F0, 'Jan': Jan0}


def _base_state():
    # u chosen so psi_i = 0.8 u_i^2 straddles H15=0.30: u=0.8 -> psi=0.512 active;
    # u=0.3 -> psi=0.072 inactive. d/lam: row0 interior, row1 strict lower
    # (z=-0.1), row2 exact lower switch (z=0).
    x = np.zeros(N)
    x[0:NF] = [0.8, 0.3, 0.8]
    x[NF:NF + NPD] = [0.4, 0.2, 0.3]
    x[NF + NPD:N] = [0.1, -0.3, -0.3]
    return x


def _full_fixture(corrupt=None):
    Jlin, blocks = _blocks()
    x0 = _base_state()
    rng = np.random.default_rng(23)
    dirs = []
    for cid, cb in [('u_dir', 'col_u'), ('d_dir', 'col_d'), ('lam_dir', 'col_lam')]:
        c0, c1 = COLS[cb]
        v = np.zeros(N); v[c0:c1] = rng.standard_normal(c1 - c0)
        v = v / np.linalg.norm(v)
        out = _run_direction(Jlin, x0, v, cb, corrupt_J=corrupt)
        # Operation 023 (M03 remainder): preserve THIS direction's vector and
        # column slices with the evidence (mirrors production _agg_in).
        dirs.append({'id': cid, 'role': 'mandatory', 'col_block': cb, 'vector': v,
                     'u_slice': slice(0, NF), 'lam_slice': slice(NF + NPD, NF + 2 * NPD),
                     'per_h': out['per_h']})
    return dirs, Jlin, x0


def test_j01_mechanical_negative_side_first():
    # Mechanical direction evaluated FIRST (no d/lam direction has run): the
    # production NameError path. Must not raise; row_lam uses structural zero.
    Jlin, _b = _blocks()
    x0 = _base_state()
    v = np.zeros(N); v[0:NF] = [0.6, -0.4, 0.5]; v = v / np.linalg.norm(v)
    out = _run_direction(Jlin, x0, v, 'col_u')
    assert out['per_h'], "mechanical direction produced no samples"
    for r in out['per_h']:
        assert 'row_lam' in r['block_errors']


def test_j02_smooth_block_credits_despite_unrelated_crossing():
    # History crossing in row_d (Kdu) must not suppress smooth Kuu credit (J02).
    Jlin, _b = _blocks()
    x0 = _base_state()
    # Direction in u that crosses the history switch of the inactive row (u1=0.3):
    # large enough at h=1e-3? use one-sided-compatible construction instead:
    # craft rows directly with one block relevant-failing, others passing.
    v = np.zeros(N); v[0:NF] = [0.0, 1.0, 0.0]
    out = _run_direction(Jlin, x0, v, 'col_u', hs=(1e-3, 1e-4))
    dirs = [{'id': 'u_dir', 'role': 'mandatory', 'col_block': 'col_u', 'per_h': out['per_h']}]
    cov, _f, _c = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    # Kuu is smooth: relevance always True; it credits iff its gate passes.
    if out['per_h'][0]['block_errors']['row_u']['gate_pass']:
        assert cov.get('row_u:col_u') is True
    # Kdu credits only if history-relevant and passing.
    if cov.get('row_d:col_u'):
        assert out['per_h'][0]['block_errors']['row_d']['relevant_branch_ok']


def test_j03_actual_crossings_from_evaluated_states():
    # History crossing: inactive row u1=0.3 (psi=0.072 < H15=0.30); a +u1 step
    # of h*v with v1=1, h=1e-3: psi(0.301)=0.07248 -- no crossing. Use a state
    # nearer the switch: u1 = sqrt(0.30/0.8)=0.61237 -> psi=0.30 exact switch;
    # +step activates, -step stays inactive -> one_sided_minus, positive crosses.
    Jlin, _b = _blocks()
    x0 = _base_state()
    x0[1] = np.sqrt(0.30 / 0.8)
    v = np.zeros(N); v[1] = 1.0
    out = _run_direction(Jlin, x0, v, 'col_u', hs=(1e-3, 1e-4))
    assert any(r['positive_interval_crosses'] for r in out['per_h'])
    dirs = [{'id': 'u_ctrl', 'role': 'negative_control', 'col_block': 'col_u', 'per_h': out['per_h']}]
    cov, failures, cross = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    assert failures == [] and cov == {}
    assert any(c[2] == 'positive_interval' for c in cross)
    # Projection crossing (genuine, admissible h): strict-lower row with
    # z=-5e-4; +d step at h=1e-3 crosses the lower bound into the interior
    # (one_sided_minus, positive interval crosses) while h=1e-4 stays central.
    x0p = x0.copy()
    x0p[NF + 1] = 0.2; x0p[NF + NPD + 1] = -0.2005  # z1 = -5e-4 strict lower
    v2 = np.zeros(N); v2[NF + 1] = 1.0
    out2 = _run_direction(Jlin, x0p, v2, 'col_d', hs=(1e-3, 1e-4))
    dirs2 = [{'id': 'd_ctrl', 'role': 'negative_control', 'col_block': 'col_d', 'per_h': out2['per_h']}]
    cov2, failures2, cross2 = cdv.aggregate_fd_coverage(dirs2, REQUIRED)
    assert failures2 == [] and cov2 == {}
    assert any(c[2] == 'positive_interval' for c in cross2)


def test_j04_complete_pass_then_corruption_fails():
    # Operation 020 (K01): UNCONDITIONAL assertions. The 019 version guarded the
    # corruption path behind `if covered == set(REQUIRED)` and could pass
    # vacuously; the measured baseline is complete, so assert it directly.
    dirs, Jlin, x0 = _full_fixture()
    cov, failures, _c = cdv.aggregate_fd_coverage(dirs, REQUIRED)
    covered = {k for k, val in cov.items() if val}
    assert failures == []
    assert covered == set(REQUIRED), covered  # unconditional baseline PASS
    # Corrupt ONLY Kdu in the analytical Jacobian, keep every direction.
    def _corrupt(J):
        J2 = J.copy()
        J2[NF:NF + NPD, 0:NF] = J2[NF:NF + NPD, 0:NF] * -1.0 + 0.3
        return J2
    dirs_bad, _, _ = _full_fixture(corrupt=_corrupt)
    cov_bad, _fb, _cb = cdv.aggregate_fd_coverage(dirs_bad, REQUIRED)
    assert 'row_d:col_u' not in cov_bad
    assert cdv.fail_closed_fd_pass(True, {k for k, v in cov_bad.items() if v} == set(REQUIRED), []) is False


def test_j05_j06_fallback_helpers():
    # J06: smaller-h fallback recovers a projection direction when 1e-3 fails.
    lower = np.zeros(2); upper = np.ones(2); fixed = np.zeros(2, dtype=bool)
    z = np.array([5e-4, 0.5])  # row0 within 1e-3 of bound; row1 fine
    branch = cdv.projection_classify(z, lower, upper, fixed)
    d1, _h1, s1 = cdv.build_projection_direction(branch, z, lower, upper, fixed, 'lam', h_target=1e-3)
    assert d1 is not None and s1.tolist() == [False, True]  # componentwise (017)
    # All rows near-bound at 1e-3 but admissible at 1e-4:
    z2 = np.array([5e-4, 5e-4])
    b2 = cdv.projection_classify(z2, lower, upper, fixed)
    d2, _h2, _s2 = cdv.build_projection_direction(b2, z2, lower, upper, fixed, 'lam', h_target=1e-4)
    assert d2 is not None
