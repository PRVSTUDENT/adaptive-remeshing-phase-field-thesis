#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenerate Figure 4.8 (Case 3 spatial damage evolution) from verified extracted ODB data.

Source dataset:
  - Case 3 ODB sparse SDV1 extract from Jobs 1425269 (narrow-band normal) and 1425070 (Method C adaptive)
  - Verified against results/validation/cost_analysis_extended/case3_method_c_metrics.json

Fixes applied relative to the Dec 5 initial render:
  - Avoids rounding nonzero residual forces (< 0.1 kN) to 0.00 kN (displays 4 decimals, e.g., RF2 = 0.0017 kN)
  - Enlarges panel titles, locked-state callouts, axis labels, and colorbar typography for A4 \textwidth legibility
"""
import argparse
import gzip
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.patches import Circle, Rectangle

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
DEFAULT_C3_ODB_GZ = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\d88ecaeb-b136-418d-8457-b755a4321a47\scratch\case3_odb_comparison_data.json.gz"
)
METRICS_JSON = ROOT / "results" / "validation" / "cost_analysis_extended" / "case3_method_c_metrics.json"
OUT_PNG = ROOT / "docs" / "overleaf-thesis" / "figures" / "fig_ch4_case3_damage_contours.png"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11.0,
    "axes.labelsize": 11.5,
    "axes.titlesize": 11.0,
    "xtick.labelsize": 9.5,
    "ytick.labelsize": 9.5,
    "figure.titlesize": 13.5,
})


def fmt_rf2(val):
    """Format reaction force with sufficient precision so small residual loads never round to 0.00."""
    return f"{val:.4f}" if abs(val) < 0.1 else f"{val:.2f}"


def main():
    parser = argparse.ArgumentParser(description="Generate legible Case 3 damage contour figure (Fig. 4.8).")
    parser.add_argument("--data-gz", type=Path, default=DEFAULT_C3_ODB_GZ)
    parser.add_argument("--out-png", type=Path, default=OUT_PNG)
    args = parser.parse_args()

    metrics = json.loads(METRICS_JSON.read_text(encoding="utf-8"))
    with gzip.open(args.data_gz, "rb") as f:
        data = json.loads(f.read().decode("utf-8"))

    n_cx = np.array(data["normal_mesh"]["cx"])
    n_cy = np.array(data["normal_mesh"]["cy"])
    n_frames = data["normal_frames"]

    mc_lookup = {}
    for cyc in data["mc_cycles"]:
        for fr in cyc["frames"]:
            mc_lookup[(cyc["cycle"], fr["sublabel"])] = (
                np.array(cyc["cx"]),
                np.array(cyc["cy"]),
                cyc["num_phys_elements"],
                fr,
            )

    # Cross-check Cycle 60 terminal state against audited metrics JSON
    c60_fr = mc_lookup[(60, "Cycle 60 Terminal")][3]
    assert abs(c60_fr["rf2"] - metrics["terminal_rf2_kn"]) < 1e-6, "Cycle 60 RF2 mismatch"
    assert abs(c60_fr["u2"] - metrics["terminal_displacement_mm"]) < 1e-6, "Cycle 60 u2 mismatch"

    cols = [
        {
            "header": r"$u_2 = 0.0500$ mm" "\n(Initiation)",
            "norm": n_frames[0],
            "mc": mc_lookup[(0, "Cycle 0 Step-1 End")],
            "mc_tag": "Cycle 0",
        },
        {
            "header": r"$u_2 \approx 0.0562$ mm" "\n(Peak / Onset)",
            "norm": n_frames[7],
            "mc": mc_lookup[(0, "Cycle 0 Inc 13")],
            "mc_tag": "Cycle 0",
        },
        {
            "header": r"$u_2 \approx 0.0582$ mm" "\n(Fixed-Mesh Lock)",
            "norm": n_frames[11],
            "mc": mc_lookup[(1, "Cycle 1 Inc 140")],
            "mc_tag": "Cycle 1",
        },
        {
            "header": r"$u_2 = 0.1420$ mm" "\n(Void Arrest)",
            "norm": None,
            "norm_note": "Solver Locked\n$u_2=0.0582$ mm\n($\\Delta t_{\\min}$ limit)\n\n1425098 ODB:\npurged / missing",
            "mc": mc_lookup[(10, "Cycle 10 Terminal")],
            "mc_tag": "Cycle 10",
        },
        {
            "header": r"$u_2 = 0.2719$ mm" "\n(Severance)",
            "norm": None,
            "norm_note": "Solver Locked\n$u_2=0.0582$ mm\n(stalled)\n\n1425098 ODB:\npurged / missing",
            "mc": mc_lookup[(60, "Cycle 60 Terminal")],
            "mc_tag": "Cycle 60",
        },
    ]

    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)

    # Compact canvas aspect (~11.8 x 7.7 in) keeps rendered labels legible at thesis \textwidth (15.5 cm)
    fig, axes = plt.subplots(
        2, 5, figsize=(11.8, 7.8), dpi=240, facecolor="white",
        gridspec_kw={"hspace": 0.34, "wspace": 0.11, "left": 0.075, "right": 0.895, "top": 0.815, "bottom": 0.075},
    )

    def draw_plate(ax):
        ax.add_patch(Rectangle((0.0, 0.0), 65.0, 120.0, facecolor="#f1f5f9", edgecolor="#1e293b", lw=1.2, zorder=0))
        ax.plot([0.0, 10.0], [70.0, 70.0], color="#111111", lw=1.8, zorder=6)
        for (hx, hy, hr) in [(20.0, 20.0, 5.0), (20.0, 100.0, 5.0), (36.5, 51.0, 10.0)]:
            ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="#1e293b", lw=1.0, zorder=5))
        ax.set_xlim(-1.5, 66.5)
        ax.set_ylim(-1.5, 121.5)
        ax.set_aspect("equal")
        ax.set_xticks([0, 30, 60])
        ax.set_yticks([0, 40, 80, 120])
        ax.tick_params(labelsize=9.0)

    def scatter_sdv1(ax, cx, cy, fr):
        ax.scatter(cx, cy, c="#dbe4ee", s=0.45, marker="s", linewidths=0, rasterized=True, zorder=1)
        idx = fr["idx"]
        dv = np.array(fr["d"])
        if len(idx) > 0:
            order = np.argsort(dv)
            dx = cx[idx][order]
            dy = cy[idx][order]
            ax.scatter(dx, dy, c=dv[order], cmap=cmap, norm=norm, s=2.2, marker="s", linewidths=0, rasterized=True, zorder=3)

    for j, col in enumerate(cols):
        # Top row: Narrow-band fixed normal (Job 1425269)
        ax_t = axes[0, j]
        draw_plate(ax_t)
        if col["norm"] is not None:
            scatter_sdv1(ax_t, n_cx, n_cy, col["norm"])
            fr = col["norm"]
            ax_t.set_title(
                f"{col['header']}\n" + rf"$u_2={fr['u2']:.4f}$ mm" "\n" + rf"$\mathrm{{RF}}_2={fmt_rf2(fr['rf2'])}$ kN",
                fontsize=9.4, pad=5,
            )
        else:
            ax_t.add_patch(Rectangle((0.0, 0.0), 65.0, 120.0, facecolor="#e2e8f0", edgecolor="#64748b", lw=1.0, alpha=0.88, zorder=7))
            ax_t.text(32.5, 60.0, col["norm_note"], ha="center", va="center", fontsize=8.8, color="#7f1d1d", weight="bold", zorder=8)
            ax_t.set_title(f"{col['header']}\nFixed: N/A\n(Locked)", fontsize=9.4, color="#7f1d1d", pad=5)
        if j == 0:
            ax_t.set_ylabel("(a) Standard Normal\n(1425269, 26,431 el)\ny (mm)", fontsize=10.2, weight="bold")
        else:
            ax_t.set_yticklabels([])
        ax_t.set_xticklabels([])

        # Bottom row: Incremental adaptive (Job 1425070)
        ax_b = axes[1, j]
        draw_plate(ax_b)
        mcx, mcy, nel, mfr = col["mc"]
        scatter_sdv1(ax_b, mcx, mcy, mfr)
        ax_b.set_title(
            f"{col['mc_tag']} ({nel:,} el)\n" + rf"$u_2={mfr['u2']:.4f}$ mm" "\n" + rf"$\mathrm{{RF}}_2={fmt_rf2(mfr['rf2'])}$ kN",
            fontsize=9.4, pad=5,
        )
        ax_b.set_xlabel("x (mm)", fontsize=10.0)
        if j == 0:
            ax_b.set_ylabel("(b) Incremental Adaptive\n(1425070, 4.7k–26.6k el)\ny (mm)", fontsize=10.2, weight="bold")
        else:
            ax_b.set_yticklabels([])

    cax = fig.add_axes([0.912, 0.12, 0.018, 0.68])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label(r"Phase-Field Damage $d$ (ODB SDV1)", fontsize=11.0, weight="bold", labelpad=8)
    cb.set_ticks([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    cb.ax.tick_params(labelsize=9.5)

    fig.suptitle(
        "Case 3 Spatial Damage: Narrow-Band Fixed Normal (1425269) vs. Incremental Adaptive (1425070)\n"
        r"(Area-refined normal 1425098 ODB purged/missing; $h_{\mathrm{ref}} = 0.140$ mm in active bands)",
        fontsize=12.4, weight="bold", color="#0f172a", y=0.965,
    )

    args.out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out_png, dpi=240, facecolor="white", bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)
    print("WROTE:", args.out_png)


if __name__ == "__main__":
    main()
