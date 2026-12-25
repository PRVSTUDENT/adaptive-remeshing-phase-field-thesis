import collections
import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

OUTDIR = r"project_coordination/logs/j2c3_out/out"
FIG = r"figures/normal_baseline_r3"

nodes_list = []
with open(os.path.join(OUTDIR, "nodes.csv")) as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        nodes_list.append((float(row[1]), float(row[2])))
print("nodes", len(nodes_list))

quads = []
tris = 0
with open(os.path.join(OUTDIR, "elements_visual.csv")) as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        conn = [int(c) for c in row[2].split()]
        if len(conn) in (3, 4):
            quads.append((int(row[0]), conn))
            if len(conn) == 3:
                tris += 1
print("visual quads", len(quads), "tris", tris)

polys = []
elem_ids = []
for eid, conn in quads:
    polys.append([nodes_list[i - 1] if 1 <= i <= len(nodes_list) else nodes_list[i] for i in conn])
    elem_ids.append(eid)
allpts = np.concatenate([np.array(p, dtype=float) for p in polys], axis=0)
cent = np.array([np.mean(np.array(p, dtype=float), axis=0) for p in polys])
print("bbox x", allpts[:, 0].min(), allpts[:, 0].max(), "y", allpts[:, 1].min(), allpts[:, 1].max())

# boundary edges -> identify hole boundary points (all boundary nodes excluding outer border)
edge_count = collections.Counter()
for _, conn in quads:
    for a, b in zip(conn, conn[1:] + conn[:1]):
        edge_count[(min(a, b), max(a, b))] += 1
bnd = set()
for (a, b), c in edge_count.items():
    if c == 1:
        bnd.add(a)
        bnd.add(b)
bpts = np.array([nodes_list[i - 1] for i in bnd])
xmin, xmax = allpts[:, 0].min(), allpts[:, 0].max()
ymin, ymax = allpts[:, 0].min() if False else allpts[:, 1].min(), allpts[:, 1].max()
print("bounds", xmin, xmax, ymin, ymax, "bnd pts", len(bpts))

frames = [
    ("early", "Step-1", 1, "sdv1_Step-1_001.csv", "Step-1 inc 10 (frameValue 0.2000)"),
    ("intermediate", "Step-1", 7, "sdv1_Step-1_007.csv", "Step-1 final inc 62 (u2 = 0.05 mm)"),
    ("final", "Step-2", 2, "sdv1_Step-2_002.csv", "Step-2 inc 12, step time 0.007069 (u2 = 0.06025 mm, terminal)"),
]

stats = {}
for tag, step, fidx, fname, desc in frames:
    sdv = {}
    with open(os.path.join(OUTDIR, fname)) as fh:
        r = csv.reader(fh)
        next(r)
        for row in r:
            sdv[int(row[0])] = float(row[1])
    vals = np.array([sdv.get(e, 0.0) for e in elem_ids])
    d = {"description": desc, "elements_with_sdv": len(sdv), "min": float(vals.min()), "max": float(vals.max()), "mean": float(vals.mean())}
    for thr in (0.5, 0.9):
        sel = vals > thr
        d["gt_%s_count" % thr] = int(sel.sum())
        if sel.any():
            c = cent[sel]
            k = np.argmax(vals[sel])
            d["gt_%s_x" % thr] = [float(c[:, 0].min()), float(c[:, 0].max())]
            d["gt_%s_y" % thr] = [float(c[:, 1].min()), float(c[:, 1].max())]
            top_i = np.argmax(vals)
            d["max_damage_centroid_mm"] = [float(cent[top_i, 0]), float(cent[top_i, 1])]
    stats[tag] = d
    print(tag, json.dumps(d))

    fig, ax = plt.subplots(figsize=(7.2, 11.0), dpi=200)
    pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="face", linewidths=0.6, clim=(0.0, 1.0))
    ax.add_collection(pc)
    ax.set_xlim(xmin - 1, xmax + 1)
    ax.set_ylim(ymin - 1, ymax + 1)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    cb = fig.colorbar(pc, ax=ax, shrink=0.7, pad=0.02, label="phase-field damage d = SDV1")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "f1859_j2c3_rerun1_damage_%s_20261225.png" % tag), bbox_inches="tight")
    plt.close(fig)

# mesh-only image
fig, ax = plt.subplots(figsize=(7.2, 11.0), dpi=200)
pc = PolyCollection(polys, facecolors="none", edgecolors="0.35", linewidths=0.05)
ax.add_collection(pc)
ax.set_xlim(xmin - 1, xmax + 1)
ax.set_ylim(ymin - 1, ymax + 1)
ax.set_aspect("equal")
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
ax.set_title("F1859 J2_C3 rerun mesh only (45,009 elements)", fontsize=9)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "f1859_j2c3_rerun1_mesh_only_20261225.png"), bbox_inches="tight")
plt.close(fig)

with open(r"project_coordination/logs/j2c3_rerun1_damage_stats.json", "w") as fh:
    json.dump({"bounds": [float(xmin), float(xmax), float(ymin), float(ymax)], "frames": stats}, fh, indent=2)
print("saved")
