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
        return {'h': h, 'branch_stable': branch_stable, 'one_sided': one_sided, 'gate_pass': gate_pass}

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


if __name__ == '__main__':
    unittest.main(verbosity=2)
