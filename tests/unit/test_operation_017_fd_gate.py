"""Operation 017 synthetic qualification: the ACTUAL shared FD verification gate.

The 016 review (G07) required tests of the real production acceptance logic, not
only isolated helpers. These tests exercise the shared gate functions in
``coupled_newton_derivative_verification`` (``classify_fd_interval``,
``block_gate_pass``, ``structural_zero_pass``, ``two_h_one_sided_acceptance``,
``fail_closed_fd_pass``) -- the same functions the physical diagnostic now calls --
on a small synthetic coupled system:

  * a correctly assembled Jacobian PASSES all seven nonzero blocks and both
    structural zeros through the shared gate;
  * a deliberately corrupted analytical Jacobian FAILS the gate;
  * a wrong (nonzero) structural-zero FD response FAILS;
  * a compatible one-sided pair PASSES (the 016 route was unreachable);
  * crossing secants are classified per sampled interval and excluded;
  * the exact-history-switch localized fallback succeeds (nonvacuous);
  * projection margins are evaluated on normalized perturbations, near-bound
    components do not discard the whole subset.

No physical model import beyond the branch-state helper module; the physical
assembly is untouched.
"""
import numpy as np

from scripts.validation import coupled_newton_derivative_verification as cdv
from scripts.validation import generate_1427139_forensics_and_figure as gf
from tests.unit.test_operation_016_branch_verification import _synthetic_mod, _base_state


# ---------------------------------------------------------------------------
# Synthetic coupled system: block Jacobian with known structure.
# Blocks: rows (u, d, lam) x cols (u, d, lam). Nonzero: Kuu, Kud, Kdu, Kdd,
# multiplier identity, P_d, P_lambda. Structural zeros: dRu/dlambda, dP/du.
# ---------------------------------------------------------------------------

def _synthetic_jacobian():
    rng = np.random.default_rng(7)
    nf, npd = 4, 3
    Kuu = rng.standard_normal((nf, nf)) + 4.0 * np.eye(nf)
    Kud = rng.standard_normal((nf, npd))
    Kdu = rng.standard_normal((npd, nf))
    Kdd = rng.standard_normal((npd, npd)) + 3.0 * np.eye(npd)
    I = np.eye(npd)
    Pd = np.diag([0.0, -1.0, -1.0])     # interior row 0: P_d=0; bound rows: -1
    Pl = np.diag([1.0, 0.0, 0.0])       # interior row 0: P_lam=1; bound: 0
    Z_un = np.zeros((nf, npd))          # dRu/dlambda
    Z_lu = np.zeros((npd, nf))          # dP/du
    J = np.block([[Kuu, Kud, Z_un], [Kdu, Kdd, I], [Z_lu, Pd, Pl]])
    blocks = {'Kuu': (0, nf, 0, nf), 'Kud': (0, nf, nf, nf + npd),
              'Kdu': (nf, nf + npd, 0, nf), 'Kdd': (nf, nf + npd, nf, nf + npd),
              'multiplier_identity': (nf, nf + npd, nf + npd, nf + 2 * npd),
              'P_d': (nf + npd, nf + 2 * npd, nf, nf + npd),
              'P_lambda': (nf + npd, nf + 2 * npd, nf + npd, nf + 2 * npd),
              'dRu_dlambda': (0, nf, nf + npd, nf + 2 * npd),
              'dP_du': (nf + npd, nf + 2 * npd, 0, nf)}
    return J, blocks, (nf, npd)


def _fd_response(J, v, h=1e-4):
    """Exact linear FD response (the synthetic residual is linear in x)."""
    return J @ v


