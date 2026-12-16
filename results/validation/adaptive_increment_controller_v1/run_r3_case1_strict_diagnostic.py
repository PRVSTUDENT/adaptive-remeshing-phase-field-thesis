#!/usr/bin/env python3
"""Bounded Case 1 R3 strict donor-qualification, MPC generalized reaction & FIX-13 diagnostic (0 PBS)."""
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
    max_du1 = max_du2 = max_dd = 0.0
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


def _state_summary(
    state: aic.CommittedState,
    label: str,
    solver: osh.RealStaggeredCase1Backend,
    trial_lb: Dict[int, float] | None = None,
) -> Dict[str, Any]:
    eq = osh.verify_state_coupled_equilibrium(state, solver, trial_obstacle_lb=trial_lb)
    return {
        "label": label,
        "u_ext_mm": float(state.u_ext_mm),
        "n_nodes": len(state.mesh.nodes),
        "n_quads": len(state.mesh.quads),
        "n_tris": len(state.mesh.tris),
        "n_elems": len(state.mesh.quads) + len(state.mesh.tris),
        "n_hanging_ties": len(state.mesh.hanging_ties),
        "nodal_d_min": float(min(state.d_node.values())),
        "nodal_d_max": float(max(state.d_node.values())),
        "elem_d_max": float(max(state.d_elem.values())),
        "rf2_generalized_top_kN": float(eq["rf2_top_kN"]),
        "rf2_generalized_bot_kN": float(eq["rf2_bot_kN"]),
        "reaction_definitions": eq["reaction_definitions"],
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
    ax.set_title(title, fontsize=8.8, fontweight="bold")
    return pc


def main() -> int:
    t0 = time.perf_counter()
    solver = osh.RealStaggeredCase1Backend(stag_tol=1.0e-4, max_stag_per_inc=80, max_internal_cutbacks=3)

    # 1. Exactly ONE strictly gated Case 1 virgin ramp enforcing ALL criteria including 1e-7 energy balance
    donor, ramp_cert = osh.run_qualified_case1_causal_donor_ramp(
        u_cap_mm=0.008850, du_init=5.0e-5, du_min=1.0e-6, du_max=2.0e-4,
        max_external_steps=500, max_consecutive_rejections=20, stop_on_max_d=0.50,
    )

    acc_hist = ramp_cert["accepted_history"]
    ru = [h["u_ext_mm"] for h in acc_hist]
    rf = [h["metrics"]["rf2_kN"] for h in acc_hist]
    rd = [max(h["metrics"].get("d_max", 0.0), 0.0) for h in acc_hist]
    rerr = [max(h["metrics"]["energy_balance_err_kNmm"], 1e-16) for h in acc_hist]

    # Note: reconstruct nodal max d curve accurately from accepted trajectory
    fig_mesh = THIS_DIR / "fig_r3_case1_mesh_damage_states.png"
    fig_diag = THIS_DIR / "fig_r3_case1_diagnostic_summary.png"

    snapshots: Dict[str, Any] = {
        "schema": "METHOD_C_R3_REPLAYABLE_STATE_SNAPSHOTS_V1",
        "exact_r1_terminal_replay": "MISSING_EXACT_R1_STATE_REPLAY",
    }

    if donor is None:
        # Fail closed as mandated: DO NOT attempt FIX-13 without a fully admissible donor
        report: Dict[str, Any] = {
            "schema": "METHOD_C_ADAPTIVE_INC_R3_CASE1_DIAGNOSTIC_V1",
            "elapsed_wall_s": time.perf_counter() - t0,
            "qualified_donor_obtained": False,
            "strict_qualified_ramp": ramp_cert,
            "fix13_receiver_attempted": False,
            "reason": "NO_FULLY_ADMISSIBLE_CAUSAL_DONOR_OBTAINED",
            "exact_r1_terminal_replay": "MISSING_EXACT_R1_STATE_REPLAY",
        }
        # Clean 2-panel ramp + energy-defect plot
        fig2, ax2 = plt.subplots(1, 2, figsize=(12.8, 4.8), constrained_layout=True)
        fig2.suptitle("Case 1 R3 Strictly Gated Ramp — Fail-Closed Outcome (Zero Admissible Trigger)", fontsize=11.0, fontweight="bold")
        ax2[0].plot(ru, rf, "o-", color="#1b6ca8", lw=1.6, label="Fully Admissible Steps (RF2 [kN])")
        ax2[0].set_xlabel("u2 [mm]")
        ax2[0].set_ylabel("Generalized RF2 [kN]")
        ax2[0].set_title(f"(a) Terminated: {ramp_cert['controller_status']} at u2={ramp_cert['u_final_mm']:.6f} mm")
        ax2[0].grid(True, ls="--", alpha=0.4)
        ax2[0].legend(fontsize=8.0)
        ax2[1].semilogy(ru, rerr, "s-", color="#2e9f6b", ms=3.5, label="Accepted |dE_tot - dW_int| [kN*mm]")
        ax2[1].axhline(1e-7, color="#c0392b", ls="--", label="Registered Energy Tol 1e-7 kN*mm")
        ax2[1].set_xlabel("u2 [mm]")
        ax2[1].set_ylabel("Absolute Energy Defect [kN*mm]")
        ax2[1].set_title("(b) Step Energy-Balance Verification")
        ax2[1].grid(True, which="both", ls="--", alpha=0.35)
        ax2[1].legend(fontsize=8.0)
        fig2.savefig(fig_diag, dpi=180)
        plt.close(fig2)
    else:
        pre_donor_fp = donor.fingerprint()
        donor_sum = _state_summary(donor, "FULLY_ADMISSIBLE_CAUSAL_DONOR", solver)
        snapshots["donor_state"] = osh.export_replayable_state_dict(donor)

        # Prepare ONE FIX-13 receiver at unchanged displacement inside transaction guard
        cfg_rm = aic.ControllerConfig(
            mode="CONVERGENCE_ADAPTIVE",
            du_init=1.25e-5, du_min=1.0e-6, du_max=2.0e-4,
            remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=1,
        )
        want_rm, prep, rm_note = aic.evaluate_causal_refinement_and_transfer(donor.clone(), cfg_rm)
        assert want_rm and prep is not None, f"Expected FIX-13 mark at d_max={donor_sum['nodal_d_max']}: {rm_note}"
        transferred, cert_report, marked_eids = prep
        transferred_sum = _state_summary(transferred, "PRE_REEQ_FIX13_TRANSFERRED_RECEIVER", solver)
        snapshots["transferred_state"] = osh.export_replayable_state_dict(transferred)

        # R2-GAP-05: Pre-reeq history shortfall + parent/child stiffness + non-committed fixed-d mech solve
        r2_gap05_attr = osh.diagnose_fix13_receiver_history_and_stiffness(donor, transferred, solver)

        # Attempt at most ONE fixed-load staggered re-equilibration (max 80 iters, 0 forward steps)
        re_eq = solver.solve_fixed_load_reequilibration(transferred.clone(), record_trace=True)
        rm_ok, rm_metrics, rm_reasons = aic.check_matched_load_remesh_admissibility(donor, transferred, re_eq, cert_report)
        post_donor_fp = donor.fingerprint()
        assert post_donor_fp == pre_donor_fp, "Donor mutated during receiver transaction!"

        re_eq_state = aic.CommittedState(
            ext_step=donor.ext_step, remesh_cycle=transferred.remesh_cycle, u_ext_mm=re_eq.u_ext_mm,
            u_disp=re_eq.u_disp, d_node=re_eq.d_node, d_elem=re_eq.d_elem, gp_h=re_eq.gp_h,
            d_lb=dict(transferred.d_lb), d_ub=dict(transferred.d_ub),
            rf2_kN=re_eq.rf2_kN, rf2_top_kN=re_eq.rf2_top_kN, rf2_bot_kN=re_eq.rf2_bot_kN,
            e_elastic_kNmm=re_eq.e_elastic_kNmm, e_fracture_kNmm=re_eq.e_fracture_kNmm,
            mesh=transferred.mesh.clone(),
        )
        re_eq_sum = _state_summary(re_eq_state, "POST_REEQ_RECEIVER_ATTEMPT", solver, trial_lb=transferred.d_lb)
        snapshots["reeq_attempt_state"] = osh.export_replayable_state_dict(re_eq_state)

        force_pct = (re_eq.rf2_kN - donor.rf2_kN) / donor.rf2_kN * 100.0
        el_pct = (re_eq.e_elastic_kNmm - donor.e_elastic_kNmm) / donor.e_elastic_kNmm * 100.0
        fr_pct = (re_eq.e_fracture_kNmm - donor.e_fracture_kNmm) / donor.e_fracture_kNmm * 100.0
        max_ancestry_defect = ramp_cert["max_energy_defect_across_ancestry_kNmm"]

        # Figure 1: Topology-aware mesh/damage states (color=d_elem, title explicitly notes nodal d_max & admissibility)
        fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.9), constrained_layout=True)
        fig.suptitle(
            f"Case 1 R3 Strictly Qualified Causal Donor (all {ramp_cert['accepted_advances_count']} steps PASS, max |dE-dW|={max_ancestry_defect:.2e}<=1e-7) & Single FIX-13 Attempt at u2={donor.u_ext_mm:.6f} mm",
            fontsize=10.6, fontweight="bold",
        )
        pc0 = _plot_topology_damage_panel(
            axes[0], donor.mesh, donor.d_elem,
            f"(a) QUALIFIED Donor (ALL GATES PASS)\n{donor_sum['n_elems']} elems, nodal dmax={donor_sum['nodal_d_max']:.4f}, gen RF2={donor_sum['rf2_generalized_top_kN']:.4f} kN",
        )
        _plot_topology_damage_panel(
            axes[1], transferred.mesh, transferred.d_elem,
            f"(b) Raw FIX-13 Transfer (PRE-REEQ, NOT COM)\n{transferred_sum['n_elems']} elems, {transferred_sum['n_hanging_ties']} ties, gen dRF={r2_gap05_attr['fixed_damage_mechanical_solve']['force_continuity_vs_donor_pct']:+.2f}%",
        )
        tag = "ACCEPTED" if rm_ok else "REJECTED_ROLLED_BACK"
        _plot_topology_damage_panel(
            axes[2], re_eq_state.mesh, re_eq_state.d_elem,
            f"(c) Re-eq Attempt ({tag})\nnodal dmax={re_eq_sum['nodal_d_max']:.4f}, gen dRF={force_pct:+.2f}%, |Top+Bot|={re_eq_sum['reaction_definitions']['rf2_generalized_imbalance_kN']:.1e}",
        )
        cb = fig.colorbar(pc0, ax=axes, shrink=0.92, pad=0.02)
        cb.set_label("Element-mean damage d_elem [-] (nodal d_max shown in titles)")
        fig.savefig(fig_mesh, dpi=180)
        plt.close(fig)

        # Figure 2: 2x2 diagnostic summary (Ramp, Energy Defect <= 1e-7, Staggered Update/KKT, Staggered RF2/dmax/Energy)
        fig2, ax2 = plt.subplots(2, 2, figsize=(13.2, 9.0), constrained_layout=True)
        fig2.suptitle(
            f"Case 1 R3 Qualified Virgin-Ramp Evidence & Fixed-Load FIX-13 Re-equilibration Trace ({tag})",
            fontsize=11.4, fontweight="bold",
        )
        ax2[0, 0].plot(ru, rf, "o-", ms=2.5, color="#1b6ca8", lw=1.4, label="Fully Admissible Ramp RF2 [kN]")
        ax2[0, 0].axvline(donor.u_ext_mm, color="#2e9f6b", ls="--", lw=1.3, label=f"Qualified Trigger u2={donor.u_ext_mm:.6f} mm")
        ax2[0, 0].set_xlabel("u2 [mm]")
        ax2[0, 0].set_ylabel("Generalized RF2 [kN]")
        ax2[0, 0].set_title(f"(a) Strictly Qualified Virgin Ramp ({ramp_cert['accepted_advances_count']} steps, dmax={donor_sum['nodal_d_max']:.4f})")
        ax2[0, 0].grid(True, ls="--", alpha=0.4)
        ax2[0, 0].legend(fontsize=7.8)

        ax2[0, 1].semilogy(ru, rerr, "s-", ms=2.5, color="#2e9f6b", lw=1.3, label="Step |dE_tot - dW_int| [kN*mm]")
        ax2[0, 1].axhline(1e-7, color="#c0392b", ls="--", lw=1.2, label="Registered Tolerance 1e-7 kN*mm")
        ax2[0, 1].set_xlabel("u2 [mm]")
        ax2[0, 1].set_ylabel("Absolute Energy Defect [kN*mm]")
        ax2[0, 1].set_title(f"(b) Step Energy-Balance Audit (max={max_ancestry_defect:.2e} <= 1e-7 PASS)")
        ax2[0, 1].grid(True, which="both", ls="--", alpha=0.35)
        ax2[0, 1].legend(fontsize=7.8)

        trace = (re_eq.failure_diagnostics or {}).get("iteration_trace", [])
        tr_it = [t["stag_iter"] for t in trace]
        tr_dd = [max(t["max_dd_update"], 1e-16) for t in trace]
        tr_kkt = [max(t["kkt_final_consistent_kNmm"], 1e-16) for t in trace]
        tr_rf = [t["rf2_kN"] for t in trace]
        tr_dmax = [t["d_max"] for t in trace]
        ax2[1, 0].semilogy(tr_it, tr_dd, "o-", ms=2.5, color="#1b6ca8", label="max|dd_iter|")
        ax2[1, 0].semilogy(tr_it, tr_kkt, "s--", ms=2.5, color="#d9822b", label="Final-State KKT [kN*mm]")
        ax2[1, 0].axhline(1e-4, color="#1b6ca8", ls=":", lw=1.0, label="Staggered tol 1e-4")
        ax2[1, 0].axhline(1e-6, color="#d9822b", ls=":", lw=1.0, label="KKT tol 1e-6")
        ax2[1, 0].set_xlabel("Staggered Iteration Index")
        ax2[1, 0].set_ylabel("Norm (log scale)")
        ax2[1, 0].set_title(f"(c) Re-eq Convergence Trace ({tag})")
        ax2[1, 0].grid(True, which="both", ls="--", alpha=0.35)
        ax2[1, 0].legend(fontsize=7.6)

        ax2[1, 1].plot(tr_it, tr_rf, "o-", ms=2.2, color="#1b6ca8", label="Generalized RF2 [kN]")
        ax2[1, 1].axhline(donor.rf2_kN * 0.95, color="#1b6ca8", ls=":", lw=1.0, label="-5% Continuity Band")
        ax2[1, 1].set_xlabel("Staggered Iteration Index")
        ax2[1, 1].set_ylabel("Generalized RF2 [kN]", color="#1b6ca8")
        ax2_r = ax2[1, 1].twinx()
        ax2_r.plot(tr_it, tr_dmax, "^:", ms=2.2, color="#c0392b", label="Nodal d_max [-]")
        ax2_r.set_ylabel("Nodal d_max [-]", color="#c0392b")
        ax2[1, 1].set_title(f"(d) Re-eq Force & Damage Evolution (gen dRF={force_pct:+.2f}%)")
        ax2[1, 1].grid(True, ls="--", alpha=0.35)
        ax2[1, 1].legend(fontsize=7.6, loc="lower left")

        fig2.savefig(fig_diag, dpi=180)
        plt.close(fig2)

        report = {
            "schema": "METHOD_C_ADAPTIVE_INC_R3_CASE1_DIAGNOSTIC_V1",
            "elapsed_wall_s": time.perf_counter() - t0,
            "qualified_donor_obtained": True,
            "strict_qualified_ramp": ramp_cert,
            "donor_state": donor_sum,
            "authoritative_donor_rollback_check": {
                "pre_transaction_sha256": pre_donor_fp,
                "post_transaction_sha256": post_donor_fp,
                "bit_exact_preserved": pre_donor_fp == post_donor_fp,
            },
            "transferred_state": transferred_sum,
            "continuum_certification": cert_report,
            "marked_eids_count": len(marked_eids),
            "r2_gap05_history_and_stiffness_attribution": r2_gap05_attr,
            "reeq_admissible": bool(rm_ok),
            "reeq_reasons": rm_reasons,
            "reeq_metrics": rm_metrics,
            "reeq_continuity_pct": {
                "force_continuity_pct": float(force_pct),
                "elastic_energy_continuity_pct": float(el_pct),
                "fracture_energy_continuity_pct": float(fr_pct),
            },
            "reeq_state": re_eq_sum,
            "reeq_raw_iteration_trace": trace,
            "forward_advance_after_receiver": {"attempted": False, "maximum_authorized": 0},
            "exact_r1_terminal_replay": "MISSING_EXACT_R1_STATE_REPLAY",
            "figures": [
                str(fig_mesh.relative_to(REPO_ROOT)).replace("\\", "/"),
                str(fig_diag.relative_to(REPO_ROOT)).replace("\\", "/"),
            ],
        }

    snap_json = THIS_DIR / "R3_CASE1_STATE_SNAPSHOTS.json"
    snap_json.write_text(json.dumps(snapshots, separators=(",", ":")) + "\n", encoding="utf-8")
    out_json = THIS_DIR / "R3_CASE1_FOCUSED_DIAGNOSTIC.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    # Run complete live unittest suite (30/30) and refresh REGRESSION_TEST_REPORT & ARTIFACT_HASHES
    loader = unittest.TestLoader()
    suite = loader.discover(str(THIS_DIR / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=1)
    res = runner.run(suite)
    assert res.wasSuccessful(), "Regression suite did not pass 100%!"
    reg_rep = {
        "schema": "METHOD_C_ADAPTIVE_INC_REGRESSION_REPORT_V1_R3",
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "passed": res.wasSuccessful(),
    }
    (THIS_DIR / "REGRESSION_TEST_REPORT.json").write_text(json.dumps(reg_rep, indent=2) + "\n", encoding="utf-8")

    hash_path = THIS_DIR / "ARTIFACT_HASHES_SHA256.json"
    existing_hashes = json.loads(hash_path.read_text(encoding="utf-8")).get("files", {}) if hash_path.is_file() else {}
    for p in (
        THIS_DIR / "adaptive_increment_controller.py",
        THIS_DIR / "offline_solver_harness.py",
        THIS_DIR / "tests/test_adaptive_increment_controller_v1_r3_donor_and_mpc.py",
        THIS_DIR / "run_r3_case1_strict_diagnostic.py",
        THIS_DIR / "R3_CASE1_FOCUSED_DIAGNOSTIC.json",
        THIS_DIR / "R3_CASE1_STATE_SNAPSHOTS.json",
        THIS_DIR / "REGRESSION_TEST_REPORT.json",
        THIS_DIR / "HND-C22R-ADAPTINC-R2-20261216-001.validated-review.json",
        fig_mesh,
        fig_diag,
    ):
        if p.is_file():
            existing_hashes[str(p.relative_to(REPO_ROOT)).replace("\\", "/")] = {"bytes": p.stat().st_size, "sha256": _sha256(p)}
    hash_path.write_text(json.dumps({"schema": "METHOD_C_ADAPTIVE_INC_HASHES_V1_R3", "files": dict(sorted(existing_hashes.items()))}, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "qualified_donor_obtained": report["qualified_donor_obtained"],
        "ramp_status": ramp_cert["controller_status"],
        "donor_u2_mm": ramp_cert["u_final_mm"],
        "donor_d_max": ramp_cert["final_d_max"],
        "max_ancestry_energy_err": ramp_cert["max_energy_defect_across_ancestry_kNmm"],
        "reeq_admissible": report.get("reeq_admissible"),
        "reeq_reasons": report.get("reeq_reasons"),
        "reeq_continuity_pct": report.get("reeq_continuity_pct"),
        "reeq_gen_imbalance": report.get("reeq_state", {}).get("reaction_definitions", {}).get("rf2_generalized_imbalance_kN"),
        "tests": reg_rep,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
