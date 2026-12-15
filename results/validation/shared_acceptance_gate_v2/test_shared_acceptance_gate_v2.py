"""Regression tests for the isolated shared acceptance gate V2."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import acceptance_gate_fixtures_v2 as fx  # noqa: E402
import shared_acceptance_gate_v2 as gate  # noqa: E402


class TestSharedAcceptanceGateV2(unittest.TestCase):
    def test_fixture_matrix(self):
        fixtures = fx.build_fixtures()
        self.assertEqual(set(fixtures), set(fx.FIXTURE_EXPECTATIONS))
        for name, record in fixtures.items():
            exp_verdict, exp_cats = fx.FIXTURE_EXPECTATIONS[name]
            with self.subTest(fixture=name):
                res = gate.evaluate_shared_acceptance_gate_v2(copy.deepcopy(record))
                self.assertEqual(res["verdict"], exp_verdict, res["issues"])
                self.assertEqual(res["passed"], exp_verdict == "PASS")
                if exp_cats:
                    cats = {i["category"] for i in res["issues"]}
                    for cat in exp_cats:
                        self.assertIn(cat, cats)
                else:
                    self.assertEqual(res["issues"], [])

    def test_missing_evidence_never_passes(self):
        # remove each required section and each key evidence field
        for section in gate.REQUIRED_SECTIONS:
            rec = fx.baseline_record()
            del rec[section]
            res = gate.evaluate_shared_acceptance_gate_v2(rec)
            self.assertEqual(res["verdict"], "REJECT",
                             "missing %s must reject" % section)
        # global max alone must never satisfy irreversibility
        rec = fx.baseline_record()
        rec["damage_field"]["pointwise"] = None
        res = gate.evaluate_shared_acceptance_gate_v2(rec)
        self.assertEqual(res["verdict"], "REJECT")
        # non-finite damage pair value
        rec = fx.baseline_record()
        rec["damage_field"]["pointwise"]["min_delta_d"] = float("inf")
        self.assertEqual(
            gate.evaluate_shared_acceptance_gate_v2(rec)["verdict"], "REJECT")

    def test_registered_tolerance_is_1e7(self):
        self.assertEqual(gate.DAMAGE_TOLERANCE, 1.0e-7)
        self.assertEqual(gate.GATE_SPEC_ID,
                         "METHOD_C_SHARED_ACCEPTANCE_GATE_V2")
        rec = fx.baseline_record()
        rec["damage_field"]["pointwise"]["min_delta_d"] = -1.0000001e-7
        self.assertEqual(
            gate.evaluate_shared_acceptance_gate_v2(rec)["verdict"], "REJECT")
        rec = fx.baseline_record()
        rec["damage_field"]["pointwise"]["min_delta_d"] = -1.0e-7
        self.assertEqual(
            gate.evaluate_shared_acceptance_gate_v2(rec)["verdict"], "PASS")

    def test_global_max_cannot_rescue_local_healing(self):
        rec = fx.baseline_record()
        rec["damage_field"]["global_max"] = {"donor": 0.5, "terminal": 1.0}
        rec["damage_field"]["pointwise"]["min_delta_d"] = -1.5e-7
        res = gate.evaluate_shared_acceptance_gate_v2(rec)
        self.assertEqual(res["verdict"], "REJECT")
        self.assertTrue(res["global_max_is_diagnostic_only"])
        self.assertIn("LOCAL_HEALING_DETECTED",
                      {i["category"] for i in res["issues"]})


if __name__ == "__main__":
    unittest.main()