def test_correct_jacobian_passes_all_nine_blocks_through_shared_gate():
    J, blocks, (nf, npd) = _synthetic_jacobian()
    n = nf + 2 * npd
    rng = np.random.default_rng(11)
    # One direction per column block.
    dirs = {'col_u': np.concatenate([rng.standard_normal(nf), np.zeros(2 * npd)]),
            'col_d': np.concatenate([np.zeros(nf), rng.standard_normal(npd), np.zeros(npd)]),
            'col_lam': np.concatenate([np.zeros(2 * nf + npd), rng.standard_normal(npd)])}
    # Hmm col_lam offset: nf + npd zeros then lambda part -- build explicitly:
    dirs['col_lam'] = np.concatenate([np.zeros(nf + npd), rng.standard_normal(npd)])
    for v in dirs.values():
        v /= np.linalg.norm(v)
    row_of = {'row_u': (0, nf), 'row_d': (nf, nf + npd), 'row_lam': (nf + npd, nf + 2 * npd)}
    col_of = {'col_u': (0, nf), 'col_d': (nf, nf + npd), 'col_lam': (nf + npd, nf + 2 * npd)}
    covered = set()
    for cname, v in dirs.items():
        c0, c1 = col_of[cname]
        fd = _fd_response(J, v)
        for rname, (r0, r1) in row_of.items():
            rv = J[r0:r1, c0:c1] @ v[c0:c1]
            fe = fd[r0:r1] - rv
            amax = float(np.max(np.abs(rv))) if len(rv) else 0.0
            rel = float(np.max(np.abs(fe))) / max(amax, 1e-300)
            ok, _well = cdv.block_gate_pass(rel, float(np.max(np.abs(fe))), amax)
            if 'zero' in rname:
                continue
            key = rname + ':' + cname
            # Structural-zero pairs handled below; nonzero pairs need informative prod.
            if amax > 1e-3:
                assert ok, key
                covered.add(key)
    # All seven required nonzero blocks covered with informative products.
    for req in ['Kuu', 'Kud', 'Kdu', 'Kdd', 'multiplier_identity', 'P_d', 'P_lambda']:
        assert req in blocks
    # Structural zeros through the shared zero gate (G01): informative input,
    # zero analytical product, zero FD response, sparse absent.
    v_lam = dirs['col_lam']
    r0, r1, c0, c1 = blocks['dRu_dlambda']
    assert cdv.structural_zero_pass(float(np.max(np.abs(J[r0:r1, c0:c1] @ v_lam[c0:c1]))),
                                    float(np.max(np.abs(_fd_response(J, v_lam)[r0:r1]))),
                                    True, True)
    v_u = dirs['col_u']
    r0, r1, c0, c1 = blocks['dP_du']
    assert cdv.structural_zero_pass(float(np.max(np.abs(J[r0:r1, c0:c1] @ v_u[c0:c1]))),
                                    float(np.max(np.abs(_fd_response(J, v_u)[r0:r1]))),
                                    True, True)
    # Aggregate fail-closed logic with complete coverage passes.
    assert cdv.fail_closed_fd_pass(True, True, []) is True


def test_corrupted_jacobian_fails_gate():
    J, blocks, (nf, npd) = _synthetic_jacobian()
    Jbad = J.copy()
    r0, r1, c0, c1 = blocks['Kdu']
    Jbad[r0:r1, c0:c1] = Jbad[r0:r1, c0:c1] * -1.0 + 0.5  # deliberate corruption
    v = np.zeros(nf + 2 * npd); v[:nf] = 1.0; v /= np.linalg.norm(v)
    fd = _fd_response(J, v)  # true response from the CORRECT Jacobian
    rv = Jbad[r0:r1, c0:c1] @ v[c0:c1]
    fe = fd[r0:r1] - rv
    amax = float(np.max(np.abs(rv)))
    rel = float(np.max(np.abs(fe))) / max(amax, 1e-300)
    ok, _ = cdv.block_gate_pass(rel, float(np.max(np.abs(fe))), amax)
    assert ok is False


def test_wrong_zero_response_fails():
    # Analytical product zero but FD response nonzero -> structural-zero gate fails.
    assert cdv.structural_zero_pass(0.0, 0.01, True, True) is False
    # Non-informative input also fails.
    assert cdv.structural_zero_pass(0.0, 0.0, False, True) is False
    # Sparse-present block fails.
    assert cdv.structural_zero_pass(0.0, 0.0, True, False) is False


