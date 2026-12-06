# -*- coding: utf-8 -*-
"""
Generates Fig 4.7-style spatial damage-contour comparison figures (Pandey & Kumar style)
for Mode-I Cases 1, 2, and 5 strictly from authentic extracted ODB data in:
  results/validation/damage_odb_regen/case{1,2,5}_odb_damage_data.json.gz

Outputs:
  docs/overleaf-thesis/figures/fig_ch4_case1_damage_contours.png
  docs/overleaf-thesis/figures/fig_ch4_case2_damage_contours.png
  docs/overleaf-thesis/figures/fig_ch4_case5_damage_contours.png
"""
import gzip
import json
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
from matplotlib.colors import Normalize

ROOT = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
DATA_DIR = ROOT / "results" / "validation" / "damage_odb_regen"
OUT_DIR = ROOT / "docs" / "overleaf-thesis" / "figures"

CASE5_HOLES = [
    (0.15, 0.40, 0.10),
    (0.50, 0.55, 0.10),
    (0.85, 0.50, 0.10),
    (0.30, 0.60, 0.05),
    (0.70, 0.60, 0.05),
    (0.40, 0.35, 0.05),
    (0.65, 0.35, 0.05),
]


def load_case_data(case_num):
    p = DATA_DIR / ("case%d_odb_damage_data.json.gz" % case_num)
    with gzip.open(p, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def find_normal_frame(data, target_u2=None, inc=None, last=False):
    frames = data["normal_frames"]
    if last:
        return frames[-1]
    if inc is not None:
        for fr in frames:
            if fr.get("inc") == inc:
                return fr
    return min(frames, key=lambda fr: abs((fr["u2"] or 0.0) - target_u2))


def find_mc_frame(data, cycle, target_u2=None, sublabel_contains=None, last=False):
    for cyc_obj in data["mc_cycles"]:
        if cyc_obj["cycle"] == cycle:
            frames = cyc_obj["frames"]
            if last:
                return cyc_obj, frames[-1]
            if sublabel_contains is not None:
                for fr in frames:
                    if sublabel_contains in fr["sublabel"]:
                        return cyc_obj, fr
            fr = min(frames, key=lambda f: abs((f["u2"] or 0.0) - target_u2))
            return cyc_obj, fr
    raise KeyError("Cycle %d not found" % cycle)


def draw_plate_geometry(ax, case_num):
    ax.add_patch(Rectangle((0.0, 0.0), 1.0, 1.0, facecolor="#eef3f8", edgecolor="#1e3142", lw=1.6, zorder=0))
    if case_num in (1, 2):
        ax.plot([0.0, 0.5], [0.5, 0.5], color="#111111", lw=2.2, zorder=6)
    if case_num == 2:
        ax.add_patch(Circle((0.65, 0.65), 0.10, facecolor="white", edgecolor="#1e3142", lw=1.3, zorder=5))
    elif case_num == 5:
        for (hx, hy, hr) in CASE5_HOLES:
            ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="#1e3142", lw=1.1, zorder=5))
    ax.set_xlim(-0.03, 1.03)
    ax.set_ylim(-0.03, 1.03)
    ax.set_aspect("equal")
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.tick_params(labelsize=8.5)


def draw_locked_or_complete_placeholder(ax, case_num, message):
    ax.add_patch(Rectangle((0.0, 0.0), 1.0, 1.0, facecolor="#e9eef3", edgecolor="#7f8c8d", lw=1.4, zorder=0))
    if case_num in (1, 2):
        ax.plot([0.0, 0.5], [0.5, 0.5], color="#7f8c8d", lw=1.8, alpha=0.55, zorder=2)
    if case_num == 2:
        ax.add_patch(Circle((0.65, 0.65), 0.10, facecolor="#f4f7fa", edgecolor="#95a5a6", lw=1.1, zorder=2))
    elif case_num == 5:
        for (hx, hy, hr) in CASE5_HOLES:
            ax.add_patch(Circle((hx, hy), hr, facecolor="#f4f7fa", edgecolor="#95a5a6", lw=1.0, zorder=2))
    ax.text(
        0.5, 0.5, message,
        ha="center", va="center", fontsize=8.5, weight="bold", color="#7f1d1d",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#fdf2f2", edgecolor="#c0392b", alpha=0.92, lw=1.0),
        zorder=8,
    )
    ax.set_xlim(-0.03, 1.03)
    ax.set_ylim(-0.03, 1.03)
    ax.set_aspect("equal")
    ax.set_xticks([0.0, 0.5, 1.0])
    ax.set_yticks([0.0, 0.5, 1.0])
    ax.tick_params(labelsize=8.5)


