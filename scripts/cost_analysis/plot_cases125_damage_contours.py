# -*- coding: utf-8 -*-
"""
Generates Fig 4.7-style spatial damage-contour comparison figures (Pandey & Kumar style)
for Mode-I Cases 1, 2, and 5 strictly from authentic extracted ODB data in:
  results/validation/damage_odb_regen/case{1,2,5}_odb_damage_data.json.gz

Key properties (Task 3):
  - Panels in each column are matched by FRACTURE STAGE (crack-tip position / fraction
    of respective peak load), NOT forced to equal absolute displacement u2.
  - Damage fields are rendered as smooth continuous interpolated contours on a regular
    360 x 360 grid (using LinearTriInterpolator with hole-crossing triangles masked
    and cKDTree boundary-rim completion) rather than discrete point scatter.
  - Unified 0.0 - 1.0 colour scale and per-panel u2, RF2, Inc/Cycle, and job ID labels.

Outputs:
  docs/overleaf-thesis/figures/fig_ch4_case1_damage_contours.png
  docs/overleaf-thesis/figures/fig_ch4_case2_damage_contours.png
  docs/overleaf-thesis/figures/fig_ch4_case5_damage_contours.png
"""
import gzip
import json
import pathlib
import numpy as np
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.colors import Normalize
from matplotlib.tri import Triangulation, LinearTriInterpolator

ROOT = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
DATA_DIR = ROOT / "results" / "validation" / "damage_odb_regen"
OUT_DIR = ROOT / "docs" / "overleaf-thesis" / "figures"

CASE_HOLES = {
    1: [],
    2: [(0.65, 0.65, 0.10)],
    5: [
        (0.15, 0.40, 0.10),
        (0.50, 0.55, 0.10),
        (0.85, 0.50, 0.10),
        (0.30, 0.60, 0.05),
        (0.70, 0.60, 0.05),
        (0.40, 0.35, 0.05),
        (0.65, 0.35, 0.05),
    ],
}

GRID_N = 360
GX = np.linspace(0.0, 1.0, GRID_N)
GY = np.linspace(0.0, 1.0, GRID_N)
GXX, GYY = np.meshgrid(GX, GY)
LEVELS = np.linspace(0.0, 1.0, 65)


def load_case_data(case_num):
    p = DATA_DIR / ("case%d_odb_damage_data.json.gz" % case_num)
    with gzip.open(p, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def find_normal_frame(data, inc=None, target_u2=None, last=False):
    frames = data["normal_frames"]
    if last:
        return frames[-1]
    if inc is not None:
        for fr in frames:
            if fr.get("inc") == inc and fr.get("step", "Step-2") == "Step-2":
                return fr
        for fr in frames:
            if fr.get("inc") == inc:
                return fr
    return min(frames, key=lambda fr: abs((fr["u2"] or 0.0) - target_u2))


def find_mc_frame(data, cycle, inc=None, target_u2=None, last=False):
    for cyc_obj in data["mc_cycles"]:
        if cyc_obj["cycle"] == cycle:
            frames = cyc_obj["frames"]
            if last:
                return cyc_obj, frames[-1]
            if inc is not None:
                for fr in frames:
                    if fr.get("inc") == inc and "Step-1" not in fr.get("sublabel", ""):
                        return cyc_obj, fr
                for fr in frames:
                    if fr.get("inc") == inc:
                        return cyc_obj, fr
            fr = min(frames, key=lambda f: abs((f["u2"] or 0.0) - target_u2))
            return cyc_obj, fr
    raise KeyError("Cycle %d not found" % cycle)


class SmoothMeshInterpolator(object):
    """Caches Delaunay triangulation and cKDTree boundary-rim mapping for a mesh."""

    def __init__(self, cx, cy, holes):
        self.cx = np.asarray(cx, dtype=np.float64)
        self.cy = np.asarray(cy, dtype=np.float64)
        self.holes = holes
        self.tri = Triangulation(self.cx, self.cy)

        # Mask out triangles whose centroid falls inside any circular hole
        tris = self.tri.triangles
        tx = self.cx[tris].mean(axis=1)
        ty = self.cy[tris].mean(axis=1)
        mask = np.zeros(len(tris), dtype=bool)
        for (hx, hy, hr) in holes:
            mask |= ((tx - hx) ** 2 + (ty - hy) ** 2) < (hr + 1e-4) ** 2
        if np.any(mask):
            self.tri.set_mask(mask)

        # Precompute nearest centroid index for any outer-rim NaN fill
        self.tree = cKDTree(np.column_stack([self.cx, self.cy]))
        _, self.nn_idx = self.tree.query(np.column_stack([GXX.ravel(), GYY.ravel()]))
        self.nn_idx = self.nn_idx.reshape(GXX.shape)

        # Precompute hole interior mask on regular grid
        self.hole_grid_mask = np.zeros(GXX.shape, dtype=bool)
        for (hx, hy, hr) in holes:
            self.hole_grid_mask |= ((GXX - hx) ** 2 + (GYY - hy) ** 2) < (hr - 1e-4) ** 2

    def interpolate(self, frame_data):
        d_all = np.zeros(len(self.cx), dtype=np.float64)
        idx = frame_data["idx"]
        dvals = frame_data["d"]
        if idx:
            d_all[np.asarray(idx, dtype=np.int64)] = np.asarray(dvals, dtype=np.float64)
        interp = LinearTriInterpolator(self.tri, d_all)
        zz = np.asarray(interp(GXX, GYY), dtype=np.float64)
        nan_mask = np.isnan(zz)
        if np.any(nan_mask):
            zz[nan_mask] = d_all[self.nn_idx[nan_mask]]
        zz = np.clip(zz, 0.0, 1.0)
        if np.any(self.hole_grid_mask):
            zz = np.ma.masked_where(self.hole_grid_mask, zz)
        return zz


def draw_plate_overlay(ax, case_num):
    ax.add_patch(Rectangle((0.0, 0.0), 1.0, 1.0, facecolor="none", edgecolor="#1e3142", lw=1.6, zorder=6))
    if case_num in (1, 2):
        ax.plot([0.0, 0.5], [0.5, 0.5], color="white", lw=2.0, zorder=7)
        ax.plot([0.0, 0.5], [0.5, 0.5], color="#111111", lw=1.1, zorder=8)
    for (hx, hy, hr) in CASE_HOLES[case_num]:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="#1e3142", lw=1.2, zorder=7))
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_aspect("equal")
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.tick_params(labelsize=8.5)


