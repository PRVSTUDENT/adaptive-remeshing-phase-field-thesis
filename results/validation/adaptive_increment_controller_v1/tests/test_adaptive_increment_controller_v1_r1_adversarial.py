#!/usr/bin/env python3
"""Targeted adversarial R1 regression tests closing HND-C22R-ADAPTINC-20261216-002 GAP-03..GAP-09."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
EXP_DIR = THIS_DIR.parent
if str(EXP_DIR) not in sys.path:
    sys.path.insert(0, str(EXP_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


def _make_mini_state() -> aic.CommittedState:
    mesh = aic.MeshModel(
        nodes={1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)},
        quads={1: [1, 2, 3, 4]},
        tris={},
        n_top={3, 4},
        n_bottom={1, 2},
        n_pin={1},
        elem_levels={1: 0},
        parent_map={1: (0, "ROOT", 0)},
        hanging_ties=[],
        slit_y=0.5,
        slit_a0=0.5,
    )
    return aic.CommittedState(
        ext_step=0,
        remesh_cycle=0,
        u_ext_mm=0.005,
        u_disp={1: (0.0, 0.0), 2: (0.0, 0.0), 3: (0.0, 0.005), 4: (0.0, 0.005)},
        d_node={1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0},
        d_elem={1: 0.0},
        gp_h={(1, g): 0.01 for g in range(1, 5)},
        d_lb={1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0},
        d_ub={1: 1.0, 2: 1.0, 3: 1.0, 4: 1.0},
        rf2_kN=0.5,
        rf2_top_kN=0.5,
        rf2_bot_kN=-0.5,
        e_elastic_kNmm=0.00125,
        e_fracture_kNmm=0.0,
        mesh=mesh,
    )


class TestAdaptiveIncrementControllerR1Adversarial(unittest.TestCase):
    def test_gap03_complete_state_fingerprint_detects_every_protected_attribute(self) -> None:
        base = _make_mini_state()
        base_fp = base.fingerprint()

        # 1. Node coordinate mutation
        s_coord = base.clone()
        s_coord.mesh.nodes[2] = (1.0 + 1e-12, 0.0)
        self.assertNotEqual(s_coord.fingerprint(), base_fp)

        # 2. Boundary sets (n_top, n_bottom, n_pin)
        for attr in ("n_top", "n_bottom", "n_pin"):
            s_bc = base.clone()
            getattr(s_bc.mesh, attr).add(2 if attr != "n_bottom" else 3)
            self.assertNotEqual(s_bc.fingerprint(), base_fp)

        # 3. parent_map & hanging_ties & slit metadata
        s_pm = base.clone()
        s_pm.mesh.parent_map[1] = (99, "Q4", 1)
        self.assertNotEqual(s_pm.fingerprint(), base_fp)

        s_ht = base.clone()
        s_ht.mesh.hanging_ties.append((2, 1, 3, (1, 2, 3)))
        self.assertNotEqual(s_ht.fingerprint(), base_fp)

        s_sy = base.clone()
        s_sy.mesh.slit_y = 0.5001
        self.assertNotEqual(s_sy.fingerprint(), base_fp)

        s_sa = base.clone()
        s_sa.mesh.slit_a0 = 0.4999
        self.assertNotEqual(s_sa.fingerprint(), base_fp)

        # 4. IEEE-754 +0.0 vs -0.0 preservation
        s_negz = base.clone()
        s_negz.d_node[1] = -0.0
        self.assertNotEqual(s_negz.fingerprint(), base_fp)

    def test_gap04_endpoint_mismatch_nonadvancing_and_overshoot_rejected(self) -> None:
        st = _make_mini_state()
        init_fp = st.fingerprint()

        class _BadEndpointBackend:
            def __init__(self, mode: str) -> None:
                self.mode = mode

            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                bad_u = u_next
                if self.mode == "non_advancing":
                    bad_u = c.u_ext_mm
                elif self.mode == "drift":
                    bad_u = u_next + 1.0e-5
                elif self.mode == "overshoot":
                    bad_u = 0.0061
                return aic.TrialStepResult(
                    converged=True,
                    u_ext_mm=bad_u,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=0.5, rf2_top_kN=0.5, rf2_bot_kN=-0.5,
                    e_elastic_kNmm=0.00125, e_fracture_kNmm=0.0,
                    mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
                    internal_increments=1, internal_iters=1, max_internal_iters_per_inc=1, internal_cutbacks=0,
                )

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                raise AssertionError("Should not remesh")

        for mode, reason_substr in [
            ("non_advancing", "NON_ADVANCING_LOAD"),
            ("drift", "LOAD_ENDPOINT_MISMATCH"),
            ("overshoot", "LOAD_TARGET_OVERSHOOT"),
        ]:
            cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=1e-5, du_max=5e-5, max_consecutive_rejections=2, remesh_enabled=False)
            res = aic.AdaptiveIncrementController(cfg).run(st.clone(), 0.00505, _BadEndpointBackend(mode))
            self.assertEqual(res["committed_state_sha256"], init_fp)
            self.assertTrue(any(reason_substr in r for r in res["rollback_events"][0]["reasons"]), msg=res["rollback_events"])

        with self.assertRaises(ValueError):
            aic.ControllerConfig(du_init=1e-6, du_min=5e-5).validate()
        with self.assertRaises(ValueError):
            aic.AdaptiveIncrementController(aic.ControllerConfig()).run(st, 0.004, _BadEndpointBackend("drift"))

    def test_gap05_hardened_native_restart_certificate_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_file = Path(td) / "rc03_parity.json"
            ev_file.write_bytes(b'{"restart_parity":"PASS"}')
            ev_sha = hashlib.sha256(ev_file.read_bytes()).hexdigest().upper()
            good_cert = {
                "rc03_review_decision": "APPROVE",
                "native_restart_verified": True,
                "restart_parity": "PASS",
                "uel_sha256": "A" * 64,
                "inp_sha256": "B" * 64,
                "donor_sha256": "C" * 64,
                "evidence_path": str(ev_file),
                "evidence_sha256": ev_sha,
            }
            # Fabricated dict without rc03_review_decision or matching file MUST fail closed
            ok, msg = aic.verify_native_rollback_qualification(
                True, {"native_restart_verified": True, "restart_parity": "PASS", "evidence_sha256": "0" * 64}
            )
            self.assertFalse(ok)
            self.assertIn("NATIVE_ROLLBACK_UNQUALIFIED", msg)

            # Wrong UEL pin MUST fail file-integrity helper
            ok2, msg2 = aic.check_restart_certificate_integrity(good_cert, expected_uel_sha256="F" * 64)
            self.assertFalse(ok2)
            self.assertIn("UEL_SHA256_MISMATCH", msg2)

            # Wrong evidence hash MUST fail file-integrity helper
            bad_ev = dict(good_cert, evidence_sha256="1" * 64)
            ok3, msg3 = aic.check_restart_certificate_integrity(bad_ev)
            self.assertFalse(ok3)
            self.assertIn("EVIDENCE_SHA256_MISMATCH", msg3)

            # 1) File-integrity helper alone checks disk SHA-256 & pin matching WITHOUT granting execution approval
            ok_fmt, msg_fmt = aic.check_restart_certificate_integrity(
                good_cert, expected_uel_sha256="A" * 64, expected_inp_sha256="B" * 64, expected_donor_sha256="C" * 64
            )
            self.assertTrue(ok_fmt, msg_fmt)
            self.assertIn("NOT_SCIENTIFIC_AUTH", msg_fmt)

            # 2) Real qualification guard MUST FAIL CLOSED unconditionally even with fabricated PASS file & pins (R1-GAP-02)
            ok4, msg4 = aic.verify_native_rollback_qualification(
                True, good_cert, expected_uel_sha256="A" * 64, expected_inp_sha256="B" * 64, expected_donor_sha256="C" * 64
            )
            self.assertFalse(ok4)
            self.assertIn("NATIVE_ROLLBACK_UNQUALIFIED", msg4)

    def test_gap06_remesh_preparation_exception_and_mutation_rolled_back(self) -> None:
        st = _make_mini_state()
        st.d_node[1] = 0.80
        st.d_lb[1] = 0.80

        class _OkLoadBackend:
            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                du = u_next - c.u_ext_mm
                rf_next = c.rf2_kN
                e_el_next = c.e_elastic_kNmm + rf_next * du
                return aic.TrialStepResult(
                    converged=True, u_ext_mm=u_next,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=rf_next, rf2_top_kN=rf_next, rf2_bot_kN=-rf_next,
                    e_elastic_kNmm=e_el_next, e_fracture_kNmm=c.e_fracture_kNmm,
                    mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
                    internal_increments=1, internal_iters=2, max_internal_iters_per_inc=2, internal_cutbacks=0,
                )

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                raise AssertionError("Prep should have raised before re-eq")

        orig_fn = aic.evaluate_causal_refinement_and_transfer
        def _mutating_failing_prep(comm_copy: aic.CommittedState, cfg: aic.ControllerConfig):
            comm_copy.d_node[1] = 0.0  # Mutates clone inside prep before failing
            raise RuntimeError("INJECTED_PREP_FAILURE")

        aic.evaluate_causal_refinement_and_transfer = _mutating_failing_prep
        try:
            cfg = aic.ControllerConfig(mode="UNIFORM", du_init=5e-5, du_min=5e-5, du_max=5e-5, remesh_enabled=True, rollback_on_rejected_remesh=True)
            res = aic.AdaptiveIncrementController(cfg).run(st.clone(), st.u_ext_mm + 5e-5, _OkLoadBackend())
        finally:
            aic.evaluate_causal_refinement_and_transfer = orig_fn

        self.assertEqual(res["status"], "COMPLETED")
        self.assertEqual(res["remesh_cycles_rejected"], 1)
        self.assertAlmostEqual(res["committed_state"].d_node[1], 0.80)
        self.assertTrue(res["rollback_events"][0]["bit_exact_rollback"])
        self.assertIn("REMESH_PREP_EXCEPTION", res["rollback_events"][0]["reasons"][0])

    def test_gap07_gp_keys_negative_res_nonfinite_cert_and_near_zero_energy(self) -> None:
        st = _make_mini_state()
        st.e_fracture_kNmm = 0.0
        re_eq = aic.TrialStepResult(
            converged=True, u_ext_mm=st.u_ext_mm,
            u_disp=st.u_disp, d_node=st.d_node, d_elem=st.d_elem,
            gp_h=dict(st.gp_h),
            rf2_kN=0.5, rf2_top_kN=0.5, rf2_bot_kN=-0.5,
            e_elastic_kNmm=0.00125,
            e_fracture_kNmm=1.0e-4,  # Jump from 0.0 > 1e-7 MUST fail closed!
            mech_free_res_kN=-1.0e-9,  # Negative residual norm MUST fail closed!
            phase_kkt_res_kNmm=0.0,
            internal_increments=1, internal_iters=1, max_internal_iters_per_inc=1, internal_cutbacks=0,
        )
        ok, _, reasons = aic.check_matched_load_remesh_admissibility(
            st, st, re_eq, {"status": "CERTIFIED", "certified_area_fraction": float("nan")}
        )
        self.assertFalse(ok)
        joined = "|".join(reasons)
        self.assertIn("CONTINUUM_CERT_FAILED", joined)
        self.assertIn("REEQ_NEGATIVE_MECH_RESIDUAL", joined)
        self.assertIn("NEAR_ZERO_FRACTURE_ENERGY_JUMP", joined)

        # Extra GP key inside re_eq must fail GP_KEYSET_MISMATCH
        re_eq.gp_h[(99, 1)] = 0.0
        ok2, _, reasons2 = aic.check_matched_load_remesh_admissibility(
            st, st, re_eq, {"status": "CERTIFIED", "certified_area_fraction": 1.0}
        )
        self.assertFalse(ok2)
        self.assertIn("REEQ_GP_KEYSET_MISMATCH", reasons2)

    def test_gap08_and_gap09_max_iters_peak_shrink_and_attempted_work_counters(self) -> None:
        st = _make_mini_state()
        call = {"n": 0}

        class _MixedDifficultyBackend:
            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                call["n"] += 1
                du = u_next - c.u_ext_mm
                if call["n"] == 1:
                    # Injected rejection to test attempted vs accepted separation
                    return aic.TrialStepResult(
                        converged=False, u_ext_mm=u_next,
                        u_disp={}, d_node={}, d_elem={}, gp_h={},
                        rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
                        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
                        mech_free_res_kN=1.0, phase_kkt_res_kNmm=1.0,
                        internal_increments=2, internal_iters=18, max_internal_iters_per_inc=9, internal_cutbacks=1,
                        failure_reason="FORCED_FIRST_TRIAL_REJECT",
                    )
                # Accepted step with 3 internal increments [2, 2, 11] when du >= 4e-5 (avg=5 <= 8, max=11 > 8),
                # and easy [2, 2, 2] once shrunk to du < 4e-5!
                rf_next = c.rf2_kN
                if du >= 4.0e-5:
                    n_incs, tot_it, max_it = 3, 15, 11
                else:
                    n_incs, tot_it, max_it = 3, 6, 2
                return aic.TrialStepResult(
                    converged=True, u_ext_mm=u_next,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=rf_next, rf2_top_kN=rf_next, rf2_bot_kN=-rf_next,
                    e_elastic_kNmm=c.e_elastic_kNmm + rf_next * du, e_fracture_kNmm=c.e_fracture_kNmm,
                    mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
                    internal_increments=n_incs, internal_iters=tot_it, max_internal_iters_per_inc=max_it, internal_cutbacks=0,
                )

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                raise AssertionError("Remesh disabled")

        cfg = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=1.0e-4, du_min=1.0e-6, du_max=2.0e-4,
            tight_iters_min=8, shrink_factor=0.5, cutback_factor=0.5,
            remesh_enabled=False,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, st.u_ext_mm + 1.0e-4, _MixedDifficultyBackend())
        self.assertEqual(res["status"], "COMPLETED")
        # Trial 1 rejected (du=1e-4 -> cutback du=5e-5 >= 4e-5), Trial 2 accepted at du=5e-5 with max_iters=11 -> shrinks to 2.5e-5, Trials 3 & 4 finish remaining 5e-5!
        self.assertEqual(res["external_advances_accepted"], 3)
        self.assertEqual(res["rejected_load_trials"], 1)
        self.assertEqual(res["attempted_load_trials"], 4)
        self.assertEqual(res["cumulative_internal_iters"], 27)   # 15 + 6 + 6 accepted
        self.assertEqual(res["attempted_internal_iters"], 45)    # 18 rejected + 27 accepted!
        self.assertGreater(res["wall_time_s"], 0.0)


if __name__ == "__main__":
    unittest.main()
