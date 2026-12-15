"""Offline qualification v2 of the Agent-5 campaign engine (SYNTHETIC mocks; not physical evidence).

Each test maps to a review finding A5-02..A5-10 and asserts BEHAVIOUR, not file existence.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import campaign_engine as ce  # noqa: E402

ENV = {
    "campaign_id": "C3-A5-SYNTH-V2", "authorization_sha256": "A" * 64,
    "max_cycles": 3, "max_datachecks": 3, "max_forward_solves": 3, "max_total_pbs": 6,
    "per_job_cpus": 1, "per_job_memory_gb": 16, "per_job_walltime_hours": 8,
    "overall_campaign_walltime_hours": 96, "hold_force_rel_pct_max": 5.0, "severance_rf_ratio": 0.05,
    "residual_mech_kN": 1e-7, "residual_stationarity_kNmm": 1e-6, "residual_projection_kNmm": 1e-6,
    "mpc_kinematic_error_mm": 1e-12, "damage_feasibility_tol": 1e-7, "no_healing_max": -1e-7,
}


def good(cyc):
    return {"predecessor_authenticated": True, "transfer_ok": True, "hold_force_diff_pct": 1.0,
            "energy_ok": True, "mesh_valid": True, "no_healing_ok": True, "min_delta_d": 0.0,
            "mech_residual_kN": 1e-10, "stationarity_residual_kNmm": 1e-11, "projection_residual_kNmm": 1e-11,
            "mpc_kinematic_error_mm": 0.0, "feasibility": 0.0, "phase": "HOLD",
            "terminal_inp": "inp_%d" % cyc, "terminal_npz": "npz_%d" % cyc,
            "terminal_inp_sha256": "%064d" % cyc, "terminal_npz_sha256": "%064d" % (cyc + 1),
            "severance_rf_ratio": 0.9, "connectivity_broken": False}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v2_")

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)


class TestEnvelope(Base):
    def test_flat_required_and_serial(self):
        bad = dict(ENV)
        del bad["authorization_sha256"]
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)
        bad = dict(ENV)
        bad["per_job_cpus"] = 8
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)
        bad = dict(ENV)
        bad["max_total_pbs"] = 1  # < dc+sol
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)

    def test_hash_bound_immutable(self):
        e = ce.CampaignEnvelope(ENV)
        self.assertEqual(len(e.sha256()), 64)
        with self.assertRaises(TypeError):
            e["max_cycles"] = 99
        self.assertEqual(e.sha256(), ce.CampaignEnvelope(ENV).sha256())


class TestBudget(Base):  # A5-02
    def _backend(self):
        class B(ce.ExecutionBackend):
            def __init__(self):
                self.calls = []

            def submit(self, m, k, kind):
                self.calls.append((m, k, kind))
                return {"pbs_job_id": "J%d" % len(self.calls)}
        return B()

    def test_exact_budget_exhaustion(self):
        o = ce.Case3CampaignOrchestrator(ENV, self._backend(), self.td)
        for i in range(6):
            kind = "DATACHECK" if i % 2 == 0 else "SOLVE"
            o.submit_once("K%d" % i, kind, "m%d.json" % i)
        with self.assertRaises(ValueError):
            o.submit_once("K7", "DATACHECK", "m7.json")
        self.assertEqual(len(o.backend.calls), 6)

    def test_per_kind_caps(self):
        e = dict(ENV); e["max_datachecks"] = 1; e["max_forward_solves"] = 3; e["max_total_pbs"] = 6
        o = ce.Case3CampaignOrchestrator(e, self._backend(), self.td)
        o.submit_once("D1", "DATACHECK", "m")
        with self.assertRaises(ValueError):
            o.submit_once("D2", "DATACHECK", "m")
        o.submit_once("S1", "SOLVE", "m")
        self.assertEqual(len(o.backend.calls), 2)


class TestFailClosedGates(Base):  # A5-04
    def test_missing_and_nonfinite_rejected(self):
        env = ce.CampaignEnvelope(ENV)
        for mutate, cat in [
            (lambda r: r.pop("hold_force_diff_pct"), "FORCE_CONTINUITY_FAIL"),
            (lambda r: r.__setitem__("mech_residual_kN", float("nan")), "SOLVER_DIVERGENCE"),
            (lambda r: r.__setitem__("energy_ok", None), "ENERGY_CONTINUITY_FAIL"),
            (lambda r: r.__setitem__("no_healing_ok", False), "NO_HEALING_VIOLATION"),
            (lambda r: r.__setitem__("mesh_valid", None), "INVALID_RECEIVER_MESH"),
            (lambda r: r.pop("terminal_inp"), "MISSING_EXECUTION_EVIDENCE"),
        ]:
            rec = good(0); mutate(rec)
            issues = ce.evaluate_gates(rec, env)
            self.assertTrue(any(i["category"] == cat for i in issues), cat)

    def test_valid_record_passes(self):
        self.assertEqual(ce.evaluate_gates(good(0), ce.CampaignEnvelope(ENV)), [])


class TestCheckpointAndSeverance(Base):  # A5-05, A5-08
    def test_rejected_cycle_is_not_accepted(self):
        def bad(cyc, donor):
            r = good(cyc); r["hold_force_diff_pct"] = 12.0; return r
        o = ce.Case3CampaignOrchestrator(ENV, None, self.td, cycle_fn=bad)
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertIsNone(o.ckpt.accepted())
        self.assertTrue(os.path.isfile(os.path.join(self.td, "CYCLE_00_REJECTED.json")))

    def test_severance_requires_force_and_connectivity(self):
        env = ce.CampaignEnvelope(ENV)
        r = good(0); r["severance_rf_ratio"] = 0.01; r["connectivity_broken"] = False
        ok, ev = ce.severance_verified(r, env)
        self.assertFalse(ok)
        r["connectivity_broken"] = True
        ok, ev = ce.severance_verified(r, env)
        self.assertTrue(ok)

    def test_accepted_donor_promoted(self):
        o = ce.Case3CampaignOrchestrator(ENV, None, self.td, cycle_fn=lambda c, d: good(c))
        st, _ = o.run("init_inp")
        self.assertEqual(st["accepted_cycles"], 3)
        self.assertEqual(o.ckpt.accepted()["cycle"], 2)


class TestOnceOnly(Base):  # A5-07
    def test_duplicates_rejected(self):
        led = ce.CampaignLedger(os.path.join(self.td, "L.jsonl"))
        led.transition("K", "RESERVED", {"kind": "DATACHECK"})
        led.transition("K", "SUBMITTED", {"pbs_job_id": "J1"})
        with self.assertRaises(ValueError):
            led.transition("K", "SUBMITTED", {"pbs_job_id": "J2"})
        with self.assertRaises(ValueError):
            led.transition("NEW", "SUBMITTED")

    def test_unknown_job_id_rejected(self):
        class B(ce.ExecutionBackend):
            def submit(self, m, k, kind):
                return {"pbs_job_id": "UNKNOWN"}
        o = ce.Case3CampaignOrchestrator(ENV, B(), self.td)
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m")


class TestRecovery(Base):  # A5-06
    def test_interruption_then_resume_advances(self):
        calls = {"n": 0}
        def flaky(cyc, donor):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("scheduler lost")
            return good(cyc)
        o = ce.Case3CampaignOrchestrator(ENV, None, self.td, cycle_fn=flaky)
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        calls["n"] = 10
        o2 = ce.Case3CampaignOrchestrator(ENV, None, self.td, cycle_fn=flaky)
        st2, _ = o2.run("init_inp")
        self.assertGreater(st2["accepted_cycles"], st["accepted_cycles"], "resume must advance, not just avoid duplicates")

    def test_ambiguous_receipt_not_resubmitted(self):
        class B(ce.ExecutionBackend):
            def __init__(self):
                self.calls = 0

            def submit(self, m, k, kind):
                self.calls += 1
                raise RuntimeError("connection lost after qsub")
        o = ce.Case3CampaignOrchestrator(ENV, B(), self.td)
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m")
        # ambiguous outcome is preserved as ABANDONED (never silently replayed), backend called once
        self.assertEqual(o.ledger.state_of("K"), "ABANDONED")
        with self.assertRaises(ValueError):
            o.submit_once("K", "DATACHECK", "m")
        self.assertEqual(o.backend.calls, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
