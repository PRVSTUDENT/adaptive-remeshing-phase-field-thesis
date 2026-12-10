# -*- coding: utf-8 -*-
"""
Generate corrected-unit revision figure:
  results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy_r1.png
fixing the unit typo (1e-3 kN*mm = 1 mJ, NOT uJ) while preserving the original
fig_1427382_substeps4_5_load_disp_and_energy.png untouched.
"""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parents[2]
PRIOR_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_n3_early_r1_solve"
STEP3_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substep3_budget_diag"
S45_EV = REPO_ROOT / "results" / "validation" / "evidence_stage_n3_1427382_substeps4_5"
FIG_DIR = REPO_ROOT / "results" / "figures" / "method_c_case3_n3_res"
OUT_FIG = FIG_DIR / "fig_1427382_substeps4_5_load_disp_and_energy_r1.png"


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    prior = json.loads((PRIOR_EV / "continuity_1427382_five_substeps.json").read_text(encoding="utf-8"))
    s3_diag = json.loads((STEP3_EV / "substep3_budget_1427382_diagnostic.json").read_text(encoding="utf-8"))
    s45_diag = json.loads((S45_EV / "substeps4_5_1427382_continuation.json").read_text(encoding="utf-8"))
    cmp_res = json.loads((S45_EV / "endpoint_comparison_1427382.json").read_text(encoding="utf-8"))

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

    ax2.plot(u2_um, [x * 1000.0 for x in w_cum], "k-o", linewidth=1.8, markersize=5, label="Cumulative W_RP (mJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_tot_cum], "g--s", linewidth=1.5, markersize=4.5, label="Cumulative dE_tot (mJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_el_cum], "b-.^", linewidth=1.3, markersize=4.5, label="Cumulative dE_elas (mJ)")
    ax2.plot(u2_um, [x * 1000.0 for x in de_fr_cum], "m:d", linewidth=1.5, markersize=4.5, label="Cumulative dE_frac (mJ)")
    ax2.plot([u2_um[-1]], [cmp_res["energy"]["single_step_rp_work_kNmm"] * 1000.0], "k*", markersize=10, label="1-step W_RP (mJ)")
    ax2.set(xlabel="Prescribed displacement U2 (um)", ylabel="Cumulative work / energy change (mJ = 1e-3 kN*mm)", title="Work & Energy Evolution vs 1-Step Endpoint (Corrected mJ Units)")
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper left", fontsize=8)

    fig.suptitle("Case 3 (1427382) Five-Substep Offline Continuation Summary & Endpoint Parity (r1: mJ Units)")
    fig.savefig(OUT_FIG, dpi=180)
    plt.close(fig)
    print("R1_PLOT_OK", OUT_FIG)


if __name__ == "__main__":
    main()
