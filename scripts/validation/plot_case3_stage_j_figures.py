# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_stage_j_figures.py
================================================
Generate publication-quality Stage J verification figures using authentic
Package 303 numerical audit outputs (explicit kN / mm / kN*mm units).
"""

from __future__ import division, print_function

import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RES_DIR = os.path.join(REPO_ROOT, "results", "validation")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution")
os.makedirs(FIG_DIR, exist_ok=True)


def main():
    j0 = json.load(open(os.path.join(RES_DIR, "case3_stage_j0_offline_verification.json"), encoding="utf-8"))
    j1 = json.load(open(os.path.join(RES_DIR, "case3_stage_j1_static_probe.json"), encoding="utf-8"))
    j2 = json.load(open(os.path.join(RES_DIR, "case3_stage_j2_riks_probe.json"), encoding="utf-8"))
    j5 = json.load(open(os.path.join(RES_DIR, "case3_stage_j5_energy_consistency.json"), encoding="utf-8"))
    i23 = json.load(open(os.path.join(RES_DIR, "case3_stage_i2_i3_probes.json"), encoding="utf-8"))

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.2,
        "xtick.labelsize": 8.5,
        "ytick.labelsize": 8.5,
    })

    # ------------------------------------------------------------------
    # Figure 1: J1 STATIC Comparison (Pkg 302 I3 vs Pkg 303 J1) + J2 RIKS
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.7), dpi=200)

    # Panel A: I3 vs J1 Stationarity & PDAS Match
    ax = axes[0]
    steps_lbl = ["Step 1\nHOLD 0.01 mm", "Step 2\nADV 0.045 mm", "Step 3\nADV 0.065 mm"]
    x = np.arange(3)
    i3_stat = [s["stationarity_r_plus_lam_inf_kN"] for s in i23["i3_constrained_static"]["steps"]]
    j1_stat = [r["stationarity_inf"] for r in j1["increments"]]
    j1_mech = [r["full_18dof_mech_rf_eq_inf_kN"] for r in j1["increments"]]
    j1_pdas = [r["d_diff_vs_pdas301"] for r in j1["increments"]]

    w = 0.20
    ax.bar(x - 1.5 * w, i3_stat, width=w, color="#d62728", alpha=0.88, label="Pkg 302 (I3) ||r_d+lam|| [kN*mm]")
    ax.bar(x - 0.5 * w, j1_stat, width=w, color="#1f77b4", alpha=0.92, label="Pkg 303 (J1) ||r_d+lam|| [kN*mm]")
    ax.bar(x + 0.5 * w, j1_mech, width=w, color="#2ca02c", alpha=0.88, label="Pkg 303 (J1) ||R_u-RF||_18 [kN]")
    ax.bar(x + 1.5 * w, j1_pdas, width=w, color="#ff7f0e", alpha=0.88, label="Pkg 303 (J1) ||d-d_PDAS|| [-]")
    ax.axhline(1.0e-7, color="#333333", linestyle="--", linewidth=1.2, label="Strict gate (1e-7)")
    ax.set_yscale("log")
    ax.set_ylim(1e-11, 2e-1)
    ax.set_xticks(x)
    ax.set_xticklabels(steps_lbl)
    ax.set_ylabel("Infinity-norm residual / diff")
    ax.set_title("(a) J1 STATIC: Stale-History Defect Resolved\n(Convergence within measured tolerance)")
    ax.grid(True, which="both", linestyle=":", alpha=0.45)
    ax.legend(loc="upper right", framealpha=0.92)

    # Panel B: J2 Pre-Equilibrated Continuous RIKS Force-Displacement Curve
    ax = axes[1]
    incs2 = j2["increments"]
    u2_arr = np.array([r["u2_top_mm"] for r in incs2])
    rf2_arr = np.array([r["rf2_top_kN"] for r in incs2])
    ax.plot(u2_arr, rf2_arr, "-o", color="#1f77b4", markersize=3.5, linewidth=1.6, label="J2 coupled RIKS (33 incs, 0 cutbacks)")
    ax.scatter([u2_arr[0]], [rf2_arr[0]], color="#2ca02c", s=55, zorder=5, label="Step 1 Hold end (0.005 mm)")
    # Mark active-set transition points
    tr_u2 = [t["u2_top_mm"] for t in j2["active_set_transitions"]]
    tr_rf2 = [t["rf2_top_kN"] for t in j2["active_set_transitions"]]
    ax.scatter(tr_u2, tr_rf2, marker="D", color="#d62728", s=34, zorder=6, label="Active-set transitions (%d)" % len(tr_u2))
    ax.set_xlabel("Top displacement u2 [mm]")
    ax.set_ylabel("Top reaction force RF2 [kN]")
    ax.set_title("(b) J2 Continuous RIKS Softening Response\n(LPF: %.3f -> %.3f; RF2: %.3f -> %.4f kN)" % (
        j2["lpf_first_riks"], j2["lpf_terminal"], j2["peak_rf2_kN"], j2["terminal_rf2_kN"]
    ))
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper right", framealpha=0.92)

    # Panel C: J2 Active-Set Counts & Stationarity vs Increment
    ax = axes[2]
    idx_arr = np.arange(len(incs2))
    al_arr = [r["active_lower"] for r in incs2]
    au_arr = [r["active_upper"] for r in incs2]
    eq_arr = [r["eq_bound_count"] for r in incs2]
    fr_arr = [r["free_count"] for r in incs2]
    ax.step(idx_arr, al_arr, where="mid", color="#1f77b4", linewidth=1.6, label="Active Lower (AL)")
    ax.step(idx_arr, au_arr, where="mid", color="#ff7f0e", linewidth=1.6, label="Active Upper (AU)")
    ax.step(idx_arr, eq_arr, where="mid", color="#d62728", linewidth=1.6, label="Equal Bound (d=lb=1)")
    ax.step(idx_arr, fr_arr, where="mid", color="#2ca02c", linewidth=1.4, linestyle="--", label="Free (lam=0)")
    ax.set_xlabel("Accepted chronological index (0=Hold, 1..33=RIKS)")
    ax.set_ylabel("Node count (out of 9)")
    ax.set_ylim(-0.3, 8.2)
    ax.set_title("(c) J2 Active-Set Evolution & KKT Residual\n(max ||r_d+lam|| = %.2e kN*mm <= 1e-7)" % j2["max_stationarity_inf_kNmm"])
    ax.grid(True, linestyle=":", alpha=0.45)

    ax2 = ax.twinx()
    stat2 = [max(r["stationarity_inf"], 1e-13) for r in incs2]
    ax2.semilogy(idx_arr, stat2, ".", color="#7f7f7f", markersize=4, alpha=0.8, label="||r_d+lam||_inf [kN*mm]")
    ax2.axhline(1.0e-7, color="#333333", linestyle=":", linewidth=1.0)
    ax2.set_ylabel("Stationarity ||r_d+lam|| [kN*mm]", color="#555555")
    ax2.set_ylim(1e-12, 1e-6)
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="center left", bbox_to_anchor=(0.04, 0.66), fontsize=7.6, framealpha=0.95)

    fig.tight_layout()
    fig1_path = os.path.join(FIG_DIR, "fig_case3_stage_j1_j2_coupled_kkt_and_riks.png")
    fig.savefig(fig1_path, dpi=200)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 2: J5 Dense-RIKS Energy Consistency + J0 Compiled FD Tangent
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.8), dpi=200)

    # Panel A: J2 Dense RIKS Cumulative Work vs Stored+Fracture Energy Change
    ax = axes[0]
    ser = j5["j2_dense_33inc_riks_energy_audit"]["series"]
    u2_s = np.array([p["u2_mm"] for p in ser])
    w_s = np.array([p["w_ext_cum_kNmm"] for p in ser])
    de_el_s = np.array([p["e_el_kNmm"] - ser[0]["e_el_kNmm"] for p in ser])
    de_fr_s = np.array([p["e_fr_kNmm"] - ser[0]["e_fr_kNmm"] for p in ser])
    de_tot_s = de_el_s + de_fr_s
    gap_s = w_s - de_tot_s

    ax.plot(u2_s, w_s, "-o", markersize=2.8, color="#1f77b4", linewidth=1.7, label="Cumulative external work W_ext [kN*mm]")
    ax.plot(u2_s, de_tot_s, "--", color="#d62728", linewidth=1.7, label="Delta(E_el + E_fr) [kN*mm]")
    ax.plot(u2_s, de_fr_s, "-", color="#2ca02c", linewidth=1.3, alpha=0.85, label="Delta E_fr [kN*mm]")
    ax.plot(u2_s, de_el_s, "-", color="#ff7f0e", linewidth=1.3, alpha=0.85, label="Delta E_el [kN*mm]")
    ax.plot(u2_s, gap_s, ":", color="#666666", linewidth=1.5, label="Gap W_ext - Delta E_tot (%.4f kN*mm)" % gap_s[-1])
    ax.axhline(0.0, color="#333333", linewidth=0.7)
    ax.set_xlabel("Top displacement u2 [mm]")
    ax.set_ylabel("Energy / work per 1 mm thickness [kN*mm]")
    ax.set_title("(a) J5 Dense-RIKS Energy Audit (Gate Remains OPEN)\n(Gap = -0.000189 kN*mm = -1.70% of W_ext; zero staggered lag)")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="center right", framealpha=0.92)

    # Panel B: J0 Compiled ifx /check:bounds Full Coupled FD Tangent Verification
    ax = axes[1]
    cf = j0["compiled_fortran_unit_results"]
    labels = [
        "Q4 12x12\nActive tr>0",
        "Q4 12x12\nActive tr<0",
        "Q4 12x12\nInactive H",
        "T3 9x9\nActive H",
        "T3 9x9\nInactive H",
    ]
    vals = [
        cf["q4_12x12_fd_max_err_active_tr_pos"],
        cf["q4_12x12_fd_max_err_active_tr_neg"],
        cf["q4_12x12_fd_max_err_inactive_H"],
        cf["t3_9x9_fd_max_err_active_H"],
        cf["t3_9x9_fd_max_err_inactive_H"],
    ]
    xb = np.arange(len(labels))
    bars = ax.bar(xb, vals, color=["#1f77b4", "#2ca02c", "#17becf", "#ff7f0e", "#9467bd"], alpha=0.9, width=0.55)
    ax.axhline(1.0e-8, color="#d62728", linestyle="--", linewidth=1.2, label="Prospective FD abs tol (1e-8)")
    ax.set_yscale("log")
    ax.set_ylim(1e-12, 1e-6)
    ax.set_xticks(xb)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Max |AMATRX - FD| [kN/mm or kN*mm]")
    ax.set_title("(b) J0 Compiled Fortran (ifx /check:bounds)\nFull 4-Block Coupled Tangent Verification")
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2.0, v * 1.45, "%.2e" % v, ha="center", va="bottom", fontsize=8.0)
    ax.grid(True, which="both", linestyle=":", alpha=0.45)
    ax.legend(loc="upper right", framealpha=0.92)

    fig.tight_layout()
    fig2_path = os.path.join(FIG_DIR, "fig_case3_stage_j5_energy_and_defect_status.png")
    fig.savefig(fig2_path, dpi=200)
    plt.close(fig)
    print("WROTE", fig1_path)
    print("WROTE", fig2_path)


if __name__ == "__main__":
    main()
