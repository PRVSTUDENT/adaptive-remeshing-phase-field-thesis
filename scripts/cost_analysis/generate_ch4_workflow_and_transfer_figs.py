# -*- coding: utf-8 -*-
"""
Generates compact, high-legibility schematic figures for Chapter 4:
  - docs/overleaf-thesis/figures/fig_ch4_workflow.pdf (Fig 4.1)
  - docs/overleaf-thesis/figures/fig_ch4_state_transfer.pdf (Fig 4.2)
Reduces dense implementation prose inside figures in favor of clean blocks and
larger print-scale typography; detailed SVARS slots reside in the Appendix.
"""
import pathlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
from matplotlib.colors import Normalize

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.5,
})

ROOT = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
OUT_DIR = ROOT / "docs" / "overleaf-thesis" / "figures"


def draw_box(ax, x, y, w, h, text, fc, ec, tc="#14283c", fs=10.5, fw="bold"):
    box = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.025",
        facecolor=fc, edgecolor=ec, linewidth=1.6, zorder=3
    )
    ax.add_patch(box)
    ax.text(x + w / 2.0, y + h / 2.0, text, ha="center", va="center",
            fontsize=fs, fontweight=fw, color=tc, zorder=4)


def make_fig41():
    fig = plt.figure(figsize=(13.6, 6.6), facecolor="white")

    # (a) Left column: six-stage cycle
    ax_a = fig.add_axes([0.02, 0.04, 0.48, 0.90])
    ax_a.set_xlim(0, 1); ax_a.set_ylim(0, 1); ax_a.axis("off")
    ax_a.text(0.42, 0.96, "(a) Incremental Cycle Procedure", ha="center", va="top",
              fontsize=13.0, fontweight="bold", color="#111111")

    stages = [
        ("1. Solve Current Mesh (Abaqus + UEL)", "#eef5fc", "#1565c0"),
        ("2. Extract Fields (d, H, R2, u2, tip)", "#edf7ed", "#2e7d32"),
        ("3. Evaluate Stop & Adaptive Triggers", "#fff5e6", "#ef6c00"),
        ("4. Generate Nonmatching Mesh (h_ref < l0/2)", "#f6eefb", "#7b1fa2"),
        ("5. Transfer (d, d_avg, H) + Write Deck", "#fdeef4", "#c2185b"),
        ("6. Step-1 Equilibrium Hold & Step-2 Advance", "#e8f6f8", "#00838f"),
    ]
    ys = np.linspace(0.82, 0.10, 6)
    bw, bh = 0.72, 0.088
    bx = 0.06
    for i, (label, fc, ec) in enumerate(stages):
        draw_box(ax_a, bx, ys[i] - bh / 2.0, bw, bh, label, fc, ec, fs=10.5)
        if i < len(stages) - 1:
            ax_a.annotate("", xy=(bx + bw / 2.0, ys[i + 1] + bh / 2.0 + 0.004),
                          xytext=(bx + bw / 2.0, ys[i] - bh / 2.0 - 0.004),
                          arrowprops=dict(arrowstyle="-|>", color="#2c3e50", lw=1.6))

    # Feedback loop arrow
    loop_x = 0.86
    ax_a.plot([bx + bw + 0.015, loop_x, loop_x], [ys[-1], ys[-1], ys[0]],
              color="#00838f", ls="--", lw=1.7)
    ax_a.annotate("", xy=(bx + bw + 0.015, ys[0]), xytext=(loop_x, ys[0]),
                  arrowprops=dict(arrowstyle="-|>", color="#00838f", lw=1.7, ls="--"))
    ax_a.text(loop_x + 0.045, 0.46, r"Next cycle ($k \to k+1$)", rotation=-90,
              ha="center", va="center", fontsize=11.0, fontweight="bold", color="#006978")

    # (b) Top right: Narrow-band topology
    ax_b = fig.add_axes([0.55, 0.50, 0.42, 0.44])
    ax_b.set_xlim(0, 1); ax_b.set_ylim(0, 1); ax_b.axis("off")
    ax_b.text(0.50, 0.99, "(b) Damage-Following Narrow Band", ha="center", va="top",
              fontsize=13.0, fontweight="bold", color="#111111")

    px0, py0, pw, ph = 0.22, 0.14, 0.56, 0.66
    ax_b.add_patch(Rectangle((px0, py0), pw, ph, facecolor="#f4f7fa", edgecolor="#263238", lw=1.5))
    for gx in np.linspace(px0, px0 + pw, 9):
        ax_b.plot([gx, gx], [py0, py0 + ph], color="#cfd8dc", lw=0.7)
    for gy in np.linspace(py0, py0 + ph, 9):
        ax_b.plot([px0, px0 + pw], [gy, gy], color="#cfd8dc", lw=0.7)

    by0, bh_b, bx1 = py0 + 0.44 * ph, 0.13 * ph, px0 + 0.70 * pw
    ax_b.add_patch(Rectangle((px0, by0), bx1 - px0, bh_b, facecolor="#ffe0b2", edgecolor="#ef6c00", lw=1.6, zorder=3))
    for gx in np.linspace(px0, bx1, 18):
        ax_b.plot([gx, gx], [by0, by0 + bh_b], color="#f57c00", lw=0.45, alpha=0.6, zorder=4)
    for gy in np.linspace(by0, by0 + bh_b, 4):
        ax_b.plot([px0, bx1], [gy, gy], color="#f57c00", lw=0.45, alpha=0.6, zorder=4)

    tip_x, tip_y = px0 + 0.54 * pw, by0 + 0.5 * bh_b
    ax_b.plot([px0, tip_x], [tip_y, tip_y], color="#b71c1c", lw=3.0, zorder=5)
    ax_b.scatter([tip_x], [tip_y], s=48, color="#b71c1c", zorder=6)

    ax_b.annotate(r"Coarse bulk ($h_{\mathrm{bg}}$)", xy=(px0 + 0.80 * pw, py0 + 0.80 * ph),
                  xytext=(0.56, 0.84), fontsize=10.2, fontweight="bold", color="#37474f",
                  bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#607d8b"),
                  arrowprops=dict(arrowstyle="-|>", color="#37474f", lw=1.3))
    ax_b.annotate(r"Crack tip $\mathbf{x}_{\mathrm{tip}}$", xy=(tip_x, tip_y),
                  xytext=(0.66, 0.60), fontsize=10.2, fontweight="bold", color="#b71c1c",
                  bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#c62828"),
                  arrowprops=dict(arrowstyle="-|>", color="#b71c1c", lw=1.3))
    ax_b.annotate(r"Refined band ($h_{\mathrm{ref}} < l_0/2$)", xy=(px0 + 0.30 * pw, by0),
                  xytext=(0.24, 0.03), fontsize=10.2, fontweight="bold", color="#e65100",
                  bbox=dict(boxstyle="round,pad=0.22", fc="#fff8e1", ec="#ef6c00"),
                  arrowprops=dict(arrowstyle="-|>", color="#ef6c00", lw=1.3))

    # (c) Bottom right: Modular boundary
    ax_c = fig.add_axes([0.55, 0.04, 0.42, 0.42])
    ax_c.set_xlim(0, 1); ax_c.set_ylim(0, 1); ax_c.axis("off")
    ax_c.text(0.50, 0.96, "(c) Separation of Responsibilities", ha="center", va="top",
              fontsize=13.0, fontweight="bold", color="#111111")
    draw_box(ax_c, 0.04, 0.53, 0.92, 0.32,
             "Fortran UEL / UMAT Module (f42_mixed_uel.for)\n"
             "Volumetric-deviatoric AT2 law, degradation $(1-\\bar{d})^2 + k$,\n"
             "3-layer element matrices, and internal energy output",
             "#f5f7f9", "#546e7a", fs=10.0, fw="normal")
    draw_box(ax_c, 0.04, 0.08, 0.92, 0.38,
             "External Python + Abaqus/CAE Driver\n"
             "Corridor sizing, slit-guarded $d$ & $H$ mapping to SVARS,\n"
             "Step-1 hold equilibrium (reconstructs $u$) & gate audits",
             "#f5f7f9", "#546e7a", fs=10.0, fw="normal")

    out = OUT_DIR / "fig_ch4_workflow.pdf"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("WROTE:", out)


