#!/usr/bin/env python3
"""Focused R2 bounded Case 1 diagnostic + R1-GAP-04 energy decomposition (zero PBS)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import time
import unittest
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
from matplotlib.collections import PolyCollection
import matplotlib.pyplot as plt
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import adaptive_increment_controller as aic  # noqa: E402
import offline_solver_harness as osh  # noqa: E402

REPO_ROOT = THIS_DIR.parents[2]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _mpc_compatibility_residuals(state: aic.CommittedState) -> Dict[str, float]:
    """Compute exact max nodal displacement and damage tying residuals across all hanging_ties."""
    max_du1 = 0.0
    max_du2 = 0.0
    max_dd = 0.0
    for tie in state.mesh.hanging_ties:
        h_n, p1, p2 = int(tie[0]), int(tie[1]), int(tie[2])
        dofs = set(tie[3]) if len(tie) == 4 else {1, 2, 3}
        if 1 in dofs:
            max_du1 = max(max_du1, abs(state.u_disp[h_n][0] - 0.5 * (state.u_disp[p1][0] + state.u_disp[p2][0])))
        if 2 in dofs:
            max_du2 = max(max_du2, abs(state.u_disp[h_n][1] - 0.5 * (state.u_disp[p1][1] + state.u_disp[p2][1])))
        if 3 in dofs:
            max_dd = max(max_dd, abs(state.d_node[h_n] - 0.5 * (state.d_node[p1] + state.d_node[p2])))
    return {"max_u1_tie_res_mm": float(max_du1), "max_u2_tie_res_mm": float(max_du2), "max_d_tie_res": float(max_dd)}


def _state_summary(state: aic.CommittedState, label: str, solver: osh.RealStaggeredCase1Backend) -> Dict[str, Any]:
    eq = osh.verify_state_coupled_equilibrium(state, solver)
    return {
        "label": label,
        "u_ext_mm": float(state.u_ext_mm),
        "n_nodes": len(state.mesh.nodes),
        "n_quads": len(state.mesh.quads),
        "n_tris": len(state.mesh.tris),
        "n_elems": len(state.mesh.quads) + len(state.mesh.tris),
        "n_hanging_ties": len(state.mesh.hanging_ties),
        "d_min": float(min(state.d_node.values())),
        "d_max": float(max(state.d_node.values())),
        "rf2_kN": float(state.rf2_kN),
        "e_elastic_kNmm": float(state.e_elastic_kNmm),
        "e_fracture_kNmm": float(state.e_fracture_kNmm),
        "mpc_residuals": _mpc_compatibility_residuals(state),
        "coupled_audit": eq,
        "state_sha256": state.fingerprint(),
    }


def _plot_topology_damage_panel(ax: Any, mesh: aic.MeshModel, d_elem: Dict[int, float], title: str) -> Any:
    polys: List[np.ndarray] = []
    vals: List[float] = []
    for eid, conn in sorted(mesh.quads.items()):
        polys.append(np.array([mesh.nodes[n] for n in conn], dtype=float))
        vals.append(float(d_elem[eid]))
    for eid, conn in sorted(mesh.tris.items()):
        polys.append(np.array([mesh.nodes[n] for n in conn], dtype=float))
        vals.append(float(d_elem[eid]))
    pc = PolyCollection(polys, array=np.array(vals, dtype=float), cmap="inferno", edgecolor="#222222", linewidth=0.25)
    pc.set_clim(0.0, 1.0)
    ax.add_collection(pc)
    ax.plot([0.0, 0.5], [0.5, 0.5], color="#00e5ff", lw=1.4, ls="--", label="Initial slit (y=0.5)")
    ax.set_xlim(0.42, 0.62)
    ax.set_ylim(0.42, 0.58)
    ax.set_aspect("equal")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_title(title, fontsize=9.2, fontweight="bold")
    return pc


def _hybrid_energy_diagnostic_probe(state: aic.CommittedState, solver: osh.RealStaggeredCase1Backend, du_probe: float = 1.0e-6) -> Dict[str, Any]:
    """Compare raw dE_tot vs dW_ext on a small 1e-6 mm advance to isolate hybrid split vs quadrature (R1-GAP-04)."""
    tr = solver.solve_load_advance(state.clone(), state.u_ext_mm + du_probe)
    adm, metrics, reasons = aic.check_load_advance_admissibility(state, tr, u_requested_mm=state.u_ext_mm + du_probe)
    # Also compute exact full quadratic elastic strain energy sum(0.5*eps:C0:eps) vs POS_M for physical attribution
    phys = solver._get_phys(state.mesh)
    u_full = np.array([val for n in range(1, phys.nn + 1) for val in tr.u_disp[n]], dtype=float)
    pos_q4, pos_t3 = phys.compute_exp5r1_pos_m(u_full)
    # Full quadratic psi_0 vs hybrid pos_m difference
    psi0_el_minus_pos = 0.0
    if len(phys.q4_eids):
        ue = u_full[phys.q4_udofs]
        eps = np.einsum("ekij,ej->eki", phys.B_q4, ue)
        e11, e22, g12 = eps[:, :, 0], eps[:, :, 1], eps[:, :, 2]
        tr_e = e11 + e22
        psi0_q4 = 0.5 * osh.C12_0 * (tr_e ** 2) + osh.C33_0 * (e11 ** 2 + e22 ** 2 + 0.5 * (g12 ** 2))
        psi0_el_minus_pos += float(np.sum(phys.dJ_q4 * (psi0_q4 - pos_q4)))
    if len(phys.t3_eids):
        ue3 = u_full[phys.t3_udofs]
        eps3 = np.einsum("eij,ej->ei", phys.B_t3, ue3)
        e11, e22, g12 = eps3[:, 0], eps3[:, 1], eps3[:, 2]
        psi0_t3 = 0.5 * osh.C12_0 * ((e11 + e22) ** 2) + osh.C33_0 * (e11 ** 2 + e22 ** 2 + 0.5 * (g12 ** 2))
        psi0_el_minus_pos += float(np.sum(phys.area_t3 * (psi0_t3 - pos_t3)))
    return {
        "u_from_mm": float(state.u_ext_mm),
        "du_probe_mm": float(du_probe),
        "converged": bool(tr.converged),
        "admissible": bool(adm),
        "reasons": reasons,
        "dE_el_kNmm": metrics.get("dE_el_kNmm"),
        "dE_frac_kNmm": metrics.get("dE_frac_kNmm"),
        "dE_tot_kNmm": metrics.get("dE_tot_kNmm"),
        "dW_ext_outer_trapezoid_kNmm": metrics.get("dW_ext_outer_trapezoid_kNmm"),
        "dW_ext_internal_chronological_kNmm": metrics.get("dW_ext_internal_chronological_kNmm"),
        "work_quadrature_diff_kNmm": metrics.get("work_quadrature_diff_kNmm"),
        "energy_balance_signed_kNmm": metrics.get("energy_balance_signed_kNmm"),
        "energy_balance_err_kNmm": metrics.get("energy_balance_err_kNmm"),
        "integral_psi0_minus_pos_m_kNmm": float(psi0_el_minus_pos),
        "substep_count": len(tr.substep_records),
    }


def main() -> int:
    t0 = time.perf_counter()
    solver = osh.RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=3)

    # 1. Reconstruct Case 1 ramp causally stopping AT THE FIRST ADMISSIBLE CAUSAL TRIGGER (>= 0.50)
    donor, ramp_cert = osh.run_audited_case1_virgin_ramp(u0_mm=0.008850, stop_at_first_causal_trigger=True)
    donor_sum = _state_summary(donor, "AUDITED_CAUSAL_TRIGGER_DONOR", solver)

    # 2. Prepare ONE topology-preserving FIX-13 receiver transition at unchanged displacement
    cfg_r2 = aic.ControllerConfig(
        mode="CONVERGENCE_ADAPTIVE",
        du_init=1.25e-5, du_min=1.0e-6, du_max=2.0e-4,
        remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1,
    )
    want_rm, prep, note = aic.evaluate_causal_refinement_and_transfer(donor.clone(), cfg_r2)
    assert want_rm and prep is not None, f"Expected causal FIX-13 trigger at d_max={donor_sum['d_max']}: {note}"
    transferred, cert_report, marked_eids = prep
    transferred_sum = _state_summary(transferred, "PRE_REEQ_FIX13_TRANSFERRED_RECEIVER", solver)

    # 3. Attempt fixed-displacement staggered re-equilibration retaining FULL raw trace
    re_eq = solver.solve_fixed_load_reequilibration(transferred.clone(), record_trace=True)
    rm_ok, rm_metrics, rm_reasons = aic.check_matched_load_remesh_admissibility(donor, transferred, re_eq, cert_report)
    re_eq_state = aic.CommittedState(
        ext_step=donor.ext_step, remesh_cycle=transferred.remesh_cycle, u_ext_mm=re_eq.u_ext_mm,
        u_disp=re_eq.u_disp, d_node=re_eq.d_node, d_elem=re_eq.d_elem, gp_h=re_eq.gp_h,
        d_lb=dict(transferred.d_lb), d_ub=dict(transferred.d_ub),
        rf2_kN=re_eq.rf2_kN, rf2_top_kN=re_eq.rf2_top_kN, rf2_bot_kN=re_eq.rf2_bot_kN,
        e_elastic_kNmm=re_eq.e_elastic_kNmm, e_fracture_kNmm=re_eq.e_fracture_kNmm,
        mesh=transferred.mesh.clone(),
    )
    re_eq_sum = _state_summary(re_eq_state, "POST_REEQ_RECEIVER_ATTEMPT", solver)

    # 4. If re-eq passes all gates, attempt ONE bounded forward load advance du=0.0000125 mm (<=3 cutbacks); else stop cleanly
    forward_advance: Dict[str, Any]
    energy_probe_base = donor
    if rm_ok:
        committed_post_rm = aic.CommittedState(
            ext_step=donor.ext_step, remesh_cycle=transferred.remesh_cycle, u_ext_mm=re_eq.u_ext_mm,
            u_disp=re_eq.u_disp, d_node=re_eq.d_node, d_elem=re_eq.d_elem, gp_h=re_eq.gp_h,
            d_lb={n: max(transferred.d_lb[n], float(re_eq.d_node[n])) for n in transferred.mesh.nodes},
            d_ub=dict(transferred.d_ub),
            rf2_kN=re_eq.rf2_kN, rf2_top_kN=re_eq.rf2_top_kN, rf2_bot_kN=re_eq.rf2_bot_kN,
            e_elastic_kNmm=re_eq.e_elastic_kNmm, e_fracture_kNmm=re_eq.e_fracture_kNmm,
            mesh=transferred.mesh.clone(),
        )
        ctrl_fwd = aic.AdaptiveIncrementController(
            aic.ControllerConfig(
                mode="CONVERGENCE_ADAPTIVE", du_init=1.25e-5, du_min=1.0e-6, du_max=1.25e-5,
                max_consecutive_rejections=3, remesh_enabled=False,
            )
        )
        fwd_res = ctrl_fwd.run(committed_post_rm.clone(), committed_post_rm.u_ext_mm + 1.25e-5, solver)
        energy_probe_base = fwd_res["committed_state"]
        forward_advance = {
            "attempted": True,
            "requested_du_mm": 1.25e-5,
            "status": fwd_res["status"],
            "external_advances_accepted": fwd_res["external_advances_accepted"],
            "rejected_load_trials": fwd_res["rejected_load_trials"],
            "u_final_mm": fwd_res["u_final_mm"],
            "final_d_max": max(fwd_res["committed_state"].d_node.values()),
            "final_rf2_kN": fwd_res["committed_state"].rf2_kN,
            "history": fwd_res["history"],
            "rejected_diagnostics": fwd_res["rejected_diagnostics"],
            "rollback_events": fwd_res["rollback_events"],
        }
    else:
        forward_advance = {
            "attempted": False,
            "reason": "RECEIVER_FAILED_GATES_STOPPED_WITHOUT_COMMITTING",
            "rm_reasons": rm_reasons,
        }

    # 5. R1-GAP-04 energy defect probe at both current R2 state and 1e-6 probe on donor
    energy_diag = _hybrid_energy_diagnostic_probe(energy_probe_base, solver, du_probe=1.0e-6)
    # Also probe R1's pre-remesh regime (u=0.008850 -> 0.008851 mm) using chronological substep work
    r1_donor_full, _ = osh.run_audited_case1_virgin_ramp(u0_mm=0.008850, stop_at_first_causal_trigger=False)
    energy_diag_00885 = _hybrid_energy_diagnostic_probe(r1_donor_full, solver, du_probe=1.0e-6)

    # 6. Topology-aware 3-panel mesh/damage figure (donor -> raw transferred -> post-reeq attempt)
    fig_mesh = THIS_DIR / "fig_r2_case1_mesh_damage_states.png"
    fig, axes = plt.subplots(1, 3, figsize=(14.4, 4.6), constrained_layout=True)
    fig.suptitle(
        f"Case 1 R2 Causal-Crossing Donor & Single FIX-13 Transition at u2 = {donor.u_ext_mm:.6f} mm",
        fontsize=11.5, fontweight="bold",
    )
    pc0 = _plot_topology_damage_panel(
        axes[0], donor.mesh, donor.d_elem,
        f"(a) Causal Donor (ACCEPTED)\n{donor_sum['n_elems']} elems, dmax={donor_sum['d_max']:.4f}, RF2={donor_sum['rf2_kN']:.4f} kN",
    )
    _plot_topology_damage_panel(
        axes[1], transferred.mesh, transferred.d_elem,
        f"(b) Raw FIX-13 Transfer (PRE-REEQ)\n{transferred_sum['n_elems']} elems, {transferred_sum['n_hanging_ties']} ties, dmax={transferred_sum['d_max']:.4f}",
    )
    tag = "PASS" if rm_ok else "REJECTED_ROLLED_BACK"
    force_diff_pct = (re_eq.rf2_kN - donor.rf2_kN) / donor.rf2_kN * 100.0 if abs(donor.rf2_kN) > 1e-12 else float("nan")
    el_diff_pct = (re_eq.e_elastic_kNmm - donor.e_elastic_kNmm) / donor.e_elastic_kNmm * 100.0 if abs(donor.e_elastic_kNmm) > 1e-12 else float("nan")
    fr_diff_pct = (re_eq.e_fracture_kNmm - donor.e_fracture_kNmm) / donor.e_fracture_kNmm * 100.0 if abs(donor.e_fracture_kNmm) > 1e-12 else float("nan")
    _plot_topology_damage_panel(
        axes[2], re_eq_state.mesh, re_eq_state.d_elem,
        f"(c) Re-eq Attempt ({tag})\ndmax={re_eq_sum['d_max']:.4f}, dRF={force_diff_pct:+.2f}%",
    )
    cb = fig.colorbar(pc0, ax=axes, shrink=0.92, pad=0.02)
    cb.set_label("Element-mean damage d_elem [-]")
    fig.savefig(fig_mesh, dpi=180)
    plt.close(fig)

    # 7. Corrected physical & energy diagnostic summary figure addressing R1 figure_review
    fig_diag = THIS_DIR / "fig_r2_case1_diagnostic_summary.png"
    fig2, ax2 = plt.subplots(1, 2, figsize=(12.8, 4.8), constrained_layout=True)
    fig2.suptitle(
        "Case 1 R2 Audited Causal Ramp, Energy-Balance Probes & Re-eq Convergence Trace",
        fontsize=11.2, fontweight="bold",
    )
    ru = [r["u_ext_mm"] for r in ramp_cert["ramp_records"]]
    rf = [r["rf2_kN"] for r in ramp_cert["ramp_records"]]
    rd = [r["d_max"] for r in ramp_cert["ramp_records"]]
    ax2[0].plot(ru, rf, "o-", color="#1b6ca8", lw=1.8, label="Audited Causal Ramp RF2 [kN]")
    ax2[0].axvline(donor.u_ext_mm, color="#2e9f6b", ls="--", lw=1.3, label=f"First d>=0.50 ({donor.u_ext_mm:.4f} mm)")
    if forward_advance.get("attempted") and forward_advance.get("external_advances_accepted", 0) > 0:
        ax2[0].plot(forward_advance["u_final_mm"], forward_advance["final_rf2_kN"], "s", color="#c0392b", ms=7, label="Post-FIX13 Advance")
    ax2[0].set_xlabel("Top Displacement u2 [mm]")
    ax2[0].set_ylabel("Reaction Force RF2 [kN]", color="#1b6ca8")
    ax2[0].grid(True, ls="--", alpha=0.4)
    ax2_r = ax2[0].twinx()
    ax2_r.plot(ru, rd, "^:", color="#c0392b", lw=1.4, label="max d [-]")
    ax2_r.axhline(0.50, color="#c0392b", ls="-.", lw=0.9, alpha=0.7)
    ax2_r.set_ylabel("max d [-]", color="#c0392b")
    ax2[0].set_title("(a) Audited Virgin Ramp & First Trigger Crossing", fontsize=10.0, fontweight="bold")
    ax2[0].legend(fontsize=7.8, loc="upper left")

    tr_it = [t["stag_iter"] for t in (re_eq.failure_diagnostics or {}).get("iteration_trace", [])]
    tr_dd = [max(t["max_dd_update"], 1e-16) for t in (re_eq.failure_diagnostics or {}).get("iteration_trace", [])]
    tr_kkt = [max(t["kkt_final_consistent_kNmm"], 1e-16) for t in (re_eq.failure_diagnostics or {}).get("iteration_trace", [])]
    if tr_it:
        ax2[1].semilogy(tr_it, tr_dd, "o-", color="#1b6ca8", label="max|dd_iter|")
        ax2[1].semilogy(tr_it, tr_kkt, "s--", color="#d9822b", label="Final-State KKT [kN*mm]")
        ax2[1].axhline(1e-4, color="#1b6ca8", ls=":", lw=1.0, label="Staggered tol 1e-4")
        ax2[1].axhline(1e-6, color="#d9822b", ls=":", lw=1.0, label="Registered KKT tol 1e-6")
    ax2[1].set_xlabel("Staggered Iteration Index")
    ax2[1].set_ylabel("Residual / Update Norm (log scale)")
    ax2[1].set_title("(b) Fixed-Load FIX-13 Re-eq Raw Iteration Trace", fontsize=10.0, fontweight="bold")
    ax2[1].grid(True, which="both", ls="--", alpha=0.35)
    ax2[1].legend(fontsize=7.8)
    fig2.savefig(fig_diag, dpi=180)
    plt.close(fig2)

    out_report = {
        "schema": "METHOD_C_ADAPTIVE_INC_R2_CASE1_DIAGNOSTIC_V1",
        "elapsed_wall_s": time.perf_counter() - t0,
        "audited_causal_ramp": ramp_cert,
        "donor_state": donor_sum,
        "transferred_state": transferred_sum,
        "continuum_certification": cert_report,
        "marked_eids_count": len(marked_eids),
        "reeq_admissible": bool(rm_ok),
        "reeq_reasons": rm_reasons,
        "reeq_metrics": rm_metrics,
        "reeq_raw_continuity_pct": {
            "force_continuity_pct": float(force_diff_pct),
            "elastic_energy_continuity_pct": float(el_diff_pct),
            "fracture_energy_continuity_pct": float(fr_diff_pct),
        },
        "reeq_state": re_eq_sum,
        "reeq_raw_iteration_trace": (re_eq.failure_diagnostics or {}).get("iteration_trace", []),
        "forward_advance_after_fix13": forward_advance,
        "r1_gap04_energy_probe_at_r2_state": energy_diag,
        "r1_gap04_energy_probe_at_0p00885_state": energy_diag_00885,
        "figures": [
            str(fig_mesh.relative_to(REPO_ROOT)).replace("\\", "/"),
            str(fig_diag.relative_to(REPO_ROOT)).replace("\\", "/"),
        ],
    }
    out_json = THIS_DIR / "R2_CASE1_FOCUSED_DIAGNOSTIC.json"
    out_json.write_text(json.dumps(out_report, indent=2) + "\n", encoding="utf-8")

    # Update REGRESSION_TEST_REPORT.json cleanly from real live unittest discovery (expected 26/26)
    loader = unittest.TestLoader()
    suite = loader.discover(str(THIS_DIR / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=1)
    res = runner.run(suite)
    assert res.wasSuccessful(), "Regression suite did not pass 100%!"
    reg_rep = {
        "schema": "METHOD_C_ADAPTIVE_INC_REGRESSION_REPORT_V1_R2",
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "passed": res.wasSuccessful(),
    }
    (THIS_DIR / "REGRESSION_TEST_REPORT.json").write_text(json.dumps(reg_rep, indent=2) + "\n", encoding="utf-8")

    # Refresh ARTIFACT_HASHES_SHA256.json across R1 + R2 tracked files
    hash_path = THIS_DIR / "ARTIFACT_HASHES_SHA256.json"
    existing_hashes = json.loads(hash_path.read_text(encoding="utf-8")).get("files", {}) if hash_path.is_file() else {}
    r2_tracked = [
        THIS_DIR / "MATHEMATICAL_ALGORITHM_SPECIFICATION.md",
        THIS_DIR / "adaptive_increment_controller.py",
        THIS_DIR / "offline_solver_harness.py",
        THIS_DIR / "tests/test_adaptive_increment_controller_v1.py",
        THIS_DIR / "tests/test_adaptive_increment_controller_v1_r1_adversarial.py",
        THIS_DIR / "tests/test_adaptive_increment_controller_v1_r2_diagnostics.py",
        THIS_DIR / "run_r2_case1_focused_diagnostic.py",
        THIS_DIR / "R2_CASE1_FOCUSED_DIAGNOSTIC.json",
        THIS_DIR / "REGRESSION_TEST_REPORT.json",
        THIS_DIR / "HND-C22R-ADAPTINC-R1-20261216-001.validated-review.json",
        fig_mesh,
        fig_diag,
    ]
    for p in r2_tracked:
        if p.is_file():
            existing_hashes[str(p.relative_to(REPO_ROOT)).replace("\\", "/")] = {"bytes": p.stat().st_size, "sha256": _sha256(p)}
    hash_path.write_text(json.dumps({"schema": "METHOD_C_ADAPTIVE_INC_HASHES_V1_R2", "files": dict(sorted(existing_hashes.items()))}, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "donor_u2_mm": donor.u_ext_mm,
        "donor_d_max": donor_sum["d_max"],
        "reeq_admissible": rm_ok,
        "reeq_reasons": rm_reasons,
        "reeq_force_cont_pct": rm_metrics.get("force_continuity_pct"),
        "reeq_el_cont_pct": rm_metrics.get("elastic_energy_continuity_pct"),
        "reeq_fr_cont_pct": rm_metrics.get("fracture_energy_continuity_pct"),
        "forward_status": forward_advance.get("status", forward_advance.get("reason")),
        "energy_probe_00885_err": energy_diag_00885["energy_balance_err_kNmm"],
        "energy_probe_r2_err": energy_diag["energy_balance_err_kNmm"],
        "tests": reg_rep,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
