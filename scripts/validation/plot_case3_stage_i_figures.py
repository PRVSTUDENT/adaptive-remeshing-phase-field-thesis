# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_stage_i_figures.py
================================================
Generate publication-quality figures for Stage I3, I4, I5, and I7 directly from
authentic committed JSON/CSV outputs. Zero solver calls.
"""

from __future__ import division, print_function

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
I23_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i2_i3_probes.json")
I45_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i4_i5_probes.json")
I7_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i7_energy_decomposition.json")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "case3_defect_resolution")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def make_fig1():
    d23 = json.load(open(I23_JSON, "r", encoding="utf-8"))
    d45 = json.load(open(I45_JSON, "r", encoding="utf-8"))
    steps = d23["i3_constrained_static"]["steps"]
    incs4 = d45["i4_continuous_riks"]["increments"]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=180)
    ax = axes[0]
    nodes = np.arange(1, 10)
    colors = ["#1b9e77", "#d95f02", "#7570b3"]
    for st, col in zip(steps, colors):
        label = "Step %d %s (u2=%.3f mm, |r+lam|=%.1e)" % (
            st["step"], st["step_name"], st["u2_mm"], st["stationarity_r_plus_lam_inf_kN"]
        )
        ax.plot(nodes, st["u3"], marker="o", linewidth=1.8, color=col, label=label)
    ax.plot(nodes, steps[0]["lb_used"], linestyle="--", color="black", linewidth=1.4, label="Initial lower bound d_lower,0")
    ax.axhline(1.0, linestyle=":", color="red", linewidth=1.2, label="Upper admissibility bound d = 1.0")
    ax.set_xlabel("Physical Node ID (9-Node Q4/T3 Patch)")
    ax.set_ylabel("Nodal Phase-Field Damage U3 (-)")
    ax.set_title("I3 Constrained STATIC: Admissibility & Step-2 1-Iter Lag")
    ax.set_xticks(nodes)
    ax.set_ylim(-0.02, 1.08)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=7.8, loc="lower right")
    ax.annotate("Node 9: lb=ub=1.0\n(equal bound active)", xy=(9, 1.0), xytext=(5.8, 0.28),
                arrowprops=dict(arrowstyle="->", color="red"), fontsize=8, color="red")

    ax2 = axes[1]
    inc_ids = [r["increment"] for r in incs4]
    stats = [max(1.0e-12, r["stationarity_r_plus_lam_inf_kN"]) for r in incs4]
    lpfs = [r["u2_top_mm"] / 0.12 for r in incs4]
    ax2.semilogy(inc_ids, stats, marker=".", color="#2b5c8f", linewidth=1.6, label="||r_d + lambda||_inf (kN)")
    ax2.axhline(1.0e-7, color="red", linestyle="--", linewidth=1.2, label="Strict KKT gate 1.0e-7 kN")
    ax2.set_xlabel("Continuous RIKS Increment Index")
    ax2.set_ylabel("Phase KKT Stationarity Residual (kN, log)")
    ax2.set_ylim(1.0e-11, 1.0e-5)
    ax2.grid(True, alpha=0.3)

    ax2r = ax2.twinx()
    ax2r.plot(inc_ids, lpfs, color="#e6550d", linestyle="-", linewidth=1.8, marker="o", markersize=2.5, label="Actual RIKS LPF (u2/0.12)")
    ax2r.set_ylabel("RIKS Load Proportionality Factor LPF (-)", color="#e6550d")
    ax2r.tick_params(axis="y", labelcolor="#e6550d")
    ax2r.set_ylim(0.00485, 0.00506)
    ax2.set_title("I4 RIKS (45 Incs): Exact KKT <= 9.39e-9 kN; LPF Stalled ~0.005")

    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, fontsize=7.8, loc="center right")

    fig.tight_layout()
    out1 = os.path.join(FIG_DIR, "fig_case3_stage_i3_i4_constrained_kkt_and_riks.png")
    fig.savefig(out1, dpi=180)
    plt.close(fig)
    return out1


def make_fig2():
    d45 = json.load(open(I45_JSON, "r", encoding="utf-8"))
    d7 = json.load(open(I7_JSON, "r", encoding="utf-8"))
    pairs = d45["i5_cutback_rollback"]["authentic_cutback_rollbacks"]
    ea = d7["energy_attribution_01_c50b_decomposition"]

    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=180)
    ax = axes[0]
    x = np.arange(len(pairs))
    rej = [p["rejected_max_h_trial"] * 1.0e3 for p in pairs]
    rest = [p["restored_max_h_committed"] * 1.0e3 for p in pairs]
    w = 0.38
    ax.bar(x - w / 2, rej, width=w, color="#d95f02", label="Rejected Attempt Max H_trial (x10^-3 MPa)")
    ax.bar(x + w / 2, rest, width=w, color="#1b9e77", label="LOP=1 Restored H_committed (x10^-3 MPa)")
    ax.set_xticks(x)
    ax.set_xticklabels(["Inc%d" % p["increment"] for p in pairs], fontsize=8)
    ax.set_xlabel("Real Abaqus Cutback Rollback Events (5 Cutback Incs, 9 Retries)")
    ax.set_ylabel("Max History Energy H (x 10^-3 kN/mm^2)")
    ax.set_title("I5 Cutback Rollback: Rejected Trial H Excursion Discarded")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8.0, loc="upper right")

    ax2 = axes[1]
    labels = [
        "W_ext\n(13 incs)", "-dE_el\n(release)", "R_mech\n(W - dE_el)",
        "4-Frame\nint(d_bar)", "01-Gap\n(sub-inc)", "dE_fr\n(fracture)", "Residual\n(OPEN)"
    ]
    vals = [
        ea["chronological_all_13_inc_w_ext_kNmm"],
        -ea["chronological_all_13_inc_de_el_kNmm"],
        ea["chronological_all_13_inc_r_mech_kNmm"],
        ea["saved_4_odb_frames_centroid_integral_r_mech_kNmm"],
        ea["total_01_discrepancy_kNmm"],
        ea["chronological_all_13_inc_de_fr_kNmm"],
        ea["chronological_all_13_inc_residual_kNmm"],
    ]
    cols = ["#377eb8", "#4daf4a", "#1b9e77", "#984ea3", "#ff7f00", "#a65628", "#e41a1c"]
    bars = ax2.bar(np.arange(len(labels)), vals, color=cols, edgecolor="black", linewidth=0.6)
    for b, v in zip(bars, vals):
        ax2.text(b.get_x() + b.get_width() / 2.0, v + 0.0012, "%.5f" % v, ha="center", va="bottom", fontsize=7.5)
    ax2.set_xticks(np.arange(len(labels)))
    ax2.set_xticklabels(labels, fontsize=7.8)
    ax2.set_ylabel("Energy / Work Increment (kN*mm)")
    ax2.set_ylim(0.0, 0.065)
    ax2.set_title("I7 C50_B Energy Decomposition & Frame Quadrature Audit (OPEN)")
    ax2.grid(True, axis="y", alpha=0.3)

    fig.tight_layout()
    out2 = os.path.join(FIG_DIR, "fig_case3_stage_i5_rollback_and_i7_energy.png")
    fig.savefig(out2, dpi=180)
    plt.close(fig)
    return out2


def main():
    os.makedirs(FIG_DIR, exist_ok=True)
    f1 = make_fig1()
    f2 = make_fig2()
    print("FIG1", f1, sha256_file(f1))
    print("FIG2", f2, sha256_file(f2))


if __name__ == "__main__":
    main()
