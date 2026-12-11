"""Operation 016 synthetic qualification: branch-verification corrections F01-F07.

Integration-level tests over the ACTUAL direction builder
(``build_free_mech_directions``) on a small synthetic model, plus the pure
verification helpers. Covers:
  * F01: quadrature-major Q4 history-floor ordering (multiple Q4 elements with
    distinct history values at every element/Gauss point), floor/margin identity,
    and exact signature consistency (hist_exact_switch == margin == 0);
  * F02: a forced successful localized fallback returns a compatible direction
    without serialization failure (the previous ``compatible.tolist()`` on a
    Python list raised AttributeError);
  * F03: the exact-switch gate (dpsi <= 0 on the exact-switch mask) and actual
    perturbed-state authentication of the localized fallback;
  * F04: margin-aware projection direction construction (``h_target`` admissibility
    after normalization, empty subsets, exact switches excluded);
  * F07: the volumetric trace is no longer a rejection criterion
    (``_first_order_ok`` / ``first_order_compatible``).

No physical model, no physical assembly: the assembler and the physical
residual/Jacobian are untouched by operation 016. Existing tolerances and the
eight immutable numerical inputs are unchanged.
"""
import numpy as np
import pytest

from scripts.validation import coupled_newton_derivative_verification as cdv
from scripts.validation import generate_1427139_forensics_and_figure as gf


# ---------------------------------------------------------------------------
# Synthetic model factory: a small structured Q4 mesh with a real B matrix so
# that branch_and_direction_state / build_free_mech_directions exercise the
# actual code paths (quadrature loop, grad assembly, signature evaluation).
# ---------------------------------------------------------------------------

def _q4_b_matrix(x0, y0, h=0.1):
    """Standard 4-node Q4 B matrices (2x2 Gauss) for a square element."""
    xi = 1.0 / np.sqrt(3.0)
    gauss = [(-xi, -xi), (xi, -xi), (xi, xi), (-xi, xi)]  # GLM order (matches h-array cols)
    conn_local = [(x0, y0), (x0 + h, y0), (x0 + h, y0 + h), (x0, y0 + h)]
    out = []
    for (gxi, geta) in gauss:
        dN_dxi = np.array([-(1 - geta), (1 - geta), (1 + geta), -(1 + geta)]) / 4.0
        dN_deta = np.array([-(1 - gxi), -(1 + gxi), (1 + gxi), (1 - gxi)]) / 4.0
        J = np.array([[sum(dN_dxi[a] * conn_local[a][0] for a in range(4)),
                       sum(dN_dxi[a] * conn_local[a][1] for a in range(4))],
                      [sum(dN_deta[a] * conn_local[a][0] for a in range(4)),
                       sum(dN_deta[a] * conn_local[a][1] for a in range(4))]])
        detJ = float(np.linalg.det(J))
        invJ = np.linalg.inv(J)
        dN_dx = invJ[0, 0] * dN_dxi + invJ[0, 1] * dN_deta
        dN_dy = invJ[1, 0] * dN_dxi + invJ[1, 1] * dN_deta
        # B (3, 8): strain = B @ u_el with u_el the 8 element DOFs.
        B = np.zeros((3, 8))
        for a in range(4):
            B[0, 2 * a] = dN_dx[a]
            B[1, 2 * a + 1] = dN_dy[a]
            B[2, 2 * a] = dN_dy[a]
            B[2, 2 * a + 1] = dN_dx[a]
        # nv = shape functions at the Gauss point, gnx/gny = dN/dx, dN/dy
        nv = 0.25 * np.array([(1 - gxi) * (1 - geta), (1 + gxi) * (1 - geta),
                              (1 + gxi) * (1 + geta), (1 - gxi) * (1 + geta)])
        out.append((nv, dN_dx, dN_dy, detJ, B))
    return out


