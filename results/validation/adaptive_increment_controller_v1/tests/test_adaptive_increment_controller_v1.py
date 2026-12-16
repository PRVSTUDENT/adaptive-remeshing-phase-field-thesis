#!/usr/bin/env python3
"""Offline regression & rollback-integrity suite for adaptive_increment_controller.py."""
from __future__ import annotations

import copy
import json
import math
from pathlib import Path
import sys
import unittest

THIS_DIR = Path(__file__).resolve().parent
EXP_DIR = THIS_DIR.parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


class TestAdaptiveIncrementControllerV1(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        # Solve real 2,988-node mixed Q4/T3 Case 1 equilibrium checkpoint once for all tests
        cls.base_state = osh.load_case1_base_state(u0_mm=0.008850)

    def test_01_easy_convergence_grows_increment_to_du_max(self) -> None:
        st = self.base_state.clone()
        # Easy regime: shift softening far outside window so every advance has <= 3 iters & 0 cutbacks
        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020)
        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=5.0e-5,
            du_min=1.0e-6,
            du_max=2.0e-4,
            grow_factor=1.25,
            shrink_factor=0.5,
            easy_dd_max=0.08,
            easy_streak_required=3,
            remesh_enabled=False,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0015, backend)
        self.assertEqual(res["status"], "COMPLETED")
        self.assertEqual(res["rejected_load_trials"], 0)
        self.assertAlmostEqual(res["u_final_mm"], st.u_ext_mm + 0.0015, places=11)
        dus = [h["du_mm"] for h in res["history"] if h["kind"] == "LOAD_ADVANCE_ACCEPTED"]
        # Should grow beyond initial 5e-5 up toward 2e-4 after 3-step easy streaks
        self.assertGreater(max(dus), 1.0e-4)
        self.assertLess(len(dus), 20)

    def test_02_difficult_convergence_shrinks_and_separates_internal_external(self) -> None:
        st = self.base_state.clone()
        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.00910, step_fail_du_thresh_mm=0.00050)
        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=1.0e-4,
            du_min=2.0e-5,
            du_max=2.0e-4,
            tight_iters_min=6,
            shrink_factor=0.5,
            remesh_enabled=False,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0010, backend)
        self.assertEqual(res["status"], "COMPLETED")
        dus = [h["du_mm"] for h in res["history"] if h["kind"] == "LOAD_ADVANCE_ACCEPTED"]
        self.assertLess(min(dus), 6.0e-5)
        self.assertGreater(res["cumulative_internal_increments"], res["external_advances_accepted"])

    def test_03_residual_failure_triggers_exact_rollback_then_subdivision_recovers(self) -> None:
        st = self.base_state.clone()
        calls = {"n": 0}

        def inject_once(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            calls["n"] += 1
            if calls["n"] == 1:
                tr.mech_free_res_kN = 2.5e-5  # Violates 1e-7 kN registered tolerance
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_once)
        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=1.0e-4,
            du_min=1.0e-5,
            du_max=2.0e-4,
            remesh_enabled=False,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0002, backend)
        self.assertEqual(res["status"], "COMPLETED")
        self.assertEqual(res["rejected_load_trials"], 1)
        self.assertEqual(len(res["rollback_events"]), 1)
        rb = res["rollback_events"][0]
        self.assertTrue(rb["bit_exact_rollback"])
        self.assertEqual(rb["pre_sha256"], rb["post_rollback_sha256"])
        self.assertTrue(any("MECH_RESIDUAL_EXCEEDED" in r for r in rb["reasons"]))

    def test_04_damage_healing_rejected_even_when_global_max_increases(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()
        heal_nid = min(st.mesh.nodes)
        max_nid = max(st.d_node, key=st.d_node.get)

        def inject_heal(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            tr.d_node[max_nid] = min(1.0, tr.d_node[max_nid] + 0.05)  # Global max increases!
            tr.d_node[heal_nid] = st.d_node[heal_nid] - 5.0e-5  # Local pointwise healing
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_heal)
        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5.0e-5, du_min=2.0e-5, max_consecutive_rejections=3, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0001, backend)
        self.assertNotEqual(res["status"], "COMPLETED")
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertTrue(any("DAMAGE_HEALING" in r for r in res["rollback_events"][0]["reasons"]))
        self.assertTrue(all(ev["bit_exact_rollback"] for ev in res["rollback_events"]))

    def test_05_history_decrease_rejected_and_rolled_back(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()
        target_gp = next(k for k, v in st.gp_h.items() if v > 0.1)

        def inject_h_drop(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            tr.gp_h[target_gp] = st.gp_h[target_gp] - 1.0e-9  # Exceeds -1e-12
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_h_drop)
        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5.0e-5, du_min=2.0e-5, max_consecutive_rejections=2, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0001, backend)
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertTrue(any("HISTORY_DECREASE" in r for r in res["rollback_events"][0]["reasons"]))

    def test_06_damage_upper_and_lower_bounds_violations_rejected(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()
        any_nid = min(st.mesh.nodes)

        def inject_ub(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            tr.d_node[any_nid] = 1.0 + 5.0e-6
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_ub)
        cfg = aic.ControllerConfig(mode="UNIFORM", du_init=5.0e-5, du_min=5.0e-5, du_max=5.0e-5, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0001, backend)
        self.assertEqual(res["status"], "UNIFORM_ADVANCE_REJECTED")
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertTrue(any("DAMAGE_BOUNDS_VIOLATED" in r for r in res["rollback_events"][0]["reasons"]))

    def test_07_nonfinite_nan_values_rejected_and_rolled_back(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()

        def inject_nan(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            tr.rf2_kN = float("nan")
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_nan)
        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5.0e-5, du_min=2.0e-5, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0001, backend)
        self.assertEqual(res["status"], "MIN_INCREMENT_EXHAUSTED")
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertIn("NONFINITE_SCALAR", res["rollback_events"][0]["reasons"])

    def test_08_minimum_increment_exhaustion_preserves_committed_state(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()

        def always_diverge(_prev: aic.CommittedState, u_next: float, _tr: aic.TrialStepResult) -> aic.TrialStepResult:
            return aic.TrialStepResult(
                converged=False, u_ext_mm=u_next, u_disp={}, d_node={}, d_elem={}, gp_h={},
                rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0, e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
                mech_free_res_kN=1.0, phase_kkt_res_kNmm=1.0, internal_increments=1, internal_iters=50,
                internal_cutbacks=5, failure_reason="FORCED_NONCONVERGENCE",
            )

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=always_diverge)
        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=4.0e-5, du_min=1.0e-5, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0002, backend)
        self.assertEqual(res["status"], "MIN_INCREMENT_EXHAUSTED")
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertEqual(res["rejected_load_trials"], 3)  # 4e-5 -> 2e-5 -> 1e-5 -> 5e-6 (< 1e-5)

    def test_09_rejected_remeshing_and_trial_state_isolation(self) -> None:
        st = self.base_state.clone()

        def bad_reeq(tr_state: aic.CommittedState, re: aic.TrialStepResult) -> aic.TrialStepResult:
            # Force > 5% force discontinuity on matched-load transition
            re.rf2_kN = tr_state.rf2_kN * 1.12
            re.rf2_top_kN = re.rf2_kN
            return re

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, remesh_fault_injector=bad_reeq)
        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE", du_init=5.0e-5, du_min=1.0e-5, du_max=5.0e-5,
            remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1,
            rollback_on_rejected_remesh=True,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 5.0e-5, backend)
        self.assertEqual(res["status"], "COMPLETED")
        self.assertEqual(res["remesh_cycles_accepted"], 0)
        self.assertEqual(res["remesh_cycles_rejected"], 1)
        # Mesh MUST remain unrefined (rolled back cleanly to 2,988 nodes)
        self.assertEqual(res["final_n_nodes"], len(st.mesh.nodes))
        rb_rm = [e for e in res["rollback_events"] if e["event_type"] == "REMESH_ROLLED_BACK"]
        self.assertEqual(len(rb_rm), 1)
        self.assertTrue(rb_rm[0]["bit_exact_rollback"])
        self.assertTrue(any("FORCE_CONTINUITY_EXCEEDED" in r for r in rb_rm[0]["reasons"]))

        # Verify causal remesh NEVER triggers when committed max_d < 0.50 even if a rejected trial had max_d >= 0.90
        low_d_state = st.clone()
        for k in low_d_state.d_node:
            low_d_state.d_node[k] = 0.20
            low_d_state.d_lb[k] = 0.20
        ok_rm, _, note = aic.evaluate_causal_refinement_and_transfer(low_d_state, cfg)
        self.assertFalse(ok_rm)
        self.assertIn("MAX_D_BELOW_F1852_TRIGGER", note)

    def test_10_real_case1_fix13_transfer_and_sparse_reeq_passes_all_gates(self) -> None:
        st = self.base_state.clone()
        cfg = aic.ControllerConfig(remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1)
        ok_rm, prep, _note = aic.evaluate_causal_refinement_and_transfer(st, cfg)
        self.assertTrue(ok_rm)
        transferred, cert, marked = prep
        self.assertEqual(cert["status"], "CERTIFIED")
        self.assertEqual(cert["certified_area_fraction"], 1.0)
        self.assertGreater(len(transferred.mesh.nodes), len(st.mesh.nodes))
        self.assertGreater(len(transferred.mesh.hanging_ties), 0)

        # Solve real sparse Q4/T3 fixed-load re-equilibration on refined FIX-13 mesh
        reeq = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(transferred.clone())
        admissible, metrics, reasons = aic.check_matched_load_remesh_admissibility(st, transferred, reeq, cert)
        self.assertTrue(admissible, f"FIX-13 real re-eq failed: {reasons}")
        self.assertLessEqual(abs(metrics["force_continuity_pct"]), 5.0)
        self.assertLessEqual(abs(metrics["elastic_energy_continuity_pct"]), 5.0)
        self.assertLessEqual(metrics["mech_free_res_kN"], 1e-7)
        self.assertLessEqual(metrics["phase_kkt_res_kNmm"], 1e-6)
        self.assertGreaterEqual(metrics["min_dd_vs_prolonged"], -1e-7)

    def test_11_native_checkpoint_restoration_classified_unqualified(self) -> None:
        st = self.base_state.clone()
        backend = osh.CalibratedCase1OfflineBackend(st)
        cfg = aic.ControllerConfig(require_native_rollback=True, native_parity_certificate=None)
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0010, backend)
        self.assertEqual(res["status"], "NATIVE_ROLLBACK_UNQUALIFIED")
        self.assertIn("UNQUALIFIED", res["native_rollback_verdict"])
        self.assertEqual(res["external_advances_accepted"], 0)

    def test_12_four_strategy_case1_comparison_and_artifacts(self) -> None:
        comp = osh.run_synthetic_controller_exercise(self.base_state)
        self.assertEqual(comp["classification"], "SYNTHETIC_CONTROLLER_BENCHMARK_NOT_PHYSICAL_SOLVER_VALIDATION")
        strats = comp["strategies"]
        # Synthetic harness verifies step sizing & rollback separation with remesh decoupled
        self.assertEqual(strats["Original_5_Advances"]["status"], "UNIFORM_ADVANCE_REJECTED")
        self.assertEqual(strats["Experiment_A_20_Advances"]["status"], "COMPLETED")
        self.assertEqual(strats["Experiment_B_50_Advances"]["status"], "COMPLETED")
        self.assertEqual(strats["Experiment_C_Convergence_Adaptive"]["status"], "COMPLETED")
        self.assertTrue(strats["Experiment_C_Convergence_Adaptive"]["target_reached"])
        self.assertEqual(strats["Experiment_C_Convergence_Adaptive"]["remesh_cycles_accepted"], 0)
        self.assertLess(
            strats["Experiment_C_Convergence_Adaptive"]["external_advances_accepted"],
            strats["Experiment_B_50_Advances"]["external_advances_accepted"],
        )

    def test_13_phase_kkt_residual_failure_rejected_and_rolled_back(self) -> None:
        st = self.base_state.clone()
        init_hash = st.fingerprint()

        def inject_kkt(_prev: aic.CommittedState, _u: float, tr: aic.TrialStepResult) -> aic.TrialStepResult:
            tr.phase_kkt_res_kNmm = 5.0e-5  # Exceeds registered 1e-6 kN*mm KKT limit
            return tr

        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020, fault_injector=inject_kkt)
        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=5.0e-5,
            du_min=1.0e-6,
            max_consecutive_rejections=2,
            remesh_enabled=False,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 0.0001, backend)
        self.assertEqual(res["status"], "MAX_CONSECUTIVE_REJECTIONS_EXHAUSTED")
        self.assertEqual(res["committed_state_sha256"], init_hash)
        self.assertTrue(any("PHASE_KKT_EXCEEDED" in r for r in res["rollback_events"][0]["reasons"]))
        self.assertTrue(all(ev["bit_exact_rollback"] for ev in res["rollback_events"]))

    def test_14_section3_exact_streak3_growth_1p25_and_min_1e6(self) -> None:
        cfg_default = aic.ControllerConfig(remesh_enabled=False)
        self.assertAlmostEqual(cfg_default.du_init, 5.0e-5)
        self.assertAlmostEqual(cfg_default.du_max, 2.0e-4)
        self.assertAlmostEqual(cfg_default.du_min, 1.0e-6)
        self.assertAlmostEqual(cfg_default.shrink_factor, 0.5)
        self.assertAlmostEqual(cfg_default.grow_factor, 1.25)
        self.assertEqual(cfg_default.easy_streak_required, 3)

        st = self.base_state.clone()
        backend = osh.CalibratedCase1OfflineBackend(st, softening_center_mm=0.020)
        res = aic.AdaptiveIncrementController(cfg_default).run(st, st.u_ext_mm + 0.00035, backend)
        self.assertEqual(res["status"], "COMPLETED")
        dus = [h["du_mm"] for h in res["history"] if h["kind"] == "LOAD_ADVANCE_ACCEPTED"]
        # First 3 steps at 5e-5, 4th step grows by 1.25 -> 6.25e-5
        self.assertAlmostEqual(dus[0], 5.0e-5, places=11)
        self.assertAlmostEqual(dus[1], 5.0e-5, places=11)
        self.assertAlmostEqual(dus[2], 5.0e-5, places=11)
        self.assertAlmostEqual(dus[3], 6.25e-5, places=11)


if __name__ == "__main__":
    unittest.main()
