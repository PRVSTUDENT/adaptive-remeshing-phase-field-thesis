"""Two-panel mesh figure for the Case 3 band-refined RIKS deck (physical mesh)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/case3_band_riks"
PHYS = BASE / "PK_NORMAL_R3_CASE3_BAND_PHYS.inp"
STATS = BASE / "mesh_stats.json"
FIG = ROOT / "figures/normal_baseline_r3"
STEM = "mesh_case3_band_riks_152876"


def main() -> None:
    nodes, quads = {}, []
    mode = ""
    for raw in PHYS.open("r", encoding="utf-8", errors="replace"):
        s = raw.strip()
        if not s:
            continue
        u = s.upper()
        if u.startswith("*NODE"):
            mode = "n"; continue
        if u.startswith("*ELEMENT"):
            mode = "q" if "CPE4" in u else "t"; continue
        if u.startswith("*"):
            mode = ""; continue
        p = [x.strip() for x in s.split(",")]
        if mode == "n":
            nodes[int(p[0])] = (float(p[1]), float(p[2]))
        elif mode == "q":
            quads.append([nodes[int(x)] for x in p[1:5]])

    segs = np.empty((4 * len(quads), 2, 2))
    for i, pts in enumerate(quads):
        for k in range(4):
            segs[4 * i + k] = (pts[k], pts[(k + 1) % 4])

    stats = json.loads(STATS.read_text())
    xy = np.array(list(nodes.values()))
    xmin, xmax, ymin, ymax = xy[:, 0].min(), xy[:, 0].max(), xy[:, 1].min(), xy[:, 1].max()

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 7))
    for ax, lw in ((a1, 0.12), (a2, 0.3)):
        ax.add_collection(LineCollection(segs, colors="0.6", linewidths=lw, rasterized=True))
        ax.set_aspect("equal", adjustable="box")
    a1.set_xlim(xmin, xmax); a1.set_ylim(ymin, ymax)
    a1.set_title("(a) Full domain (65 x 120 mm)", fontsize=10)
    a2.set_xlim(0, 65); a2.set_ylim(37, 80)
    a2.set_title("(b) Refined band (y=38-79) zoom", fontsize=10)

    b = stats["band_stats"]
    fig.suptitle(
        "Case 3 Normal band-refined RIKS deck - mesh from the deck (not an ODB rerun)\n"
        f"elements={stats['elements']} (quads={stats['quads']}), nodes={stats['nodes']}; "
        f"band h_median={b['h_median']:.4f}, p99={b['h_p99']:.4f} (l0/2=0.1425); "
        f"{100*b['fraction_le_l0_half']:.1f}% <= l0/2",
        fontsize=9.5,
    )
    fig.text(0.5, 0.012,
             "Band h<=l0/2 (sqrt(area)), 4 mm graded transition to coarse; "
             "Step-2 RIKS to u2=0.345606 mm; UEL EXP_V5_R3 (0F864933).",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.91))
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{STEM}.png", dpi=200)
    fig.savefig(FIG / f"{STEM}.pdf")
    print("wrote", FIG / f"{STEM}.png")


if __name__ == "__main__":
    main()