def plot_damage_scatter(ax, cx, cy, num_phys, frame_data, cmap, norm):
    # Scale marker size gently with mesh density so fine bands and coarse background both render cleanly
    if num_phys >= 100000:
        bg_s, dmg_s = 0.25, 1.2
    elif num_phys >= 25000:
        bg_s, dmg_s = 0.6, 2.2
    elif num_phys >= 8000:
        bg_s, dmg_s = 1.1, 3.2
    else:
        bg_s, dmg_s = 2.2, 5.5

    ax.scatter(cx, cy, c="#d7e2ec", s=bg_s, marker="s", linewidths=0, rasterized=True, zorder=1)
    idx = frame_data["idx"]
    dvals = frame_data["d"]
    if idx:
        order = np.argsort(dvals)
        dx = np.array([cx[i] for i in idx])[order]
        dy = np.array([cy[i] for i in idx])[order]
        dv = np.array(dvals)[order]
        ax.scatter(dx, dy, c=dv, cmap=cmap, norm=norm, s=dmg_s, marker="s", linewidths=0, rasterized=True, zorder=3)


def render_case_figure(case_num, cols, suptitle, subtitle, row_a_label, row_b_label, out_png):
    data = load_case_data(case_num)
    n_cx = data["normal_mesh"]["cx"]
    n_cy = data["normal_mesh"]["cy"]
    n_phys = data["normal_mesh"]["num_phys_elements"]

    ncols = len(cols)
    fig = plt.figure(figsize=(16.8, 7.1), dpi=220, facecolor="white")
    fig.suptitle(suptitle, fontsize=13.0, weight="bold", color="#14283c", y=0.968)
    fig.text(0.5, 0.922, subtitle, ha="center", va="top", fontsize=9.8, color="#34495e")

    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)

    left_margin = 0.085
    right_margin = 0.088
    usable_w = 1.0 - left_margin - right_margin
    col_gap = 0.018
    panel_w = (usable_w - col_gap * (ncols - 1)) / float(ncols)
    panel_h = 0.315
    y_top = 0.505
    y_bot = 0.095

    for ci, col in enumerate(cols):
        x0 = left_margin + ci * (panel_w + col_gap)

        # Row (a): Standard Normal
        ax_t = fig.add_axes([x0, y_top, panel_w, panel_h])
        if col.get("normal_placeholder"):
            draw_locked_or_complete_placeholder(ax_t, case_num, col["normal_placeholder"])
        else:
            n_fr = col["normal_frame"]
            draw_plate_geometry(ax_t, case_num)
            plot_damage_scatter(ax_t, n_cx, n_cy, n_phys, n_fr, cmap, norm)
        ax_t.set_title(col["top_title"], fontsize=8.6, color="#14283c", pad=6)
        if ci == 0:
            ax_t.set_ylabel(row_a_label + "\ny (mm)", fontsize=9.2, weight="bold", color="#14283c")
        else:
            ax_t.set_yticklabels([])
        ax_t.set_xticklabels([])

        # Row (b): Incremental Adaptive
        ax_b = fig.add_axes([x0, y_bot, panel_w, panel_h])
        if col.get("mc_placeholder"):
            draw_locked_or_complete_placeholder(ax_b, case_num, col["mc_placeholder"])
        else:
            cyc_obj, m_fr = col["mc_pair"]
            draw_plate_geometry(ax_b, case_num)
            plot_damage_scatter(ax_b, cyc_obj["cx"], cyc_obj["cy"], cyc_obj["num_phys_elements"], m_fr, cmap, norm)
        ax_b.set_title(col["bot_title"], fontsize=8.6, color="#0f4c81", pad=6)
        ax_b.set_xlabel("x (mm)", fontsize=9.0)
        if ci == 0:
            ax_b.set_ylabel(row_b_label + "\ny (mm)", fontsize=9.2, weight="bold", color="#0f4c81")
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
    n1 = find_normal_frame(d, target_u2=0.005800)
    m1 = find_mc_frame(d, 0, last=True)
    n2 = find_normal_frame(d, target_u2=0.006258)
    m2 = find_mc_frame(d, 1, target_u2=0.006283)
    n3 = find_normal_frame(d, target_u2=0.006817)
    m3 = find_mc_frame(d, 1, last=True)
    n4 = find_normal_frame(d, target_u2=0.007819)
    m4 = find_mc_frame(d, 2, last=True)
    n5 = find_normal_frame(d, last=True)
    m5 = find_mc_frame(d, 4, last=True)

    pairs = [
        ("Initiation", n1, m1),
        ("Peak / Softening", n2, m2),
        ("Mid Propagation", n3, m3),
        ("Severing Band", n4, m4),
        ("Full Severance", n5, m5),
    ]
    cols = []
    for stage, nfr, (mcyc, mfr) in pairs:
        cols.append({
            "normal_frame": nfr,
            "mc_pair": (mcyc, mfr),
            "top_title": "%s\nJob 1425932 | Inc %d\n$u_2=%.4f$ mm, $RF_2=%.3f$ kN" % (
                stage, nfr["inc"], nfr["u2"], nfr["rf2"]
            ),
            "bot_title": "Job 1425933 | Cyc %d (%s el)\n$u_2=%.4f$ mm, $RF_2=%.3f$ kN" % (
                mcyc["cycle"], "{:,}".format(mcyc["num_phys_elements"]), mfr["u2"], mfr["rf2"]
            ),
        })
    render_case_figure(
        1, cols,
        "Case 1 Spatial Damage Evolution: Area-Refined Normal (Job 1425932) vs. Incremental Adaptive (Job 1425933)",
        "Mode-I edge-cracked plate ($1.0 \\times 1.0$ mm, $h_{\\mathrm{ref}}=0.0035$ mm in active band); 30,056 fixed elements vs. $2{,}906 \\to 9{,}721$ adaptive elements",
        "(a) Standard Normal\n(1425932, 30,056 el)",
        "(b) Proposed Adaptive\n(1425933, 2.9k$\\to$9.7k el)",
        OUT_DIR / "fig_ch4_case1_damage_contours.png",
    )


