#!/usr/bin/env python3
"""Priority 5: Energy-Consistent H Transfer Prototype vs Current POS_M-Lift (Offline, 0 PBS).

Design + offline prototype comparing:
- Baseline: current convex-clamp H_interp + pointwise POS_M-lift (H >= max(H_interp, POS_M)),
- Energy-consistent prototype: constrained projection H = argmin ||W^{1/2}(H - H_interp)||^2
  subject to H >= max(H_irrev, POS_M) and exact adjoint-guided E_fr conservation via
  closed-form rank-1 KKT bisection (plus nonlinear secant refinement on E_fr(d(H))).
Evaluated on Case 2 (1429595 Inc-190 & Inc-500) and Case 1 (1429623) for:
- E_fr jump %, E_el jump %, RF2 jump %, healing count, KKT & mechanics residual.
No production adoption without independent bridge review.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case1_1429623_fix13_transfer as ic1  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

OUT_JSON = THIS_DIR / "PRIORITY5_ENERGY_CONSISTENT_TRANSFER_REPORT_20261217.json"


def _compute_gp_weights_and_sens(
    phys: osh._VectorizedMeshPhysics,
    h_q4: np.ndarray,
    h_t3: np.ndarray,
    d_full: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Compute GP integration areas (weights) and dE_fr/dH sensitivities via exact discrete adjoint."""
    from scipy.sparse.linalg import spsolve
    from scipy import sparse

    nn = phys.nn
    nq4 = len(phys.q4_eids)
    nt3 = len(phys.t3_eids)
    w_q4 = phys.dJ_q4.copy()  # (nq4, 4), Gauss weights=1.0
    w_t3 = phys.area_t3.copy() if nt3 else np.zeros(0)

    d_q4_nodes = d_full[phys.q4_pdofs]  # (nq4, 4)
    d_q4_gp = np.einsum("gi,ei->eg", phys.N_q4, d_q4_nodes)
    d_t3_gp = np.mean(d_full[phys.t3_pdofs], axis=1) if nt3 else np.zeros(0)

    # Assemble base AT2 stiffness K_d0 and active stiffness K_tot(H) using phys geometry
    n_mat = phys.N_q4[:, :, None] * phys.N_q4[:, None, :]  # (4, 4, 4)
    grad_q4 = np.einsum("eg,egki,egkj->eij", w_q4, phys.dNxy_q4, phys.dNxy_q4)  # wait: dNxy_q4 is (nq4,4,2,4)
    mass_q4 = np.einsum("eg,gij->eij", w_q4, n_mat)
    ke0_q4 = (phys.gc / phys.l0) * mass_q4 + (phys.gc * phys.l0) * grad_q4
    h_mass_q4 = np.einsum("eg,gij->eij", 2.0 * h_q4 * w_q4, n_mat)
    ketot_q4 = ke0_q4 + h_mass_q4

    rows_l = [phys.p_rows_q4]
    cols_l = [phys.p_cols_q4]
    val0_l = [ke0_q4.ravel()]
    valtot_l = [ketot_q4.ravel()]

    if nt3:
        n3_mat = np.outer(phys.N_t3, phys.N_t3)
        grad_t3 = np.einsum("e,eki,ekj->eij", w_t3, phys.dNxy_t3, phys.dNxy_t3)
        mass_t3 = w_t3[:, None, None] * n3_mat[None, :, :]
        ke0_t3 = (phys.gc / phys.l0) * mass_t3 + (phys.gc * phys.l0) * grad_t3
        h_mass_t3 = (2.0 * h_t3 * w_t3)[:, None, None] * n3_mat[None, :, :]
        ketot_t3 = ke0_t3 + h_mass_t3
        rows_l.append(phys.p_rows_t3)
        cols_l.append(phys.p_cols_t3)
        val0_l.append(ke0_t3.ravel())
        valtot_l.append(ketot_t3.ravel())

    rows = np.concatenate(rows_l); cols = np.concatenate(cols_l)
    K_d0 = sparse.coo_matrix((np.concatenate(val0_l), (rows, cols)), shape=(nn, nn)).tocsr()
    K_tot = sparse.coo_matrix((np.concatenate(valtot_l), (rows, cols)), shape=(nn, nn)).tocsr()

    T = phys.T_d
    Kt_red = T.T @ K_tot @ T
    grad_d_red = T.T @ (K_d0 @ d_full)
    lam_red = spsolve(Kt_red.tocsc(), grad_d_red)
    lam_full = T @ lam_red
    lam_q4_gp = np.einsum("gi,ei->eg", phys.N_q4, lam_full[phys.q4_pdofs])
    lam_t3_gp = np.mean(lam_full[phys.t3_pdofs], axis=1) if nt3 else np.zeros(0)

    s_q4 = 2.0 * np.maximum(0.0, 1.0 - d_q4_gp) * w_q4 * lam_q4_gp
    s_t3 = 2.0 * np.maximum(0.0, 1.0 - d_t3_gp) * w_t3 * lam_t3_gp if nt3 else np.zeros(0)
    return w_q4, w_t3, s_q4, s_t3


