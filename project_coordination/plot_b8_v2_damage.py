import collections
import csv
import json
import math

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

sdv = collections.defaultdict(list)
with open(r"project_coordination/logs/b8_v2_fields.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        if row[0] == "SDV1":
            sdv[int(row[1])].append(float(row[3]))

polys = []
elem_ids = []
for eid, conn in quads:
    pts = [nodes_list[i - 1] if 1 <= i <= len(nodes_list) else nodes_list[i] for i in conn]
    polys.append(pts)
    elem_ids.append(eid)
polys = np.array(polys)
vals = np.array([np.mean(sdv[e]) if sdv.get(e) else 0.0 for e in elem_ids])
cent = polys.mean(axis=1)

# boundary edges from quads -> hole detection
edge_count = collections.Counter()
for _, conn in quads:
    for a, b in zip(conn, conn[1:] + conn[:1]):
        edge_count[(min(a, b), max(a, b))] += 1
bnd_nodes = set()
for (a, b), c in edge_count.items():
    if c == 1:
        bnd_nodes.add(a)
        bnd_nodes.add(b)
bpts = np.array([nodes_list[i - 1] for i in bnd_nodes])
# central hole boundary points: interior circle around (36,52)
mask = (bpts[:, 0] > 24) & (bpts[:, 0] < 50) & (bpts[:, 1] > 35) & (bpts[:, 1] < 70)
hp = bpts[mask]
cx, cy = hp[:, 0].mean(), hp[:, 1].mean()
rr = np.sqrt((hp[:, 0] - cx) ** 2 + (hp[:, 1] - cy) ** 2)
print("central hole boundary pts", len(hp), "center", round(cx, 3), round(cy, 3), "r min/mean/max", round(rr.min(), 3), round(rr.mean(), 3), round(rr.max(), 3))
print("hole x range", round(hp[:, 0].min(), 3), round(hp[:, 0].max(), 3), "y range", round(hp[:, 1].min(), 3), round(hp[:, 1].max(), 3))

out = {
    "frame_increment": 600,
    "step_time": 0.536156594753,
    "elements_total": int(len(vals)),
    "sdv1_min": float(vals.min()),
    "sdv1_max": float(vals.max()),
    "sdv1_mean": float(vals.mean()),
}
for thr in (0.5, 0.9):
    sel = vals > thr
    c = cent[sel]
    out["gt_%s_count" % thr] = int(sel.sum())
    out["gt_%s_x_range" % thr] = [float(c[:, 0].min()), float(c[:, 0].max())] if sel.any() else None
    out["gt_%s_y_range" % thr] = [float(c[:, 1].min()), float(c[:, 1].max())] if sel.any() else None
    if sel.any():
        # min distance to central hole boundary points
        d = np.sqrt((c[:, None, 0] - hp[None, :, 0]) ** 2 + (c[:, None, 1] - hp[None, :, 1]) ** 2)
        idx = np.unravel_index(np.argmin(d), d.shape)
        out["gt_%s_min_dist_to_hole_mm" % thr] = float(d[idx])
        out["nearest_damage_pt_%s" % thr] = [float(c[idx[0], 0]), float(c[idx[0], 1])]
        out["nearest_hole_pt_%s" % thr] = [float(hp[idx[1], 0]), float(hp[idx[1], 1])]

# tip = max x among damage > 0.5
sel = vals > 0.5
if sel.any():
    c = cent[sel]
    tip_i = np.argmax(c[:, 0])
    out["crack_tip_gt0.5"] = [float(c[tip_i, 0]), float(c[tip_i, 1])]
sel9 = vals > 0.9
if sel9.any():
    c = cent[sel9]
    tip_i = np.argmax(c[:, 0])
    out["crack_tip_gt0.9"] = [float(c[tip_i, 0]), float(c[tip_i, 1])]
out["central_hole_center"] = [float(cx), float(cy)]
out["central_hole_radius_mean"] = float(rr.mean())
out["central_hole_x_range"] = [float(hp[:, 0].min()), float(hp[:, 0].max())]
out["central_hole_y_range"] = [float(hp[:, 1].min()), float(hp[:, 1].max())]
with open(r"project_coordination/logs/b8_v2_damage_stats.json", "w") as fh:
    json.dump(out, fh, indent=2)
print(json.dumps(out, indent=2))

# Full plate damage-only (no mesh edges)
fig, ax = plt.subplots(figsize=(7.2, 11.0), dpi=200)
pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="face", linewidths=0.6, clim=(0.0, 1.0))
ax.add_collection(pc)
ax.set_xlim(-1, 66)
ax.set_ylim(-1, 121)
ax.set_aspect("equal")
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
cb = fig.colorbar(pc, ax=ax, shrink=0.7, pad=0.02, label="phase-field damage d = SDV1")
ax.set_title("Normal Case 3 band BAND8 damage (ODB inc 600, step time 0.5362)\nu2 = 0.20617 mm, RF2 = 1.8402 kN = 29.82% BAND6 peak")
fig.tight_layout()
fig.savefig(r"figures/normal_baseline_r3/case3_band8_odb_inc600_damage_full_20261225.png", bbox_inches="tight")
plt.close(fig)

# Crack-tip zoom damage-only (no mesh edges)
fig, ax = plt.subplots(figsize=(8.8, 7.2), dpi=220)
pc = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="face", linewidths=0.6, clim=(0.0, 1.0))
ax.add_collection(pc)
ax.set_xlim(5, 45)
ax.set_ylim(38, 78)
ax.set_aspect("equal")
ax.set_xlabel("x (mm)")
ax.set_ylabel("y (mm)")
cb = fig.colorbar(pc, ax=ax, shrink=0.85, pad=0.02, label="phase-field damage d = SDV1")
ax.set_title("BAND8 ODB inc 600 damage - crack-tip / central-hole zoom\nfixed scale 0-1, no mesh overlay")
fig.tight_layout()
fig.savefig(r"figures/normal_baseline_r3/case3_band8_odb_inc600_damage_zoom_20261225.png", bbox_inches="tight")
plt.close(fig)
print("figs saved")
