"""CASE3_EXPLORATORY_SHARED_ENGINE_INTEGRATION_V4 offline test matrix.

Operation : CASE3_EXPLORATORY_SHARED_ENGINE_INTEGRATION_V4
Authority : validated HND-CASE3-EXPLORATORY-CAMPAIGN-V3-20261215-001
Owner     : AGENT_05
PBS       : 0 (offline; every execution boundary is synthetic/mocked)

Every V4-Txx test that exercises the campaign path calls the actual Agent 5
shared campaign engine ``campaign_engine.Case3CampaignOrchestrator.run`` via
``Case3ExploratorySharedEngineAdapter.run``.  Helper-only arithmetic checks
are explicitly classified ``HELPER_ONLY`` (V4-T12).
"""
import inspect
import json
import math
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
_ENGINE_DIR = os.path.abspath(
    os.path.join(HERE, "..", "328_agent5_case3_e2e_campaign"))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)

import campaign_engine as ce  # noqa: E402
import case3_exploratory_shared_engine_adapter as adapter_mod  # noqa: E402

Adapter = adapter_mod.Case3ExploratorySharedEngineAdapter
LEGACY_MODULE = os.path.join(
    HERE, "..", "290_method_c_case3", "case3_single_job_orchestrator.py")

AUTH_SHA = "3F" * 32


def sha_for(tag, cyc):
    import hashlib
    return hashlib.sha256(
        ("V4-SYNTH-%s-%d" % (tag, cyc)).encode("ascii")).hexdigest().upper()


class CountingBackend(object):
    def __init__(self):
        self.submissions = []
        self.polls = []
        self.harvests = []
        self._n = 0

    def prepare(self, *a, **k):
        return {"ok": True}

    def submit(self, manifest_path, reservation_key, job_kind):
        self._n += 1
        jid = "1429%03d.mmaster02" % (100 + self._n)
        self.submissions.append({
            "manifest_path": manifest_path,
            "reservation_key": reservation_key,
            "job_kind": job_kind,
            "pbs_job_id": jid,
        })
        return {"pbs_job_id": jid}

    def poll(self, job_id):
        self.polls.append(job_id)
        return {"job_state": "F"}

    def harvest(self, job_id):
        self.harvests.append(job_id)
        return {}


def ext_predecessor():
    return {
        "adapter": ce.QUALIFIED_STANDALONE_SOLVE_ADAPTER,
        "job_count": 1,
        "job_kind": "SOLVE",
        "depends_on": [],
        "external_predecessor_required": True,
        "pbs_job_id": "1428732.mmaster02",
        "reservation": "RES-SYNTH-V4-EXT",
        "executed_manifest": "C0AAB3F7",
        "compliance_classification":
            "TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE",
        "receipt_sha256": "%064d" % 9001,
        "input_sha256": "%064d" % 9002,
        "uel_sha256": ce.FROZEN_UEL_SHA256,
        "max_submissions": 1,
        "retry": False,
    }


def solve_preconditions(phase, cyc):
    pre = {
        "decision_a_sha256": AUTH_SHA,
        "external_predecessor": ext_predecessor(),
    }
    if phase == ce.PHASE_FORWARD:
        pre["hold_acceptance"] = {
            "hold_accepted": True,
            "hold_evidence_sha256": sha_for("hold-evidence", cyc),
            "hold_donor_state_sha256": sha_for("hold-donor", cyc),
            "hold_receiver_state_sha256": sha_for("hold-receiver", cyc),
        }
    return pre


def good_record(adapter, cyc, donor):
    absolute = adapter.absolute_cycle_for(cyc)
    return {
        "predecessor_authenticated": True,
        "transfer_ok": True,
        "hold_force_diff_pct": 1.0,
        "energy_ok": True,
        "mesh_valid": True,
        "no_healing_ok": True,
        "min_delta_d": -1.0e-9,
        "mech_residual_kN": 1.0e-10,
        "stationarity_residual_kNmm": 1.0e-11,
        "projection_residual_kNmm": 1.0e-11,
        "mpc_kinematic_error_mm": 0.0,
        "feasibility": 0.0,
        "phase": "FORWARD",
        "forward_advanced": True,
        "terminal_frame_current": True,
        "hold_accepted": True,
        "hold_converged": True,
        "hold_load_matched": True,
        "hold_displacement_matches_registered": True,
        "hold_history_admissible": True,
        "hold_bounds_mapping_ok": True,
        "hold_evidence_sha256": sha_for("hold-evidence", cyc),
        "hold_donor_state_sha256": sha_for("hold-donor", cyc),
        "hold_receiver_state_sha256": sha_for("hold-receiver", cyc),
        "terminal_inp": "synthetic://v4-c%02d.inp" % absolute,
        "terminal_npz": "synthetic://v4-c%02d.npz" % absolute,
        "terminal_inp_sha256": sha_for("inp", cyc),
        "terminal_npz_sha256": sha_for("npz", cyc),
        "terminal_step": 2,
        "terminal_increment": 269,
        "donor_bundle": dict(donor),
        "severance_rf_ratio": 0.9,
        "rf2_rp_kN": 10.0,
        "peak_rf_kN": 100.0,
        "topology": {
            "reaches_true_right_boundary": False,
            "bound_state_sha256": sha_for("bound", cyc),
            "manifold_boundary_loops_verified": True,
        },
        "evidence": {
            "offline_synthetic": True,
            "cycle_label": "C%02d" % absolute,
        },
    }


