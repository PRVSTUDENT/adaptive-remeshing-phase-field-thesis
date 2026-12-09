"""Offline controller contract tests. Doubles do not represent solver results."""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from adaptive_controller import AdaptiveWorkflowError, run_adaptive_cycles

class FakeAdapter:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail
    def _call(self, name):
        self.calls.append(name)
        return {'token': name}
    def validate_config(self, config): self._call('validate')
    def solve_initial(self, config): return self._call('initial')
    def extract_state(self, donor): return self._call('extract')
    def evaluate_indicator(self, state, config): return self._call('indicator')
    def termination_reached(self, state, marking, config): self._call('termination'); return False
    def remesh(self, state, marking, config): return self._call('remesh')
    def transfer_state(self, state, receiver, config):
        self._call('transfer')
        return {'gates': {k: self.fail != k for k in ('mesh_changed', 'coverage', 'irreversibility', 'mesh_quality')}}
    def build_receiver_deck(self, state, receiver, transfer, config): return self._call('deck')
    def solve_hold(self, deck, state, config): return self._call('hold')
    def audit_hold(self, state, receiver, transfer, hold, config):
        self._call('audit_hold')
        return {'gates': {k: self.fail != k for k in ('solver', 'load_match', 'reaction_force_continuity', 'irreversibility', 'equilibrium')}}
    def solve_advance(self, hold, config): return self._call('advance')
    def audit_advance(self, state, receiver, advanced, config):
        self._call('audit_advance')
        return {'gates': {k: self.fail != k for k in ('solver', 'irreversibility', 'equilibrium', 'history_coverage')}}

class ControllerContractTests(unittest.TestCase):
    def test_two_cycles_sequence_for_all_benchmarks(self):
        for case in ('Case_1', 'Case_2', 'Case_3', 'Case_4'):
            with self.subTest(case=case):
                adapter = FakeAdapter()
                result = run_adaptive_cycles(adapter, {'benchmark':case, 'max_cycles':2})
                self.assertEqual(result['status'], 'MAX_CYCLES_REACHED')
                self.assertEqual(len(result['cycles']), 2)
                self.assertEqual(adapter.calls, ['validate','initial'] + ['extract','indicator','termination','remesh','transfer','deck','hold','audit_hold','advance','audit_advance'] * 2)
    def test_hold_failure_prevents_advance(self):
        adapter = FakeAdapter('reaction_force_continuity')
        with self.assertRaises(AdaptiveWorkflowError): run_adaptive_cycles(adapter, {'max_cycles':1})
        self.assertNotIn('advance', adapter.calls)
    def test_missing_transfer_coverage_prevents_deck(self):
        adapter = FakeAdapter('coverage')
        with self.assertRaises(AdaptiveWorkflowError): run_adaptive_cycles(adapter, {'max_cycles':1})
        self.assertNotIn('deck', adapter.calls)
    def test_invalid_budget_prevents_solver(self):
        adapter = FakeAdapter()
        for value in (0, -1, True, 1.5, None):
            with self.assertRaises(AdaptiveWorkflowError): run_adaptive_cycles(adapter, {'max_cycles':value})
        self.assertEqual(adapter.calls, [])

if __name__ == '__main__': unittest.main()
