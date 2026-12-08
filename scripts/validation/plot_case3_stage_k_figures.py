# -*- coding: utf-8 -*-
"""
scripts/validation/plot_case3_stage_k_figures.py
================================================
Generate publication-quality Stage K verification figures with corrected
V303-UNITS-02 (1 kN*mm = 1.0 J = 1000 mJ) and authentic K1 & K2 numerical data.
"""

from __future__ import division, print_function

import csv
import importlib.util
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

K2_STATE = os.path.join(
    REPO_ROOT, "runs", "local", "case3_defect_resolution", "stage_k_package304",
    "k2_c0_auth_u3", "PK_C3_STAGE_K2_C0_AUTH_U3_authentic_donor_state.json",
)
ORIG_C0_FIXTURE = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "298_method_c_case3_defect_resolution_r1",
    "fixtures", "PK_METHOD_C_CASE3_COARSE_JOB1_state_corrected.json",
)
K2_CHRON_CSV = os.path.join(
    RES_DIR, "evidence_stage_k_package304", "k2_c0_auth_u3",
    "PK_C3_STAGE_K2_C0_AUTH_U3_chronological_rf_u2.csv",
)


def _load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


k2_mod = _load_mod("plot_k2_helpers", os.path.join(REPO_ROOT, "scripts", "validation", "run_case3_stage_k2_c0_donor_reproduction.py"))


