# -*- coding: utf-8 -*-
"""
scripts/validation/generate_case3_offline_publication_figures.py
================================================================
Generate three publication-quality PNG (300 DPI) + vector PDF figures directly
from results/validation/case3_offline_science_audits_energy_c22_lit.json and
authentic committed CSVs (0 Abaqus runs, 0 HPC submissions).
Follows TU Bergakademie Freiberg university thesis figure standards:
  - Explicit physical variables and SI/consistent units;
  - Clean serif typography, readable labels, zero clipping;
  - Zero internal controller/stage/version jargon.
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
AUDIT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_offline_science_audits_energy_c22_lit.json")
K2_CHRON_CSV = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k2_c0_auth_u3", "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures")

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "legend.fontsize": 8.2,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
})


def make_fig_energy(data):
    ea = data["investigation_A_energy_consistency"]
    j2 = ea["j2_coupled_constrained_riks_33inc"]
    inc = j2["incremental_series"]
    c49 = ea["staggered_full_geometry_c49_auth_and_c50_b"]["c49_auth"]
    c50 = ea["staggered_full_geometry_c49_auth_and_c50_b"]["c50_b"]

    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.4))

    # Panel (a): Coupled constrained RIKS energy trajectory
    ax = axes[0]
    u2 = [0.005] + [r["u2_mm"] for r in inc]
    w_ext = [0.0] + [r["cum_w_ext"] * 1000.0 for r in inc]  # mJ
    de_tot = [0.0] + [r["cum_de_tot"] * 1000.0 for r in inc]
    de_fr = [0.0] + [sum(inc[j]["de_fr"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]
    de_el = [0.0] + [sum(inc[j]["de_el"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]

    ax.plot(u2, w_ext, "-o", ms=3.0, lw=1.8, color="#1f4e79", label=r"External work $W_{\mathrm{ext}}$")
    ax.plot(u2, de_tot, "--s", ms=2.8, lw=1.6, color="#c0392b", label=r"Internal $\Delta E_{\mathrm{el}} + \Delta E_{\mathrm{fr}}$")
    ax.plot(u2, de_fr, "-.", lw=1.4, color="#27ae60", label=r"Fracture $\Delta E_{\mathrm{fr}}$")
    ax.plot(u2, de_el, ":", lw=1.5, color="#7f8c8d", label=r"Elastic $\Delta E_{\mathrm{el}}$")
    ax.axhline(0.0, color="k", lw=0.7)
    ax.annotate(
        "Inc. 1 jump:\n+0.399 mJ",
        xy=(u2[1], w_ext[1]), xytext=(0.030, 6.2),
        arrowprops=dict(arrowstyle="->", color="#1f4e79", lw=0.9),
        fontsize=8.0, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#1f4e79", alpha=0.9),
    )
    ax.annotate(
        "Net gap: -0.189 mJ\n(-1.70% of $W_{\\mathrm{ext}}$)",
        xy=(u2[-1], de_tot[-1]), xytext=(0.042, 12.8),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.9),
        fontsize=8.0, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c0392b", alpha=0.9),
    )
    ax.set_xlabel(r"Prescribed displacement $u_y$ [mm]")
    ax.set_ylabel(r"Cumulative energy change [mJ = $10^{-3}\ \mathrm{kN{\cdot}mm}$]")
    ax.set_title("(a) Coupled Constrained Arc-Length Softening")
    ax.legend(loc="lower right", frameon=True)

    # Panel (b): Full-geometry staggered advancing fracture balance (22,850 elems)
    ax = axes[1]
    cats = ["$W_{\\mathrm{ext}}$", "$R_{\\mathrm{mech}}$\n($W_{\\mathrm{ext}}-\\Delta E_{\\mathrm{el}}$)", "$\\Delta E_{\\mathrm{fr}}$", "Gap\n($W_{\\mathrm{ext}}-\\Delta E_{\\mathrm{tot}}$)"]
    x = np.arange(len(cats))
    w_bar = 0.36
    v_c49 = [c49["w_ext_kNmm"] * 1000.0, c49["r_mech_kNmm"] * 1000.0, c49["de_fr_kNmm"] * 1000.0, c49["gap_w_minus_detot_kNmm"] * 1000.0]
    v_c50 = [c50["w_ext_kNmm"] * 1000.0, c50["r_mech_kNmm"] * 1000.0, c50["de_fr_kNmm"] * 1000.0, c50["gap_w_minus_detot_kNmm"] * 1000.0]
    b1 = ax.bar(x - w_bar / 2, v_c49, w_bar, color="#2c7bb6", label="Post-hole advance (Donor mesh)")
    b2 = ax.bar(x + w_bar / 2, v_c50, w_bar, color="#fdae61", edgecolor="#8c510a", lw=0.7, label="Post-hole advance (Transferred mesh)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2.0, h + 1.8, "%.1f" % h, ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(x)
    ax.set_xticklabels(cats)
    ax.set_ylim(0, max(v_c49) * 1.28)
    ax.set_ylabel(r"Step energy budget [mJ = $10^{-3}\ \mathrm{kN{\cdot}mm}$]")
    ax.set_title("(b) Staggered Full-Specimen Energy Deficit")
    ax.legend(loc="upper right", frameon=True)

    # Panel (c): Normalized variational residual relative to mechanical release R_mech
    ax = axes[2]
    labels = [
        "Staggered\n(Donor mesh)",
        "Staggered\n(Transferred)",
        "Coupled\n(Dense tail\nIncs 2–33)",
        "Coupled\n(Full step\nIncs 1–33)",
    ]
    pct_rmech = [
        c49["gap_pct_of_r_mech"],
        c50["gap_pct_of_r_mech"],
        j2["incs_2_to_33_dense_softening_tail"]["gap_pct_of_tail_r_mech"],
        100.0 * j2["total_gap_w_minus_detot_kNmm"] / j2["total_r_mech_kNmm"],
    ]
    colors = ["#c0392b", "#e67e22", "#2980b9", "#16a085"]
    y_pos = np.arange(len(labels))
    bars = ax.barh(y_pos, pct_rmech, color=colors, height=0.55)
    ax.axvline(0.0, color="k", lw=0.9)
    for bar, val in zip(bars, pct_rmech):
        x_txt = val + 2.0 if val >= 0 else val - 2.0
        ha = "left" if val >= 0 else "right"
        ax.text(x_txt, bar.get_y() + bar.get_height() / 2.0, "%+.1f%%" % val, va="center", ha=ha, fontsize=8.3, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlim(-35, 68)
    ax.set_xlabel(r"$(W_{\mathrm{ext}} - \Delta E_{\mathrm{tot}}) / R_{\mathrm{mech}}$ [%]")
    ax.set_title("(c) Staggered Lag vs. Centroid/GP Residual")

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_energy_variational_decomposition." + ext), bbox_inches="tight")
    plt.close(fig)


def make_fig_c22(data):
    eb = data["investigation_B_c22_rupture_and_post_severance"]
    w10 = eb["hpc_1425070_w10"]
    w15 = eb["hpc_1425369_w15"]
    loc = eb["local_windows_full_run_c0_c56"]

    fig, axes = plt.subplots(1, 3, figsize=(14.8, 4.4))

    # Panel (a): Reaction force vs cycle index with severance markers
    ax = axes[0]
    c_w10 = [r["cycle"] for r in w10["series_compact"]]
    f_w10 = [r["rf2_kN"] for r in w10["series_compact"]]
    c_w15 = [r["cycle"] for r in w15["series_compact"]]
    f_w15 = [r["rf2_kN"] for r in w15["series_compact"]]
    c_loc = [r["cycle"] for r in loc["series_compact"]]
    f_loc = [r["rf2_kN"] for r in loc["series_compact"]]

    ax.plot(c_w10, f_w10, "-o", ms=2.5, lw=1.6, color="#c0392b", label="HPC baseline (1425070, 61 cyc.)")
    ax.plot(c_w15, f_w15, "--s", ms=2.2, lw=1.4, color="#2980b9", label="HPC sensitivity (1425369, 61 cyc.)")
    ax.plot(c_loc, f_loc, "-.^", ms=2.2, lw=1.4, color="#27ae60", label="Local full run (57 cyc.)")
    ax.axhline(w10["severance_5pct_threshold_kN"], color="#555555", ls=":", lw=1.2, label=r"5% peak threshold (0.217 kN)")
    ax.axvspan(22, 60, color="#c0392b", alpha=0.08, label="Redundant cycles in 1425070 (C23–C60)")
    ax.axvline(22, color="#c0392b", ls="--", lw=1.0)
    ax.axvline(29, color="#2980b9", ls="--", lw=1.0)
    ax.axvline(53, color="#27ae60", ls="--", lw=1.0)
    ax.text(14.5, 0.42, "C22 sev.", color="#c0392b", fontsize=7.8, fontweight="bold")
    ax.text(29.8, 1.65, "C29\nsev.", color="#2980b9", fontsize=7.8, fontweight="bold")
    ax.text(53.8, 1.15, "C53\nsev.", color="#27ae60", fontsize=7.8, fontweight="bold")
    ax.set_xlabel("Adaptive cycle index [-]")
    ax.set_ylabel(r"Terminal reaction force $F_y$ [kN]")
    ax.set_title("(a) Force Collapse & Post-Severance Continuation")
    ax.legend(loc="upper right", fontsize=7.4, frameon=True)

    # Panel (b): Crack tip trajectory & near-severance ligament collapse
    ax = axes[1]
    tx_w10 = [r["tip_x_mm"] for r in w10["series_compact"]]
    tx_w15 = [r["tip_x_mm"] for r in w15["series_compact"]]
    tx_loc = [r["tip_x_mm"] for r in loc["series_compact"]]
    ax.plot(c_w10, tx_w10, "-o", ms=2.5, lw=1.6, color="#c0392b", label="HPC baseline (1425070)")
    ax.plot(c_w15, tx_w15, "--s", ms=2.2, lw=1.4, color="#2980b9", label="HPC sensitivity (1425369)")
    ax.plot(c_loc, tx_loc, "-.^", ms=2.2, lw=1.4, color="#27ae60", label="Local full run")
    ax.axhline(65.0, color="k", ls=":", lw=1.0, label="Right boundary ($x = 65.0$ mm)")
    ax.axhspan(26.5, 46.5, color="#bdc3c7", alpha=0.25, label="Central hole span ($x \\in [26.5, 46.5]$ mm)")
    ax.annotate(
        "C21→C22 (same mesh 26,611 el.)\nLigament 0.64 mm (2.23 $\\ell_0$)\nHold drop: −92.03%",
        xy=(22, 65.0), xytext=(28, 39.5),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.0),
        fontsize=7.5, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c0392b", alpha=0.94),
    )
    ax.annotate(
        "C52→C53\nLigament 0.86 mm (3.02 $\\ell_0$)\nHold drop: −88.45%",
        xy=(53, 65.0), xytext=(28, 12.0),
        arrowprops=dict(arrowstyle="->", color="#27ae60", lw=1.0),
        fontsize=7.5, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#27ae60", alpha=0.94),
    )
    ax.set_xlabel("Adaptive cycle index [-]")
    ax.set_ylabel(r"Crack-tip $x$-coordinate [mm]")
    ax.set_ylim(8, 70)
    ax.set_title("(b) Crack Propagation & Critical Ligament Instability")
    ax.legend(loc="upper left", fontsize=7.0, frameon=True)

    # Panel (c): Quantified post-severance waste eliminated by corrected stopping rule
    ax = axes[2]
    runs = ["HPC 1425070\n(w10 baseline)", "HPC 1425369\n(w15 sens.)", "Local full run\n(Windows)"]
    avoided_cyc = [w10["redundant_post_severance_cycles"], w15["redundant_post_severance_cycles"], loc["redundant_post_severance_cycles"]]
    avoided_iters = [w10["wasted_post_severance_msg_iters"], w15["wasted_post_severance_msg_iters"], loc["wasted_post_severance_iters"]]
    x = np.arange(len(runs))
    ax2 = ax.twinx()
    b1 = ax.bar(x - 0.18, avoided_cyc, 0.34, color="#c0392b", alpha=0.85, label="Redundant cycles avoided [-]")
    b2 = ax2.bar(x + 0.18, avoided_iters, 0.34, color="#34495e", alpha=0.82, label="Solver iterations avoided [-]")
    for bar, val in zip(b1, avoided_cyc):
        ax.text(bar.get_x() + bar.get_width() / 2.0, val + 0.8, "%d cyc" % val, ha="center", va="bottom", fontsize=7.8, color="#c0392b", fontweight="bold")
    for bar, val in zip(b2, avoided_iters):
        ax2.text(bar.get_x() + bar.get_width() / 2.0, val + 40, "%d it" % val, ha="center", va="bottom", fontsize=7.8, color="#34495e", fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(runs)
    ax.set_ylim(0, 46)
    ax2.set_ylim(0, 2450)
    ax.set_ylabel("Redundant post-severance cycles [-]", color="#c0392b")
    ax2.set_ylabel("Avoided equilibrium iterations [-]", color="#34495e")
    ax2.grid(False)
    ax.set_title("(c) Post-Severance Waste Eliminated by Stopping Gate")
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper right", fontsize=7.4, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_c22_rupture_and_post_severance_audit." + ext), bbox_inches="tight")
    plt.close(fig)


def make_fig_literature_scaling(data):
    ec = data["investigation_C_literature_peak_force_discrepancy"]
    fem = ec["exact_4671elem_linear_elastic_fem_verification"]
    sc = ec["exact_lefm_at2_scaling_ratios"]
    ob = ec["observed_vs_scaled_peaks"]

    # Read authentic K2 force-displacement curve
    k2_rows = list(csv.DictReader(open(K2_CHRON_CSV, "r", encoding="utf-8")))
    u_k2 = np.array([float(r["u2_mm"]) for r in k2_rows], dtype=np.float64)
    f_k2 = np.array([float(r["rf2_kN"]) for r in k2_rows], dtype=np.float64)

    # Exact sqrt(K0)-scaled Ambati equivalent curve (plane strain & plane stress)
    s_ps = sc["sqrt_K0_fem_ratio_plane_strain"]
    s_pst = sc["sqrt_K0_fem_ratio_plane_stress"]

    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.5))

    # Panel (a): Authentic Case 3 curve vs scaled Ambati (2015) mortar curve
    ax = axes[0]
    ax.plot(u_k2, f_k2, "-", lw=2.0, color="#1f4e79", label=r"Case 3 Abaqus ($E=210\ \mathrm{GPa},\ \nu=0.30$)")
    u_lin = np.linspace(0.0, 0.055, 50)
    ax.plot(u_lin, fem["python_fem_c3_pstrain_K0_kN_per_mm"] * u_lin, ":", lw=1.4, color="#e67e22", label=r"Exact 2D FEM $K_0 = 81.196\ \mathrm{kN/mm}$ ($\Delta = 0.000\%$)")
    ax.plot(u_k2 * s_ps, f_k2 / s_ps, "--", lw=1.8, color="#27ae60", label=r"$\sqrt{K_0}$-scaled to Ambati mortar (plane strain)")
    ax.plot(u_k2 * s_pst, f_k2 / s_pst, "-.", lw=1.5, color="#8e44ad", label=r"$\sqrt{K_0}$-scaled to Ambati mortar (plane stress)")
    ax.axhspan(0.70, 0.73, xmin=0.65, xmax=0.98, color="#27ae60", alpha=0.22, label=r"Ambati (2015) unit-thickness band (0.70–0.73 kN/mm)")
    ax.scatter([ob["abaqus_f1859_ref_c3_12110el_peak_u2_mm"]], [ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"]],
               color="#c0392b", s=45, zorder=5, label=r"Reference peak: 4.333 kN @ 0.0563 mm")
    ax.scatter([ob["back_projected_ambati_pstrain_upeak_mm"], ob["back_projected_ambati_pstress_upeak_mm"]],
               [ob["back_projected_ambati_pstrain_Fpeak_per_1mm_kN"], ob["back_projected_ambati_pstress_Fpeak_per_1mm_kN"]],
               color="#27ae60", marker="D", s=40, zorder=5)
    ax.annotate(
        "Back-projected mortar peak:\n0.710–0.723 kN/mm @ 0.337–0.344 mm\n(10.64–10.85 kN at $t=15$ mm)",
        xy=(0.340, 0.716), xytext=(0.11, 1.85),
        arrowprops=dict(arrowstyle="->", color="#27ae60", lw=1.0),
        fontsize=8.0, bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#27ae60", alpha=0.94),
    )
    ax.set_xlabel(r"Applied vertical displacement $u_y$ [mm]")
    ax.set_ylabel(r"Reaction force per unit thickness $F_y / t$ [kN/mm]")
    ax.set_xlim(0.0, 0.38)
    ax.set_ylim(0.0, 4.9)
    ax.set_title(r"(a) Exact $\sqrt{K_0}$ Homogeneity Scaling ($G_c, \ell_0$ Identical)")
    ax.legend(loc="upper right", fontsize=7.3, frameon=True)

    # Panel (b): Quantitative scaling-factor comparison
    ax = axes[1]
    methods = [
        r"Raw $\sqrt{E_{\mathrm{C3}}/E_{\mathrm{Amb}}}$",
        r"Exact FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"Exact FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane stress)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane stress)",
    ]
    vals = [
        sc["sqrt_E_ratio_raw"],
        sc["sqrt_K0_fem_ratio_plane_strain"],
        sc["sqrt_Ep_ratio_plane_strain"],
        sc["sqrt_K0_fem_ratio_plane_stress"],
        sc["sqrt_Ep_ratio_plane_stress"],
    ]
    y_pos = np.arange(len(methods))
    obs_low = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.73
    obs_high = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.70
    ax.axvspan(obs_low, obs_high, color="#c0392b", alpha=0.18, label=r"Observed peak ratio $4.333 / [0.70, 0.73] = [%.2f, %.2f]\times$" % (obs_low, obs_high))
    bars = ax.barh(y_pos, vals, color=["#7f8c8d", "#27ae60", "#2ecc71", "#2980b9", "#5dade2"], height=0.55)
    for bar, val in zip(bars, vals):
        ax.text(val + 0.04, bar.get_y() + bar.get_height() / 2.0, "%.3fx" % val, va="center", ha="left", fontsize=8.4, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(methods)
    ax.set_xlim(5.2, 6.55)
    ax.set_ylim(-1.15, 4.65)
    ax.set_xlabel(r"Peak-force scaling factor $F_{\max,\mathrm{Case3}} / F_{\max,\mathrm{Ambati}}$ [-]")
    ax.set_title("(b) Resolution of the ~6x Literature Peak-Force Ratio")
    ax.legend(loc="lower center", fontsize=7.6, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_literature_peak_force_scaling_audit." + ext), bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    data = json.load(open(AUDIT_JSON, "r", encoding="utf-8"))
    make_fig_energy(data)
    make_fig_c22(data)
    make_fig_literature_scaling(data)
    for base in (
        "fig_case3_energy_variational_decomposition",
        "fig_case3_c22_rupture_and_post_severance_audit",
        "fig_case3_literature_peak_force_scaling_audit",
    ):
        for ext in ("png", "pdf"):
            p = os.path.join(FIG_DIR, base + "." + ext)
            assert os.path.isfile(p) and os.path.getsize(p) > 5000, "Failed figure: %s" % p
            print("GENERATED:", base + "." + ext, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main()
