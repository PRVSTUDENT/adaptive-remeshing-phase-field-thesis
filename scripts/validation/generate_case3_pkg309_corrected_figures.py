# -*- coding: utf-8 -*-
"""
scripts/validation/generate_case3_pkg309_corrected_figures.py
==============================================================
Generate three corrected Package 309 R2 publication figures (PNG 300 DPI + PDF)
reconciling EVERY visual/terminology issue flagged in Muse review
HND-METHODC-CASE3-PKG308-OFFLINE-20261208-001 (0 Abaqus runs, 0 HPC SSH/PBS).
"""

from __future__ import division, print_function

import csv
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG309_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_pkg309_corrected_science_audits.json")
PKG308_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_offline_science_audits_energy_c22_lit.json")
K2_CHRON_CSV = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_k_package304",
    "k2_c0_auth_u3", "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv",
)
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures")

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9.2,
    "axes.titlesize": 10.0,
    "axes.labelsize": 9.2,
    "legend.fontsize": 7.8,
    "xtick.labelsize": 8.3,
    "ytick.labelsize": 8.3,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
})


def make_fig_energy_r2(p309, p308):
    ea9 = p309["investigation_A_energy_consistency"]
    ea8 = p308["investigation_A_energy_consistency"]
    inc = ea8["j2_coupled_constrained_riks_33inc"]["incremental_series"]

    inc1 = ea9["j2_inc1_sharp_jump"]
    tail = ea9["j2_dense_tail_incs_2_to_33"]
    jfull = ea9["j2_full_step2_incs_1_to_33"]
    c49 = ea9["staggered_full_geometry_22850el"]["c49_auth_step2"]
    c50 = ea9["staggered_full_geometry_22850el"]["c50_b_step2"]

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.7))

    # Panel (a): 9-node, 6-elem Verification Patch Coupled Arc-Length Trajectory
    ax = axes[0]
    u2 = [0.005] + [r["u2_mm"] for r in inc]
    w_ext = [0.0] + [r["cum_w_ext"] * 1000.0 for r in inc]
    de_tot = [0.0] + [r["cum_de_tot"] * 1000.0 for r in inc]
    de_fr = [0.0] + [sum(inc[j]["de_fr"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]
    de_el = [0.0] + [sum(inc[j]["de_el"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]

    ax.plot(u2, w_ext, "-o", ms=2.8, lw=1.7, color="#1f4e79", label=r"External work $W_{\mathrm{ext}}$")
    ax.plot(u2, de_tot, "--s", ms=2.6, lw=1.5, color="#c0392b", label=r"Internal $\Delta E_{\mathrm{el}} + \Delta E_{\mathrm{fr}}$")
    ax.plot(u2, de_fr, "-.", lw=1.4, color="#27ae60", label=r"Fracture $\Delta E_{\mathrm{fr}}$")
    ax.plot(u2, de_el, ":", lw=1.5, color="#7f8c8d", label=r"Elastic $\Delta E_{\mathrm{el}}$")
    ax.axhline(0.0, color="k", lw=0.7)
    ax.annotate(
        "Inc. 1 jump: +0.399 mJ\n(+4.28% of Inc. 1 $W_{\\mathrm{ext}}$)",
        xy=(u2[1], w_ext[1]), xytext=(0.025, 6.2),
        arrowprops=dict(arrowstyle="->", color="#1f4e79", lw=0.9),
        fontsize=7.6, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#1f4e79", alpha=0.92),
    )
    ax.annotate(
        "Net cancellation: -0.189 mJ\n(Tail 2–33: -0.589 mJ = -33.2% $W_{\\mathrm{ext}}$;\nAbs sum: 0.988 mJ)",
        xy=(u2[-1], de_tot[-1]), xytext=(0.027, 13.0),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.9),
        fontsize=7.3, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c0392b", alpha=0.92),
    )
    ax.set_xlabel(r"Prescribed displacement $u_y$ [mm]")
    ax.set_ylabel(r"Cumulative energy [mJ = $10^{-3}\ \mathrm{kN{\cdot}mm}$]")
    ax.set_ylim(-4.6, 17.6)
    ax.set_title("(a) 9-Node, 6-Elem Verification Patch\n(Coupled Arc-Length Trajectory)")
    ax.legend(loc="lower right", frameon=True)

    # Panel (b): 34-Snapshot Field-Isolated Decomposition (Patch Tail Incs 2-33)
    ax = axes[1]
    tcomp = tail["isolated_components_mJ"]
    items = [
        ("Measured tail gap\n($W_{\\mathrm{ext}}-\\Delta E_{\\mathrm{tot}}$)", tail["signed_cumulative_gap_mJ"], "#c0392b"),
        ("M1: Centroid $\\bar{d}_e$\nvs. 4-GP $d_g$", tcomp["m1_centroid_vs_gp_psi0"], "#2980b9"),
        ("M2: Tensile split\n($\\psi_+ - \\psi_0$)", tcomp["m2_tensile_split_vs_psi0"], "#7f8c8d"),
        ("M3a: History freeze\n($H_{\\mathrm{end}} - \\psi_{+,\\mathrm{end}}$)", tcomp["m3a_history_freeze_h_minus_psi_plus_end"], "#8e44ad"),
        ("M3b: Backw.-Euler\n($H_{\\mathrm{end}} - \\psi_{+,\\mathrm{mid}}$)", tcomp["m3b_backward_euler_h_endpoint_lag"], "#16a085"),
        ("M4: Multiplier work\n($\\bar{\\lambda}\\cdot\\Delta d$)", tcomp["m4_lam_trap_work"], "#34495e"),
        ("M5: Finite-inc.\nquad. remainder", tcomp["m5_finite_inc_quad_remainder"], "#27ae60"),
    ]
    y_pos = np.arange(len(items))
    vals = [x[1] for x in items]
    cols = [x[2] for x in items]
    bars = ax.barh(y_pos, vals, color=cols, height=0.58)
    ax.axvline(0.0, color="k", lw=0.9)
    for bar, val in zip(bars, vals):
        x_txt = val + 0.015 if val >= 0 else val - 0.015
        ha = "left" if val >= 0 else "right"
        ax.text(x_txt, bar.get_y() + bar.get_height() / 2.0, "%+.3f mJ" % val, va="center", ha=ha, fontsize=7.6)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([x[0] for x in items])
    ax.invert_yaxis()
    ax.set_xlim(-0.82, 0.42)
    ax.set_xlabel("Dense tail energy residual (Incs 2–33) [mJ]")
    ax.set_title("(b) 9-Node Patch Tail Isolation (34 .dat Snapshots)\n(Sum M1..M5 = -0.589 mJ Exact Match)")

    # Panel (c): Measured Work-Energy Residuals Across Formulations & Scales
    ax = axes[2]
    cats = [
        "Full specimen 22,850 el.\nStaggered (Donor)\n(+51.82 mJ | 263.6% $W_{\\mathrm{ext}}$)",
        "Full specimen 22,850 el.\nStaggered (Transfer)\n(+27.39 mJ | 197.5% $W_{\\mathrm{ext}}$)",
        "6-elem patch Coupled\nTail Incs 2–33\n(-0.589 mJ | -33.2% $W_{\\mathrm{ext}}$)",
        "6-elem patch Coupled\nInc. 1 jump\n(+0.399 mJ | +4.3% $W_{\\mathrm{ext}}$)",
        "6-elem patch Coupled\nNet Incs 1–33\n(-0.189 mJ net | 0.988 abs)",
    ]
    pct_rmech = [
        c49["signed_gap_pct_r_mech"],
        c50["signed_gap_pct_r_mech"],
        tail["signed_gap_pct_r_mech"],
        inc1["signed_gap_pct_r_mech"],
        jfull["signed_gap_pct_r_mech"],
    ]
    bar_cols = ["#c0392b", "#e67e22", "#2980b9", "#1f618d", "#16a085"]
    y2 = np.arange(len(cats))
    b2 = ax.barh(y2, pct_rmech, color=bar_cols, height=0.56)
    ax.axvline(0.0, color="k", lw=0.9)
    for bar, val in zip(b2, pct_rmech):
        x_txt = val + 2.0 if val >= 0 else val - 2.0
        ha = "left" if val >= 0 else "right"
        ax.text(x_txt, bar.get_y() + bar.get_height() / 2.0, "%+.1f%%" % val, va="center", ha=ha, fontsize=7.9, fontweight="bold")
    ax.set_yticks(y2)
    ax.set_yticklabels(cats, fontsize=7.6)
    ax.invert_yaxis()
    ax.set_xlim(-34, 68)
    ax.set_xlabel(r"Signed $(W_{\mathrm{ext}} - \Delta E_{\mathrm{tot}}) / R_{\mathrm{mech}}$ [%]")
    ax.set_title("(c) Measured Work-Energy Residuals Across Formulations\n(C49/C50 Staggered Lag Not Separately Isolated)")

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_pkg309_energy_variational_decomposition_r2." + ext), bbox_inches="tight")
    plt.close(fig)


def make_fig_c22_r2(p309, p308):
    eb8 = p308["investigation_B_c22_rupture_and_post_severance"]
    eb9 = p309["investigation_B_c22_rupture_and_post_severance"]
    w10 = eb8["hpc_1425070_w10"]
    w15 = eb8["hpc_1425369_w15"]
    loc = eb8["local_windows_full_run_c0_c56"]

    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.7))

    # Panel (a): Reaction force vs cycle with explicit FAILED GATE + Apparent Severance labels
    ax = axes[0]
    c_w10 = [r["cycle"] for r in w10["series_compact"]]
    f_w10 = [r["rf2_kN"] for r in w10["series_compact"]]
    c_w15 = [r["cycle"] for r in w15["series_compact"]]
    f_w15 = [r["rf2_kN"] for r in w15["series_compact"]]
    c_loc = [r["cycle"] for r in loc["series_compact"]]
    f_loc = [r["rf2_kN"] for r in loc["series_compact"]]

    ax.plot(c_w10, f_w10, "-o", ms=2.4, lw=1.6, color="#c0392b", label="HPC baseline (1425070, 61 cyc.)")
    ax.plot(c_w15, f_w15, "--s", ms=2.2, lw=1.4, color="#2980b9", label="HPC sensitivity (1425369, 61 cyc.)")
    ax.plot(c_loc, f_loc, "-.^", ms=2.2, lw=1.4, color="#27ae60", label="Local full run (57 cyc.)")
    ax.axhline(w10["severance_5pct_threshold_kN"], color="#555555", ls=":", lw=1.2, label=r"5% peak stopping line (0.217 kN)")
    ax.axvspan(22, 60, color="#c0392b", alpha=0.07, label="Post-severance tail in 1425070 (C23–C60)")
    ax.axvline(22, color="#c0392b", ls="--", lw=1.0)
    ax.axvline(29, color="#2980b9", ls="--", lw=1.0)
    ax.axvline(53, color="#27ae60", ls="--", lw=1.0)
    ax.annotate(
        "C22 apparent severance\n(FAILED 5% hold gate: -92.0%)",
        xy=(22, 0.036), xytext=(2.0, 0.52),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.9),
        fontsize=7.3, fontweight="bold", color="#c0392b",
        bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#c0392b", alpha=0.94),
    )
    ax.text(29.8, 1.78, "C29 cand.\nstop", color="#2980b9", fontsize=7.6, fontweight="bold")
    ax.text(53.7, 1.95, "C53 cand.\nstop", color="#27ae60", fontsize=7.6, fontweight="bold")
    ax.set_xlabel("Adaptive cycle index [-]")
    ax.set_ylabel(r"Terminal reaction force $F_y$ [kN]")
    ax.set_title("(a) Force Collapse & Apparent Severance\n(C22 Preserved as FAILED Continuity Gate)")
    ax.legend(loc="upper right", fontsize=7.2, frameon=True)

    # Panel (b): Threshold-dependent crack tip & near-severance instability hypothesis
    ax = axes[1]
    tx_w10 = [r["tip_x_mm"] for r in w10["series_compact"]]
    tx_w15 = [r["tip_x_mm"] for r in w15["series_compact"]]
    tx_loc = [r["tip_x_mm"] for r in loc["series_compact"]]
    ax.plot(c_w10, tx_w10, "-o", ms=2.4, lw=1.6, color="#c0392b", label="HPC baseline (1425070)")
    ax.plot(c_w15, tx_w15, "--s", ms=2.2, lw=1.4, color="#2980b9", label="HPC sensitivity (1425369)")
    ax.plot(c_loc, tx_loc, "-.^", ms=2.2, lw=1.4, color="#27ae60", label="Local full run")
    ax.axhline(65.0, color="k", ls=":", lw=1.0, label="Right boundary ($x = 65.0$ mm)")
    ax.axhspan(26.5, 46.5, color="#bdc3c7", alpha=0.25, label="Central hole ($x \\in [26.5, 46.5]$ mm)")
    ax.annotate(
        "C21→C22: reported same mesh (26,611 el.)\nThreshold-dep. lig. 0.64 mm (2.23 $\\ell_0$)\n(Raw .inp/.odb PRESENT_REMOTE_ONLY;\nnear-sev. instability vs. reinit. pending)",
        xy=(22, 65.0), xytext=(30.0, 32.0),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.9),
        fontsize=7.0, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c0392b", alpha=0.94),
    )
    ax.annotate(
        "C52→C53 (local)\nThreshold-dep. lig. 0.86 mm (3.02 $\\ell_0$)\nHold drop: -88.45%",
        xy=(53, 65.0), xytext=(26.0, 11.5),
        arrowprops=dict(arrowstyle="->", color="#27ae60", lw=0.9),
        fontsize=7.2, bbox=dict(boxstyle="round,pad=0.24", fc="white", ec="#27ae60", alpha=0.94),
    )
    ax.set_xlabel("Adaptive cycle index [-]")
    ax.set_ylabel(r"Threshold-dependent tip $x$ ($d \geq 0.5$) [mm]")
    ax.set_ylim(7, 71)
    ax.set_title("(b) Threshold-Dependent Tip Trajectory ($d \\geq 0.5$)\n(Diagnostic Only; Raw C21/C22 Unrecovered)")
    ax.legend(loc="upper left", fontsize=6.9, frameon=True)

    # Panel (c): Potential Avoided Continuation Cost (Retrospective)
    ax = axes[2]
    rc = eb9["retrospective_potential_avoided_costs_NOT_realized_savings"]
    runs = ["HPC 1425070\n(w10 base)", "HPC 1425369\n(w15 sens.)", "Local full run\n(Windows)"]
    avoided_cyc = [
        rc["hpc_1425070_w10"]["additional_cycles_after_apparent_severance"],
        rc["hpc_1425369_w15"]["additional_cycles_after_apparent_severance"],
        rc["local_windows_full_run"]["additional_cycles_after_apparent_severance"],
    ]
    avoided_iters = [
        rc["hpc_1425070_w10"]["equilibrium_iterations"],
        rc["hpc_1425369_w15"]["equilibrium_iterations"],
        rc["local_windows_full_run"]["equilibrium_iterations"],
    ]
    x = np.arange(len(runs))
    ax2 = ax.twinx()
    b1 = ax.bar(x - 0.18, avoided_cyc, 0.34, color="#c0392b", alpha=0.85, label="Potential avoided cycles [-]")
    b2 = ax2.bar(x + 0.18, avoided_iters, 0.34, color="#34495e", alpha=0.82, label="Potential avoided iterations [-]")
    for bar, val in zip(b1, avoided_cyc):
        ax.text(bar.get_x() + bar.get_width() / 2.0, val + 0.9, "%d cyc" % val, ha="center", va="bottom", fontsize=7.8, color="#c0392b", fontweight="bold")
    for bar, val in zip(b2, avoided_iters):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 42, "%d it" % val, ha="center", va="bottom", fontsize=7.8, color="#34495e", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(runs)
    ax.set_ylim(0, 48)
    ax2.set_ylim(0, 2500)
    ax.set_ylabel("Potential avoided cycles [-]", color="#c0392b")
    ax2.set_ylabel("Potential avoided iterations [-]", color="#34495e")
    ax2.grid(False)
    ax.set_title("(c) Potential Avoided Continuation Cost\n(Retrospective Counterfactual Estimate)")
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=7.3, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_pkg309_c22_potential_avoided_cost_r2." + ext), bbox_inches="tight")
    plt.close(fig)


