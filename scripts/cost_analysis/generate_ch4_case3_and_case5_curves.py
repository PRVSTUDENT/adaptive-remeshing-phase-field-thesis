# -*- coding: utf-8 -*-
"""
Regenerates Chapter 4 load-displacement/cost figures for Cases 3 and 5 from
committed bundles so line colors, linestyles, method names, and |R2| labels match
fig_ch4_cases12_rf_curves.pdf consistently across the entire chapter:
  - Fixed *STATIC:               #526575 dotted (:)
  - Fixed *STATIC, RIKS:         #c0392b dash-dot (-.)
  - Incremental Adaptive (main): #0f4c81 solid (-)
  - Incremental Adaptive (var.): #e67e22 dashed (--)
"""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.0,
    "axes.labelsize": 10.8,
    "axes.titlesize": 11.6,
    "xtick.labelsize": 9.4,
    "ytick.labelsize": 9.4,
    "legend.fontsize": 8.4,
    "figure.titlesize": 13.0,
    "grid.alpha": 0.35,
})

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
C3_BUNDLE = ROOT / "results/validation/post_meeting_dec2/case3_sensitivity_w15_vs_w10_bundle.json"
C5_BUNDLE = ROOT / "results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json"
OUT_C3 = ROOT / "docs/overleaf-thesis/figures/fig_ch4_case3_sensitivity.pdf"
OUT_C5 = ROOT / "docs/overleaf-thesis/figures/fig_ch4_case4_riks_comparison.pdf"


