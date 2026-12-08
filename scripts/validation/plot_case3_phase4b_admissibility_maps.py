# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_phase4b_admissibility_maps.py
==========================================================
Renders explicit separate nodal overshoot (d > 1.0) and undershoot (d < 0.0) spatial
maps for Phase 4B (C49_AUTH donor and C50_B Hold/Terminal) so values outside [0, 1]
are not saturated at 1.0 (addressing independent figure review feedback).
"""

from __future__ import print_function, division

import hashlib
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
if PKG301_DIR not in sys.path:
    sys.path.insert(0, PKG301_DIR)

from case3_defect_resolution_r4 import _import_290, parse_node_print_u3_from_dat  # noqa: E402

C49_PHYS_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp")
C50_PHYS_INP = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp")
C49_ST = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "c49_auth_donor", "PK_C3_PHASE4B_C49_AUTH_DONOR_state.json")
C50B_DAT = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3.dat")
C50B_STA = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3.sta")
C50B_ST = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3_state.json")
FIG_OUT = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution", "fig_case3_phase4b_overshoot_undershoot_maps.png")


def main():
    m290 = _import_290()
    c49_m = m290.parse_physical_inp(C49_PHYS_INP)
    c50_m = m290.parse_physical_inp(C50_PHYS_INP)
    n49 = sorted(n for n in c49_m["nodes"] if int(n) != 999999)
    n50 = sorted(n for n in c50_m["nodes"] if int(n) != 999999)

    c49_u3 = json.load(open(C49_ST, "r", encoding="utf-8"))["d_nodal_raw"]
    d49 = np.array([float(c49_u3[str(n)]) for n in n49])
    x49 = np.array([c49_m["nodes"][n][0] for n in n49])
    y49 = np.array([c49_m["nodes"][n][1] for n in n49])

    hold_map = parse_node_print_u3_from_dat(C50B_DAT, n50, 1, 1, C50B_STA)["u3_raw"]
    d50_h = np.array([float(hold_map[n]) for n in n50])
    c50_term = json.load(open(C50B_ST, "r", encoding="utf-8"))["d_nodal_raw"]
    d50_t = np.array([float(c50_term[str(n)]) for n in n50])
    x50 = np.array([c50_m["nodes"][n][0] for n in n50])
    y50 = np.array([c50_m["nodes"][n][1] for n in n50])

    fig, axes = plt.subplots(2, 3, figsize=(16.5, 9.5), dpi=180)
    plt.subplots_adjust(hspace=0.35, wspace=0.30)

    for col, (lbl, xs, ys, dvec) in enumerate([
        ("C49_AUTH Donor (n=%d)" % len(n49), x49, y49, d49),
        ("C50_B Step-1 Hold (n=%d)" % len(n50), x50, y50, d50_h),
        ("C50_B Step-2 Terminal (n=%d)" % len(n50), x50, y50, d50_t),
    ]):
        # Row 0: Overshoot (d - 1.0 > 0)
        m_ov = dvec > 1.0
        axes[0, col].scatter(xs[~m_ov], ys[~m_ov], c="#e6e6e6", s=1.0)
        sc1 = axes[0, col].scatter(xs[m_ov], ys[m_ov], c=(dvec[m_ov] - 1.0), s=8.0, cmap="magma_r", vmin=0.0, vmax=max(0.01, float(np.max(dvec - 1.0))))
        axes[0, col].set_title("%s Overshoot (d > 1)\n(n=%d nodes, max=%.5f)" % (lbl, int(np.sum(m_ov)), float(np.max(dvec))), fontsize=9.2)
        axes[0, col].set_xlim(5, 65); axes[0, col].set_ylim(40, 82)
        plt.colorbar(sc1, ax=axes[0, col], label="d - 1.0")

        # Row 1: Undershoot (d < 0) across FULL plate [0,65]x[0,120] so pin-hole/boundary nodes are visible!
        m_un = dvec < 0.0
        axes[1, col].scatter(xs[~m_un], ys[~m_un], c="#e6e6e6", s=0.8)
        sc2 = axes[1, col].scatter(xs[m_un], ys[m_un], c=dvec[m_un], s=28.0, cmap="cool_r", edgecolors="k", linewidths=0.4, vmin=min(-0.005, float(np.min(dvec))), vmax=0.0)
        if np.any(m_un):
            imin = int(np.argmin(dvec))
            axes[1, col].plot(xs[imin], ys[imin], "ro", ms=8, fillstyle="none", lw=1.4, label="min=%.5f @(%.1f,%.1f)" % (dvec[imin], xs[imin], ys[imin]))
            axes[1, col].legend(fontsize=7.6, loc="upper right")
        axes[1, col].set_title("%s Undershoot (d < 0)\n(n=%d nodes, full plate [0,65]x[0,120])" % (lbl, int(np.sum(m_un))), fontsize=9.2)
        axes[1, col].set_xlim(0, 65); axes[1, col].set_ylim(0, 120)
        plt.colorbar(sc2, ax=axes[1, col], label="d (< 0)")

    for ax in axes.flat:
        ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
        ax.grid(alpha=0.2)

    fig.suptitle("Phase 4B Authentic Nodal U3 Inadmissibility Maps (Separate Overshoot d > 1 & Undershoot d < 0)", fontsize=12, fontweight="bold")
    fig.savefig(FIG_OUT, dpi=180, bbox_inches="tight")
    plt.close(fig)
    sha = hashlib.sha256(open(FIG_OUT, "rb").read()).hexdigest().upper()
    print("WROTE", FIG_OUT, "sha256=", sha)


if __name__ == "__main__":
    main()