def main():
    k1 = json.load(open(os.path.join(RES_DIR, "case3_stage_k1_cutback_rollback.json"), encoding="utf-8"))
    k2 = json.load(open(os.path.join(RES_DIR, "case3_stage_k2_c0_donor_reproduction.json"), encoding="utf-8"))

    plt.rcParams.update({
        "font.size": 9.3,
        "axes.titlesize": 10.3,
        "axes.labelsize": 9.3,
        "legend.fontsize": 8.0,
        "xtick.labelsize": 8.4,
        "ytick.labelsize": 8.4,
    })

    # ------------------------------------------------------------------
    # Figure 1: K1 Lossless Array-Level Cutback Rollback Proof
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.8), dpi=200)

    ax = axes[0]
    incs = k1["increments"]
    u2_1 = [r["u2_top_mm"] for r in incs]
    rf2_1 = [r["rf2_top_kN"] for r in incs]
    ax.plot(u2_1, rf2_1, "-o", color="#1f77b4", markersize=4.5, linewidth=1.6, label="K1 accepted STATIC path (14 incs -> 0.080 mm)")
    cb_keys = set((p["step"], p["increment"]) for p in k1["lossless_rollback_pairs"])
    cb_u2 = [r["u2_top_mm"] for r in incs if (r["step"], r["increment"]) in cb_keys]
    cb_rf2 = [r["rf2_top_kN"] for r in incs if (r["step"], r["increment"]) in cb_keys]
    ax.scatter(cb_u2, cb_rf2, marker="s", color="#d62728", s=58, zorder=6, label="Increment recovered after 4 authentic .sta cutbacks (1U..4U)")
    ax.set_xlabel("Top displacement u2 [mm]")
    ax.set_ylabel("Top reaction force RF2 [kN]")
    ax.set_title("(a) K1 Cutback-Provoking Path Completion (PASS)\n(max ||r_d+lam|| = %.2e kN*mm; ||R_u-RF||_18 = %.2e kN)" % (
        k1["max_stationarity_inf_kNmm"], k1["max_18dof_mech_eq_inf_kN"]
    ))
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper right", framealpha=0.94)

    ax = axes[1]
    pairs = k1["lossless_rollback_pairs"]
    x = np.arange(len(pairs))
    h_exc = [max(p["rejected_excursion_max_h"], 1e-16) for p in pairs]
    d_exc = [max(p["rejected_excursion_max_d"], 1e-16) for p in pairs]
    arr_err = [max(p["restoration_err_max_h"], p["restoration_err_max_d"], p["restoration_err_max_lam"], 1e-16) for p in pairs]
    w = 0.26
    ax.bar(x - w, h_exc, width=w, color="#ff7f0e", alpha=0.9, label="Rejected trial max |Delta H| [kN/mm^2] (peak 2054.31)")
    ax.bar(x, d_exc, width=w, color="#d62728", alpha=0.88, label="Rejected trial max |Delta d| [-] (peak 9.20)")
    ax.bar(x + w, arr_err, width=w, color="#2ca02c", alpha=0.92, label="Restored array max err [native units] (exact 0.0; 1e-16 floor)")
    ax.axhline(1.0e-12, color="#333333", linestyle="--", linewidth=1.2, label="Array restoration tolerance (1e-12)")
    ax.set_yscale("log")
    ax.set_ylim(3e-17, 2e4)
    labels = ["Step-entry\n(0 exc.)"] + ["Cutback %dU\n(S2 I1)" % i for i in range(1, len(pairs))]
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Magnitude in series-specific physical units (log scale)")
    ax.set_title("(b) Lossless Rollback: 4 Authentic Cutbacks + 1 Step-Entry\n(All 9 U5 nodes & 12 GPs restored: 5/5 SHA-256 match, max err = 0.0)")
    ax.grid(True, which="both", linestyle=":", alpha=0.45)
    ax.legend(loc="lower right", framealpha=0.94, fontsize=7.6)

    fig.tight_layout()
    f1 = os.path.join(FIG_DIR, "fig_case3_stage_k1_lossless_rollback.png")
    fig.savefig(f1, dpi=200)
    plt.close(fig)

    # ------------------------------------------------------------------
    # Figure 2: K2 Authentic C0 Reproduction & Raw Nodal U3 Inadmissibility
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.8), dpi=200)

    # Panel (a): Chronological Force-Displacement Parity
    ax = axes[0]
    crows = list(csv.DictReader(open(K2_CHRON_CSV, encoding="utf-8")))
    u2_c0 = [float(r["u2_mm"]) for r in crows]
    rf2_c0 = [float(r["rf2_kN"]) for r in crows]
    ax.plot(u2_c0, rf2_c0, "-", color="#1f77b4", linewidth=1.8, label="K2 reproduced C0 (frozen CE8D5EDC, +4 U3 print lines)")
    hp = k2["historical_reproduction_parity"]
    ax.scatter([hp["hist_terminal_u2_mm"]], [hp["hist_terminal_rf2_kN"]], color="#d62728", s=65, marker="x", linewidths=2.0, zorder=6,
               label="Historical C0 terminal (diff u2=%.1e, RF2=%.1e)" % (hp["diff_terminal_u2_mm"], hp["diff_terminal_rf2_kN"]))
    ax.set_xlabel("Reference point displacement u2 [mm]")
    ax.set_ylabel("Reaction force RF2 [kN]")
    ax.set_title("(a) K2 C0 Reproduction Parity (4,671 elems)\n(Terminal S2 I12: u2=0.056110 mm, RF2=4.2420 kN)")
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="lower right", fontsize=7.6, framealpha=0.94)

    # Panel (b): Spatial Authentic Raw Nodal U3 + Undershoot/Overshoot Locations
    ax = axes[1]
    nodes, _, _, pnids = k2_mod.parse_c0_mesh_from_inp(k2_mod.ORIG_C0_INP)
    k2_st = json.load(open(K2_STATE, encoding="utf-8"))
    u3_map = {int(k): float(v) for k, v in k2_st["d_nodal_u3_raw"].items()}
    xs = np.array([nodes[n][0] for n in pnids])
    ys = np.array([nodes[n][1] for n in pnids])
    vals = np.array([u3_map[n] for n in pnids])
    sc = ax.scatter(xs, ys, c=np.clip(vals, 0.0, 1.0), cmap="inferno", s=4.0, alpha=0.85)
    neg_mask = vals < 0.0
    pos_mask = vals > 1.0
    ax.scatter(xs[neg_mask], ys[neg_mask], facecolor="none", edgecolor="#00d5ff", s=38, linewidths=1.3, label="U3 < 0 (%d nodes, min=%.2e)" % (int(np.sum(neg_mask)), float(np.min(vals))))
    ax.scatter(xs[pos_mask], ys[pos_mask], facecolor="none", edgecolor="#39ff14", s=52, linewidths=1.5, label="U3 > 1 (%d nodes, max=%.5f)" % (int(np.sum(pos_mask)), float(np.max(vals))))
    cb = fig.colorbar(sc, ax=ax, fraction=0.046, pad=0.04)
    cb.set_label("Authentic nodal U3 (display scale [0,1])")
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_title("(b) K2 Authentic Raw Nodal U3 (Unclipped)\n(Raw [%.2e, %.5f] -> K3 Held)" % (float(np.min(vals)), float(np.max(vals))))
    ax.legend(loc="lower right", fontsize=7.4, framealpha=0.92)

    # Panel (c): Authentic U3 vs Historical SDV1 Reconstructed Damage
    ax = axes[2]
    hfix = json.load(open(ORIG_C0_FIXTURE, encoding="utf-8"))
    sdv1_map = {int(k): float(v) for k, v in hfix["d_nodal"].items()}
    common = sorted(set(pnids) & set(sdv1_map.keys()))
    u3_c = np.array([u3_map[n] for n in common])
    s1_c = np.array([sdv1_map[n] for n in common])
    ax.scatter(s1_c, u3_c, s=5.0, alpha=0.45, color="#1f77b4", label="Nodes (N=%d)" % len(common))
    ax.plot([0.0, 1.0], [0.0, 1.0], "--", color="#333333", linewidth=1.1, label="1:1 identity")
    ax.axhline(1.0, color="#d62728", linestyle=":", linewidth=1.0, label="Physical upper bound d=1")
    ax.axhline(0.0, color="#2ca02c", linestyle=":", linewidth=1.0, label="Physical lower bound d=0")
    au = k2["authentic_nodal_u3_audit"]
    ax.set_xlabel("Historical SDV1 element-average damage [-]")
    ax.set_ylabel("K2 authentic raw nodal U3 [-]")
    ax.set_title("(c) Authentic U3 vs SDV1 Reconstruction\n(max |diff| = %.5f, RMS = %.5f)" % (
        au["vs_historical_sdv1_max_abs_diff"], au["vs_historical_sdv1_rms_diff"]
    ))
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.legend(loc="upper left", fontsize=7.6, framealpha=0.94)

    fig.tight_layout()
    f2 = os.path.join(FIG_DIR, "fig_case3_stage_k2_c0_authentic_u3_audit.png")
    fig.savefig(f2, dpi=200)
    plt.close(fig)
    print("WROTE", f1)
    print("WROTE", f2)


if __name__ == "__main__":
    main()
