import collections
import csv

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
with open(r"project_coordination/logs/b8_odb_fields2.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        if row[0] == "SDV1":
            sdv[int(row[1])].append(float(row[3]))

polys = []
for _, conn in quads:
    polys.append([nodes_list[i - 1] if 1 <= i <= len(nodes_list) else nodes_list[i] for i in conn])
polys = np.array(polys)
elem_ids = [q[0] for q in quads]
vals = np.array([np.mean(sdv[e]) if sdv.get(e) else 0.0 for e in elem_ids])

title_mesh = "Normal Case 3 band mesh from BAND8 ODB geometry (152,876 quads) - mesh only"
title_dmg = "Normal Case 3 band BAND8 ODB damage d = SDV1, last stored frame inc 100 (step time 0.1000; u2 = 0.07506 mm; RF2 = 4.7562 kN)"

fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 7.2), gridspec_kw={"width_ratios": [1, 1.6]})
pc1 = PolyCollection(polys, facecolors="none", edgecolors="0.4", linewidths=0.04)
a1.add_collection(pc1)
a1.set_xlim(-1, 66)
a1.set_ylim(-1, 121)
a1.set_aspect("equal")
a1.set_title("(a) Full domain", fontsize=10)
a1.set_xlabel("x (mm)")
a1.set_ylabel("y (mm)")
pc2 = PolyCollection(polys, facecolors="none", edgecolors="0.35", linewidths=0.06)
a2.add_collection(pc2)
a2.set_xlim(0, 65)
a2.set_ylim(38, 79)
a2.set_aspect("equal")
a2.set_title("(b) Band zoom (y = 38-79 mm)", fontsize=10)
a2.set_xlabel("x (mm)")
fig.suptitle(title_mesh, fontsize=10)
fig.tight_layout(rect=[0, 0, 1, 0.94])
fig.savefig(r"figures/normal_baseline_r3/case3_band8_odb_mesh_only_20261224.png", bbox_inches="tight")
plt.close(fig)

fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 7.2), gridspec_kw={"width_ratios": [1, 1.6]})
pc1 = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="none", clim=(0.0, 1.0))
a1.add_collection(pc1)
a1.set_xlim(-1, 66)
a1.set_ylim(-1, 121)
a1.set_aspect("equal")
a1.set_title("(a) Full domain", fontsize=10)
a1.set_xlabel("x (mm)")
a1.set_ylabel("y (mm)")
pc2 = PolyCollection(polys, array=vals, cmap="inferno", edgecolors="none", clim=(0.0, 1.0))
a2.add_collection(pc2)
a2.set_xlim(5, 45)
a2.set_ylim(40, 78)
a2.set_aspect("equal")
a2.set_title("(b) Crack-tip / hole zoom (x = 5-45, y = 40-78 mm)", fontsize=10)
a2.set_xlabel("x (mm)")
cb = fig.colorbar(pc2, ax=[a1, a2], shrink=0.75, pad=0.02, label="phase-field damage d = SDV1")
fig.suptitle(title_dmg, fontsize=10)
fig.savefig(r"figures/normal_baseline_r3/case3_band8_odb_damage_only_inc100_20261224.png", bbox_inches="tight")
plt.close(fig)
print("saved")
