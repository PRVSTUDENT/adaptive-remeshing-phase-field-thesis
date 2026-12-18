#!/usr/bin/env python3
"""Plot authentic Case 3 donor-causal-prefix damage contour (full plate + zoom)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
import numpy as np
from matplotlib.patches import Circle

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
sys.path.insert(0, str(THIS_DIR))
import case3_common as c3  # noqa: E402

EV = ROOT / "scratchpad/c2_nols_ev/ev_1430172"
INC = 589


def main() -> int:
    st, meta, circles = c3.load_c3_frame(EV, c3.C3_DONOR_INP, 1, INC)
    pts = []
    nid2i = {}
    for nid, xy in st.mesh.nodes.items():
        nid2i[nid] = len(pts)
        pts.append(xy)
    tri_idx = []
    for conn in st.mesh.quads.values():
        a, b, c, d = (nid2i[n] for n in conn)
        tri_idx += [[a, b, c], [a, c, d]]
    for conn in st.mesh.tris.values():
        a, b, c = (nid2i[n] for n in conn)
        tri_idx.append([a, b, c])
    nodes_xy = np.asarray(pts, dtype=float)
    d_nodes = np.asarray([st.d_node[n] for n in st.mesh.nodes], dtype=float)
    tri = mtri.Triangulation(nodes_xy[:, 0], nodes_xy[:, 1], np.asarray(tri_idx, dtype=int))

    fig, axes = plt.subplots(1, 2, figsize=(12.8, 6.0), dpi=200)
    for ax, xlim, ylim, title in [
        (axes[0], (0, 65), (0, 120), "Full 65 x 120 mm plate"),
        (axes[1], (0, 44), (40, 86), "Notch-tip / central-hole zoom"),
    ]:
        im = ax.tripcolor(tri, d_nodes, cmap="inferno", vmin=0.0, vmax=0.40, shading="gouraud")
        for ci in circles:
            ax.add_patch(Circle((ci["cx"], ci["cy"]), ci["r"], fill=False, edgecolor="cyan", lw=1.3))
        ax.plot([0, 10], [70, 70], color="white", lw=1.0)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        ax.set_title(title, fontsize=10.5)
        ax.set_xlabel("x (mm)")
        ax.set_ylabel("y (mm)")
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.82, label="nodal phase-field damage d")
    fig.suptitle(
        f"Case 3 R2 donor 1430172 causal prefix (Step-1 Inc {INC}): "
        f"u2={meta['u2_mm']:.6f} mm, RF2={meta['dat_rp_rf2_kN']:.4f} kN, max_d={meta['donor_max_d']:.4f}",
        fontsize=10.5,
    )
    out = ROOT / "results/validation/adaptive_increment_controller_v1/figures"
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(out / f"fig_c3_donor_prefix_damage_inc{INC}.{ext}", bbox_inches="tight")
    plt.close(fig)
    print(json.dumps(meta, indent=2))
    print("WROTE", out / f"fig_c3_donor_prefix_damage_inc{INC}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
