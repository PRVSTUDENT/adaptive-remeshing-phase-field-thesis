# -*- coding: utf-8 -*-
"""Generate Case 3 two-cycle adaptive synthesis + N3_EARLY_R1 + C3-LB-CONSERVATIVE-TRANSFER-R1 figure."""

from __future__ import division, print_function

import csv
import hashlib
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as g139  # noqa: E402

EV939 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1426939_n0_res_solve")
EV007 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427007_n1_res_solve")
EV145 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427145_n1_ctrl_solve_pass")
EV313 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve")
N3_DIR = os.path.join(PKG312_DIR, "n3_res_adaptive")
EARLY_DIR = os.path.join(PKG312_DIR, "n3_early_r1_adaptive")
FIG_OUT = os.path.join(
    REPO_ROOT,
    "results",
    "figures",
    "method_c_case3_n3_res",
    "fig_case3_two_cycle_synthesis_and_n3_early_r1.png",
)


def main():
    os.makedirs(os.path.dirname(FIG_OUT), exist_ok=True)
    t939 = list(csv.DictReader(open(os.path.join(EV939, "n0_res_1426939_chronological_audit.csv"), "r", encoding="utf-8")))
    t007 = list(csv.DictReader(open(os.path.join(EV007, "n1_res_1427007_chronological_audit_r1.csv"), "r", encoding="utf-8")))
    t145 = list(csv.DictReader(open(os.path.join(EV145, "n1_ctrl_1427145_trajectory_r2.csv"), "r", encoding="utf-8")))
    t313 = list(csv.DictReader(open(os.path.join(EV313, "n2_res_r3_1427313_trajectory_r1.csv"), "r", encoding="utf-8")))
    n3_aud = json.load(open(os.path.join(N3_DIR, "n3_res_preparation_audit.json"), "r", encoding="utf-8"))
    e_aud = json.load(open(os.path.join(EARLY_DIR, "n3_early_r1_preparation_audit.json"), "r", encoding="utf-8"))
    lb_ver = json.load(open(os.path.join(EV313, "n3_res_conservative_lb_r1_verification.json"), "r", encoding="utf-8"))

    fig, axes = plt.subplots(2, 2, figsize=(16.0, 11.4), dpi=220)

    # Panel (a): Unified RF2 vs u2 trajectory across N0_RES -> N1_RES -> N2_RES_R3 vs N1_CTRL + Cycle 3 Holds
    ax0 = axes[0, 0]
    ax0.plot([float(r["u2_rp_mm"]) for r in t939], [float(r["rf2_rp_kN"]) for r in t939], color="#7f7f7f", lw=1.5, label="Cycle 0 N0_RES (1426939, 10,643 elems)")
    ax0.plot([float(r["u2_rp_mm"]) for r in t007], [float(r["rf2_rp_kN"]) for r in t007], color="#1f77b4", lw=1.7, label="Cycle 1 N1_RES (1427007, 12,208 elems, Hold -0.48%)")
    ax0.plot([float(r["u2_total_mm"]) for r in t145], [float(r["rf2_kN"]) for r in t145], color="#ff7f0e", ls="--", lw=1.5, label="Same-Mesh Ctrl N1_CTRL (1427145, 12,208 elems)")
    ax0.plot([float(r["u2_total_mm"]) for r in t313], [float(r["rf2_kN"]) for r in t313], color="#2ca02c", lw=2.0, label="Cycle 2 N2_RES_R3 (1427313, 12,873 elems, Hold -1.26%)")

    # Cycle 3 Hold outcomes
    u_e = e_aud["donor_authentication"]["donor_u2_mm"]
    rf_e_d = e_aud["donor_authentication"]["donor_rf2_kN"]
    rf_e_eq = e_aud["coupled_equilibration_and_7res"]["hold_rf2_kN"]
    ax0.scatter([u_e], [rf_e_d], s=75, c="#2ca02c", marker="o", edgecolor="k", zorder=6)
    ax0.scatter([u_e], [rf_e_eq], s=110, c="#00c853", marker="*", edgecolor="k", zorder=7, label=f"N3_EARLY_R1 Inc 124 Hold: {rf_e_eq:.3f} kN (-0.59% PASS)")

    u_212 = n3_aud["donor_u2_mm"]
    rf_212_d = n3_aud["donor_rf2_kN"]
    rf_212_eq = n3_aud["serialized_roundtrip_and_7res_verification"]["hold_rf2_kN"]
    ax0.scatter([u_212], [rf_212_d], s=75, c="#2ca02c", marker="s", edgecolor="k", zorder=6)
    ax0.scatter([u_212], [rf_212_eq], s=110, c="#d62728", marker="X", edgecolor="k", zorder=7, label=f"Stopped N3_RES Inc 212 Hold: {rf_212_eq:.3f} kN (-15.26% FAIL)")
    ax0.annotate("", xy=(u_212, rf_212_eq), xytext=(u_212, rf_212_d), arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.6))

    ax0.set_xlim(0.036, 0.075); ax0.set_ylim(2.65, 4.10)
    ax0.grid(True, alpha=0.3)
    ax0.set_xlabel("Prescribed vertical displacement $u_2$ [mm]")
    ax0.set_ylabel("Reaction force $RF_2$ [kN]")
    ax0.set_title("(a) Unified Two-Cycle Force-Displacement Trajectory & Cycle 3 Trigger Timing", fontsize=10)
    ax0.legend(loc="lower right", fontsize=7.5, framealpha=0.92)

    # Panel (b): Cumulative Sequence Crack-Front Advancement (N0->N1->N2) & Cycle 3 Hold Shift
    ax1 = axes[0, 1]
    s_n0 = [i + 1 for i in range(len(t939))]
    x_n0 = [float(r["tip_x_mm"]) for r in t939]
    s_n1 = [len(t939) + i + 1 for i in range(len(t007))]
    x_n1 = [float(r["tip_x_mm"]) for r in t007]
    ax1.plot(s_n0, x_n0, color="#7f7f7f", lw=1.8, label="N0_RES 1426939 (10.00 -> 11.17 mm)")
    ax1.plot(s_n1, x_n1, color="#1f77b4", lw=1.8, label="N1_RES 1427007 (11.17 -> 11.98 mm)")
    landmarks_x = [1222, 1222 + 124, 1222 + 212]
    landmarks_tip = [12.399908, 14.251921, 15.381025]
    ax1.plot(landmarks_x, landmarks_tip, "s-", color="#2ca02c", lw=2.0, label="N2_RES_R3 1427313 (12.40 -> 14.25 [Inc 124] -> 15.38 [Inc 212] mm)")
    ax1.scatter([1222 + 124], [14.359], s=110, c="#00c853", marker="*", edgecolor="k", zorder=7, label="N3_EARLY_R1 Hold eq tip: 14.36 mm (+0.11 mm SDV1)")
    ax1.scatter([1222 + 212], [18.852], s=110, c="#d62728", marker="X", edgecolor="k", zorder=7, label="Stopped N3_RES Hold eq tip: 18.85 mm (+3.47 mm SDV1 snap)")
    ax1.annotate("", xy=(1222 + 212, 18.852), xytext=(1222 + 212, 15.381), arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.6))
    ax1.axvline(420.5, color="#1f77b4", ls=":", alpha=0.6)
    ax1.axvline(1221.5, color="#2ca02c", ls=":", alpha=0.6)
    ax1.set_xlim(0, 1480); ax1.set_ylim(9.6, 19.6)
    ax1.grid(True, alpha=0.3)
    ax1.set_xlabel("Chronological accepted increment index across adaptive cycles [-]")
    ax1.set_ylabel("Connected crack-front $x_{tip}$ [mm] ($d \\geq 0.5$)")
    ax1.set_title("(b) Connected Crack Advance & Cycle 3 Equilibration Extension Contrast", fontsize=10)
    ax1.legend(loc="upper left", fontsize=7.4, framealpha=0.92)

    # Panel (c): N3_EARLY_R1 (13,496 elems, max_levels=1) mesh & Hold eq field
    ax2 = axes[1, 0]
    m_e = std.sl.parse_case3_mesh_and_sets_from_inp(os.path.join(EARLY_DIR, "PK_C3_N3_EARLY_R1_INCR_U.inp"))
    ze = np.load(os.path.join(EARLY_DIR, "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz"))
    d_e_eq = {int(n): float(v) for n, v in zip(ze["phase_nids"], ze["d_eq"])}
    xlim, ylim = (9.0, 20.5), (65.5, 74.5)
    norm = plt.Normalize(vmin=0.0, vmax=1.0)
    pc2 = g139._poly_collection_from_mesh(
        m_e["nodes"], m_e["quads"], m_e["tris"], xlim, ylim,
        lambda e, c: sum(d_e_eq[n] for n in c) / len(c),
        cmap="viridis", norm=norm, edge_lw=0.14,
    )
    ax2.add_collection(pc2)
    ax2.axvline(14.251921, color="cyan", ls="--", lw=1.2, label="Inc 124 SDV1 donor tip (14.252 mm, hit #12578)")
    ax2.axvline(14.359099, color="white", ls="-.", lw=1.2, label="N3_EARLY_R1 Hold SDV1 eq tip (14.359 mm)")
    ax2.set_xlim(*xlim); ax2.set_ylim(*ylim); ax2.set_aspect("equal")
    ax2.set_xlabel("x [mm]"); ax2.set_ylabel("y [mm]")
    ax2.set_title(
        "(c) Passing N3_EARLY_R1 (13,496 elems, ml=1, min angle $12.53^\\circ$)\n"
        "$u_2=0.045136$ mm, $RF_2=3.0368$ kN (-0.594%), 0 healing violations",
        fontsize=10,
    )
    ax2.legend(loc="lower right", fontsize=7.6, framealpha=0.92)

    # Panel (d): Conservative Lower-Bound Proof (Before vs After C3-LB-CONSERVATIVE-TRANSFER-R1)
    ax3 = axes[1, 1]
    names = ["N3_RES (Inc 212)\nLegacy Guard\n(40,929 pts)", "N3_RES (Inc 212)\nParent-Aware R1\n(40,929 pts)", "N3_EARLY_R1 (Inc 124)\nParent-Aware R1\n(36,693 pts)"]
    mags = [
        max(1e-13, -lb_ver["before_legacy_min_diff"]),
        max(1e-13, -lb_ver["after_conservative_r1_min_diff"]),
        max(1e-13, -e_aud["common_point_healing_audit"]["restart_lb_minus_donor_accepted_d"]["min_diff"]),
    ]
    viols = [
        lb_ver["before_legacy_violations_lt_neg_1e7"],
        lb_ver["after_conservative_r1_violations_lt_neg_1e7"],
        e_aud["common_point_healing_audit"]["restart_lb_minus_donor_accepted_d"]["violations_below_neg_1e7"],
    ]
    bars = ax3.bar(np.arange(3), mags, color=["#d62728", "#2ca02c", "#1f77b4"], edgecolor="k", lw=0.8)
    ax3.set_yscale("log")
    ax3.axhline(1e-7, color="k", ls="--", lw=1.2, label="Frozen no-healing limit ($|-10^{-7}|$)")
    for b, m, v in zip(bars, mags, viols):
        ax3.text(b.get_x() + b.get_width() / 2.0, m * 1.45, f"{m:.2e}\n({v} viols)", ha="center", va="bottom", fontsize=8.3)
    ax3.set_xticks(np.arange(3)); ax3.set_xticklabels(names, fontsize=8.3)
    ax3.set_ylim(1e-13, 3e-4)
    ax3.grid(True, which="both", axis="y", alpha=0.3)
    ax3.set_ylabel("Worst negative LB deficit $|\\min(lb_{recv} - d_{donor})|$ [-]")
    ax3.set_title("(d) C3-LB-CONSERVATIVE-TRANSFER-R1 Elimination of Chord Undercut", fontsize=10)
    ax3.legend(loc="upper right", fontsize=8)

    fig.suptitle(
        "Case 3 Two-Cycle Adaptive Synthesis, Conservative Parent-LB Fix & Passing Earlier-Trigger Cycle 3 (N3_EARLY_R1)",
        fontsize=12, fontweight="bold",
    )
    fig.subplots_adjust(left=0.055, right=0.96, top=0.90, bottom=0.07, wspace=0.22, hspace=0.30)
    cbar = fig.colorbar(pc2, ax=ax2, fraction=0.046, pad=0.03)
    cbar.set_label("Element-average phase field $D_{avg}$", fontsize=9)
    fig.savefig(FIG_OUT, dpi=220)
    plt.close(fig)

    print("SYNTH_FIG_OK", FIG_OUT, hashlib.sha256(open(FIG_OUT, "rb").read()).hexdigest().upper())


if __name__ == "__main__":
    main()