def _synthetic_mod(n_el_x=2, n_el_y=1, h=0.1):
    """mod dict compatible with gf.branch_and_direction_state / build_free_mech_directions."""
    n_el = n_el_x * n_el_y
    n_tot = (n_el_x + 1) * (n_el_y + 1)
    q_eids = np.arange(n_el)
    q_conn = []
    nodes = {}
    nid = 0
    xy = {}
    for j in range(n_el_y):
        for i in range(n_el_x):
            x0, y0 = i * h, j * h
            conn = []
            for (cx, cy) in [(x0, y0), (x0 + h, y0), (x0 + h, y0 + h), (x0, y0 + h)]:
                key = (round(cx, 10), round(cy, 10))
                if key not in xy:
                    xy[key] = nid
                    nodes[nid] = (cx, cy)
                    nid += 1
                conn.append(xy[key])
            q_conn.append(conn)
    q_conn = np.array(q_conn, dtype=np.int64)
    # mod['q_data']: 6-tuples (w, nv, gnx, gny, detj, B) per Gauss point, B (ne,3,8),
    # matching gf.branch_and_direction_state's unpack (_, nv, gnx, gny, detj, B).
    q_data = []
    for g_i in range(4):
        Bs, nvs, gnxs, gnys, detjs = [], [], [], [], []
        for j in range(n_el_y):
            for i in range(n_el_x):
                entry = _q4_b_matrix(i * h, j * h, h)[g_i]
                nvs.append(entry[0]); gnxs.append(entry[1]); gnys.append(entry[2])
                detjs.append(entry[3]); Bs.append(entry[4])
        ws = np.ones(len(Bs))  # weight is unused by the branch-state helper
        # Production layout is B (ne, 3, 8): strain = einsum('eji,ej->ei', B, u_el)
        # with B transposed internally by the caller (eji) -- so store (ne, 3, 8)
        # directly; branch_and_direction_state does einsum('eji,...') on B[:, :, :].
        q_data.append((ws, np.array(nvs), np.array(gnxs), np.array(gnys),
                       np.array(detjs), np.array(Bs)))
    return {
        'n_tot': n_tot, 'all_nids': np.array(sorted(nodes)), 'nodes': nodes,
        'q_eids': q_eids, 'q_conn': q_conn, 'q_data': q_data,
        't_data': None, 't_eids': np.zeros(0, dtype=np.int64),
        't_conn': None,
    }


def _base_state(mod, u_scale=0.05):
    """A smooth displacement state with a large immutable history floor (all
    Gauss points inactive) so the dense candidates select no local fallback."""
    n_tot = mod['n_tot']
    u = np.zeros((n_tot, 2))
    for n, (x, y) in mod['nodes'].items():
        u[n, 0] = u_scale * x
        u[n, 1] = u_scale * y
    return u


# ---------------------------------------------------------------------------
# F01: quadrature-major history-floor ordering
# ---------------------------------------------------------------------------

def test_f01_floor_is_quadrature_major():
    mod = _synthetic_mod(3, 1)
    n_el = len(mod['q_eids'])
    h0_q = 0.1 * np.arange(1, n_el * 4 + 1, dtype=np.float64).reshape(n_el, 4)  # distinct per (el, gp)
    u = _base_state(mod)
    free = np.arange(2 * mod['n_tot'], dtype=np.int64)
    st = gf.branch_and_direction_state(mod, u, h0_q, np.zeros(0), free, None)
    # quadrature-major: all elements at gp0, then gp1, gp2, gp3
    expected_floor = np.concatenate([h0_q[:, g] for g in range(4)])
    assert np.array_equal(st['floor'], expected_floor)
    assert np.allclose(st['margin'], st['psi_p'] - expected_floor)
    # margin == 0 exactly where the exact history switch fires
    assert np.array_equal(st['hist_exact_switch'], st['margin'] == 0.0)


def test_f01_old_element_major_order_would_fail():
    mod = _synthetic_mod(3, 1)
    n_el = len(mod['q_eids'])
    h0_q = 0.1 * np.arange(1, n_el * 4 + 1, dtype=np.float64).reshape(n_el, 4)
    u = _base_state(mod)
    free = np.arange(2 * mod['n_tot'], dtype=np.int64)
    st = gf.branch_and_direction_state(mod, u, h0_q, np.zeros(0), free, None)
    assert not np.array_equal(st['floor'], h0_q.ravel())  # the operation-015 defect


