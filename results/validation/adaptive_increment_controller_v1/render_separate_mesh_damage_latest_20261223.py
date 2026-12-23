#!/usr/bin/env python3
"""Render separate mesh-only and damage-only (no mesh edges) images for latest C4/C3/C2 frames."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
here = ROOT / "results/validation/adaptive_increment_controller_v1"
outdir = here / "separate_frames_20261223"
outdir.mkdir(parents=True, exist_ok=True)

FRAMES = [
    ("C4", 30, "cycle30_att01_h0_r1",
     here / "autonomous_driver_v1_evidence/case4_real_v21disc4l0_r2/attempts/cycle30_att01_h0_r1/mesh_damage_snapshot.json",
     (0.0, 1.0, 0.0, 1.0), []),
    ("C3", 16, "cycle16_att01_h0",
     here / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle16_att01_h0/mesh_damage_snapshot.json",
     (0.0, 65.0, 0.0, 120.0), [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]),
    ("C2", 19, "cycle19_att01_h0_r1",
     here / "autonomous_driver_v1_evidence/case2_real_v21disc4l0_r2/attempts/cycle19_att01_h0_r1/mesh_damage_snapshot.json",
     (0.0, 1.0, 0.0, 1.0), [(0.65, 0.65, 0.1)]),
]


def figsize_for(bounds):
    w = bounds[1] - bounds[0]; h = bounds[3] - bounds[2]
    aspect = h / w
    if abs(aspect - 1.0) < 0.2:
        return (7.2, 7.2)
    return (6.8, 6.8 * min(aspect, 1.9))


def render_case(case, cyc, attempt, snap_path, bounds, holes):
    s = json.loads(snap_path.read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s["d_node"]}
    polys, dvals = [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
    for t in s["tris"]:
        ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids])
        dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
    tip = s.get("tip_xy_mm") or [None, None]
    title = f"{case} cycle {cyc} ({attempt})"
    # 1) mesh-only
    fig, ax = plt.subplots(figsize=figsize_for(bounds), dpi=180)
    pc = PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.16, antialiased=True)
    ax.add_collection(pc)
    for hx, hy, hr in holes:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{title} — mesh only ({len(polys)} elements)", fontsize=11)
    for sp in ax.spines.values():
        sp.set_linewidth(0.8)
    fig.tight_layout()
    mesh_path = outdir / f"{case}_cycle{cyc}_mesh_only.png"
    fig.savefig(mesh_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    # 2) damage-only contour, no mesh edges
    fig, ax = plt.subplots(figsize=figsize_for(bounds), dpi=180)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis",
                        norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0.0,
                        antialiased=False)
    ax.add_collection(pc)
    for hx, hy, hr in holes:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=13, zorder=6)
    ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{title} — damage-only contour (no mesh edges)", fontsize=11)
    fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
    fig.tight_layout()
    dmg_path = outdir / f"{case}_cycle{cyc}_damage_only.png"
    fig.savefig(dmg_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return mesh_path, dmg_path, len(polys), round(float(max(dvals)), 4), round(float(min(dvals)), 4)


def main():
    for row in FRAMES:
        mp, dp, n, dmax, dmin = render_case(*row)
        print(json.dumps({"case": row[0], "cycle": row[1], "attempt": row[2], "elems": n,
                          "d_min": dmin, "d_max": dmax,
                          "mesh_only": str(mp.relative_to(ROOT)).replace("\\", "/"),
                          "damage_only": str(dp.relative_to(ROOT)).replace("\\", "/")}))


if __name__ == "__main__":
    main()