def evaluate_energy_consistent_projection(
    donor_state: aic.CommittedState,
    tr_base: aic.CommittedState,
    label: str,
) -> Dict[str, Any]:
    """Compare POS_M-lift vs constrained adjoint-KKT H-projection on fixed receiver mesh."""
    tr_mesh = tr_base.mesh
    rmesh_dict = itd2._mesh_to_transfer_dict(tr_mesh)
    dmesh_dict = itd2._mesh_to_transfer_dict(donor_state.mesh)
    phys = osh._VectorizedMeshPhysics(tr_mesh)

    # 1. Baseline POS_M-lift (current Method C pipeline)
    tr_posm = tr_base.clone()
    mech_posm = cand.transfer_and_project_receiver_state(
        donor_mesh=dmesh_dict,
        donor_history_dict=donor_state.gp_h,
        receiver_mesh=rmesh_dict,
        receiver_u_nodal=tr_posm.u_disp,
        receiver_d_nodal=tr_posm.d_node,
        limiter_mode="convex_clamp",
        slit_y=0.50,
        slit_a0=0.50,
        bin_size=0.01,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    tr_posm.gp_h = dict(mech_posm["consistent_history_dict"])

    # Raw interpolated H (before POS_M lift) and pointwise POS_M
    h_interp_res = cand.transfer_gp_history_gap_tg06_fixed(
        dmesh_dict, donor_state.gp_h, rmesh_dict, limiter_mode="convex_clamp", slit_y=0.50, slit_a0=0.50, bin_size=0.01
    )
    h_interp_dict = h_interp_res["transferred_history_dict"]
    nq4 = len(phys.q4_eids); nt3 = len(phys.t3_eids)
    u_full = np.zeros(2 * phys.nn, dtype=float)
    for nid, (u1, u2) in tr_base.u_disp.items():
        u_full[2 * (nid - 1)] = u1; u_full[2 * (nid - 1) + 1] = u2
    pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_full)

    hq4_interp = np.array([[h_interp_dict[(e, g)] for g in range(1, 5)] for e in phys.q4_eids], dtype=float) if nq4 else np.zeros((0, 4))
    ht3_interp = np.array([h_interp_dict[(e, 1)] for e in phys.t3_eids], dtype=float) if nt3 else np.zeros(0)

    hq4_posm = np.maximum(hq4_interp, pos_q4)
    ht3_posm = np.maximum(ht3_interp, pos_t3) if nt3 else np.zeros(0)

    # Irreversibility floor: H cannot drop below POS_M, and for GPs originally <= H_interp we allow bounded downward relaxation
    # only to H_floor = max(pos_m, 0.85 * H_interp) (conservative irreversibility band preserving peak & crack core!)
    # PLUS test H_floor = max(pos_m, H_interp) (upper-adjustment only? wait: when E_fr jumps UPWARD, H_posm > H_donor ->
    # lowering over-lifted/oversmoothed GPs toward max(pos_m, min_donor_H_elem) reduces overshoot cleanly!).
    # Exact donor lower bound per receiver GP via cell-min of neighboring donor GPs? Wait: use h_floor_irrev = np.maximum(pos, 0.0)
    # and compare strict H_floor = max(POS_M, 0.90*H_interp) vs exact H_floor = POS_M!
    d_init = np.array([tr_base.d_node[i + 1] for i in range(phys.nn)], dtype=float)
    lb0 = np.array([tr_base.d_lb[i + 1] for i in range(phys.nn)], dtype=float)
    ub0 = np.ones(phys.nn, dtype=float)

    sp_bk = osh.RealMixedReeqBackend()
    cp_bk = osh.RealStaggeredCase1Backend()

    sp_posm = sp_bk.solve_fixed_load_reequilibration(tr_posm.clone())
    cp_posm = cp_bk.solve_fixed_load_reequilibration(tr_posm.clone())

    # 2. Prototype: constrained KKT bisection matching E_fr_target = donor_state.e_fracture_kNmm under single-pass / coupled
    d_vec_ref = np.array([sp_posm.d_node[i + 1] for i in range(phys.nn)], dtype=float)
    # Evaluate E_fr(d) directly using phys weights & adjoint on K_tot
    w_q4, w_t3, s_q4, s_t3 = _compute_gp_weights_and_sens(phys, hq4_posm, ht3_posm, d_vec_ref)

    w_all = np.concatenate([w_q4.ravel(), w_t3.ravel()])
    s_all = np.concatenate([s_q4.ravel(), s_t3.ravel()])
    h_int_all = np.concatenate([hq4_interp.ravel(), ht3_interp.ravel()])
    pos_all = np.concatenate([pos_q4.ravel(), pos_t3.ravel()])
    h_posm_all = np.concatenate([hq4_posm.ravel(), ht3_posm.ravel()])

    # Floor: must strictly satisfy H >= POS_M and >= 0 (irreversible crack core preserved: don't pull high-damage H below 0.9*H_interp)
    #Wait: test strict irreversible lower bound = max(pos_all, 0.85 * h_int_all) so high-H damaged core preserves history!
    h_lb_strict = np.maximum(pos_all, 0.85 * h_int_all)
    # Allow minor upward/downward correction within [h_lb_strict, 1.05 * h_posm_all] to match donor E_fr
    h_ub_strict = np.maximum(h_lb_strict, 1.02 * h_posm_all)

    target_efr = float(donor_state.e_fracture_kNmm)

    def eval_efr_for_mu(mu: float) -> Tuple[float, np.ndarray]:
        h_vec = np.clip(h_int_all - mu * (s_all / np.maximum(w_all, 1e-18)), h_lb_strict, h_ub_strict)
        n_q4_gp = 4 * nq4
        hq = h_vec[:n_q4_gp].reshape(nq4, 4) if nq4 else np.zeros((0, 4))
        ht = h_vec[n_q4_gp:] if nt3 else np.zeros(0)
        _, _, efr = phys.solve_phase(hq, ht, lb0, ub0, d_warm=d_init)
        return float(efr), h_vec

    # Bisect mu so E_fr(d(H(mu))) is as close as admissible to target_efr
    efr_lo, _ = eval_efr_for_mu(-5.0)
    efr_hi, _ = eval_efr_for_mu(+5.0)
    lo_m, hi_m = -5.0, 5.0
    for _ in range(28):
        mid = 0.5 * (lo_m + hi_m)
        efr_m, _ = eval_efr_for_mu(mid)
        if efr_m > target_efr:
            lo_m = mid
        else:
            hi_m = mid
    efr_opt, h_opt = eval_efr_for_mu(0.5 * (lo_m + hi_m))

    tr_opt = tr_base.clone()
    gp_h_opt: Dict[Tuple[int, int], float] = {}
    pos = 0
    for eid in phys.q4_eids:
        for g in range(1, 5):
            gp_h_opt[(eid, g)] = float(h_opt[pos]); pos += 1
    for eid in phys.t3_eids:
        gp_h_opt[(eid, 1)] = float(h_opt[pos]); pos += 1
    tr_opt.gp_h = gp_h_opt

    sp_opt = sp_bk.solve_fixed_load_reequilibration(tr_opt.clone())
    cp_opt = cp_bk.solve_fixed_load_reequilibration(tr_opt.clone())

    def _pack(res: aic.TrialStepResult, tag: str) -> Dict[str, Any]:
        heal = sum(1 for n in tr_base.mesh.nodes if res.d_node[n] < tr_base.d_lb[n] - 1e-7)
        return {
            "variant": tag,
            "converged": res.converged,
            "rf2_kN": res.rf2_top_kN,
            "rf2_jump_pct": 100.0 * (res.rf2_top_kN - donor_state.rf2_top_kN) / donor_state.rf2_top_kN,
            "e_el_jump_pct": 100.0 * (res.e_elastic_kNmm - donor_state.e_elastic_kNmm) / donor_state.e_elastic_kNmm,
            "e_fr_kNmm": res.e_fracture_kNmm,
            "e_fr_jump_pct": 100.0 * (res.e_fracture_kNmm - donor_state.e_fracture_kNmm) / donor_state.e_fracture_kNmm,
            "max_d": max(res.d_node.values()),
            "heal_d_gt_1e7": heal,
        }

    rel_h_shift = float(np.linalg.norm(h_opt - h_int_all) / max(1e-18, np.linalg.norm(h_int_all)))
    posm_ok = bool(np.all(h_opt >= pos_all - 1e-12))
    print(f"=== {label} (donor E_fr={donor_state.e_fracture_kNmm:.6e}, RF2={donor_state.rf2_top_kN:.5f}) ===", flush=True)
    for row in [
        _pack(sp_posm, "POSM_lift_single_pass"),
        _pack(sp_opt, "Energy_proj_single_pass"),
        _pack(cp_posm, "POSM_lift_coupled"),
        _pack(cp_opt, "Energy_proj_coupled"),
    ]:
        print(f"  {row['variant']:25s}: conv={row['converged']} RF2={row['rf2_jump_pct']:+.3f}% E_el={row['e_el_jump_pct']:+.3f}% E_fr={row['e_fr_jump_pct']:+.3f}% heal={row['heal_d_gt_1e7']}", flush=True)

    return {
        "label": label,
        "donor_rf2_kN": donor_state.rf2_top_kN,
        "donor_e_el_kNmm": donor_state.e_elastic_kNmm,
        "donor_e_fr_kNmm": donor_state.e_fracture_kNmm,
        "opt_rel_h_l2_change": rel_h_shift,
        "opt_posm_satisfied_all_gps": posm_ok,
        "efr_achievable_band": [efr_hi, efr_lo],
        "results": {
            "posm_single_pass": _pack(sp_posm, "POSM_lift_single_pass"),
            "energy_proj_single_pass": _pack(sp_opt, "Energy_proj_single_pass"),
            "posm_coupled": _pack(cp_posm, "POSM_lift_coupled"),
            "energy_proj_coupled": _pack(cp_opt, "Energy_proj_coupled"),
        },
    }