def make_case3():
    c3 = json.loads(C3_BUNDLE.read_text(encoding="utf-8"))
    w10 = c3["w10_baseline_1425070"]
    w15 = c3["w15_sensitivity_1425369_plus_1425778"]

    fig = plt.figure(figsize=(14.4, 9.8), facecolor="white")
    gs = GridSpec(2, 2, hspace=0.32, wspace=0.22, left=0.065, right=0.98, top=0.90, bottom=0.07)
    fig.suptitle(
        "Case 3 Two-Setting Band-Width Sensitivity: $w_{\\mathrm{half}} = 1.0$ mm (1425070) vs. $1.5$ mm (1425369 + 1425778)",
        weight="bold", color="#14283c"
    )

    pts10 = np.array(w10["rf_curve_points"])
    pts15 = np.array(w15["rf_curve_points"])

    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(pts10[:, 0], pts10[:, 1], color="#0f4c81", lw=2.0,
             label="Adaptive $w_{\\mathrm{half}}=1.0$ mm (1425070)")
    ax1.plot(pts15[:, 0], pts15[:, 1], color="#e67e22", lw=1.7, ls="--",
             label="Adaptive $w_{\\mathrm{half}}=1.5$ mm (1425369+1425778)")
    ax1.scatter([0.07005], [4.1289], color="#526575", marker="X", s=64, zorder=6,
                label="Fixed *STATIC 1425098 lock ($u_2=0.0701$ mm)")
    ax1.axvline(0.258518, color="#7f8c8d", ls=":", lw=1.3,
                label="C27 resume boundary ($u_2=0.2585$ mm)")
    ax1.set_xlim(0.0, 0.295); ax1.set_ylim(-0.05, 4.65)
    ax1.set_xlabel(r"Displacement $u_2$ (mm)", weight="bold")
    ax1.set_ylabel(r"Reaction Force Magnitude $|R_2|$ (kN)", weight="bold")
    ax1.set_title("(a) Load-Displacement Response", weight="bold")
    ax1.grid(True); ax1.legend(loc="upper right", framealpha=0.93)

    ax2 = fig.add_subplot(gs[0, 1])
    cyc_ids = [r["cycle"] for r in w10["per_cycle_metrics"]]
    el10 = [r["physical_elements"] / 1000.0 for r in w10["per_cycle_metrics"]]
    el15 = [r["physical_elements"] / 1000.0 for r in w15["per_cycle_metrics"]]
    ax2.plot(cyc_ids, el10, color="#0f4c81", lw=1.9, marker="o", markersize=2.5,
             label="Adaptive $w_{\\mathrm{half}}=1.0$ mm (peak 26,611)")
    ax2.plot(cyc_ids, el15, color="#e67e22", lw=1.9, ls="--", marker="s", markersize=2.5,
             label="Adaptive $w_{\\mathrm{half}}=1.5$ mm (peak 30,522)")
    ax2.axvline(27.5, color="#7f8c8d", ls=":", lw=1.3,
                label="Cycle 28 resume ($x_{\\max}=65.0$ mm snap)")
    ax2.set_xlim(-1, 61); ax2.set_ylim(0, 34.5)
    ax2.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax2.set_ylabel(r"Physical Elements ($\times 10^3$)", weight="bold")
    ax2.set_title("(b) Adaptive Mesh Size (+14.7% Peak Elements)", weight="bold")
    ax2.grid(True); ax2.legend(loc="lower right", framealpha=0.93)

    ax3 = fig.add_subplot(gs[1, 0])
    tx10 = [r["tip_x_mm"] for r in w10["per_cycle_metrics"]]
    tx15 = [r["tip_x_mm"] for r in w15["per_cycle_metrics"]]
    ax3.plot(cyc_ids, tx10, color="#0f4c81", lw=2.0, label="$w_{\\mathrm{half}}=1.0$ mm (edge at C22)")
    ax3.plot(cyc_ids, tx15, color="#e67e22", lw=1.9, ls="--", label="$w_{\\mathrm{half}}=1.5$ mm (edge at C29)")
    ax3.axhline(46.5, color="#27ae60", ls="-.", lw=1.2, alpha=0.85, label="Central hole far edge ($x=46.5$ mm)")
    ax3.axhline(65.0, color="#34495e", ls=":", lw=1.2, alpha=0.85, label="Right plate edge ($x=65.0$ mm)")
    ax3.set_xlim(-1, 61); ax3.set_ylim(8, 68)
    ax3.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax3.set_ylabel(r"Crack Tip $x_{\mathrm{tip}}$ (mm)", weight="bold")
    ax3.set_title("(c) Crack-Tip Position vs. Cycle", weight="bold")
    ax3.grid(True); ax3.legend(loc="lower right", framealpha=0.93)

    ax4 = fig.add_subplot(gs[1, 1])
    cum10 = np.cumsum([r["wall_time_s"] for r in w10["per_cycle_metrics"]]) / 3600.0
    cum15 = np.cumsum([r["wall_time_s"] for r in w15["per_cycle_metrics"]]) / 3600.0
    ax4.plot(cyc_ids, cum10, color="#0f4c81", lw=2.1,
             label="$w_{\\mathrm{half}}=1.0$ mm: 72,944 s solver (20.26 h)")
    ax4.plot(cyc_ids, cum15, color="#e67e22", lw=2.0, ls="--",
             label="$w_{\\mathrm{half}}=1.5$ mm: 179,029 s solver (49.73 h)")
    ax4.axvline(13.0, color="#7f8c8d", ls=":", lw=1.3, label="Void plateau cleared (Cycle 13)")
    ax4.set_xlim(-1, 61); ax4.set_ylim(0, 54)
    ax4.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax4.set_ylabel("Cumulative Solver Wall Time (h)", weight="bold")
    ax4.set_title(r"(d) Cumulative Solver Wall Time ($2.45\times$ Ratio)", weight="bold")
    ax4.grid(True); ax4.legend(loc="lower right", framealpha=0.93)

    fig.savefig(OUT_C3)
    plt.close(fig)
    print("WROTE:", OUT_C3)