def initial_donor():
    return {
        "inp": "synthetic://initial.inp",
        "npz": "synthetic://initial.npz",
        "inp_sha256": sha_for("init-inp", 0),
        "npz_sha256": sha_for("init-npz", 0),
    }


def submit_slots(orch, adapter, cyc):
    for slot, phase in (("HOLD_SOLVE", ce.PHASE_HOLD),
                        ("FORWARD_SOLVE", ce.PHASE_FORWARD)):
        key = "%s-C%02d-%s" % (adapter.envelope["campaign_id"], cyc, slot)
        orch.submit_once(
            key, "SOLVE", "synthetic-manifest-%s" % key, phase=phase,
            preconditions=solve_preconditions(phase, cyc))


class V4Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="v4_shared_engine_")
        self.addCleanup(lambda: shutil.rmtree(self.td, ignore_errors=True))

    def make_adapter(self, **kw):
        params = dict(
            starting_cycle=6, additional_cycles=10, max_pbs_launches=10,
            authorization_sha256=AUTH_SHA, offline_synthetic=True,
            backend=CountingBackend())
        params.update(kw)
        root = tempfile.mkdtemp(prefix="v4_campaign_", dir=self.td)
        return Adapter(root, **params)

    def cycle_fn(self, adapter, mutate=None):
        def fn(cyc, donor):
            orch = adapter.orchestrator
            submit_slots(orch, adapter, cyc)
            rec = good_record(adapter, cyc, donor)
            if mutate is not None:
                rec = mutate(rec, cyc, donor)
            return rec
        return fn


