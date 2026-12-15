"""Offline qualification v4 of the Agent-5 campaign engine (SYNTHETIC mocks; not physical evidence).

Each test maps to a review finding A5-02..A5-10, A5-V2-02..A5-V2-14 and ORCH42-09
phase-based job accounting / hold-acceptance gate. All execution boundaries are
intercepted; 0 PBS is consumed. Records named ``synthetic://`` or marked
``offline_synthetic`` are test fixtures, never physical solver evidence.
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
    "campaign_id": "C3-A5-SYNTH-V2", "authorization_sha256": "3F" * 32,
    "offline_synthetic": True,
    "max_cycles": 3, "max_datachecks": 6, "max_hold_solves": 3, "max_forward_solves": 3,
    "max_total_pbs": 12,
    "per_job_cpus": 1, "per_job_memory_gb": 16, "per_job_walltime_hours": 8,
    "overall_campaign_walltime_hours": 96, "hold_force_rel_pct_max": 5.0, "severance_rf_ratio": 0.05,
    "residual_mech_kN": 1e-7, "residual_stationarity_kNmm": 1e-6, "residual_projection_kNmm": 1e-6,
    "mpc_kinematic_error_mm": 1e-12, "damage_feasibility_tol": 1e-7, "no_healing_max": -1e-7,
    "hold_architecture": ce.HOLD_ARCH_SEPARATE,
    "hold_datacheck_required": True,
    "forward_restart_datacheck_required": True,
    "frozen_uel_sha256": ce.FROZEN_UEL_SHA256,
}

# distinct, non-placeholder synthetic hashes
SHA_INP = ["%064d" % (i + 1) for i in range(9)]
SHA_NPZ = ["%064d" % (i + 11) for i in range(9)]
SHA_HOLD_EVID = ["%064d" % (i + 21) for i in range(9)]
SHA_HOLD_DONOR = ["%064d" % (i + 31) for i in range(9)]
SHA_HOLD_RECEIVER = ["%064d" % (i + 41) for i in range(9)]
SHA_PRED_RECEIPT = "%064d" % 9001
SHA_PRED_INPUT = "%064d" % 9002


def donor_of(cyc):
    """The donor bundle a cycle cyc would legitimately start from (cycle 0 -> genesis)."""
    if cyc == 0:
        return {"inp": "synthetic://genesis.inp", "npz": "synthetic://genesis.npz",
                "inp_sha256": SHA_INP[8], "npz_sha256": SHA_NPZ[8]}
    return {"inp": "synthetic://c%d.inp" % (cyc - 1), "npz": "synthetic://c%d.npz" % (cyc - 1),
            "inp_sha256": SHA_INP[cyc - 1], "npz_sha256": SHA_NPZ[cyc - 1]}


def valid_external_predecessor(**overrides):
    """Synthetic representation of the clarification-1 external-predecessor contract."""
    ep = {
        "adapter": ce.QUALIFIED_STANDALONE_SOLVE_ADAPTER,
        "job_count": 1,
        "job_kind": "SOLVE",
        "depends_on": [],
        "external_predecessor_required": True,
        "pbs_job_id": "1428732.mmaster02",
        "reservation": "RES-C3PROSP-C07-DC-325",
        "executed_manifest": "C0AAB3F7",
        "compliance_classification": "TECHNICAL_PASS_WITH_DISCLOSED_PRE_R2_NONCOMPLIANCE",
        "receipt_sha256": SHA_PRED_RECEIPT,
        "input_sha256": SHA_PRED_INPUT,
        "uel_sha256": ce.FROZEN_UEL_SHA256,
        "max_submissions": 1,
        "retry": False,
    }
    ep.update(overrides)
    return ep


def hold_acceptance_evidence(cyc=0):
    return {"hold_accepted": True,
            "hold_evidence_sha256": SHA_HOLD_EVID[cyc],
            "hold_donor_state_sha256": SHA_HOLD_DONOR[cyc],
            "hold_receiver_state_sha256": SHA_HOLD_RECEIVER[cyc]}


def preconditions(phase, cyc=0, **overrides):
    p = {"decision_a_sha256": ENV["authorization_sha256"],
         "external_predecessor": valid_external_predecessor()}
    if phase == ce.PHASE_FORWARD:
        p["hold_acceptance"] = hold_acceptance_evidence(cyc)
    p.update(overrides)
    return p


def good(cyc):
    return {"predecessor_authenticated": True, "transfer_ok": True, "hold_force_diff_pct": 1.0,
            "energy_ok": True, "mesh_valid": True, "no_healing_ok": True, "min_delta_d": 0.0,
            "mech_residual_kN": 1e-10, "stationarity_residual_kNmm": 1e-11, "projection_residual_kNmm": 1e-11,
            "mpc_kinematic_error_mm": 0.0, "feasibility": 0.0,
            "phase": "FORWARD",
            "forward_advanced": True, "terminal_frame_current": True, "hold_accepted": True,
            "hold_converged": True, "hold_load_matched": True,
            "hold_displacement_matches_registered": True,
            "hold_history_admissible": True, "hold_bounds_mapping_ok": True,
            "hold_evidence_sha256": SHA_HOLD_EVID[cyc],
            "hold_donor_state_sha256": SHA_HOLD_DONOR[cyc],
            "hold_receiver_state_sha256": SHA_HOLD_RECEIVER[cyc],
            "terminal_inp": "synthetic://c%d.inp" % cyc, "terminal_npz": "synthetic://c%d.npz" % cyc,
            "terminal_inp_sha256": SHA_INP[cyc], "terminal_npz_sha256": SHA_NPZ[cyc],
            "terminal_step": cyc, "terminal_increment": 1,
            "donor_bundle": donor_of(cyc),
            "severance_rf_ratio": 0.9, "rf2_rp_kN": 10.0, "peak_rf_kN": 100.0,
            "topology": {"reaches_true_right_boundary": False, "bound_state_sha256": "B" * 64,
                         "manifold_boundary_loops_verified": True},
            "evidence": {"offline_synthetic": True}}


def good_hold(cyc):
    """Terminal HOLD-only stage record (synthetic)."""
    r = good(cyc)
    r["phase"] = "HOLD"
    r.pop("forward_advanced", None)
    r.pop("terminal_frame_current", None)
    return r


class SyntheticPhaseBackend(ce.ExecutionBackend):
    """Intercepted scheduler/Abaqus boundary for the derived phase plan. 0 PBS."""

    def __init__(self, hold_mutator=None, forward_mutator=None, prepare_mutator=None,
                 fail_submit_kind=None, fail_submit_key_contains=None,
                 datacheck_passed=True, solve_completed=True):
        self.calls = []
        self.submits = []
        self.attempts = []
        self.hold_mutator = hold_mutator
        self.forward_mutator = forward_mutator
        self.prepare_mutator = prepare_mutator
        self.fail_submit_kind = fail_submit_kind
        self.fail_submit_key_contains = fail_submit_key_contains
        self.datacheck_passed = datacheck_passed
        self.solve_completed = solve_completed

    def prepare(self, cyc, d_inp, d_npz):
        self.calls.append(("prepare", cyc, d_inp, d_npz))
        prepared = {
            "ok": True,
            "jobs": {
                ce.SLOT_HOLD_DC: "hold_dc_%d.json" % cyc,
                ce.SLOT_HOLD_SOLVE: "hold_solve_%d.json" % cyc,
                ce.SLOT_FORWARD_DC: "forward_dc_%d.json" % cyc,
                ce.SLOT_FORWARD_SOLVE: "forward_solve_%d.json" % cyc,
            },
            "solve_preconditions": {
                ce.SLOT_HOLD_SOLVE: preconditions(ce.PHASE_HOLD, cyc),
                ce.SLOT_FORWARD_SOLVE: preconditions(ce.PHASE_FORWARD, cyc),
            },
        }
        if self.prepare_mutator:
            self.prepare_mutator(prepared, cyc)
        return prepared

    def submit(self, m, k, kind):
        self.calls.append(("submit", k, kind))
        self.attempts.append((k, kind))
        if self.fail_submit_kind is not None and kind == self.fail_submit_kind:
            raise RuntimeError("connection lost after qsub")
        if self.fail_submit_key_contains and self.fail_submit_key_contains in k:
            raise RuntimeError("connection lost after qsub")
        self.submits.append((k, kind))
        return {"pbs_job_id": "J-%s" % k}

    def poll(self, job_id):
        self.calls.append(("poll", job_id))
        out = {"job_id": job_id, "job_state": "F"}
        if "HOLD_DC" in job_id or "FORWARD_DC" in job_id or "COMBINED_DC" in job_id:
            out["datacheck_passed"] = self.datacheck_passed
        else:
            out["solve_completed"] = self.solve_completed
        return out

    def harvest(self, job_id):
        self.calls.append(("harvest", job_id))
        cyc = int(job_id.split("-C")[1].split("-")[0])
        if "HOLD_SOLVE" in job_id:
            r = good_hold(cyc)
            if self.hold_mutator:
                self.hold_mutator(r, cyc)
            return r
        r = good(cyc)
        if self.forward_mutator:
            self.forward_mutator(r, cyc)
        return r


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v2_")

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def orch(self, env=None, backend=None, cycle_fn=None, root=None):
        return ce.Case3CampaignOrchestrator(env or ENV, backend, root or self.td, cycle_fn=cycle_fn)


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
        bad["max_total_pbs"] = 1
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)

    def test_hash_bound_immutable(self):
        e = ce.CampaignEnvelope(ENV)
        self.assertEqual(len(e.sha256()), 64)
        with self.assertRaises(TypeError):
            e["max_cycles"] = 99
        self.assertEqual(e.sha256(), ce.CampaignEnvelope(ENV).sha256())

    def test_placeholder_authorization_rejected_in_live_mode(self):  # A5-V2-12
        e = ce.CampaignEnvelope(dict(ENV, authorization_sha256="0" * 64))
        with self.assertRaises(ValueError):
            e.require_live_authorization()
        self.assertEqual(ce.CampaignEnvelope(ENV).require_live_authorization(), "3F" * 32)

    def test_phase_accounting_fields_required_and_uel_bound(self):  # ORCH42-09
        for field in ("hold_architecture", "hold_datacheck_required",
                      "forward_restart_datacheck_required", "max_hold_solves", "frozen_uel_sha256"):
            bad = dict(ENV)
            del bad[field]
            with self.assertRaises(ValueError):
                ce.CampaignEnvelope(bad)
        bad = dict(ENV)
        bad["frozen_uel_sha256"] = "1" * 64
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)
        bad = dict(ENV)
        bad["hold_datacheck_required"] = "true"
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(bad)


class TestBudget(Base):  # A5-02, phase-aware ORCH42-09
    def _backend(self):
        class B(ce.ExecutionBackend):
            def __init__(self):
                self.calls = []

            def submit(self, m, k, kind):
                self.calls.append((m, k, kind))
                return {"pbs_job_id": "J%d" % len(self.calls)}
        return B()

    def test_exact_budget_exhaustion(self):
        e = dict(ENV)
        e.update(max_cycles=1, max_datachecks=2, max_hold_solves=1,
                 max_forward_solves=1, max_total_pbs=4)
        o = self.orch(env=e, backend=self._backend())
        o.submit_once("K-HDC", "DATACHECK", "m0", phase=ce.PHASE_HOLD)
        o.submit_once("K-FDC", "DATACHECK", "m1", phase=ce.PHASE_FORWARD)
        o.submit_once("K-HS", "SOLVE", "m2", phase=ce.PHASE_HOLD,
                      preconditions=preconditions(ce.PHASE_HOLD))
        o.submit_once("K-FS", "SOLVE", "m3", phase=ce.PHASE_FORWARD,
                      preconditions=preconditions(ce.PHASE_FORWARD))
        with self.assertRaises(ValueError):
            o.submit_once("K7", "DATACHECK", "m7", phase=ce.PHASE_FORWARD)
        self.assertEqual(len(o.backend.calls), 4)
        self.assertEqual(o._budget()["total"], 4)

    def test_per_kind_caps(self):
        e = dict(ENV)
        e.update(max_cycles=1, max_datachecks=1, max_hold_solves=1,
                 max_forward_solves=1, max_total_pbs=3,
                 hold_datacheck_required=True, forward_restart_datacheck_required=False)
        o = self.orch(env=e, backend=self._backend())
        o.submit_once("D1", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        with self.assertRaises(ValueError):
            o.submit_once("D2", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        o.submit_once("S1", "SOLVE", "m", phase=ce.PHASE_HOLD,
                      preconditions=preconditions(ce.PHASE_HOLD))
        o.submit_once("S2", "SOLVE", "m", phase=ce.PHASE_FORWARD,
                      preconditions=preconditions(ce.PHASE_FORWARD))
        with self.assertRaises(ValueError):
            o.submit_once("S3", "SOLVE", "m", phase=ce.PHASE_FORWARD,
                          preconditions=preconditions(ce.PHASE_FORWARD))
        self.assertEqual(len(o.backend.calls), 3)
        b = o._budget()
        self.assertEqual((b["datachecks"], b["hold_solves"], b["forward_solves"]), (1, 1, 1))

    def test_abandoned_reservation_still_consumes_budget(self):  # A5-V2-07
        e = dict(ENV)
        e.update(max_cycles=1, max_datachecks=1, max_hold_solves=1,
                 max_forward_solves=1, max_total_pbs=3,
                 hold_datacheck_required=True, forward_restart_datacheck_required=False)

        class Amb(ce.ExecutionBackend):
            def submit(self, m, k, kind):
                raise RuntimeError("connection lost after qsub")
        o = self.orch(env=e, backend=Amb())
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        self.assertEqual(o.ledger.state_of("K"), "ABANDONED")
        self.assertEqual(o._budget()["total"], 1)
        with self.assertRaises(ValueError):
            o.submit_once("K2", "DATACHECK", "m", phase=ce.PHASE_HOLD)


class TestFailClosedGates(Base):  # A5-04, A5-V2-04/05, ORCH42-09
    def test_missing_and_nonfinite_rejected(self):
        env = ce.CampaignEnvelope(ENV)
        for mutate, cat in [
            (lambda r: r.pop("hold_force_diff_pct"), "FORCE_CONTINUITY_FAIL"),
            (lambda r: r.__setitem__("mech_residual_kN", float("nan")), "SOLVER_DIVERGENCE"),
            (lambda r: r.__setitem__("energy_ok", None), "ENERGY_CONTINUITY_FAIL"),
            (lambda r: r.__setitem__("no_healing_ok", False), "NO_HEALING_VIOLATION"),
            (lambda r: r.__setitem__("mesh_valid", None), "INVALID_RECEIVER_MESH"),
            (lambda r: r.pop("terminal_inp"), "MISSING_EXECUTION_EVIDENCE"),
            (lambda r: r.__setitem__("hold_accepted", False), "MISSING_EXECUTION_EVIDENCE"),
            (lambda r: r.pop("hold_evidence_sha256"), "HOLD_ACCEPTANCE_FAILED"),
        ]:
            rec = good(0); mutate(rec)
            issues = ce.evaluate_gates(rec, env)
            self.assertTrue(any(i["category"] == cat for i in issues), cat)

    def test_valid_record_passes(self):
        self.assertEqual(ce.evaluate_gates(good(0), ce.CampaignEnvelope(ENV)), [])

    def test_phase_specific_gates_fail_closed(self):  # A5-V2-04
        env = ce.CampaignEnvelope(ENV)
        r = good(0); r.pop("phase")
        self.assertTrue(any(i["category"] == "MISSING_EXECUTION_EVIDENCE" for i in ce.evaluate_gates(r, env)))
        r = good(0); r["phase"] = "MADE_UP_PHASE"
        self.assertTrue(any(i["category"] == "MISSING_EXECUTION_EVIDENCE" for i in ce.evaluate_gates(r, env)))
        r = good(0); r["phase"] = "FORWARD"; r.pop("terminal_frame_current", None)
        self.assertTrue(any("terminal_frame_current" in i["detail"] for i in ce.evaluate_gates(r, env)))
        r = good(0); r["phase"] = "HOLD"; r["hold_converged"] = False
        self.assertTrue(any("hold_converged" in i["detail"] for i in ce.evaluate_gates(r, env)))
        r = good(0); r["phase"] = "HOLD"; r["hold_history_admissible"] = False
        self.assertTrue(any("hold_history_admissible" in i["detail"] for i in ce.evaluate_gates(r, env)))

    def test_terminal_identity_hash_authenticated(self):  # A5-V2-05
        env = ce.CampaignEnvelope(ENV)
        r = good(0); r["terminal_inp_sha256"] = "0" * 64
        self.assertTrue(any(i["category"] == "UEL_OR_INPUT_IDENTITY" for i in ce.evaluate_gates(r, env)))
        r = good(0); r["terminal_inp_sha256"] = "not-a-hash"
        self.assertTrue(any(i["category"] == "UEL_OR_INPUT_IDENTITY" for i in ce.evaluate_gates(r, env)))
        r = good(0); r.pop("donor_bundle")
        self.assertTrue(any(i["category"] == "INCORRECT_DONOR_STATE" for i in ce.evaluate_gates(r, env)))
        r = good(0); r["donor_bundle"] = dict(r["donor_bundle"], inp_sha256=r["terminal_inp_sha256"])
        self.assertTrue(any("future-frame" in i["detail"] for i in ce.evaluate_gates(r, env)))

    def test_real_file_hash_mismatch_rejected(self):  # A5-V2-05
        p = os.path.join(self.td, "term.inp")
        with open(p, "w") as f:
            f.write("real content")
        r = good(0); r["terminal_inp"] = p; r["terminal_inp_sha256"] = "1" * 64
        issues = ce.evaluate_gates(r, ce.CampaignEnvelope(ENV))
        self.assertTrue(any(i["category"] == "UEL_OR_INPUT_IDENTITY" for i in issues))
        r["terminal_inp_sha256"] = ce.file_sha256(p)
        self.assertFalse(any(i["category"] == "UEL_OR_INPUT_IDENTITY" for i in ce.evaluate_gates(r, ce.CampaignEnvelope(ENV))))


class TestCheckpointAndSeverance(Base):  # A5-05, A5-08, A5-V2-10/11
    def test_rejected_cycle_is_not_accepted(self):
        def bad(cyc, donor):
            r = good(cyc); r["hold_force_diff_pct"] = 12.0; return r
        o = self.orch(cycle_fn=bad)
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertIsNone(o.ckpt.accepted())
        self.assertTrue(os.path.isfile(os.path.join(self.td, "CYCLE_00_REJECTED.json")))

    def test_severance_requires_force_and_connectivity(self):
        env = ce.CampaignEnvelope(ENV)
        r = good(0); r["severance_rf_ratio"] = 0.01
        ok, _ = ce.severance_verified(r, env)
        self.assertFalse(ok)  # topology not reached
        r["topology"] = dict(r["topology"], reaches_true_right_boundary=True)
        ok, _ = ce.severance_verified(r, env)
        self.assertTrue(ok)

    def test_severance_negative_ratio_and_bad_denominator(self):  # A5-V2-11
        env = ce.CampaignEnvelope(ENV)
        r = good(0); r["topology"] = dict(r["topology"], reaches_true_right_boundary=True)
        r["severance_rf_ratio"] = -0.01
        self.assertFalse(ce.severance_verified(r, env)[0])
        r["severance_rf_ratio"] = 0.01; r["peak_rf_kN"] = 0.0
        self.assertFalse(ce.severance_verified(r, env)[0])
        r["peak_rf_kN"] = 100.0; r.pop("rf2_rp_kN")
        self.assertFalse(ce.severance_verified(r, env)[0])
        r["rf2_rp_kN"] = 1.0
        self.assertTrue(ce.severance_verified(r, env)[0])

    def test_accepted_donor_promoted(self):
        seen = []
        def cyc_fn(c, d):
            seen.append(d)
            return good(c)
        o = self.orch(cycle_fn=cyc_fn)
        st, _ = o.run("init_inp")
        self.assertEqual(st["accepted_cycles"], 3)
        self.assertEqual(o.ckpt.accepted()["cycle"], 2)
        # A5-V2-06: the complete bundle is propagated, not a bare path
        self.assertEqual(seen[1]["inp_sha256"], SHA_INP[0])
        self.assertEqual(seen[1]["npz_sha256"], SHA_NPZ[0])

    def test_promotion_is_atomic_and_reconciled(self):  # A5-V2-10
        o = self.orch(cycle_fn=lambda c, d: good(c))
        o.run("init_inp")
        self.assertFalse(os.path.isfile(os.path.join(self.td, "PROMOTED_CYCLE.json")))
        acc = o.ckpt.accepted()
        self.assertIn("campaign_state", acc)
        self.assertEqual(acc["campaign_state"]["cycle"], acc["cycle"] + 1)
        # simulate a torn promotion: accepted pointer written, state stale, marker left behind
        stale = dict(o.ckpt.load_state(), cycle=0, accepted_cycles=0)
        o.ckpt.save_state(stale)
        o.ckpt._atomic(o.ckpt.promote_path, {"cycle": acc["cycle"]})
        st, action = o.ckpt.reconcile_promotion()
        self.assertEqual(action, "PROMOTION_COMPLETED_FROM_ACCEPTED")
        self.assertEqual(st["cycle"], 3)
        self.assertFalse(os.path.isfile(o.ckpt.promote_path))


class TestOnceOnly(Base):  # A5-07
    def test_duplicates_rejected(self):
        led = ce.CampaignLedger(os.path.join(self.td, "L.jsonl"))
        led.transition("K", "RESERVED", {"kind": "DATACHECK", "phase": "HOLD"})
        led.transition("K", "SUBMITTED", {"pbs_job_id": "J1", "kind": "DATACHECK", "phase": "HOLD"})
        with self.assertRaises(ValueError):
            led.transition("K", "SUBMITTED", {"pbs_job_id": "J2", "kind": "DATACHECK", "phase": "HOLD"})
        with self.assertRaises(ValueError):
            led.transition("NEW", "SUBMITTED")

    def test_unknown_job_id_rejected(self):
        class B(ce.ExecutionBackend):
            def submit(self, m, k, kind):
                return {"pbs_job_id": "UNKNOWN"}
        o = self.orch(backend=B())
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m", phase=ce.PHASE_HOLD)


class TestRecovery(Base):  # A5-06, A5-V2-08
    def test_interruption_then_resume_advances(self):
        calls = {"n": 0}
        def flaky(cyc, donor):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("scheduler lost")
            return good(cyc)
        o = self.orch(cycle_fn=flaky)
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        calls["n"] = 10
        o2 = self.orch(cycle_fn=flaky)
        st2, _ = o2.run("init_inp")
        self.assertGreater(st2["accepted_cycles"], st["accepted_cycles"], "resume must advance")

    def test_ambiguous_receipt_not_resubmitted(self):
        class B(ce.ExecutionBackend):
            def __init__(self):
                self.calls = 0

            def submit(self, m, k, kind):
                self.calls += 1
                raise RuntimeError("connection lost after qsub")
        o = self.orch(backend=B())
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        self.assertEqual(o.ledger.state_of("K"), "ABANDONED")
        with self.assertRaises(ValueError):
            o.submit_once("K", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        self.assertEqual(o.backend.calls, 1)

    def test_reconcile_polls_authenticated_job_without_resubmit(self):  # A5-V2-08
        class B(ce.ExecutionBackend):
            def __init__(self):
                self.submits = 0
                self.polls = []

            def submit(self, m, k, kind):
                self.submits += 1
                raise RuntimeError("connection lost after qsub")

            def poll(self, job_id):
                self.polls.append(job_id)
                return {"job_id": job_id, "job_state": "R"}
        b = B()
        o = self.orch(backend=b)
        with self.assertRaises(RuntimeError):
            o.submit_once("K", "DATACHECK", "m", phase=ce.PHASE_HOLD)
        # the owner establishes the authentic id from the scheduler, then reconciles (never resubmits)
        res = o.reconcile_job("K", b.poll, observed_job_id="12345.pbs")
        self.assertEqual(res["status"], "RECONCILED_SUBMITTED")
        self.assertEqual(o.ledger.state_of("K"), "SUBMITTED")
        self.assertEqual(b.submits, 1)  # never resubmitted
        self.assertEqual(b.polls, ["12345.pbs"])

    def test_reconcile_refuses_unknown_scheduler_state(self):  # A5-V2-08
        o = self.orch()
        o.ledger.transition("K", "RESERVED", {"kind": "SOLVE", "phase": ce.PHASE_HOLD, "pbs_job_id": "999.pbs"})
        o.ledger.transition("K", "ABANDONED", {"kind": "SOLVE", "phase": ce.PHASE_HOLD, "pbs_job_id": "999.pbs"})
        res = o.reconcile_job("K", lambda j: {"job_id": j, "job_state": "U"})
        self.assertEqual(res["status"], "AMBIGUOUS_NO_AUTHENTIC_SCHEDULER_STATE")
        self.assertEqual(o.ledger.state_of("K"), "ABANDONED")
        res = o.reconcile_job("K", lambda j: {"job_id": "other", "job_state": "R"})
        self.assertEqual(res["status"], "RECONCILIATION_IDENTITY_MISMATCH")


class TestSubmissionEvidence(Base):  # A5-V2-03, ORCH42-09
    def test_cycle_without_submission_evidence_rejected(self):
        o = self.orch(cycle_fn=lambda c, d: dict(good(c), evidence={}))
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertIsNone(o.ckpt.accepted())

    def test_declared_jobs_must_match_ledger(self):
        o = self.orch(cycle_fn=lambda c, d: dict(good(c), evidence={}, cycle_jobs={"fake-DC": "J1"}))
        st, _ = o.run("init_inp")
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        cats = [i["category"] for i in st["history"][0]["blocking"]]
        self.assertIn("DUPLICATE_SUBMISSION_RISK", cats)

    def test_derived_phase_slots_not_fixed_dc_solve(self):  # ORCH42-09
        o = self.orch(cycle_fn=lambda c, d: good(c))
        self.assertEqual([j["slot"] for j in o.env.cycle_job_plan()["jobs"]],
                         ["HOLD_DC", "HOLD_SOLVE", "FORWARD_DC", "FORWARD_SOLVE"])
        prefix = o.env.campaign_id + "-C00-"
        for slot, kind, phase in (("HOLD_DC", "DATACHECK", "HOLD"),
                                  ("HOLD_SOLVE", "SOLVE", "HOLD")):
            key = prefix + slot
            o.ledger.transition(key, "RESERVED", {"kind": kind, "phase": phase})
            o.ledger.transition(key, "SUBMITTED", {"pbs_job_id": "J-" + slot, "kind": kind, "phase": phase})
        rec = good(0)
        rec["evidence"] = {}
        rec["cycle_jobs"] = {prefix + "HOLD_DC": "J-HOLD_DC", prefix + "HOLD_SOLVE": "J-HOLD_SOLVE"}
        issues = o.verify_cycle_submission(0, rec)
        details = " ".join(i["detail"] for i in issues)
        self.assertIn("FORWARD_DC", details)
        self.assertIn("FORWARD_SOLVE", details)
        self.assertNotIn("no HOLD_DC", details)
        self.assertNotIn("no HOLD_SOLVE", details)


class TestDeadline(Base):  # A5-V2-09
    def test_deadline_from_envelope_and_persisted(self):
        o = self.orch(cycle_fn=lambda c, d: good(c))
        st = {"cycle": 0, "state": "INIT", "history": [], "accepted_cycles": 0,
              "campaign_started_utc": "2000-01-01T00:00:00Z"}
        o.ckpt.save_state(st)
        st2, _ = o.run("init_inp")
        self.assertEqual(st2["state"], "TERMINATED_DEADLINE")
        self.assertEqual(st2["terminal_reason"]["started"], "2000-01-01T00:00:00Z")
        self.assertEqual(st2["terminal_reason"]["deadline_s"], 96 * 3600.0)

    def test_restart_does_not_reset_start(self):
        o = self.orch(cycle_fn=lambda c, d: good(c))
        o.run("init_inp", max_cycles=1)
        started = o.ckpt.load_state()["campaign_started_utc"]
        o2 = self.orch(cycle_fn=lambda c, d: good(c))
        o2.run("init_inp", max_cycles=2)
        self.assertEqual(o2.ckpt.load_state()["campaign_started_utc"], started)


class TestBackendCycleWiring(Base):  # A5-V2-02/03, ORCH42-09
    def test_backend_cycle_submits_all_derived_slots_and_is_accepted(self):
        b = SyntheticPhaseBackend()
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st["accepted_cycles"], 1)
        slots = [k.split("-C00-")[1] for k, _ in b.submits]
        self.assertEqual(slots, ["HOLD_DC", "HOLD_SOLVE", "FORWARD_DC", "FORWARD_SOLVE"])
        budget = o._budget()
        self.assertEqual((budget["datachecks"], budget["hold_solves"], budget["forward_solves"], budget["total"]),
                         (2, 1, 1, 4))
        self.assertEqual(o.ckpt.accepted()["cycle"], 0)

    def test_backend_cycle_failed_datacheck_never_reaches_solve(self):  # fail-closed ordering
        b = SyntheticPhaseBackend(datacheck_passed=False)
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual([k.split("-C00-")[1] for k, _ in b.submits], ["HOLD_DC"])
        self.assertIsNone(o.ckpt.accepted())

    def test_backend_cycle_does_not_resubmit_after_ambiguous_dc(self):  # A5-V2-08
        b = SyntheticPhaseBackend(fail_submit_kind="DATACHECK")
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        # ambiguous submission is a recoverable BLOCKER, not a silent success or a replay
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        self.assertEqual(len(b.attempts), 1)
        dc_key = o.env.campaign_id + "-C00-HOLD_DC"
        self.assertEqual(o.ledger.state_of(dc_key), "ABANDONED")
        # resume with an authenticated observation reconciles instead of resubmitting
        b2 = SyntheticPhaseBackend()
        o2 = self.orch(backend=b2)
        self.assertEqual(o2.reconcile_job(dc_key, b2.poll, observed_job_id="J-DC")["status"],
                         "RECONCILED_SUBMITTED")
        self.assertEqual(b2.attempts, [])


class TestPhaseAccounting(Base):  # ORCH42-09
    def test_separate_plan_two_or_more_solves_and_datacheck_variants(self):
        p0 = ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, False, False)
        self.assertEqual([j["slot"] for j in p0["jobs"]], ["HOLD_SOLVE", "FORWARD_SOLVE"])
        self.assertEqual((p0["required_solve_launches"], p0["required_datachecks"], p0["required_total_jobs"]),
                         (2, 0, 2))
        p1 = ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, True, False)
        self.assertEqual([j["slot"] for j in p1["jobs"]],
                         ["HOLD_DC", "HOLD_SOLVE", "FORWARD_SOLVE"])
        self.assertEqual((p1["required_solve_launches"], p1["required_datachecks"], p1["required_total_jobs"]),
                         (2, 1, 3))
        p2 = ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, True, True)
        self.assertEqual([j["slot"] for j in p2["jobs"]],
                         ["HOLD_DC", "HOLD_SOLVE", "FORWARD_DC", "FORWARD_SOLVE"])
        self.assertEqual((p2["required_solve_launches"], p2["required_datachecks"], p2["required_total_jobs"]),
                         (2, 2, 4))
        p3 = ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, False, True)
        self.assertEqual([j["slot"] for j in p3["jobs"]],
                         ["HOLD_SOLVE", "FORWARD_DC", "FORWARD_SOLVE"])
        self.assertEqual((p3["required_solve_launches"], p3["required_datachecks"], p3["required_total_jobs"]),
                         (2, 1, 3))

    def test_datacheck_requirements_must_be_explicit_booleans(self):
        with self.assertRaises(ValueError):
            ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, None, False)
        with self.assertRaises(ValueError):
            ce.derive_cycle_job_plan(ce.HOLD_ARCH_SEPARATE, True, 1)
        with self.assertRaises(ValueError):
            ce.derive_cycle_job_plan("UNREGISTERED_ARCH", True, True)

    def test_combined_deck_requires_qualified_enforcement_predicate(self):
        with self.assertRaises(ValueError) as cm:
            ce.derive_cycle_job_plan(ce.HOLD_ARCH_COMBINED, True, False, None)
        self.assertIn("COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED", str(cm.exception))
        good_pred = {"qualified": True, "enforces_hold_acceptance_before_step2": True,
                     "mechanism_id": "SYNTHETIC_TEST_MECHANISM_ONLY",
                     "qualified_by": "SYNTHETIC_TEST_ONLY",
                     "evidence_sha256": "%064d" % 77}
        bad_preds = [
            dict(good_pred, qualified=False),
            dict(good_pred, enforces_hold_acceptance_before_step2=False),
            {k: v for k, v in good_pred.items() if k != "mechanism_id"},
            dict(good_pred, evidence_sha256="0" * 64),
        ]
        for p in bad_preds:
            with self.assertRaises(ValueError):
                ce.derive_cycle_job_plan(ce.HOLD_ARCH_COMBINED, True, False, p)
        plan = ce.derive_cycle_job_plan(ce.HOLD_ARCH_COMBINED, True, False, good_pred)
        self.assertEqual([j["slot"] for j in plan["jobs"]], ["COMBINED_DC", "COMBINED_SOLVE"])
        self.assertEqual((plan["required_solve_launches"], plan["required_hold_solves"],
                          plan["required_forward_solves"], plan["required_total_jobs"]), (1, 0, 1, 2))

    def test_envelope_rejects_under_budget_for_derived_jobs(self):
        for key, value, token in [
            ("max_hold_solves", 2, "INSUFFICIENT_HOLD_SOLVES"),
            ("max_forward_solves", 2, "INSUFFICIENT_FORWARD_SOLVES"),
            ("max_datachecks", 5, "INSUFFICIENT_DATACHECKS"),
            ("max_total_pbs", 11, "INSUFFICIENT_TOTAL"),
        ]:
            bad = dict(ENV); bad[key] = value
            with self.assertRaises(ValueError) as cm:
                ce.CampaignEnvelope(bad)
            self.assertIn(token, str(cm.exception))
        # The provisional 16/18-PBS "2 launches per cycle" envelope is NOT admissible.
        old = dict(ENV)
        old.update(max_cycles=8, max_datachecks=8, max_hold_solves=8,
                   max_forward_solves=8, max_total_pbs=16)
        with self.assertRaises(ValueError):
            ce.CampaignEnvelope(old)
        e = ce.CampaignEnvelope(ENV)
        req = e.required_jobs()
        self.assertEqual(req["derived_required_jobs"],
                         {"datachecks": 6, "hold_solves": 3, "forward_solves": 3, "total_pbs": 12})
        self.assertEqual(req["authorized_pbs"], 0)

    def test_combined_envelope_requires_qualified_predicate(self):
        base = dict(ENV)
        base.update(hold_architecture=ce.HOLD_ARCH_COMBINED, max_hold_solves=0,
                    max_datachecks=3, max_forward_solves=3, max_total_pbs=6)
        with self.assertRaises(ValueError) as cm:
            ce.CampaignEnvelope(base)
        self.assertIn("COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED", str(cm.exception))
        base["combined_hold_enforcement"] = {
            "qualified": True, "enforces_hold_acceptance_before_step2": True,
            "mechanism_id": "SYNTHETIC_TEST_MECHANISM_ONLY", "qualified_by": "SYNTHETIC_TEST_ONLY",
            "evidence_sha256": "%064d" % 77}
        e = ce.CampaignEnvelope(base)
        self.assertEqual([j["slot"] for j in e.cycle_job_plan()["jobs"]],
                         ["COMBINED_DC", "COMBINED_SOLVE"])

    def test_campaign_accounting_derived_and_not_authorization(self):
        a = ce.derive_campaign_accounting(8, ce.HOLD_ARCH_SEPARATE, False, False)
        b = ce.derive_campaign_accounting(8, ce.HOLD_ARCH_SEPARATE, True, False)
        c = ce.derive_campaign_accounting(8, ce.HOLD_ARCH_SEPARATE, True, True)
        self.assertEqual(a["derived_required_jobs"],
                         {"datachecks": 0, "hold_solves": 8, "forward_solves": 8, "total_pbs": 16})
        self.assertEqual(b["derived_required_jobs"],
                         {"datachecks": 8, "hold_solves": 8, "forward_solves": 8, "total_pbs": 24})
        self.assertEqual(c["derived_required_jobs"],
                         {"datachecks": 16, "hold_solves": 8, "forward_solves": 8, "total_pbs": 32})
        for r in (a, b, c):
            self.assertEqual(r["authorized_pbs"], 0)
            self.assertIn("NOT_AN_AUTHORIZATION", r["authorization"])
            self.assertNotEqual(r["derived_required_jobs"]["total_pbs"], 18)
        d = ce.derive_campaign_accounting(8, ce.HOLD_ARCH_SEPARATE, True, True,
                                          initial_jobs={"datachecks": 2, "hold_solves": 1, "forward_solves": 1})
        self.assertEqual(d["derived_required_jobs"]["total_pbs"], 36)


class TestHoldAcceptanceGate(Base):  # ORCH42-09
    def test_failing_hold_gate_blocks_forward(self):
        cases = [("hold_converged", False), ("hold_load_matched", False),
                 ("hold_displacement_matches_registered", False),
                 ("hold_force_diff_pct", 12.0), ("hold_history_admissible", False),
                 ("hold_evidence_sha256", "0" * 64)]
        for idx, (field, value) in enumerate(cases):
            root = os.path.join(self.td, "holdfail%d" % idx)
            def mut(r, cyc, f=field, v=value):
                r[f] = v
            b = SyntheticPhaseBackend(hold_mutator=mut)
            o = ce.Case3CampaignOrchestrator(ENV, b, root)
            st, _ = o.run("init_inp", max_cycles=1)
            self.assertEqual(st["state"], "TERMINATED_GATE_FAILED", field)
            self.assertIsNone(o.ckpt.accepted(), field)
            slots = [k.split("-C00-")[1] for k, _ in b.submits]
            self.assertEqual(slots, ["HOLD_DC", "HOLD_SOLVE"], field)
            self.assertNotIn("FORWARD_DC", slots)
            self.assertNotIn("FORWARD_SOLVE", slots)
            self.assertEqual(o._budget()["forward_solves"], 0, field)

    def test_accepted_hold_allows_forward_and_cycle_accepts(self):
        b = SyntheticPhaseBackend()
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st["accepted_cycles"], 1)
        self.assertEqual(o.ckpt.accepted()["cycle"], 0)
        slots = [k.split("-C00-")[1] for k, _ in b.submits]
        self.assertEqual(slots, ["HOLD_DC", "HOLD_SOLVE", "FORWARD_DC", "FORWARD_SOLVE"])

    def test_forward_solve_preconditions_require_hold_evidence(self):
        env = ce.CampaignEnvelope(ENV)
        base = {"decision_a_sha256": ENV["authorization_sha256"],
                "external_predecessor": valid_external_predecessor()}
        self.assertEqual(ce.evaluate_solve_preconditions(dict(base), env, ce.PHASE_HOLD), [])
        issues = ce.evaluate_solve_preconditions(dict(base), env, ce.PHASE_FORWARD)
        self.assertTrue(any(i["category"] == "HOLD_ACCEPTANCE_FAILED" for i in issues))
        p = dict(base); p["hold_acceptance"] = dict(hold_acceptance_evidence(0), hold_accepted=False)
        issues = ce.evaluate_solve_preconditions(p, env, ce.PHASE_FORWARD)
        self.assertTrue(any(i["category"] == "HOLD_ACCEPTANCE_FAILED" for i in issues))
        ha = hold_acceptance_evidence(0)
        ha["hold_receiver_state_sha256"] = ha["hold_donor_state_sha256"]
        p = dict(base); p["hold_acceptance"] = ha
        issues = ce.evaluate_solve_preconditions(p, env, ce.PHASE_FORWARD)
        self.assertTrue(any("must differ" in i["detail"] for i in issues))

    def test_missing_external_predecessor_blocks_solve(self):
        env = ce.CampaignEnvelope(ENV)
        base = {"decision_a_sha256": ENV["authorization_sha256"],
                "external_predecessor": valid_external_predecessor()}
        p = dict(base); p.pop("external_predecessor")
        issues = ce.evaluate_solve_preconditions(p, env, ce.PHASE_HOLD)
        self.assertTrue(any(i["category"] == "EXTERNAL_PREDECESSOR_BINDING_MISSING" for i in issues))
        for bad_ep in (valid_external_predecessor(uel_sha256="1" * 64),
                       valid_external_predecessor(max_submissions=2),
                       valid_external_predecessor(retry=True),
                       valid_external_predecessor(adapter="mode1-case3-methodc-v1")):
            p = dict(base); p["external_predecessor"] = bad_ep
            issues = ce.evaluate_solve_preconditions(p, env, ce.PHASE_HOLD)
            self.assertTrue(any(i["category"] == "EXTERNAL_PREDECESSOR_BINDING_MISSING" for i in issues))

        # Engine path: hold SOLVE without predecessor is never submitted.
        root1 = os.path.join(self.td, "no_pred_hold")
        def drop_hold(prep, cyc):
            del prep["solve_preconditions"][ce.SLOT_HOLD_SOLVE]["external_predecessor"]
        b1 = SyntheticPhaseBackend(prepare_mutator=drop_hold)
        o1 = ce.Case3CampaignOrchestrator(ENV, b1, root1)
        st1, _ = o1.run("init_inp", max_cycles=1)
        self.assertEqual(st1["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual([k.split("-C00-")[1] for k, _ in b1.submits], ["HOLD_DC"])
        cats = [i["category"] for i in st1["history"][0]["blocking"]]
        self.assertIn("EXTERNAL_PREDECESSOR_BINDING_MISSING", cats)

        # Engine path: hold accepted, but forward SOLVE has no predecessor -> forward blocked.
        root2 = os.path.join(self.td, "no_pred_forward")
        def drop_forward(prep, cyc):
            del prep["solve_preconditions"][ce.SLOT_FORWARD_SOLVE]["external_predecessor"]
        b2 = SyntheticPhaseBackend(prepare_mutator=drop_forward)
        o2 = ce.Case3CampaignOrchestrator(ENV, b2, root2)
        st2, _ = o2.run("init_inp", max_cycles=1)
        self.assertEqual(st2["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual([k.split("-C00-")[1] for k, _ in b2.submits],
                         ["HOLD_DC", "HOLD_SOLVE", "FORWARD_DC"])
        cats2 = [i["category"] for i in st2["history"][0]["blocking"]]
        self.assertIn("EXTERNAL_PREDECESSOR_BINDING_MISSING", cats2)
        self.assertIsNone(o2.ckpt.accepted())

    def test_missing_or_mismatched_decision_a_blocks_solve(self):
        env = ce.CampaignEnvelope(ENV)
        base = {"decision_a_sha256": ENV["authorization_sha256"],
                "external_predecessor": valid_external_predecessor()}
        p = dict(base); p.pop("decision_a_sha256")
        self.assertTrue(any(i["category"] == "DECISION_A_IDENTITY_MISSING"
                            for i in ce.evaluate_solve_preconditions(p, env, ce.PHASE_HOLD)))
        p = dict(base); p["decision_a_sha256"] = "0" * 64
        self.assertTrue(any(i["category"] == "DECISION_A_IDENTITY_MISSING"
                            for i in ce.evaluate_solve_preconditions(p, env, ce.PHASE_HOLD)))
        p = dict(base); p["decision_a_sha256"] = "5A" * 32
        self.assertTrue(any(i["category"] == "DECISION_A_IDENTITY_MISSING"
                            for i in ce.evaluate_solve_preconditions(p, env, ce.PHASE_HOLD)))

    def test_consumed_allowance_blocks_solve(self):
        e = dict(ENV)
        e.update(max_cycles=1, max_datachecks=1, max_hold_solves=1,
                 max_forward_solves=1, max_total_pbs=3,
                 hold_datacheck_required=True, forward_restart_datacheck_required=False)
        b = SyntheticPhaseBackend()
        o = self.orch(env=e, backend=b)
        o.submit_once("K-H", "SOLVE", "m", phase=ce.PHASE_HOLD,
                      preconditions=preconditions(ce.PHASE_HOLD))
        o.submit_once("K-F", "SOLVE", "m", phase=ce.PHASE_FORWARD,
                      preconditions=preconditions(ce.PHASE_FORWARD))
        self.assertEqual(o._budget()["forward_solves"], 1)
        with self.assertRaises(ValueError) as cm:
            o.submit_once("K-F2", "SOLVE", "m", phase=ce.PHASE_FORWARD,
                          preconditions=preconditions(ce.PHASE_FORWARD))
        self.assertIn("BUDGET_EXHAUSTED_SOLVE", str(cm.exception))
        with self.assertRaises(ValueError) as cm:
            o.submit_once("K-H2", "SOLVE", "m", phase=ce.PHASE_HOLD,
                          preconditions=preconditions(ce.PHASE_HOLD))
        self.assertIn("BUDGET_EXHAUSTED_HOLD_SOLVE", str(cm.exception))
        self.assertEqual(len(b.submits), 2)

    def test_no_automatic_retries_on_hold_failure(self):
        b = SyntheticPhaseBackend(hold_mutator=lambda r, cyc: r.update(hold_converged=False))
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st["state"], "TERMINATED_GATE_FAILED")
        slots = [k.split("-C00-")[1] for k, _ in b.submits]
        self.assertEqual(slots, ["HOLD_DC", "HOLD_SOLVE"])
        n = len(b.attempts)
        # Re-invoking the same orchestrator is terminal: zero additional submissions.
        st2, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st2["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual(len(b.attempts), n)
        # A fresh orchestrator reading the terminal checkpoint also submits nothing.
        o2 = self.orch(backend=b)
        st3, _ = o2.run("init_inp", max_cycles=1)
        self.assertEqual(st3["state"], "TERMINATED_GATE_FAILED")
        self.assertEqual(len(b.attempts), n)

    def test_ambiguous_hold_submission_is_not_retried(self):
        b = SyntheticPhaseBackend(fail_submit_key_contains="HOLD_SOLVE")
        o = self.orch(backend=b)
        st, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st["state"], "TERMINATED_BLOCKER")
        hold_solve_key = o.env.campaign_id + "-C00-HOLD_SOLVE"
        self.assertEqual(o.ledger.state_of(hold_solve_key), "ABANDONED")
        attempts_after_first = len([1 for k, _ in b.attempts if "HOLD_SOLVE" in k])
        self.assertEqual(attempts_after_first, 1)
        # Resume reconciles rather than resubmitting: the ambiguous job stays consumed.
        st2, _ = o.run("init_inp", max_cycles=1)
        self.assertEqual(st2["state"], "TERMINATED_GATE_FAILED")
        attempts_after_resume = len([1 for k, _ in b.attempts if "HOLD_SOLVE" in k])
        self.assertEqual(attempts_after_resume, 1)
        self.assertIsNone(o.ckpt.accepted())


if __name__ == "__main__":
    unittest.main(verbosity=2)
