#!/usr/bin/env python3
"""Targeted R2 regression tests closing R1-GAP-01..R1-GAP-10."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


def _make_mixed_q4_t3_state() -> aic.CommittedState:
    nodes = {
        1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
        4: (0.0, 0.5), 5: (0.5, 0.5), 6: (1.0, 0.5),
        7: (0.0, 1.0), 8: (0.5, 1.0), 9: (1.0, 1.0),
    }
    quads = {1: [1, 2, 5, 4], 2: [2, 3, 6, 5]}
    tris = {3: [4, 5, 7], 4: [5, 8, 7], 5: [5, 6, 8], 6: [6, 9, 8]}
    mesh = aic.MeshModel(
        nodes=nodes, quads=quads, tris=tris,
        n_top={7, 8, 9}, n_bottom={1, 2, 3}, n_pin={1},
        slit_y=0.5, slit_a0=0.0,
    )
    gp_h = {(eid, g): 0.0 for eid in quads for g in range(1, 5)}
    gp_h.update({(eid, 1): 0.0 for eid in tris})
    return aic.CommittedState(
        ext_step=0, remesh_cycle=0, u_ext_mm=0.0,
        u_disp={n: (0.0, 0.0) for n in nodes},
        d_node={n: 0.0 for n in nodes},
        d_elem={eid: 0.0 for eid in list(quads) + list(tris)},
        gp_h=gp_h,
        d_lb={n: 0.0 for n in nodes},
        d_ub={n: 1.0 for n in nodes},
        rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
        mesh=mesh,
    )


class TestAdaptiveIncrementControllerR2Diagnostics(unittest.TestCase):
    def test_r2_01_final_committed_state_reassembly_equilibrium_and_kkt(self) -> None:
        st0 = _make_mixed_q4_t3_state()
        be = osh.RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=1)
        tr = be.solve_load_advance(st0.clone(), 0.0080)
        self.assertTrue(tr.converged)
        st1 = aic.CommittedState(
            ext_step=1, remesh_cycle=0, u_ext_mm=tr.u_ext_mm,
            u_disp=tr.u_disp, d_node=tr.d_node, d_elem=tr.d_elem, gp_h=tr.gp_h,
            d_lb=dict(tr.d_node), d_ub=dict(st0.d_ub),
            rf2_kN=tr.rf2_kN, rf2_top_kN=tr.rf2_top_kN, rf2_bot_kN=tr.rf2_bot_kN,
            e_elastic_kNmm=tr.e_elastic_kNmm, e_fracture_kNmm=tr.e_fracture_kNmm,
            mesh=st0.mesh.clone(),
        )
        eq_step = osh.verify_state_coupled_equilibrium(st1_step_lb := aic.CommittedState(
            ext_step=1, remesh_cycle=0, u_ext_mm=tr.u_ext_mm,
            u_disp=tr.u_disp, d_node=tr.d_node, d_elem=tr.d_elem, gp_h=tr.gp_h,
            d_lb=dict(st0.d_lb), d_ub=dict(st0.d_ub),
            rf2_kN=tr.rf2_kN, rf2_top_kN=tr.rf2_top_kN, rf2_bot_kN=tr.rf2_bot_kN,
            e_elastic_kNmm=tr.e_elastic_kNmm, e_fracture_kNmm=tr.e_fracture_kNmm,
            mesh=st0.mesh.clone(),
        ), be)
        eq = osh.verify_state_coupled_equilibrium(st1, be)
        self.assertTrue(eq_step["mech_pass"] and eq_step["kkt_pass"] and eq_step["history_consistent"], eq_step)
        self.assertTrue(eq["mech_pass"] and eq["kkt_pass"] and eq["history_consistent"], eq)
        self.assertAlmostEqual(eq_step["phase_kkt_res_kNmm"], tr.phase_kkt_res_kNmm, places=13)
        self.assertAlmostEqual(eq["mech_free_res_kN"], tr.mech_free_res_kN, places=12)

    def test_r2_02_fabricated_restart_cert_unconditionally_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ev_file = Path(td) / "fake_parity.json"
            ev_file.write_text(json.dumps({"restart_parity": "PASS", "decision": "APPROVE"}), encoding="utf-8")
            ev_sha = hashlib.sha256(ev_file.read_bytes()).hexdigest().upper()
            cert = {
                "review_handoff_id": "HND-FAKE-20261216-001",
                "rc03_review_decision": "APPROVE",
                "native_restart_verified": True,
                "restart_parity": "PASS",
                "uel_sha256": "A" * 64,
                "inp_sha256": "B" * 64,
                "donor_sha256": "C" * 64,
                "evidence_path": str(ev_file),
                "evidence_sha256": ev_sha,
            }
            # Empty authoritative allowlist MUST reject even with matching hashes + PASS file
            ok, msg = aic.verify_native_rollback_qualification(
                True, cert, expected_uel_sha256="A" * 64, expected_inp_sha256="B" * 64, expected_donor_sha256="C" * 64
            )
            self.assertFalse(ok)
            self.assertIn("AUTHORITATIVE_ALLOWLIST_EMPTY", msg)

            # Even if an entry exists, missing caller pins or unrecognized handoff MUST fail closed
            orig = dict(aic.AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST)
            aic.AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST["HND-AUTH-001"] = {
                "uel_sha256": "A" * 64, "inp_sha256": "B" * 64, "donor_sha256": "C" * 64, "evidence_sha256": ev_sha
            }
            try:
                ok_nopin, msg_nopin = aic.verify_native_rollback_qualification(True, cert)
                self.assertFalse(ok_nopin)
                ok_bad_id, msg_bad_id = aic.verify_native_rollback_qualification(
                    True, cert, expected_uel_sha256="A" * 64, expected_inp_sha256="B" * 64, expected_donor_sha256="C" * 64
                )
                self.assertFalse(ok_bad_id)
                self.assertIn("UNRECOGNIZED_REVIEW_HANDOFF_ID", msg_bad_id)
            finally:
                aic.AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST.clear()
                aic.AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST.update(orig)

    def test_r2_03_equal_count_mesh_mutation_forces_matrix_rebuild(self) -> None:
        st_a = _make_mixed_q4_t3_state()
        be = osh.RealStaggeredCase1Backend()
        tr_a = be.solve_load_advance(st_a.clone(), 0.002)

        # Mutate ONLY triangle connectivity (same node coords, quads, elem counts, tie counts!)
        st_b = st_a.clone()
        st_b.mesh.tris[3] = [4, 5, 8]
        st_b.mesh.tris[4] = [4, 8, 7]
        self.assertNotEqual(be._mesh_assembly_digest(st_a.mesh), be._mesh_assembly_digest(st_b.mesh))
        phys_a = be._get_phys(st_a.mesh)
        phys_b = be._get_phys(st_b.mesh)
        self.assertIsNot(phys_a, phys_b)

        # Mutate ONLY n_pin BC with equal counts
        st_c = st_a.clone()
        st_c.mesh.n_pin = {2}
        self.assertIsNot(phys_a, be._get_phys(st_c.mesh))
        tr_c = be.solve_load_advance(st_c.clone(), 0.002)
        self.assertTrue(tr_a.converged and tr_c.converged)

        # Mutate ONLY hanging tie tuple with equal counts
        st_d = st_a.clone()
        st_e = st_a.clone()
        st_d.mesh.hanging_ties = [(5, 4, 6, [1, 2, 3])]
        st_e.mesh.hanging_ties = [(5, 4, 6, [1, 2])]
        self.assertNotEqual(be._mesh_assembly_digest(st_d.mesh), be._mesh_assembly_digest(st_e.mesh))
        self.assertNotEqual(st_d.fingerprint(), st_e.fingerprint())

    def test_r2_04_extra_field_keys_malformed_ties_and_load_exception_rollback(self) -> None:
        st_bad = _make_mixed_q4_t3_state()
        st_bad.d_node[999] = 0.0
        with self.assertRaises(ValueError):
            st_bad.validate_state_integrity()

        st_tie = _make_mixed_q4_t3_state()
        st_tie.mesh.hanging_ties = [(5, 4, 6, [99])]  # invalid DOF 99
        with self.assertRaises(ValueError):
            st_tie.validate_state_integrity()

        st = _make_mixed_q4_t3_state()
        pre_fp = st.fingerprint()

        class _ExplodingLoadBackend:
            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                c.d_node[1] = 0.99  # mutate clone then crash
                raise RuntimeError("SOLVER_CRASH_INJECTED")

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                raise AssertionError("Should not reach")

        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=1e-6, max_consecutive_rejections=1, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, 0.0001, _ExplodingLoadBackend())
        self.assertEqual(res["status"], "MAX_CONSECUTIVE_REJECTIONS_EXHAUSTED")
        self.assertEqual(res["committed_state_sha256"], pre_fp)
        self.assertTrue(res["rollback_events"][0]["bit_exact_rollback"])
        self.assertIn("SOLVER_CRASH_INJECTED", res["rejected_diagnostics"][0]["solver_exception"])

    def test_r2_05_chronological_substep_work_accounting_and_signed_defect(self) -> None:
        st = _make_mixed_q4_t3_state()
        be = osh.RealStaggeredCase1Backend(stag_tol=1.0e-5, max_stag_per_inc=80, max_internal_cutbacks=1)
        cfg = aic.ControllerConfig(mode="UNIFORM", du_init=5e-5, du_min=5e-5, du_max=5e-5, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, 5e-5, be)
        self.assertEqual(res["status"], "COMPLETED")
        m = res["history"][0]["metrics"]
        self.assertIn("dW_ext_internal_chronological_kNmm", m)
        self.assertIn("dW_ext_outer_trapezoid_kNmm", m)
        self.assertIn("work_quadrature_diff_kNmm", m)
        self.assertIn("energy_balance_signed_kNmm", m)
        self.assertGreaterEqual(m["attempted_substep_count"], m["internal_increments"])

    def test_r2_06_unresolved_refinement_classification_and_rejected_metrics_preserved(self) -> None:
        st = _make_mixed_q4_t3_state()
        st.d_node[5] = 0.80
        st.d_lb[5] = 0.80
        st.u_ext_mm = 0.0080

        class _ReeqFailKeepValuesBackend:
            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                du = u_next - c.u_ext_mm
                return aic.TrialStepResult(
                    converged=True, u_ext_mm=u_next,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=0.5, rf2_top_kN=0.5, rf2_bot_kN=-0.5,
                    e_elastic_kNmm=c.e_elastic_kNmm + 0.5 * (c.rf2_kN + 0.5) * du,
                    e_fracture_kNmm=c.e_fracture_kNmm,
                    mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
                    internal_increments=1, internal_iters=2, max_internal_iters_per_inc=2, internal_cutbacks=0,
                )

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                return aic.TrialStepResult(
                    converged=False, u_ext_mm=c.u_ext_mm,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=0.6123, rf2_top_kN=0.6123, rf2_bot_kN=-0.6123,
                    e_elastic_kNmm=0.0031, e_fracture_kNmm=0.0004,
                    mech_free_res_kN=1.2e-4, phase_kkt_res_kNmm=3.4e-5,
                    internal_increments=1, internal_iters=80, max_internal_iters_per_inc=80, internal_cutbacks=0,
                    failure_reason="STAGGERED_REEQ_DID_NOT_CONVERGE",
                    failure_diagnostics={"iteration_trace": [{"stag_iter": 80, "max_dd_update": 0.002}]},
                )

        cfg = aic.ControllerConfig(
            mode="UNIFORM", du_init=5e-5, du_min=5e-5, du_max=5e-5,
            remesh_enabled=True, max_remesh_cycles=3, max_remesh_rejections=1,
        )
        res = aic.AdaptiveIncrementController(cfg).run(st, 0.00810, _ReeqFailKeepValuesBackend())
        self.assertEqual(res["status"], "COMPLETED")
        self.assertTrue(res["remesh_required_but_unresolved"])
        self.assertGreaterEqual(len(res["rejected_diagnostics"]), 1)
        rm_diag = res["rejected_diagnostics"][0]
        self.assertAlmostEqual(rm_diag["reeq_summary"]["rf2_kN"], 0.6123, places=6)
        self.assertAlmostEqual(rm_diag["reeq_summary"]["e_elastic_kNmm"], 0.0031, places=6)
        self.assertEqual(rm_diag["reeq_summary"]["failure_diagnostics"]["iteration_trace"][0]["stag_iter"], 80)
        self.assertTrue(any(h["kind"] == "REMESH_DEFERRED_SAME_MESH_POLICY" for h in res["history"]))


if __name__ == "__main__":
    unittest.main()
