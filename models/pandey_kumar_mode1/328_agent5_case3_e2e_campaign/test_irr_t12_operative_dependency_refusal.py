"""IRR-T12 (Agent 5): shared campaign engine refuses physical execution when
the shared operative-irreversibility interface is unqualified.

Operation: METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1
Review   : HND-C22R-ORCH57-20261215-001
Owner    : AGENT_05

Offline only: 0 PBS, 0 SSH, 0 solver.  The engine consumes Agent 1/6 shared
contract + Agent 6 source identity as a dependency; it never re-implements
the numerical operator.
"""
import copy
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import campaign_engine as ce  # noqa: E402
import case3_backend as cb  # noqa: E402
import operative_irreversibility_dependency as oid  # noqa: E402
import staged_phase_machine as spm  # noqa: E402

REAL_REPO = cb.REPO_ROOT

PHYSICAL_ENV = {
    "campaign_id": "C3-A5-IRR-T12-PHYS",
    "authorization_sha256": "3F" * 32,
    "max_cycles": 1, "max_datachecks": 2, "max_hold_solves": 1,
    "max_forward_solves": 1, "max_total_pbs": 4,
    "per_job_cpus": 1, "per_job_memory_gb": 16, "per_job_walltime_hours": 8,
    "overall_campaign_walltime_hours": 96,
    "hold_force_rel_pct_max": 5.0, "severance_rf_ratio": 0.05,
    "residual_mech_kN": 1e-7, "residual_stationarity_kNmm": 1e-6,
    "residual_projection_kNmm": 1e-6, "mpc_kinematic_error_mm": 1e-12,
    "damage_feasibility_tol": 1e-7, "no_healing_max": -1e-7,
    "hold_architecture": ce.HOLD_ARCH_SEPARATE,
    "hold_datacheck_required": True,
    "forward_restart_datacheck_required": True,
    "frozen_uel_sha256": ce.FROZEN_UEL_SHA256,
    "repository_root": REAL_REPO,
}


class CountingBackend(object):
    def __init__(self):
        self.submissions = []
        self.polls = []
        self.harvests = []

    def prepare(self, *a, **k):
        return {"ok": True}

    def submit(self, manifest_path, reservation_key, job_kind):
        self.submissions.append((manifest_path, reservation_key, job_kind))
        return {"pbs_job_id": "1429999.mmaster02"}

    def poll(self, job_id):
        self.polls.append(job_id)
        return {"job_state": "F"}

    def harvest(self, job_id):
        self.harvests.append(job_id)
        return {}


