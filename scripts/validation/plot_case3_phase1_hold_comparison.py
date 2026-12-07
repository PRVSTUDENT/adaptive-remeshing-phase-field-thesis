# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_phase1_hold_comparison.py
======================================================
Generates authentic publication-quality comparison plots for Phase 1 H1-A vs H1-B:
1. Force-displacement & Step-1-Hold continuity bar chart (C0 donor vs H1-A vs H1-B)
2. Step-1-Hold energy comparison (E_elastic, E_fracture, E_total)
3. Spatial damage contour comparison on Cycle 1 receiver mesh (C0 mapped vs H1-B Step-1-Hold)
"""

from __future__ import print_function, division

import csv
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG298_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1")
if PKG298_DIR not in sys.path:
    sys.path.insert(0, PKG298_DIR)

import case3_defect_resolution_orchestrator as orch  # noqa: E402

COMP_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase1_hold_h1a_h1b_comparison.json")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase1_hold")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    comp = json.load(open(COMP_JSON, "r", encoding="utf-8"))
    donor = comp["donor_provenance"]
    h1a = comp["runs"]["h1a"]["solver"]
    h1b = comp["runs"]["h1b"]["solver"]

    # Load C0 chronological RF-u from dat/sta
    c0_dat = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
        "local_windows_full_run", "PK_METHOD_C_CASE3_COARSE_JOB1.dat"
    )
    c0_sta = os.path.join(
        REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3",
        "local_windows_full_run", "PK_METHOD_C_CASE3_COARSE_JOB1.sta"
    )
    c0_hist = orch.extract_rf_u_from_dat(c0_dat, c0_sta)["chronological_history"]
    h1a_hist = orch.extract_rf_u_from_dat(
        os.path.join(RUN_BASE, "h1a", "PK_C3_PHASE1_H1A_LEGACY_HOLD.dat"),
        os.path.join(RUN_BASE, "h1a", "PK_C3_PHASE1_H1A_LEGACY_HOLD.sta"),
    )["chronological_history"]
    h1b_hist = orch.extract_rf_u_from_dat(
        os.path.join(RUN_BASE, "h1b", "PK_C3_PHASE1_H1B_CORRECTED_HOLD.dat"),
        os.path.join(RUN_BASE, "h1b", "PK_C3_PHASE1_H1B_CORRECTED_HOLD.sta"),
    )["chronological_history"]

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.2), dpi=200)

    # Panel 1: RF2 vs u2 chronological trajectory
    ax = axes[0]
    ax.plot([r["u2_mm"] for r in c0_hist], [r["rf2_kN"] for r in c0_hist],
            color="#1f77b4", lw=2.2, label="C0 Donor (4,671 el, term u2=%.6f)" % donor["donor_terminal_u2_mm"])
    ax.plot([r["u2_mm"] for r in h1a_hist], [r["rf2_kN"] for r in h1a_hist],
            color="#d62728", lw=1.8, ls="--", label="H1-A Legacy Hold (u2=0.0500 mm)")
    ax.plot([r["u2_mm"] for r in h1b_hist], [r["rf2_kN"] for r in h1b_hist],
            color="#2ca02c", lw=2.2, label="H1-B Corrected Hold (u2=0.056110 mm)")
    ax.scatter([donor["donor_terminal_u2_mm"]], [donor["donor_terminal_rf2_kN"]],
               color="#1f77b4", s=60, zorder=5, edgecolor="k")
    ax.scatter([h1a["step1_hold"]["u2_mm"]], [h1a["step1_hold"]["rf2_kN"]],
               color="#d62728", s=70, marker="s", zorder=6, edgecolor="k")
    ax.scatter([h1b["step1_hold"]["u2_mm"]], [h1b["step1_hold"]["rf2_kN"]],
               color="#2ca02c", s=70, marker="^", zorder=6, edgecolor="k")
    ax.set_xlabel("Displacement $u_2$ [mm]")
    ax.set_ylabel("Reaction Force $RF_2$ [kN]")
    ax.set_title("C0 -> C1 Hold Continuity: $RF_2$ vs $u_2$")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8, loc="lower right")

    # Panel 2: Step-1-Hold Force & Energy Discontinuity (%)
    ax = axes[1]
    metrics = ["$RF_2$ vs C0\nTerminal", "$E_{\\mathrm{el}}$ vs C0\nTerminal", "$E_{\\mathrm{tot}}$ vs C0\nTerminal"]
    vals_a = [
        h1a["step1_hold"]["rf2_continuity_vs_c0_terminal_pct"],
        h1a["step1_hold"]["e_el_delta_vs_c0_pct"],
        h1a["step1_hold"]["e_tot_delta_vs_c0_pct"],
    ]
    vals_b = [
        h1b["step1_hold"]["rf2_continuity_vs_c0_terminal_pct"],
        h1b["step1_hold"]["e_el_delta_vs_c0_pct"],
        h1b["step1_hold"]["e_tot_delta_vs_c0_pct"],
    ]
    x = np.arange(len(metrics))
    w = 0.34
    bars_a = ax.bar(x - w / 2, vals_a, width=w, color="#d62728", alpha=0.85, label="H1-A Legacy Hold")
    bars_b = ax.bar(x + w / 2, vals_b, width=w, color="#2ca02c", alpha=0.85, label="H1-B Corrected Hold")
    ax.axhline(-5.0, color="k", ls=":", lw=1.1, label="±5% Force Gate")
    ax.axhline(5.0, color="k", ls=":", lw=1.1)
    ax.axhline(0.0, color="gray", lw=0.8)
    for b, v in list(zip(bars_a, vals_a)) + list(zip(bars_b, vals_b)):
        ax.text(b.get_x() + b.get_width() / 2, v - 0.8 if v < 0 else v + 0.5, "%.2f%%" % v,
                ha="center", va="top" if v < 0 else "bottom", fontsize=8, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics)
    ax.set_ylabel("Relative Difference vs C0 [%]")
    ax.set_ylim(-24.5, 9.5)
    ax.set_title("Step-1-Hold Continuity Discontinuity [%]")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8, loc="upper right")

    # Panel 3: Energy Breakdown [kN*mm]
    ax = axes[2]
    cats = ["C0 Donor\n(4,671 el)", "H1-A Hold\n(u2=0.0500)", "H1-B Hold\n(u2=0.056110)"]
    e_el = [donor["donor_e_el_kNmm"], h1a["step1_hold"]["e_el_kNmm"], h1b["step1_hold"]["e_el_kNmm"]]
    e_fr = [donor["donor_e_frac_kNmm"], h1a["step1_hold"]["e_frac_kNmm"], h1b["step1_hold"]["e_frac_kNmm"]]
    x3 = np.arange(len(cats))
    ax.bar(x3, e_el, width=0.5, color="#4c72b0", label="Elastic Energy $E_{\\mathrm{el}}$")
    ax.bar(x3, e_fr, width=0.5, bottom=e_el, color="#dd8452", label="Fracture Energy $E_{\\mathrm{frac}}$")
    for idx_c, (el, fr) in enumerate(zip(e_el, e_fr)):
        ax.text(idx_c, el + fr + 0.002, "%.4f" % (el + fr), ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x3)
    ax.set_xticklabels(cats)
    ax.set_ylabel("Energy [kN·mm]")
    ax.set_ylim(0, 0.145)
    ax.set_title("Step-1-Hold Energy Preservation [kN·mm]")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8, loc="upper left")

    fig.tight_layout()
    out_png = os.path.join(FIG_DIR, "fig_case3_phase1_h1a_vs_h1b_hold_continuity.png")
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    print("Saved:", out_png, "SHA-256:", orch.compute_sha256(out_png))


if __name__ == "__main__":
    main()