def make_case5():
    c5 = json.loads(C5_BUNDLE.read_text(encoding="utf-8"))
    riks = c5["case5_normal_riks_1425705"]
    stat = c5["case5_normal_static_1425228"]
    mc = c5["case5_method_c_1425158"]

    arr_r = np.array([[0.0, 0.0]] + riks["dat"]["points"])
    arr_s = np.array([[0.0, 0.0]] + stat["dat"]["points"])
    arr_mc = np.array(mc["rf_curve_points"])

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.4), facecolor="white")
    fig.suptitle(
        "Case 4 Seven-Hole Plate: Fixed Baselines vs. 5-Cycle Geometry-Prescribed Corridor Adaptive Run",
        weight="bold", color="#14283c", y=0.98
    )

    ax1.plot(arr_s[:, 0], arr_s[:, 1], color="#526575", lw=2.0, ls=":",
             label="Fixed *STATIC 1425228 (stalled $dt_{\\min}$, $u_2=0.00583$ mm)")
    ax1.plot(arr_r[:, 0], arr_r[:, 1], color="#c0392b", lw=1.9, ls="-.",
             label="Fixed *STATIC, RIKS 1425705 (severed, 28,601 s solver)")
    ax1.plot(arr_mc[:, 0], arr_mc[:, 1], color="#0f4c81", lw=2.0, ls="-",
             label="Adaptive corridor 1425158 (5 cyc, 80.9% drop, 791.3 s solver)")
    ax1.scatter([riks["dat"]["peak_u2_mm"]], [riks["dat"]["peak_rf2_kn"]], color="#c0392b", s=34, zorder=6)
    ax1.scatter([riks["dat"]["terminal_u2_mm"]], [riks["dat"]["terminal_rf2_kn"]], color="#c0392b", marker="D", s=38, zorder=6)
    ax1.set_xlim(0.0, 0.0108); ax1.set_ylim(-0.03, 0.98)
    ax1.set_xlabel(r"Displacement $u_2$ (mm)", weight="bold")
    ax1.set_ylabel(r"Reaction Force Magnitude $|R_2|$ (kN)", weight="bold")
    ax1.set_title("(a) Load-Displacement Response", weight="bold")
    ax1.grid(True); ax1.legend(loc="upper right", framealpha=0.93)

    labels = ["Fixed *STATIC\n1425228 (partial)", "Fixed RIKS\n1425705 (severed)", "Adaptive Corridor\n1425158 (5 cyc)"]
    walls = [5011.0 / 60.0, 28601.0 / 60.0, 791.3 / 60.0]
    elems_k = [155.054, 155.054, 15.708]
    x = np.arange(len(labels)); w = 0.36
    b1 = ax2.bar(x - w / 2, walls, width=w, color=["#526575", "#c0392b", "#0f4c81"], label="Solver Wall Time (min)")
    ax2_r = ax2.twinx()
    b2 = ax2_r.bar(x + w / 2, elems_k, width=w, color=["#d5dbdb", "#f5b7b1", "#aed6f1"], edgecolor="#34495e", lw=0.7,
                   label=r"Peak Physical Elements ($\times 10^3$)")
    ax2.set_xticks(x); ax2.set_xticklabels(labels, fontsize=9.2, weight="bold")
    ax2.set_ylabel("Solver Wall Time (min)", weight="bold", color="#14283c")
    ax2_r.set_ylabel(r"Peak Physical Elements ($\times 10^3$)", weight="bold", color="#34495e")
    ax2.set_ylim(0, 560); ax2_r.set_ylim(0, 185)
    ax2.set_title("(b) Unequal-Endpoint Solver Time & Mesh Size", weight="bold")
    ax2.grid(True, axis="y")
    h1, l1 = ax2.get_legend_handles_labels(); h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", framealpha=0.93)
    for bar, val in zip(b1, walls):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 10, f"{val:.1f} m", ha="center", va="bottom", fontsize=8.6, weight="bold")
    for bar, val in zip(b2, elems_k):
        ax2_r.text(bar.get_x() + bar.get_width() / 2, val + 3, f"{val:.1f} k", ha="center", va="bottom", fontsize=8.6, weight="bold")

    fig.subplots_adjust(left=0.06, right=0.93, top=0.86, bottom=0.14, wspace=0.25)
    fig.savefig(OUT_C5)
    plt.close(fig)
    print("WROTE:", OUT_C5)


if __name__ == "__main__":
    make_case3()
    make_case5()