class TestIrrT12OperativeDependencyRefusal(unittest.TestCase):
    def test_shared_contract_and_agent6_source_authenticated(self):
        res = oid.validate_shared_interface(REAL_REPO)
        self.assertTrue(res["ok"], res["issues"])
        self.assertEqual(res["detail"]["source_sha256"],
                         oid.EXPECTED_SOURCE_SHA256)
        self.assertEqual(res["detail"]["source_anchor_sha256"],
                         oid.EXPECTED_SOURCE_ANCHOR)
        self.assertEqual(res["detail"]["contract_sha256"],
                         oid.SHARED_CONTRACT_SHA256)
        # single shared implementation: no numerical UEL copy lives in the
        # Agent 5 campaign directory (only the authenticated source path).
        for name in os.listdir(HERE):
            if name.lower().endswith(".for"):
                self.fail("numerical UEL copy must not exist in Agent 5 dir: %s"
                          % name)

    def test_unqualified_default_refuses_three_gates(self):
        res = oid.evaluate_operative_irreversibility_dependency(
            repo_root=REAL_REPO, qualifications=None)
        self.assertFalse(res["qualified"])
        cats = {i["category"] for i in res["issues"]}
        self.assertEqual(cats, {
            "OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED",
            "COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED",
            "ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED",
        })
        with self.assertRaises(
                oid.OperativeIrreversibilityDependencyError) as cm:
            oid.require_operative_irreversibility_dependency(REAL_REPO)
        self.assertEqual(len(cm.exception.issues), 3)

    def test_offline_or_forged_qualification_record_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            ev = os.path.join(td, "native.json")
            with open(ev, "w", encoding="utf-8") as fh:
                fh.write('{"status": "PASS"}')
            sha = oid.file_sha256(ev)
            base = {
                "record": oid.QUALIFICATION_RECORD_TYPE,
                "contract_id": oid.CONTRACT_ID,
                "source_sha256": oid.EXPECTED_SOURCE_SHA256,
                "source_content_anchor_sha256": oid.EXPECTED_SOURCE_ANCHOR,
            }
            # offline evidence class can never qualify a physical gate
            q_off = dict(base)
            for gate, _ in oid.REQUIRED_GATES:
                q_off[gate] = {
                    "status": "QUALIFIED",
                    "evidence_class": "OFFLINE_MANUFACTURED",
                    "native_qualification_path": ev,
                    "native_qualification_sha256": sha,
                }
            res = oid.evaluate_operative_irreversibility_dependency(
                REAL_REPO, q_off)
            self.assertFalse(res["qualified"])
            self.assertTrue(all(not v["qualified"]
                                for v in res["gates"].values()))
            # wrong hash
            q_bad = copy.deepcopy(q_off)
            for gate, _ in oid.REQUIRED_GATES:
                q_bad[gate]["evidence_class"] = "NATIVE_ABACUS"
                q_bad[gate]["native_qualification_sha256"] = "0" * 64
            res2 = oid.evaluate_operative_irreversibility_dependency(
                REAL_REPO, q_bad)
            self.assertFalse(res2["qualified"])
            # stale/missing evidence file
            q_miss = copy.deepcopy(q_bad)
            for gate, _ in oid.REQUIRED_GATES:
                q_miss[gate]["native_qualification_path"] = \
                    os.path.join(td, "missing.json")
                q_miss[gate]["native_qualification_sha256"] = sha
            res3 = oid.evaluate_operative_irreversibility_dependency(
                REAL_REPO, q_miss)
            self.assertFalse(res3["qualified"])
            # all three gates validly bound NATIVE evidence passes the gate
            q_ok = copy.deepcopy(q_off)
            for gate, _ in oid.REQUIRED_GATES:
                q_ok[gate]["evidence_class"] = "NATIVE_ABACUS"
            res_ok = oid.evaluate_operative_irreversibility_dependency(
                REAL_REPO, q_ok)
            self.assertTrue(res_ok["qualified"], res_ok["issues"])

    def test_orchestrator_refuses_run_and_submit_without_runner(self):
        with tempfile.TemporaryDirectory() as td:
            env = ce.CampaignEnvelope(dict(PHYSICAL_ENV))
            be = CountingBackend()
            o = ce.Case3CampaignOrchestrator(env, be, td)
            st, _ = o.run("init_inp")
            self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
            self.assertEqual(st["terminal_reason"]["category"],
                             "OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED")
            self.assertEqual(be.submissions, [])
            with self.assertRaises(
                    oid.OperativeIrreversibilityDependencyError):
                o.submit_once("K-IRR12", "DATACHECK", "m0",
                              phase=ce.PHASE_HOLD)
            self.assertEqual(be.submissions, [])
            self.assertIsNone(o.ledger.state_of("K-IRR12"))

    def test_backend_prepare_and_submit_refuse_unqualified(self):
        with tempfile.TemporaryDirectory() as td:
            env = ce.CampaignEnvelope(dict(PHYSICAL_ENV))
            be = cb.Case3ProductionBackend(env, td, repo_root=REAL_REPO)
            res = be.prepare_cycle(0)
            self.assertFalse(res["ok"])
            cats = {i["category"] for i in res["issues"]}
            self.assertIn("OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED", cats)
            self.assertIn("COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED", cats)
            self.assertIn("ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED", cats)
            with self.assertRaises(cb.ManifestValidationError) as cm:
                be.submit("does-not-exist.json", "K", "DATACHECK")
            self.assertIn("OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED",
                          str(cm.exception))
            self.assertEqual(be.submissions, [])
            staged = cb.StagedCase3Backend(
                env, td, repo_root=REAL_REPO)
            r2 = staged.prepare_staged_hold_stages(0, {})
            self.assertFalse(r2["ok"])
            with self.assertRaises(cb.ManifestValidationError):
                staged.submit_staged_stage(0, spm.STAGE_HOLD_DC,
                                           "does-not-exist.json")
            r3 = staged.prepare_forward_stage(0, spm.STAGE_FORWARD_DC, {})
            self.assertFalse(r3["ok"])

    def test_explicit_offline_synthetic_exemption_still_flagged(self):
        res = ce.operative_dependency_for_env({
            "offline_synthetic": True})
        self.assertTrue(res["qualified"])
        self.assertEqual(res["skipped"],
                         "EXPLICIT_OFFLINE_SYNTHETIC_FIXTURE")
        res2 = ce.operative_dependency_for_env(dict(PHYSICAL_ENV))
        self.assertFalse(res2["qualified"])


if __name__ == "__main__":
    unittest.main()