def make_fig_literature_r2(p309, p308):
    ec9 = p309["investigation_C_literature_stiffness_scaling"]
    aud = ec9["reproducible_linear_fem_audit_C_LITERATURE_04"]
    ob = aud["approximate_stiffness_scaled_mortar_estimates"]
    sr = aud["stiffness_sqrt_ratios"]
    sc8 = p308["investigation_C_literature_peak_force_discrepancy"]["exact_lefm_at2_scaling_ratios"]

    k2_rows = list(csv.DictReader(open(K2_CHRON_CSV, "r", encoding="utf-8")))
    u_k2 = np.array([float(r["u2_mm"]) for r in k2_rows], dtype=np.float64)
    f_k2 = np.array([float(r["rf2_kN"]) for r in k2_rows], dtype=np.float64)

    a_ps = sr["plane_strain_alpha"]
    a_pst = sr["plane_stress_alpha"]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 4.7))

    # Panel (a): Authentic Case 3 FEM curve vs Approximate Stiffness-Based Sqrt Scaling Estimate
    ax = axes[0]
    ax.plot(u_k2, f_k2, "-", lw=2.0, color="#1f4e79", label=r"Case 3 Abaqus ($E=210\ \mathrm{GPa},\ \nu=0.30$)")
    u_lin = np.linspace(0.0, 0.055, 40)
    ax.plot(
        u_lin, aud["fem_c3_pstrain"]["K0_kN_per_mm"] * u_lin, ":", lw=1.4, color="#e67e22",
        label=r"Exact 2D linear FEM $K_0=81.196\ \mathrm{kN/mm}$ ($\Delta=-1.0\times 10^{-5}\%$)",
    )
    ax.plot(u_k2 * a_ps, f_k2 / a_ps, "--", lw=1.7, color="#27ae60",
            label=r"Stiffness-based $\sqrt{K_0}$ scaling estimate (plane strain; not solved FEM)")
    ax.plot(u_k2 * a_pst, f_k2 / a_pst, "-.", lw=1.4, color="#8e44ad",
            label=r"Stiffness-based $\sqrt{K_0}$ scaling estimate (plane stress; not solved FEM)")
    ax.axhspan(0.68, 0.70, xmin=0.72, xmax=0.98, color="#e74c3c", alpha=0.24,
               label=r"Pandey & Kumar (2025) Fig. 17(a) plotted peak (~0.68–0.70 kN)")
    ax.scatter([ob["abaqus_f1859_ref_c3_12110el_peak_u2_mm"]], [ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"]],
               color="#c0392b", s=42, zorder=5, label=r"Ref. Case 3 peak: 4.333 kN @ 0.0563 mm")
    ax.scatter([ob["back_projected_ambati_pstrain_upeak_mm"], ob["back_projected_ambati_pstress_upeak_mm"]],
               [ob["back_projected_ambati_pstrain_Fpeak_per_1mm_kN"], ob["back_projected_ambati_pstress_Fpeak_per_1mm_kN"]],
               color="#27ae60", marker="D", s=38, zorder=5)
    ax.annotate(
        "Stiffness-scaled estimate:\n0.709–0.723 kN/mm @ 0.337–0.344 mm\n($\\nu$ differs: 0.30 vs 0.221;\nAmbati Sec. 4.6 primary PDF uninspected)",
        xy=(0.340, 0.716), xytext=(0.095, 1.68),
        arrowprops=dict(arrowstyle="->", color="#27ae60", lw=0.9),
        fontsize=7.3, bbox=dict(boxstyle="round,pad=0.28", fc="white", ec="#27ae60", alpha=0.94),
    )
    ax.set_xlabel(r"Applied vertical displacement $u_y$ [mm]")
    ax.set_ylabel(r"Reaction force per unit thickness $F_y / t$ [kN/mm]")
    ax.set_xlim(0.0, 0.40)
    ax.set_ylim(0.0, 5.1)
    ax.set_title(r"(a) Stiffness-Based $\sqrt{K_0}$ Scaling Estimate ($\nu$, Splits Differ)")
    ax.legend(loc="upper right", fontsize=7.0, frameon=True)

    # Panel (b): Zero-based Peak-Force Scaling Factor Comparison (zero axis truncation!)
    ax = axes[1]
    methods = [
        r"Raw $\sqrt{E_{\mathrm{C3}}/E_{\mathrm{Amb}}}$",
        r"FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane stress)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane stress)",
    ]
    vals = [
        sc8["sqrt_E_ratio_raw"],
        a_ps,
        sc8["sqrt_Ep_ratio_plane_strain"],
        a_pst,
        sc8["sqrt_Ep_ratio_plane_stress"],
    ]
    y_pos = np.arange(len(methods))
    pk_low = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.70
    pk_high = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.68
    ax.axvspan(pk_low, pk_high, color="#e74c3c", alpha=0.20,
               label=r"$F_{\max,\mathrm{C3}} / [0.68,0.70]\ \mathrm{kN}$ (Fig. 17a) = $[%.2f, %.2f]\times$" % (pk_low, pk_high))
    ax.axvspan(4.333 / 0.73, 4.333 / 0.70, color="#2c3e50", alpha=0.14,
               label=r"Metadata ratio $4.333 / [0.70, 0.73] = [5.94, 6.19]\times$")
    bars = ax.barh(y_pos, vals, color=["#7f8c8d", "#27ae60", "#2ecc71", "#2980b9", "#5dade2"], height=0.56)
    for bar, val in zip(bars, vals):
        ax.text(val + 0.08, bar.get_y() + bar.get_height() / 2.0, "%.3fx" % val, va="center", ha="left", fontsize=8.0, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(methods)
    ax.set_xlim(0.0, 7.35)
    ax.set_ylim(-1.25, 4.75)
    ax.set_xlabel(r"Scaling factor estimate $\alpha$ [-]")
    ax.set_title("(b) Zero-Based Scaling-Factor Estimate Comparison")
    ax.legend(loc="lower right", fontsize=7.1, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_pkg309_literature_stiffness_scaling_r2." + ext), bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    p309 = json.load(open(PKG309_JSON, "r", encoding="utf-8"))
    p308 = json.load(open(PKG308_JSON, "r", encoding="utf-8"))
    make_fig_energy_r2(p309, p308)
    make_fig_c22_r2(p309, p308)
    make_fig_literature_r2(p309, p308)
    for base in (
        "fig_case3_pkg309_energy_variational_decomposition_r2",
        "fig_case3_pkg309_c22_potential_avoided_cost_r2",
        "fig_case3_pkg309_literature_stiffness_scaling_r2",
    ):
        for ext in ("png", "pdf"):
            p = os.path.join(FIG_DIR, base + "." + ext)
            assert os.path.isfile(p) and os.path.getsize(p) > 5000, "Failed figure: %s" % p
            print("GENERATED:", base + "." + ext, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main()
