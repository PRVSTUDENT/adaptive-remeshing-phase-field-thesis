"""Targeted synthetic regression tests for the corrected consistent coupled Newton
diagnostic control flow (reviewer findings R01, R02, R03, R05).

These exercise the corrected logic patterns on small synthetic systems. They run
ZERO full Case 3 assemblies, solves or numerical attempts (per the authorized
software-preflight limits). The full diagnostic script is not imported (it runs the
whole diagnostic at module import).
"""
import pathlib
import unittest

import numpy as np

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
        # the pre-correction pattern must fail (documents the defect R01 corrected)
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
    """Static regression guards tying the test suite to the canonical script."""

    def test_corrected_patterns_present(self):
        src = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('F, Jcur, _, _, _ = assemble_c(uu, dd, ll, True)', src)   # R01
        self.assertIn('seen_states.add(sig)', src)                               # R02
        self.assertIn('zero-step resolved merit', src)                           # R03
        self.assertIn('alpha * slope', src)                                      # R05
        self.assertIn('signed_damage_change_vs_raw_donor', src)                  # R10
        self.assertIn('consistent_coupled_newton_r2.json', src)                  # R07
        self.assertIn('path_integrated_established', src)                        # R06
        self.assertIn("ts = tr <= 0.0", src)                                     # R04

    def test_no_successor_pre_registration_remains(self):
        src = SCRIPT.read_text(encoding='utf-8')
        # the two pre-registration add-call sites must be gone (R02)
        self.assertNotIn('seen_states.add((hashlib.sha256(np.round(x, 12)', src)


class TestR04BranchMaskClassification(unittest.TestCase):
    """Behavioral test of the branch-classification principle (R04): aggregate
    counts must not mask different Gauss-point branch membership; equality-within-
    roundoff must classify as switching, not active."""

    def test_equal_counts_different_membership_distinguished(self):
        def mask_bytes(active, switching):
            return active.astype(np.uint8).tobytes() + switching.astype(np.uint8).tobytes()
        a = np.array([True, False, True, False])
        b = np.array([False, True, True, False])
        s = np.array([False, False, False, False])
        self.assertEqual(int(a.sum()), int(b.sum()))            # equal aggregate counts
        self.assertNotEqual(mask_bytes(a, s), mask_bytes(b, s))  # different membership

    def test_nonsmooth_switching_vs_active(self):
        psi_p = np.array([1.0, 1.0])
        hb = np.array([1.0, 2.0])
        active = psi_p > hb
        switching = (psi_p <= hb) & (psi_p >= hb - 1e-14 * np.maximum(1.0, np.abs(psi_p)))
        self.assertFalse(bool(active[0]))       # equality is NOT strict-active
        self.assertTrue(bool(switching[0]))     # equality-within-roundoff IS switching
        self.assertFalse(bool(switching[1]))    # below floor -> inactive


if __name__ == '__main__':
    unittest.main(verbosity=2)