def draw_locked_placeholder(ax, case_num, message):
    ax.add_patch(Rectangle((0.0, 0.0), 1.0, 1.0, facecolor="#e9eef3", edgecolor="#7f8c8d", lw=1.4, zorder=0))
    if case_num in (1, 2):
        ax.plot([0.0, 0.5], [0.5, 0.5], color="#7f8c8d", lw=1.8, alpha=0.55, zorder=2)
    for (hx, hy, hr) in CASE_HOLES[case_num]:
        ax.add_patch(Circle((hx, hy), hr, facecolor="#f4f7fa", edgecolor="#95a5a6", lw=1.1, zorder=2))
    ax.text(
        0.5, 0.5, message,
        ha="center", va="center", fontsize=8.4, weight="bold", color="#7f1d1d",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#fdf2f2", edgecolor="#c0392b", alpha=0.92, lw=1.0),
        zorder=8,
    )
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.02)
    ax.set_aspect("equal")
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.tick_params(labelsize=8.5)


def plot_smooth_contour(ax, interp_obj, frame_data, cmap, norm):
    zz = interp_obj.interpolate(frame_data)
    ax.contourf(
        GX, GY, zz, levels=LEVELS, cmap=cmap, norm=norm,
        extend="neither", antialiased=True, zorder=2,
    )


