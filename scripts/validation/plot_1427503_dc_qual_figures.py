# -*- coding: utf-8 -*-
"""
Generate matched-scale production mesh/damage comparison, individual full-resolution
terminal view, and load-displacement / energy-balance figures for Case 3 Option-A
SOLVE job 1427503.mmaster02.
"""

from __future__ import division, print_function

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import hashlib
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

from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v  # noqa: E402

INP_DC = (
    REPO_ROOT
    / "models"
    / "pandey_kumar_mode1"
    / "312_method_c_case3_n2_n3_hpc"
    / "n3_early_r1_dc_qual"
    / "PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp"
)
EV_1427503 = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427503_dc_qual_solve"
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def _sha256_upper(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def _elem_means(elems, ids, field_by_nid):
    return np.array([sum(field_by_nid[n] for n in elems[e]) / len(elems[e]) for e in ids], dtype=np.float64)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    audit = json.loads((EV_1427503 / "production_1427503_scientific_audit.json").read_text(encoding="utf-8"))
    z_prod = np.load(EV_1427503 / "production_1427503_states_compact.npz")
    z_s5 = np.load(S45_EV / "substep5_1427382_accepted.npz")

    nids = [int(n) for n in z_prod["all_nids"]]
    d_hold = {n: float(val) for n, val in zip(nids, z_prod["d_hold"])}
    d_term = {n: float(val) for n, val in zip(nids, z_prod["d_term"])}
    d_s5 = {int(n): float(val) for n, val in zip(z_s5["all_nids"], z_s5["d"])}

    m = v.sl.parse_case3_mesh_and_sets_from_inp(str(INP_DC))
    elems = dict(m["quads"])
    elems.update(m["tris"])
    ids = list(elems)
    polys = [[m["nodes"][n] for n in elems[e]] for e in ids]

    def draw_poly(ax, title, vals, cmap, clim, colorbar_label=None):
        col = PolyCollection(polys, array=vals, cmap=cmap, clim=clim, edgecolors="none")
        ax.add_collection(col)
        ax.set(xlim=(11.0, 17.0), ylim=(68.0, 72.0), xlabel="x (mm)", ylabel="y (mm)", title=title)
        ax.set_aspect("equal")
        if colorbar_label is not None:
            plt.colorbar(col, ax=ax, label=colorbar_label, shrink=0.88)
        return col

    vals_hold = _elem_means(elems, ids, d_hold)
    vals_term = _elem_means(elems, ids, d_term)
    diff_by_nid = {n: d_term[n] - d_s5[n] for n in nids}
    vals_diff = _elem_means(elems, ids, diff_by_nid)
    max_abs_elem_diff = float(np.max(np.abs(vals_diff)))
    max_abs_nodal_diff = float(max(abs(val) for val in diff_by_nid.values()))

    # 1. Full-resolution individual terminal damage view
    fig1_path = FIG_DIR / "fig_1427503_production_state_terminal.png"
    fig, ax = plt.subplots(figsize=(8.8, 5.8), constrained_layout=True)
    draw_poly(
        ax,
        "1427503 Production Terminal (Step-2 Inc 11)\nU2=0.045636 mm, RF2=3.0460 kN, tip=14.5338 mm",
        vals_term,
        cmap="inferno",
        clim=(0.0, 1.0),
        colorbar_label="Element mean damage d",
    )
    ax.title.set_fontsize(10.5)
    ax.plot([14.359099375], [audit["increments"][0]["tip_y_mm"]], "co", ms=6, label="Hold tip (14.3591 mm)")
    ax.plot([14.5337866375], [audit["increments"][-1]["tip_y_mm"]], "g*", ms=9, label="Terminal tip (14.5338 mm)")
    ax.legend(loc="lower right", fontsize=8.5, framealpha=0.9)
    fig.savefig(fig1_path, dpi=220)
    plt.close(fig)

    # 2. Matched-scale 3-panel before/after/difference comparison
    fig2_path = FIG_DIR / "fig_1427503_production_damage_comparison.png"
    fig, axes = plt.subplots(1, 3, figsize=(17.2, 5.0), constrained_layout=True)
    col_h = draw_poly(
        axes[0],
        "A) Hold (Step-1 Inc 1)\nU2=0.04514 mm, RF2=3.0368 kN, tip=14.359 mm",
        vals_hold,
        cmap="inferno",
        clim=(0.0, 1.0),
    )
    axes[0].title.set_fontsize(9.5)
    col_t = draw_poly(
        axes[1],
        "B) Production Terminal (Step-2 Inc 11)\nU2=0.04564 mm, RF2=3.0460 kN, tip=14.534 mm",
        vals_term,
        cmap="inferno",
        clim=(0.0, 1.0),
    )
    axes[1].title.set_fontsize(9.5)
    fig.colorbar(col_t, ax=axes[:2], label="Element mean damage d", shrink=0.88)
    dlim = max(1.0e-4, 1.05 * max_abs_elem_diff)
    draw_poly(
        axes[2],
        "C) Endpoint Diff (d_Abq - d_5step)\nMax nodal |dd|=%.3e (gate <= 2.00e-2)" % max_abs_nodal_diff,
        vals_diff,
        cmap="coolwarm",
        clim=(-dlim, dlim),
        colorbar_label="Element mean (d_Abq - d_5step)",
    )
    axes[2].title.set_fontsize(9.5)
    fig.suptitle("Case 3 Option-A Production Abaqus *STATIC (1427503.mmaster02) vs Offline 5-Substep Reference", fontsize=11.5)
    fig.savefig(fig2_path, dpi=200)
    plt.close(fig)

    # 3. Load-Displacement & Energy Trajectory Comparison
    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    s3_diag = json.loads((STEP3_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    s45_diag = json.loads((S45_EV / "substeps4_5_1427382_continuation.json").read_text(encoding="utf-8"))

    off_u2_um = [
        0.045136140991636375 * 1000.0,
        prior["steps"][0]["target_u2_mm"] * 1000.0,
        prior["steps"][1]["target_u2_mm"] * 1000.0,
        s3_diag["target_u2_mm"] * 1000.0,
        s45_diag["steps"][0]["target_u2_mm"] * 1000.0,
        s45_diag["steps"][1]["target_u2_mm"] * 1000.0,
    ]
    off_rf2 = [
        3.0367920504152033,
        prior["steps"][0]["rf2_kN"],
        prior["steps"][1]["rf2_kN"],
        s3_diag["rf2_kN"],
        s45_diag["steps"][0]["rf2_kN"],
        s45_diag["steps"][1]["rf2_kN"],
    ]
    e0 = audit["reference_comparisons"]["Hold"]["e_total_ref_kNmm"]
    off_w_mJ = [0.0]
    for wi in [
        prior["steps"][0]["signed_rp_work_kNmm"],
        prior["steps"][1]["signed_rp_work_kNmm"],
        s3_diag["signed_rp_work_kNmm"],
        s45_diag["steps"][0]["signed_rp_work_kNmm"],
        s45_diag["steps"][1]["signed_rp_work_kNmm"],
    ]:
        off_w_mJ.append(off_w_mJ[-1] + wi * 1000.0)
    off_detot_mJ = [
        0.0,
        (prior["steps"][0]["seven_residuals"]["e_total_kNmm"] - e0) * 1000.0,
        (prior["steps"][1]["seven_residuals"]["e_total_kNmm"] - e0) * 1000.0,
        (s3_diag["e_total_kNmm"] - e0) * 1000.0,
        (s45_diag["steps"][0]["e_total_kNmm"] - e0) * 1000.0,
        (s45_diag["steps"][1]["e_total_kNmm"] - e0) * 1000.0,
    ]

    abq_incs = audit["increments"]
    abq_u2_um = [r["u2_total_mm"] * 1000.0 for r in abq_incs]
    abq_rf2 = [r["rf2_recon_kN"] for r in abq_incs]
    abq_w_mJ = [r["cum_signed_rp_work_kNmm"] * 1000.0 for r in abq_incs]
    abq_detot_mJ = [r["cum_de_total_kNmm"] * 1000.0 for r in abq_incs]

    fig3_path = FIG_DIR / "fig_1427503_production_vs_offline_curves.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.2), constrained_layout=True)

    ax1.plot(abq_u2_um, abq_rf2, "-o", color="#1f77b4", lw=2.0, ms=5.5, label="Abaqus 1427503 (*STATIC, 12 incs, 1 cutback)")
    ax1.plot(off_u2_um, off_rf2, "--s", color="#d62728", lw=1.6, ms=6.0, mfc="none", mew=1.6, label="Offline 5-substep equilibrated reference")
    ss = audit["single_step_damped_comparison"]
    ax1.plot([45.63614099], [ss["rf2_ref_kN"]], "^", color="#2ca02c", ms=8.0, label="Offline 1-step damped candidate")
    ax1.annotate("Inc 3 cutback\n(t=0.45..0.55 softening)", xy=(45.411, 3.03875), xytext=(45.325, 3.0368),
                 arrowprops=dict(arrowstyle="->", color="0.35"), fontsize=8.2)
    ax1.set(
        xlabel="Total RP displacement U2 (um)",
        ylabel="Reaction force RF2 (kN)",
        title="Load-Displacement Response (Hold -> +0.50 um)",
    )
    ax1.grid(True, alpha=0.3)
    ax1.legend(loc="upper left", fontsize=8.2)

    ax2.plot(abq_u2_um, abq_w_mJ, "-o", color="#1f77b4", lw=2.0, ms=5.0, label="Abq 1427503 Cum. RP Work W_ext (mJ)")
    ax2.plot(abq_u2_um, abq_detot_mJ, "-d", color="#ff7f0e", lw=2.0, ms=5.0, label="Abq 1427503 Cum. dE_total (mJ)")
    ax2.plot(off_u2_um, off_w_mJ, "--s", color="#2ca02c", lw=1.5, ms=5.5, mfc="none", label="Offline 5-substep W_ext (mJ)")
    ax2.plot(off_u2_um, off_detot_mJ, ":^", color="#9467bd", lw=1.6, ms=5.5, mfc="none", label="Offline 5-substep dE_total (mJ)")
    ax2.set(
        xlabel="Total RP displacement U2 (um)",
        ylabel="Cumulative incremental energy from Hold (mJ = 1e-3 kN*mm)",
        title="Work-Energy Consistency (Defect = -0.0168 mJ, -1.094%)",
    )
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper left", fontsize=8.0)
    fig.suptitle("Case 3 (1427503.mmaster02) Production Displacement Control vs Offline Reference Trajectories", fontsize=12)
    fig.savefig(fig3_path, dpi=200)
    plt.close(fig)

    manifest = {
        "job_id": "1427503.mmaster02",
        "images": [
            {
                "id": "FIG_1427503_TERM",
                "state": "Step-2-Advance Inc 11 (t=1.0, U2=0.04563614 mm)",
                "repository_path": str(fig1_path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "sha256": _sha256_upper(fig1_path),
            },
            {
                "id": "FIG_1427503_COMPARE",
                "state": "Hold (1,1) vs Production Terminal (2,11) vs Difference (d_Abq - d_5step)",
                "repository_path": str(fig2_path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "sha256": _sha256_upper(fig2_path),
            },
            {
                "id": "FIG_1427503_CURVES",
                "state": "Load-Displacement and Cumulative Work-Energy Comparison (12 Abaqus Incs vs 5 Offline Substeps)",
                "repository_path": str(fig3_path.relative_to(REPO_ROOT)).replace("\\", "/"),
                "sha256": _sha256_upper(fig3_path),
            },
        ],
    }
    (EV_1427503 / "image_manifest_1427503_dc_qual_solve.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
