#!/usr/bin/env python3
"""generate_damage_contours.py: Strict spatial phase-field damage contour renderer (RELEASE-G08)."""
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from generate_mesh_images import parse_inp_mesh


def plot_damage_polygons(nodes, elems, d_map, out_png, title, dpi=180, mesh_overlay=True, zoom=None):
    polys, vals = [], []
    raw_node_vals = []
    for conn in elems:
        for n in conn:
            if n not in nodes or n not in d_map:
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: incomplete node/damage coverage for node {n}")
            dv = float(d_map[n])
            if not math.isfinite(dv):
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: non-finite damage at node {n}")
            raw_node_vals.append(dv)
        polys.append([nodes[n] for n in conn])
        vals.append(float(np.mean([d_map[n] for n in conn])))
    vals = np.asarray(vals, dtype=np.float64)
    raw_min, raw_max = float(min(raw_node_vals)), float(max(raw_node_vals))
    fig, ax = plt.subplots(figsize=(6.4, 5.6), dpi=dpi)
    ec = (0.35, 0.35, 0.35, 0.18) if mesh_overlay else "none"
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
    ax.set_title(f"{title}\nElement-avg d(x,y) | {len(polys)} elems | raw nodal d=[{raw_min:.2e}, {raw_max:.4f}]")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Phase-Field Damage d (display [0,1])")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_damage_from_npz(inp_path, npz_path, field_key, out_png, title, dpi=180, mesh_overlay=True, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    elems = list(quads.values()) + list(tris.values())
    phase_nids_mesh = set(n for c in elems for n in c)
    z = np.load(npz_path)
    p_nids = [int(n) for n in z["phase_nids"]]
    if len(p_nids) != len(set(p_nids)):
        raise ValueError(f"Duplicate phase_nids in {npz_path}")
    if set(p_nids) != phase_nids_mesh:
        raise ValueError(f"RELEASE-G08 FAIL-CLOSED: NPZ phase_nids ({len(p_nids)}) != mesh phase nodes ({len(phase_nids_mesh)})")
    arr = np.asarray(z[field_key], dtype=np.float64)
    if len(arr) != len(p_nids):
        raise ValueError(f"Field {field_key} length mismatch vs phase_nids in {npz_path}")
    d_map = {n: float(v) for n, v in zip(p_nids, arr)}
    return plot_damage_polygons(nodes, elems, d_map, out_png, title, dpi=dpi, mesh_overlay=mesh_overlay, zoom=zoom)
