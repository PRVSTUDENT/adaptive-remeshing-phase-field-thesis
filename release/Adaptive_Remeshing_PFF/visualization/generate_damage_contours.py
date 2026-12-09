#!/usr/bin/env python3
"""generate_damage_contours.py: Generate element-averaged spatial phase-field damage contours d(x,y) in [0,1]."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from generate_mesh_images import parse_inp_mesh


def plot_damage_from_npz(inp_path, npz_path, field_key, out_png, title, dpi=200, mesh_overlay=True, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    z = np.load(npz_path)
    p_nids = [int(n) for n in z["phase_nids"]]
    d_map = {n: float(v) for n, v in zip(p_nids, z[field_key])}
    polys, vals = [], []
    for dct in (quads, tris):
        for conn in dct.values():
            if all(n in d_map and n in nodes for n in conn):
                polys.append([nodes[n] for n in conn])
                vals.append(float(np.mean([d_map[n] for n in conn])))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.8, 5.8), dpi=dpi)
    ec = (0.3, 0.3, 0.3, 0.16) if mesh_overlay else "none"
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 1.0), cmap="inferno", edgecolors=ec, linewidths=0.18)
    pc.set_clim(0.0, 1.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\nElement-averaged d(x,y) [raw range: {vals.min():.2e}..{vals.max():.4f}]")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Phase-Field Damage d (0=intact, 1=broken)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
