# -*- coding: utf-8 -*-
"""Plot matched-scale Hold, Step 2, and Substep-3 budget candidate plus convergence/PDAS diagnostics."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v

PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
DIAG_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    raw = (PRIOR_EV / "hold_committed_snapshot_raw.txt").read_text(encoding="utf-8-sig")
    snap = json.loads(raw.split("JSON_BEGIN", 1)[1].split("JSON_END", 1)[0])
    hold_d = {int(n): float(x[1]) for n, x in snap["nodes"].items()}

    z2 = np.load(PRIOR_EV / "continuity_1427382_step_02.npz")
    step2_d = {int(n): float(d) for n, d in zip(z2["all_nids"], z2["d"])}

    z3 = np.load(DIAG_EV / "substep3_budget_1427382_candidate.npz")
    step3_d = {int(n): float(d) for n, d in zip(z3["all_nids"], z3["d"])}

    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    diag = json.loads((DIAG_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))

    m = v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
    elems = dict(m["quads"])
    elems.update(m["tris"])
    ids = list(elems)
    polys = [[m["nodes"][n] for n in elems[e]] for e in ids]

    fields = [hold_d, step2_d, step3_d]
    labels = [
        "Hold U2=0.04513614 mm\n(RF2=3.0368 kN, tip=14.3591 mm)",
        "Step 2 U2=0.04533614 mm\n(RF2=3.0421 kN, tip=14.4325 mm)",
        "Step 3 Cand. U2=0.04543614 mm\n(RF2=3.0390 kN, tip=14.5000 mm)",
    ]

    def draw(ax, label, field):
        vals = np.array([sum(field[n] for n in elems[e]) / len(elems[e]) for e in ids])
        col = PolyCollection(polys, array=vals, cmap="inferno", clim=(0.0, 1.0), edgecolors="none")
        ax.add_collection(col)
        ax.set(xlim=(11.0, 17.0), ylim=(68.0, 72.0), xlabel="x (mm)", ylabel="y (mm)", title=label)
        ax.set_aspect("equal")
        return col

    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.4), constrained_layout=True)
    for ax, label, field in zip(axes, labels, fields):
        col = draw(ax, label, field)
    fig.colorbar(col, ax=axes, label="Mean corner damage")
    fig.suptitle(
        "Case 3 (1427382) Substep-3 Budget Diagnostic: Hold vs Step 2 vs Converged Step-3 Candidate (41 corr, OUTCOME_A)"
    )
    fig.savefig(FIG_DIR / "fig_1427382_substep3_budget_comparison.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.0, 6.0), constrained_layout=True)
    col = draw(ax, labels[2].replace("\n", " "), step3_d)
    fig.colorbar(col, ax=ax, label="Mean corner damage")
    fig.savefig(FIG_DIR / "fig_1427382_substep3_budget_state_03.png", dpi=220)
    plt.close(fig)

    # Convergence and Load-Displacement / PDAS diagnostic figure
    iters = diag["iterations"]
    corr_idx = [row["accepted_corrections"] for row in iters]
    res_tot = [row["residual_inf"] for row in iters]
    res_mech = [row["mechanical_residual_inf"] for row in iters]
    res_phase = [row["phase_residual_inf"] for row in iters]
    res_comp = [row["complementarity_residual_inf"] for row in iters]
    act_lower = [row["active_lower"] for row in iters]

    u2_pts = [
        0.045136140991636375,
        prior["steps"][0]["target_u2_mm"],
        prior["steps"][1]["target_u2_mm"],
        diag["target_u2_mm"],
    ]
    rf2_pts = [
        3.0367920504152033,
        prior["steps"][0]["rf2_kN"],
        prior["steps"][1]["rf2_kN"],
        diag["rf2_kN"],
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.0), constrained_layout=True)
    ax1.semilogy(corr_idx, res_tot, "k-o", markersize=3.5, linewidth=1.8, label="Coupled ||r||_inf")
    ax1.semilogy(corr_idx, res_mech, "--", linewidth=1.2, label="Mechanical ||r_u||_inf")
    ax1.semilogy(corr_idx, res_phase, ":", linewidth=1.3, label="Phase ||r_d||_inf")
    ax1.semilogy(corr_idx, res_comp, "-.", linewidth=1.2, label="Complementarity ||phi||_inf")
    ax1.axhline(1.0e-12, color="green", linestyle="--", linewidth=1.0, label="Tolerance 1e-12")
    ax1.axvline(40, color="red", linestyle=":", linewidth=1.1, label="Old budget (40 corr)")
    ax1.set(
        xlabel="Accepted Newton corrections",
        ylabel="Infinity norm residual",
        title="Substep 3 Residual Replay (0-40) & Convergence (41)",
    )
    ax1.grid(True, which="both", alpha=0.3)
    ax1.legend(loc="lower left", fontsize=8)

    ax2.plot([u * 1000.0 for u in u2_pts], rf2_pts, "b-o", linewidth=1.8, markersize=6, label="RF2 (kN)")
    ax2.set(
        xlabel="Prescribed displacement U2 (um)",
        ylabel="Reaction force RF2 (kN)",
        title="Offline Substep Load-Displacement & PDAS Lower Active Set",
    )
    ax2.grid(True, alpha=0.3)
    ax2_r = ax2.twinx()
    ax2_r.plot(
        [u * 1000.0 for u in u2_pts],
        [1997, 1837, 1810, 1886],
        "r--s",
        linewidth=1.3,
        markersize=5,
        label="PDAS active_lower",
    )
    ax2_r.set_ylabel("PDAS active_lower nodes", color="r")
    lines1, labels1 = ax2.get_legend_handles_labels()
    lines2, labels2 = ax2_r.get_legend_handles_labels()
    ax2.legend(lines1 + lines2, labels1 + labels2, loc="center left", fontsize=8)

    fig.suptitle("Case 3 (1427382) Substep-3 Extended Budget Diagnostics (6.78e-13 @ 41 corr, 0 PBS)")
    fig.savefig(FIG_DIR / "fig_1427382_substep3_budget_convergence_and_pdas.png", dpi=180)
    plt.close(fig)
    print("PLOTS_WRITTEN_OK", len(act_lower))


if __name__ == "__main__":
    main()
