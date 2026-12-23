#!/usr/bin/env python3
"""Render separate mesh-only and damage-only images for latest C2 R6 attempt and C3 cycle24."""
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
    ("C2_R6_cycle17_att01_h1_r4",
     here / "autonomous_driver_v1_evidence/case2_real_v21disc4l0_r6/attempts/cycle17_att01_h1_r4/mesh_damage_snapshot.json",
     (0.0, 1.0, 0.0, 1.0), [(0.65, 0.65, 0.1)],
     "C2 R6 cycle 17 attempt h1_r4 (attempt snapshot; accepted terminal c16)"),
    ("C3_cycle24",
     here / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle24_att01_h0_r1/mesh_damage_snapshot.json",
     (0.0, 65.0, 0.0, 120.0), [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)],
     "C3 cycle 24 accepted"),
]

def figsize_for(bounds):
    w = bounds[1] - bounds[0]; h = bounds[3] - bounds[2]; aspect = h / w
    return (7.2, 7.2) if abs(aspect - 1.0) < 0.2 else (6.8, 6.8 * min(aspect, 1.9))

def render(tag, snap_path, bounds, holes, label):
    s = json.loads(snap_path.read_text())
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    dmap = {int(r[0]): float(r[1]) for r in s["d_node"]}
    polys, dvals = [], []
    for q in s["quads"]:
        ids = [int(x) for x in q[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
    for t in s["tris"]:
        ids = [int(x) for x in t[1:]]
        polys.append([nodes[i] for i in ids]); dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
    tip = s.get("tip_xy_mm") or [None, None]
    # mesh-only
    fig, ax = plt.subplots(figsize=figsize_for(bounds), dpi=180)
    pc = PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.16, antialiased=True)
    ax.add_collection(pc)
    for hx, hy, hr in holes:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — mesh only ({len(polys)} elements)", fontsize=11)
    fig.tight_layout(); mp = outdir / f"{tag}_mesh_only.png"; fig.savefig(mp, bbox_inches="tight", facecolor="white"); plt.close(fig)
    # damage-only
    fig, ax = plt.subplots(figsize=figsize_for(bounds), dpi=180)
    pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis", norm=Normalize(0.0, 1.0),
                        edgecolors="none", linewidths=0.0, antialiased=False)
    ax.add_collection(pc)
    for hx, hy, hr in holes:
        ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
    if tip[0] is not None:
        ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=13, zorder=6)
    ax.set_xlim(bounds[0], bounds[1]); ax.set_ylim(bounds[2], bounds[3])
    ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(f"{label} — damage-only contour (no mesh edges)", fontsize=11)
    fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
    fig.tight_layout(); dp = outdir / f"{tag}_damage_only.png"; fig.savefig(dp, bbox_inches="tight", facecolor="white"); plt.close(fig)
    return mp, dp, len(polys), round(float(max(dvals)), 4)

if __name__ == "__main__":
    for row in FRAMES:
        mp, dp, n, dmax = render(*row)
        print(json.dumps({"tag": row[0], "elems": n, "d_max": dmax,
                          "mesh_only": str(mp.relative_to(ROOT)).replace("\\", "/"),
                          "damage_only": str(dp.relative_to(ROOT)).replace("\\", "/")}))