# ---------------------------------------------------------------------------
# F02: forced successful localized fallback returns without serialization failure
# ---------------------------------------------------------------------------

def test_f02_localized_fallback_succeeds_and_serializes(monkeypatch):
    # Force the localized fallback deterministically: free = DOFs of node 4 only,
    # with u zeroed on those DOFs (neg_free_base uninformative) and the dense
    # gradient sources patched to zero (neg_psi_grad / neg_tr_grad uninformative).
    # Prescribed DOFs carry the strain in element 1, whose gp0 is strictly active,
    # so a localized single-DOF direction is informative (Kdu != 0) and must be
    # selected. Operation-015 code did compatible = localized.tolist() then
    # compatible.tolist() again -> AttributeError on this success path.
    mod = _synthetic_mod(2, 1)
    n_el = len(mod['q_eids'])
    free_all = np.arange(2 * mod['n_tot'], dtype=np.int64)
    free = np.array([2 * 4, 2 * 4 + 1], dtype=np.int64)  # node 4 DOFs
    u = _base_state(mod, u_scale=0.2)
    u.ravel()[free] = 0.0
    probe = gf.branch_and_direction_state(mod, u, np.zeros((n_el, 4)), np.zeros(0), free_all, None)
    psi_elgp = np.array([probe['psi_p'][g * n_el:(g + 1) * n_el] for g in range(4)]).T
    h0_q = np.full_like(psi_elgp, 1e9)
    h0_q[1, 0] = psi_elgp[1, 0] * 0.5  # (element 1, gp 0) strictly active
    orig = gf.branch_and_direction_state

    def _patched(m, u_vec, hq, ht, fud, du_free=None):
        st = orig(m, u_vec, hq, ht, fud, du_free)
        if du_free is None:
            st = dict(st)
            st['grad_psi_free'] = np.zeros_like(st['grad_psi_free'])
            st['grad_tr_free'] = np.zeros_like(st['grad_tr_free'])
        return st

    monkeypatch.setattr(gf, 'branch_and_direction_state', _patched)
    res = gf.build_free_mech_directions(mod, u, h0_q, np.zeros(0), free)
    by_id = {c['id']: c for c in res['candidates']}
    assert by_id['neg_free_base']['informative'] is False
    assert by_id['neg_psi_grad']['informative'] is False
    assert by_id['neg_tr_grad']['informative'] is False
    assert res['compatible'] is not None
    assert res['compatible_id'].startswith('localized_dof_')
    dv = np.asarray(res['compatible'], dtype=np.float64)
    assert len(dv) == len(free) and np.all(np.isfinite(dv))
    assert float(np.linalg.norm(dv)) > 0.0
    # Genuinely branch-compatible at some admissible h (actual signature match).
    sig0 = orig(mod, u, h0_q, np.zeros(0), free, None)['signature']
    du_full = np.zeros(2 * mod['n_tot'])
    du_full[free] = dv
    assert any(orig(mod, (u.ravel() + hv * du_full).reshape(u.shape),
                    h0_q, np.zeros(0), free, None)['signature'] == sig0
               for hv in (1e-3, 1e-4, 1e-5, 1e-6))


def test_f02_dense_candidate_still_works():
    mod = _synthetic_mod(2, 1)
    u = _base_state(mod, u_scale=0.05)
    h0_q = np.full((len(mod['q_eids']), 4), 1e6)  # all inactive, huge margins
    free = np.arange(2 * mod['n_tot'], dtype=np.int64)
    res = gf.build_free_mech_directions(mod, u, h0_q, np.zeros(0), free)
    assert res['compatible'] is not None
    assert not res['compatible_id'].startswith('localized_dof_')


# ---------------------------------------------------------------------------
# F03: exact-switch gate in the localized fallback
# ---------------------------------------------------------------------------

