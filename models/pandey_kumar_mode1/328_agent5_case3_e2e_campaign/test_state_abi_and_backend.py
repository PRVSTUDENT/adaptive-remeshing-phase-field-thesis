"""Offline qualification v5: state ABI, donor->receiver propagation, concrete backend.

SYNTHETIC fixtures for the bounded backend scenario (clearly labelled); the
committed trace record (A5_DONOR_TO_RECEIVER_TRACE_V1.json) is checked against
the real authenticated C06/C07 artifacts. 0 PBS; no HPC; mocked scheduler and
Abaqus subprocess boundaries only.
"""
import hashlib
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
import state_abi as abi  # noqa: E402

REAL_REPO = cb.REPO_ROOT
ENV = {
    "campaign_id": "C3-A5-V5-SYNTH", "authorization_sha256": "3F" * 32,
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


def sha(path):
    return cb.file_sha256(path)


class TestStateABI(unittest.TestCase):
    def test_abi_table_covers_all_jtypes_and_required_sections(self):
        for jt in (1, 2, 3, 4):
            row = abi.STATE_ABI[jt]
            for section in ("fresh_initialization", "runtime_state",
                            "terminal_extraction_uel_svars", "restart_restoration",
                            "visualization_umat"):
                self.assertIn(section, row, "%d/%s" % (jt, section))
            # frozen CE8D5EDC has no restart restoration path
            self.assertFalse(row["restart_restoration"]["supported_under_frozen_uel"])
        # quad fresh init reads SVARS(9..12); triangle reads SVARS(7..9)
        self.assertEqual(abi.STATE_ABI[1]["fresh_initialization"]["reads_svars_1based"],
                         [9, 10, 11, 12])
        self.assertEqual(abi.STATE_ABI[3]["fresh_initialization"]["reads_svars_1based"],
                         [7, 8, 9])
        # triangle terminal H slots exclude slot 7 (D_AVG)
        self.assertTrue(abi.STATE_ABI[3]["terminal_extraction_uel_svars"]["triangle_asymmetry"])
        self.assertEqual(
            abi.STATE_ABI[3]["terminal_extraction_uel_svars"]["canonical_history_slots_1based"],
            [8, 9, 16])
        self.assertIn(7, abi.STATE_ABI[3]["terminal_extraction_uel_svars"]["d_avg_slots_1based"])
        # mechanical elements never read SVARS at initialization
        for jt in (2, 4):
            self.assertEqual(abi.STATE_ABI[jt]["fresh_initialization"]["reads_svars_1based"], [])

    def test_frozen_uel_source_verification_passes(self):
        path = os.path.join(REAL_REPO, abi.FROZEN_UEL_REL_PATH)
        if not os.path.isfile(path):
            self.skipTest("frozen UEL source not present")
        rec = abi.verify_frozen_uel_source(path)
        self.assertTrue(rec["verified"], rec["failed_checks"])
        self.assertEqual(rec["sha256"], abi.FROZEN_UEL_SHA256)
        by_id = {c["id"]: c for c in rec["checks"]}
        self.assertEqual(by_id["LRESTART_UNUSED_IN_LOGIC"]["all_lines"], [63, 81])
        self.assertTrue(by_id["TRIANGLE_ASYMMETRY_CONFIRMED"]["ok"])
        self.assertTrue(by_id["NO_RESTART_RESTORATION_BRANCH"]["ok"])
        self.assertTrue(by_id["INIT_GATE_KSTEP1_KINC1"]["ok"])
        self.assertTrue(by_id["TRI_WRITE_SVARS_7_IS_D_AVG"]["ok"])
        self.assertTrue(by_id["QUAD_INIT_READS_SVARS_9_12"]["ok"])

    def test_build_init_record_quad_and_tri_slots(self):
        k = 1.0e-7
        d = 0.25
        rec = abi.build_init_record(abi.JTYPE_PHASE_QUAD, d, [1.0, 2.0, 3.0, 4.0], k_res=k)
        self.assertEqual(len(rec), 18)
        self.assertEqual(rec[0:4], [d] * 4)
        self.assertEqual(rec[4:8], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(rec[8:12], [1.0, 2.0, 3.0, 4.0])  # frozen init read 9..12
        self.assertEqual(abi.frozen_init_slots_read(1, rec), [1.0, 2.0, 3.0, 4.0])
        self.assertAlmostEqual(rec[14], (1 - d) ** 2 + k, places=15)
        self.assertEqual(rec[15], 1.0)
        self.assertEqual(rec[16:18], [0.0, 0.0])

        dt = 0.4
        h = 7.5
        tr = abi.build_init_record(abi.JTYPE_PHASE_TRI, dt, [h], k_res=k)
        self.assertEqual(tr[0:3], [dt, dt, dt])
        self.assertEqual(tr[3], 0.0)
        self.assertEqual(tr[4:9], [h] * 5)
        self.assertEqual(tr[9:12], [0.0, 0.0, 0.0])
        self.assertEqual(abi.frozen_init_slots_read(3, tr), [h, h, h])
        self.assertAlmostEqual(tr[14], (1 - dt) ** 2 + k, places=15)
        self.assertEqual(tr[15], h)

    def test_triangle_asymmetry_naive_copy_vs_correct_mapping(self):
        d, h = 0.42, 3.7
        g = (1 - d) ** 2 + 1e-7
        # frozen JTYPE 3 terminal WRITE layout (UEL L662-670):
        # 1=d_avg, 2=H, 7=D_AVG, 8=H, 9=H, 13/14=d_avg, 15=g, 16=H
        svars = [d, h, 0.0, 0.0, 0.0, 0.0, d, h, h, 0.0, 0.0, 0.0, d, d, g, h, 0.0, 0.0]
        term = abi.terminal_state_from_uel_svars(abi.JTYPE_PHASE_TRI, svars)
        self.assertAlmostEqual(term["d_avg"], d)
        self.assertAlmostEqual(term["h_gp"][0], h)  # from slot 8, not slot 7
        rec = abi.init_record_from_terminal(abi.JTYPE_PHASE_TRI, term)
        self.assertEqual(abi.frozen_init_slots_read(3, rec), [h, h, h])
        # the naive direct copy would feed slot 7 = D_AVG into the frozen init read
        naive = abi.naive_terminal_svars_to_init_svars(abi.JTYPE_PHASE_TRI, svars)
        self.assertAlmostEqual(naive["effective_h_1based_slots"]["7"], d)
        self.assertNotAlmostEqual(d, h)
        # companion UMAT STATEV channel is safe and uniform
        statev = [d, h] + [0.0] * 12 + [g, h, 0.0, 0.0, 0.0, 0.0]
        term2 = abi.terminal_state_from_umat_statev(abi.JTYPE_PHASE_TRI, statev)
        self.assertAlmostEqual(term2["d_avg"], d)
        self.assertAlmostEqual(term2["h_gp"][0], h)

    def test_terminal_to_receiver_type_mapping(self):
        tri_term = {"d_avg": 0.3, "h_gp": [2.0]}
        quad_rec = abi.init_record_from_terminal(abi.JTYPE_PHASE_QUAD, tri_term)
        self.assertEqual(abi.frozen_init_slots_read(1, quad_rec), [2.0] * 4)
        quad_term = {"d_avg": 0.3, "h_gp": [1.0, 2.0, 3.0, 4.0]}
        tri_rec = abi.init_record_from_terminal(abi.JTYPE_PHASE_TRI, quad_term)
        self.assertEqual(abi.frozen_init_slots_read(3, tri_rec), [1.0, 1.0, 1.0])
        with self.assertRaises(ValueError):
            abi.init_record_from_terminal(abi.JTYPE_MECH_QUAD, tri_term)
        with self.assertRaises(ValueError):
            abi.build_init_record(abi.JTYPE_PHASE_QUAD, 0.3, [1.0, 2.0])

    def test_c07_deck_initial_conditions_layout(self):
        deck = os.path.join(REAL_REPO, abi.C07_DECK_REL_PATH)
        if not os.path.isfile(deck):
            self.skipTest("C07 deck not present")
        res = abi.verify_c07_initial_conditions(deck)
        self.assertTrue(res["valid"], res["issues_sample"])
        self.assertEqual(res["phase_quad_elements"], 15938)
        self.assertEqual(res["phase_tri_elements"], 397)
        self.assertEqual(res["checked_quads"], 15938)
        self.assertEqual(res["checked_tris"], 397)
        self.assertEqual(res["tri_records_with_init_slot7_equal_slot8"], 397)
        self.assertEqual(res["quad_records_consistent"], 15938)


class TestDonorToReceiverTraceRecord(unittest.TestCase):
    """Checks the committed real-artifact trace record (no recomputation)."""

    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(HERE, "A5_DONOR_TO_RECEIVER_TRACE_V1.json")
        if not os.path.isfile(cls.path):
            raise unittest.SkipTest("trace record not built")
        with open(cls.path, "r", encoding="utf-8") as f:
            cls.tr = json.load(f)

    def test_record_identity_and_committed_authentication(self):
        tr = self.tr
        self.assertEqual(tr["record"], "A5_DONOR_TO_RECEIVER_TRACE_V1")
        auth = tr["committed_record_authentication"]
        self.assertTrue(all(c["ok"] for c in auth), [c for c in auth if not c["ok"]])
        ids = {c["id"] for c in auth}
        self.assertIn("DONOR_STATE_HASH_EQUALS_COMMITTED_MANIFEST", ids)
        self.assertIn("C07_DECK_HASH_EQUALS_COMMITTED_MANIFEST", ids)
        self.assertIn("QUALIFIED_TRANSFER_CODE_IDENTITY", ids)
        self.assertTrue(tr["frozen_uel_source_verification"]["verified"])
        self.assertEqual(tr["frozen_uel_source_verification"]["failed_checks"], [])

    def test_architecture_gate_and_forward_refusal(self):
        tr = self.tr
        g = tr["architecture_feasibility_gate"]
        self.assertEqual(g["gate_category"], ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        self.assertIn("BLK-A6-01", g["gate_detail"])
        self.assertIn("CE8D5EDC", g["gate_detail"])
        self.assertFalse(g["full_cycle_prepare_result"]["ok"])
        self.assertFalse(g["forward_phase_prepare_result"]["ok"])
        cats = [i["category"] for i in g["forward_phase_prepare_result"]["issues"]]
        self.assertIn(ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL, cats)
        self.assertEqual(g["agent6_reference"]["blocker"], "BLK-A6-01")

    def test_real_state_transfer_determinism_and_coverage(self):
        st = self.tr["state_transfer"]
        self.assertTrue(st["determinism_verified"])
        for k, v in st["expected_digests_independent_reproduction"].items():
            self.assertEqual(st["digests"][k], v, k)
        self.assertIn("init_records", st["digests"])
        self.assertEqual(st["counts"]["quad_records"], 15938)
        self.assertEqual(st["counts"]["tri_records"], 397)
        self.assertEqual(st["counts"]["total_records"], 16335)
        self.assertAlmostEqual(st["coverage"]["recip_d_max"], 0.9999506240618652, places=12)
        self.assertEqual(st["coverage"]["receiver_nodes"], 16364)
        ta = st["triangle_asymmetry"]
        self.assertEqual(ta["triangles"], 397)
        self.assertEqual(ta["correct_h_slots_1based"], [8, 9, 16])
        self.assertGreater(ta["abs_error_d_avg_vs_H"]["n_above_1e-4"], 0)

    def test_generated_initialization_matches_committed_c07_deck(self):
        ri = self.tr["receiver_initialization"]
        cmp_ = ri["generated_records_vs_committed_deck"]
        self.assertTrue(cmp_["all_within_tolerance"], cmp_)
        self.assertEqual(cmp_["generated_records"], 16335)
        self.assertEqual(cmp_["deck_records"], 16335)
        self.assertEqual(cmp_["matching_within_tolerance"], 16335)
        self.assertEqual(cmp_["mismatched_count"], 0)
        self.assertEqual(cmp_["missing_in_generated"], 0)
        maxdiff = max(float(v) for v in cmp_["max_abs_diff_per_slot_1based"].values())
        self.assertLess(maxdiff, 1.0e-4)
        ic = ri["committed_c07_deck_ic_layout_verification"]
        self.assertTrue(ic["valid"])
        self.assertEqual(ic["issue_count"], 0)
        self.assertEqual(ic["tri_records_with_init_slot7_equal_slot8"], 397)

    def test_hold_only_derivative_and_bounded_boundaries(self):
        hp = self.tr["hold_only_preparation"]
        self.assertTrue(hp["hold_only_deck"]["matches_agent6_preview"])
        self.assertEqual(hp["hold_only_deck"]["produced_sha256"],
                         hp["hold_only_deck"]["agent6_recorded_preview_sha256"])
        self.assertEqual(hp["hold_dc"]["phase"], "HOLD")
        self.assertEqual(hp["hold_solve"]["phase"], "HOLD")
        self.assertTrue(hp["hold_solve"]["solve_preconditions_validated"])
        cmd = self.tr["production_equivalent_command"]
        self.assertIn("Invoke-Mode1Execution.ps1", cmd["entrypoint_display"])
        self.assertIn("-ManifestPath", cmd["entrypoint_display"])
        self.assertIn("scripts\\hpc\\Invoke-Mode1Execution.ps1",
                      cmd["entrypoint_display"].replace("/", "\\"))
        b = self.tr["bounded_offline_boundaries"]
        self.assertTrue(b["runner_is_mock"] and b["poller_is_mock"] and b["harvester_is_mock"])
        self.assertTrue(b["submission"]["pbs_job_id"].startswith("OFFLINE-BOUNDED-MOCK"))
        self.assertEqual(b["poll"]["job_state"], "F")
        self.assertTrue(b["harvest"]["external_boundary_mock"])
        self.assertEqual(self.tr["authorization_label"]["pbs_consumed"], 0)
        self.assertFalse(self.tr["authorization_label"]["manifest_submission_authorized"])


class TestProductionManifestConvention(unittest.TestCase):
    """Verify our manifest hash conventions against the real committed manifest."""

    def test_self_hash_and_command_hash_conventions(self):
        p = os.path.join(
            REAL_REPO,
            "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
            "C3_PROSP_C07_AUTHORIZATION_R2.json")
        if not os.path.isfile(p):
            self.skipTest("C07 R2 authorization manifest not present")
        with open(p, "r", encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(cb.manifest_self_sha256(m), m["manifest_self_sha256"])
        job = m["jobs"][0]
        self.assertEqual(cb.command_sha256(job["command"]), job["command_sha256"])
        # our validator reproduces the PS1 files-hash rule on the real artifact set
        mdir = os.path.dirname(p)
        for name, declared in m["files"].items():
            fp = os.path.join(mdir, name)
            if os.path.isfile(fp):
                self.assertEqual(sha(fp).lower(), str(declared).lower(), name)


class TinyFixtureBase(unittest.TestCase):
    """Bounded offline scenario with a labelled synthetic tiny 2-element mesh.

    Only the scheduler / subprocess boundaries are mocked. The state-transfer
    functions, ABI mapping, deck transform, manifest construction and manifest
    validation are the real production-equivalent code paths.
    """

    def setUp(self):
        self.td = tempfile.mkdtemp(prefix="a5v5_")
        self.repo = os.path.join(self.td, "repo")
        # production-scope copy of read-only identities needed by the validator
        for rel in (cb.FROZEN_UEL_REL, cb.QUALIFIED_ORCH_REL, cb.ENTRYPOINT_REL):
            src = os.path.join(REAL_REPO, rel)
            dst = os.path.join(self.repo, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        self.campaign_root = os.path.join(
            self.repo, "models", "pandey_kumar_mode1", "328_agent5_case3_e2e_campaign",
            "bounded_campaign")
        os.makedirs(self.campaign_root, exist_ok=True)
        self.fixture_dir = os.path.join(self.td, "fixtures")
        os.makedirs(self.fixture_dir, exist_ok=True)
        self._write_fixtures()
        self.env = ce.CampaignEnvelope(ENV)
        self.calls = {"runner": [], "poller": [], "harvester": []}

    def tearDown(self):
        shutil.rmtree(self.td, ignore_errors=True)

    def _write_fixtures(self):
        # --- SYNTHETIC labelled tiny mesh: 1 quad + 1 tri -------------------
        nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
                 5: (2.0, 0.0), 6: (3.0, 0.0), 7: (2.5, 1.0)}
        quads = {1: (1, 2, 3, 4)}
        tris = {2: (5, 6, 7)}

        def mesh_inp(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write("** SYNTHETIC A5 V5 BOUNDED FIXTURE - NOT PHYSICAL DATA\n")
                f.write("*NODE\n")
                for nid in sorted(nodes):
                    f.write("%d, %.9e, %.9e\n" % (nid, nodes[nid][0], nodes[nid][1]))
                f.write("*ELEMENT, TYPE=CPE4, ELSET=PHYS_QUAD\n")
                f.write("1, 1, 2, 3, 4\n")
                f.write("*ELEMENT, TYPE=CPE3, ELSET=PHYS_TRI\n")
                f.write("2, 5, 6, 7\n")

        self.donor_mesh = os.path.join(self.fixture_dir, "SYNTH_DONOR_MESH.inp")
        self.receiver_phys = os.path.join(self.fixture_dir, "SYNTH_RECEIVER_PHYS.inp")
        mesh_inp(self.donor_mesh)
        mesh_inp(self.receiver_phys)

        # SYNTHETIC terminal state (labelled)
        self.terminal = {
            "record": "SYNTHETIC_A5_V5_BOUNDED_FIXTURE_NOT_PHYSICAL_DATA",
            "source_odb": "synthetic://a5_v5_bounded_fixture",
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

        # Expected receiver init records from hand-computed synthetic values:
        # quad: d_avg=mean(0.2,0.3,0.4,0.5)=0.35, H=[1.1,1.2,1.3,1.4]
        # tri : d_avg=mean(0.6,0.7,0.8)=0.7, H=mean(2.5,2.5,2.5)=2.5
        self.expected_init = {
            1: abi.build_init_record(1, 0.35, [1.1, 1.2, 1.3, 1.4]),
            2: abi.build_init_record(3, 0.7, [2.5]),
        }
        self.receiver_deck = os.path.join(self.fixture_dir, "SYNTH_RECEIVER_DECK.inp")
        with open(self.receiver_deck, "w", encoding="utf-8", newline="\n") as f:
            f.write("** SYNTHETIC A5 V5 BOUNDED FIXTURE DECK - NOT A PRODUCTION DECK\n")
            f.write("*NODE\n")
            for nid in sorted(nodes):
                f.write("%d, %.9e, %.9e\n" % (nid, nodes[nid][0], nodes[nid][1]))
            f.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n1, 1, 2, 3, 4\n")
            f.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n2, 5, 6, 7\n")
            f.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
            for eid in sorted(self.expected_init):
                sv = self.expected_init[eid]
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
        # pre-compute the expected hold-only derivative hash for the fixture
        tmp_hold = os.path.join(self.fixture_dir, "_expected_hold.inp")
        self.expected_hold_sha = cb.build_hold_only_deck(self.receiver_deck, tmp_hold)["sha256"]
        os.remove(tmp_hold)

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
        }

    def make_backend(self, runner=None, poller=None, harvester=None, cfg=None):
        calls = self.calls

        def _runner(argv):
            calls["runner"].append(list(argv))
            if runner is not None:
                return runner(argv)
            return {"pbs_job_id": "SYNTH-MOCK-JOB-0001", "exit_code": 0,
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
            return {"phase": "HOLD", "job_id": job_id,
                    "artifact_paths": {"SYNTH_C06_TERMINAL_STATE.json": self.terminal_path},
                    "artifact_hashes": {"SYNTH_C06_TERMINAL_STATE.json": self.terminal_sha},
                    "label": "SYNTHETIC_MOCK_HARVEST_FIXTURE"}

        return cb.Case3ProductionBackend(
            self.env, self.campaign_root, runner=_runner, poller=_poller,
            harvester=_harvester, repo_root=self.repo, prepare_config=dict(cfg or self.cfg),
            boundary_labels={"runner_is_mock": True, "poller_is_mock": True,
                             "harvester_is_mock": True})


class TestBackendBoundedOffline(TinyFixtureBase):
    def test_state_transfer_and_init_records_from_tiny_fixture(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        self.assertEqual(st["counts"]["quad_records"], 1)
        self.assertEqual(st["counts"]["tri_records"], 1)
        for eid in (1, 2):
            got = st["init_records"][eid]
            exp = self.expected_init[eid]
            for j in range(18):
                self.assertAlmostEqual(got[j], exp[j], places=7,
                                       msg="elem %d slot %d" % (eid, j + 1))
        # frozen consumed slots hold H, not damage
        for got, exp in zip(abi.frozen_init_slots_read(1, st["init_records"][1]),
                            [1.1, 1.2, 1.3, 1.4]):
            self.assertAlmostEqual(got, exp, places=9)
        for got in abi.frozen_init_slots_read(3, st["init_records"][2]):
            self.assertAlmostEqual(got, 2.5, places=9)
        # triangle asymmetry demonstration on the real transfer path
        ta = st["triangle_asymmetry"]
        self.assertEqual(ta["triangles"], 1)
        self.assertAlmostEqual(ta["abs_error_d_avg_vs_H"]["max"], abs(0.7 - 2.5), places=6)
        self.assertEqual(ta["abs_error_d_avg_vs_H"]["n_above_1e-4"], 1)
        # deck IC verification + generated-vs-deck comparison
        rec = st["record"]
        self.assertTrue(rec["receiver_deck"]["ic_layout_verification"]["valid"])
        self.assertTrue(rec["receiver_deck"]["generated_vs_deck"]["all_within_tolerance"])

    def test_hold_only_prepare_validate_and_command_construction(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        self.assertTrue(demo.get("ok"), demo)
        hd = demo["slots"][ce.SLOT_HOLD_DC]
        hs = demo["slots"][ce.SLOT_HOLD_SOLVE]
        self.assertEqual(hd["phase"], "HOLD")
        self.assertEqual(hs["phase"], "HOLD")
        self.assertEqual(hd["input_deck_sha256"], self.expected_hold_sha)
        self.assertEqual(hs["input_deck_sha256"], self.expected_hold_sha)
        # manifest validates with the production rules
        v = cb.validate_manifest(hd["manifest_path"], self.env, repo_root=self.repo)
        self.assertEqual(v["job"]["job_kind"], "DATACHECK")
        self.assertEqual(v["job"]["phase"], "HOLD")
        self.assertIn(os.path.basename(hd["input_deck_path"]), v["verified_files"])
        self.assertIn("f42_mixed_uel.for", v["verified_files"])
        self.assertEqual(v["verified_files"]["f42_mixed_uel.for"],
                         abi.FROZEN_UEL_SHA256.lower())
        # exact production entrypoint argv
        argv = cb.execution_entrypoint_argv(hd["manifest_path"], self.repo)
        self.assertEqual(argv[0:5], ["powershell", "-NoProfile", "-ExecutionPolicy",
                                     "Bypass", "-File"])
        self.assertTrue(argv[5].endswith(os.path.join("scripts", "hpc",
                                                      "Invoke-Mode1Execution.ps1")))
        self.assertEqual(argv[6], "-ManifestPath")
        self.assertEqual(argv[7], os.path.abspath(hd["manifest_path"]))
        # hold-only deck transform: Step-2 removed, restart line inserted
        with open(hd["input_deck_path"], "r", encoding="utf-8") as f:
            deck_txt = f.read()
        self.assertIn("*RESTART, WRITE, FREQUENCY=0", deck_txt)
        self.assertNotIn("Step-2-Advance", deck_txt)
        self.assertIn("Step-1-Hold", deck_txt)

    def test_submit_poll_harvest_with_mocked_boundaries(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        hd = demo["slots"][ce.SLOT_HOLD_DC]
        rec = backend.submit(hd["manifest_path"], hd["job_id"], "DATACHECK")
        self.assertEqual(rec["pbs_job_id"], "SYNTH-MOCK-JOB-0001")
        self.assertEqual(rec["command"], cb.execution_entrypoint_argv(hd["manifest_path"], self.repo))
        self.assertTrue(rec["external_boundary_mock"])
        self.assertEqual(len(self.calls["runner"]), 1)
        polled = backend.poll(rec["pbs_job_id"])
        self.assertEqual(polled["job_state"], "F")
        harvested = backend.harvest(rec["pbs_job_id"])
        self.assertTrue(harvested["external_boundary_mock"])
        self.assertIn("SYNTH_C06_TERMINAL_STATE.json", harvested["verified_artifacts"])
        # SOLVE slot preconditions pass through evaluate_solve_preconditions
        solve_res = backend.submit(demo["slots"][ce.SLOT_HOLD_SOLVE]["manifest_path"],
                                   demo["slots"][ce.SLOT_HOLD_SOLVE]["job_id"], "SOLVE")
        self.assertTrue(solve_res["pbs_job_id"])

    def test_ambiguous_receipt_rejected(self):
        backend = self.make_backend(runner=lambda argv: {"pbs_job_id": "UNKNOWN"})
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        hd = demo["slots"][ce.SLOT_HOLD_DC]
        with self.assertRaises(RuntimeError) as cm:
            backend.submit(hd["manifest_path"], hd["job_id"], "DATACHECK")
        self.assertIn("SUBMISSION_RECEIPT_AMBIGUOUS", str(cm.exception))
        backend2 = self.make_backend(runner=lambda argv: {})
        with self.assertRaises(RuntimeError):
            backend2.submit(hd["manifest_path"], hd["job_id"], "DATACHECK")

    def test_poll_identity_and_unknown_state_rejected(self):
        b = self.make_backend(poller=lambda j: {"job_id": "OTHER", "job_state": "F"})
        with self.assertRaises(RuntimeError) as cm:
            b.poll("J1")
        self.assertIn("IDENTITY_MISMATCH", str(cm.exception))
        b2 = self.make_backend(poller=lambda j: {"job_id": j, "job_state": "U"})
        with self.assertRaises(RuntimeError) as cm:
            b2.poll("J1")
        self.assertIn("STATE_UNKNOWN", str(cm.exception))

    def test_harvest_tampered_artifact_hash_rejected(self):
        other = os.path.join(self.fixture_dir, "OTHER.txt")
        with open(other, "w", encoding="utf-8") as f:
            f.write("tampered")
        backend = self.make_backend(harvester=lambda j: {
            "phase": "HOLD", "job_id": j,
            "artifact_paths": {"X": other},
            "artifact_hashes": {"X": "AB" * 32},
        })
        with self.assertRaises(RuntimeError) as cm:
            backend.harvest("J1")
        self.assertIn("HASH_MISMATCH", str(cm.exception))

    def test_tampered_input_deck_rejected_by_manifest_validation(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        hd = demo["slots"][ce.SLOT_HOLD_DC]
        mdir = os.path.dirname(hd["manifest_path"])
        deck_copy = os.path.join(mdir, os.path.basename(hd["input_deck_path"]))
        with open(deck_copy, "ab") as f:
            f.write(b"** tamper\n")
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(hd["manifest_path"], self.env, repo_root=self.repo)
        self.assertIn("HASH_MISMATCH", str(cm.exception))

    def test_manifest_identity_and_command_tamper_rejected(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        hd = demo["slots"][ce.SLOT_HOLD_DC]
        mpath = hd["manifest_path"]
        with open(mpath, "r", encoding="utf-8") as f:
            original = json.load(f)
        # wrong Decision A identity
        bad = json.loads(json.dumps(original))
        bad["authorization_sha256"] = "AB" * 32
        bad["manifest_self_sha256"] = cb.manifest_self_sha256(bad)
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(bad, f, indent=1, sort_keys=True)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(mpath, self.env, repo_root=self.repo)
        self.assertIn("AUTHORIZATION_IDENTITY_MISMATCH", str(cm.exception))
        # tampered command without command hash update
        bad2 = json.loads(json.dumps(original))
        bad2["jobs"][0]["command"] = bad2["jobs"][0]["command"] + " && echo pwned"
        bad2["manifest_self_sha256"] = cb.manifest_self_sha256(bad2)
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(bad2, f, indent=1, sort_keys=True)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(mpath, self.env, repo_root=self.repo)
        self.assertIn("COMMAND_SHA256_MISMATCH", str(cm.exception))
        # restore original
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(original, f, indent=1, sort_keys=True)

    def test_forward_manifest_requires_restart_linkage(self):
        # Directly build a FORWARD manifest (the backend refuses earlier via the gate)
        from_manifest_dir = os.path.join(self.campaign_root, "forward_manifest_test")
        manifest = cb.build_slot_manifest(
            from_manifest_dir, "A5_V5_SYNTH_FORWARD", self.env, "J-FWD", "SOLVE",
            ce.PHASE_FORWARD, ce.SLOT_FORWARD_SOLVE, 0, self.receiver_deck,
            os.path.join(self.repo, cb.FROZEN_UEL_REL), "OFFLINE_BOUNDED_COMMAND_ONLY",
            extra_files=[self.terminal_path], solve_preconditions=None)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            cb.validate_manifest(manifest["manifest_path"], self.env, repo_root=self.repo)
        self.assertIn("FORWARD_RESTART_LINKAGE_MISSING", str(cm.exception))

    def test_solve_preconditions_enforced_at_submit(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        demo = backend.prepare_hold_only_demo(0, self.cfg, state_transfer=st)
        hs = demo["slots"][ce.SLOT_HOLD_SOLVE]
        mpath = hs["manifest_path"]
        with open(mpath, "r", encoding="utf-8") as f:
            m = json.load(f)
        m["jobs"][0]["solve_preconditions"]["external_predecessor"]["uel_sha256"] = "1" * 64
        m["manifest_self_sha256"] = cb.manifest_self_sha256(m)
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1, sort_keys=True)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            backend.submit(mpath, hs["job_id"], "SOLVE")
        self.assertIn("SOLVE_PRECONDITIONS_FAILED", str(cm.exception))

    def test_prepare_cycle_and_orchestrator_refuse_frozen_separate_route(self):
        backend = self.make_backend()
        res = backend.prepare_cycle(0)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res["issues"][0]["category"],
                         ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        self.assertIn("BLK-A6-01", res["issues"][0]["detail"])
        # orchestrator production path refuses before any submission
        orch = ce.Case3CampaignOrchestrator(self.env, backend, self.campaign_root)
        cyc = orch._backend_cycle(0, {"inp": "OFFLINE", "npz": None})
        self.assertEqual(cyc["issues"][0]["category"],
                         ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        self.assertEqual(self.calls["runner"], [])
        self.assertEqual(orch._budget()["total"], 0)

    def test_hold_only_gate_retains_forward_refusal(self):
        backend = self.make_backend()
        st = backend.prepare_state_transfer_for_cycle(0, self.cfg)
        res = backend.prepare_phase_slot(
            0, {"slot": ce.SLOT_FORWARD_SOLVE, "kind": "SOLVE", "phase": ce.PHASE_FORWARD},
            state_transfer=st, prepare_config=self.cfg)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res["issues"][0]["category"],
                         ce.ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL)
        res2 = backend.prepare_phase_slot(
            0, {"slot": ce.SLOT_FORWARD_DC, "kind": "DATACHECK", "phase": ce.PHASE_FORWARD},
            state_transfer=st, prepare_config=self.cfg)
        self.assertFalse(res2.get("ok"))

    def test_wrong_hold_only_hash_refused(self):
        cfg = dict(self.cfg)
        cfg["expected_hold_only_sha256"] = "2" * 64
        backend = self.make_backend(cfg=cfg)
        res = backend.prepare_hold_only_demo(0, cfg)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res["issues"][0]["category"], "UEL_OR_INPUT_IDENTITY")

    def test_wrong_donor_state_hash_refused(self):
        cfg = dict(self.cfg)
        cfg["donor_state_expected_sha256"] = "3" * 64
        backend = self.make_backend(cfg=cfg)
        with self.assertRaises(cb.ManifestValidationError) as cm:
            backend.prepare_state_transfer_for_cycle(0, cfg)
        self.assertIn("HASH_MISMATCH", str(cm.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
