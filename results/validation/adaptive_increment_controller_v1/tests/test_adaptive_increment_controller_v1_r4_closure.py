#!/usr/bin/env python3
"""Adversarial R4 closure regression suite covering R4-01..R4-06 & R3-CRITICAL-01..08 (0 PBS)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
REPO_ROOT = PKG_DIR.parents[2]
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import native_abaqus_driver as nad  # noqa: E402
import run_r4_snapshot_attribution_replay as r4_rep  # noqa: E402


def _load_g0_mesh() -> tuple[aic.MeshModel, Path]:
    g0_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/PK_EXP5R1_PATCH_EQ_Q1.inp"
    lns = g0_inp.read_text(encoding="utf-8").splitlines()
    nodes = {}
    i = lns.index("*NODE, NSET=ALLNODES") + 1
    while not lns[i].startswith("*"):
        p = lns[i].split(",")
        if int(p[0]) <= 18:
            nodes[int(p[0])] = (float(p[1]), float(p[2]))
        i += 1
    quads = {}
    j = lns.index("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD") + 1
    while not lns[j].startswith("*"):
        p = [int(x) for x in lns[j].split(",")]
        quads[p[0]] = p[1:]
        j += 1
    mesh = aic.MeshModel(
        nodes=nodes, quads=quads, tris={},
        n_top={7, 8, 9}, n_bottom={1, 2, 3, 10, 15}, n_pin={1},
        hanging_ties=[(12, 4, 5, (1, 2, 3)), (17, 5, 6, (1, 2, 3))],
    )
    return mesh, g0_inp


class TestAdaptiveIncrementControllerR4Closure(unittest.TestCase):
    def test_r4_01_02_06_snapshot_replay_43_parents_172_children_and_energy_separation(self) -> None:
        rep_p = PKG_DIR / "R4_CASE1_SNAPSHOT_ATTRIBUTION_REPLAY.json"
        self.assertTrue(rep_p.is_file(), f"Missing {rep_p}")
        rep = json.loads(rep_p.read_text(encoding="utf-8"))
        # R4-01: Exact fingerprint reconstruction + 43 parents / 172 children stiffness shifts
        for k, v in rep["fingerprint_reconstruction"].items():
            self.assertTrue(v["match"], f"Fingerprint mismatch on {k}: {v}")
        attr = rep["r4_01_stiffness_attribution"]
        self.assertEqual(attr["subdivided_parents_count"], 43)
        self.assertEqual(attr["subdivided_children_count"], 172)
        self.assertEqual(len(attr["all_43_parent_child_stiffness_shifts"]), 43)
        self.assertGreater(attr["top_5_parent_child_stiffness_shifts"][0]["max_rel_deg_shift_pct"], 25.0)
        # R4-02: Separate inherited donor vs evaluated transferred energies
        sep = rep["r4_02_transferred_scalar_separation"]["transferred_energy_separation"]
        self.assertNotAlmostEqual(
            sep["inherited_donor_e_elastic_kNmm"],
            sep["evaluated_transferred_e_elastic_kNmm"],
            places=6,
        )
        # R4-06: Three-stage mechanism isolation populated
        mech = rep["r4_06_mechanism_isolation"]
        self.assertEqual(mech["stage1_history_sampling_and_interpolation_shortfall"]["positive_gp_count"], 286)
        self.assertEqual(mech["stage2_parent_child_centroid_stiffness_heterogeneity"]["subdivided_parents"], 43)
        self.assertGreater(mech["stage3_fixed_d_strain_redistribution"]["max_pos_m_minus_h_after_fixed_d"], 0.30)

    def test_r4_03_fail_closed_native_parser_adversarial_matrix(self) -> None:
        ev_src = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_g0_r1_1429277_solve_evidence"
        mesh, g0_inp = _load_g0_mesh()
        obs_src = g0_inp.parent / "cb_obstacle_v1.txt"

        # 1. Missing physics spec fails closed
        tr_no_spec = nad.parse_native_evidence_dir_to_trial(ev_src, mesh, obstacle_path=obs_src)
        self.assertFalse(tr_no_spec.converged)
        self.assertEqual(tr_no_spec.failure_reason, "MISSING_MODEL_PHYSICS_SPEC")

        # 2. Missing pre-trial obstacle fails closed
        tr_no_obs = nad.parse_native_evidence_dir_to_trial(ev_src, mesh, inp_path=g0_inp)
        self.assertFalse(tr_no_obs.converged)
        self.assertEqual(tr_no_obs.failure_reason, "MISSING_AUTHENTICATED_PRE_TRIAL_OBSTACLE")

        # 3. Wrong expected job name & wrong expected endpoint fail closed
        tr_bad_job = nad.parse_native_evidence_dir_to_trial(
            ev_src, mesh, inp_path=g0_inp, obstacle_path=obs_src, expected_job_name="WRONG_JOB"
        )
        self.assertFalse(tr_bad_job.converged)
        self.assertTrue(tr_bad_job.failure_reason.startswith("JOB_NAME_MISMATCH"))

        tr_bad_u2 = nad.parse_native_evidence_dir_to_trial(
            ev_src, mesh, inp_path=g0_inp, obstacle_path=obs_src, expected_u2_mm=0.00950
        )
        self.assertFalse(tr_bad_u2.converged)
        self.assertTrue(tr_bad_u2.failure_reason.startswith("TERMINAL_U2_MISMATCH"))

        # 4. Tampered files inside isolated temp copy fail closed
        with tempfile.TemporaryDirectory() as td:
            def _make_copy(name: str) -> Path:
                dst = Path(td) / name
                shutil.copytree(ev_src, dst)
                return dst

            # 4a. Nonzero exec_record returncode
            d_rc = _make_copy("bad_rc")
            er_p = next(d_rc.glob("*_exec_record.json"))
            er = json.loads(er_p.read_text(encoding="utf-8"))
            er["returncode"] = 247
            er_p.write_text(json.dumps(er), encoding="utf-8")
            tr = nad.parse_native_evidence_dir_to_trial(d_rc, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertTrue(tr.failure_reason.startswith("EXEC_RECORD_NONZERO_RC"))

            # 4b. Truncated .sta missing completion banner
            d_sta = _make_copy("bad_sta")
            sta_p = next(d_sta.glob("*.sta"))
            sta_p.write_text(
                sta_p.read_text(encoding="utf-8").replace("THE ANALYSIS HAS COMPLETED SUCCESSFULLY", "INCOMPLETE"),
                encoding="utf-8",
            )
            tr = nad.parse_native_evidence_dir_to_trial(d_sta, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertEqual(tr.failure_reason, "STA_MISSING_COMPLETED_SUCCESSFULLY_BANNER")

            # 4c. Truncated ODB missing last frame (partial ODB)
            d_odb = _make_copy("bad_odb")
            odb_p = d_odb / "odb_extract.json"
            odb = json.loads(odb_p.read_text(encoding="utf-8"))
            odb["steps"][-1]["frames"].pop()
            odb_p.write_text(json.dumps(odb), encoding="utf-8")
            tr = nad.parse_native_evidence_dir_to_trial(d_odb, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertTrue(tr.failure_reason.startswith("ODB_STA_FRAME_COUNT_MISMATCH"))

            # 4d. Tampered receipt digest
            d_dig = _make_copy("bad_dig")
            rcpt_p = d_dig / "cb_hold_receipt_v3.manifest"
            rcpt_p.write_text(
                rcpt_p.read_text(encoding="utf-8").replace("digest=-5173427525201632716", "digest=12345"),
                encoding="utf-8",
            )
            tr = nad.parse_native_evidence_dir_to_trial(d_dig, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertEqual(tr.failure_reason, "RECEIPT_SNAPSHOT_DIGEST_MISMATCH")

            # 4e. Corrupted snapshot byte (fails IMIX8)
            d_bin = _make_copy("bad_bin")
            bin_p = d_bin / "cb_committed_state_v3.bin"
            raw = bytearray(bin_p.read_bytes())
            raw[200] ^= 0xFF
            bin_p.write_bytes(bytes(raw))
            tr = nad.parse_native_evidence_dir_to_trial(d_bin, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertTrue(
                tr.failure_reason == "SNAPSHOT_IMIX8_DIGEST_MISMATCH" or tr.failure_reason.startswith("SNAPSHOT_PARSE_ERROR")
            )

            # 4f. Missing .msg commit entries
            d_msg = _make_copy("bad_msg")
            msg_p = next(d_msg.glob("*.msg"))
            msg_p.write_text("EMPTY MSG\n", encoding="utf-8")
            tr = nad.parse_native_evidence_dir_to_trial(d_msg, mesh, inp_path=g0_inp, obstacle_path=obs_src)
            self.assertFalse(tr.converged)
            self.assertTrue(tr.failure_reason.startswith("MSG_COMMIT_COUNT_MISMATCH"))

    def test_r4_04_model_specific_physics_spec_from_g0_case2_case4_decks(self) -> None:
        g0_spec = nad.load_model_physics_spec_from_inp(
            REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc/PK_EXP5R1_PATCH_EQ_Q1.inp"
        )
        c2_spec = nad.load_model_physics_spec_from_inp(
            REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/PK_C2_C00_EXP5R1_DONOR.inp"
        )
        c4_spec = nad.load_model_physics_spec_from_inp(
            REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/PK_C4_EXP5R1_SEVENHOLE_DONOR.inp"
        )
        self.assertAlmostEqual(g0_spec.l0_mm, 0.05)
        self.assertTrue(g0_spec.fix_top_u1)
        self.assertAlmostEqual(c2_spec.l0_mm, 0.0075)
        self.assertTrue(c2_spec.fix_top_u1)
        self.assertAlmostEqual(c4_spec.l0_mm, 0.0080)
        self.assertFalse(c4_spec.fix_top_u1)

        # Using wrong Case 1 l0=0.0075 on G0 1429277 MUST fail coupled residual gate!
        ev_src = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/native_g0_r1_1429277_solve_evidence"
        mesh, g0_inp = _load_g0_mesh()
        tr_wrong_l0 = nad.parse_native_evidence_dir_to_trial(
            ev_src, mesh, physics_spec=c2_spec, obstacle_path=g0_inp.parent / "cb_obstacle_v1.txt"
        )
        self.assertFalse(tr_wrong_l0.converged)
        self.assertTrue(tr_wrong_l0.failure_reason.startswith("COUPLED_RESIDUAL_GATE_FAILED"))

    def test_r4_05_signed_jacobians_void_loops_and_isolated_v11_controller_candidate(self) -> None:
        ws3 = json.loads((PKG_DIR / "WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json").read_text(encoding="utf-8"))
        c2v = ws3["case2_exp5_r1"]["fix13_offline_adapter_verification"]
        self.assertEqual(c2v["classification"], "SYNTHETIC_GEOMETRY_AND_SIGNED_JACOBIAN_PROLONGATION_TEST_NOT_PHYSICAL_DONOR")
        self.assertEqual(c2v["coarse_geometry_audit"]["nonpositive_jacobian_count"], 0)
        self.assertEqual(c2v["refined_geometry_audit"]["nonpositive_jacobian_count"], 0)
        self.assertEqual(c2v["coarse_geometry_audit"]["interior_void_loop_count"], 1)
        self.assertEqual(c2v["refined_geometry_audit"]["interior_void_loop_count"], 1)
        self.assertEqual(c2v["void_bridging_elements"], 0)

        c4v = ws3["case4_seven_hole_exp5_r1"]["fix13_sevenhole_multifront_verification"]
        self.assertEqual(c4v["classification"], "SYNTHETIC_GEOMETRY_AND_SIGNED_JACOBIAN_PROLONGATION_TEST_NOT_PHYSICAL_DONOR")
        self.assertEqual(c4v["coarse_geometry_audit"]["nonpositive_jacobian_count"], 0)
        self.assertEqual(c4v["refined_geometry_audit"]["nonpositive_jacobian_count"], 0)
        self.assertEqual(c4v["coarse_geometry_audit"]["interior_void_loop_count"], 7)
        self.assertEqual(c4v["refined_geometry_audit"]["interior_void_loop_count"], 7)
        self.assertEqual(c4v["void_bridging_elements"], 0)
        self.assertLessEqual(c4v["domain_area_conservation_diff_mm2"], 1.0e-12)

        # Verify V11_R1 isolated controller candidate summary & shadow validation
        cand_sum = json.loads((PKG_DIR / "controller_lane_b_stage1_dc_candidate/CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        self.assertEqual(cand_sum["changed_files_count"], 3)
        self.assertEqual(cand_sum["unchanged_live_files_count"], 3)
        self.assertFalse(cand_sum["stage2_solve_authorized"])
        self.assertTrue(cand_sum["direct_qsub_prohibited"])
        self.assertEqual(len(cand_sum["registered_stage1_dc_packages"]), 3)
        for pkg in cand_sum["registered_stage1_dc_packages"]:
            self.assertIn("Invoke-Mode1Execution.ps1", pkg["controller_entrypoint"])
        self.assertTrue(all(cand_sum["shadow_validation"]["live_rejection"].values()))
        self.assertTrue(all(cand_sum["shadow_validation"]["mode1_execution_gate_validate_manifest"].values()))
        self.assertTrue(all(cand_sum["shadow_validation"]["pbs_lf_only_verified"].values()))


if __name__ == "__main__":
    unittest.main()