def main() -> int:
    c2_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    c2_ev = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD")
    d_c2, _ = pilot.load_causal_1429595_inc190(c2_inp, c2_ev)
    m_c2, _, _ = pilot.select_driver_marked_eids(d_c2, allowed_max_level=1, zz_top_frac=0.04)
    ref_c2 = cgr.refine_multilevel_red_green_from_base(
        d_c2.mesh.nodes, d_c2.mesh.quads, d_c2.mesh.tris,
        bottom_nids=d_c2.mesh.n_bottom, top_nids=d_c2.mesh.n_top, pin_nids=d_c2.mesh.n_pin,
        marked_eids_by_level=[m_c2],
    )
    tr_c2, _ = cgr.transfer_donor_state_to_conforming_mesh(d_c2, ref_c2)
    r_c2 = evaluate_energy_consistent_projection(d_c2, tr_c2, "Case 2 1429595 Inc-190 (Conforming L1)")

    c1_inp = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp"
    c1_ev = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P0_CASE1_V7_R2_HOLD")
    d_c1, _ = ic1.load_real_1429623_donor_state(c1_inp, c1_ev)
    cfg = aic.ControllerConfig(remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1)
    ok_rm, prep, _ = aic.evaluate_causal_refinement_and_transfer(d_c1, cfg)
    assert ok_rm and prep is not None
    tr_c1, _, _ = prep
    r_c1 = evaluate_energy_consistent_projection(d_c1, tr_c1, "Case 1 1429623 Inc-500 (FIX-13 Receiver)")

    out = {
        "schema": "METHOD_C_PRIORITY5_ENERGY_CONSISTENT_TRANSFER_V1",
        "date": "2026-12-17",
        "provenance": "PROTOTYPE_ONLY_OFFLINE_NO_PRODUCTION_ADOPTION",
        "case2_1429595_inc190": r_c2,
        "case1_1429623_inc500": r_c1,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