def build_case2():
    d = load_case_data(2)
    n1 = find_normal_frame(d, target_u2=0.005000)
    m1 = find_mc_frame(d, 0, last=True)
    n2 = find_normal_frame(d, target_u2=0.006039)
    m2 = find_mc_frame(d, 1, last=True)
    n3 = find_normal_frame(d, target_u2=0.007071)
    m3 = find_mc_frame(d, 2, last=True)
    n4 = find_normal_frame(d, last=True)
    m4 = find_mc_frame(d, 3, target_u2=0.007565)
    m5 = find_mc_frame(d, 4, last=True)

    cols = []
    specs = [
        ("Pre-Peak", n1, m1, None),
        ("Primary Growth", n2, m2, None),
        ("Void Approach", n3, m3, None),
        ("Normal Lock ($\\Delta t_{\\min}$)", n4, m4, None),
        ("Distal Severance", None, m5, "Solver Locked at\n$u_2=0.00755$ mm\n($\\Delta t_{\\min}$ exhausted)\nJob 1425934"),
    ]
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
        "Case 2 Spatial Damage Evolution: Area-Refined Normal (Job 1425934) vs. Incremental Adaptive (Job 1426087)",
        "Mode-I plate with off-axis hole $(0.65, 0.65)$ mm, $R=0.10$ mm; 33,085 fixed elements (*STATIC locked) vs. $2{,}906 \\to 11{,}990$ adaptive elements",
        "(a) Standard Normal\n(1425934, 33,085 el)",
        "(b) Proposed Adaptive\n(1426087, 2.9k$\\to$12.0k el)",
        OUT_DIR / "fig_ch4_case2_damage_contours.png",
    )


def build_case5():
    d = load_case_data(5)
    n1 = find_normal_frame(d, target_u2=0.005000)
    m1 = find_mc_frame(d, 0, last=True)
    n2 = find_normal_frame(d, target_u2=0.005512)
    m2 = find_mc_frame(d, 1, last=True)
    n3 = find_normal_frame(d, target_u2=0.006023)
    m3 = find_mc_frame(d, 2, last=True)
    n4 = find_normal_frame(d, target_u2=0.006525)
    m4 = find_mc_frame(d, 3, last=True)
    n5 = find_normal_frame(d, target_u2=0.007047)
    m5 = find_mc_frame(d, 4, last=True)

    pairs = [
        ("Pre-Peak", n1, m1),
        ("Void Localization", n2, m2),
        ("Peak / Onset", n3, m3),
        ("Upper-Path Coalescence", n4, m4),
        ("Full Span (5-Cycle End)", n5, m5),
    ]
    cols = []
    for stage, nfr, (mcyc, mfr) in pairs:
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
        "Case 5 Spatial Damage Evolution: Area-Refined Normal RIKS (Job 1425936) vs. Incremental Adaptive (Job 1425937)",
        "Seven-hole plate ($1.0 \\times 1.0$ mm, $h_{\\mathrm{ref}}=0.0035$ mm); 155,054 fixed elements (*STATIC, RIKS) vs. $2{,}566 \\to 15{,}708$ adaptive elements",
        "(a) Standard Normal RIKS\n(1425936, 155,054 el)",
        "(b) Proposed Adaptive\n(1425937, 2.6k$\\to$15.7k el)",
        OUT_DIR / "fig_ch4_case5_damage_contours.png",
    )


if __name__ == "__main__":
    build_case1()
    build_case2()
    build_case5()
