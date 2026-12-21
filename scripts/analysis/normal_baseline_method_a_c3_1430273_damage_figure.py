"""Damage topology figure for Method A Case 3 1430273 (SDV1>=0.5, two components)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217"
DECK = CASE / "method_a_r3/case3_longq/solve/PK_NORMAL_R3_METHODA3.inp"
DAMAGE = ROOT / "project_coordination/NORMAL_BASELINES_METHOD_A_C3_1430273_DAMAGE_20261221.json"
OUT = ROOT / "figures/normal_baseline_r3/mesh_case3_methoda_1430273_damage.png"

nodes, quads = {}, []
mode = ""
for line in DECK.open("r", encoding="utf-8", errors="replace"):
    s = line.strip()
    if not s:
        continue
    u = s.upper()
    if u.startswith("*NODE"):
        mode = "n"; continue
    if u.startswith("*ELEMENT") and "PHASE_QUAD" in u:
        mode = "q"; continue
    if u.startswith("*"):
        mode = ""; continue
    p = [t.strip() for t in s.split(",")]
    if mode == "n" and len(p) >= 3:
        nodes[int(p[0])] = (float(p[1]), float(p[2]))
    elif mode == "q" and len(p) >= 5:
        quads.append([nodes[int(x)] for x in p[1:5]])

segs = np.array([[pts[k], pts[(k + 1) % 4]] for pts in quads for k in range(4)])
dmg = json.loads(DAMAGE.read_text())
xy = np.array(list(nodes.values()))

fig, ax = plt.subplots(figsize=(7.6, 10))
ax.add_collection(LineCollection(segs, colors="0.8", linewidths=0.12, rasterized=True))
colors = ["#c00000", "#e08a00", "#0033cc"]
for ci, comp in enumerate(dmg["components"][:3]):
    labels = [int(lbl) for _, lbl in comp["node_labels"]]
    pts = np.array([nodes[l] for l in labels if l in nodes])
    ax.plot(pts[:, 0], pts[:, 1], ".", ms=1.6, color=colors[ci % 3],
            label="component %d (%d nodes)" % (ci, len(pts)))
ax.set_aspect("equal")
ax.autoscale()
ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
ax.legend(loc="upper right", fontsize=7)
ax.set_title(
    "Method A Case 3 1430273 terminal damage topology\n"
    "SDV1 element mean >= 0.5 at final frame: %d elements, %d components\n"
    "(thresholded extent, not a geometric crack tip)" % (dmg["damaged_elements"], dmg["component_count"]),
    fontsize=9,
)
fig.tight_layout()
fig.savefig(OUT, dpi=220)
fig.savefig(OUT.with_suffix(".pdf"))
print("wrote", OUT)
