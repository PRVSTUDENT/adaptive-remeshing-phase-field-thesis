# -*- coding: utf-8 -*-
"""
Generate commit-pinned visual comparison of original coarse N1 mesh (4,671 elems)
vs purely geometric notch-resolved N0_RES virgin donor (R_notch=3.0 mm, 10,643 elems,
core h_max = 0.1364 mm, h/l0 = 0.479 <= 0.5, zero future crack-path knowledge).
"""
import hashlib
import math
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "src"))
import state_transfer_and_deck as std

INP_N1 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1", "PK_C3_STAGE_N1_C0_CONSTR.inp")
INP_N0 = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc", "n0_resolved_donor", "PK_C3_N0_RES_DONOR.inp")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures", "method_c_case3_ctrl_a")
os.makedirs(FIG_DIR, exist_ok=True)


def elem_h_over_l0(nodes, quads, tris, l0=0.285):
    polys, vals = [], []
    for dct in (quads, tris):
        for conn in dct.values():
            pts = [nodes[n] for n in conn]
            h = max(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1]) for i in range(len(pts)))
            polys.append(pts)
            vals.append(h / l0)
    return polys, np.array(vals, dtype=np.float64)


def main():
    m1 = std.sl.parse_case3_mesh_and_sets_from_inp(INP_N1)
    m0 = std.sl.parse_case3_mesh_and_sets_from_inp(INP_N0)
    p1, v1 = elem_h_over_l0(m1["nodes"], m1["quads"], m1["tris"])
    p0, v0 = elem_h_over_l0(m0["nodes"], m0["quads"], m0["tris"])

    fig, axes = plt.subplots(1, 3, figsize=(16.2, 5.2), dpi=220)
    specs = [
        (axes[0], p1, v1, (5.0, 25.0), (60.0, 80.0),
         "(a) Original Coarse N1 Donor (4,671 elems)\nAt tip $x=12.32$ mm: $h/\\ell_0 \\approx 2.3{-}3.5$ (under-resolved)"),
        (axes[1], p0, v0, (5.0, 25.0), (60.0, 80.0),
         "(b) Proposed N0_RES Donor (10,643 elems, $R_{\\mathrm{notch}}=3.0$ mm)\nIsotropic geometric notch refinement: $h/\\ell_0 \\leq 0.479$"),
        (axes[2], p0, v0, (0.0, 65.0), (0.0, 120.0),
         "(c) Full-Plate N0_RES (No Future Corridor)\n8,622 Q4 + 2,021 T3, $\\min\\,\\det J = 4.47\\times 10^{-4}$"),
    ]
    for ax, polys, vals, xlim, ylim, title in specs:
        pc = PolyCollection(polys, array=np.clip(vals, 0.0, 4.0), cmap="viridis_r", edgecolors=(0.15, 0.15, 0.15, 0.25), linewidths=0.2)
        pc.set_clim(0.0, 4.0)
        ax.add_collection(pc)
        ax.set_xlim(*xlim)
        ax.set_ylim(*ylim)
        ax.set_aspect("equal")
        if xlim[1] < 30.0:
            th = np.linspace(0, 2 * np.pi, 120)
            ax.plot(10.0 + 3.0 * np.cos(th), 70.0 + 3.0 * np.sin(th), color="#ff3d00", ls="--", lw=1.3, label="$R_{\\mathrm{notch}}=3.0$ mm")
            ax.legend(loc="lower right", fontsize=8.0, framealpha=0.9)
        ax.set_xlabel("$x$ (mm)", fontweight="bold")
        ax.set_ylabel("$y$ (mm)", fontweight="bold")
        ax.set_title(title, fontsize=9.3, fontweight="bold")
        cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label("Local Element Size $h / \\ell_0$ (capped at 4)", fontsize=8.4)

    fig.suptitle(
        "Causal Geometrically Notch-Resolved Case 3 Virgin Donor N0_RES vs Original Coarse N1 Donor ($\\ell_0 = 0.285$ mm)",
        fontsize=11.3, fontweight="bold", y=0.99,
    )
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    out = os.path.join(FIG_DIR, "fig_n0_res_geometric_notch_donor_mesh.png")
    fig.savefig(out, dpi=220)
    plt.close(fig)
    h = hashlib.sha256(open(out, "rb").read()).hexdigest().upper()
    print("FIG_N0_RES:", out, h)


if __name__ == "__main__":
    main()
