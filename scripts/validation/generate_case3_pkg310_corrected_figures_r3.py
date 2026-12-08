# -*- coding: utf-8 -*-
"""
scripts/validation/generate_case3_pkg310_corrected_figures_r3.py
================================================================
Generate the two focused R3 corrected figures addressing Muse P309-A-01..04
and P309-C-02..03 label/normalization qualifications (0 Abaqus runs, 0 HPC).
Preserves all Package 308 and 309 figures untouched.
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
    "axes.titlesize": 9.8,
    "axes.labelsize": 9.2,
    "legend.fontsize": 7.6,
    "xtick.labelsize": 8.2,
    "ytick.labelsize": 8.2,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
    "savefig.dpi": 300,
    "pdf.fonttype": 42,
})


def make_fig_energy_r3(p309, p308):
    ea9 = p309["investigation_A_energy_consistency"]
    ea8 = p308["investigation_A_energy_consistency"]
    inc = ea8["j2_coupled_constrained_riks_33inc"]["incremental_series"]

    inc1 = ea9["j2_inc1_sharp_jump"]
    tail = ea9["j2_dense_tail_incs_2_to_33"]
    jfull = ea9["j2_full_step2_incs_1_to_33"]
    c49 = ea9["staggered_full_geometry_22850el"]["c49_auth_step2"]
    c50 = ea9["staggered_full_geometry_22850el"]["c50_b_step2"]

    fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.8))

    # Panel (a): Patch trajectory + explicit Inc-1 large-step attribution sensitivity (P309-A-04)
    ax = axes[0]
    u2 = [0.005] + [r["u2_mm"] for r in inc]
    w_ext = [0.0] + [r["cum_w_ext"] * 1000.0 for r in inc]
    de_tot = [0.0] + [r["cum_de_tot"] * 1000.0 for r in inc]
    de_fr = [0.0] + [sum(inc[j]["de_fr"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]
    de_el = [0.0] + [sum(inc[j]["de_el"] for j in range(i + 1)) * 1000.0 for i in range(len(inc))]

    ax.plot(u2, w_ext, "-o", ms=2.8, lw=1.7, color="#1f4e79", label=r"External work $W_{\mathrm{ext}}$")
    ax.plot(u2, de_tot, "--s", ms=2.6, lw=1.5, color="#c0392b", label=r"Internal $\Delta E_{\mathrm{el}} + \Delta E_{\mathrm{fr}}$")
    ax.plot(u2, de_fr, "-.", lw=1.4, color="#27ae60", label=r"Fracture $\Delta E_{\mathrm{fr}}$ (reconst. $H$)")
    ax.plot(u2, de_el, ":", lw=1.5, color="#7f8c8d", label=r"Elastic $\Delta E_{\mathrm{el}}$")
    ax.axhline(0.0, color="k", lw=0.7)
    icomp = inc1["isolated_components_mJ"]
    ax.annotate(
        "Inc. 1 sharp jump: +0.399 mJ\n(M3a=%.2f, M3b=%.1f,\nM5=%.1f mJ — step-size sensitive)" % (
            icomp["m3a_history_freeze_h_minus_psi_plus_end"],
            icomp["m3b_backward_euler_h_endpoint_lag"],
            icomp["m5_finite_inc_quad_remainder"],
        ),
        xy=(u2[1], w_ext[1]), xytext=(0.023, 5.2),
        arrowprops=dict(arrowstyle="->", color="#1f4e79", lw=0.9),
        fontsize=7.0, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#1f4e79", alpha=0.94),
    )
    ax.annotate(
        "Net cancellation: -0.189 mJ\n(Tail 2–33: -0.589 mJ = -33.2% $W_{\\mathrm{ext}}$;\nAbs sum: 0.988 mJ)",
        xy=(u2[-1], de_tot[-1]), xytext=(0.027, 13.0),
        arrowprops=dict(arrowstyle="->", color="#c0392b", lw=0.9),
        fontsize=7.2, bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#c0392b", alpha=0.94),
    )
    ax.set_xlabel(r"Prescribed displacement $u_y$ [mm]")
    ax.set_ylabel(r"Cumulative energy [mJ = $10^{-3}\ \mathrm{kN{\cdot}mm}$]")
    ax.set_ylim(-4.6, 17.6)
    ax.set_title("(a) 9-Node, 6-Elem Verification Patch\n(Coupled Arc-Length Trajectory)")
    ax.legend(loc="lower right", frameon=True)

    # Panel (b): P309-A-01..03 corrected labels (psi_+,end - psi_+,mid & algebraic closing remainder)
    ax = axes[1]
    tcomp = tail["isolated_components_mJ"]
    items = [
        ("Measured tail gap\n($W_{\\mathrm{ext}}-\\Delta E_{\\mathrm{tot}}$)", tail["signed_cumulative_gap_mJ"], "#c0392b"),
        ("M1: Centroid $\\bar{d}_e$\nvs. 4-GP $d_g$", tcomp["m1_centroid_vs_gp_psi0"], "#2980b9"),
        ("M2: Tensile split\n($\\psi_+ - \\psi_0$)", tcomp["m2_tensile_split_vs_psi0"], "#7f8c8d"),
        ("M3a: History freeze\n($H_{\\mathrm{end}} - \\psi_{+,\\mathrm{end}}$, reconst.)", tcomp["m3a_history_freeze_h_minus_psi_plus_end"], "#8e44ad"),
        ("M3b: Endpoint-vs-mid\n($\\psi_{+,\\mathrm{end}} - \\psi_{+,\\mathrm{mid}}$)", tcomp["m3b_backward_euler_h_endpoint_lag"], "#16a085"),
        ("M4: Multiplier work\n($\\bar{\\lambda}\\cdot\\Delta d$)", tcomp["m4_lam_trap_work"], "#34495e"),
        ("M5: Algebraic closing\nremainder ($R_{\\mathrm{rem}}$)", tcomp["m5_finite_inc_quad_remainder"], "#27ae60"),
    ]
    y_pos = np.arange(len(items))
    vals = [x[1] for x in items]
    cols = [x[2] for x in items]
    bars = ax.barh(y_pos, vals, color=cols, height=0.58)
    ax.axvline(0.0, color="k", lw=0.9)
    for bar, val in zip(bars, vals):
        x_txt = val + 0.015 if val >= 0 else val - 0.015
        ha = "left" if val >= 0 else "right"
        ax.text(x_txt, bar.get_y() + bar.get_height() / 2.0, "%+.3f mJ" % val, va="center", ha=ha, fontsize=7.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([x[0] for x in items], fontsize=7.6)
    ax.invert_yaxis()
    ax.set_xlim(-0.82, 0.42)
    ax.set_xlabel("Dense tail energy residual (Incs 2–33) [mJ]")
    ax.set_title("(b) 9-Node Patch Midpoint Attribution (Incs 2–33)\n(Algebraic Closing Remainder; Reconst. History)")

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
        ax.text(x_txt, bar.get_y() + bar.get_height() / 2.0, "%+.1f%%" % val, va="center", ha=ha, fontsize=7.8, fontweight="bold")
    ax.set_yticks(y2)
    ax.set_yticklabels(cats, fontsize=7.5)
    ax.invert_yaxis()
    ax.set_xlim(-34, 68)
    ax.set_xlabel(r"Signed $(W_{\mathrm{ext}} - \Delta E_{\mathrm{tot}}) / R_{\mathrm{mech}}$ [%]")
    ax.set_title("(c) Measured Work-Energy Residuals Across Formulations\n(C49/C50 Staggered Lag Not Separately Isolated)")

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_pkg310_energy_variational_decomposition_r3." + ext), bbox_inches="tight")
    plt.close(fig)


def make_fig_literature_r3(p309, p308):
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

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.8))

    # Panel (a): Unit-thickness FEM estimates vs conditional total-force band (P309-C-02)
    ax = axes[0]
    ax.plot(u_k2, f_k2, "-", lw=2.0, color="#1f4e79", label=r"Case 3 Abaqus ($t=1\ \mathrm{mm}$, $E=210\ \mathrm{GPa},\ \nu=0.30$)")
    u_lin = np.linspace(0.0, 0.055, 40)
    ax.plot(
        u_lin, aud["fem_c3_pstrain"]["K0_kN_per_mm"] * u_lin, ":", lw=1.4, color="#e67e22",
        label=r"Exact 2D linear FEM $K_0=81.196\ \mathrm{kN/mm}$ (unit $t$, $\Delta=-1.0\times 10^{-5}\%$)",
    )
    ax.plot(u_k2 * a_ps, f_k2 / a_ps, "--", lw=1.7, color="#27ae60",
            label=r"Unit-$t$ stiffness $\sqrt{K_0}$ scaling est. (plane strain; not solved FEM)")
    ax.plot(u_k2 * a_pst, f_k2 / a_pst, "-.", lw=1.4, color="#8e44ad",
            label=r"Unit-$t$ stiffness $\sqrt{K_0}$ scaling est. (plane stress; not solved FEM)")
    ax.axhspan(0.68, 0.70, xmin=0.72, xmax=0.98, color="#e74c3c", alpha=0.22,
               label=r"Pandey & Kumar (2025) Fig. 17(a) (~0.68–0.70 kN total; $t$ unconfirmed)")
    ax.scatter([ob["abaqus_f1859_ref_c3_12110el_peak_u2_mm"]], [ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"]],
               color="#c0392b", s=42, zorder=5, label=r"Ref. Case 3 peak: 4.333 kN ($t=1$ mm) @ 0.0563 mm")
    ax.scatter([ob["back_projected_ambati_pstrain_upeak_mm"], ob["back_projected_ambati_pstress_upeak_mm"]],
               [ob["back_projected_ambati_pstrain_Fpeak_per_1mm_kN"], ob["back_projected_ambati_pstress_Fpeak_per_1mm_kN"]],
               color="#27ae60", marker="D", s=38, zorder=5)
    ax.annotate(
        "Unit-thickness scaled est.: 0.709–0.723 kN/mm @ 0.337–0.344 mm\n"
        "($\\nu$ & splits differ; Pandey text E=210 GPa vs Fig. 17a compliance\n"
        "remains an open reproducibility question; Ambati PDF uninspected)",
        xy=(0.340, 0.716), xytext=(0.068, 1.55),
        arrowprops=dict(arrowstyle="->", color="#27ae60", lw=0.9),
        fontsize=6.9, bbox=dict(boxstyle="round,pad=0.28", fc="white", ec="#27ae60", alpha=0.94),
    )
    ax.set_xlabel(r"Applied vertical displacement $u_y$ [mm]")
    ax.set_ylabel(r"Unit-$t$ force $F_y / t$ [kN/mm] (cond. vs. Fig. 17a total [kN])")
    ax.set_xlim(0.0, 0.40)
    ax.set_ylim(0.0, 5.25)
    ax.set_title(r"(a) Stiffness-Based $\sqrt{K_0}$ Scaling Estimate ($\nu$, Splits Differ)")
    ax.legend(loc="upper right", fontsize=6.7, frameon=True)

    # Panel (b): Zero-based scaling factors with conditional normalization label
    ax = axes[1]
    methods = [
        r"Raw $\sqrt{E_{\mathrm{C3}}/E_{\mathrm{Amb}}}$",
        r"FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane strain)",
        r"FEM $\sqrt{K_{0,\mathrm{C3}}/K_{0,\mathrm{Amb}}}$" + "\n(Plane stress)",
        r"Analytical $\sqrt{E'_{\mathrm{C3}}/E'_{\mathrm{Amb}}}$" + "\n(Plane stress)",
    ]
    vals = [sc8["sqrt_E_ratio_raw"], a_ps, sc8["sqrt_Ep_ratio_plane_strain"], a_pst, sc8["sqrt_Ep_ratio_plane_stress"]]
    y_pos = np.arange(len(methods))
    pk_low = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.70
    pk_high = ob["abaqus_f1859_ref_c3_12110el_peak_rf2_kN"] / 0.68
    ax.axvspan(pk_low, pk_high, color="#e74c3c", alpha=0.20,
               label=r"Cond. if $t=1$ mm: $4.333/[0.68,0.70] = [%.2f, %.2f]\times$" % (pk_low, pk_high))
    ax.axvspan(4.333 / 0.73, 4.333 / 0.70, color="#2c3e50", alpha=0.14,
               label=r"Secondary metadata ($t=1$ mm): $4.333/[0.70,0.73] = [5.94, 6.19]\times$")
    bars = ax.barh(y_pos, vals, color=["#7f8c8d", "#27ae60", "#2ecc71", "#2980b9", "#5dade2"], height=0.56)
    for bar, val in zip(bars, vals):
        ax.text(val + 0.08, bar.get_y() + bar.get_height() / 2.0, "%.3fx" % val, va="center", ha="left", fontsize=8.0, fontweight="bold")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(methods)
    ax.set_xlim(0.0, 7.35)
    ax.set_ylim(-1.25, 4.75)
    ax.set_xlabel(r"Scaling factor estimate $\alpha$ [-]")
    ax.set_title("(b) Zero-Based Scaling-Factor Estimate Comparison")
    ax.legend(loc="lower right", fontsize=6.9, frameon=True)

    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG_DIR, "fig_case3_pkg310_literature_stiffness_scaling_r3." + ext), bbox_inches="tight")
    plt.close(fig)


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    p309 = json.load(open(PKG309_JSON, "r", encoding="utf-8"))
    p308 = json.load(open(PKG308_JSON, "r", encoding="utf-8"))
    make_fig_energy_r3(p309, p308)
    make_fig_literature_r3(p309, p308)
    for base in ("fig_case3_pkg310_energy_variational_decomposition_r3", "fig_case3_pkg310_literature_stiffness_scaling_r3"):
        for ext in ("png", "pdf"):
            p = os.path.join(FIG_DIR, base + "." + ext)
            assert os.path.isfile(p) and os.path.getsize(p) > 5000
            print("GENERATED:", base + "." + ext, os.path.getsize(p), "bytes")


if __name__ == "__main__":
    main()
