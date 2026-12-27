import collections
import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

BASE = r"project_coordination/logs/c2_final_out/out"
nodes = {}
with open(os.path.join(BASE, "nodes.csv")) as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        nodes[int(row[0])] = (float(row[1]), float(row[2]))

elements = []
with open(os.path.join(BASE, "elements_visual.csv")) as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        elements.append((int(row[0]), row[1], [int(x) for x in row[2].split()]))

polys = [[nodes[i] for i in conn] for _, _, conn in elements]
elem_ids = [e[0] for e in elements]
allpts = np.array([p for poly in polys for p in poly], dtype=float)
cent = np.array([np.mean(np.array(p, dtype=float), axis=0) for p in polys])
xmin, xmax = allpts[:, 0].min(), allpts[:, 0].max()
ymin, ymax = allpts[:, 1].min(), allpts[:, 1].max()
used_nodes = set(i for _, _, conn in elements for i in conn)
print("bbox", xmin, xmax, ymin, ymax, "n_visual", len(elements), "nodes_total", len(nodes), "used_nodes", len(used_nodes))

edge_count = collections.Counter()
for _, _, conn in elements:
    for a, b in zip(conn, conn[1:] + conn[:1]):
        edge_count[(min(a, b), max(a, b))] += 1
bnd_edges = [e for e, c in edge_count.items() if c == 1]
badj = collections.defaultdict(list)
for a, b in bnd_edges:
    badj[a].append(b)
    badj[b].append(a)
visited = set()
loops = []
for s in badj:
    if s in visited:
        continue
    stack = [s]
    comp = []
    visited.add(s)
    while stack:
        u = stack.pop()
        comp.append(u)
        for v in badj[u]:
            if v not in visited:
                visited.add(v)
                stack.append(v)
    p = np.array([nodes[i] for i in comp])
    cx, cy = p[:, 0].mean(), p[:, 1].mean()
    rr = np.sqrt((p[:, 0] - cx) ** 2 + (p[:, 1] - cy) ** 2)
    loops.append({"n_nodes": len(comp), "cx": float(cx), "cy": float(cy), "r_mean": float(rr.mean()), "x": [float(p[:, 0].min()), float(p[:, 0].max())], "y": [float(p[:, 1].min()), float(p[:, 1].max())]})
print("loops", json.dumps(loops, indent=1))

sdv = collections.defaultdict(list)
with open(os.path.join(BASE, "fields.csv")) as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        if row[0] == "SDV1":
            sdv[int(row[1])].append(float(row[3]))
print("fields elements", len(sdv), "values", sum(len(v) for v in sdv.values()))
vals = np.array([float(np.mean(sdv[e])) if e in sdv else float("nan") for e in elem_ids])
print("nan", int(np.isnan(vals).sum()), "max", np.nanmax(vals), "mean", np.nanmean(vals))
if np.isnan(vals).any():
    vals = np.where(np.isnan(vals), 0.0, vals)

edge_elems = collections.defaultdict(list)
for idx, (_, _, conn) in enumerate(elements):
    for a, b in zip(conn, conn[1:] + conn[:1]):
        edge_elems[(min(a, b), max(a, b))].append(idx)
adj = [[] for _ in elements]
for lst in edge_elems.values():
    for p in range(len(lst)):
        for q in range(p + 1, len(lst)):
            adj[lst[p]].append(lst[q])
            adj[lst[q]].append(lst[p])


def touches_boundary(idx):
    _, _, conn = elements[idx]
    xy = np.array([nodes[i] for i in conn])
    return (
        np.any(np.isclose(xy[:, 0], xmax, atol=1e-6))
        or np.any(np.isclose(xy[:, 0], xmin, atol=1e-6))
        or np.any(np.isclose(xy[:, 1], ymax, atol=1e-6))
        or np.any(np.isclose(xy[:, 1], ymin, atol=1e-6))
    )


