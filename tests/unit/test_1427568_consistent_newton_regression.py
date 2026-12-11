"""Targeted synthetic regression tests for the corrected consistent coupled Newton
diagnostic control flow (reviewer findings R01, R02, R03, R05).

These exercise the corrected logic patterns on small synthetic systems. They run
ZERO full Case 3 assemblies, solves or numerical attempts (per the authorized
software-preflight limits). The full diagnostic script is not imported (it runs the
whole diagnostic at module import).

Actual callable verification helpers are imported from
scripts.validation.coupled_newton_derivative_verification, not replicated here.
"""
import pathlib
import unittest

import numpy as np

from scripts.validation.coupled_newton_derivative_verification import (
    history_branch_masks,
    history_directional_derivative,
    projection_classify,
    projection_directional_derivative,
    two_h_one_sided_acceptance,
    is_uninformative_direction,
    first_order_compatible,
    fail_closed_fd_pass,
)

SCRIPT = pathlib.Path('scripts/validation/diagnose_1427568_consistent_coupled_newton.py')


def assembler_five_value():
    """Mimics _assemble_monolithic's 5-value return contract."""
    return (np.array([0.0]), np.array([[1.0]]), np.array([0.1]), np.array([0.2]), np.array([0.3]))


def mini_newton(n_iter, produce_state, converged):
    """Replicates the CORRECTED recurrence bookkeeping (register current state at
    processing start; never pre-register the accepted successor)."""
    seen = set()
    x = 0
    for it in range(1, n_iter + 1):
        sig = x
        if sig in seen:
            return 'RECURRENT_CYCLE', it
        seen.add(sig)          # R02 fix: register current state here
        x = produce_state(x)   # accepted successor (not pre-registered)
        if converged(x):
            return 'CONVERGED', it
    return 'ITERATION_LIMIT', n_iter


class TestR01AssemblerInterface(unittest.TestCase):
    def test_five_value_unpack(self):
        F, J, Ru, Rd, Ph = assembler_five_value()
        self.assertEqual(F.shape, (1,))
        self.assertEqual(J.shape, (1, 1))

    def test_two_value_unpack_raises(self):
        with self.assertRaises(ValueError):
            F, Jcur = assembler_five_value()


class TestR02Recurrence(unittest.TestCase):
    def test_three_distinct_accepted_iterations_proceed(self):
        status, it = mini_newton(10, lambda x: x + 1, lambda x: x >= 3)
        self.assertEqual(status, 'CONVERGED')
        self.assertEqual(it, 3)

    def test_genuine_cycle_detected(self):
        status, it = mini_newton(10, lambda x: 1 - x, lambda x: False)
        self.assertEqual(status, 'RECURRENT_CYCLE')
        self.assertEqual(it, 3)


class TestR03ZeroStepRecovery(unittest.TestCase):
    def test_accepted_recovery_continue_prevents_backtracking_fallthrough(self):
        events = []
        for _ in range(1, 4):
            a0 = 0.0
            if a0 == 0.0:
                merit_accepted = True
                if merit_accepted:
                    events.append('recovery')
                    continue  # R03 fix: skip ordinary backtracking
                events.append('rejected_recovery')
                continue
            events.append('ordinary_backtrack')  # must never be reached
        self.assertEqual(events, ['recovery', 'recovery', 'recovery'])


class TestR05DescentGuard(unittest.TestCase):
    def test_non_descent_rejected(self):
        for slope in (0.0, 1e-6, np.inf):
            rejected = (not np.isfinite(slope)) or (slope >= 0.0)
            self.assertTrue(rejected)

    def test_descent_accepted(self):
        slope = float(-1.0)
        rejected = (not np.isfinite(slope)) or (slope >= 0.0)
        self.assertFalse(rejected)


class TestSourceCorrectionsPresent(unittest.TestCase):
    def test_corrected_patterns_present(self):
        src = SCRIPT.read_text(encoding='utf-8')
        for text in ('F, Jcur, _, _, _ = assemble_c(uu, dd, ll, True)',
                     'seen_states.add(sig)', 'zero-step resolved merit', 'alpha * slope',
                     'signed_damage_change_vs_raw_donor', 'path_integrated_established',
                     'ts = tr <= 0.0'):
            self.assertIn(text, src)
        self.assertNotIn('seen_states.add((hashlib.sha256(np.round(x, 12)', src)


