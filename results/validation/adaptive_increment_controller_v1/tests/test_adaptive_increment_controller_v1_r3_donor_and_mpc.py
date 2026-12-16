#!/usr/bin/env python3
"""Targeted R3 regression tests closing R2-GAP-01..R2-GAP-08."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
PKG_DIR = THIS_DIR.parent
if str(PKG_DIR) not in sys.path:
    sys.path.insert(0, str(PKG_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402


def _make_hanging_patch_state() -> aic.CommittedState:
    """3-quad analytical hanging-node patch: hanging node 7=(0.5,0.5) tied to bottom node 2 and top node 5."""
    nodes = {
        1: (0.0, 0.0), 2: (0.5, 0.0), 3: (1.0, 0.0),
        4: (0.0, 1.0), 5: (0.5, 1.0), 6: (1.0, 1.0),
        7: (0.5, 0.5), 8: (1.0, 0.5),
    }
    quads = {
        1: [1, 2, 5, 4],
        2: [2, 3, 8, 7],
        3: [7, 8, 6, 5],
    }
    hanging_ties = [(7, 2, 5, [1, 2, 3])]
    mesh = aic.MeshModel(
        nodes=nodes, quads=quads, tris={},
        n_top={4, 5, 6}, n_bottom={1, 2, 3}, n_pin={1},
        hanging_ties=hanging_ties, slit_y=0.5, slit_a0=0.0,
    )
    gp_h = {(eid, g): 0.0 for eid in quads for g in range(1, 5)}
    d0 = {n: 0.0 for n in nodes}
    # Asymmetric damage on top-right quad so f_full[7] is nonzero -> carried via tie (7,2,5) to top node 5 & bottom node 2!
    d0[6] = 0.35
    d0[8] = 0.25
    d_elem = {eid: sum(d0[n] for n in conn) / 4.0 for eid, conn in quads.items()}
    return aic.CommittedState(
        ext_step=0, remesh_cycle=0, u_ext_mm=0.0,
        u_disp={n: (0.0, 0.0) for n in nodes},
        d_node=d0, d_elem=d_elem, gp_h=gp_h, d_lb=dict(d0), d_ub={n: 1.0 for n in nodes},
        rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0, mesh=mesh,
    )


class TestAdaptiveIncrementControllerR3(unittest.TestCase):
    def test_r3_01_discarded_subdivision_branch_excluded_from_chronological_work(self) -> None:
        st = _make_hanging_patch_state()
        st.rf2_kN = 1.0
        # Discarded pass 0: substep 1 converged (accepted=True, in_final_accepted_pass=False) with rf2=999.0, substep 2 failed;
        # Final pass 1: two clean linear substeps with constant rf2=1.0 -> exact work = 1.0 * 1e-4 = 1e-4 kN*mm
        du = 1.0e-4
        subrecs = [
            {"cutback_pass": 0, "n_sub": 2, "substep_index": 1, "u_mm": 0.5e-4, "iters": 3, "accepted": True, "pass_completed": False, "in_final_accepted_pass": False, "rf2_kN": 999.0},
            {"cutback_pass": 0, "n_sub": 2, "substep_index": 2, "u_mm": 1.0e-4, "iters": 80, "accepted": False, "pass_completed": False, "in_final_accepted_pass": False, "rf2_kN": 999.0},
            {"cutback_pass": 1, "n_sub": 2, "substep_index": 1, "u_mm": 0.5e-4, "iters": 2, "accepted": True, "pass_completed": True, "in_final_accepted_pass": True, "rf2_kN": 1.0},
            {"cutback_pass": 1, "n_sub": 2, "substep_index": 2, "u_mm": 1.0e-4, "iters": 2, "accepted": True, "pass_completed": True, "in_final_accepted_pass": True, "rf2_kN": 1.0},
        ]
        tr = aic.TrialStepResult(
            converged=True, u_ext_mm=du,
            u_disp=st.u_disp, d_node=st.d_node, d_elem=st.d_elem, gp_h=st.gp_h,
            rf2_kN=1.0, rf2_top_kN=1.0, rf2_bot_kN=-1.0,
            e_elastic_kNmm=1.0e-4, e_fracture_kNmm=0.0,
            mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
            internal_increments=2, internal_iters=87, max_internal_iters_per_inc=80, internal_cutbacks=1,
            substep_records=subrecs, attempted_substep_count=4,
        )
        adm, metrics, reasons = aic.check_load_advance_admissibility(st, tr, u_requested_mm=du)
        self.assertTrue(adm, reasons)
        self.assertEqual(metrics["discarded_substep_count"], 2)
        self.assertAlmostEqual(metrics["dW_ext_internal_chronological_kNmm"], 1.0e-4, places=14)
        self.assertAlmostEqual(metrics["energy_balance_err_kNmm"], 0.0, places=14)

    def test_r3_02_energy_rejected_donor_rollback_and_empty_pass_fail(self) -> None:
        st = _make_hanging_patch_state()
        pre_fp = st.fingerprint()

        class _EnergyBadBackend:
            def solve_load_advance(self, c: aic.CommittedState, u_next: float) -> aic.TrialStepResult:
                du = u_next - c.u_ext_mm
                return aic.TrialStepResult(
                    converged=True, u_ext_mm=u_next,
                    u_disp=c.u_disp, d_node=c.d_node, d_elem=c.d_elem, gp_h=c.gp_h,
                    rf2_kN=1.0, rf2_top_kN=1.0, rf2_bot_kN=-1.0,
                    e_elastic_kNmm=c.e_elastic_kNmm + 1.0 * du + 5.0e-6,  # violates 1e-7 gate!
                    e_fracture_kNmm=c.e_fracture_kNmm,
                    mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
                    internal_increments=1, internal_iters=2, max_internal_iters_per_inc=2, internal_cutbacks=0,
                )

            def solve_fixed_load_reequilibration(self, c: aic.CommittedState) -> aic.TrialStepResult:
                raise AssertionError("Should not remesh")

        cfg = aic.ControllerConfig(mode="CONVERGENCE_ADAPTIVE", du_init=5e-5, du_min=1e-5, max_consecutive_rejections=2, remesh_enabled=False)
        res = aic.AdaptiveIncrementController(cfg).run(st, 5e-5, _EnergyBadBackend())
        self.assertEqual(res["external_advances_accepted"], 0)
        self.assertEqual(res["committed_state_sha256"], pre_fp)
        self.assertTrue(any("ENERGY_BALANCE_EXCEEDED" in r for r in res["rollback_events"][0]["reasons"]))

        # Also test that an empty in_final_accepted_pass path is rejected fail-closed
        tr_empty = aic.TrialStepResult(
            converged=True, u_ext_mm=1e-5,
            u_disp=st.u_disp, d_node=st.d_node, d_elem=st.d_elem, gp_h=st.gp_h,
            rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0, e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
            mech_free_res_kN=0.0, phase_kkt_res_kNmm=0.0,
            internal_increments=1, internal_iters=1, internal_cutbacks=0,
            substep_records=[{"u_mm": 1e-5, "rf2_kN": 0.0, "accepted": True, "in_final_accepted_pass": False}],
        )
        adm_e, _, reasons_e = aic.check_load_advance_admissibility(st, tr_empty)
        self.assertFalse(adm_e)
        self.assertTrue(any("INVALID_CHRONOLOGICAL_SUBSTEP_PATH" in r for r in reasons_e))

    def test_r3_03_analytical_hanging_node_patch_mpc_reaction_and_virtual_work(self) -> None:
        st = _make_hanging_patch_state()
        be = osh.RealStaggeredCase1Backend()
        phys = be._get_phys(st.mesh)
        d_vec = np.array([st.d_node[i + 1] for i in range(phys.nn)])
        u2 = 0.01
        u_full, mres, rft, rfb, eel, _K = phys.solve_mech(d_vec, u2)
        rxns = phys.eval_reaction_definitions(u_full, d_vec)
        self.assertLessEqual(mres, 1e-12)
        # Generalized reactions from T_u^T f_full MUST balance to machine zero & match elastic virtual work
        self.assertLessEqual(rxns["rf2_generalized_imbalance_kN"], 1e-12, rxns)
        self.assertAlmostEqual(0.5 * rxns["rf2_top_generalized_kN"] * u2, eel, places=13)
        # Verify raw nodal sum on n_top/n_bottom missed the MPC hanging-node force on this asymmetric patch!
        self.assertGreater(rxns["rf2_raw_full_sum_imbalance_kN"], 1e-4, rxns)

    def test_r3_04_pre_trial_obstacle_audit_cannot_be_masked_by_post_commit_lb(self) -> None:
        st = _make_hanging_patch_state()
        be = osh.RealStaggeredCase1Backend()
        phys = be._get_phys(st.mesh)
        # Construct state where node 4 wants higher damage than st.d_lb[4]=0, so Kd*d - fd < 0 at d=st.d_node;
        # Setting trial_obstacle_lb = st.d_lb detects huge positive KKT residual (>1e-6) EVEN IF st_next sets d_lb = d_next!
        tr = be.solve_load_advance(st.clone(), 0.008)
        self.assertTrue(tr.converged)
        cand = aic.CommittedState(
            ext_step=1, remesh_cycle=0, u_ext_mm=tr.u_ext_mm,
            u_disp=tr.u_disp, d_node=tr.d_node, d_elem=tr.d_elem, gp_h=tr.gp_h,
            d_lb=dict(tr.d_node), d_ub=dict(st.d_ub),
            rf2_kN=tr.rf2_kN, rf2_top_kN=tr.rf2_top_kN, rf2_bot_kN=tr.rf2_bot_kN,
            e_elastic_kNmm=tr.e_elastic_kNmm, e_fracture_kNmm=tr.e_fracture_kNmm, mesh=st.mesh.clone(),
        )
        cand_above = cand.clone()
        cand_above.d_node[8] = cand.d_node[8] + 0.05  # too high: Kd d - fd > 0!
        cand_above.d_lb = dict(cand_above.d_node)
        # At active post-commit LB == d_node, KKT only checks max(0, -(Kd d - fd)) = 0 (MASKED!!),
        # whereas under pre-trial st.d_lb (d_node > st.d_lb -> inactive!), KKT checks |Kd d - fd| >> 1e-6!!
        eq = osh.verify_state_coupled_equilibrium(cand_above, be, trial_obstacle_lb=st.d_lb)
        self.assertFalse(eq["kkt_pass"], eq)
        self.assertGreater(eq["phase_kkt_under_trial_obstacle_kNmm"], 1e-4)
        self.assertLessEqual(eq["phase_kkt_under_post_commit_obstacle_kNmm"], 1e-5)


if __name__ == "__main__":
    unittest.main()
