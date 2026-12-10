# -*- coding: utf-8 -*-
"""Plot sequential Hold->Step5 damage, full/local endpoint damage difference, and load/energy curves."""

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
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"


def _load_d(path):
    z = np.load(path)
    return {int(n): float(d) for n, d in zip(z["all_nids"], z["d"])}


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    raw = (PRIOR_EV / "hold_committed_snapshot_raw.txt").read_text(encoding="utf-8-sig")
    snap = json.loads(raw.split("JSON_BEGIN", 1)[1].split("JSON_END", 1)[0])
    hold_d = {int(n): float(x[1]) for n, x in snap["nodes"].items()}

    d3 = _load_d(STEP3_EV / "substep3_budget_1427382_candidate.npz")
    d4 = _load_d(S45_EV / "substep4_1427382_accepted.npz")
    d5 = _load_d(S45_EV / "substep5_1427382_accepted.npz")
    d1step = _load_d(PRIOR_EV / "damped_monolithic_1427382_candidate.npz")

    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    s3_diag = json.loads((STEP3_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    s45_diag = json.loads((S45_EV / "substeps4_5_1427382_continuation.json").read_text(encoding="utf-8"))
    cmp_res = json.loads((S45_EV / "endpoint_comparison_1427382.json").read_text(encoding="utf-8"))

    m = v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
    elems = dict(m["quads"])
    elems.update(m["tris"])
    ids = list(elems)
    polys = [[m["nodes"][n] for n in elems[e]] for e in ids]
    xs = [p[0] for p in m["nodes"].values()]
    ys = [p[1] for p in m["nodes"].values()]
    full_xlim = (min(xs), max(xs))
    full_ylim = (min(ys), max(ys))

    def draw_damage(ax, title, field, xlim=(11.0, 17.0), ylim=(68.0, 72.0)):
        vals = np.array([sum(field[n] for n in elems[e]) / len(elems[e]) for e in ids])
        col = PolyCollection(polys, array=vals, cmap="inferno", clim=(0.0, 1.0), edgecolors="none")
        ax.add_collection(col)
        ax.set(xlim=xlim, ylim=ylim, xlabel="x (mm)", ylabel="y (mm)", title=title)
        ax.set_aspect("equal")
        return col

    # 1. 2x2 Matched-scale Hold -> Step 3 -> Step 4 -> Step 5
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 8.2), constrained_layout=True)
    panels = [
        ("Hold U2=0.04513614 mm (RF2=3.0368 kN, tip=14.3591 mm)", hold_d),
        ("Step 3 U2=0.04543614 mm (RF2=3.0390 kN, tip=14.5000 mm)", d3),
        ("Step 4 U2=0.04553614 mm (RF2=3.0420 kN, tip=14.5338 mm)", d4),
        ("Step 5 U2=0.04563614 mm (RF2=3.0460 kN, tip=14.5338 mm)", d5),
    ]
    for ax, (title, field) in zip(axes.ravel(), panels):
        col = draw_damage(ax, title, field)
    fig.colorbar(col, ax=axes, label="Mean corner damage")
    fig.suptitle("Case 3 (1427382) Sequential Offline Continuation: Hold through Substep 5 (Matched Scale)")
    fig.savefig(FIG_DIR / "fig_1427382_substeps4_5_sequential_damage.png", dpi=180)
    plt.close(fig)

    # 2. Full-resolution Step 5 individual view
    fig, ax = plt.subplots(figsize=(8.0, 6.0), constrained_layout=True)
    col = draw_damage(ax, panels[-1][0], d5)
    fig.colorbar(col, ax=ax, label="Mean corner damage")
    fig.savefig(FIG_DIR / "fig_1427382_substeps4_5_state_05.png", dpi=220)
    plt.close(fig)

    # 3. Full-domain & localized endpoint damage difference (d_5step - d_1step)
    diff_vals = np.array([
        sum(d5[n] - d1step[n] for n in elems[e]) / len(elems[e]) for e in ids
    ])
    vlim = max(float(np.max(np.abs(diff_vals))), 1.0e-4)
    fig, (ax_full, ax_loc) = plt.subplots(1, 2, figsize=(13.0, 6.2), constrained_layout=True)
    col_f = PolyCollection(polys, array=diff_vals, cmap="RdBu_r", clim=(-vlim, vlim), edgecolors="none")
    ax_full.add_collection(col_f)
    ax_full.set(xlim=full_xlim, ylim=full_ylim, xlabel="x (mm)", ylabel="y (mm)", title="Full-Domain Damage Diff (5-step - 1-step)")
    ax_full.set_aspect("equal")

    col_l = PolyCollection(polys, array=diff_vals, cmap="RdBu_r", clim=(-vlim, vlim), edgecolors="none")
    ax_loc.add_collection(col_l)
    ax_loc.set(
        xlim=(11.0, 17.0),
        ylim=(68.0, 72.0),
        xlabel="x (mm)",
        ylabel="y (mm)",
        title="Crack-Tip Window Diff (max |dd_node|=%.4f, RMS=%.2e)"
        % (cmp_res["damage"]["max_abs_nodal_diff"], cmp_res["damage"]["vol_weighted_rms_diff_crack_window_11_17_68_72"]),
    )
    ax_loc.set_aspect("equal")
    fig.colorbar(col_l, ax=[ax_full, ax_loc], label="Element-mean damage difference (d_5step - d_1step)")
    fig.suptitle("Matched-Endpoint Comparison at U2=0.04563614 mm: 5-Step Sequential vs 1-Step Equilibrium")
    fig.savefig(FIG_DIR / "fig_1427382_substeps4_5_endpoint_damage_diff.png", dpi=180)
    plt.close(fig)

    # 4. Load-displacement / crack front & cumulative energy comparison
    u2_seq = [
        0.045136140991636375,
        prior["steps"][0]["target_u2_mm"],
        prior["steps"][1]["target_u2_mm"],
        s3_diag["target_u2_mm"],
        s45_diag["steps"][0]["target_u2_mm"],
        s45_diag["steps"][1]["target_u2_mm"],
    ]
    u2_um = [u * 1000.0 for u in u2_seq]
    rf2_seq = [
        3.0367920504152033,
        prior["steps"][0]["rf2_kN"],
        prior["steps"][1]["rf2_kN"],
        s3_diag["rf2_kN"],
        s45_diag["steps"][0]["rf2_kN"],
        s45_diag["steps"][1]["rf2_kN"],
    ]
    tip_seq = [
        14.359099375,
        prior["steps"][0]["front_after_mm"],
        prior["steps"][1]["front_after_mm"],
        s3_diag["front_after_mm"],
        s45_diag["steps"][0]["front_after_mm"],
        s45_diag["steps"][1]["front_after_mm"],
    ]
    e_el_0 = 0.06853453707491125
    e_fr_0 = 0.013774044825678573
    e_tot_0 = 0.08230858190058982
    w_cum = [0.0]
    for w_i in [
        prior["steps"][0]["signed_rp_work_kNmm"],
        prior["steps"][1]["signed_rp_work_kNmm"],
        s3_diag["signed_rp_work_kNmm"],
        s45_diag["steps"][0]["signed_rp_work_kNmm"],
        s45_diag["steps"][1]["signed_rp_work_kNmm"],
    ]:
        w_cum.append(w_cum[-1] + w_i)
    de_tot_cum = [
        0.0,
        prior["steps"][0]["seven_residuals"]["e_total_kNmm"] - e_tot_0,
        prior["steps"][1]["seven_residuals"]["e_total_kNmm"] - e_tot_0,
        s3_diag["e_total_kNmm"] - e_tot_0,
        s45_diag["steps"][0]["e_total_kNmm"] - e_tot_0,
        s45_diag["steps"][1]["e_total_kNmm"] - e_tot_0,
    ]
    de_el_cum = [
        0.0,
        prior["steps"][0]["seven_residuals"]["e_elas_kNmm"] - e_el_0,
        prior["steps"][1]["seven_residuals"]["e_elas_kNmm"] - e_el_0,
        s3_diag["e_elas_kNmm"] - e_el_0,
        s45_diag["steps"][0]["e_elas_kNmm"] - e_el_0,
        s45_diag["steps"][1]["e_elas_kNmm"] - e_el_0,
    ]
    de_fr_cum = [
        0.0,
        prior["steps"][0]["seven_residuals"]["e_frac_kNmm"] - e_fr_0,
        prior["steps"][1]["seven_residuals"]["e_frac_kNmm"] - e_fr_0,
        s3_diag["e_frac_kNmm"] - e_fr_0,
        s45_diag["steps"][0]["e_frac_kNmm"] - e_fr_0,
        s45_diag["steps"][1]["e_frac_kNmm"] - e_fr_0,
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.0), constrained_layout=True)
    ax1.plot(u2_um, rf2_seq, "b-o", linewidth=1.8, markersize=5.5, label="5-step RF2 (kN)")
    ax1.plot([u2_um[-1]], [cmp_res["reaction"]["single_step_rf2_kN"]], "b*", markersize=11, label="1-step RF2 (3.0469 kN)")
    ax1.set(xlabel="Prescribed displacement U2 (um)", ylabel="Reaction force RF2 (kN)", title="Reaction Force & Crack Front (Hold to Step 5)")
    ax1.grid(True, alpha=0.3)
    ax1_r = ax1.twinx()
    ax1_r.plot(u2_um, tip_seq, "r--s", linewidth=1.4, markersize=5, label="5-step tip_x (mm)")
    ax1_r.plot([u2_um[-1]], [cmp_res["connected_front"]["single_step_tip_x_mm"]], "rx", markersize=9, markeredgewidth=2, label="1-step tip_x (14.5338 mm)")
    ax1_r.set_ylabel("Connected front tip x (mm)", color="r")
    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax1_r.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="upper left", fontsize=8)

    ax2.plot(u2_um, [x * 1000.0 for x in w_cum], "k-o", linewidth=1.8, markersize=5, label="Cumulative W_RP (uJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_tot_cum], "g--s", linewidth=1.5, markersize=4.5, label="Cumulative dE_tot (uJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_el_cum], "b-.^", linewidth=1.3, markersize=4.5, label="Cumulative dE_elas (uJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_fr_cum], "m:d", linewidth=1.5, markersize=4.5, label="Cumulative dE_frac (uJ)")
    ax2.plot([u2_um[-1]], [cmp_res["energy"]["single_step_rp_work_kNmm"] * 1000.0], "k*", markersize=10, label="1-step W_RP")
    ax2.set(xlabel="Prescribed displacement U2 (um)", ylabel="Cumulative work / energy change (uJ = 1e-3 kNmm)", title="Work & Energy Evolution vs 1-Step Endpoint")
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper left", fontsize=8)

    fig.suptitle("Case 3 (1427382) Five-Substep Offline Continuation Summary & Endpoint Parity (OUTCOME_A)")
    fig.savefig(FIG_DIR / "fig_1427382_substeps4_5_load_disp_and_energy.png", dpi=180)
    plt.close(fig)
    print("SUBSTEPS_4_5_PLOTS_OK")


if __name__ == "__main__":
    main()