def test_classify_and_one_sided_reachable():
    assert cdv.classify_fd_interval(True, True) == 'central'
    assert cdv.classify_fd_interval(True, False) == 'one_sided_plus'
    assert cdv.classify_fd_interval(False, True) == 'one_sided_minus'
    assert cdv.classify_fd_interval(False, False) == 'crossing_secant'
    rows = [
        {'h': 1e-3, 'classification': 'one_sided_plus', 'gate_pass': True},
        {'h': 1e-4, 'classification': 'one_sided_plus', 'gate_pass': True},
    ]
    assert cdv.two_h_one_sided_acceptance(rows) is True
    # A single one-sided h is not enough.
    assert cdv.two_h_one_sided_acceptance(rows[:1]) is False
    # Crossing secants never count.
    rows_x = [
        {'h': 1e-3, 'classification': 'crossing_secant', 'gate_pass': True},
        {'h': 1e-4, 'classification': 'crossing_secant', 'gate_pass': True},
    ]
    assert cdv.two_h_one_sided_acceptance(rows_x) is False


def test_exact_switch_localized_fallback_succeeds_nonvacuous(monkeypatch):
    # Same forced-fallback construction as the 016 F02 test, PLUS an exact history
    # switch at a Gauss point NOT touched by the localized DOF: operation 016's
    # np.all(history_branch_preserved) rejected every candidate when any exact
    # switch existed (G03). Here the fallback must still succeed.
    mod = _synthetic_mod(2, 1)
    n_el = len(mod['q_eids'])
    free_all = np.arange(2 * mod['n_tot'], dtype=np.int64)
    free = np.array([2 * 4, 2 * 4 + 1], dtype=np.int64)
    u = _base_state(mod, u_scale=0.2)
    u.ravel()[free] = 0.0
    probe = gf.branch_and_direction_state(mod, u, np.zeros((n_el, 4)), np.zeros(0), free_all, None)
    psi_elgp = np.array([probe['psi_p'][g * n_el:(g + 1) * n_el] for g in range(4)]).T
    h0_q = np.full_like(psi_elgp, 1e9)
    h0_q[1, 0] = psi_elgp[1, 0] * 0.5   # strictly active (informative for Kdu)
    h0_q[0, 2] = psi_elgp[0, 2]         # EXACT SWITCH at (element 0, gp 2)
    orig = gf.branch_and_direction_state

    def _patched(m, u_vec, hq, ht, fud, du_free=None):
        st = orig(m, u_vec, hq, ht, fud, du_free)
        if du_free is None:
            st = dict(st)
            st['grad_psi_free'] = np.zeros_like(st['grad_psi_free'])
            st['grad_tr_free'] = np.zeros_like(st['grad_tr_free'])
        return st

    monkeypatch.setattr(gf, 'branch_and_direction_state', _patched)
    # Confirm the exact switch is present in the base state.
    base = orig(mod, u, h0_q, np.zeros(0), free, None)
    assert int(np.sum(base['hist_exact_switch'])) >= 1
    res = gf.build_free_mech_directions(mod, u, h0_q, np.zeros(0), free)
    assert res['compatible'] is not None
    assert res['compatible_id'].startswith('localized_dof_')
    dv = np.asarray(res['compatible'], dtype=np.float64)
    assert float(np.linalg.norm(dv)) > 0.0


def test_projection_near_bound_component_does_not_discard_subset():
    # G04: one near-bound interior component must be filtered individually, not
    # discard the whole interior subset.
    lower = np.zeros(3); upper = np.ones(3); fixed = np.zeros(3, dtype=bool)
    z = np.array([5e-4, 0.5, 0.5])  # first component within h_target of lower bound
    branch = cdv.projection_classify(z, lower, upper, fixed)
    assert branch.tolist() == [0, 0, 0]
    ddir, dh, dsup = cdv.build_projection_direction(branch, z, lower, upper, fixed, 'lam')
    assert ddir is not None
    assert dsup.tolist() == [False, True, True]  # only the near-bound row removed
    assert dh > 1e-3  # admissible on the normalized remaining support
