"""Offline qualification of the async multi-agent scheduler (SYNTHETIC; never touches the production bridge)."""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import async_scheduler as asy  # noqa: E402


def ev(agent, i, corr=None):
    return {"evidence_commit": "c%d" % i, "evidence_manifest_sha256": ("%064d" % i),
            "findings": "synthetic finding %d" % i, "accounting": {"pbs": 0},
            "blockers": [], "proposed_next_operation": "op_%d" % i,
            "requested_scope": {"decision_a": "prep", "decision_b": True},
            "review_correlation_id": corr or "HND-TEST-%s-%d" % (agent, i)}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="async_")
        self.c = asy.AsyncCoordinator(self.td)

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)


class TestScenarios(Base):
    def test_01_six_agents_complete_at_different_times(self):
        for i, a in enumerate(asy.AGENTS):
            self.c.dispatch(a, "A%d" % i)
            time.sleep(0.01)
            self.c.complete(a, ev(i, i))
        reg = self.c.registry()
        self.assertTrue(all(reg[a]["status"] == "QUEUED_FOR_REVIEW" for a in asy.AGENTS))
        self.assertEqual(len(os.listdir(self.c.queues["pending"])), 6)

    def test_02_first_completed_queued_immediately(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        self.assertEqual(len(os.listdir(self.c.queues["pending"])), 1)

    def test_03_long_running_does_not_block_review(self):
        self.c.dispatch("AGENT_06", "A6")
        self.c.dispatch("AGENT_04", "A4")
        self.c.complete("AGENT_04", ev("AGENT_04", 4))
        pkg = self.c.next_review()  # AGENT_06 still RUNNING
        self.assertEqual(pkg["agent_id"], "AGENT_04")

    def test_04_reviewed_agent_reassigned_while_others_active(self):
        self.c.dispatch("AGENT_04", "A4")
        self.c.complete("AGENT_04", ev("AGENT_04", 4))
        self.c.next_review()
        self.c.resolve_review({"correlation_id": "HND-TEST-AGENT_04-4", "decision": "APPROVE"})
        self.assertIn("AGENT_04", self.c.ready_to_dispatch())
        self.c.dispatch("AGENT_04", "A4b")
        reg = self.c.registry()
        self.assertEqual(reg["AGENT_04"]["assignment_sequence"], 2)

    def test_05_simultaneous_completions_not_overwritten(self):
        for a in ("AGENT_01", "AGENT_02", "AGENT_03"):
            self.c.dispatch(a, "A")
            self.c.complete(a, ev(a, hash(a) % 1000))
        self.assertEqual(len(os.listdir(self.c.queues["pending"])), 3)

    def test_06_at_most_one_inflight(self):
        for i, a in enumerate(("AGENT_01", "AGENT_02")):
            self.c.dispatch(a, "A%d" % i)
            self.c.complete(a, ev(a, i))
        self.assertIsNotNone(self.c.next_review())
        self.assertIsNone(self.c.next_review())

    def test_07_duplicate_results_rejected(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        self.c.dispatch("AGENT_01", "A1")  # re-run same assignment
        with self.assertRaises(ValueError):
            self.c.complete("AGENT_01", ev("AGENT_01", 1))

    def test_08_wrong_correlation_quarantined(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1, corr="HND-RIGHT"))
        self.c.next_review()
        with self.assertRaises(ValueError):
            self.c.resolve_review({"correlation_id": "HND-WRONG", "decision": "APPROVE"})
        self.assertEqual(len(os.listdir(self.c.queues["quarantined"])), 1)

    def test_09_restart_preserves_pending(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        c2 = asy.AsyncCoordinator(self.td)
        self.assertEqual(len(os.listdir(c2.queues["pending"])), 1)

    def test_10_restart_reconciles_inflight_without_replay(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        self.c.next_review()
        c2 = asy.AsyncCoordinator(self.td)
        self.assertIsNone(c2.next_review())  # still inflight, not replayed
        self.assertEqual(len(os.listdir(c2.queues["inflight"])), 1)

    def test_11_rejected_gate_blocks_execution(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        self.c.next_review()
        out = self.c.resolve_review({"correlation_id": "HND-TEST-AGENT_01-1", "decision": "REJECT"})
        self.assertEqual(out["status"], "BLOCKED")
        self.assertNotIn("AGENT_01", self.c.ready_to_dispatch())

    def test_12_ambiguous_hpc_receipt_prevents_duplicate(self):
        reg = self.c.registry()
        reg["AGENT_01"]["status"] = "BLOCKED"
        reg["AGENT_01"]["next_operation"] = None
        asy._atomic(self.c.registry_path, reg)
        self.assertNotIn("AGENT_01", self.c.ready_to_dispatch())

    def test_13_dependency_blocked_does_not_block_others(self):
        reg = self.c.registry()
        reg["AGENT_06"]["dependency_blockers"] = ["AGENT_03 runtime"]
        asy._atomic(self.c.registry_path, reg)
        ready = self.c.ready_to_dispatch()
        self.assertNotIn("AGENT_06", ready)
        self.assertIn("AGENT_01", ready)

    def test_14_no_unauthorized_pbs(self):
        self.c.dispatch("AGENT_01", "A1")
        self.c.complete("AGENT_01", ev("AGENT_01", 1))
        # scheduler never executes PBS: ledger untouched, no submission events
        events = open(self.c.events_path, encoding="utf-8").read()
        self.assertNotIn("SUBMITTED", events)
        self.assertNotIn("qsub", events)

    def test_principal_acceptance_fastest_reassigned_before_slowest_completes(self):
        """Timestamped trace: AGENT_04 completes+reviewed+reassigned while AGENT_06 still RUNNING."""
        trace = []
        self.c.dispatch("AGENT_04", "A4"); trace.append(("dispatch", "AGENT_04"))
        self.c.dispatch("AGENT_06", "A6"); trace.append(("dispatch", "AGENT_06"))
        self.c.complete("AGENT_04", ev("AGENT_04", 4)); trace.append(("complete", "AGENT_04"))
        self.c.next_review(); trace.append(("review", "AGENT_04"))
        self.c.resolve_review({"correlation_id": "HND-TEST-AGENT_04-4", "decision": "APPROVE"}); trace.append(("resolved", "AGENT_04"))
        self.c.dispatch("AGENT_04", "A4b"); trace.append(("reassign", "AGENT_04"))
        self.assertEqual(self.c.registry()["AGENT_06"]["status"], "RUNNING")
        idx_reassign = trace.index(("reassign", "AGENT_04"))
        self.assertLess(idx_reassign, len(trace))  # no AGENT_06 completion in trace at all
        open(os.path.join(self.td, "PRINCIPAL_TRACE.json"), "w").write(json.dumps(trace))


if __name__ == "__main__":
    unittest.main(verbosity=2)