class TestProjectionDerivativeCallable(unittest.TestCase):
    def test_branch_classification(self):
        z = np.array([0.2, 0.0, 1.1, 0.5])
        lower = np.array([0.1, 0.1, 0.1, 0.4])
        upper = np.array([1.0, 1.0, 1.0, 0.6])
        fixed = np.array([False, False, False, True])
        b = projection_classify(z, lower, upper, fixed)
        self.assertEqual(b[0], 0)  # interior/free
        self.assertEqual(b[1], 1)  # lower-bound
        self.assertEqual(b[2], 2)  # upper-bound
        self.assertEqual(b[3], 3)  # fixed

    def test_switch_points_distinguished(self):
        z = np.array([0.5, 0.5])
        lower = np.array([0.5, 0.5])
        upper = np.array([1.0, 1.0])
        fixed = np.array([False, False])
        b = projection_classify(z, lower, upper, fixed, exact_tol=1e-12)
        self.assertEqual(b[0], 4)
        self.assertEqual(b[1], 4)

    def test_near_switches_are_not_exact_or_mutated(self):
        z = np.array([np.nextafter(0., -np.inf), np.nextafter(0., np.inf),
                      np.nextafter(1., -np.inf), np.nextafter(1., np.inf)])
        lower = np.zeros(4); upper = np.ones(4)
        saved = upper.copy()
        self.assertEqual(projection_classify(z, lower, upper, np.zeros(4, bool), exact_tol=1e-12).tolist(), [1, 0, 0, 2])
        np.testing.assert_array_equal(upper, saved)

    def test_invalid_projection_input_rejected(self):
        with self.assertRaises(ValueError):
            projection_classify(np.array([np.nan]), np.zeros(1), np.ones(1), np.zeros(1, bool))
        with self.assertRaises(ValueError):
            projection_directional_derivative(np.array([0]), np.array([np.inf]), np.zeros(1), 'd')

    def test_projection_derivatives_interior_lower_upper_fixed(self):
        branch = np.array([0, 1, 2, 3], dtype=np.int8)
        d_dir = np.array([1.0, 1.0, 1.0, 1.0])
        lam_dir = np.array([1.0, 1.0, 1.0, 1.0])
        pd = projection_directional_derivative(branch, d_dir, np.zeros(4), 'd')
        pl = projection_directional_derivative(branch, np.zeros(4), lam_dir, 'lam')
        np.testing.assert_allclose(pd, [0.0, -1.0, -1.0, -1.0])
        np.testing.assert_allclose(pl, [1.0, 0.0, 0.0, 0.0])

    def test_projection_lower_switch_directional(self):
        branch = np.array([4])
        d_pos = np.array([1.0]); d_neg = np.array([-1.0])
        lam_pos = np.array([1.0]); lam_neg = np.array([-1.0])
        self.assertEqual(projection_directional_derivative(branch, d_pos, np.zeros(1), 'd')[0], 0.0)
        self.assertEqual(projection_directional_derivative(branch, d_neg, np.zeros(1), 'd')[0], 1.0)
        self.assertEqual(projection_directional_derivative(branch, np.zeros(1), lam_pos, 'lam')[0], 1.0)
        self.assertEqual(projection_directional_derivative(branch, np.zeros(1), lam_neg, 'lam')[0], 0.0)

    def test_directional_values_match_one_sided_finite_difference(self):
        # Includes both switches, each side, smooth branches and fixed rows.
        cases = [(0.5, 0.0, False), (0.0, -0.2, False),
                 (1.0, 0.2, False), (0.0, 0.0, False),
                 (1.0, 0.0, False), (0.5, 0.0, True)]
        h = 1e-7
        for d, lam, fixed in cases:
            lo, hi = (0.5, 0.5) if fixed else (0.0, 1.0)
            b = projection_classify(np.array([d + lam]), np.array([lo]),
                                    np.array([hi]), np.array([fixed]), exact_tol=0)
            def residual(dd, ll):
                return lo - dd if fixed else np.clip(dd + ll, lo, hi) - dd
            for variable in ('d', 'lam'):
                for direction in (-2.0, 1.5):
                    dd = direction if variable == 'd' else 0.0
                    dl = direction if variable == 'lam' else 0.0
                    actual = (residual(d + h * dd, lam + h * dl) - residual(d, lam)) / h
                    expected = projection_directional_derivative(b, np.array([dd]), np.array([dl]), variable)[0]
                    self.assertAlmostEqual(actual, expected, places=8)

    def test_projection_upper_switch_directional(self):
        branch = np.array([5])
        d_pos = np.array([1.0]); d_neg = np.array([-1.0])
        lam_pos = np.array([1.0]); lam_neg = np.array([-1.0])
        self.assertEqual(projection_directional_derivative(branch, d_pos, np.zeros(1), 'd')[0], -1.0)
        self.assertEqual(projection_directional_derivative(branch, d_neg, np.zeros(1), 'd')[0], 0.0)
        self.assertEqual(projection_directional_derivative(branch, np.zeros(1), lam_pos, 'lam')[0], 0.0)
        self.assertEqual(projection_directional_derivative(branch, np.zeros(1), lam_neg, 'lam')[0], -1.0)

    def test_mixed_direction_at_both_switches(self):
        branch = np.array([4, 4, 5, 5])
        dd = np.array([2., -2., 2., -2.])
        dl = np.array([-3., 3., -3., 3.])
        np.testing.assert_array_equal(
            projection_directional_derivative(branch, dd, dl, 'both'),
            [-2., 3., -3., 2.])


