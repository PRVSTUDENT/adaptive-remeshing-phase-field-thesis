#!/usr/bin/env python3
"""Priority 4: Damped Staggered Re-Equilibration Offline Candidate Study (Case 1 1429623).

Tests damage under-relaxation (damping factor ramping 0.5 -> 1.0) during initial
re-equilibration iterations/increments on the real Case 1 1429623.mmaster02 FIX-13
late-load receiver (u2 = 0.008600 mm, max_d = 0.9927) where undamped coupled transfer failed.
Labeled CANDIDATE_ONLY_OFFLINE until independent bridge review; zero gate or Gc modifications.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict, List

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import isolated_case1_1429623_fix13_transfer as ic1  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

OUT_JSON = THIS_DIR / "PRIORITY4_DAMPED_STAGGERED_1429623_REPORT_20261217.json"


def run_damped_staggered_reeq(
    phys: osh._VectorizedMeshPhysics,
    tr_state: aic.CommittedState,
    donor_state: aic.CommittedState,
    *,
    alpha_start: float = 0.5,
    ramp_iters: int = 10,
    max_iters: int = 160,
    lb_mode: str = "stepwise_monotone",
    label: str = "damped",
) -> Dict[str, Any]:
    """Solve fixed-load staggered re-equilibration with damage under-relaxation ramping alpha_start -> 1.0."""
    nn = phys.nn
    u2_mm = float(tr_state.u_ext_mm)
    d_init = np.array([tr_state.d_node[i + 1] for i in range(nn)], dtype=float)
    lb0 = np.array([tr_state.d_lb[i + 1] for i in range(nn)], dtype=float)
    ub0 = np.array([tr_state.d_ub[i + 1] for i in range(nn)], dtype=float)
    h_q4_comm = np.array([[tr_state.gp_h[(eid, g)] for g in range(1, 5)] for eid in phys.q4_eids], dtype=float)
    h_t3_comm = np.array([tr_state.gp_h[(eid, 1)] for eid in phys.t3_eids], dtype=float) if phys.t3_eids else np.zeros(0)

    d_curr = d_init.copy()
    d_prev_step = d_init.copy()
    converged = False
    mech_res = float("inf")
    kkt_res = float("inf")
    rf2_top = rf2_bot = e_el = e_fr = 0.0
    h_q4_fin = h_q4_comm.copy()
    h_t3_fin = h_t3_comm.copy()
    step_heal_count = 0
    trace: List[Dict[str, Any]] = []

    for it in range(1, max_iters + 1):
        if ramp_iters <= 1:
            alpha = 1.0
        else:
            frac = min(1.0, float(it - 1) / float(ramp_iters))
            alpha = alpha_start + (1.0 - alpha_start) * frac

        u_full, mech_res, rf2_top, rf2_bot, e_el, _ = phys.solve_mech(d_curr, u2_mm)
        pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_full)
        h_q4_trial = np.maximum(h_q4_comm, pos_q4)
        h_t3_trial = np.maximum(h_t3_comm, pos_t3) if len(h_t3_comm) else np.zeros(0)

        lb_active = np.maximum(lb0, d_curr) if lb_mode == "stepwise_monotone" else lb0
        d_target, kkt_pre, e_fr = phys.solve_phase(h_q4_trial, h_t3_trial, lb_active, ub0, d_warm=d_curr)
        d_next = np.clip((1.0 - alpha) * d_curr + alpha * d_target, lb0, ub0)
        if float(np.min(d_next - d_prev_step)) < -1e-7:
            step_heal_count += 1
        d_prev_step = d_curr.copy()
        diff_update = float(np.max(np.abs(d_next - d_curr)))
        diff_fixed_pt = float(np.max(np.abs(d_target - d_next)))
        d_curr = d_next

        # Re-evaluate consistent coupled residuals at (u(d_curr), d_curr, H(u(d_curr)))
        u_full, mech_res, rf2_top, rf2_bot, e_el, _ = phys.solve_mech(d_curr, u2_mm)
        pq4_fin, pt3_fin = phys.compute_exp5r1_pos_m(u_full)
        h_q4_fin = np.maximum(h_q4_comm, pq4_fin)
        h_t3_fin = np.maximum(h_t3_comm, pt3_fin) if len(h_t3_comm) else np.zeros(0)
        kkt_res, e_fr = phys.eval_phase_kkt_and_efrac(h_q4_fin, h_t3_fin, lb0, ub0, d_curr)

        if it <= 12 or it % 10 == 0 or (diff_update <= 1e-8 and mech_res <= aic.TOL_MECH_KN and kkt_res <= aic.TOL_KKT_KNMM):
            trace.append({
                "iter": it,
                "alpha": float(alpha),
                "diff_update": diff_update,
                "diff_target": diff_fixed_pt,
                "rf2_kN": float(rf2_top),
                "e_el_kNmm": float(e_el),
                "e_fr_kNmm": float(e_fr),
                "max_d": float(np.max(d_curr)),
                "mech_res_kN": float(mech_res),
                "kkt_res_kNmm": float(kkt_res),
            })

        if (
            diff_update <= 1e-8
            and diff_fixed_pt <= 1e-8
            and mech_res <= aic.TOL_MECH_KN
            and kkt_res <= aic.TOL_KKT_KNMM
        ):
            converged = True
            break

    heal_vs_lb0_gt_1e7 = int(np.sum(d_curr < lb0 - 1e-7))
    heal_vs_lb0_max = float(max(0.0, np.max(lb0 - d_curr)))
    h_heal_gt_1e7 = int(np.sum(h_q4_fin < h_q4_comm - 1e-7))
    if len(h_t3_comm):
        h_heal_gt_1e7 += int(np.sum(h_t3_fin < h_t3_comm - 1e-7))

    def _pct(new: float, old: float) -> float:
        return 100.0 * (new - old) / (abs(old) if abs(old) > 1e-18 else 1.0)

    rf2_pct = _pct(rf2_top, donor_state.rf2_top_kN)
    eel_pct = _pct(e_el, donor_state.e_elastic_kNmm)
    efr_pct = _pct(e_fr, donor_state.e_fracture_kNmm)
    admissible = bool(
        converged
        and abs(rf2_pct) <= 5.0
        and abs(eel_pct) <= 5.0
        and heal_vs_lb0_gt_1e7 == 0
        and h_heal_gt_1e7 == 0
    )
    return {
        "label": label,
        "provenance": "CANDIDATE_ONLY_OFFLINE_PENDING_REVIEW",
        "alpha_start": alpha_start,
        "ramp_iters": ramp_iters,
        "lb_mode": lb_mode,
        "converged": converged,
        "admissible_rf2_eel_5pct_no_heal": admissible,
        "iterations_done": it,
        "rf2_kN": float(rf2_top),
        "rf2_jump_pct_vs_donor": rf2_pct,
        "e_el_kNmm": float(e_el),
        "e_el_jump_pct_vs_donor": eel_pct,
        "e_fr_kNmm": float(e_fr),
        "e_fr_jump_pct_vs_donor": efr_pct,
        "max_d_before": float(np.max(d_init)),
        "max_d_after": float(np.max(d_curr)),
        "heal_vs_lb0_gt_1e7": heal_vs_lb0_gt_1e7,
        "max_heal_vs_lb0": heal_vs_lb0_max,
        "step_to_step_heal_gt_1e7": step_heal_count,
        "h_heal_gt_1e7": h_heal_gt_1e7,
        "mech_res_kN": float(mech_res),
        "kkt_res_kNmm": float(kkt_res),
        "trace_sample": trace,
    }


def main() -> int:
    inp_path = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp"
    ev_dir = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P0_CASE1_V7_R2_HOLD")
    donor_state, donor_meta = ic1.load_real_1429623_donor_state(inp_path, ev_dir)

    cfg = aic.ControllerConfig(remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1)
    ok_rm, prep, _ = aic.evaluate_causal_refinement_and_transfer(donor_state, cfg)
    assert ok_rm and prep is not None
    tr_base, _cert, marked = prep
    tr_c = tr_base.clone()
    tr_mech = cand.transfer_and_project_receiver_state(
        donor_mesh=itd2._mesh_to_transfer_dict(donor_state.mesh),
        donor_history_dict=donor_state.gp_h,
        receiver_mesh=itd2._mesh_to_transfer_dict(tr_c.mesh),
        receiver_u_nodal=tr_c.u_disp,
        receiver_d_nodal=tr_c.d_node,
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
    tr_c.gp_h = dict(tr_mech["consistent_history_dict"])

    phys = osh._VectorizedMeshPhysics(tr_c.mesh)
    configs = [
        ("undamped_alpha1_stepwise", 1.0, 1, "stepwise_monotone"),
        ("damped_0p5_to_1p0_stepwise_10it", 0.5, 10, "stepwise_monotone"),
        ("damped_0p5_to_1p0_stepwise_25it", 0.5, 25, "stepwise_monotone"),
        ("damped_0p5_to_1p0_lb0_10it", 0.5, 10, "initial_lb0"),
        ("damped_0p5_to_1p0_lb0_25it", 0.5, 25, "initial_lb0"),
    ]
    results: List[Dict[str, Any]] = []
    for label, a0, rit, lb_mode in configs:
        r = run_damped_staggered_reeq(
            phys, tr_c, donor_state,
            alpha_start=a0, ramp_iters=rit, max_iters=160, lb_mode=lb_mode, label=label,
        )
        print(
            f"{label}: conv={r['converged']} adm={r['admissible_rf2_eel_5pct_no_heal']} "
            f"iters={r['iterations_done']} RF2={r['rf2_kN']:.5f} ({r['rf2_jump_pct_vs_donor']:+.3f}%) "
            f"E_el={r['e_el_jump_pct_vs_donor']:+.3f}% E_fr={r['e_fr_jump_pct_vs_donor']:+.3f}% "
            f"max_d={r['max_d_after']:.4f} heal_lb0={r['heal_vs_lb0_gt_1e7']} heal_step={r['step_to_step_heal_gt_1e7']} "
            f"mech={r['mech_res_kN']:.2e} kkt={r['kkt_res_kNmm']:.2e}",
            flush=True,
        )
        results.append(r)

    report = {
        "schema": "METHOD_C_PRIORITY4_DAMPED_STAGGERED_REPORT_V1",
        "date": "2026-12-17",
        "provenance": "CANDIDATE_ONLY_OFFLINE_PENDING_REVIEW",
        "donor": donor_meta,
        "receiver_elems": len(tr_c.mesh.quads) + len(tr_c.mesh.tris),
        "variants": results,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", OUT_JSON, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