def make_fig42():
    fig = plt.figure(figsize=(13.6, 6.2), facecolor="white")
    fig.suptitle("Nonmatching State Transfer & Fixed-Load Displacement Reconstruction",
                 fontsize=13.8, fontweight="bold", color="#14283c", y=0.97)

    # Bilinear damage field: (0,0)=0.70, (1,0)=0.60, (1,1)=0.80, (0,1)=0.90
    gx = np.linspace(0, 1, 100)
    gy = np.linspace(0, 1, 100)
    X, Y = np.meshgrid(gx, gy)
    Z = (0.70 * (1 - X) * (1 - Y) + 0.60 * X * (1 - Y) + 0.80 * X * Y + 0.90 * (1 - X) * Y)
    cmap = plt.get_cmap("turbo")
    norm = Normalize(vmin=0.0, vmax=1.0)

    panels = [
        ("(a) Donor Quad", 1, [(0, 0, "0.70"), (1, 0, "0.60"), (0, 1, "0.90"), (1, 1, "0.80")]),
        ("(b) Receiver 2x2", 2, [(0, 0, "0.70"), (0.5, 0, "0.65"), (1, 0, "0.60"), (0, 0.5, "0.80"), (0.5, 0.5, "0.75"), (1, 0.5, "0.70"), (0, 1, "0.90"), (0.5, 1, "0.85"), (1, 1, "0.80")]),
        ("(c) Receiver 3x3", 3, [(0, 0, "0.70"), (1, 0, "0.60"), (0, 1, "0.90"), (1, 1, "0.80"), (1/3, 2/3, "0.80"), (2/3, 1/3, "0.70")]),
    ]
    xs = [0.04, 0.33, 0.62]
    for x0, (title, nsub, pts) in zip(xs, panels):
        ax = fig.add_axes([x0, 0.42, 0.24, 0.44])
        ax.imshow(Z, origin="lower", extent=[0, 1, 0, 1], cmap=cmap, norm=norm)
        ax.add_patch(Rectangle((0, 0), 1, 1, fill=False, edgecolor="#14283c", lw=2.0))
        for k in range(1, nsub):
            t = k / float(nsub)
            ax.plot([t, t], [0, 1], color="white", lw=1.5)
            ax.plot([0, 1], [t, t], color="white", lw=1.5)
        for px in np.linspace(0, 1, nsub + 1):
            for py in np.linspace(0, 1, nsub + 1):
                ax.scatter([px], [py], s=26, color="#14283c", edgecolor="white", linewidth=0.8, zorder=5)
        for px, py, txt in pts:
            ox = 0.04 if px < 0.9 else 0.04
            oy = 0.045 if py > 0.1 else 0.035
            ax.text(px + ox, py + oy, txt, fontsize=9.2, fontweight="bold", color="#14283c",
                    bbox=dict(boxstyle="round,pad=0.14", fc="white", ec="none", alpha=0.88), zorder=6)
        ax.set_xlim(-0.08, 1.16); ax.set_ylim(-0.08, 1.15)
        ax.set_aspect("equal"); ax.axis("off")
        ax.set_title(title, fontsize=11.5, fontweight="bold", color="#14283c", pad=6)

    cax = fig.add_axes([0.90, 0.44, 0.018, 0.40])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm); sm.set_array([])
    cb = fig.colorbar(sm, cax=cax)
    cb.set_label(r"Phase-Field Damage $d$", fontsize=11.0, fontweight="bold")
    cb.set_ticks([0.0, 0.5, 1.0])

    # Bottom row: concise transfer + reconstruction schematic
    ax_d = fig.add_axes([0.03, 0.05, 0.94, 0.29])
    ax_d.set_xlim(-0.02, 1.02); ax_d.set_ylim(0, 1); ax_d.axis("off")
    draw_box(ax_d, 0.00, 0.12, 0.30, 0.74,
             "Slit-Guarded Mapping\n"
             "Interpolate $d$ and $H$ inside donor cells;\n"
             "separate notch flanks ($y = y_{\\mathrm{notch}}$)",
             "#eef5fc", "#1565c0", fs=10.0, fw="normal")
    ax_d.annotate("", xy=(0.345, 0.49), xytext=(0.312, 0.49),
                  arrowprops=dict(arrowstyle="-|>", color="#263238", lw=1.8))
    draw_box(ax_d, 0.35, 0.12, 0.28, 0.74,
             "Solution Card Initialization\n"
             "Write element $\\bar{d}$ and Gauss-point $H$\n"
             "via *INITIAL CONDITIONS, TYPE=SOLUTION",
             "#fff5e6", "#ef6c00", fs=10.0, fw="normal")
    ax_d.annotate("", xy=(0.675, 0.49), xytext=(0.642, 0.49),
                  arrowprops=dict(arrowstyle="-|>", color="#263238", lw=1.8))
    draw_box(ax_d, 0.68, 0.12, 0.31, 0.74,
             "Step-1 Displacement Reconstruction\n"
             "Hold $u_2 = u_2^{\\mathrm{hold}}$ (*STATIC); solve $K(\\bar{d})u = F$\n"
             "($u$ is not written directly to .inp for UELs)",
             "#e8f6f8", "#00838f", fs=10.0, fw="normal")

    out = OUT_DIR / "fig_ch4_state_transfer.pdf"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    print("WROTE:", out)


if __name__ == "__main__":
    make_fig41()
    make_fig42()
