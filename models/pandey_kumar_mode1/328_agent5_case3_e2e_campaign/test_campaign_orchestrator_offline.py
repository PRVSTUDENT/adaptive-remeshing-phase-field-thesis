"""Offline qualification of the Agent-5 campaign orchestrator (mocks only; SYNTHETIC, not physical evidence)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import campaign_engine as ce  # noqa: E402


ENVELOPE = {
    "campaign_id": "C3-A5-SYNTH-20261214", "max_cycles": 4, "max_datachecks": 4,
    "max_forward_solves": 4, "max_total_pbs": 8, "per_job_cpus": 1, "per_job_memory_gb": 16,
    "per_job_walltime_hours": 8, "hold_force_rel_pct_max": 5.0, "severance_rf_ratio": 0.05,
}


class Env(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5_offline_")
    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)


class TestEnvelope(Env):
    def test_refuses_unlimited_and_parallel(self):
        bad = dict(ENVELOPE); bad["max_total_pbs"] = None
        with self.assertRaises(ValueError): ce.CampaignEnvelope(bad)
        bad = dict(ENVELOPE); bad["per_job_cpus"] = 4
        with self.assertRaises(ValueError): ce.CampaignEnvelope(bad)
    def test_accepts_finite(self):
        e = ce.CampaignEnvelope(ENVELOPE)
        self.assertEqual(e["max_cycles"], 4)


def good_cycle(cyc, inp, npz):
    return {"terminal_inp": "inp_%d" % cyc, "terminal_npz": "npz_%d" % cyc,
            "predecessor_authenticated": True, "transfer_ok": True, "hold_force_diff_pct": 1.0,
            "no_healing_ok": True, "energy_ok": True, "mesh_valid": True,
            "pbs_consumed": ["DC", "SOLVE"], "job_ids": {"DC": "J%d_DC" % cyc, "SOLVE": "J%d_S" % cyc}}


class TestCampaign(Env):
    def test_multi_cycle_sequence_and_ledger(self):
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, hist = o.run("d0.inp", "d0.npz", cycle_fn=good_cycle)
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        self.assertEqual(len(hist), 4)
        keys = o.ledger.keys()
        for c in range(4):
            self.assertIn("C3-A5-SYNTH-20261214-C%02d-DC" % c, keys)
            self.assertIn("C3-A5-SYNTH-20261214-C%02d-SOLVE" % c, keys)

    def test_duplicate_prevention_on_resume(self):
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        o.run("d0.inp", "d0.npz", cycle_fn=good_cycle)
        n_before = len(o.ledger.consumed())
        # resume: checkpoint is terminal -> no new submissions
        o2 = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, hist = o2.run("d0.inp", "d0.npz", cycle_fn=good_cycle)
        self.assertEqual(len(o2.ledger.consumed()), n_before)
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")

    def test_duplicate_reservation_raises(self):
        led = ce.CampaignLedger(os.path.join(self.td, "L.jsonl"))
        led.reserve("K1")
        with self.assertRaises(ValueError):
            led.reserve("K1")

    def test_scientific_gate_failure_stops_and_preserves_checkpoint(self):
        def bad(cyc, inp, npz):
            r = good_cycle(cyc, inp, npz); r["hold_force_diff_pct"] = 12.0; return r
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, hist = o.run("d0.inp", "d0.npz", cycle_fn=bad)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertTrue(os.path.isfile(st["last_valid_checkpoint"]))

    def test_nonblocking_issue_continues(self):
        def mixed(cyc, inp, npz):
            r = good_cycle(cyc, inp, npz)
            r["issues"] = [{"category": "OPTIONAL_VISUALIZATION", "detail": "figure skipped"}]
            return r
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, hist = o.run("d0.inp", "d0.npz", cycle_fn=mixed)
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        self.assertEqual(len(o.issues), 4)

    def test_failed_mesh_generation_is_blocking(self):
        def badmesh(cyc, inp, npz):
            r = good_cycle(cyc, inp, npz); r["mesh_valid"] = False; return r
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, _ = o.run("d0.inp", "d0.npz", cycle_fn=badmesh)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")

    def test_severance_terminates(self):
        def sev(cyc, inp, npz):
            r = good_cycle(cyc, inp, npz); r["severed"] = True; r["severance_rf_ratio"] = 0.01; return r
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, _ = o.run("d0.inp", "d0.npz", cycle_fn=sev)
        self.assertEqual(st["state"], "TERMINATED_SEVERED")

    def test_execution_interruption_resumes_without_repeat(self):
        calls = {"n": 0}
        def flaky(cyc, inp, npz):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("scheduler connection lost")
            return good_cycle(cyc, inp, npz)
        o = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st, _ = o.run("d0.inp", "d0.npz", cycle_fn=flaky)
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        consumed_before = len(o.ledger.consumed())
        calls["n"] = 10  # healthy after resume
        o2 = ce.Case3CampaignOrchestrator(ENVELOPE, backend=None, campaign_root=self.td)
        st2, _ = o2.run("d0.inp", "d0.npz", cycle_fn=flaky)
        keys = [e["key"] for e in o2.ledger.consumed()]
        self.assertEqual(len(keys), len(set(keys)), "no duplicate submission keys after resume")
        self.assertGreaterEqual(len(keys), consumed_before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