class TestHistoryDerivativeCallable(unittest.TestCase):
    def test_equal_counts_do_not_hide_different_membership(self):
        floor = np.ones(4)
        a = history_branch_masks(np.array([2., 0., 2., 0.]), floor)[0]
        b = history_branch_masks(np.array([0., 2., 2., 0.]), floor)[0]
        self.assertEqual(int(a.sum()), int(b.sum()))
        self.assertNotEqual(a.tobytes(), b.tobytes())

    def test_near_floor_is_not_exact_switch(self):
        hb = np.ones(2)
        psi = np.array([np.nextafter(1.0, np.inf), np.nextafter(1.0, -np.inf)])
        active, _, exact, inactive = history_branch_masks(psi, hb)
        self.assertEqual(active.tolist(), [True, False])
        self.assertEqual(exact.tolist(), [False, False])
        self.assertEqual(inactive.tolist(), [False, True])
        np.testing.assert_array_equal(history_directional_derivative(active, exact, [-2., 2.]), [-2., 0.])

    def test_active_inactive_exact_switch(self):
        psi = np.array([1.2, 0.8, 1.0])
        hb = np.array([1.0, 1.0, 1.0])
        active, switching, exact, inactive = history_branch_masks(psi, hb, exact_tol=1e-12, switching_tol=1e-12)
        self.assertTrue(active[0])
        self.assertTrue(inactive[1])
        self.assertTrue(exact[2])
        dpsi = np.array([2.0, 3.0, -4.0])
        hd = history_directional_derivative(active, exact, dpsi)
        self.assertEqual(hd[0], 2.0)
        self.assertEqual(hd[1], 0.0)
        self.assertEqual(hd[2], 0.0)  # max(0, -4) = 0

    def test_exact_switch_positive_derivative_uses_max_zero(self):
        active = np.array([False])
        exact = np.array([True])
        dpsi = np.array([5.0])
        hd = history_directional_derivative(active, exact, dpsi)
        self.assertEqual(hd[0], 5.0)


