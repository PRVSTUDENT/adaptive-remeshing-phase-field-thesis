import collections
import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

nodes_list = []
with open(r"project_coordination/logs/b8_odb_nodes.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        nodes_list.append((float(row[1]), float(row[2])))
quads = []
with open(r"project_coordination/logs/b8_odb_elements.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        conn = [int(c) for c in row[1].split()]
        if len(conn) == 4:
            quads.append((int(row[0]), conn))
polys = []
elem_ids = []
for eid, conn in quads:
    polys.append([nodes_list[i - 1] if 1 <= i <= len(nodes_list) else nodes_list[i] for i in conn])
    elem_ids.append(eid)
allpts = np.concatenate([np.array(p, dtype=float) for p in polys], axis=0)
cent = np.array([np.mean(np.array(p, dtype=float), axis=0) for p in polys])
xmin, xmax = allpts[:, 0].min(), allpts[:, 0].max()
ymin, ymax = allpts[:, 1].min(), allpts[:, 1].max()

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


def fit_hole(mask):
    hp = bpts[mask]
    cx, cy = hp[:, 0].mean(), hp[:, 1].mean()
    rr = np.sqrt((hp[:, 0] - cx) ** 2 + (hp[:, 1] - cy) ** 2)
    return hp, (float(cx), float(cy), float(rr.mean()))


holes = {
    "central": fit_hole((bpts[:, 0] > 24) & (bpts[:, 0] < 50) & (bpts[:, 1] > 38) & (bpts[:, 1] < 66)),
    "upper_small": fit_hole((bpts[:, 0] > 12) & (bpts[:, 0] < 28) & (bpts[:, 1] > 92) & (bpts[:, 1] < 108)),
    "lower_small": fit_hole((bpts[:, 0] > 12) & (bpts[:, 0] < 28) & (bpts[:, 1] > 12) & (bpts[:, 1] < 28)),
}

edge_elems = collections.defaultdict(list)
for idx, (_, conn) in enumerate(quads):
    for a, b in zip(conn, conn[1:] + conn[:1]):
        edge_elems[(min(a, b), max(a, b))].append(idx)
adj = [[] for _ in quads]
for lst in edge_elems.values():
    for p in range(len(lst)):
        for q in range(p + 1, len(lst)):
            adj[lst[p]].append(lst[q])
            adj[lst[q]].append(lst[p])

sdv = collections.defaultdict(list)
with open(r"project_coordination/logs/b8_final_out/out_final/fields.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        if row[0] == "SDV1":
            sdv[int(row[1])].append(float(row[3]))
sdv = {k: float(np.mean(v)) for k, v in sdv.items()}
vals = np.array([sdv.get(e, 0.0) for e in elem_ids])
print("final field max", vals.max(), "mean", vals.mean(), "elements", len(vals))

out = {"max": float(vals.max()), "mean": float(vals.mean())}
for thr in (0.5, 0.9):
    sel = vals > thr
    c = cent[sel]
    out["gt_%s" % thr] = {"count": int(sel.sum()), "x_mm": [float(c[:, 0].min()), float(c[:, 0].max())], "y_mm": [float(c[:, 1].min()), float(c[:, 1].max())]}
    j = np.argmax(c[:, 0])
    out["gt_%s" % thr]["rightmost_mm"] = [float(c[j, 0]), float(c[j, 1])]
    out["gt_%s" % thr]["count_right_of_x46.5"] = int((c[:, 0] > 46.5).sum())
    out["gt_%s" % thr]["reaches_right_edge"] = bool(c[:, 0].max() >= 64.5)
    out["gt_%s" % thr]["reaches_right_edge_10deg"] = bool(c[:, 0].max() > 64.0)
    idxs = np.where(sel)[0]
    id_set = set(int(i) for i in idxs)
    seen = set()
    comps = []
    for s in idxs:
        s = int(s)
        if s in seen:
            continue
        stack = [s]
        seen.add(s)
        comp = []
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if v in id_set and v not in seen:
                    seen.add(v)
                    stack.append(v)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    recs = []
    for comp in comps[:10]:
        c = cent[comp]
        rec = {"size": len(comp), "x_mm": [float(c[:, 0].min()), float(c[:, 0].max())], "y_mm": [float(c[:, 1].min()), float(c[:, 1].max())], "touching_holes": []}
        for hk, (hp, hc) in holes.items():
            d = np.sqrt((c[:, None, 0] - hp[None, :, 0]) ** 2 + (c[:, None, 1] - hp[None, :, 1]) ** 2)
            md = float(d.min())
            rec["dist_%s" % hk] = md
            if md < 0.35:
                rec["touching_holes"].append(hk)
                idx = np.unravel_index(np.argmin(d), d.shape)
                rec["touch_point_%s" % hk] = [float(c[idx[0], 0]), float(c[idx[0], 1])]
                rec["hole_touch_point_%s" % hk] = [float(hp[idx[1], 0]), float(hp[idx[1], 1])]
        recs.append(rec)
    out["components_gt_%s" % thr] = recs

for hname, (cx, cy, rad) in (("upper_small", (20.0, 100.0, 5.0)), ("lower_small", (20.0, 20.0, 5.0))):
    distc = np.sqrt((cent[:, 0] - cx) ** 2 + (cent[:, 1] - cy) ** 2)
    sub = vals[distc < rad + 3.0]
    out[hname] = {"max": float(sub.max()), "count_gt_0.5": int((sub > 0.5).sum()), "count_gt_0.9": int((sub > 0.9).sum())}
print(json.dumps(out, indent=2))
open(r"project_coordination/logs/b8_final_damage_stats.json", "w").write(json.dumps({"holes": {k: {"center_radius": c} for k, (hp, c) in holes.items()}, "final": out}, indent=2) + "\n")


def plot_damage(vals, path, xlim, ylim, figsize):
    fig, ax = plt.subplots(figsize=figsize, dpi=200)
    pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="face", linewidths=0.6, clim=(0.0, 1.0))
    ax.add_collection(pc)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    cb = fig.colorbar(pc, ax=ax, shrink=0.8, pad=0.02)
    cb.set_label("Phase-field damage, d")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


FIG = r"figures/normal_baseline_r3"
plot_damage(vals, os.path.join(FIG, "case3_band8_final_damage_full_20261226.png"), (-1, 66), (-1, 121), (7.2, 11.0))
plot_damage(vals, os.path.join(FIG, "case3_band8_final_damage_zoom_right_ligament_20261226.png"), (18, 66), (32, 78), (9.0, 8.0))
fig, ax = plt.subplots(figsize=(7.2, 11.0), dpi=200)
pc = PolyCollection(polys, facecolors="none", edgecolors="0.4", linewidths=0.04)
ax.add_collection(pc)
ax.set_xlim(-1, 66)
ax.set_ylim(-1, 121)
ax.set_aspect("equal")
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "case3_band8_final_mesh_only_20261226.png"), bbox_inches="tight")
plt.close(fig)
print("saved")
