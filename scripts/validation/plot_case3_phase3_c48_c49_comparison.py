# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_phase3_c48_c49_comparison.py
==========================================================
Generates publication-quality comparison figure for Phase 3 C48 -> C49 (Legacy GP vs Package 297 R2).
"""

from __future__ import print_function, division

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

COMP_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_phase3_c48_c49_gp_comparison.json")
RUN_BASE = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase3_c48_c49")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution")


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    comp = json.load(open(COMP_JSON, "r", encoding="utf-8"))
    leg = comp["runs"]["c49_legacy_gp"]["solver"]
    r2 = comp["runs"]["c49_patched_r2"]["solver"]

    leg_hist = orch.extract_rf_u_from_dat(
        os.path.join(RUN_BASE, "c49_legacy_gp", "PK_C3_PHASE3_C49_LEGACY_GP.dat"),
        os.path.join(RUN_BASE, "c49_legacy_gp", "PK_C3_PHASE3_C49_LEGACY_GP.sta"),
    )["chronological_history"]
    r2_hist = orch.extract_rf_u_from_dat(
        os.path.join(RUN_BASE, "c49_patched_r2", "PK_C3_PHASE3_C49_PATCHED_R2.dat"),
        os.path.join(RUN_BASE, "c49_patched_r2", "PK_C3_PHASE3_C49_PATCHED_R2.sta"),
    )["chronological_history"]

    fig, axes = plt.subplots(1, 3, figsize=(17.5, 5.4), dpi=200)

    # Panel 1: RIKS RF2-u2 path (Step-1-Hold + Step-2-Advance)
    ax = axes[0]
    ax.plot([r["u2_mm"] for r in leg_hist], [r["rf2_kN"] for r in leg_hist],
            color="#1f77b4", lw=2.2, marker="o", ms=3.5, label="C49 Legacy GP")
    ax.plot([r["u2_mm"] for r in r2_hist], [r["rf2_kN"] for r in r2_hist],
            color="#2ca02c", lw=1.8, ls="--", marker="^", ms=3.5, label="C49 Patched R2 (297)")
    ax.scatter([0.2894], [2.311824], color="k", s=65, zorder=6, label="C48 Donor (2.311824 kN)")
    ax.set_xlabel("Displacement $u_2$ [mm]")
    ax.set_ylabel("Reaction Force $RF_2$ [kN]")
    ax.set_title("C48 -> C49 Coupled RIKS Response")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8, loc="lower left")

    # Panel 2: Step-1-Hold Continuity Metrics [%]
    ax = axes[1]
    labels = ["$RF_2$\nHold", "$E_{\\mathrm{el}}$\nHold", "$E_{\\mathrm{frac}}$\nHold", "$E_{\\mathrm{tot}}$\nHold"]
    v_leg = [leg["step1_hold"]["rf2_delta_pct"], leg["step1_hold"]["e_el_delta_pct"],
             leg["step1_hold"]["e_frac_delta_pct"], leg["step1_hold"]["e_tot_delta_pct"]]
    v_r2 = [r2["step1_hold"]["rf2_delta_pct"], r2["step1_hold"]["e_el_delta_pct"],
            r2["step1_hold"]["e_frac_delta_pct"], r2["step1_hold"]["e_tot_delta_pct"]]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax.bar(x - w / 2, v_leg, width=w, color="#1f77b4", alpha=0.85, label="C49 Legacy GP")
    b2 = ax.bar(x + w / 2, v_r2, width=w, color="#2ca02c", alpha=0.85, label="C49 Patched R2 (297)")
    ax.axhline(0.0, color="gray", lw=0.8)
    for b, v in zip(b1, v_leg):
        ax.text(b.get_x() + b.get_width() / 2 - 0.03, v + 0.02 if v >= 0 else v - 0.02, "%.3f%%" % v,
                ha="center", va="bottom" if v >= 0 else "top", fontsize=7.0, fontweight="bold")
    for b, v in zip(b2, v_r2):
        ax.text(b.get_x() + b.get_width() / 2 + 0.03, v + 0.10 if v >= 0 else v - 0.10, "%.3f%%" % v,
                ha="center", va="bottom" if v >= 0 else "top", fontsize=7.0, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Delta vs C48 Donor [%]")
    ax.set_ylim(-0.90, 0.98)
    ax.set_title("Step-1-Hold Force & Energy Delta [%]")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8, loc="upper left")

    # Panel 3: Healing Elements Count (SDV1 < -1e-4) Unfixed Wake Behavior
    ax = axes[2]
    cats = ["Step-1-Hold\n(< -1e-4)", "Step-1-Hold\n(< -1e-3)", "Step-2 Term\n(< -1e-4)"]
    c_leg = [leg["step1_hold"]["healing_elems_lt_1e4"], leg["step1_hold"]["healing_elems_lt_1e3"],
             leg["step2_advance_terminal"]["healing_elems_lt_1e4"]]
    c_r2 = [r2["step1_hold"]["healing_elems_lt_1e4"], r2["step1_hold"]["healing_elems_lt_1e3"],
            r2["step2_advance_terminal"]["healing_elems_lt_1e4"]]
    x3 = np.arange(len(cats))
    b3 = ax.bar(x3 - w / 2, c_leg, width=w, color="#1f77b4", alpha=0.85, label="C49 Legacy GP")
    b4 = ax.bar(x3 + w / 2, c_r2, width=w, color="#2ca02c", alpha=0.85, label="C49 Patched R2 (297)")
    for b, v in list(zip(b3, c_leg)) + list(zip(b4, c_r2)):
        ax.text(b.get_x() + b.get_width() / 2, v + 180, "%d" % v, ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax.set_xticks(x3)
    ax.set_xticklabels(cats)
    ax.set_ylabel("Element Count (of 22,850)")
    ax.set_ylim(0, 14200)
    ax.set_title("Wake Healing Count (Phase 4/5 Pending)")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8, loc="upper right")

    fig.tight_layout()
    out_png = os.path.join(FIG_DIR, "fig_case3_phase3_c48_c49_comparison.png")
    fig.savefig(out_png, dpi=200)
    plt.close(fig)
    print("Saved:", out_png, "SHA-256:", orch.compute_sha256(out_png))


if __name__ == "__main__":
    main()
