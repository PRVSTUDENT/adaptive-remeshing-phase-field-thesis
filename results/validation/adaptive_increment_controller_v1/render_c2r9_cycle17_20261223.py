#!/usr/bin/env python3
"""Render separate mesh-only and damage-only images for C2 R9 severed cycle17 accepted snap."""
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
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
SNAP = HERE / "autonomous_driver_v1_evidence/case2_real_v21disc4l0_r9/attempts/cycle17_att01_h1_r7/mesh_damage_snapshot.json"
OUTDIR = HERE / "separate_frames_20261223"
TAG = "C2_R9_cycle17_att01_h1_r7"
s = json.loads(SNAP.read_text())
nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
dmap = {int(r[0]): float(r[1]) for r in s["d_node"]}
polys, dvals = [], []
for q in s["quads"]:
    ids = [int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
for t in s["tris"]:
    ids = [int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dmap.get(i, 0.0) for i in ids) / len(ids))
tip = s.get("tip_xy_mm") or [None, None]
bounds = (0.0, 1.0, 0.0, 1.0); holes = [(0.65, 0.65, 0.1)]
label = "C2 R9 cycle 17 ACCEPTED_DOCUMENTED_SNAP (severed, RF2 0.0011803 kN = 0.2168% peak)"
fig, ax = plt.subplots(figsize=(7.2, 7.2), dpi=180)
ax.add_collection(PolyCollection(polys, facecolors="white", edgecolors="#1f1f1f", linewidths=0.16, antialiased=True))
for hx, hy, hr in holes: ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
ax.set_title(f"{label} — mesh only ({len(polys)} elements)", fontsize=10)
fig.tight_layout(); mp = OUTDIR / f"{TAG}_mesh_only.png"; fig.savefig(mp, bbox_inches="tight", facecolor="white"); plt.close(fig)
fig, ax = plt.subplots(figsize=(7.2, 7.2), dpi=180)
pc = PolyCollection(polys, array=np.asarray(dvals, dtype=float), cmap="viridis", norm=Normalize(0.0, 1.0), edgecolors="none", linewidths=0.0, antialiased=False)
ax.add_collection(pc)
for hx, hy, hr in holes: ax.add_patch(Circle((hx, hy), hr, facecolor="white", edgecolor="none", zorder=4))
if tip[0] is not None: ax.plot(float(tip[0]), float(tip[1]), marker="*", color="#ff2d2d", markersize=13, zorder=6)
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
ax.set_title(f"{label} — damage-only contour (no mesh edges)", fontsize=10)
fig.colorbar(pc, ax=ax, fraction=0.046, pad=0.03, label="damage d")
fig.tight_layout(); dp = OUTDIR / f"{TAG}_damage_only.png"; fig.savefig(dp, bbox_inches="tight", facecolor="white"); plt.close(fig)
print(json.dumps({"elems": len(polys), "d_max": round(float(max(dvals)), 4), "tip": tip,
                  "mesh_only": str(mp.relative_to(ROOT)).replace("\\", "/"),
                  "damage_only": str(dp.relative_to(ROOT)).replace("\\", "/")}))