# ---------------------------------------------------------------------------
# V4 integration tests
# ---------------------------------------------------------------------------
class TestV4SharedEngineIntegration(V4Base):
    def test_v4_t01_legacy_execute_unreachable(self):  # V4-T01
        ad = self.make_adapter()
        self.assertRaises(adapter_mod.LegacyExecuteUnavailable, ad.execute)
        self.assertNotIn("execute", [m for m in dir(type(ad))
                                     if m == "execute" and
                                     getattr(type(ad).execute, "__qualname__",
                                             "").startswith("Case3Single")])
        self.assertTrue(all(cls.__name__ != "Case3SingleJobOrchestrator"
                            for cls in type(ad).__mro__))
        src = inspect.getsource(adapter_mod)
        self.assertNotIn("from case3_single_job_orchestrator import", src)
        self.assertNotIn("import case3_single_job_orchestrator", src)
        self.assertNotIn("Base)", src)
        self.assertNotIn("energy_residual", src)
        self.assertFalse(ad.execute.__qualname__.startswith("Case3Single"))

    def test_v4_t02_three_consecutive_cycles_shared_engine(self):  # V4-T02
        ad = self.make_adapter(additional_cycles=3, max_pbs_launches=6)
        be = ad.backend
        st, history = ad.run(initial_donor(),
                             cycle_fn=self.cycle_fn(ad))
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        self.assertEqual(st["accepted_cycles"], 3)
        self.assertEqual(len(history), 3)
        self.assertEqual(len(be.submissions), 6)
        self.assertEqual(len(ad.cycle_log), 3)
        self.assertEqual([c["absolute_cycle"] for c in ad.cycle_log],
                         [7, 8, 9])
        self.assertIsInstance(ad.orchestrator, ce.Case3CampaignOrchestrator)

    def test_v4_t03_transfer_audit_failure_blocks_promotion(self):  # V4-T03
        ad = self.make_adapter(additional_cycles=3, max_pbs_launches=6)

        def mut(rec, cyc, donor):
            if cyc == 0:
                rec["transfer_ok"] = False
            return rec
        st, _ = ad.run(initial_donor(), cycle_fn=self.cycle_fn(ad, mut))
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertIsNone(ad.orchestrator.ckpt.accepted())
        self.assertEqual(len(ad.cycle_log), 1)
        self.assertEqual(len(ad.backend.submissions), 2)
        keys = list(ad.orchestrator.ledger.latest())
        self.assertFalse(any("-C01-" in k for k in keys))

    def test_v4_t04_failed_hold_means_zero_forward_calls(self):  # V4-T04
        ad = self.make_adapter(additional_cycles=1, max_pbs_launches=2)

        def fn(cyc, donor):
            orch = ad.orchestrator
            key = "%s-C%02d-HOLD_SOLVE" % (ad.envelope["campaign_id"], cyc)
            orch.submit_once(key, "SOLVE", "synthetic-manifest-%s" % key,
                             phase=ce.PHASE_HOLD,
                             preconditions=solve_preconditions(
                                 ce.PHASE_HOLD, cyc))
            rec = good_record(ad, cyc, donor)
            rec["hold_accepted"] = False
            return rec
        st, _ = ad.run(initial_donor(), cycle_fn=fn)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        fwd = [s for s in ad.backend.submissions
               if "FORWARD" in s["reservation_key"]]
        self.assertEqual(fwd, [])
        self.assertEqual(len(ad.backend.submissions), 1)

    def test_v4_t05_exception_preserves_accepted_donor(self):  # V4-T05
        ad = self.make_adapter(additional_cycles=3, max_pbs_launches=6)

        def fn(cyc, donor):
            if cyc == 1:
                raise RuntimeError("SYNTHETIC_EXTRACTION_FAILURE")
            return self.cycle_fn(ad)(cyc, donor)

        # run one good cycle first, then a failing extraction
        def fn2(cyc, donor):
            if cyc == 1:
                raise RuntimeError("SYNTHETIC_EXTRACTION_FAILURE")
            return self.cycle_fn(ad)(cyc, donor)
        st, _ = ad.run(initial_donor(), cycle_fn=fn2)
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        self.assertEqual(st["accepted_cycles"], 1)
        acc = ad.orchestrator.ckpt.accepted()
        self.assertEqual(acc["cycle"], 0)
        rec0 = good_record(ad, 0, initial_donor())
        self.assertEqual(acc["donor"]["inp_sha256"],
                         rec0["terminal_inp_sha256"])
        self.assertEqual(acc["donor"]["npz_sha256"],
                         rec0["terminal_npz_sha256"])
        self.assertEqual(st["accepted_donor_bundle"]["inp_sha256"],
                         rec0["terminal_inp_sha256"])
        # invalid terminal-state receipt: rejected, no promotion
        ad2 = self.make_adapter(additional_cycles=1, max_pbs_launches=2)
        def bad_receipt(rec, cyc, donor):
            rec["terminal_inp_sha256"] = "NOT-A-HASH"
            return rec
        st2, _ = ad2.run(initial_donor(),
                         cycle_fn=self.cycle_fn(ad2, bad_receipt))
        self.assertEqual(st2["state"], "TERMINATED_GATE_FAILED")
        self.assertIsNone(ad2.orchestrator.ckpt.accepted())

    def test_v4_t06_launch_accounting_stops_at_ceiling(self):  # V4-T06
        ad = self.make_adapter(additional_cycles=10, max_pbs_launches=10)
        self.assertEqual(ad.effective_max_cycles, 5)
        self.assertEqual(ad.cycle_launch_cost, 2)
        st, _ = ad.run(initial_donor(), cycle_fn=self.cycle_fn(ad))
        self.assertEqual(len(ad.backend.submissions), 10)
        self.assertEqual(ad.orchestrator._budget()["total"], 10)
        self.assertEqual(st["accepted_cycles"], 5)
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        # an 11th submission must fail closed
        with self.assertRaises(ValueError) as cm:
            ad.orchestrator.submit_once(
                "%s-C05-HOLD_SOLVE" % ad.envelope["campaign_id"], "SOLVE",
                "m", phase=ce.PHASE_HOLD,
                preconditions=solve_preconditions(ce.PHASE_HOLD, 5))
        self.assertIn("BUDGET_EXHAUSTED", str(cm.exception))

    def test_v4_t07_bad_evidence_rejected(self):  # V4-T07
        mutations = [
            ("missing force", lambda r: r.pop("hold_force_diff_pct")),
            ("nan force", lambda r: r.__setitem__("hold_force_diff_pct",
                                                  float("nan"))),
            ("bad energy", lambda r: r.__setitem__("energy_ok", False)),
            ("bad mesh", lambda r: r.__setitem__("mesh_valid", False)),
            ("bad donor", lambda r: r.__setitem__(
                "predecessor_authenticated", False)),
            ("bad terminal hash", lambda r: r.__setitem__(
                "terminal_inp_sha256", "bad")),
            ("bad transfer", lambda r: r.__setitem__("transfer_ok", False)),
            ("bad residual", lambda r: r.__setitem__(
                "mech_residual_kN", float("inf"))),
        ]
        for name, mut in mutations:
            with self.subTest(case=name):
                td = tempfile.mkdtemp(prefix="v4_t07_")
                self.addCleanup(lambda d=td: shutil.rmtree(d, ignore_errors=True))
                ad = Adapter(td, additional_cycles=1, max_pbs_launches=2,
                             authorization_sha256=AUTH_SHA,
                             offline_synthetic=True,
                             backend=CountingBackend())
                _ = ad  # note: td already unique from tempfile.mkdtemp above

                def mutate(rec, cyc, donor, f=mut):
                    f(rec)
                    return rec
                st, _ = ad.run(initial_donor(),
                               cycle_fn=self.cycle_fn(ad, mutate))
                self.assertEqual(st["state"], "TERMINATED_GATE_FAILED", name)
                self.assertIsNone(ad.orchestrator.ckpt.accepted())

    def test_v4_t08_local_healing_gt_1e7_rejected(self):  # V4-T08
        ad = self.make_adapter(additional_cycles=1, max_pbs_launches=2)

        def mut(rec, cyc, donor):
            # global maximum damage unchanged; local healing exceeds 1e-7
            rec["min_delta_d"] = -2.0e-7
            rec["no_healing_ok"] = True
            return rec
        st, _ = ad.run(initial_donor(), cycle_fn=self.cycle_fn(ad, mut))
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        cats = [i["category"] for i in ad.orchestrator.issues]
        self.assertIn("NO_HEALING_VIOLATION", cats)
        self.assertIsNone(ad.orchestrator.ckpt.accepted())
        # control: within 1e-7 accepted
        ad2 = self.make_adapter(additional_cycles=1, max_pbs_launches=2)

        def ok(rec, cyc, donor):
            rec["min_delta_d"] = -1.0e-8
            return rec
        st2, _ = ad2.run(initial_donor(),
                         cycle_fn=self.cycle_fn(ad2, ok))
        self.assertEqual(st2["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        self.assertEqual(st2["accepted_cycles"], 1)

    def test_v4_t09_c06_additional_cycle_semantics(self):  # V4-T09
        ad = self.make_adapter(starting_cycle=6, additional_cycles=10,
                               max_pbs_launches=10)
        st, _ = ad.run(initial_donor(), cycle_fn=self.cycle_fn(ad))
        labels = [c["absolute_cycle"] for c in ad.cycle_log]
        self.assertEqual(labels, [7, 8, 9, 10, 11])
        self.assertEqual(len(labels), 5)
        self.assertNotIn(16, labels)
        self.assertEqual(st["state"], "TERMINATED_ENVELOPE_EXHAUSTED")
        self.assertEqual(st["accepted_cycles"], 5)
        ad2 = self.make_adapter(starting_cycle=6, additional_cycles=2,
                                max_pbs_launches=10)
        st2, _ = ad2.run(initial_donor(), cycle_fn=self.cycle_fn(ad2))
        self.assertEqual([c["absolute_cycle"] for c in ad2.cycle_log],
                         [7, 8])
        self.assertEqual(st2["accepted_cycles"], 2)

    def test_v4_t10_dependency_blocked_no_synthetic_native_claim(self):  # V4-T10
        ad = self.make_adapter(offline_synthetic=False)
        dep = ad.dependency_classification()
        self.assertEqual(dep["classification"], "DEPENDENCY_BLOCKED")
        self.assertFalse(dep["native_evidence_substituted"])
        cats = {i["category"] for i in dep["issues"]}
        self.assertIn("OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED", cats)
        self.assertIn("COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED", cats)
        self.assertIn("ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED", cats)
        # the shared engine must refuse physical execution with zero submissions
        called = []

        def never(cyc, donor):
            called.append(cyc)
            return good_record(ad, cyc, donor)
        st, history = ad.run(initial_donor(), cycle_fn=never)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual(called, [])
        self.assertEqual(history, [])
        self.assertEqual(ad.backend.submissions, [])
        self.assertEqual(st["terminal_reason"]["category"],
                         "OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED")

    def test_v4_t11_immutable_identities_unchanged(self):  # V4-T11
        paths = [
            os.path.join(adapter_mod.REPO_ROOT,
                         adapter_mod.FROZEN_PRODUCTION_UEL_REL),
            os.path.join(HERE, "case3_exploratory_orchestrator.py"),
            os.path.join(HERE, "f42_mixed_uel.for"),
            os.path.join(adapter_mod.REPO_ROOT,
                         adapter_mod.C06_SOLVE_RECEIPT_REL),
            os.path.join(adapter_mod.REPO_ROOT,
                         "results/validation/case3_orchestration/"
                         "agent1_irr_v1/"
                         "SHARED_CONTRACT_FINAL_METHOD_C_OPERATIVE_"
                         "IRREVERSIBILITY_V1.json"),
        ]
        before = {p: adapter_mod._file_sha256(p) for p in paths}
        self.assertEqual(before[paths[0]],
                         adapter_mod.FROZEN_PRODUCTION_UEL_SHA256)
        ad = self.make_adapter(additional_cycles=1, max_pbs_launches=2)
        ad.run(initial_donor(), cycle_fn=self.cycle_fn(ad))
        after = {p: adapter_mod._file_sha256(p) for p in paths}
        self.assertEqual(before, after)
        self.assertFalse(ad.launch_accounting()["authorization_granted"])
        self.assertEqual(ad.launch_accounting()
                         ["campaign_accounting"]["authorized_pbs"], 0)

    def test_v4_t12_pathway_vs_helper_only_distinction(self):  # V4-T12
        methods = {
            "V4-T01": "test_v4_t01_legacy_execute_unreachable",
            "V4-T02": "test_v4_t02_three_consecutive_cycles_shared_engine",
            "V4-T03": "test_v4_t03_transfer_audit_failure_blocks_promotion",
            "V4-T04": "test_v4_t04_failed_hold_means_zero_forward_calls",
            "V4-T05": "test_v4_t05_exception_preserves_accepted_donor",
            "V4-T06": "test_v4_t06_launch_accounting_stops_at_ceiling",
            "V4-T07": "test_v4_t07_bad_evidence_rejected",
            "V4-T08": "test_v4_t08_local_healing_gt_1e7_rejected",
            "V4-T09": "test_v4_t09_c06_additional_cycle_semantics",
            "V4-T10": "test_v4_t10_dependency_blocked_no_synthetic_native_claim",
            "V4-T11": "test_v4_t11_immutable_identities_unchanged",
            "V4-T12": "test_v4_t12_pathway_vs_helper_only_distinction",
        }
        pathway_ids = ("V4-T02", "V4-T03", "V4-T04", "V4-T05", "V4-T06",
                       "V4-T07", "V4-T08", "V4-T09")
        cls = TestV4SharedEngineIntegration
        for tid, mname in methods.items():
            self.assertTrue(hasattr(cls, mname), tid)
        for tid in pathway_ids:
            src = inspect.getsource(getattr(cls, methods[tid]))
            self.assertIn("ad.run(", src,
                          "%s must exercise the shared run pathway" % tid)
        # a helper-only arithmetic check exists and is explicitly NOT a
        # campaign-run pathway test (V4-T12).
        helper_src = inspect.getsource(
            TestV4Helpers.test_v4_helper_only_launch_accounting)
        self.assertNotIn(".run(", helper_src)
        self.assertIn("HELPER_ONLY", V4_TEST_MATRIX["V4-T12"]["classification"])


class TestV4Helpers(V4Base):
    def test_v4_helper_only_launch_accounting(self):  # HELPER_ONLY (V4-T12)
        ad = self.make_adapter(additional_cycles=10, max_pbs_launches=10)
        acct = ad.launch_accounting()
        self.assertEqual(acct["per_cycle_launches"], 2)
        self.assertEqual(acct["effective_max_cycles"], 5)
        self.assertEqual(acct["campaign_accounting"]
                         ["derived_required_jobs"]["total_pbs"], 10)
        self.assertFalse(acct["authorization_granted"])


V4_TEST_MATRIX = {
    "V4-T01": {"classification": "ENTRYPOINT_CONTRACT"},
    "V4-T02": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T03": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T04": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T05": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T06": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T07": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T08": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T09": {"classification": "ACTUAL_SHARED_CAMPAIGN_RUN"},
    "V4-T10": {"classification": "DEPENDENCY_GATE"},
    "V4-T11": {"classification": "INTEGRITY"},
    "V4-T12": {"classification": "MATRIX_VALIDATOR_WITH_HELPER_ONLY_CONTROL"},
    "HELPER_ONLY_LAUNCH_ACCOUNTING": {
        "classification": "HELPER_ONLY",
        "note": "arithmetic only; not an execution-path test",
    },
}


if __name__ == "__main__":
    unittest.main()