hole_loops = [l for l in loops if l["n_nodes"] < 400 and l["r_mean"] < 0.3]
out = {"bbox": [float(xmin), float(xmax), float(ymin), float(ymax)], "elements": len(elements), "nodes_total": len(nodes), "nodes_used_by_visual": len(used_nodes), "fields_elements": len(sdv), "loops": loops, "holes": hole_loops, "max": float(vals.max()), "mean": float(vals.mean())}
for thr in (0.5, 0.9):
    sel = vals > thr
    c = cent[sel]
    j = int(np.argmax(c[:, 0]))
    rec = {"count": int(sel.sum()), "x_mm": [float(c[:, 0].min()), float(c[:, 0].max())], "y_mm": [float(c[:, 1].min()), float(c[:, 1].max())], "rightmost_mm": [float(c[j, 0]), float(c[j, 1])]}
    idxs = np.where(sel)[0]
    idset = set(int(i) for i in idxs)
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
                if v in idset and v not in seen:
                    seen.add(v)
                    stack.append(v)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    crecs = []
    for comp in comps[:8]:
        cc = cent[comp]
        cr = {"size": len(comp), "x_mm": [float(cc[:, 0].min()), float(cc[:, 0].max())], "y_mm": [float(cc[:, 1].min()), float(cc[:, 1].max())], "touch_holes": []}
        for hi, hl in enumerate(hole_loops):
            hp = np.array([nodes[i] for i in badj if False]) if False else None
        # distances to hole centers-r (approx); detailed contact below via hole boundary nodes
        for hi, hl in enumerate(hole_loops):
            cx, cy, rr = hl["cx"], hl["cy"], hl["r_mean"]
            dist = np.sqrt((cc[:, 0] - cx) ** 2 + (cc[:, 1] - cy) ** 2) - rr
            md = float(dist.min())
            cr["min_clearance_hole%d" % hi] = md
            if md < 0.04:
                cr["touch_holes"].append(hi)
                k = int(np.argmin(dist))
                cr["touch_point_hole%d" % hi] = [float(cc[k, 0]), float(cc[k, 1])]
        bnd = [idx for idx in comp if touches_boundary(idx)]
        cr["touches_outer_boundary"] = len(bnd) > 0
        if bnd:
            bc = cent[bnd]
            cr["boundary_touch_bbox_mm"] = [float(bc[:, 0].min()), float(bc[:, 0].max()), float(bc[:, 1].min()), float(bc[:, 1].max())]
            k = int(np.argmin(bc[:, 0]))
            # extreme boundary point
            cr["exit_point_approx_mm"] = [float(bc[:, 0].max()), float(bc[np.argmax(bc[:, 0]), 1])]
        crecs.append(cr)
    rec["components"] = crecs
    out["gt_%s" % thr] = rec
print(json.dumps(out, indent=1))
open(r"project_coordination/logs/c2r3_final_damage_stats.json", "w").write(json.dumps(out, indent=2) + "\n")

FIG = r"figures/normal_baseline_r3"


def plot_damage(path):
    fig, ax = plt.subplots(figsize=(9.0, 8.0), dpi=220)
    pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="face", linewidths=0.25, clim=(0.0, 1.0))
    ax.add_collection(pc)
    ax.set_xlim(xmin - 0.01, xmax + 0.01)
    ax.set_ylim(ymin - 0.01, ymax + 0.01)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    cb = fig.colorbar(pc, ax=ax, shrink=0.85, pad=0.02)
    cb.set_label("Phase-field damage, d")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


plot_damage(os.path.join(FIG, "case2_r3final_damage_only_20261227.png"))
fig, ax = plt.subplots(figsize=(9.0, 8.0), dpi=220)
pc = PolyCollection(polys, facecolors="none", edgecolors="0.35", linewidths=0.08)
ax.add_collection(pc)
ax.set_xlim(xmin - 0.01, xmax + 0.01)
ax.set_ylim(ymin - 0.01, ymax + 0.01)
ax.set_aspect("equal")
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "case2_r3final_mesh_only_20261227.png"), bbox_inches="tight")
plt.close(fig)
print("figures saved")
