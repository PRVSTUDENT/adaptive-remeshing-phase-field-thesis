"""Agent 5 v6/v7 offline qualification: staged backend, receipts, snapshot, fail-closed.

Operations:
  * A5_CASE3_STAGED_BACKEND_INTEGRATION_V6 (P1). 0 PBS; no SSH; no solver.
  * A5_CASE3_RC03_V3_STAGED_CONTRACT_INTEGRATION_V7 (HND-C22R-ORCH51-20261215-001,
    ORCH51-A5-01): recognizes the NEW RC-03 hardened experimental identity
    735722C8 (supersedes C1364CE1), the per-stage authenticated mode descriptor
    cb_exec_mode_v2.txt, the snapshot-v2/receipt-v2 publication contract with
    BOTH external sha256 values bound, and the four pinned Agent 6 V3 ALT-A1
    stage manifests.  physical_release_authorized stays false everywhere.

Covers the fail-closed classes required by ORCH47 / ORCH51:
  * missing committed history
  * incorrect oldjob / restart linkage
  * corrupted snapshots (v2 layout; v1 refused)
  * stale or failed hold receipts
  * mismatched / superseded experimental UEL identities
  * invalid restart increments
  * ambiguous submission receipts
  * duplicate execution attempts
  * missing / malformed / contradictory mode descriptors
  * FRESH / RESTART stage mapping
  * snapshot-v2 / receipt-v2 binding and manifest pins
  * explicit versioned supersession requirement (no silent byte changes)

Synthetic fixtures are explicitly labelled; real committed artifacts (frozen UEL
CE8D5EDC, RC-03 experimental identity 735722C8, C07 deck, Agent 6 V3 records and
previews) are authenticated by exact bytes.  This file was explicitly updated for
the RC-03 v3 identity supersession (C1364CE1 -> 735722C8, snapshot v1 -> v2).
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import campaign_engine as ce  # noqa: E402
import case3_backend as cb  # noqa: E402
import staged_phase_machine as spm  # noqa: E402
import state_abi as abi  # noqa: E402

REAL_REPO = cb.REPO_ROOT

ENV = {
    "campaign_id": "C3-A5-V6-SYNTH", "authorization_sha256": "3F" * 32,
    "offline_synthetic": True,
    "max_cycles": 1, "max_datachecks": 2, "max_hold_solves": 1, "max_forward_solves": 1,
    "max_total_pbs": 4,
    "per_job_cpus": 1, "per_job_memory_gb": 16, "per_job_walltime_hours": 8,
    "overall_campaign_walltime_hours": 96, "hold_force_rel_pct_max": 5.0,
    "severance_rf_ratio": 0.05,
    "residual_mech_kN": 1e-7, "residual_stationarity_kNmm": 1e-6,
    "residual_projection_kNmm": 1e-6, "mpc_kinematic_error_mm": 1e-12,
    "damage_feasibility_tol": 1e-7, "no_healing_max": -1e-7,
    "hold_architecture": ce.HOLD_ARCH_SEPARATE,
    "hold_datacheck_required": True,
    "forward_restart_datacheck_required": True,
    "frozen_uel_sha256": ce.FROZEN_UEL_SHA256,
}

RESTORE_LINE = ("A6-RESTORE: accepted committed snapshot authenticated, records= 2 "
                "step= 1 inc= 7 t= 5.0000E-01 digest= 0011223344556677")


def sha(path):
    return cb.file_sha256(path)


# ---------------------------------------------------------------------------
# Real committed artifact identities
# ---------------------------------------------------------------------------
class TestStagedArtifactsAndDecision(unittest.TestCase):
    def test_experimental_restart_uel_identity_and_source_contract(self):
        # UPDATED for RC-03 v3: the experimental identity is superseded from
        # C1364CE1 to 735722C8 (Agent 6 V3 freeze record sha 9043A8F3).
        path = os.path.join(REAL_REPO, spm.EXPERIMENTAL_RESTART_UEL_REL)
        if not os.path.isfile(path):
            self.skipTest("RC-03 experimental restart-aware variant not present")
        src = spm.verify_restart_variant_source(path)
        self.assertTrue(src["verified"], src["failed_checks"])
        self.assertEqual(src["sha256"], spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(src["sha256"],
                         "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1")
        self.assertEqual(src["identity_classification"], "CURRENT_EXPERIMENTAL_RC03_V3")
        by_id = {c["id"]: c for c in src["checks"]}
        for cid in ("MODE_DESCRIPTOR_FILENAME_CONTRACT", "MODE_DESCRIPTOR_MAGIC_CONTRACT",
                    "MODE_AUTHENTICATED_MESSAGE",
                    "MODE_DESCRIPTOR_FAIL_CLOSED_MESSAGE",
                    "SNAPSHOT_FILENAME_CONTRACT", "SNAPSHOT_MAGIC_CONTRACT",
                    "SNAPSHOT_TRAILER_CONTRACT",
                    "SNAPSHOT_WRITE_AT_LOP6", "RESTORE_AT_LOP4",
                    "RESTORE_AUTHENTICATED_MESSAGE", "SNAPSHOT_WRITTEN_MESSAGE",
                    "RECEIPT_MANIFEST_FILENAME_CONTRACT",
                    "RECEIPT_MANIFEST_MAGIC_CONTRACT", "RECEIPT_FINALISED_SENTINEL",
                    "FATAL_ABORT_MESSAGE", "FAIL_CLOSED_UEL_XIT", "IMIX8_MIXING_STEP",
                    "LRESTART_NOT_A_RESTART_INDICATOR"):
            self.assertTrue(by_id[cid]["ok"], cid)
        self.assertFalse(src["production_replacement_authorized"])
        self.assertFalse(src["physical_release_authorized"])
        self.assertIn("EXPERIMENTAL_CANDIDATE", src["qualification_status"])
        self.assertEqual(src["identity_version"], "RC03_V3")
        # the superseded C1364CE1 source is byte-preserved but MUST NOT RUN
        sup = os.path.join(REAL_REPO, spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL)
        if os.path.isfile(sup):
            sup_src = spm.verify_restart_variant_source(sup)
            self.assertEqual(sup_src["sha256"],
                             spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
            self.assertFalse(sup_src["verified"])
            self.assertIn("EXPERIMENTAL_UEL_HASH_IDENTITY", sup_src["failed_checks"])
            self.assertEqual(sup_src["identity_classification"],
                             "SUPERSEDED_HISTORY_MUST_NOT_RUN")

    def test_frozen_uel_has_no_snapshot_writer(self):
        path = os.path.join(REAL_REPO, cb.FROZEN_UEL_REL)
        if not os.path.isfile(path):
            self.skipTest("frozen UEL not present")
        ok, detail = spm.frozen_uel_has_snapshot_writer(path)
        self.assertTrue(ok, detail)
        self.assertNotIn(spm.FROZEN_UEL_SHA256, spm.SNAPSHOT_CAPABLE_UFEL_IDENTITIES)

    def test_forward_restart_deck_reproduces_agent6_preview(self):
        src = os.path.join(REAL_REPO, abi.C07_DECK_REL_PATH)
        if not os.path.isfile(src):
            self.skipTest("C07 deck not present")
        td = tempfile.mkdtemp(prefix="a5v6_")
        try:
            out = os.path.join(td, "PK_METHOD_C_CASE3_CYCLE7_FORWARD_RESTART.inp")
            info = cb.build_forward_restart_deck(
                src, out, restart_read_step=1,
                expected_sha256=cb.C07_FORWARD_RESTART_PREVIEW_SHA256)
            self.assertEqual(info["sha256"], cb.C07_FORWARD_RESTART_PREVIEW_SHA256)
            self.assertEqual(info["bytes"], 485)
            self.assertEqual(info["lines"], 20)
            self.assertEqual(len(info["stripped_recovered_stress_indicators"]), 1)
            parsed = cb.parse_forward_restart_deck(out)
            self.assertEqual(parsed["restart_read_step"], 1)
            self.assertEqual(parsed["inc_max"], 5000)
            self.assertFalse(parsed["has_model_data"])
            self.assertFalse(parsed["miseseri_present"])
            with open(out, "r", encoding="utf-8") as f:
                txt = f.read()
            self.assertIn("*RESTART, READ, STEP=1", txt)
            self.assertIn("S, EVOL, SDV", txt)
            self.assertNotIn("MISESERI", txt)
            self.assertNotIn("*INITIAL CONDITIONS", txt)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_hold_only_deck_transform_reproduces_agent6_artifacts(self):
        src = os.path.join(REAL_REPO, abi.C07_DECK_REL_PATH)
        if not os.path.isfile(src):
            self.skipTest("C07 deck not present")
        td = tempfile.mkdtemp(prefix="a5v6_")
        try:
            # Agent 6 proposal preview (FREQUENCY=0 form)
            out = os.path.join(td, "HOLD_ONLY_FREQ0.inp")
            info = cb.build_hold_only_deck(src, out)
            self.assertEqual(info["sha256"], cb.C07_HOLD_ONLY_PROPOSAL_PREVIEW_SHA256)
            # Agent 6 final committed artifact (FREQUENCY=1 form)
            out1 = os.path.join(td, "HOLD_ONLY_FREQ1.inp")
            info1 = cb.build_hold_only_deck(src, out1,
                                            restart_line="*RESTART, WRITE, FREQUENCY=1")
            self.assertEqual(info1["sha256"], cb.C07_HOLD_ONLY_FINAL_ARTIFACT_SHA256)
            # and the committed Agent 6 artifact matches byte for byte
            a6 = os.path.join(REAL_REPO, "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
                                         "hold_only_deck/"
                                         "PK_METHOD_C_CASE3_CYCLE7_HOLD_ONLY.inp")
            if os.path.isfile(a6):
                self.assertEqual(sha(a6), info1["sha256"])
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_architecture_decision_is_orch47_consistent(self):
        rec = cb.architecture_decision_record()
        self.assertEqual(rec["preferred_route"], ce.HOLD_ARCH_SEPARATE)
        self.assertEqual(rec["preferred_staged_configuration"], spm.CONFIG_FROZEN_HOLD)
        self.assertEqual(rec["isolated_alternative_configuration"],
                         spm.CONFIG_EXPERIMENTAL_HOLD)
        self.assertIn("NOT_GOVERNING", rec["combined_in_process_gate"])
        self.assertIn("NOT_ASSUMED", rec["frozen_uel_restart_compatibility"])
        self.assertFalse(rec["production_uel_replacement_authorized"])
        self.assertEqual(rec["pbs_authorized"], 0)
        self.assertEqual(rec["pbs_consumed"], 0)
        # the separated route is still gated under the frozen UEL
        issues = ce.evaluate_architecture_feasibility({"hold_architecture": ce.HOLD_ARCH_SEPARATE,
                                                       "frozen_uel_sha256": ce.FROZEN_UEL_SHA256})
        self.assertTrue(issues)
        self.assertEqual(issues[0]["category"], ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        # the combined in-process gate is refused outright by the staged machine
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.refuse_combined_architecture(ce.HOLD_ARCH_COMBINED)
        self.assertEqual(cm.exception.category, spm.CAT_COMBINED_NOT_GOVERNING)

    def test_forward_restart_input_reproduces_agent6_v2_pin(self):
        src = os.path.join(REAL_REPO, abi.C07_DECK_REL_PATH)
        if not os.path.isfile(src):
            self.skipTest("C07 deck not present")
        td = tempfile.mkdtemp(prefix="a5v6_")
        try:
            out = os.path.join(td, "FORWARD_RESTART_A6V2.inp")
            info = cb.build_forward_restart_deck(
                src, out, restart_read_step=1, title=cb.A6_V2_FORWARD_RESTART_TITLE)
            self.assertEqual(info["sha256"], cb.A6_V2_FORWARD_RESTART_INPUT_SHA256)
            self.assertEqual(info["bytes"], 474)
            self.assertEqual(info["lines"], 20)
            parsed = cb.parse_forward_restart_deck(out)
            self.assertEqual(parsed["restart_read_step"], 1)
            self.assertEqual(parsed["inc_max"], 5000)
            self.assertFalse(parsed["has_model_data"])
            self.assertFalse(parsed["miseseri_present"])
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_agent6_v2_stage_packages_agree_with_staged_identities(self):
        # UPDATED for RC-03 v3: the rejected V2 packages pin the SUPERSEDED
        # C1364CE1 identity and are preserved byte-for-byte (MUST NOT RUN); the
        # selected V3 ALT-A1 package pins the CURRENT 735722C8 identity in all
        # four stage manifests (index sha 7FE3A0B6).
        base = os.path.join(
            REAL_REPO,
            "models/pandey_kumar_mode1/329_agent6_c00_pipeline")
        v2 = os.path.join(base, "A6_QUAL_V1_STAGE_MANIFESTS_V2")
        alt = os.path.join(base, "A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1")
        if os.path.isdir(v2) and os.path.isdir(alt):
            # V2 packages: frozen in the ORCH47 package, C1364CE1 in the
            # isolated ALT-A1 alternative -> both superseded history now
            with open(os.path.join(v2, "STAGE2_HOLD_SOLVE_MANIFEST.json"), "r",
                      encoding="utf-8") as f:
                m2 = json.load(f)
            self.assertEqual(m2["input_identity"]["frozen_production_uel"]["sha256"],
                             spm.FROZEN_UEL_SHA256)
            with open(os.path.join(alt, "STAGE2_HOLD_SOLVE_MANIFEST.json"), "r",
                      encoding="utf-8") as f:
                a2 = json.load(f)
            self.assertEqual(a2["input_identity"]["hold_uel"]["sha256"],
                             spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
            self.assertEqual(spm.classify_experimental_identity(
                a2["input_identity"]["hold_uel"]["sha256"]),
                "SUPERSEDED_HISTORY_MUST_NOT_RUN")
            for pkg in (v2, alt):
                for name in ("STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
                             "STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json"):
                    with open(os.path.join(pkg, name), "r", encoding="utf-8") as f:
                        m = json.load(f)
                    ii = m["input_identity"]
                    self.assertEqual(ii["forward_input"]["sha256"],
                                     cb.A6_V2_FORWARD_RESTART_INPUT_SHA256, name)
                    self.assertEqual(ii["forward_uel"]["sha256"],
                                     spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
                                     name)
                    self.assertFalse(
                        m["authorization"]["production_uel_replacement_authorized"])
                    self.assertEqual(m["authorization"]["new_pbs_launches_authorized"], 0)
                    self.assertEqual(m["zero_retries"]["automatic_retries"], 0)
            self.assertEqual(a2["alternative"]["alternative_id"],
                             "ALT-A1_SINGLE_EXPERIMENTAL_IDENTITY_HOLD_AND_FORWARD")
            self.assertIn("NOT_AUTHORIZED", a2["alternative"]["status"])
        # --- the selected V3 ALT-A1 package (RC-03 hardened identity) --------
        v3_dir = os.path.join(base, "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1")
        if not os.path.isdir(v3_dir):
            self.skipTest("Agent 6 V3 ALT-A1 stage manifests not present")
        verified = spm.verify_rc03_stage_manifest_package(REAL_REPO)
        self.assertTrue(verified["verified"])
        self.assertEqual(verified["index_sha256"],
                         "7FE3A0B689B2B1B19D1B07FEFC788F64459103D7418B3C4BDCFF76B3021407C5")
        self.assertFalse(verified["physical_release_authorized"])
        self.assertFalse(verified["production_uel_replacement_authorized"])
        self.assertEqual(verified["experimental_uel_sha256"],
                         spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        for pin in spm.RC03_STAGE_MANIFEST_PINS:
            with open(os.path.join(v3_dir, pin["file"]), "r", encoding="utf-8") as f:
                m = json.load(f)
            self.assertEqual(m["experimental_identity"]["sha256"],
                             "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1")
            self.assertEqual(m["experimental_identity"]["supersedes"]["sha256"],
                             spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
            self.assertEqual(m["resources"]["ncpus"], 1)
            self.assertEqual(m["resources"]["memory_gb_max"], 16)
            self.assertEqual(m["resources"]["walltime"], pin["walltime"])
            self.assertEqual(m["authorization"]["new_pbs_launches_authorized"], 0)
            self.assertFalse(m["authorization"]["production_uel_replacement_authorized"])
            self.assertEqual(m["zero_retries"]["automatic_retries"], 0)
            self.assertEqual(m["execution_mode_contract"]["required_content"],
                             pin["required_descriptor_lines"])
            # the staged identity resolution agrees with every stage manifest
            self.assertEqual(m["experimental_identity"]["sha256"],
                             spm.uel_identity_for_stage(
                                 pin["stage"], spm.CONFIG_EXPERIMENTAL_HOLD)[0])
            # the six required descriptor lines parse to the pinned contract
            lines = list(pin["required_descriptor_lines"])
            if lines[5].startswith("pred_dir=SAME"):
                lines[5] = "pred_dir=SAME"
            desc_text = "\n".join(lines) + "\n"
            parsed = spm.parse_exec_mode_descriptor_text(desc_text)
            self.assertEqual(parsed["mode"], pin["mode"])
            self.assertEqual(parsed["job"], pin["job_name"])
            self.assertEqual(parsed["pred"], pin["pred"])
            self.assertEqual(parsed["nphys"], 16335)
            self.assertEqual(parsed["pred_dir"],
                             "SAME" if pin["pred_dir"].startswith("SAME")
                             else pin["pred_dir"])
        self.assertEqual(
            [p["walltime"] for p in spm.RC03_STAGE_MANIFEST_PINS],
            ["00:30:00", "04:00:00", "00:30:00", "06:00:00"])

    def test_fail_closed_categories_registered(self):
        required = (
            spm.CAT_MISSING_COMMITTED_HISTORY, spm.CAT_CORRUPTED_SNAPSHOT,
            spm.CAT_STALE_HOLD_RECEIPT, spm.CAT_FAILED_HOLD_RECEIPT,
            spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, spm.CAT_INCORRECT_OLDJOB,
            spm.CAT_INVALID_RESTART_INCREMENT, spm.CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
            spm.CAT_DUPLICATE_EXECUTION_ATTEMPT, spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED,
        )
        for cat in required:
            self.assertIn(cat, spm.STAGED_BLOCKING_CATEGORIES)

    def test_stage_uel_identity_resolution(self):
        self.assertEqual(
            spm.uel_identity_for_stage(spm.STAGE_HOLD_DC)[0], ce.FROZEN_UEL_SHA256)
        self.assertEqual(
            spm.uel_identity_for_stage(spm.STAGE_HOLD_SOLVE)[0], ce.FROZEN_UEL_SHA256)
        self.assertEqual(
            spm.uel_identity_for_stage(spm.STAGE_FORWARD_DC)[0],
            spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(
            spm.uel_identity_for_stage(spm.STAGE_FORWARD_SOLVE)[0],
            spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(
            spm.uel_identity_for_stage(spm.STAGE_HOLD_SOLVE, spm.CONFIG_EXPERIMENTAL_HOLD)[0],
            spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(spm.uel_identity_for_stage(spm.STAGE_HOLD_GATE), (None, None))
        self.assertFalse(spm.stage_is_snapshot_capable(spm.STAGE_HOLD_SOLVE))
        self.assertTrue(spm.stage_is_snapshot_capable(spm.STAGE_HOLD_SOLVE,
                                                      spm.CONFIG_EXPERIMENTAL_HOLD))
        with self.assertRaises(spm.StagedPhaseError):
            spm.uel_identity_for_stage("UNREGISTERED")


# ---------------------------------------------------------------------------
# State machine (pure)
# ---------------------------------------------------------------------------
class TestStagedStateMachine(unittest.TestCase):
    def machine(self, conf=spm.CONFIG_FROZEN_HOLD):
        return spm.StagedCycleMachine("C3-TEST", 0, conf)

    def test_stage_order_and_forward_refusal(self):
        m = self.machine()
        self.assertEqual(m.current_stage(), spm.STAGE_HOLD_DC)
        # forward cannot start before the hold gate is accepted
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.transition(spm.STAGE_FORWARD_DC, spm.STAGE_STATE_PREPARED)
        self.assertEqual(cm.exception.category, spm.CAT_UNREGISTERED_STAGE)
        self.assertFalse(m.forward_authorized_state())
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.transition(spm.STAGE_HOLD_GATE, spm.STAGE_STATE_ACCEPTED)
        self.assertEqual(cm.exception.category, spm.CAT_UNREGISTERED_STAGE)
        # walk the legal hold chain
        for st in (spm.STAGE_HOLD_DC, spm.STAGE_HOLD_SOLVE):
            m.transition(st, spm.STAGE_STATE_PREPARED)
            m.transition(st, spm.STAGE_STATE_SUBMITTED)
            m.transition(st, spm.STAGE_STATE_COMPLETED)
            m.transition(st, spm.STAGE_STATE_ACCEPTED)
        self.assertEqual(m.current_stage(), spm.STAGE_HOLD_GATE)
        self.assertFalse(m.forward_authorized_state())
        # still refused: the gate receipt has not been bound
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.transition(spm.STAGE_FORWARD_DC, spm.STAGE_STATE_PREPARED)
        self.assertEqual(cm.exception.category, spm.CAT_UNREGISTERED_STAGE)

    def test_forward_preparation_requires_bound_receipt(self):
        m = self.machine()
        for st in (spm.STAGE_HOLD_DC, spm.STAGE_HOLD_SOLVE):
            m.transition(st, spm.STAGE_STATE_PREPARED)
            m.transition(st, spm.STAGE_STATE_SUBMITTED)
            m.transition(st, spm.STAGE_STATE_COMPLETED)
            m.transition(st, spm.STAGE_STATE_ACCEPTED)
        receipt = spm.finalize({"record": spm.RECORD_HOLD_ACCEPTANCE, "gate_status": "PASS"})
        m.accept_hold_receipt(receipt)
        self.assertTrue(m.forward_authorized_state())
        self.assertEqual(m.current_stage(), spm.STAGE_FORWARD_DC)
        m.transition(spm.STAGE_FORWARD_DC, spm.STAGE_STATE_PREPARED)
        self.assertEqual(m.state[spm.STAGE_FORWARD_DC], spm.STAGE_STATE_PREPARED)
        # a second binding of a hold receipt is a duplicate transition
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.accept_hold_receipt(receipt)
        self.assertEqual(cm.exception.category, spm.CAT_DUPLICATE_EXECUTION_ATTEMPT)
        # forged receipt (broken self-hash) is rejected
        m2 = self.machine()
        bad = dict(receipt)
        bad["gate_status"] = "FAIL"
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m2.accept_hold_receipt(bad)
        self.assertEqual(cm.exception.category, spm.CAT_FAILED_HOLD_RECEIPT)

    def test_duplicate_execution_attempt_refused(self):
        m = self.machine()
        self.assertEqual(m.record_attempt(spm.STAGE_HOLD_DC), 1)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.record_attempt(spm.STAGE_HOLD_DC)
        self.assertEqual(cm.exception.category, spm.CAT_DUPLICATE_EXECUTION_ATTEMPT)
        with self.assertRaises(spm.StagedPhaseError):
            m.record_attempt(spm.STAGE_HOLD_GATE)

    def test_receipt_replay_detection(self):
        m = self.machine()
        self.assertTrue(m.check_receipt_replay("AB" * 32, ()))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            m.check_receipt_replay("ab" * 32, ["AB" * 32])
        self.assertEqual(cm.exception.category, spm.CAT_STALE_HOLD_RECEIPT)

    def test_submission_receipt_validation(self):
        self.assertEqual(spm.validate_submission_receipt({"pbs_job_id": "1428732.mmaster02"}),
                         "1428732.mmaster02")
        for bad in (None, {}, {"pbs_job_id": ""}, {"pbs_job_id": "UNKNOWN"},
                    {"pbs_job_id": "  "}, {"pbs_job_id": "UNKNOWN"}, "1428732"):
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.validate_submission_receipt(bad)
            self.assertEqual(cm.exception.category, spm.CAT_AMBIGUOUS_SUBMISSION_RECEIPT)


# ---------------------------------------------------------------------------
# Committed-state snapshot model (file level, fail-closed)
# ---------------------------------------------------------------------------
class TestSnapshotFileModel(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v6_snap_")
        self.path = os.path.join(self.td, spm.SNAPSHOT_FILENAME)

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def write(self, **kw):
        args = dict(step=1, increment=7, d_values=[0.35, 0.70],
                    h_gp=[[1.1, 2.5], [1.2, 2.5], [1.3, 2.5], [1.4, 2.5]],
                    e_frac=[0.01, 0.02], e_elas=[0.3, 0.4], psi_f=[0.1, 0.2],
                    psi_e=[0.05, 0.06], etype=[1, 3], cdig=[11, 22], terminal_time=0.5)
        args.update(kw)
        return spm.write_committed_state_snapshot_file(self.path, **args)

    def test_roundtrip_and_digest(self):
        info = self.write()
        parsed = spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["magic"], spm.SNAPSHOT_MAGIC)
        self.assertEqual(parsed["version"], spm.SNAPSHOT_VERSION)
        self.assertEqual(parsed["record_count"], 2)
        self.assertEqual(parsed["step"], 1)
        self.assertEqual(parsed["increment"], 7)
        self.assertEqual(parsed["digest_hex"], info["digest_hex"])
        self.assertEqual(len(parsed["digest_hex"]), 16)
        self.assertEqual(parsed["etype_counts"], {"1": 1, "3": 1})
        self.assertEqual(parsed["damage_range"], [0.35, 0.70])

    def test_missing_and_empty_snapshot(self):
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path)
        self.assertEqual(cm.exception.category, spm.CAT_MISSING_COMMITTED_HISTORY)
        open(self.path, "wb").close()
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path)
        self.assertEqual(cm.exception.category, spm.CAT_MISSING_COMMITTED_HISTORY)

    def test_truncated_snapshot_rejected(self):
        self.write()
        with open(self.path, "rb") as f:
            raw = f.read()
        with open(self.path, "wb") as f:
            f.write(raw[:len(raw) // 2])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)

    def test_wrong_magic_and_version_rejected(self):
        self.write()
        with open(self.path, "rb") as f:
            raw = bytearray(f.read())
        raw[4:6] = b"XX"  # corrupt MAGIC
        with open(self.path, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("magic", cm.exception.detail)
        self.write()
        with open(self.path, "rb") as f:
            raw = bytearray(f.read())
        raw[20] = 9  # version int32 low byte
        with open(self.path, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("version", cm.exception.detail)

    def test_record_count_mismatch_rejected(self):
        self.write()
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=16335)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("record count", cm.exception.detail)

    def test_digest_tamper_rejected(self):
        self.write()
        with open(self.path, "rb") as f:
            raw = bytearray(f.read())
        # UPDATED for the RC-03 v2 layout: header record is 4 + 124 + 4 = 132
        # bytes, then the H record marker (4) and its first double payload byte.
        idx = 4 + 124 + 4 + 4
        raw[idx] = (raw[idx] + 1) % 256
        with open(self.path, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("digest mismatch", cm.exception.detail)

    def test_nonfinite_and_out_of_range_rejected(self):
        self.write(d_values=[0.35, float("nan")])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("non-finite", cm.exception.detail)
        self.write(d_values=[0.35, 1.5])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.write(h_gp=[[1.1, 2.5], [1.2, 2.5], [1.3, 2.5], [1.4, -2.5]])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("history", cm.exception.detail)


# ---------------------------------------------------------------------------
# Receipt / linkage / increment validators (unit level)
# ---------------------------------------------------------------------------
def snapshot_identity(**overrides):
    """RC-03 v2 snapshot identity: BOTH external sha256 values bound."""
    base = {
        "magic": spm.SNAPSHOT_MAGIC, "version": spm.SNAPSHOT_VERSION,
        "snapshot_contract_version": 2,
        "record_count": spm.REGISTERED_COMMITTED_RECORD_COUNT,
        "nphys_decl": spm.REGISTERED_PHYSICAL_ELEMENT_COUNT,
        "marker_bytes": 4,
        "hold_job": "c3_c07q_a1_s2_hold_solve",
        "step": 1, "increment": 42, "digest_hex": "00112233AABBCCDD",
        "file_sha256": "D1" * 32,
        "snapshot_sha256": "D1" * 32,
        "hold_receipt_manifest_sha256": "D2" * 32,
        "producer_uel_sha256": spm.EXPERIMENTAL_RESTART_UEL_SHA256,
        "terminal_time": 1.25,
        "step_time": 0.25,
    }
    base.update(overrides)
    return base


def make_receipt(**overrides):
    """Unit-level receipt. Defaults to the consistent isolated-alternative pairing:
    the hold ran the candidate experimental identity, which is then itself the
    snapshot producer (no cross-identity compatibility boundary)."""
    kw = dict(
        campaign_id="C3-A5-V6-SYNTH", cycle=0, hold_stage=spm.STAGE_HOLD_SOLVE,
        hold_pbs_job_id="1428732.mmaster02",
        hold_manifest_sha256="A1" * 32, hold_input_sha256="A2" * 32,
        hold_uel_sha256=spm.EXPERIMENTAL_RESTART_UEL_SHA256,
        hold_evidence_sha256="A3" * 32,
        hold_donor_state_sha256="A4" * 32, hold_receiver_state_sha256="A5" * 32,
        hold_terminal_step=1, hold_terminal_increment=42,
        forward_input_sha256="A6" * 32, gate_status="PASS", gate_issues=[],
        restart_snapshot=snapshot_identity(),
        evidence_class=spm.EVIDENCE_CLASS_OFFLINE_FIXTURE,
        boundary_labels={"runner_is_mock": True}, restart_compatibility=None,
        issued_at_utc=None,
    )
    kw.update(overrides)
    return spm.build_hold_acceptance_receipt(**kw)


class TestHoldReceiptFailClosed(unittest.TestCase):
    def validate(self, receipt, **kw):
        args = dict(cycle=0, campaign_id="C3-A5-V6-SYNTH", allow_offline_fixture=True,
                    forward_input_sha256="A6" * 32,
                    expected_hold_uel_sha256=spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        args.update(kw)
        return spm.validate_hold_acceptance_receipt(receipt, **args)

    def cats(self, issues):
        return [i["category"] for i in issues]

    def test_clean_offline_fixture_receipt_is_admissible_in_offline_mode(self):
        self.assertEqual(self.validate(make_receipt()), [])
        # ... but never in the production-equivalent default mode
        issues = self.validate(make_receipt(), allow_offline_fixture=False)
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))

    def test_failed_and_synthetic_receipts_rejected(self):
        issues = self.validate(make_receipt(gate_status="FAIL"))
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))
        issues = self.validate(make_receipt(gate_issues=[{"category": "X"}]))
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))
        r = make_receipt()
        r["synthetic_predecessor"] = True
        r = spm.finalize(r)
        issues = self.validate(r)
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))
        self.assertTrue(any("synthetic" in i["detail"] for i in issues))

    def test_tampered_receipt_rejected(self):
        r = make_receipt()
        r["hold_terminal_increment"] = 99  # hash no longer matches
        issues = self.validate(r)
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))
        self.assertTrue(any("self-hash" in i["detail"] for i in issues))

    def test_stale_and_future_and_superseded_receipts_rejected(self):
        issues = self.validate(make_receipt(), max_age_s=60,
                               now_utc="2999-01-01T00:00:00Z")
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        issues = self.validate(make_receipt(issued_at_utc="2000-01-01T00:00:00Z"))
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        r = make_receipt()
        issues = self.validate(r, superseded_receipt_sha256s=[r["receipt_sha256"]])
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        issues = self.validate(make_receipt(), cycle=1)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        issues = self.validate(make_receipt(), forward_input_sha256="FF" * 32)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))

    def test_missing_committed_history_rejected(self):
        issues = self.validate(make_receipt(restart_snapshot=None))
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(issues))
        # UPDATED for RC-03 v2: BOTH external sha256 values are mandatory
        for field in ("file_sha256", "hold_receipt_manifest_sha256",
                      "marker_bytes", "hold_job"):
            snap = snapshot_identity()
            snap.pop(field)
            issues = self.validate(make_receipt(restart_snapshot=snap))
            self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(issues), field)

    def test_corrupted_snapshot_identity_rejected(self):
        # UPDATED for RC-03 v2: version 2 is the CURRENT contract; the
        # superseded v1 snapshot (C1364CE1 identity) is refused.
        for override in ({"magic": "A6CBSTATE_v9"}, {"version": 1},
                         {"version": 3}, {"magic": spm.SNAPSHOT_V1_MAGIC},
                         {"record_count": 4}, {"digest_hex": "ZZ"},
                         {"file_sha256": "not-a-hash"},
                         {"marker_bytes": 6},
                         {"nphys_decl": 4}):
            issues = self.validate(make_receipt(restart_snapshot=snapshot_identity(**override)))
            self.assertIn(spm.CAT_CORRUPTED_SNAPSHOT, self.cats(issues), override)
        # a malformed publication-token sha256 fails closed in its own category
        issues = self.validate(make_receipt(restart_snapshot=snapshot_identity(
            hold_receipt_manifest_sha256="not-a-hash")))
        self.assertIn(spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST, self.cats(issues))
        issues = self.validate(make_receipt(
            restart_snapshot=snapshot_identity(record_count=0)))
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(issues))
        # the superseded v1 contract is explicitly refused with a v1 message
        issues = self.validate(make_receipt(
            restart_snapshot=snapshot_identity(version=1, magic=spm.SNAPSHOT_V1_MAGIC)))
        self.assertTrue(any("SUPERSEDED" in i["detail"] or "v1" in i["detail"]
                            for i in issues))

    def test_frozen_hold_snapshot_impossible(self):
        # a frozen-UEL hold cannot produce cb_committed_state_v1.bin (ORCH47-A6-05)
        issues = self.validate(make_receipt(
            restart_snapshot=snapshot_identity(producer_uel_sha256=spm.FROZEN_UEL_SHA256)))
        self.assertIn(spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, self.cats(issues))
        self.assertTrue(any("snapshot-capable" in i["detail"] for i in issues))

    def test_cross_identity_producer_requires_established_compatibility(self):
        # producer C1364CE1 while the hold ran frozen -> explicit boundary
        frozen_hold = dict(hold_uel_sha256=spm.FROZEN_UEL_SHA256,
                           restart_compatibility=None)
        issues = self.validate(make_receipt(**frozen_hold),
                               expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED, self.cats(issues))
        compat = {
            "status": "ESTABLISHED",
            "hold_uel_sha256": spm.FROZEN_UEL_SHA256,
            "snapshot_producer_uel_sha256": spm.EXPERIMENTAL_RESTART_UEL_SHA256,
            "evidence_sha256": "B1" * 32,
            "evidence_class": spm.EVIDENCE_CLASS_OFFLINE_FIXTURE,
        }
        self.assertEqual(self.validate(
            make_receipt(hold_uel_sha256=spm.FROZEN_UEL_SHA256,
                         restart_compatibility=compat),
            expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256), [])
        # inferred compatibility is never admissible
        inferred = dict(compat, inferred_from_unchanged_constitutive_equations=True)
        issues = self.validate(make_receipt(hold_uel_sha256=spm.FROZEN_UEL_SHA256,
                                            restart_compatibility=inferred),
                               expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED, self.cats(issues))
        missing_evidence = dict(compat, evidence_sha256="")
        issues = self.validate(make_receipt(hold_uel_sha256=spm.FROZEN_UEL_SHA256,
                                            restart_compatibility=missing_evidence),
                               expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED, self.cats(issues))
        unestablished = dict(compat, status="UNESTABLISHED")
        issues = self.validate(make_receipt(hold_uel_sha256=spm.FROZEN_UEL_SHA256,
                                            restart_compatibility=unestablished),
                               expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED, self.cats(issues))

    def test_hold_uel_identity_binding(self):
        # an experimental hold receipt is refused when the frozen identity is required
        issues = self.validate(make_receipt(), expected_hold_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))
        self.assertTrue(any("identity required for the hold stage" in i["detail"]
                            for i in issues))
        # a frozen hold receipt is refused under the experimental-hold configuration
        issues = self.validate(make_receipt(hold_uel_sha256=spm.FROZEN_UEL_SHA256))
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(issues))

    def test_invalid_restart_increment_variants(self):
        for kw in ({"hold_terminal_step": 0}, {"hold_terminal_increment": 0},
                   {"hold_terminal_step": "1"}, {"hold_terminal_increment": 2.5}):
            issues = self.validate(make_receipt(**kw))
            self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues), kw)
        issues = self.validate(make_receipt(
            restart_snapshot=snapshot_identity(step=2)))
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        issues = self.validate(make_receipt(
            restart_snapshot=snapshot_identity(increment=41)))
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))

    def test_validate_restart_increment_rules(self):
        self.assertEqual(spm.validate_restart_increment(1, 42, 1), [])
        for args in ((1, 42, 0), (1, 42, 2), (0, 42, 1), (1, 0, 1), (1, 42, "1")):
            issues = spm.validate_restart_increment(*args)
            self.assertTrue(issues, args)
            self.assertEqual(issues[0]["category"], spm.CAT_INVALID_RESTART_INCREMENT)
        issues = spm.validate_restart_increment(1, 42, 1, forward_step_inc_max=42)
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        # the first forward increment must be exactly hold_terminal_increment + 1
        self.assertEqual(spm.validate_restart_increment(
            1, 42, 1, forward_step_inc_max=5000, observed_first_forward_increment=43), [])
        issues = spm.validate_restart_increment(1, 42, 1, forward_step_inc_max=5000,
                                                observed_first_forward_increment=44)
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        issues = spm.validate_restart_increment(1, 42, 1, forward_step_inc_max=5000,
                                                observed_first_forward_increment=42)
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        issues = spm.validate_restart_increment(1, 42, 1, snapshot_step=2,
                                                snapshot_increment=41)
        self.assertEqual(len(issues), 2)

    def test_restart_linkage_oldjob_rules(self):
        good = {"oldjob_pbs_job_id": "1428733.mmaster02",
                "predecessor_receipt_sha256": "A7" * 32,
                "hold_acceptance_receipt_sha256": "A8" * 32,
                "snapshot_file_sha256": "D1" * 32,
                "restart_files": {ext: {"sha256": "%02d" % (i + 1) * 32}
                                  for i, ext in enumerate(spm.MANDATORY_RESTART_FILES)}}
        self.assertEqual(spm.validate_restart_linkage(
            good, hold_solve_pbs_job_id="1428733.mmaster02",
            hold_datacheck_pbs_job_id="1428732.mmaster02",
            hold_acceptance_receipt_sha256="A8" * 32), [])
        # A6-C07-RC-04: the snapshot is not part of the restart file set and must
        # be pinned in the linkage
        issues = spm.validate_restart_linkage(
            {k: v for k, v in good.items() if k != "snapshot_file_sha256"},
            hold_solve_pbs_job_id="1428733.mmaster02")
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(issues))
        self.assertTrue(any("A6-C07-RC-04" in i["detail"] for i in issues))
        issues = spm.validate_restart_linkage(
            dict(good, snapshot_file_sha256="not-a-hash"),
            hold_solve_pbs_job_id="1428733.mmaster02")
        self.assertIn(spm.CAT_CORRUPTED_SNAPSHOT, self.cats(issues))
        # wrong oldjob (another job)
        bad = dict(good, oldjob_pbs_job_id="9999999.mmaster02")
        issues = spm.validate_restart_linkage(bad, hold_solve_pbs_job_id="1428733.mmaster02")
        self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(issues))
        # oldjob pointing at the hold datacheck job
        bad2 = dict(good, oldjob_pbs_job_id="1428732.mmaster02")
        issues = spm.validate_restart_linkage(bad2, hold_solve_pbs_job_id="1428732.mmaster02",
                                              hold_datacheck_pbs_job_id="1428732.mmaster02")
        self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(issues))
        # missing / unknown oldjob
        for oldjob in (None, "", "UNKNOWN"):
            issues = spm.validate_restart_linkage(
                dict(good, oldjob_pbs_job_id=oldjob), hold_solve_pbs_job_id="1428733.mmaster02")
            self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(issues), oldjob)
        # no restart file set -> missing committed history
        issues = spm.validate_restart_linkage(
            dict(good, restart_files={}), hold_solve_pbs_job_id="1428733.mmaster02")
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(issues))
        # receipt binding mismatch
        issues = spm.validate_restart_linkage(
            good, hold_solve_pbs_job_id="1428733.mmaster02",
            hold_acceptance_receipt_sha256="AD" * 32)
        self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(issues))

    def test_no_authorization_from_a_failed_receipt(self):
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.build_forward_authorization(make_receipt(gate_status="FAIL"),
                                            spm.STAGE_FORWARD_DC, "A6" * 32, 5000, 1,
                                            spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, {})
        self.assertEqual(cm.exception.category, spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT)

    def test_forward_authorization_binding_checks(self):
        receipt = make_receipt()
        exp = spm.EXPERIMENTAL_RESTART_UEL_SHA256
        hold = spm.EXPERIMENTAL_RESTART_UEL_SHA256
        auth = spm.build_forward_authorization(
            receipt, spm.STAGE_FORWARD_DC, "A6" * 32, 5000, 1,
            spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, {"runner_is_mock": True})
        self.assertFalse(auth["production_uel_replacement_authorized"])
        self.assertFalse(auth["physical_release_authorized"])
        self.assertEqual(auth["oldjob_pbs_job_id"], receipt["hold_pbs_job_id"])

        def v(a, **kw):
            args = dict(forward_stage=spm.STAGE_FORWARD_DC, forward_input_sha256="A6" * 32,
                        forward_uel_sha256=exp, allow_offline_fixture=True,
                        expected_hold_uel_sha256=hold)
            args.update(kw)
            return spm.validate_forward_authorization(a, **args)

        self.assertEqual(v(auth, receipt=receipt, restart_read_step=1,
                           forward_step_inc_max=5000), [])
        # wrong stage
        issues = v(auth, forward_stage=spm.STAGE_FORWARD_SOLVE)
        self.assertIn(spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT, self.cats(issues))
        # frozen UEL declared for a forward stage
        issues = v(auth, forward_uel_sha256=spm.FROZEN_UEL_SHA256)
        self.assertIn(spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, self.cats(issues))
        # wrong forward input binding
        issues = v(auth, forward_input_sha256="EE" * 32)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        # restart read step mismatch
        issues = v(auth, restart_read_step=2)
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        # forward INC cap mismatch
        issues = v(auth, forward_step_inc_max=5001)
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(issues))
        # tampered authorization (oldjob changed without re-issuing the hash)
        bad = dict(auth, oldjob_pbs_job_id="9999999.mmaster02")
        issues = v(bad)
        self.assertIn(spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT, self.cats(issues))
        self.assertTrue(any("self-hash" in i["detail"] for i in issues))
        # a correctly re-issued authorization for another oldjob is still refused
        bad2 = spm.finalize(bad, key="authorization_sha256")
        issues = v(bad2, receipt=receipt)
        self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(issues))


# ---------------------------------------------------------------------------
# Bounded offline staged backend scenario (labelled synthetic fixtures)
# ---------------------------------------------------------------------------
class StagedFixture(unittest.TestCase):
    """Synthetic 2-element fixtures; every real code path is the production one."""

    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v6_staged_")
        self.repo = os.path.join(self.td, "repo")
        for rel in (cb.FROZEN_UEL_REL, cb.QUALIFIED_ORCH_REL, cb.ENTRYPOINT_REL,
                    cb.EXPERIMENTAL_RESTART_UEL_REL):
            src = os.path.join(REAL_REPO, rel)
            dst = os.path.join(self.repo, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        self.campaign_root = os.path.join(
            self.repo, "models", "pandey_kumar_mode1", "328_agent5_case3_e2e_campaign",
            "staged_campaign")
        os.makedirs(self.campaign_root, exist_ok=True)
        self.fixture_dir = os.path.join(self.td, "fixtures")
        os.makedirs(self.fixture_dir, exist_ok=True)
        self._write_fixtures()
        self.env = ce.CampaignEnvelope(ENV)
        self.calls = {"runner": [], "poller": [], "harvester": []}

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    # ---- fixtures --------------------------------------------------------
    def _write_fixtures(self):
        nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
                 5: (2.0, 0.0), 6: (3.0, 0.0), 7: (2.5, 1.0)}

        def mesh_inp(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write("** SYNTHETIC A5 V6 STAGED FIXTURE - NOT PHYSICAL DATA\n")
                f.write("*NODE\n")
                for nid in sorted(nodes):
                    f.write("%d, %.9e, %.9e\n" % (nid, nodes[nid][0], nodes[nid][1]))
                f.write("*ELEMENT, TYPE=CPE4, ELSET=PHYS_QUAD\n1, 1, 2, 3, 4\n")
                f.write("*ELEMENT, TYPE=CPE3, ELSET=PHYS_TRI\n2, 5, 6, 7\n")

        self.donor_mesh = os.path.join(self.fixture_dir, "SYNTH_DONOR_MESH.inp")
        self.receiver_phys = os.path.join(self.fixture_dir, "SYNTH_RECEIVER_PHYS.inp")
        mesh_inp(self.donor_mesh)
        mesh_inp(self.receiver_phys)

        self.terminal = {
            "record": "SYNTHETIC_A5_V6_STAGED_FIXTURE_NOT_PHYSICAL_DATA",
            "source_odb": "synthetic://a5_v6_staged_fixture",
            "step_name": "Synthetic-Step", "frame_idx": 0, "step_time": 0.0,
            "terminal_u2": 0.01, "num_nodes": 7,
            "u_nodal": {str(n): [0.0, 0.01] for n in nodes},
            "d_nodal": {"1": 0.2, "2": 0.3, "3": 0.4, "4": 0.5,
                        "5": 0.6, "6": 0.7, "7": 0.8},
            "h_gp": {"1_1": 1.1, "1_2": 1.2, "1_3": 1.3, "1_4": 1.4,
                     "2_1": 2.5, "2_2": 2.5, "2_3": 2.5},
        }
        self.terminal_path = os.path.join(self.fixture_dir, "SYNTH_C06_TERMINAL_STATE.json")
        with open(self.terminal_path, "w", encoding="utf-8") as f:
            json.dump(self.terminal, f, sort_keys=True)
        self.terminal_sha = sha(self.terminal_path)

        expected_init = {1: abi.build_init_record(1, 0.35, [1.1, 1.2, 1.3, 1.4]),
                         2: abi.build_init_record(3, 0.7, [2.5])}
        self.receiver_deck = os.path.join(self.fixture_dir, "SYNTH_RECEIVER_DECK.inp")
        with open(self.receiver_deck, "w", encoding="utf-8", newline="\n") as f:
            f.write("** SYNTHETIC A5 V6 STAGED FIXTURE DECK - NOT A PRODUCTION DECK\n")
            f.write("*NODE\n")
            for nid in sorted(nodes):
                f.write("%d, %.9e, %.9e\n" % (nid, nodes[nid][0], nodes[nid][1]))
            f.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n1, 1, 2, 3, 4\n")
            f.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n2, 5, 6, 7\n")
            f.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
            for eid in sorted(expected_init):
                sv = expected_init[eid]
                f.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
                f.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
                f.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
            f.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n")
            f.write("*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
            f.write("*END STEP\n")
            f.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n")
            f.write("*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
            f.write("*END STEP\n")
        self.receiver_deck_sha = sha(self.receiver_deck)
        tmp_hold = os.path.join(self.fixture_dir, "_expected_hold.inp")
        self.expected_hold_sha = cb.build_hold_only_deck(self.receiver_deck, tmp_hold)["sha256"]
        os.remove(tmp_hold)

        # RC-03 v2 committed-state snapshot + finalised receipt-v2 manifest
        # (MODEL of IWRITE_SNAPSHOT / IWRITE_RECEIPT; synthetic values).  The
        # hold_job is the stage-2 hold SOLVE job name (descriptor pred=).
        self.hold_job_name = cb.stage_job_name(
            ENV["campaign_id"], 0, spm.STAGE_HOLD_SOLVE)
        self.snapshot_path = os.path.join(self.fixture_dir, spm.SNAPSHOT_FILENAME)
        self.snapshot_info = spm.write_committed_state_snapshot_file(
            self.snapshot_path, step=1, increment=7,
            d_values=[0.35, 0.70],
            h_gp=[[1.1, 2.5], [1.2, 2.5], [1.3, 2.5], [1.4, 2.5]],
            e_frac=[0.01, 0.02], e_elas=[0.3, 0.4], psi_f=[0.1, 0.2], psi_e=[0.05, 0.06],
            etype=[1, 3], cdig=[11, 22], terminal_time=0.5, step_time=0.1,
            hold_job=self.hold_job_name, nphys=2, marker_bytes=4)
        self.receipt_manifest_path = os.path.join(
            self.fixture_dir, spm.HOLD_RECEIPT_V2_FILENAME)
        self.receipt_manifest_info = spm.write_hold_receipt_v2_manifest(
            self.receipt_manifest_path, self.snapshot_info)

        # restart file set (synthetic hashes; the real files are solver outputs)
        self.restart_files = {}
        for ext in spm.MANDATORY_RESTART_FILES:
            p = os.path.join(self.fixture_dir, "SYNTH_HOLD_SOLVE.%s" % ext)
            with open(p, "wb") as f:
                f.write(b"SYNTHETIC_RESTART_FILE_FIXTURE_%s" % ext.encode())
            self.restart_files[ext] = {"path": p, "sha256": sha(p)}

        self.cfg = {
            "donor_state_path": self.terminal_path,
            "donor_state_expected_sha256": self.terminal_sha,
            "donor_mesh_path": self.donor_mesh,
            "receiver_phys_path": self.receiver_phys,
            "receiver_phys_expected_sha256": sha(self.receiver_phys),
            "receiver_deck_path": self.receiver_deck,
            "receiver_deck_expected_sha256": self.receiver_deck_sha,
            "expected_hold_only_sha256": self.expected_hold_sha,
            "k_res": abi.DEFAULT_K_RES,
            "restart_snapshot_path": self.snapshot_path,
            "hold_receipt_manifest_path": self.receipt_manifest_path,
            "expected_hold_job_name": self.hold_job_name,
            "expected_snapshot_sha256": self.snapshot_info["sha256"],
            "expected_hold_receipt_manifest_sha256":
                self.receipt_manifest_info["sha256"],
            "expected_marker_bytes": 4,
            "expected_record_count": 2,
            "allow_offline_fixture": True,
            "restart_files": self.restart_files,
            "evidence_class": spm.EVIDENCE_CLASS_OFFLINE_FIXTURE,
        }

    # ---- mock boundaries -------------------------------------------------
    def hold_record(self, **overrides):
        r = {
            "phase": "HOLD", "label": "SYNTHETIC_MOCK_HARVEST_FIXTURE",
            "solve_completed": True,
            "predecessor_authenticated": True, "transfer_ok": True,
            "hold_force_diff_pct": 1.0, "energy_ok": True, "mesh_valid": True,
            "no_healing_ok": True, "min_delta_d": 0.0,
            "mech_residual_kN": 1e-10, "stationarity_residual_kNmm": 1e-11,
            "projection_residual_kNmm": 1e-11, "mpc_kinematic_error_mm": 0.0,
            "feasibility": 0.0,
            "hold_converged": True, "hold_load_matched": True,
            "hold_displacement_matches_registered": True, "hold_history_admissible": True,
            "hold_bounds_mapping_ok": True,
            "hold_evidence_sha256": "C1" * 32,
            "hold_donor_state_sha256": "C2" * 32,
            "hold_receiver_state_sha256": "C3" * 32,
            "terminal_inp": "synthetic://c0.inp", "terminal_npz": "synthetic://c0.npz",
            "terminal_inp_sha256": "C4" * 32, "terminal_npz_sha256": "C5" * 32,
            "terminal_step": 1, "terminal_increment": 7,
            "hold_terminal_step": 1, "hold_terminal_increment": 7,
            "hold_terminal_time": 0.5,
            "donor_bundle": {"inp": "synthetic://genesis.inp",
                             "npz": "synthetic://genesis.npz",
                             "inp_sha256": "C6" * 32, "npz_sha256": "C7" * 32},
            "severance_rf_ratio": 0.9, "rf2_rp_kN": 10.0, "peak_rf_kN": 100.0,
            "topology": {"reaches_true_right_boundary": False,
                         "bound_state_sha256": "C8" * 32,
                         "manifold_boundary_loops_verified": True},
            "evidence": {"offline_synthetic": True},
        }
        r.update(overrides)
        return r

    def make_backend(self, configuration=spm.CONFIG_FROZEN_HOLD, runner=None, poller=None,
                     harvester=None, cfg=None):
        calls = self.calls
        fixture = self

        def _runner(argv):
            calls["runner"].append(list(argv))
            if runner is not None:
                return runner(argv)
            with open(argv[-1], "r", encoding="utf-8") as f:
                m = json.load(f)
            slot = m["jobs"][0]["slot"]
            return {"pbs_job_id": "SYNTH-STAGED-%s" % slot, "exit_code": 0,
                    "boundary": "MOCKED_SCHEDULER_SUBPROCESS"}

        def _poller(job_id):
            calls["poller"].append(job_id)
            if poller is not None:
                return poller(job_id)
            return {"job_id": job_id, "job_state": "F", "Exit_status": 0}

        def _harvester(job_id):
            calls["harvester"].append(job_id)
            if harvester is not None:
                return harvester(job_id)
            if job_id.endswith(ce.SLOT_HOLD_DC):
                return {"phase": "HOLD", "job_id": job_id, "datacheck_passed": True,
                        "label": "SYNTHETIC_MOCK_HARVEST_FIXTURE"}
            if job_id.endswith(ce.SLOT_HOLD_SOLVE):
                rec = fixture.hold_record()
                rec["job_id"] = job_id
                return rec
            if job_id.endswith(ce.SLOT_FORWARD_DC):
                return {"phase": "FORWARD", "job_id": job_id, "datacheck_passed": True,
                        "a6_restore_line": RESTORE_LINE, "a6_fatal": False,
                        "label": "SYNTHETIC_MOCK_HARVEST_FIXTURE"}
            if job_id.endswith(ce.SLOT_FORWARD_SOLVE):
                return {"phase": "FORWARD", "job_id": job_id, "solve_completed": True,
                        "a6_restore_line": RESTORE_LINE, "a6_fatal": False,
                        "label": "SYNTHETIC_MOCK_HARVEST_FIXTURE"}
            raise RuntimeError("UNEXPECTED_JOB_ID: %s" % job_id)

        return cb.StagedCase3Backend(
            self.env, self.campaign_root, runner=_runner, poller=_poller,
            harvester=_harvester, repo_root=self.repo,
            prepare_config=dict(cfg or self.cfg),
            boundary_labels={"runner_is_mock": True, "poller_is_mock": True,
                             "harvester_is_mock": True},
            staged_configuration=configuration)

    def cats(self, issues):
        return [i.get("category") for i in (issues or [])]

    # ---- helpers to drive a cycle to the gate ----------------------------
    def run_to_gate(self, backend, cfg=None):
        cfg = dict(cfg or self.cfg)
        prep = backend.prepare_staged_hold_stages(0, cfg)
        self.assertTrue(prep.get("ok"), prep)
        hold_record = None
        for stage in (spm.STAGE_HOLD_DC, spm.STAGE_HOLD_SOLVE):
            sres = prep["slots"][stage]
            sub = backend.submit_staged_stage(0, stage, sres["manifest_path"])
            backend._await_stage(sub["pbs_job_id"])
            harv = backend.harvest_staged_stage(0, stage, sub["pbs_job_id"])
            if stage == spm.STAGE_HOLD_DC:
                backend.machine.transition(stage, spm.STAGE_STATE_ACCEPTED, {})
            else:
                hold_record = harv
        return prep, hold_record


class TestStagedBackendOffline(StagedFixture):
    # ---- the four-launch happy path (isolated experimental-hold config) --
    def test_isolated_configuration_full_four_stage_cycle(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        self.assertTrue(res["staged_cycle_accepted"])
        self.assertEqual(res["pbs_consumed"], 0)
        self.assertEqual(res["pbs_authorized"], 0)
        self.assertFalse(res["physical_release_authorized"])
        self.assertFalse(res["production_uel_replacement_authorized"])
        # exactly four launch stages, one submission each
        self.assertEqual(len(self.calls["runner"]), 4)
        machine = res["machine"]
        for stage in spm.PBS_STAGES:
            self.assertEqual(machine["state"][stage], spm.STAGE_STATE_ACCEPTED, stage)
            self.assertEqual(machine["attempts"][stage], 1, stage)
        self.assertEqual(machine["state"][spm.STAGE_HOLD_GATE], spm.STAGE_STATE_ACCEPTED)
        self.assertEqual(machine["current_stage"], "CYCLE_COMPLETE")
        ids = [machine["pbs_job_ids"][s] for s in spm.PBS_STAGES]
        self.assertEqual(len(set(ids)), 4)
        self.assertIn(spm.STAGE_HOLD_GATE, res["stages"])
        self.assertEqual(res["stages"][spm.STAGE_HOLD_GATE]["status"], "PASS")
        self.assertTrue(res["hold_acceptance_receipt_sha256"])
        # every stage receipt is self-hashed and records 0 PBS
        for stage in spm.PBS_STAGES:
            rec = res["stages"][stage]
            self.assertTrue(spm.verify_self_hash(rec), stage)
            self.assertEqual(rec["pbs_consumed"], 0)
            self.assertEqual(rec["uel_identity_class"], "EXPERIMENTAL_NOT_PRODUCTION")

    def test_forward_manifests_pin_experimental_uel_and_restart_linkage(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        work = backend._workdir(0)
        expectations = {
            ce.SLOT_FORWARD_DC: ("DATACHECK", spm.STAGE_FORWARD_DC),
            ce.SLOT_FORWARD_SOLVE: ("SOLVE", spm.STAGE_FORWARD_SOLVE),
        }
        hold_solve_job = backend.machine.pbs_job_ids[spm.STAGE_HOLD_SOLVE]
        for slot, (kind, stage) in expectations.items():
            mpath = os.path.join(
                work, "manifest_" + slot,
                "A5_V5_%s_C00_%s_MANIFEST.json" % (ENV["campaign_id"].replace("-", "_"), slot))
            self.assertTrue(os.path.isfile(mpath), mpath)
            with open(mpath, "r", encoding="utf-8") as f:
                m = json.load(f)
            job = m["jobs"][0]
            self.assertEqual(job["job_kind"], kind)
            self.assertEqual(job["phase"], "FORWARD")
            self.assertEqual(job["uel_identity_class"], "EXPERIMENTAL_NOT_PRODUCTION")
            self.assertEqual(m["experimental_uel_sha256"],
                             spm.EXPERIMENTAL_RESTART_UEL_SHA256)
            self.assertEqual(m["uel_identity_class"], "EXPERIMENTAL_NOT_PRODUCTION")
            self.assertFalse(m["production_uel_replacement_authorized"])
            self.assertEqual(m["frozen_uel_sha256"], ce.FROZEN_UEL_SHA256)
            self.assertEqual(m["files"][job["user_subroutine"]],
                             spm.EXPERIMENTAL_RESTART_UEL_SHA256.lower())
            self.assertEqual(m["staged_stage"], stage)
            linkage = job["restart_linkage"]
            self.assertEqual(linkage["oldjob_pbs_job_id"], hold_solve_job)
            self.assertEqual(linkage["hold_acceptance_receipt_sha256"],
                             res["hold_acceptance_receipt_sha256"])
            self.assertEqual(linkage["restart_read_step"], 1)
            self.assertEqual(linkage["forward_step_inc_max"], 5000)
            self.assertEqual(linkage["expected_first_forward_increment"], 8)
            for ext in spm.MANDATORY_RESTART_FILES:
                self.assertIn(ext, linkage["restart_files"])
            # the production validator accepts the manifest as written
            v = cb.validate_manifest(mpath, self.env, repo_root=self.repo)
            self.assertEqual(v["job"]["slot"], slot)

    def test_hold_manifests_keep_the_frozen_production_uel(self):
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        prep = backend.prepare_staged_hold_stages(0, self.cfg)
        self.assertTrue(prep.get("ok"), prep)
        for stage in (spm.STAGE_HOLD_DC, spm.STAGE_HOLD_SOLVE):
            sres = prep["slots"][stage]
            self.assertEqual(sres["uel_sha256"], ce.FROZEN_UEL_SHA256)
            self.assertEqual(sres["uel_identity_class"], "FROZEN_PRODUCTION")
            with open(sres["manifest_path"], "r", encoding="utf-8") as f:
                m = json.load(f)
            self.assertNotIn("experimental_uel_sha256", m)
            self.assertEqual(m["frozen_uel_sha256"], ce.FROZEN_UEL_SHA256)

    def test_forward_deck_derivative_is_the_agent6_input(self):
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        prep = backend.prepare_staged_hold_stages(0, self.cfg)
        self.assertTrue(prep.get("ok"), prep)
        parsed = prep["forward_deck"]
        self.assertEqual(parsed["restart_read_step"], 1)
        self.assertEqual(parsed["inc_max"], 5000)
        self.assertFalse(parsed["has_model_data"])
        self.assertFalse(parsed["miseseri_present"])
        self.assertEqual(parsed["step_name"].upper(), "STEP-2-ADVANCE")

    # ---- frozen-hold configuration is BLOCKED (ORCH47-A6-05) -------------
    def test_frozen_hold_cannot_produce_the_committed_snapshot(self):
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        cats = self.cats(res["issues"])
        self.assertIn(spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, cats)
        self.assertTrue(any("snapshot-capable" in i["detail"] for i in res["issues"]))
        # the forward stages were never prepared, submitted or launched
        self.assertEqual(len(self.calls["runner"]), 2)
        machine = res["machine"]
        self.assertEqual(machine["state"][spm.STAGE_HOLD_GATE], spm.STAGE_STATE_REFUSED)
        for stage in (spm.STAGE_FORWARD_DC, spm.STAGE_FORWARD_SOLVE):
            self.assertEqual(machine["state"][stage], spm.STAGE_STATE_NOT_STARTED)
            self.assertEqual(machine["attempts"][stage], 0)
        self.assertEqual(res["stages"][spm.STAGE_HOLD_GATE]["status"], "FAIL")
        self.assertEqual(res["hold_acceptance_receipt"]["gate_status"], "FAIL")
        self.assertNotIn("hold_acceptance_receipt_sha256", res)

    def test_missing_snapshot_blocks_the_gate(self):
        cfg = dict(self.cfg)
        cfg["restart_snapshot_path"] = os.path.join(self.fixture_dir, "ABSENT.bin")
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        res = backend.run_staged_cycle(0, cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 2)

    def test_corrupted_snapshot_blocks_the_gate(self):
        with open(self.snapshot_path, "rb") as f:
            raw = f.read()
        with open(self.snapshot_path, "wb") as f:
            f.write(raw[:len(raw) - 12])
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_CORRUPTED_SNAPSHOT, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 2)
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_DC],
                         spm.STAGE_STATE_NOT_STARTED)

    def test_snapshot_record_count_mismatch_blocks_the_gate(self):
        cfg = dict(self.cfg)
        cfg["expected_record_count"] = 16335
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_CORRUPTED_SNAPSHOT, self.cats(res["issues"]))

    def test_failed_hold_gate_never_authorizes_forward(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        cfg = dict(self.cfg)
        prep, _ = self.run_to_gate(backend, cfg)
        bad_hold = self.hold_record(hold_converged=False)
        gate = backend.evaluate_terminal_hold_gate(
            0, bad_hold, hold_pbs_job_id=backend.machine.pbs_job_ids[spm.STAGE_HOLD_SOLVE],
            hold_manifest_path=prep["slots"][spm.STAGE_HOLD_SOLVE]["manifest_path"],
            hold_input_sha256=prep["slots"][spm.STAGE_HOLD_SOLVE]["input_deck_sha256"],
            forward_deck_path=prep["forward_deck"]["deck_path"], cfg=cfg)
        self.assertFalse(gate["ok"])
        self.assertIn("MISSING_EXECUTION_EVIDENCE", self.cats(gate["issues"]))
        self.assertTrue(any("hold_converged" in i["detail"] for i in gate["issues"]))
        self.assertEqual(gate["receipt"]["gate_status"], "FAIL")
        # a FAIL receipt can never be turned into a forward authorization
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.build_forward_authorization(
                gate["receipt"], spm.STAGE_FORWARD_DC,
                prep["forward_deck"]["deck_sha256"], 5000, 1,
                spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, {})
        self.assertEqual(cm.exception.category, spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT)
        # and the backend refuses forward preparation without a valid authorization
        fres = backend.prepare_forward_stage(0, spm.STAGE_FORWARD_DC, None, cfg)
        self.assertFalse(fres["ok"])
        self.assertIn(spm.CAT_FORWARD_WITHOUT_HOLD_RECEIPT, self.cats(fres["issues"]))
        self.assertFalse(backend.machine.forward_authorized_state())
        self.assertEqual(len(self.calls["runner"]), 2)

    def test_frozen_forward_slot_still_refused_without_authorization(self):
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        prep = backend.prepare_staged_hold_stages(0, self.cfg)
        res = backend.prepare_phase_slot(
            0, {"slot": ce.SLOT_FORWARD_SOLVE, "kind": "SOLVE", "phase": ce.PHASE_FORWARD},
            prepare_config=self.cfg)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res["issues"][0]["category"],
                         ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        # COMBINED phase is refused by the staged authorization path
        res2 = backend.prepare_phase_slot(
            0, {"slot": ce.SLOT_COMBINED_SOLVE, "kind": "SOLVE", "phase": ce.PHASE_COMBINED},
            prepare_config=self.cfg,
            forward_authorization={"record": spm.RECORD_FORWARD_AUTHORIZATION})
        self.assertFalse(res2.get("ok"))
        self.assertEqual(res2["issues"][0]["category"], spm.CAT_COMBINED_NOT_GOVERNING)
        self.assertTrue(prep.get("ok"))

    # ---- compatibility boundary path ------------------------------------
    def test_cross_identity_converter_requires_established_compatibility(self):
        compat_unestablished = {
            "status": "UNESTABLISHED",
            "hold_uel_sha256": ce.FROZEN_UEL_SHA256,
            "snapshot_producer_uel_sha256": spm.EXPERIMENTAL_RESTART_UEL_SHA256,
            "evidence_sha256": "B1" * 32,
            "evidence_class": spm.EVIDENCE_CLASS_OFFLINE_FIXTURE,
        }
        cfg = dict(self.cfg, snapshot_producer_uel_sha256=spm.EXPERIMENTAL_RESTART_UEL_SHA256,
                   restart_compatibility=compat_unestablished)
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        res = backend.run_staged_cycle(0, cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_RESTART_COMPATIBILITY_UNESTABLISHED, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 2)
        # with an established compatibility record the same packaging proceeds
        compat = dict(compat_unestablished, status="ESTABLISHED")
        cfg2 = dict(cfg, restart_compatibility=compat)
        backend2 = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        res2 = backend2.run_staged_cycle(0, cfg2)
        self.assertTrue(res2["ok"], res2["issues"])
        self.assertEqual(len(self.calls["runner"]), 6)  # 2 hold + 4 forward (both runs)
        # the frozen hold manifests are untouched: production identity preserved
        with open(backend2.stage_records[spm.STAGE_HOLD_SOLVE]["receipt_path"],
                  "r", encoding="utf-8") as f:
            self.assertEqual(json.load(f)["uel_sha256"], ce.FROZEN_UEL_SHA256)

    # ---- ambiguous submission / duplicate execution ----------------------
    def test_ambiguous_submission_receipt_is_fail_closed(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD,
                                    runner=lambda argv: {"pbs_job_id": "UNKNOWN"})
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_AMBIGUOUS_SUBMISSION_RECEIPT, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 1)
        # the ambiguous attempt consumed the stage: no resubmission is possible
        prep = backend.machine
        self.assertEqual(prep.attempts[spm.STAGE_HOLD_DC], 1)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            backend.submit_staged_stage(0, spm.STAGE_HOLD_DC,
                                       os.path.join(self.fixture_dir, "does-not-matter.json"))
        self.assertIn(cm.exception.category,
                      (spm.CAT_DUPLICATE_EXECUTION_ATTEMPT, spm.CAT_UNREGISTERED_STAGE))

    def test_duplicate_execution_attempt_rejected(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep = backend.prepare_staged_hold_stages(0, self.cfg)
        sres = prep["slots"][spm.STAGE_HOLD_DC]
        first = backend.submit_staged_stage(0, spm.STAGE_HOLD_DC, sres["manifest_path"])
        self.assertEqual(first["pbs_job_id"], "SYNTH-STAGED-%s" % ce.SLOT_HOLD_DC)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            backend.submit_staged_stage(0, spm.STAGE_HOLD_DC, sres["manifest_path"])
        self.assertEqual(cm.exception.category, spm.CAT_DUPLICATE_EXECUTION_ATTEMPT)
        self.assertEqual(len(self.calls["runner"]), 1)
        # a duplicate authorization for the same stage/cycle is refused too
        res = backend.run_staged_cycle(0, dict(self.cfg))
        self.assertFalse(res["ok"])
        self.assertEqual(len(self.calls["runner"]), 1)

    # ---- incorrect oldjob / mismatched UEL / bad increments -------------
    def test_incorrect_oldjob_refused_at_forward_preparation(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        # rebuild a forward authorization whose oldjob is the hold DATACHECK job
        gate_receipt_path = os.path.join(backend._staged_workdir(0),
                                         "HOLD_ACCEPTANCE_RECEIPT_C00.json")
        with open(gate_receipt_path, "r", encoding="utf-8") as f:
            receipt = json.load(f)
        fwd_deck = backend._staged_workdir(0) + os.sep + "FORWARD_RESTART_C00.inp"
        parsed = cb.parse_forward_restart_deck(fwd_deck)
        # UPDATED for RC-03 v3: the rebuilt authorization must carry the stage
        # mode-descriptor sha256 (read from the issued forward authorization)
        with open(os.path.join(backend._staged_workdir(0),
                               "FORWARD_AUTHORIZATION_FORWARD_RESTART_DATACHECK_C00.json"),
                  "r", encoding="utf-8") as f:
            issued = json.load(f)
        auth = spm.build_forward_authorization(
            receipt, spm.STAGE_FORWARD_DC, parsed["deck_sha256"], parsed["inc_max"], 1,
            spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, self.cfg and {"runner_is_mock": True},
            mode_descriptor_sha256=issued["mode_descriptor_sha256"])
        tampered = dict(auth)
        tampered["oldjob_pbs_job_id"] = backend.machine.pbs_job_ids[spm.STAGE_HOLD_DC]
        tampered = spm.finalize(tampered, key="authorization_sha256")
        out = backend.prepare_forward_stage(0, spm.STAGE_FORWARD_DC, tampered, self.cfg)
        self.assertFalse(out["ok"])
        self.assertIn(spm.CAT_INCORRECT_OLDJOB, self.cats(out["issues"]))

    def test_mismatched_experimental_uel_refused(self):
        # 1. tampered candidate UEL bytes in the repo copy
        uel_path = os.path.join(self.repo, cb.EXPERIMENTAL_RESTART_UEL_REL)
        with open(uel_path, "rb") as f:
            raw = f.read()
        with open(uel_path, "ab") as f:
            f.write(b"\nC     TAMPER\n")
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.verify_experimental_restart_uel_identity(self.repo)
        self.assertIn("EXPERIMENTAL_RESTART_UEL_IDENTITY_MISMATCH", str(cm.exception))
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, self.cats(res["issues"]))
        # the tampered candidate identity is refused before any launch at all
        self.assertEqual(len(self.calls["runner"]), 0)
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_DC],
                         spm.STAGE_STATE_NOT_STARTED)
        # restore the candidate bytes
        with open(uel_path, "wb") as f:
            f.write(raw)
        # 2. an authorization that pins the frozen production UEL for a forward stage
        receipt = make_receipt(cycle=0)
        auth = spm.build_forward_authorization(
            receipt, spm.STAGE_FORWARD_SOLVE, "A6" * 32, 5000, 1,
            spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, {})
        frozen_auth = dict(auth, forward_uel_sha256=ce.FROZEN_UEL_SHA256)
        frozen_auth = spm.finalize(frozen_auth, key="authorization_sha256")
        issues = spm.validate_forward_authorization(
            frozen_auth, spm.STAGE_FORWARD_SOLVE, "A6" * 32, ce.FROZEN_UEL_SHA256,
            allow_offline_fixture=True)
        self.assertIn(spm.CAT_MISMATCHED_EXPERIMENTAL_UEL, self.cats(issues))
        # 3. a forward manifest declaring the frozen UEL is rejected by the validator
        mdir = os.path.join(self.campaign_root, "frozen_forward_manifest")
        manifest = cb.build_slot_manifest(
            mdir, "A5_V6_SYNTH_FROZEN_FORWARD", self.env, "J-FROZEN", "SOLVE",
            ce.PHASE_FORWARD, ce.SLOT_FORWARD_SOLVE, 0, self.receiver_deck,
            os.path.join(self.repo, cb.FROZEN_UEL_REL), "OFFLINE_BOUNDED_COMMAND_ONLY",
            extra_files=[self.terminal_path], solve_preconditions=None)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(manifest["manifest_path"], self.env, repo_root=self.repo)
        self.assertIn("FORWARD_RESTART_LINKAGE_MISSING", str(cm.exception))

    def test_invalid_restart_increment_refused(self):
        # a forward input that restarts from the wrong step
        bad_deck = os.path.join(self.fixture_dir, "SYNTH_FORWARD_STEP2.inp")
        cb.build_forward_restart_deck(self.receiver_deck, bad_deck, restart_read_step=2)
        parsed = cb.parse_forward_restart_deck(bad_deck)
        self.assertEqual(parsed["restart_read_step"], 2)
        ref = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = ref.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        gate_receipt_path = os.path.join(ref._staged_workdir(0),
                                         "HOLD_ACCEPTANCE_RECEIPT_C00.json")
        with open(gate_receipt_path, "r", encoding="utf-8") as f:
            receipt = json.load(f)
        good_deck = os.path.join(ref._staged_workdir(0), "FORWARD_RESTART_C00.inp")
        # (a) the same gate receipt, but a forward deck that restarts from step 2
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        cfg = dict(self.cfg, forward_deck_path=bad_deck)
        authz = backend.authorize_forward_stage(0, spm.STAGE_FORWARD_DC,
                                                receipt=receipt, forward_deck_path=bad_deck,
                                                cfg=cfg)
        self.assertFalse(authz["ok"])
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(authz["issues"]))
        # (b) a first forward increment that is not hold_terminal_increment + 1
        cfg2 = dict(self.cfg, observed_first_forward_increment=99)
        authz2 = backend.authorize_forward_stage(0, spm.STAGE_FORWARD_SOLVE,
                                                 receipt=receipt,
                                                 forward_deck_path=good_deck, cfg=cfg2)
        self.assertFalse(authz2["ok"])
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(authz2["issues"]))
        # (c) a hold terminal increment that leaves no room in the forward INC cap
        tight = dict(receipt)
        tight["hold_terminal_increment"] = 5000
        tight = spm.finalize({k: v for k, v in tight.items() if k != "receipt_sha256"})
        authz3 = backend.authorize_forward_stage(0, spm.STAGE_FORWARD_DC,
                                                 receipt=tight,
                                                 forward_deck_path=good_deck, cfg=self.cfg)
        self.assertFalse(authz3["ok"])
        self.assertIn(spm.CAT_INVALID_RESTART_INCREMENT, self.cats(authz3["issues"]))

    # ---- stale receipts / restore contract -------------------------------
    def test_stale_hold_receipt_cannot_authorize_forward(self):
        compat = {
            "status": "ESTABLISHED",
            "hold_uel_sha256": ce.FROZEN_UEL_SHA256,
            "snapshot_producer_uel_sha256": spm.EXPERIMENTAL_RESTART_UEL_SHA256,
            "evidence_sha256": "B1" * 32,
            "evidence_class": spm.EVIDENCE_CLASS_OFFLINE_FIXTURE,
        }
        cfg = dict(self.cfg, snapshot_producer_uel_sha256=spm.EXPERIMENTAL_RESTART_UEL_SHA256,
                   restart_compatibility=compat,
                   gate_issued_at_utc="2001-01-01T00:00:00Z")
        backend = self.make_backend(configuration=spm.CONFIG_FROZEN_HOLD)
        res = backend.run_staged_cycle(0, dict(cfg, allow_offline_fixture=True))
        # a stale hold receipt is refused at the forward authorization boundary
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 2)
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_DC],
                         spm.STAGE_STATE_NOT_STARTED)
        # the freshness boundary is the same on a direct re-validation later
        work = backend._staged_workdir(0)
        with open(os.path.join(work, "HOLD_ACCEPTANCE_RECEIPT_C00.json"),
                  "r", encoding="utf-8") as f:
            rc = json.load(f)
        self.assertEqual(rc["gate_status"], "PASS")
        issues = spm.validate_hold_acceptance_receipt(
            rc, cycle=0, campaign_id=ENV["campaign_id"], allow_offline_fixture=True,
            max_age_s=3600, now_utc="2030-01-01T00:00:00Z",
            forward_input_sha256=rc["forward_input_sha256"],
            expected_record_count=2)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues))
        # replay protection: consuming the same receipt again is refused
        issues2 = spm.validate_hold_acceptance_receipt(
            rc, cycle=0, campaign_id=ENV["campaign_id"], allow_offline_fixture=True,
            superseded_receipt_sha256s=[rc["receipt_sha256"]],
            forward_input_sha256=rc["forward_input_sha256"],
            expected_record_count=2)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues2))
        # a different cycle cannot reuse the receipt either
        issues3 = spm.validate_hold_acceptance_receipt(
            rc, cycle=1, campaign_id=ENV["campaign_id"], allow_offline_fixture=True,
            forward_input_sha256=rc["forward_input_sha256"],
            expected_record_count=2)
        self.assertIn(spm.CAT_STALE_HOLD_RECEIPT, self.cats(issues3))

    def test_forward_stage_requires_the_restore_contract_evidence(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD,
                                    harvester=self._harvester_without_restore_line)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 3)  # forward SOLVE never launched
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_DC],
                         spm.STAGE_STATE_REFUSED)
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_SOLVE],
                         spm.STAGE_STATE_NOT_STARTED)

    def test_a6_fatal_in_forward_harvest_is_refused(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD,
                                    harvester=self._harvester_with_fatal)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(res["issues"]))
        self.assertEqual(len(self.calls["runner"]), 3)

    def _harvester_without_restore_line(self, job_id):
        if job_id.endswith(ce.SLOT_HOLD_DC):
            return {"phase": "HOLD", "job_id": job_id, "datacheck_passed": True}
        if job_id.endswith(ce.SLOT_HOLD_SOLVE):
            return self.hold_record()
        return {"phase": "FORWARD", "job_id": job_id, "datacheck_passed": True,
                "solve_completed": True, "a6_fatal": False}

    def _harvester_with_fatal(self, job_id):
        if job_id.endswith(ce.SLOT_HOLD_DC):
            return {"phase": "HOLD", "job_id": job_id, "datacheck_passed": True}
        if job_id.endswith(ce.SLOT_HOLD_SOLVE):
            return self.hold_record()
        return {"phase": "FORWARD", "job_id": job_id, "datacheck_passed": True,
                "solve_completed": True, "a6_restore_line": RESTORE_LINE, "a6_fatal": True}

    def test_datacheck_is_not_restoration_evidence(self):
        # Agent 6 A6-C07-RC-07: a datacheck may not invoke UEXTERNALDB, so it is
        # recorded as an evidence boundary and never as restoration evidence;
        # the forward SOLVE log remains the only restoration evidence.
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD,
                                    harvester=self._harvester_datacheck_not_invoked)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        boundaries = res.get("evidence_boundaries") or []
        self.assertEqual(len(boundaries), 1)
        self.assertEqual(boundaries[0]["stage"], spm.STAGE_FORWARD_DC)
        self.assertEqual(boundaries[0]["boundary"], "UEXTERNALDB_NOT_INVOKED_IN_DATACHECK")
        self.assertNotIn("terminal_forward_record", boundaries[0])
        self.assertIn("terminal_forward_record", res)
        # the SOLVE stage without the A6-RESTORE line is still refused
        backend2 = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD,
                                     harvester=self._harvester_solve_without_restore)
        res2 = backend2.run_staged_cycle(0, self.cfg)
        self.assertFalse(res2["ok"])
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY, self.cats(res2["issues"]))
        # the SOLVE launch itself happens (its log is the restoration evidence),
        # but the missing A6-RESTORE line refuses the cycle and no later stage runs
        self.assertEqual(len(self.calls["runner"]), 8)
        self.assertEqual(res2["machine"]["state"][spm.STAGE_FORWARD_SOLVE],
                         spm.STAGE_STATE_REFUSED)
        self.assertFalse(res2.get("staged_cycle_accepted"))
        self.assertNotIn("terminal_forward_record", res2)

    def _harvester_datacheck_not_invoked(self, job_id):
        if job_id.endswith(ce.SLOT_HOLD_DC):
            return {"phase": "HOLD", "job_id": job_id, "datacheck_passed": True}
        if job_id.endswith(ce.SLOT_HOLD_SOLVE):
            return self.hold_record()
        if job_id.endswith(ce.SLOT_FORWARD_DC):
            return {"phase": "FORWARD", "job_id": job_id, "datacheck_passed": True,
                    "uexternaldb_not_invoked_in_datacheck": True, "a6_fatal": False}
        return {"phase": "FORWARD", "job_id": job_id, "solve_completed": True,
                "a6_restore_line": RESTORE_LINE, "a6_fatal": False}

    def _harvester_solve_without_restore(self, job_id):
        if job_id.endswith(ce.SLOT_HOLD_DC):
            return {"phase": "HOLD", "job_id": job_id, "datacheck_passed": True}
        if job_id.endswith(ce.SLOT_HOLD_SOLVE):
            return self.hold_record()
        if job_id.endswith(ce.SLOT_FORWARD_DC):
            return {"phase": "FORWARD", "job_id": job_id, "datacheck_passed": True,
                    "uexternaldb_not_invoked_in_datacheck": True, "a6_fatal": False}
        return {"phase": "FORWARD", "job_id": job_id, "solve_completed": True,
                "a6_fatal": False}

    def test_open_release_preconditions_recorded_not_claimed_satisfied(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        work = backend._staged_workdir(0)
        with open(os.path.join(work, "HOLD_ACCEPTANCE_RECEIPT_C00.json"), "r",
                  encoding="utf-8") as f:
            receipt = json.load(f)
        with open(os.path.join(work, "FORWARD_AUTHORIZATION_FORWARD_RESTART_SOLVE_C00.json"),
                  "r", encoding="utf-8") as f:
            auth = json.load(f)
        for rec in (receipt, auth):
            pre = rec["open_release_preconditions"]
            self.assertTrue(pre)
            joined = " ".join(pre)
            for needle in ("PRECOND-1", "A6-C07-RC-03", "A6-C07-RC-05", "PRECOND-4",
                           "ORCH47-C07-01", "A6-C07-RC-04", "A6-C07-RC-07"):
                self.assertIn(needle, joined)
            self.assertFalse(rec["production_uel_replacement_authorized"])
        self.assertFalse(auth["physical_release_authorized"])
        # nothing in the cycle record claims the preconditions are closed
        self.assertFalse(res["physical_release_authorized"])
        self.assertFalse(res["production_uel_replacement_authorized"])
        self.assertEqual(res["pbs_consumed"], 0)

    # ---- explicit unsupported downgrade --------------------------------
    def test_authentic_state_is_never_downgraded_to_trial_proxy(self):
        # a receipt whose snapshot is absent must never be replaced by a
        # TRIAL_PROXY state claim: the gate fails closed instead.
        cfg = dict(self.cfg, allow_offline_fixture=False)
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD, cfg=cfg)
        res = backend.run_staged_cycle(0, cfg)
        self.assertFalse(res["ok"])
        self.assertIn(spm.CAT_FAILED_HOLD_RECEIPT, self.cats(res["issues"]))
        self.assertNotIn("TRIAL_PROXY", json.dumps(res["issues"]).replace(
            "TRIAL_PROXY_NOT_USED", ""))
        self.assertEqual(res["machine"]["state"][spm.STAGE_FORWARD_DC],
                         spm.STAGE_STATE_NOT_STARTED)


# ---------------------------------------------------------------------------
# ORCH51-A5-01: RC-03 v3 experimental identity + descriptor/snapshot/receipt
# contract tests (OFFLINE ONLY; 0 PBS; physical_release_authorized=false)
# ---------------------------------------------------------------------------
class TestRC03IdentitySupersessionAndPins(unittest.TestCase):
    def test_superseded_identity_classification_and_refusal(self):
        self.assertEqual(
            spm.classify_experimental_identity(spm.EXPERIMENTAL_RESTART_UEL_SHA256),
            "CURRENT_EXPERIMENTAL_RC03_V3")
        self.assertEqual(
            spm.classify_experimental_identity(
                spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256),
            "SUPERSEDED_HISTORY_MUST_NOT_RUN")
        self.assertEqual(
            spm.classify_experimental_identity(spm.FROZEN_UEL_SHA256),
            "FROZEN_PRODUCTION_NOT_ADMISSIBLE_EXPERIMENTAL_ROUTE")
        self.assertEqual(spm.classify_experimental_identity("AB" * 32),
                         "UNREGISTERED_CHANGED_IDENTITY_REQUIRES_VERSIONED_SUPERSESSION")
        self.assertEqual(spm.classify_experimental_identity("ZZ"), "MALFORMED_IDENTITY")
        self.assertTrue(spm.require_current_experimental_identity(
            spm.EXPERIMENTAL_RESTART_UEL_SHA256))
        # superseded C1364CE1 is MUST-NOT-RUN (fails closed)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.require_current_experimental_identity(
                spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(cm.exception.category, spm.CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY)
        self.assertIn("C1364CE1", cm.exception.detail)
        # frozen CE8D5EDC is not admissible on the experimental restart route
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.require_current_experimental_identity(spm.FROZEN_UEL_SHA256)
        self.assertEqual(cm.exception.category, spm.CAT_MISMATCHED_EXPERIMENTAL_UEL)
        # changed/unknown bytes require an EXPLICIT VERSIONED SUPERSESSION
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.require_current_experimental_identity("CD" * 32)
        self.assertEqual(cm.exception.category, spm.CAT_UNSUPERSEDED_IDENTITY_CHANGE)
        self.assertIn("EXPLICIT VERSIONED SUPERSESSION", cm.exception.detail)
        self.assertNotIn(spm.FROZEN_UEL_SHA256, spm.SNAPSHOT_CAPABLE_UFEL_IDENTITIES)
        self.assertNotIn(spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
                         spm.SNAPSHOT_CAPABLE_UFEL_IDENTITIES)
        self.assertEqual(spm.SNAPSHOT_CAPABLE_UFEL_IDENTITIES,
                         (spm.EXPERIMENTAL_RESTART_UEL_SHA256,))

    def test_physical_release_authorized_false_everywhere(self):
        self.assertFalse(spm.PHYSICAL_RELEASE_AUTHORIZED)
        self.assertFalse(spm.PRODUCTION_UEL_REPLACEMENT_AUTHORIZED)
        self.assertFalse(spm.RC03_EXPERIMENTAL_CONTRACT["physical_release_authorized"])
        self.assertFalse(spm.RC03_EXPERIMENTAL_CONTRACT[
            "production_uel_replacement_authorized"])
        self.assertEqual(spm.RC03_EXPERIMENTAL_CONTRACT["pbs_authorized"], 0)
        rec = cb.architecture_decision_record()
        self.assertFalse(rec["physical_release_authorized"])
        self.assertFalse(rec["production_uel_replacement_authorized"])

    def test_registered_contract_record(self):
        c = spm.RC03_EXPERIMENTAL_CONTRACT
        self.assertEqual(c["experimental_identity"]["sha256"],
                         "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1")
        self.assertEqual(c["experimental_identity"]["supersedes"]["sha256"],
                         spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
        self.assertEqual(c["frozen_production_uel"]["sha256"], spm.FROZEN_UEL_SHA256)
        self.assertFalse(c["frozen_production_uel"]["modified"])
        self.assertFalse(c["frozen_production_uel"][
            "admissible_on_experimental_restart_route"])
        self.assertEqual(c["mode_descriptor"]["filename"], "cb_exec_mode_v2.txt")
        self.assertEqual(c["mode_descriptor"]["magic"], "A6EXECMODE v2")
        self.assertEqual(c["mode_descriptor"]["registered_nphys"], 16335)
        self.assertEqual(c["mode_descriptor"]["restart_pred_job_name"],
                         "c3_c07q_a1_s2_hold_solve")
        self.assertEqual(c["snapshot_contract"]["filename"],
                         "cb_committed_state_v2.bin")
        self.assertEqual(c["snapshot_contract"]["publication_token"],
                         "cb_hold_receipt_v2.manifest")
        self.assertEqual(c["snapshot_contract"]["publication_token_sentinel"],
                         "ENDOFRECEIPT")
        self.assertEqual(c["snapshot_contract"]["expected_bytes_formula"],
                         "156 + 88*NREC + 22*marker_bytes")

    def test_backend_rejects_superseded_and_changed_source_bytes(self):
        td = tempfile.mkdtemp(prefix="a5v7_src_")
        try:
            repo = os.path.join(td, "repo")
            for rel in (cb.EXPERIMENTAL_RESTART_UEL_REL,
                        spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL):
                src = os.path.join(REAL_REPO, rel)
                dst = os.path.join(repo, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            target = os.path.join(repo, cb.EXPERIMENTAL_RESTART_UEL_REL)
            good = cb.verify_experimental_restart_uel_identity(repo)
            self.assertEqual(good["sha256"], spm.EXPERIMENTAL_RESTART_UEL_SHA256)
            self.assertEqual(good["identity_version"], "RC03_V3")
            self.assertFalse(good["physical_release_authorized"])
            self.assertFalse(good["production_replacement_authorized"])
            self.assertEqual(good["supersedes"],
                             spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
            with open(target, "rb") as f:
                original = f.read()
            # replace with the superseded C1364CE1 bytes -> MUST NOT RUN
            sup_path = os.path.join(
                repo, spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL)
            with open(sup_path, "rb") as f:
                sup_bytes = f.read()
            with open(target, "wb") as f:
                f.write(sup_bytes)
            with self.assertRaises(cb.ManifestValidationError) as cm:
                cb.verify_experimental_restart_uel_identity(repo)
            self.assertIn("SUPERSEDED_EXPERIMENTAL_RESTART_UEL_MUST_NOT_RUN",
                          str(cm.exception))
            # arbitrary changed bytes -> explicit versioned supersession required
            with open(target, "wb") as f:
                f.write(original + b"\nC     CHANGED BYTES\n")
            with self.assertRaises(cb.ManifestValidationError) as cm:
                cb.verify_experimental_restart_uel_identity(repo)
            self.assertIn("EXPERIMENTAL_RESTART_UEL_IDENTITY_MISMATCH",
                          str(cm.exception))
            self.assertIn("EXPLICIT VERSIONED SUPERSESSION", str(cm.exception))
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_manifest_and_experimental_identity_guard(self):
        env = ce.CampaignEnvelope(ENV)
        td = tempfile.mkdtemp(prefix="a5v7_mf_")
        try:
            repo = os.path.join(td, "repo")
            for rel in (cb.FROZEN_UEL_REL, cb.EXPERIMENTAL_RESTART_UEL_REL):
                src = os.path.join(REAL_REPO, rel)
                dst = os.path.join(repo, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            campaign_root = os.path.join(
                repo, "models", "pandey_kumar_mode1",
                "328_agent5_case3_e2e_campaign", "staged_campaign")
            os.makedirs(campaign_root, exist_ok=True)
            desc = os.path.join(td, "cb_exec_mode_v2.txt")
            spm.write_exec_mode_descriptor_file(
                desc, mode=spm.EXEC_MODE_FRESH, job_name="J1",
                pred=spm.MODE_DESCRIPTOR_NONE, nphys=16335,
                pred_dir=spm.MODE_DESCRIPTOR_NONE)
            deck = os.path.join(td, "deck.inp")
            with open(deck, "w", encoding="utf-8") as f:
                f.write("*HEADING\nSYNTHETIC A5 V7 MANIFEST TEST\n*STEP\n*END STEP\n")
            mdir = os.path.join(campaign_root, "m")
            manifest = cb.build_slot_manifest(
                mdir, "A5_V7_TEST", env, "J1", "DATACHECK", ce.PHASE_HOLD,
                ce.SLOT_HOLD_DC, 0, deck,
                os.path.join(repo, cb.EXPERIMENTAL_RESTART_UEL_REL),
                "OFFLINE_BOUNDED_COMMAND_ONLY",
                extra_files=[desc],
                expected_uel_sha256=cb.EXPERIMENTAL_RESTART_UEL_SHA256,
                extra_batch_fields={
                    "staged_configuration": spm.CONFIG_EXPERIMENTAL_HOLD,
                    "mode_descriptor_sha256": spm.read_exec_mode_descriptor_file(
                        desc)["sha256"],
                })
            self.assertIn("cb_exec_mode_v2.txt", manifest["files"])
            # the clean manifest is accepted by the production validator
            v = cb.validate_manifest(manifest["manifest_path"], env, repo_root=repo)
            self.assertEqual(v["job"]["slot"], ce.SLOT_HOLD_DC)
            with open(manifest["manifest_path"], "r", encoding="utf-8") as f:
                m = json.load(f)
            self.assertFalse(m["physical_release_authorized"])
            m_nosha = dict(m)
            m_nosha.pop("mode_descriptor_sha256")
            m_nosha["manifest_self_sha256"] = cb.manifest_self_sha256(m_nosha)
            p = os.path.join(mdir, "NO_DESC.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(m_nosha, f)
            with self.assertRaises(cb.ManifestValidationError) as cm:
                cb.validate_manifest(p, env, repo_root=repo)
            self.assertIn("MANIFEST_MODE_DESCRIPTOR_SHA256_MISSING", str(cm.exception))
            # superseded identity declared in a manifest -> MUST NOT RUN
            m_sup = dict(m)
            m_sup["experimental_uel_sha256"] = (
                spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256)
            m_sup["manifest_self_sha256"] = cb.manifest_self_sha256(m_sup)
            p2 = os.path.join(mdir, "SUPERSEDED.json")
            with open(p2, "w", encoding="utf-8") as f:
                json.dump(m_sup, f)
            with self.assertRaises(cb.ManifestValidationError) as cm:
                cb.validate_manifest(p2, env, repo_root=repo)
            self.assertIn("MANIFEST_EXPERIMENTAL_UEL_SUPERSEDED_MUST_NOT_RUN",
                          str(cm.exception))
        finally:
            shutil.rmtree(td, ignore_errors=True)
        # forward authorization pinning the superseded identity is refused
        receipt = make_receipt()
        auth = spm.build_forward_authorization(
            receipt, spm.STAGE_FORWARD_DC, "A6" * 32, 5000, 1,
            spm.EVIDENCE_CLASS_OFFLINE_FIXTURE, {})
        sup_auth = dict(auth, forward_uel_sha256=(
            spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256))
        sup_auth = spm.finalize(sup_auth, key="authorization_sha256")
        issues = spm.validate_forward_authorization(
            sup_auth, spm.STAGE_FORWARD_DC, "A6" * 32,
            spm.SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
            allow_offline_fixture=True)
        self.assertIn(spm.CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
                      [i["category"] for i in issues])

    def test_manifest_package_pin_mismatch_requires_supersession(self):
        verified = spm.verify_rc03_stage_manifest_package(REAL_REPO)
        self.assertTrue(verified["verified"])
        self.assertEqual(len(verified["stages"]), 4)
        td = tempfile.mkdtemp(prefix="a5v7_pins_")
        try:
            repo = os.path.join(td, "repo")
            for rel in (spm.RC03_FREEZE_RECORD_REL, spm.RC03_SOURCE_DIFF_REL,
                        spm.RC03_STAGE_MANIFEST_INDEX_REL):
                src = os.path.join(REAL_REPO, rel)
                dst = os.path.join(repo, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)
            for pin in spm.RC03_STAGE_MANIFEST_PINS:
                rel = spm.RC03_STAGE_MANIFESTS_REL_DIR + "/" + pin["file"]
                dst = os.path.join(repo, rel.replace("/", os.sep))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(os.path.join(REAL_REPO, rel), dst)
            # clean copy verifies (C07 deck is absent -> checked only if present)
            self.assertTrue(spm.verify_rc03_stage_manifest_package(repo)["verified"])
            # silent byte change in one stage manifest -> pin mismatch
            target = os.path.join(
                repo, (spm.RC03_STAGE_MANIFESTS_REL_DIR + "/" +
                       spm.RC03_STAGE_MANIFEST_PINS[1]["file"]).replace("/", os.sep))
            with open(target, "ab") as f:
                f.write(b"\n")
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.verify_rc03_stage_manifest_package(repo)
            self.assertEqual(cm.exception.category, spm.CAT_MANIFEST_PIN_MISMATCH)
            self.assertIn("versioned supersession", cm.exception.detail)
            # restore, then change the index bytes -> pin mismatch
            shutil.copyfile(
                os.path.join(REAL_REPO,
                             spm.RC03_STAGE_MANIFESTS_REL_DIR + "/" +
                             spm.RC03_STAGE_MANIFEST_PINS[1]["file"]),
                target)
            idx = os.path.join(
                repo, spm.RC03_STAGE_MANIFEST_INDEX_REL.replace("/", os.sep))
            with open(idx, "ab") as f:
                f.write(b" ")
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.verify_rc03_stage_manifest_package(repo)
            self.assertEqual(cm.exception.category, spm.CAT_MANIFEST_PIN_MISMATCH)
            # missing pinned manifest -> pin mismatch
            shutil.copyfile(os.path.join(REAL_REPO, spm.RC03_STAGE_MANIFEST_INDEX_REL),
                            idx)
            os.remove(os.path.join(
                repo, (spm.RC03_STAGE_MANIFESTS_REL_DIR + "/" +
                       spm.RC03_STAGE_MANIFEST_PINS[0]["file"]).replace("/", os.sep)))
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.verify_rc03_stage_manifest_package(repo)
            self.assertEqual(cm.exception.category, spm.CAT_MANIFEST_PIN_MISMATCH)
        finally:
            shutil.rmtree(td, ignore_errors=True)


class TestRC03ModeDescriptorContract(unittest.TestCase):
    def test_fresh_restart_stage_mapping_and_build(self):
        self.assertEqual(spm.stage_exec_mode(spm.STAGE_HOLD_DC), spm.EXEC_MODE_FRESH)
        self.assertEqual(spm.stage_exec_mode(spm.STAGE_HOLD_SOLVE), spm.EXEC_MODE_FRESH)
        self.assertEqual(spm.stage_exec_mode(spm.STAGE_FORWARD_DC), spm.EXEC_MODE_RESTART)
        self.assertEqual(spm.stage_exec_mode(spm.STAGE_FORWARD_SOLVE),
                         spm.EXEC_MODE_RESTART)
        self.assertIsNone(spm.stage_exec_mode(spm.STAGE_HOLD_GATE))
        td = tempfile.mkdtemp(prefix="a5v7_desc_")
        try:
            for pin in spm.RC03_STAGE_MANIFEST_PINS:
                stage = pin["stage"]
                text = spm.build_exec_mode_descriptor_text(
                    mode=pin["mode"], job_name=pin["job_name"],
                    pred=pin["pred"], nphys=16335,
                    pred_dir=("SAME" if pin["pred_dir"].startswith("SAME")
                              else "NONE"))
                expected = list(pin["required_descriptor_lines"])
                if expected[5].startswith("pred_dir=SAME"):
                    expected[5] = "pred_dir=SAME"
                self.assertEqual(text.splitlines(), expected, pin["file"])
                # round trip on disk + validation against the stage contract
                path = os.path.join(td, "cb_exec_mode_v2.txt")
                info = spm.write_exec_mode_descriptor_file(
                    path, mode=pin["mode"], job_name=pin["job_name"],
                    pred=pin["pred"], nphys=16335,
                    pred_dir=("SAME" if pin["pred_dir"].startswith("SAME")
                              else "NONE"))
                self.assertEqual(info["sha256"], sha(path))
                self.assertEqual(spm.validate_exec_mode_descriptor_file(
                    path, stage=stage, expected_job=pin["job_name"],
                    expected_pred=pin["pred"], expected_nphys=16335), [])
        finally:
            shutil.rmtree(td, ignore_errors=True)
        with self.assertRaises(spm.StagedPhaseError):
            spm.stage_exec_mode("UNREGISTERED")

    def test_descriptor_missing_fails_closed(self):
        td = tempfile.mkdtemp(prefix="a5v7_desc_")
        try:
            missing = os.path.join(td, "cb_exec_mode_v2.txt")
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.read_exec_mode_descriptor_file(missing)
            self.assertEqual(cm.exception.category, spm.CAT_MODE_DESCRIPTOR_MISSING)
            issues = spm.validate_exec_mode_descriptor_file(missing)
            self.assertEqual(issues[0]["category"], spm.CAT_MODE_DESCRIPTOR_MISSING)
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.read_exec_mode_descriptor_file(None)
            self.assertEqual(cm.exception.category, spm.CAT_MODE_DESCRIPTOR_MISSING)
        finally:
            shutil.rmtree(td, ignore_errors=True)

    def test_descriptor_malformed_fails_closed(self):
        good = spm.build_exec_mode_descriptor_text(
            mode=spm.EXEC_MODE_FRESH, job_name="J", pred="NONE", nphys=16335,
            pred_dir="NONE")
        cases = [
            good.replace("A6EXECMODE v2", "A6EXECMODE v1"),
            good.replace("mode=FRESH", "mode=UNKNOWN"),
            good.replace("job=J", "job="),
            good.replace("nphys=16335", "nphys=abc"),
            good.replace("nphys=16335", "nphys=0"),
            "\n".join(good.splitlines()[:5]) + "\n",        # only 5 lines
            "",
            good + "EXTRA GARBAGE\n",                         # trailing content
            good.replace("pred_dir=NONE", "preddir=NONE"),
        ]
        for text in cases:
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.parse_exec_mode_descriptor_text(text)
            self.assertIn(cm.exception.category,
                          (spm.CAT_MODE_DESCRIPTOR_MALFORMED,
                           spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY), repr(text))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_exec_mode_descriptor_text(good.encode("ascii"))
        self.assertEqual(cm.exception.category, spm.CAT_MODE_DESCRIPTOR_MALFORMED)

    def test_descriptor_contradictory_fails_closed(self):
        contradictory = [
            # FRESH with a predecessor
            "A6EXECMODE v2\nmode=FRESH\njob=J\npred=P\nnphys=16335\npred_dir=NONE\n",
            "A6EXECMODE v2\nmode=FRESH\njob=J\npred=NONE\nnphys=16335\npred_dir=SAME\n",
            # RESTART without pred / without pred_dir / relative pred_dir
            "A6EXECMODE v2\nmode=RESTART\njob=J\npred=NONE\nnphys=16335\npred_dir=SAME\n",
            "A6EXECMODE v2\nmode=RESTART\njob=J\npred=P\nnphys=16335\npred_dir=NONE\n",
            "A6EXECMODE v2\nmode=RESTART\njob=J\npred=P\nnphys=16335\npred_dir=rel/dir\n",
            "A6EXECMODE v2\nmode=RESTART\njob=J\npred=\nnphys=16335\npred_dir=SAME\n",
        ]
        for text in contradictory:
            with self.assertRaises(spm.StagedPhaseError) as cm:
                spm.parse_exec_mode_descriptor_text(text)
            self.assertEqual(cm.exception.category,
                             spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY, repr(text))
        # absolute pred_dir is accepted on RESTART
        parsed = spm.parse_exec_mode_descriptor_text(
            "A6EXECMODE v2\nmode=RESTART\njob=J\npred=P\nnphys=16335\n"
            "pred_dir=/scratch/pred\n")
        self.assertEqual(parsed["pred_dir"], "/scratch/pred")
        # stage / expected-value mismatches are contradictory
        fresh = spm.build_exec_mode_descriptor_text(
            mode=spm.EXEC_MODE_FRESH, job_name="J1", pred="NONE", nphys=16335,
            pred_dir="NONE")
        issues = spm.validate_exec_mode_descriptor_text(
            fresh, stage=spm.STAGE_FORWARD_DC)
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      [i["category"] for i in issues])
        issues = spm.validate_exec_mode_descriptor_text(
            fresh, stage=spm.STAGE_HOLD_DC, expected_job="OTHER")
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      [i["category"] for i in issues])
        issues = spm.validate_exec_mode_descriptor_text(
            fresh, stage=spm.STAGE_HOLD_DC, expected_nphys=2)
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      [i["category"] for i in issues])
        restart = spm.build_exec_mode_descriptor_text(
            mode=spm.EXEC_MODE_RESTART, job_name="J3",
            pred="c3_c07q_a1_s2_hold_solve", nphys=16335, pred_dir="SAME")
        issues = spm.validate_exec_mode_descriptor_text(
            restart, stage=spm.STAGE_FORWARD_DC, expected_pred="WRONG")
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      [i["category"] for i in issues])
        issues = spm.validate_exec_mode_descriptor_text(
            restart, stage=spm.STAGE_FORWARD_DC, expected_pred_dir="OTHER")
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      [i["category"] for i in issues])

    def test_build_stage_descriptor_contract_helper(self):
        cfg = {"campaign_id": "C3-A5-V6-SYNTH", "expected_record_count": 2}
        d1 = cb.build_stage_mode_descriptor(0, spm.STAGE_HOLD_DC,
                                            spm.CONFIG_EXPERIMENTAL_HOLD, cfg)
        self.assertEqual(d1["mode"], "FRESH")
        self.assertEqual(d1["pred"], "NONE")
        self.assertEqual(d1["pred_dir"], "NONE")
        self.assertEqual(d1["nphys"], 2)
        self.assertEqual(d1["job"], cb.stage_job_name(
            "C3-A5-V6-SYNTH", 0, spm.STAGE_HOLD_DC))
        d3 = cb.build_stage_mode_descriptor(0, spm.STAGE_FORWARD_DC,
                                            spm.CONFIG_EXPERIMENTAL_HOLD, cfg)
        self.assertEqual(d3["mode"], "RESTART")
        self.assertEqual(d3["pred"], cb.stage_predecessor_job_name(
            "C3-A5-V6-SYNTH", 0))
        self.assertEqual(d3["pred_dir"], "SAME")
        self.assertTrue(cb.stage_mode_descriptor_required(
            spm.STAGE_FORWARD_SOLVE, spm.CONFIG_FROZEN_HOLD))
        self.assertFalse(cb.stage_mode_descriptor_required(
            spm.STAGE_HOLD_SOLVE, spm.CONFIG_FROZEN_HOLD))
        self.assertTrue(cb.stage_mode_descriptor_required(
            spm.STAGE_HOLD_SOLVE, spm.CONFIG_EXPERIMENTAL_HOLD))


class TestRC03SnapshotV2Contract(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v7_snap2_")
        self.path = os.path.join(self.td, spm.SNAPSHOT_FILENAME)
        self.receipt_path = os.path.join(self.td, spm.HOLD_RECEIPT_V2_FILENAME)

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def write(self, **kw):
        args = dict(step=1, increment=17, d_values=[0.35, 0.70],
                    h_gp=[[1.1, 2.5], [1.2, 2.5], [1.3, 2.5], [1.4, 2.5]],
                    e_frac=[0.01, 0.02], e_elas=[0.3, 0.4], psi_f=[0.1, 0.2],
                    psi_e=[0.05, 0.06], etype=[1, 3], cdig=[11, 22],
                    terminal_time=0.5, step_time=0.1, hold_job="HOLDJOB",
                    nphys=2, marker_bytes=4)
        args.update(kw)
        return spm.write_committed_state_snapshot_file(self.path, **args)

    def test_snapshot_v2_layout_roundtrip_and_byte_formula(self):
        info = self.write()
        self.assertEqual(spm.snapshot_v2_expected_bytes(2, 4), 156 + 88 * 2 + 22 * 4)
        self.assertEqual(info["bytes"], 156 + 88 * 2 + 22 * 4)
        self.assertEqual(info["bytes"], 132 + 72 + 24 + 24 + 24 + 24 + 24 + 16 + 16
                         + 24 + 40)
        parsed = spm.parse_committed_state_snapshot_file(
            self.path, expected_record_count=2, expected_nphys=2,
            expected_hold_job="HOLDJOB", expected_marker_bytes=4)
        self.assertEqual(parsed["magic"], spm.SNAPSHOT_MAGIC)
        self.assertEqual(parsed["version"], 2)
        self.assertEqual(parsed["snapshot_contract_version"], 2)
        self.assertEqual(parsed["record_count"], 2)
        self.assertEqual(parsed["nphys_decl"], 2)
        self.assertEqual(parsed["hold_job"], "HOLDJOB")
        self.assertEqual(parsed["marker_bytes"], 4)
        self.assertEqual(parsed["step"], 1)
        self.assertEqual(parsed["increment"], 17)
        self.assertEqual(parsed["digest_hex"], info["digest_hex"])
        self.assertTrue(parsed["element_identity_ok"])
        self.assertEqual(parsed["evaluated_elements"], 2)
        self.assertEqual(parsed["etype_counts"], {"1": 1, "3": 1})

    def test_snapshot_v2_marker_bytes_8_roundtrip(self):
        info = self.write(marker_bytes=8)
        self.assertEqual(info["bytes"], 156 + 88 * 2 + 22 * 8)
        parsed = spm.parse_committed_state_snapshot_file(
            self.path, expected_record_count=2, expected_marker_bytes=8)
        self.assertEqual(parsed["marker_bytes"], 8)
        # the wrong expected marker size is refused (measured fingerprint)
        with self.assertRaises(spm.StagedPhaseError):
            spm.parse_committed_state_snapshot_file(
                self.path, expected_record_count=2, expected_marker_bytes=4)

    def test_snapshot_v2_structure_fail_closed(self):
        self.write()
        with open(self.path, "rb") as f:
            raw = bytearray(f.read())
        # corrupt the trailer sentinel (last record payload begins near the end)
        trailer_payload = len(raw) - 4 - 32
        raw[trailer_payload] = ord("X")
        with open(self.path, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        # trailing data after the trailer is refused
        self.write()
        with open(self.path, "ab") as f:
            f.write(b"\x04\x00\x00\x00ABCD\x04\x00\x00\x00")
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        # truncated payload
        self.write()
        with open(self.path, "rb") as f:
            raw = f.read()
        with open(self.path, "wb") as f:
            f.write(raw[:-10])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)

    def test_snapshot_v2_element_identity_and_mesh_checks(self):
        # element identity record is NOT part of the value digest -> patch it
        self.write()
        with open(self.path, "rb") as f:
            raw = bytearray(f.read())
        identity_offset = 132 + 72 + 24 + 24 * 4  # header, H, d, 4 energy recs
        payload = identity_offset + 4
        raw[payload:payload + 4] = (99).to_bytes(4, "little")
        with open(self.path, "wb") as f:
            f.write(bytes(raw))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("element identity", cm.exception.detail)
        # zero mesh digest => unevaluated physical elements are refused
        self.write(cdig=[0, 22])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertTrue("unevaluated" in cm.exception.detail
                        or "mesh digest" in cm.exception.detail)
        # out-of-range element type mask is refused
        self.write(etype=[1, 7])
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        self.assertIn("type", cm.exception.detail)
        # declared nphys mismatch is refused
        self.write(nphys=3)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_committed_state_snapshot_file(self.path, expected_record_count=2)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)

    def test_snapshot_v2_receipt_manifest_roundtrip_and_finalisation(self):
        info = self.write()
        rinfo = spm.write_hold_receipt_v2_manifest(self.receipt_path, info)
        self.assertEqual(rinfo["sha256"], sha(self.receipt_path))
        self.assertTrue(rinfo["finalised"])
        with open(self.receipt_path, "r", encoding="ascii") as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[0], "A6HOLD_RECEIPT v2")
        self.assertEqual(lines[-1], "ENDOFRECEIPT")
        self.assertEqual(len(lines), 17)
        parsed = spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertTrue(parsed["finalised"])
        self.assertEqual(parsed["hold_job"], "HOLDJOB")
        self.assertEqual(parsed["nrec"], 2)
        self.assertEqual(parsed["nphys_decl"], 2)
        self.assertEqual(parsed["step"], 1)
        self.assertEqual(parsed["increment"], 17)
        self.assertEqual(parsed["file_bytes"], info["bytes"])
        self.assertEqual(parsed["marker_bytes"], 4)
        self.assertEqual(parsed["digest_hex"], info["digest_hex"])
        self.assertEqual(parsed["wrote_at_lop"], 6)
        self.assertEqual(parsed["manifest_digest_hex"],
                         rinfo["manifest_digest_hex"])
        with open(self.receipt_path, "r", encoding="ascii") as f:
            good = f.read()
        # torn receipt: ENDOFRECEIPT absent -> refused (not finalised)
        torn = good.replace("ENDOFRECEIPT\n", "")
        with open(self.receipt_path, "w", encoding="ascii") as f:
            f.write(torn)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)
        self.assertIn("not finalised", cm.exception.detail)
        # tampered field breaks the self-digest
        tampered = good.replace("hold_job=HOLDJOB", "hold_job=OTHERJOB")
        with open(self.receipt_path, "w", encoding="ascii") as f:
            f.write(tampered)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)
        self.assertIn("self-digest", cm.exception.detail)
        # trailing data after the sentinel is refused
        with open(self.receipt_path, "w", encoding="ascii") as f:
            f.write(good + "TRAILING\n")
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)
        # wrong magic
        with open(self.receipt_path, "w", encoding="ascii") as f:
            f.write(good.replace("A6HOLD_RECEIPT v2", "A6HOLD_RECEIPT v1", 1))
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)
        # missing receipt manifest is refused
        os.remove(self.receipt_path)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(cm.exception.category, spm.CAT_MISSING_COMMITTED_HISTORY)

    def test_snapshot_v2_pair_and_controller_sha_binding(self):
        info = self.write()
        rinfo = spm.write_hold_receipt_v2_manifest(self.receipt_path, info)
        identity = spm.snapshot_v2_identity_from_files(
            self.path, self.receipt_path, expected_record_count=2,
            expected_nphys=2, expected_marker_bytes=4,
            expected_hold_job="HOLDJOB", expected_step=1, expected_increment=17,
            expected_snapshot_sha256=info["sha256"],
            expected_hold_receipt_manifest_sha256=rinfo["sha256"])
        self.assertEqual(identity["file_sha256"], info["sha256"])
        self.assertEqual(identity["snapshot_sha256"], info["sha256"])
        self.assertEqual(identity["hold_receipt_manifest_sha256"], rinfo["sha256"])
        self.assertEqual(identity["snapshot_contract_version"], 2)
        self.assertEqual(identity["receipt_manifest_digest_hex"],
                         rinfo["manifest_digest_hex"])
        self.assertEqual(spm.validate_snapshot_v2_binding(
            identity, expected_snapshot_sha256=info["sha256"],
            expected_hold_receipt_manifest_sha256=rinfo["sha256"],
            expected_hold_job="HOLDJOB"), [])
        # controller-pinned snapshot sha mismatch
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.snapshot_v2_identity_from_files(
                self.path, self.receipt_path, expected_record_count=2,
                expected_nphys=2, expected_hold_job="HOLDJOB",
                expected_step=1, expected_increment=17,
                expected_snapshot_sha256="FF" * 32)
        self.assertEqual(cm.exception.category, spm.CAT_CORRUPTED_SNAPSHOT)
        # controller-pinned receipt manifest sha mismatch
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.snapshot_v2_identity_from_files(
                self.path, self.receipt_path, expected_record_count=2,
                expected_nphys=2, expected_hold_job="HOLDJOB",
                expected_step=1, expected_increment=17,
                expected_hold_receipt_manifest_sha256="FF" * 32)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)
        # wrong hold_job binding
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.snapshot_v2_identity_from_files(
                self.path, self.receipt_path, expected_record_count=2,
                expected_nphys=2, expected_hold_job="WRONGJOB",
                expected_step=1, expected_increment=17)
        self.assertEqual(cm.exception.category, spm.CAT_INCORRECT_OLDJOB)
        # receipt written for a different directory (moved pair) is refused
        other = os.path.join(self.td, "elsewhere")
        os.makedirs(other, exist_ok=True)
        moved = os.path.join(other, spm.SNAPSHOT_FILENAME)
        shutil.copyfile(self.path, moved)
        with self.assertRaises(spm.StagedPhaseError) as cm:
            spm.snapshot_v2_identity_from_files(
                moved, self.receipt_path, expected_record_count=2,
                expected_nphys=2, expected_hold_job="HOLDJOB",
                expected_step=1, expected_increment=17)
        self.assertEqual(cm.exception.category,
                         spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST)

    def test_snapshot_v2_pair_cross_checks(self):
        info = self.write()
        rinfo = spm.write_hold_receipt_v2_manifest(self.receipt_path, info)
        snap = spm.parse_committed_state_snapshot_file(
            self.path, expected_record_count=2)
        rcpt = spm.parse_hold_receipt_v2_manifest_file(self.receipt_path)
        self.assertEqual(spm.validate_snapshot_v2_pair(
            snap, rcpt, expected_hold_job="HOLDJOB", expected_dir=self.td,
            expected_snapshot_path=self.path), [])
        # wrong nrec in the receipt (regenerated with a mismatching value)
        for field, value in (("nrec", 3), ("step", 2), ("increment", 18),
                             ("file_bytes", 1), ("marker_bytes", 8),
                             ("digest_hex", "00" * 8), ("hold_job", "OTHER")):
            r2 = dict(rcpt)
            r2[field] = value
            issues = spm.validate_snapshot_v2_pair(snap, r2)
            self.assertTrue(issues, field)
        self.assertEqual(rinfo["sha256"], rcpt["sha256"])


class TestRC03StagedBackendContract(StagedFixture):
    def _gate(self, backend, prep, hold_record, cfg=None):
        return backend.evaluate_terminal_hold_gate(
            0, hold_record,
            hold_pbs_job_id=backend.machine.pbs_job_ids[spm.STAGE_HOLD_SOLVE],
            hold_manifest_path=prep["slots"][spm.STAGE_HOLD_SOLVE]["manifest_path"],
            hold_input_sha256=prep["slots"][spm.STAGE_HOLD_SOLVE]["input_deck_sha256"],
            forward_deck_path=prep["forward_deck"]["deck_path"],
            cfg=cfg or self.cfg)

    def test_four_stage_descriptors_are_written_and_bound(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        for pin in spm.RC03_STAGE_MANIFEST_PINS[:2]:
            stage = pin["stage"]
            p = backend._mode_descriptor_path(0, stage)
            d = spm.read_exec_mode_descriptor_file(p)
            self.assertEqual(d["mode"], "FRESH")
            self.assertEqual(d["pred"], "NONE")
            self.assertEqual(d["pred_dir"], "NONE")
            self.assertEqual(d["job"], cb.stage_job_name(
                ENV["campaign_id"], 0, stage))
        for pin in spm.RC03_STAGE_MANIFEST_PINS[2:]:
            stage = pin["stage"]
            p = backend._mode_descriptor_path(0, stage)
            d = spm.read_exec_mode_descriptor_file(p)
            self.assertEqual(d["mode"], "RESTART")
            self.assertEqual(d["pred"], self.hold_job_name)
            self.assertEqual(d["pred_dir"], "SAME")
            self.assertEqual(d["job"], cb.stage_job_name(
                ENV["campaign_id"], 0, stage))
        # every experimental manifest hashes its descriptor file
        work = backend._workdir(0)
        for slot in (ce.SLOT_HOLD_DC, ce.SLOT_HOLD_SOLVE,
                     ce.SLOT_FORWARD_DC, ce.SLOT_FORWARD_SOLVE):
            mpath = os.path.join(
                work, "manifest_" + slot,
                "A5_V5_%s_C00_%s_MANIFEST.json"
                % (ENV["campaign_id"].replace("-", "_"), slot))
            with open(mpath, "r", encoding="utf-8") as f:
                m = json.load(f)
            self.assertIn("cb_exec_mode_v2.txt", m["files"], slot)
            self.assertEqual(m["files"]["cb_exec_mode_v2.txt"],
                             m["mode_descriptor_sha256"].lower(), slot)
            self.assertFalse(m["physical_release_authorized"], slot)
            self.assertFalse(m["production_uel_replacement_authorized"], slot)
        # forward authorizations carry the descriptor sha
        for stage in (spm.STAGE_FORWARD_DC, spm.STAGE_FORWARD_SOLVE):
            with open(os.path.join(
                    backend._staged_workdir(0),
                    "FORWARD_AUTHORIZATION_%s_C00.json" % stage),
                    "r", encoding="utf-8") as f:
                auth = json.load(f)
            self.assertEqual(auth["mode_descriptor_sha256"],
                             spm.read_exec_mode_descriptor_file(
                                 backend._mode_descriptor_path(0, stage))["sha256"])
            self.assertEqual(auth["exec_mode"], "RESTART")
            self.assertFalse(auth["physical_release_authorized"])
            self.assertFalse(auth["production_uel_replacement_authorized"])
            self.assertEqual(auth["forward_uel_sha256"],
                             spm.EXPERIMENTAL_RESTART_UEL_SHA256)

    def test_gate_fails_closed_when_hold_descriptor_missing(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep, hold_record = self.run_to_gate(backend, self.cfg)
        os.remove(backend._mode_descriptor_path(0, spm.STAGE_HOLD_SOLVE))
        gate = self._gate(backend, prep, hold_record)
        self.assertFalse(gate["ok"])
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_MISSING, self.cats(gate["issues"]))
        self.assertEqual(gate["receipt"]["gate_status"], "FAIL")
        self.assertEqual(len(self.calls["runner"]), 2)

    def test_gate_fails_closed_when_hold_descriptor_contradictory(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep, hold_record = self.run_to_gate(backend, self.cfg)
        p = backend._mode_descriptor_path(0, spm.STAGE_HOLD_SOLVE)
        # a syntactically valid descriptor that contradicts the stage contract
        with open(p, "w", encoding="ascii") as f:
            f.write("A6EXECMODE v2\nmode=RESTART\njob=x\npred=y\n"
                    "nphys=2\npred_dir=SAME\n")
        gate = self._gate(backend, prep, hold_record)
        self.assertFalse(gate["ok"])
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                      self.cats(gate["issues"]))
        # malformed descriptor bytes
        with open(p, "w", encoding="ascii") as f:
            f.write("NOT A DESCRIPTOR\n")
        gate2 = self._gate(backend, prep, hold_record)
        self.assertFalse(gate2["ok"])
        self.assertIn(spm.CAT_MODE_DESCRIPTOR_MALFORMED,
                      self.cats(gate2["issues"]))

    def test_gate_fails_closed_on_controller_sha_mismatch(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep, hold_record = self.run_to_gate(backend, self.cfg)
        cfg = dict(self.cfg, expected_snapshot_sha256="FF" * 32)
        gate = self._gate(backend, prep, hold_record, cfg=cfg)
        self.assertFalse(gate["ok"])
        self.assertIn(spm.CAT_CORRUPTED_SNAPSHOT, self.cats(gate["issues"]))
        backend2 = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep2, hold_record2 = self.run_to_gate(backend2, self.cfg)
        cfg2 = dict(self.cfg, expected_hold_receipt_manifest_sha256="FF" * 32)
        gate2 = self._gate(backend2, prep2, hold_record2, cfg=cfg2)
        self.assertFalse(gate2["ok"])
        self.assertIn(spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
                      self.cats(gate2["issues"]))

    def test_gate_fails_closed_when_receipt_manifest_tampered_or_missing(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        prep, hold_record = self.run_to_gate(backend, self.cfg)
        with open(self.receipt_manifest_path, "r", encoding="ascii") as f:
            good = f.read()
        with open(self.receipt_manifest_path, "w", encoding="ascii") as f:
            f.write(good.replace("hold_job=", "hold_job=X", 1))
        gate = self._gate(backend, prep, hold_record)
        self.assertFalse(gate["ok"])
        self.assertIn(spm.CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
                      self.cats(gate["issues"]))
        with open(self.receipt_manifest_path, "w", encoding="ascii") as f:
            f.write(good)
        os.remove(self.receipt_manifest_path)
        gate2 = self._gate(backend, prep, hold_record)
        self.assertFalse(gate2["ok"])
        self.assertIn(spm.CAT_MISSING_COMMITTED_HISTORY,
                      self.cats(gate2["issues"]))

    def test_forward_preparation_refuses_tampered_descriptor(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        # tampering with the staged descriptor invalidates its manifest hash
        mpath = os.path.join(
            backend._workdir(0), "manifest_" + ce.SLOT_FORWARD_SOLVE,
            "A5_V5_%s_C00_%s_MANIFEST.json"
            % (ENV["campaign_id"].replace("-", "_"), ce.SLOT_FORWARD_SOLVE))
        staged_desc = os.path.join(os.path.dirname(mpath), "cb_exec_mode_v2.txt")
        with open(staged_desc, "a", encoding="ascii") as f:
            f.write("TAMPER\n")
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(mpath, self.env, repo_root=self.repo)
        self.assertIn("MANIFEST_ARTIFACT_HASH_MISMATCH", str(cm.exception))

    def test_full_cycle_keeps_physical_release_false(self):
        backend = self.make_backend(configuration=spm.CONFIG_EXPERIMENTAL_HOLD)
        res = backend.run_staged_cycle(0, self.cfg)
        self.assertTrue(res["ok"], res["issues"])
        self.assertFalse(res["physical_release_authorized"])
        self.assertFalse(res["production_uel_replacement_authorized"])
        self.assertEqual(res["pbs_authorized"], 0)
        self.assertEqual(res["pbs_consumed"], 0)
        self.assertEqual(res["experimental_uel_sha256"],
                         spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        for stage in spm.PBS_STAGES:
            rec = res["stages"][stage]
            self.assertFalse(rec["physical_release_authorized"], stage)
            self.assertFalse(rec["production_uel_replacement_authorized"], stage)
            self.assertEqual(rec["uel_sha256"], spm.EXPERIMENTAL_RESTART_UEL_SHA256)
        with open(os.path.join(backend._staged_workdir(0),
                               "HOLD_ACCEPTANCE_RECEIPT_C00.json"),
                  "r", encoding="utf-8") as f:
            rc = json.load(f)
        self.assertFalse(rc["physical_release_authorized"])
        self.assertEqual(rc["snapshot_contract_version"], 2)
        self.assertEqual(rc["rc03_mode_descriptor_sha256"],
                         spm.read_exec_mode_descriptor_file(
                             backend._mode_descriptor_path(0, spm.STAGE_HOLD_SOLVE))["sha256"])
        snap = rc["restart_snapshot"]
        self.assertEqual(snap["snapshot_contract_version"], 2)
        self.assertEqual(snap["file_sha256"], self.snapshot_info["sha256"])
        self.assertEqual(snap["hold_receipt_manifest_sha256"],
                         self.receipt_manifest_info["sha256"])
        self.assertTrue(spm.valid_sha(snap["file_sha256"]))
        self.assertTrue(spm.valid_sha(snap["hold_receipt_manifest_sha256"]))
        self.assertIn("PRECOND-1", " ".join(rc["open_release_preconditions"]))
        joined = " ".join(rc["open_release_preconditions"])
        for needle in ("A6-C07-RC-03", "A6-C07-RC-05", "PRECOND-4",
                       "ORCH47-C07-01", "A6-C07-RC-04", "A6-C07-RC-07"):
            self.assertIn(needle, joined)



if __name__ == "__main__":
    unittest.main(verbosity=2)
