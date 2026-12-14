"""PDF B (Short) figures: enlarged/annotated reuse of PDF A archived evidence.

Read-only inputs: coarse/C1 remote decks, C21/C22 decks+NPZs, S01 SDV/coords extracts,
metrics JSON, audited evolution NPZs. Outputs -> ../figures/short_*.{pdf,png}.
No new simulations. PDF A files are never overwritten (short_ prefix only).
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(BASE, "..", "..", ".."))
FIG = os.path.join(BASE, "figures")
INV = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation")
DATA = os.path.join(BASE, "data")
NET = "#1f4e79"
plt.rcParams.update({"font.size": 11, "axes.grid": True, "grid.alpha": 0.25,
                     "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, name + ".pdf"))
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=300)
    plt.close(fig)
    print("fig", name)


def parse_nodes(deck):
    nodes, mode = {}, None
    for line in open(deck, errors="replace"):
        s = line.strip()
        if s.startswith("*"):
            mode = "node" if s.upper().startswith("*NODE") else None
            continue
        if mode == "node":
            p = [x.strip() for x in s.split(",")]
            if len(p) >= 3 and p[0].isdigit():
                nodes[int(p[0])] = (float(p[1]), float(p[2]))
    return nodes


def parse_elems(deck, want_q, want_t):
    q, t, mode = {}, {}, None
    for line in open(deck, errors="replace"):
        s = line.strip()
        if s.startswith("*"):
            u = s.upper()
            mode = "q" if (u.startswith("*ELEMENT") and want_q in u) else ("t" if (u.startswith("*ELEMENT") and want_t in u) else None)
            continue
        if mode:
            p = [x.strip() for x in s.split(",")]
            if p and p[0].lstrip("-").isdigit():
                conn = [int(x) for x in p[1:] if x]
                (q if mode == "q" else t)[int(p[0])] = conn
    return q, t


def draw_panel(ax, nodes, q, t, dmap, title, vmin=0.0, vmax=1.0, cmap="inferno", annotate=False):
    polys_, vals = [], []
    for conn in (q, t):
        for eid, c in conn.items():
            if eid in dmap and all(n in nodes for n in c):
                polys_.append([nodes[n] for n in c]); vals.append(dmap[eid])
    pc = PolyCollection(polys_, closed=True, cmap=cmap, edgecolor="none", linewidths=0)
    pc.set_array(np.array(vals)); pc.set_clim(vmin, vmax)
    ax.add_collection(pc)
    ax.set_xlim(-1, 66); ax.set_ylim(-1, 121); ax.set_aspect("equal")
    ax.set_title(title, fontsize=12); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    if annotate:
        ax.annotate("initial notch\n(tip at x=10 mm)", (0.5, 70), xytext=(1, 82), fontsize=10, color="#c0392b",
                    arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.4))
        ax.annotate("central hole", (36.5, 51), xytext=(40, 30), fontsize=10, color="#1f4e79",
                    arrowprops=dict(arrowstyle="->", color="#1f4e79", lw=1.4))
        ax.annotate("remaining ligament\n(hole to right edge)", (55, 51), xytext=(38, 12), fontsize=10, color="#7a3b00",
                    arrowprops=dict(arrowstyle="->", color="#7a3b00", lw=1.4))
        ax.annotate("right boundary", (65, 51), xytext=(48, 68), fontsize=10, color="#111111", weight="bold",
                    arrowprops=dict(arrowstyle="->", color="#111111", lw=1.6))
        ax.plot([0, 10], [70, 70], color="white", lw=4, solid_capstyle="butt", zorder=5)
        ax.plot([0, 10], [70, 70], color="#c0392b", lw=2, solid_capstyle="butt", zorder=6)
    return pc


def load_c21_c22():
    a = np.load(os.path.join(INV, "case3_cycle21_authenticated_donor.npz"))
    b = np.load(os.path.join(INV, "case3_cycle22_donor_probe.npz"))
    deck = os.path.join(INV, "PK_METHOD_C_CASE3_CYCLE21.inp")
    nodes = parse_nodes(deck)
    q, t = parse_elems(deck, "TYPE=U1", "TYPE=U3")
    d21 = {int(e): float(v) for e, v in zip(a["q_eids"], a["dmean_q"])}
    d21.update({int(e): float(v) for e, v in zip(a["t_eids"], a["dmean_t"])})
    d22 = {int(e) - 53222: float(np.mean(gp)) for e, gp in zip(b["q_eids"], b["d_gp_quad"])}
    d22.update({int(e) - 53222: float(v) for e, v in zip(b["t_eids"], b["d_gp_tri"])})
    return nodes, q, t, d21, d22


def fig_geometry_short():
    deck = os.path.join(ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
    nodes = parse_nodes(deck)
    fig, ax = plt.subplots(figsize=(5.6, 6.8))
    xs = [p[0] for p in nodes.values()]; ys = [p[1] for p in nodes.values()]
    ax.scatter(xs, ys, s=2.0, color="#aaaaaa", linewidths=0)
    for cx, cy, r, lab, dx, dy in [(36.5, 51, 10, "central hole", 8, 8), (20, 20, 5, "lower pin\n(fixed)", 6, -2), (20, 100, 5, "upper pin\n(pulled up)", 6, 2)]:
        ax.add_patch(plt.Circle((cx, cy), r, fill=False, ec=NET, lw=2.0))
        ax.annotate(lab, (cx, cy), (cx + dx, cy + dy), fontsize=11, color=NET,
                    arrowprops=dict(arrowstyle="->", color=NET, lw=1.4))
    ax.plot([0, 10], [70, 70], color="#c0392b", lw=4, solid_capstyle="butt")
    ax.annotate("edge notch\n(tip x=10 mm)", (5, 70), (12, 84), fontsize=11, color="#c0392b",
                arrowprops=dict(arrowstyle="->", color="#c0392b", lw=1.5))
    ax.annotate("pull up\n(u2)", (20, 105), (30, 112), fontsize=11, color="#333333",
                arrowprops=dict(arrowstyle="->", color="#333333", lw=1.8))
    ax.set_xlim(-2, 67); ax.set_ylim(-2, 124); ax.set_aspect("equal")
    ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    ax.set_title("Case 3 plate: 65 x 120 mm, three holes and edge notch", fontsize=12)
    save(fig, "short_geometry")


def fig_c21_c22_annotated():
    nodes, q, t, d21, d22 = load_c21_c22()
    dd = {e: d22[e] - d21[e] for e in d21 if e in d22}
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 6.2))
    pc = draw_panel(axes[0], nodes, q, t, d21,
                    "End of Cycle 21 — crack almost across", annotate=True)
    draw_panel(axes[1], nodes, q, t, d22,
               "Cycle 22 hold — ligament reaches right edge", annotate=True)
    cax = fig.add_axes([0.92, 0.18, 0.014, 0.62])
    fig.colorbar(pc, cax=cax, label="damage (0 = intact, 1 = fully cracked)")
    save(fig, "short_c21_c22")
    fig2, ax2 = plt.subplots(figsize=(6.2, 6.8))
    pc2 = draw_panel(ax2, nodes, q, t, dd, "Damage change, Cycle 21 to Cycle 22\n(only a small spot at the right edge grows)",
                     vmin=-0.07, vmax=0.35, cmap="RdBu_r", annotate=True)
    cax2 = fig2.add_axes([0.92, 0.18, 0.016, 0.62])
    fig2.colorbar(pc2, cax=cax2, label="damage increase (red = grew)")
    save(fig2, "short_delta_hist")


def fig_s01_comparison():
    """Delta-d: historical (localised) vs S01 diagnostic (diffuse), same mesh/colour scale."""
    nodes, q, t, d21, d22 = load_c21_c22()
    dd_hist = {e: d22[e] - d21[e] for e in d21 if e in d22}
    # S01 element-mean SDV1 (CPE labels -> physical -53222), averaged over IPs
    sdv = {}
    path = os.path.join(INV, "forensics_v3", "S01_SDV.csv.txt")
    with open(path, encoding="utf-16", errors="replace") as f:
        header = f.readline().strip().split(",")
        i_el = header.index("element"); i_ip = header.index("ip"); i_sdv1 = header.index("SDV1")
        for line in f:
            p = line.rstrip("\n").split(",")
            if len(p) <= i_sdv1:
                continue
            try:
                eid = int(p[i_el]) - 53222; v = float(p[i_sdv1])
            except ValueError:
                continue
            sdv.setdefault(eid, []).append(v)
    ds01 = {e: float(np.mean(v)) for e, v in sdv.items()}
    dd_s01 = {e: ds01[e] - d21[e] for e in d21 if e in ds01}
    print(f"S01 mapped elements: {len(dd_s01)}; mean dd +{np.mean(list(dd_s01.values())):.4f}")
    fig, axes = plt.subplots(1, 2, figsize=(10.8, 6.2))
    for ax, dm, ttl in ((axes[0], dd_hist, "Historical Cycle 22\n(localised: right-edge bridge only)"),
                        (axes[1], dd_s01, "Later restart diagnostic (S01)\n(diffuse: damage grows almost everywhere)")):
        pc = draw_panel(ax, nodes, q, t, dm, ttl, vmin=-0.07, vmax=0.6, cmap="RdBu_r")
    cax = fig.add_axes([0.92, 0.18, 0.014, 0.62])
    fig.colorbar(pc, cax=cax, label="damage increase (common scale)")
    save(fig, "short_hist_vs_s01")


def fig_progression():
    fig, ax = plt.subplots(figsize=(7.4, 2.6))
    ax.axis("off")
    steps = [(0.05000, "transfer +\nre-equilibrate", True), (0.05025, "one forward\nincrement OK", True),
             (0.050375, "half increment\nFAILS", False), (0.05050, "full increment\nFAILS", False)]
    labels = ["0.05000 mm\ntransfer +\nre-equilibrate", "0.05025 mm\none forward\nincrement OK",
              "0.050375 mm\nhalf increment\nFAILS", "0.05050 mm\nfull increment\nFAILS"]
    xs = [0, 1, 2, 3]
    colors = ["#2e7d32", "#2e7d32", "#c0392b", "#c0392b"]
    marks = ["✓", "✓", "✗", "✗"]
    for x, (u, lab, ok) in zip(xs, steps):
        ax.add_patch(plt.Circle((x, 0.55), 0.30, fc=colors[xs.index(x)], ec="white", lw=2, zorder=3))
        ax.text(x, 0.55, marks[xs.index(x)], ha="center", va="center", fontsize=20, color="white", weight="bold", zorder=4)
        ax.annotate(labels[xs.index(x)], (x, 0.55), (x, 1.42), ha="center", fontsize=11,
                    arrowprops=dict(arrowstyle="->", color="#333333", lw=1.4))
    for x0, x1 in zip(xs[:-1], xs[1:]):
        ax.annotate("", (x0 + 0.32, 0.55), (x1 - 0.32, 0.55), arrowprops=dict(arrowstyle="-", color="#333333", lw=2))
    ax.text(2.5, 0.02, "Applied displacement u2  →    (✓ = accepted,  ✗ = fails damage convergence check)", ha="center", fontsize=11)
    ax.set_xlim(-0.6, 3.6); ax.set_ylim(-0.25, 1.75)
    save(fig, "short_progression")


if __name__ == "__main__":
    fig_geometry_short()
    fig_c21_c22_annotated()
    fig_s01_comparison()
    fig_progression()
    print("SHORT FIGS DONE")