def render_case_figure(case_num, cols, suptitle, subtitle, row_a_label, row_b_label, out_png):
    data = load_case_data(case_num)
    holes = CASE_HOLES[case_num]
    norm_interp = SmoothMeshInterpolator(data["normal_mesh"]["cx"], data["normal_mesh"]["cy"], holes)
    mc_interps = {}
    for cyc_obj in data["mc_cycles"]:
        mc_interps[cyc_obj["cycle"]] = SmoothMeshInterpolator(cyc_obj["cx"], cyc_obj["cy"], holes)

    ncols = len(cols)
    fig = plt.figure(figsize=(16.8, 7.2), dpi=220, facecolor="white")
    fig.suptitle(suptitle, fontsize=12.8, weight="bold", color="#14283c", y=0.968)
    fig.text(0.5, 0.923, subtitle, ha="center", va="top", fontsize=9.5, color="#34495e")

    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)

    left_margin = 0.085
    right_margin = 0.088
    usable_w = 1.0 - left_margin - right_margin
    col_gap = 0.018
    panel_w = (usable_w - col_gap * (ncols - 1)) / float(ncols)
    panel_h = 0.312
    y_top = 0.502
    y_bot = 0.095

    for ci, col in enumerate(cols):
        x0 = left_margin + ci * (panel_w + col_gap)

        # Row (a): Standard Normal
        ax_t = fig.add_axes([x0, y_top, panel_w, panel_h])
        if col.get("normal_placeholder"):
            draw_locked_placeholder(ax_t, case_num, col["normal_placeholder"])
        else:
            plot_smooth_contour(ax_t, norm_interp, col["normal_frame"], cmap, norm)
            draw_plate_overlay(ax_t, case_num)
        ax_t.set_title(col["top_title"], fontsize=8.4, color="#14283c", pad=6)
        if ci == 0:
            ax_t.set_ylabel(row_a_label + "\ny (mm)", fontsize=9.1, weight="bold", color="#14283c")
        else:
            ax_t.set_yticklabels([])
        ax_t.set_xticklabels([])

        # Row (b): Incremental Adaptive
        ax_b = fig.add_axes([x0, y_bot, panel_w, panel_h])
        cyc_obj, m_fr = col["mc_pair"]
        plot_smooth_contour(ax_b, mc_interps[cyc_obj["cycle"]], m_fr, cmap, norm)
        draw_plate_overlay(ax_b, case_num)
        ax_b.set_title(col["bot_title"], fontsize=8.4, color="#0f4c81", pad=6)
        ax_b.set_xlabel("x (mm)", fontsize=9.0)
        if ci == 0:
            ax_b.set_ylabel(row_b_label + "\ny (mm)", fontsize=9.1, weight="bold", color="#0f4c81")
        else:
            ax_b.set_yticklabels([])

    cax = fig.add_axes([0.926, 0.125, 0.016, 0.675])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label(r"Phase-Field Damage $d$ (ODB SDV1)", fontsize=10.5, weight="bold", labelpad=8)
    cb.ax.tick_params(labelsize=9.0)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    print("WROTE:", out_png)


def build_case1():
    d = load_case_data(1)
    # Matched by fracture stage: Initiation -> Peak -> Mid-Propagation (~57% peak) -> Near-Severance (~30% peak) -> Full Severance
    stages = [
        ("Initiation ($d_{\\max}\\approx 0.5$)", find_normal_frame(d, inc=118), find_mc_frame(d, 1, inc=6)),
        ("Peak Load ($100\\%$ peak)", find_normal_frame(d, inc=134), find_mc_frame(d, 1, last=True)),
        ("Mid Propagation ($\\approx 57\\%$ peak)", find_normal_frame(d, inc=185), find_mc_frame(d, 3, inc=46)),
        ("Near Severance ($\\approx 30\\%$ peak)", find_normal_frame(d, inc=211), find_mc_frame(d, 4, inc=14)),
        ("Full Severance", find_normal_frame(d, last=True), find_mc_frame(d, 4, last=True)),
    ]
    cols = []
    for stage, nfr, (mcyc, mfr) in stages:
        cols.append({
            "normal_frame": nfr,
            "mc_pair": (mcyc, mfr),
            "top_title": "%s\nJob 1425932 | Inc %d\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                stage, nfr["inc"], nfr["u2"], nfr["rf2"]
            ),
            "bot_title": "Job 1425933 | Cyc %d (%s el)\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                mcyc["cycle"], "{:,}".format(mcyc["num_phys_elements"]), mfr["u2"], mfr["rf2"]
            ),
        })
    render_case_figure(
        1, cols,
        "Case 1 Spatial Damage Evolution (Matched by Fracture Stage): Area-Refined Normal (1425932) vs. Adaptive (1425933)",
        "Mode-I edge-cracked plate ($1.0 \\times 1.0$ mm, $h_{\\mathrm{ref}}=0.0035$ mm); panels matched by fracture stage (mesh sensitivity shifts peak $+8.04\\%$ and severance $u_2$)",
        "(a) Standard Normal\n(1425932, 30,056 el)",
        "(b) Proposed Adaptive\n(1425933, 2.9k$\\to$9.7k el)",
        OUT_DIR / "fig_ch4_case1_damage_contours.png",
    )