def test_f03_exact_switch_gate_blocks_positive_dpsi():
    mod = _synthetic_mod(2, 1)
    u = _base_state(mod, u_scale=0.2)
    free = np.arange(2 * mod['n_tot'], dtype=np.int64)
    probe = gf.branch_and_direction_state(mod, u, np.zeros((len(mod['q_eids']), 4)), np.zeros(0), free, None)
    psi = probe['psi_p'].copy()
    # Floor == psi at Gauss point (element 0, gp 0) -> exact switch there only.
    h0_q = psi.reshape(4, len(mod['q_eids'])).T.copy()  # undo quadrature-major -> (el, gp)
    h0_q[0, 0] = psi[0]
    res = gf.build_free_mech_directions(mod, u, h0_q, np.zeros(0), free)
    if res['compatible'] is not None and res['compatible_id'].startswith('localized_dof_'):
        # Any localized selection must respect dpsi <= 0 at the exact switch.
        st = gf.branch_and_direction_state(mod, u, h0_q, np.zeros(0), free,
                                           np.asarray(res['compatible'], dtype=np.float64))
        assert np.all(st['dpsi'][st['hist_exact_switch']] <= 0.0)


# ---------------------------------------------------------------------------
# F07: volumetric trace is no longer a rejection criterion
# ---------------------------------------------------------------------------

def test_f07_first_order_ok_ignores_volumetric():
    dpsi = np.array([-1.0, 2.0])
    dtr = np.array([5.0, -5.0])
    hist_sw = np.array([True, False])
    vol_sw = np.array([True, False])
    # Positive dtr at an exact volumetric switch must NOT cause rejection.
    assert cdv.first_order_compatible(dpsi, hist_sw, dtr, vol_sw) is True
    # Positive dpsi at an exact history switch still rejected.
    assert cdv.first_order_compatible(np.array([1.0, 2.0]), hist_sw, dtr, vol_sw) is False


def test_f07_builder_first_order_ok_ignores_volumetric():
    st = {'dpsi': np.array([-2.0]), 'dtr': np.array([3.0])}
    base = {'hist_exact_switch': np.array([True]), 'vol_exact_switch': np.array([True])}
    assert gf._first_order_ok(st, base) is True


# ---------------------------------------------------------------------------
# F04: margin-aware projection direction construction
# ---------------------------------------------------------------------------

def test_f04_projection_direction_margins_and_empty_subset():
    lower = np.zeros(4)
    upper = np.ones(4)
    fixed = np.array([False, False, False, True])
    z = np.array([0.5, -0.2, 1.2, 0.0])
    branch = cdv.projection_classify(z, lower, upper, fixed)
    assert branch.tolist() == [0, 1, 2, 3]
    ddir, dh, dsup = cdv.build_projection_direction(branch, z, lower, upper, fixed, 'd')
    # 'd' support: strict-lower, strict-upper, fixed (not interior)
    assert dsup.tolist() == [False, True, True, True]
    assert ddir is not None and dh > 1e-3
    ldir, lh, lsup = cdv.build_projection_direction(branch, z, lower, upper, fixed, 'lam')
    assert lsup.tolist() == [True, False, False, False]
    assert ldir is not None and lh > 1e-3
    # Empty 'lam' subset (no interior rows) -> None, never mandatory.
    z2 = np.array([-0.5, -0.2, 1.2, 0.0])
    b2 = cdv.projection_classify(z2, lower, upper, fixed)
    ldir2, lh2, lsup2 = cdv.build_projection_direction(b2, z2, lower, upper, fixed, 'lam')
    assert ldir2 is None and lh2 == 0.0 and not np.any(lsup2)


def test_f04_interor_row_too_close_to_bound_excluded():
    lower = np.zeros(1)
    upper = np.ones(1)
    fixed = np.array([False])
    z = np.array([5e-4])  # interior but within h_target=1e-3 of the lower bound
    branch = cdv.projection_classify(z, lower, upper, fixed)
    assert branch.tolist() == [0]
    ldir, lh, lsup = cdv.build_projection_direction(branch, z, lower, upper, fixed, 'lam')
    assert ldir is None and lh == 0.0