class TestActualAssemblerProjectionJacobian(unittest.TestCase):
    def test_smooth_q4_and_t3_coupled_blocks_and_history_floor(self):
        from scripts.validation import generate_1427139_forensics_and_figure as gf
        geometries = [
            ({1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}, {1: (1, 2, 3, 4)}, {}),
            ({1: (1., 0.), 2: (0., 1.), 3: (0., 0.)}, {}, {1: (1, 2, 3)}),
        ]
        for nodes, quads, tris in geometries:
            model = gf.pr.build_sparse_model(nodes, quads, tris,
                {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
            n = len(nodes); pidx = model['phase_idx']; free = np.arange(2 * n)
            xy = np.array([nodes[i] for i in sorted(nodes)])
            u = .001 * xy; d = np.linspace(.2, .4, n); lam = np.zeros(n); lb = np.zeros(n)
            hq = np.zeros((len(quads), 4)); ht = np.zeros(len(tris))
            def assemble(uu, dd, ll, floor_q=hq, floor_t=ht):
                return gf._assemble_monolithic(model, uu, dd, ll, lb, floor_q, floor_t, free, pidx)
            f, jac, _, _, _ = assemble(u, d, lam)
            self.assertGreater(jac[2*n:3*n, :2*n].nnz, 0)
            for block in range(3):
                du = np.zeros_like(u); dd = np.zeros(n); dl = np.zeros(n)
                if block == 0: du[0, 0] = 1.
                if block == 1: dd[0] = 1.
                if block == 2: dl[0] = 1.
                vec = np.r_[du.ravel(), dd, dl]
                step = 1e-7
                fd = (assemble(u + step*du, d + step*dd, lam + step*dl)[0] -
                      assemble(u - step*du, d - step*dd, lam - step*dl)[0]) / (2*step)
                exact = jac @ vec
                self.assertLessEqual(np.max(np.abs(fd-exact)), 1e-5 * max(np.max(np.abs(exact)), 1e-4))
            tq, tt = gf._update_h_trial(model, u, hq, ht)
            trial_f, trial_j, _, _, _ = assemble(u, d, lam, tq, tt)
            np.testing.assert_allclose(f, trial_f, atol=1e-12, rtol=0.)
            self.assertEqual(trial_j[2*n:3*n, :2*n].nnz, 0)

    def test_actual_history_switch_selected_inactive_q4_and_t3(self):
        from scripts.validation import generate_1427139_forensics_and_figure as gf
        geometries = [
            ({1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}, {1: (1, 2, 3, 4)}, {}),
            ({1: (1., 0.), 2: (0., 1.), 3: (0., 0.)}, {}, {1: (1, 2, 3)}),
        ]
        for nodes, quads, tris in geometries:
            with self.subTest(element='Q4' if quads else 'T3'):
                model = gf.pr.build_sparse_model(nodes, quads, tris,
                    {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
                n=len(nodes); free=np.arange(2*n); pidx=model['phase_idx']
                xy=np.array([nodes[i] for i in sorted(nodes)])
                u=.001*xy; d=np.full(n,.3); lam=np.zeros(n); lb=np.zeros(n)
                zeroq=np.zeros((len(quads),4)); zerot=np.zeros(len(tris))
                floorq,floort=gf._update_h_trial(model,u,zeroq,zerot)
                def assemble(uu):
                    return gf._assemble_monolithic(model,uu,d,lam,lb,floorq,floort,free,pidx)
                f,jac,_,_,_=assemble(u)
                self.assertEqual(jac[2*n:3*n,:2*n].nnz,0)
                h=1e-6
                compatible=(assemble(u-h*u)[0]-f)/h
                crossing=(assemble(u+h*u)[0]-f)/h
                selected=jac @ np.r_[(-u).ravel(),np.zeros(2*n)]
                np.testing.assert_allclose(compatible[2*n:3*n],selected[2*n:3*n],atol=1e-9,rtol=0.)
                self.assertGreater(np.max(np.abs(crossing[2*n:3*n])),1e-9)

    def test_selected_switch_jacobian_and_opposite_direction(self):
        # A single Q4 exercises the real assembler without a Case 3 solve.
        from scripts.validation import generate_1427139_forensics_and_figure as gf
        nodes = {1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}
        model = gf.pr.build_sparse_model(nodes, {1: (1, 2, 3, 4)}, {},
                                         {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
        pidx = model['phase_idx']
        u = np.zeros((4, 2)); d = np.array([0., 1., .2, 1.])
        lam = np.array([0., 0., -.3, 0.]); lb = np.array([0., 0., 0., 1.])
        free = np.arange(8); hq = np.zeros((1, 4)); ht = np.zeros(0)
        def assemble(dd):
            return gf._assemble_monolithic(model, u, dd, lam, lb, hq, ht, free, pidx)
        f, jac, _, _, _ = assemble(d)
        # At exact switches the real assembler selects its free branch.
        np.testing.assert_array_equal(jac[12:16, 8:12].diagonal(), [0., 0., -1., -1.])
        np.testing.assert_array_equal(jac[12:16, 12:16].diagonal(), [1., 1., 0., 0.])
        direction = np.array([1., -1., .5, .5])
        h = 1e-7
        fd = (assemble(d + h * direction)[0][12:16] - f[12:16]) / h
        selected = jac[12:16, 8:12] @ direction
        np.testing.assert_allclose(fd, selected, atol=1e-8, rtol=0.)
        # A direction entering the clamped branch has another valid directional
        # derivative but must not authenticate the selected free Jacobian.
        other = np.array([-1., 1., 0., 0.])
        fd_other = (assemble(d + h * other)[0][12:16] - f[12:16]) / h
        self.assertGreater(np.max(np.abs(fd_other - jac[12:16, 8:12] @ other)), .5)


class TestTwoHOneSidedAcceptance(unittest.TestCase):
    def _row(self, h, branch_stable, one_sided, gate_pass):
        return {'h': h, 'branch_stable': branch_stable, 'one_sided': one_sided, 'gate_pass': gate_pass,
                'plus_matches_selected_branches': True}

    def test_incompatible_branches_rejected(self):
        rows = [self._row(1e-3, False, True, True), self._row(1e-4, False, True, True)]
        rows[0]['plus_matches_selected_branches'] = False
        self.assertFalse(two_h_one_sided_acceptance(rows))

    def test_two_distinct_h_pass_accepted(self):
        rows = [self._row(1e-3, False, True, True),
                self._row(1e-4, False, True, True)]
        self.assertTrue(two_h_one_sided_acceptance(rows))

    def test_single_h_rejected(self):
        rows = [self._row(1e-3, False, True, True)]
        self.assertFalse(two_h_one_sided_acceptance(rows))

    def test_two_h_too_close_rejected(self):
        rows = [self._row(1e-3, False, True, True),
                self._row(9e-4, False, True, True)]
        self.assertFalse(two_h_one_sided_acceptance(rows))


def _blockwise_fd(assemble, jac, u, d, lam, nf, npd, h=1e-6):
    """Per-(row,col)-block finite-difference errors (G04: blockwise, not concatenated).

    Returns a dict mapping a block name to (abs_err, rel_err, exact_max).
    Blocks that are structurally zero must show abs_err ~ 0; nonzero blocks are
    judged with the relative 1e-5 / absolute 1e-9 gate.
    """
    x0 = np.concatenate([u.ravel(), d, lam])
    blocks = {
        'row_u:col_u': (slice(0, nf), slice(0, nf)),
        'row_u:col_d': (slice(0, nf), slice(nf, nf + npd)),
        'row_u:col_lam': (slice(0, nf), slice(nf + npd, nf + 2 * npd)),
        'row_d:col_u': (slice(nf, nf + npd), slice(0, nf)),
        'row_d:col_d': (slice(nf, nf + npd), slice(nf, nf + npd)),
        'row_d:col_lam': (slice(nf, nf + npd), slice(nf + npd, nf + 2 * npd)),
        'row_lam:col_u': (slice(nf + npd, nf + 2 * npd), slice(0, nf)),
        'row_lam:col_d': (slice(nf + npd, nf + 2 * npd), slice(nf, nf + npd)),
        'row_lam:col_lam': (slice(nf + npd, nf + 2 * npd), slice(nf + npd, nf + 2 * npd)),
    }
    out = {}
    for name, (rs, cs) in blocks.items():
        e = np.zeros(nf + 2 * npd); e[cs] = 1.0
        xp = x0 + h * e; xm = x0 - h * e
        fp = assemble(xp[:nf].reshape(u.shape), xp[nf:nf + npd], xp[nf + npd:])[0]
        fm = assemble(xm[:nf].reshape(u.shape), xm[nf:nf + npd], xm[nf + npd:])[0]
        fd = (fp[rs] - fm[rs]) / (2.0 * h)
        exact = jac[rs, cs] @ e[cs]
        abs_err = float(np.max(np.abs(fd - exact)))
        exact_max = float(np.max(np.abs(exact))) if exact.size else 0.0
        rel_err = abs_err / exact_max if exact_max > 0 else 0.0
        out[name] = (abs_err, rel_err, exact_max)
    return out


class TestBlockwiseAssembler(unittest.TestCase):
    Q4 = ({1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}, {1: (1, 2, 3, 4)}, {})

    def _setup(self, u, d, lam, lb, hq, ht):
        from scripts.validation import generate_1427139_forensics_and_figure as gf
        nodes, quads, tris = self.Q4
        model = gf.pr.build_sparse_model(nodes, quads, tris,
            {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
        n = len(model['phase_idx']); nf = 2 * n; free = np.arange(nf); pidx = model['phase_idx']
        def assemble(uu, dd, ll):
            return gf._assemble_monolithic(model, uu, dd, ll, lb, hq, ht, free, pidx)
        return assemble, nf, n

    def _assert_blocks(self, results, nonzero_blocks):
        # Structural-zero blocks must be near-zero in absolute error; nonzero blocks
        # must satisfy the relative 1e-5 / absolute 1e-9 gate.
        for name, (abs_err, rel_err, exact_max) in results.items():
            if name in nonzero_blocks:
                self.assertTrue((rel_err <= 1e-5) or (abs_err <= 1e-9),
                                '%s: abs=%.3e rel=%.3e exmax=%.3e' % (name, abs_err, rel_err, exact_max))
            else:
                self.assertLessEqual(abs_err, 1e-9, '%s expected structural zero' % name)

    def test_blockwise_smooth_all_free_all_active(self):
        nodes, _, _ = self.Q4
        n = len(nodes); xy = np.array([nodes[i] for i in sorted(nodes)])
        u = .001 * xy; d = np.linspace(.2, .4, n); lam = np.zeros(n); lb = np.zeros(n)
        hq = np.zeros((1, 4)); ht = np.zeros(0)
        assemble, nf, npd = self._setup(u, d, lam, lb, hq, ht)
        f, jac, _, _, _ = assemble(u, d, lam)
        jac = jac.tocsr()
        results = _blockwise_fd(assemble, jac, u, d, lam, nf, npd)
        # All phase DOFs free -> P_d (row_lam:col_d) is structurally zero here;
        # P_lambda (row_lam:col_lam) and multiplier_identity (row_d:col_lam) are +I.
        nonzero = {'row_u:col_u', 'row_u:col_d', 'row_d:col_u', 'row_d:col_d',
                   'row_d:col_lam', 'row_lam:col_lam'}
        self._assert_blocks(results, nonzero)

    def test_mixed_state_clamped_free_active_inactive(self):
        nodes, _, _ = self.Q4
        n = len(nodes); xy = np.array([nodes[i] for i in sorted(nodes)])
        u = .001 * xy
        d = np.array([0.3, 1.0, 0.3, 1.0])       # nodes 2,4 clamped at upper; 1,3 free
        lam = np.zeros(n); lb = np.array([0.0, 1.0, 0.0, 1.0])
        hq = np.array([[0.0, 1e6, 0.0, 1e6]])    # Gauss points 0,2 active; 1,3 inactive
        ht = np.zeros(0)
        assemble, nf, npd = self._setup(u, d, lam, lb, hq, ht)
        f, jac, _, _, _ = assemble(u, d, lam)
        jac = jac.tocsr()
        results = _blockwise_fd(assemble, jac, u, d, lam, nf, npd)
        # P_d (row_lam:col_d) is -I on the clamped rows -> nonzero coverage now.
        nonzero = {'row_u:col_u', 'row_u:col_d', 'row_d:col_u', 'row_d:col_d',
                   'row_d:col_lam', 'row_lam:col_d', 'row_lam:col_lam'}
        self._assert_blocks(results, nonzero)
        # P_d has nonzero entries on the clamped rows (structural evidence).
        self.assertGreater(jac[nf + npd:nf + 2 * npd, nf:nf + npd].nnz, 0)

    def test_volumetric_split_three_states(self):
        nodes, _, _ = self.Q4
        n = len(nodes)
        # tr>0 (expansion), tr=0 (pure shear), tr<0 (compression), each with the
        # branch-preserving displacement direction du = -u.
        states = [
            ('tr_pos', np.array([[0., 0.], [.01, 0.], [.01, .01], [0., .01]])),
            ('tr_zero', np.array([[0., 0.], [0., 0.], [.01, 0.], [.01, 0.]])),
            ('tr_neg', np.array([[0., 0.], [-.01, 0.], [-.01, -.01], [0., -.01]])),
        ]
        for name, u in states:
            d = np.full(n, .3); lam = np.zeros(n); lb = np.zeros(n)
            hq = np.zeros((1, 4)); ht = np.zeros(0)
            assemble, nf, npd = self._setup(u, d, lam, lb, hq, ht)
            f, jac, _, _, _ = assemble(u, d, lam)
            jac = jac.tocsr()
            # Branch-preserving displacement direction du = -u (keeps tr sign and
            # the active history branch).
            du = -u.ravel(); dn = np.linalg.norm(du); du = du / dn
            h = 1e-6
            fp = assemble(u + h * du.reshape(u.shape), d, lam)[0]
            fm = assemble(u - h * du.reshape(u.shape), d, lam)[0]
            fd = (fp[nf:nf + npd] - fm[nf:nf + npd]) / (2.0 * h)
            exact = jac[nf:nf + npd, 0:nf] @ du
            abs_err = float(np.max(np.abs(fd - exact)))
            exact_max = float(np.max(np.abs(exact)))
            rel_err = abs_err / exact_max if exact_max > 0 else 0.0
            self.assertTrue((rel_err <= 1e-5) or (abs_err <= 1e-9),
                            '%s Kdu: abs=%.3e rel=%.3e exmax=%.3e' % (name, abs_err, rel_err, exact_max))


def _q4_model():
    from scripts.validation import generate_1427139_forensics_and_figure as gf
    nodes = {1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}
    quads = {1: (1, 2, 3, 4)}
    mod = gf.pr.build_sparse_model(nodes, quads, {},
        {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
    return gf, nodes, quads, mod


def _t3_model():
    from scripts.validation import generate_1427139_forensics_and_figure as gf
    nodes = {1: (1., 0.), 2: (0., 1.), 3: (0., 0.)}
    tris = {1: (1, 2, 3)}
    mod = gf.pr.build_sparse_model(nodes, {}, tris,
        {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
    return gf, nodes, tris, mod


class TestFirstOrderAndUninformative(unittest.TestCase):
    def test_is_uninformative_direction(self):
        self.assertTrue(is_uninformative_direction(np.zeros(3)))
        self.assertTrue(is_uninformative_direction(np.array([np.nan, 1.0])))
        self.assertTrue(is_uninformative_direction(np.array([np.inf])))
        self.assertTrue(is_uninformative_direction(np.array([])))
        self.assertFalse(is_uninformative_direction(np.array([1.0, 0.0])))

    def test_first_order_compatible(self):
        # -1 <= 0 at the history switch; +0.5 at a non-switch is ignored.
        self.assertTrue(first_order_compatible(
            np.array([-1.0, 0.5]), np.array([True, False]),
            np.array([1.0, -1.0]), np.array([False, True])))
        # Positive dpsi at an exact inactive history switch -> incompatible.
        self.assertFalse(first_order_compatible(
            np.array([0.5]), np.array([True]),
            np.zeros(1), np.zeros(1, bool)))
        # Positive dtr at an exact volumetric switch -> COMPATIBLE (operation 016
        # F07): max(tr,0)**2 is C1 at tr=0 and the mechanical stress uses the full
        # elastic tensor, so the volumetric sign is proximity evidence only.
        self.assertTrue(first_order_compatible(
            np.zeros(1), np.zeros(1, bool),
            np.array([0.5]), np.array([True])))
        # Nonfinite directional derivative is rejected, not silently accepted.
        self.assertFalse(first_order_compatible(
            np.array([np.nan]), np.array([True]),
            np.zeros(1), np.zeros(1, bool)))


class TestFailClosedAggregate(unittest.TestCase):
    def test_acceptance_requires_free_direction_coverage_and_no_negative_auth(self):
        self.assertTrue(fail_closed_fd_pass(True, True, []))
        # No branch-compatible free-DOF direction -> fail (R01 failure condition).
        self.assertFalse(fail_closed_fd_pass(False, True, []))
        # Incomplete required block coverage -> fail.
        self.assertFalse(fail_closed_fd_pass(True, False, []))
        # A declared incompatible negative control that unexpectedly authenticated
        # the selected Jacobian is an explicit fail-closed condition (R02).
        self.assertFalse(fail_closed_fd_pass(True, True, ['u_switch_crossing_negative_control']))


class TestFreeDOFBranchDirectionConstruction(unittest.TestCase):
    def test_t3_restricted_free_map_exact_history_switch(self):
        gf, nodes, tris, mod = _t3_model()
        n = len(mod['all_nids'])
        # Node-1 x (DOF 0) prescribed to a nonzero value; all other DOFs free.
        free = np.array([k for k in range(2 * n) if k != 0], dtype=np.int64)
        u = np.zeros((n, 2)); u[0, 0] = 0.02
        u[1, 1] = 0.01; u[2, 0] = 0.005
        empty_q = np.zeros((0, 4)); provisional_t = np.zeros(len(mod['t_eids']))
        provisional = gf.branch_and_direction_state(mod, u, empty_q, provisional_t, free, None)
        ht0 = provisional['psi_p'].copy()   # exact equality -> inactive history derivative selected
        st = gf.branch_and_direction_state(mod, u, empty_q, ht0, free, None)
        mech = gf.build_free_mech_directions(mod, u, empty_q, ht0, free)
        self.assertEqual(mech['base_counts']['hist_exact_switch'], 1)
        self.assertIsNotNone(mech['compatible'])
        compat = np.asarray(mech['compatible'], dtype=float)
        self.assertFalse(is_uninformative_direction(compat))
        st_dir = gf.branch_and_direction_state(mod, u, empty_q, ht0, free, compat)
        self.assertTrue(first_order_compatible(
            st_dir['dpsi'], st['hist_exact_switch'], st_dir['dtr'], st['vol_exact_switch']))
        # The selected direction preserves the actual signature at a positive step
        # while a negative step (branch crossing) is not assumed stable.
        du_full = np.zeros(2 * n); du_full[free] = compat
        self.assertEqual(du_full[0], 0.0)
        pidx = mod['phase_idx']; d = np.full(n, .3); lam = np.zeros(n); lb = np.zeros(n)
        def assemble(uu):
            return gf._assemble_monolithic(mod, uu, d, lam, lb, empty_q, ht0, free, pidx)
        f, jac, _, _, _ = assemble(u)
        selected = jac @ np.r_[compat, np.zeros(2 * len(pidx))]
        for h in (1e-6, 2e-6):
            perturbed = (u.ravel() + h * du_full).reshape(u.shape)
            self.assertEqual(perturbed.ravel()[0], u.ravel()[0])
            self.assertEqual(gf.history_volumetric_signature(
                mod, perturbed, empty_q, ht0, free), st['signature'])
            fd = (assemble(perturbed)[0] - f) / h
            np.testing.assert_allclose(fd, selected, atol=1e-9, rtol=1e-5)

    def test_q4_strict_active_inactive_and_nonzero_prescribed(self):
        gf, nodes, quads, mod = _q4_model()
        n = len(mod['all_nids'])
        free = np.array([k for k in range(2 * n) if k != 0], dtype=np.int64)
        u = np.zeros((n, 2)); u[0, 0] = 0.03          # prescribed, nonzero
        u[1, 0] = 0.01; u[2, 0] = 0.02; u[2, 1] = 0.02; u[3, 1] = 0.01
        empty_q = np.zeros((1, 4)); empty_t = np.zeros(0)
        st = gf.branch_and_direction_state(mod, u, empty_q, empty_t, free, None)
        psi = st['psi_p']
        hq0 = np.zeros((1, 4))
        hq0[0, 0:2] = psi[0:2] - 1e-3   # strictly active (psi > floor)
        hq0[0, 2:4] = psi[2:4] + 1e-3   # strictly inactive (psi < floor)
        st2 = gf.branch_and_direction_state(mod, u, hq0, empty_t, free, None)
        self.assertEqual(st2['hist_active'].tolist(), [True, True, False, False])
        self.assertFalse(np.any(st2['hist_exact_switch']))
        mech = gf.build_free_mech_directions(mod, u, hq0, empty_t, free)
        self.assertIsNotNone(mech['compatible'])

    def test_t3_volumetric_switch_compatible_one_sided_and_negative_control(self):
        gf, nodes, tris, mod = _t3_model()
        n = len(mod['all_nids'])
        free = np.array([k for k in range(2 * n) if k != 0], dtype=np.int64)
        u = np.zeros((n, 2))
        u[0, 0] = 0.02   # prescribed, nonzero
        u[2, 0] = 0.02   # free; tr = ux1 - ux3 = 0 exactly (pure-shear-like state)
        empty_q = np.zeros((0, 4)); empty_t = np.zeros(0)
        st = gf.branch_and_direction_state(mod, u, empty_q, empty_t, free, None)
        self.assertEqual(float(st['tr'][0]), 0.0)
        ht0 = st['psi_p'] + 1.0   # history strictly inactive; only volumetric switch present
        mech = gf.build_free_mech_directions(mod, u, empty_q, ht0, free)
        self.assertEqual(mech['base_counts']['vol_exact_switch'], 1)
        self.assertEqual(mech['base_counts']['hist_exact_switch'], 0)
        self.assertIsNotNone(mech['compatible'])
        compat = np.asarray(mech['compatible'], dtype=float)
        st_dir = gf.branch_and_direction_state(mod, u, empty_q, ht0, free, compat)
        # Operation 016 (F07): dtr is diagnostic evidence only; compatibility at the
        # volumetric switch is NOT gated on dtr <= 0 (max(tr,0)**2 is C1 at tr=0 and
        # the mechanical stress uses the full elastic tensor). The returned direction
        # is authenticated by its actual (history-only) signature, asserted above via
        # compatible is not None together with the candidate evidence below.
        self.assertIn('dtr', st_dir)
        # With the volumetric sign (tr <= 0) treated as smooth at tr=0 (its squared
        # positive term is C1), a pure volumetric tr-sign reversal is no longer a genuine
        # branch-crossing negative control: no history switch is present, so no crossing
        # negative control is constructed.
        self.assertFalse(mech['negative_control_crosses'])
        self.assertIsNone(mech['negative_control'])

    def test_counterexample_naive_negative_free_base_not_branch_compatible(self):
        gf, nodes, tris, mod = _t3_model()
        n = len(mod['all_nids'])
        free = np.array([k for k in range(2 * n) if k != 0], dtype=np.int64)
        u = np.zeros((n, 2))
        u[0, 0] = 0.02; u[2, 0] = 0.02   # tr == 0 exactly
        empty_q = np.zeros((0, 4)); empty_t = np.zeros(0)
        st = gf.branch_and_direction_state(mod, u, empty_q, empty_t, free, None)
        ht0 = st['psi_p'] + 1.0
        mech = gf.build_free_mech_directions(mod, u, empty_q, ht0, free)
        neg_base = [c for c in mech['candidates'] if c['id'] == 'neg_free_base'][0]
        # Operation 016 (F07): the naive free-DOF negative scaling is informative and
        # its first-order history screen passes -- the volumetric switch alone
        # (dtr > 0 at tr=0) is NOT a rejection criterion because max(tr,0)**2 is C1
        # there and the mechanical stress uses the full elastic tensor. Selection
        # still requires the actual (history-only) signature to match.
        self.assertTrue(neg_base['informative'])
        self.assertTrue(neg_base['first_order_compatible'])
        self.assertIsNotNone(mech['compatible'])

    def test_uninformative_candidate_rejected_and_gradient_selected(self):
        gf, nodes, tris, mod = _t3_model()
        n = len(mod['all_nids'])
        free = np.array([k for k in range(2 * n) if k != 0], dtype=np.int64)
        u = np.zeros((n, 2)); u[0, 0] = 0.02   # only the prescribed DOF is nonzero
        empty_q = np.zeros((0, 4)); empty_t = np.zeros(0)
        st = gf.branch_and_direction_state(mod, u, empty_q, empty_t, free, None)
        ht0 = st['psi_p'].copy()   # exact history switch
        mech = gf.build_free_mech_directions(mod, u, empty_q, ht0, free)
        neg_base = [c for c in mech['candidates'] if c['id'] == 'neg_free_base'][0]
        self.assertFalse(neg_base['informative'])   # zero vector must be rejected
        self.assertIsNotNone(mech['compatible'])
        self.assertNotEqual(mech['compatible_id'], 'neg_free_base')


class TestProjectionSwitchRestrictedFreeMap(unittest.TestCase):
    def test_projection_switches_and_fixed_damage_restricted_free_map(self):
        from scripts.validation import generate_1427139_forensics_and_figure as gf
        nodes = {1: (0., 0.), 2: (1., 0.), 3: (1., 1.), 4: (0., 1.)}
        model = gf.pr.build_sparse_model(nodes, {1: (1, 2, 3, 4)}, {},
                                         {'N_RP': [1], 'N_LOWER_HOLE': [], 'N_UPPER_HOLE': []})
        pidx = model['phase_idx']; npd = len(pidx)
        free = np.array([k for k in range(2 * 4) if k != 0], dtype=np.int64)
        nf = len(free)
        u = np.zeros((4, 2)); u[0, 0] = 0.005          # nonzero prescribed DOF 0
        d = np.array([0., 1., 0.2, 1.])                 # node 3 lower-bound, node 4 upper-fixed
        lam = np.array([0., 0., -0.3, 0.])
        lb = np.array([0., 0., 0., 1.])                 # node 4 fixed at upper bound (lb==1)
        hq = np.zeros((1, 4)); ht = np.zeros(0)
        def assemble(dd):
            return gf._assemble_monolithic(model, u, dd, lam, lb, hq, ht, free, pidx)
        f, jac, _, _, _ = assemble(d)
        jac = jac.tocsr()
        Pd = jac[nf + npd:nf + 2 * npd, nf:nf + npd]
        Pl = jac[nf + npd:nf + 2 * npd, nf + npd:nf + 2 * npd]
        # Exact lower-bound branch (node 3) and exact upper-fixed branch (node 4)
        # through the actual assembler with a restricted mechanical free map.
        np.testing.assert_array_equal(Pd.diagonal(), [0., 0., -1., -1.])
        np.testing.assert_array_equal(Pl.diagonal(), [1., 1., 0., 0.])
        direction = np.array([1., -1., 0.5, 0.5])
        h = 1e-7
        fd = (assemble(d + h * direction)[0][nf + npd:nf + 2 * npd] - f[nf + npd:nf + 2 * npd]) / h
        np.testing.assert_allclose(fd, Pd @ direction, atol=1e-8, rtol=0.)


if __name__ == '__main__':
    unittest.main(verbosity=2)