def build_case2():
    d = load_case_data(2)
    # Matched by fracture stage: Initiation -> Peak -> Hole Entry (~75-78% peak) -> Void Arrest / Normal Lock -> Distal Severance
    specs = [
        ("Initiation ($d_{\\max}\\approx 0.51$)", find_normal_frame(d, inc=15), find_mc_frame(d, 1, inc=17), None),
        ("Peak Load ($100\\%$ peak)", find_normal_frame(d, inc=29), find_mc_frame(d, 1, last=True), None),
        ("Hole Entry ($\\approx 75$\u2013$78\\%$ peak)", find_normal_frame(d, inc=59), find_mc_frame(d, 3, inc=10), None),
        ("Void Arrest / Normal Lock", find_normal_frame(d, last=True), find_mc_frame(d, 3, last=True), None),
        ("Distal Severance", None, find_mc_frame(d, 4, last=True), "Solver Locked at\n$u_2=0.00755$ mm\n($\\Delta t_{\\min}$ exhausted)\nJob 1425934"),
    ]
    cols = []
    for stage, nfr, (mcyc, mfr), ph in specs:
        if ph is None:
            top_title = "%s\nJob 1425934 | Inc %d\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                stage, nfr["inc"], nfr["u2"], nfr["rf2"]
            )
        else:
            top_title = "%s\nJob 1425934 | Locked\nNormal: N/A ($u_2>0.00755$ mm)" % stage
        cols.append({
            "normal_frame": nfr,
            "normal_placeholder": ph,
            "mc_pair": (mcyc, mfr),
            "top_title": top_title,
            "bot_title": "Job 1426087 | Cyc %d (%s el)\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                mcyc["cycle"], "{:,}".format(mcyc["num_phys_elements"]), mfr["u2"], mfr["rf2"]
            ),
        })
    render_case_figure(
        2, cols,
        "Case 2 Spatial Damage Evolution (Matched by Fracture Stage): Area-Refined Normal (1425934) vs. Adaptive (1426087)",
        "Mode-I plate with off-axis hole $(0.65, 0.65)$ mm, $R=0.10$ mm; panels matched by fracture stage (mesh sensitivity shifts peak $+12.1\\%$; 1425934 locks at $\\Delta t_{\\min}$)",
        "(a) Standard Normal\n(1425934, 33,085 el)",
        "(b) Proposed Adaptive\n(1426087, 2.9k$\\to$12.0k el)",
        OUT_DIR / "fig_ch4_case2_damage_contours.png",
    )


def build_case5():
    d = load_case_data(5)
    # Matched by fracture stage: Pre-Peak Localization -> Peak Load -> First Ligament Drop (~70% peak) -> Upper-Path Coalescence (~35% peak) -> Full Span (~17-19% peak)
    stages = [
        ("Pre-Peak ($\\approx 94$\u2013$95\\%$ peak)", find_normal_frame(d, inc=41), find_mc_frame(d, 1, last=True)),
        ("Peak Load ($100\\%$ peak)", find_normal_frame(d, inc=89), find_mc_frame(d, 2, last=True)),
        ("First Ligament ($\\approx 70\\%$ peak)", find_normal_frame(d, inc=117), find_mc_frame(d, 3, inc=21)),
        ("Upper Coalescence ($\\approx 35\\%$ peak)", find_normal_frame(d, inc=188), find_mc_frame(d, 3, last=True)),
        ("Full Span (5-Cycle Stage)", find_normal_frame(d, inc=245), find_mc_frame(d, 4, last=True)),
    ]
    cols = []
    for stage, nfr, (mcyc, mfr) in stages:
        cols.append({
            "normal_frame": nfr,
            "mc_pair": (mcyc, mfr),
            "top_title": "%s\nJob 1425936 | Inc %d\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                stage, nfr["inc"], nfr["u2"], nfr["rf2"]
            ),
            "bot_title": "Job 1425937 | Cyc %d (%s el)\n$u_2=%.5f$ mm, $RF_2=%.3f$ kN" % (
                mcyc["cycle"], "{:,}".format(mcyc["num_phys_elements"]), mfr["u2"], mfr["rf2"]
            ),
        })
    render_case_figure(
        5, cols,
        "Case 4 Spatial Damage Evolution (Matched by Fracture Stage): Area-Refined RIKS (1425936) vs. Adaptive (1425937)",
        "Seven-hole plate ($1.0 \\times 1.0$ mm, $h_{\\mathrm{ref}}=0.0035$ mm); panels matched by fracture stage (155,054 fixed RIKS vs. $2{,}566 \\to 15{,}708$ adaptive elements)",
        "(a) Standard Normal RIKS\n(1425936, 155,054 el)",
        "(b) Proposed Adaptive\n(1425937, 2.6k$\\to$15.7k el)",
        OUT_DIR / "fig_ch4_case5_damage_contours.png",
    )


if __name__ == "__main__":
    build_case1()
    build_case2()
    build_case5()
