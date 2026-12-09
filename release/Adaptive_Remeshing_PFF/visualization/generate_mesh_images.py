#!/usr/bin/env python3
"""generate_mesh_images.py: Generate mesh & element-count / h/l0 visualizations respecting Q4/T3 connectivity."""
import math
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection


def parse_inp_mesh(inp_path):
    nodes, quads, tris = {}, {}, {}
    mode = None
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            s = ln.strip()
            if not s or s.startswith("**"):
                continue
            su = s.upper()
            if su.startswith("*"):
                mode = None
                if su.startswith("*NODE") and not any(su.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")):
                    mode = "NODE"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U11", "TYPE=U1,", "TYPE=CPE4")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "Q4"
                elif su.startswith("*ELEMENT") and any(t in su for t in ("TYPE=U13", "TYPE=U3,", "TYPE=CPE3")):
                    if "UMATELEM" not in su and "OVERLAY" not in su:
                        mode = "T3"
                continue
            parts = [p.strip() for p in s.split(",") if p.strip()]
            if mode == "NODE" and len(parts) >= 3:
                nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4" and len(parts) >= 5:
                quads[int(parts[0])] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3" and len(parts) >= 4:
                tris[int(parts[0])] = tuple(int(p) for p in parts[1:4])
    return nodes, quads, tris


def plot_mesh_h_over_l0(inp_path, l0_mm, out_png, title, dpi=200, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    if not nodes or (not quads and not tris):
        raise ValueError(f"Malformed or empty mesh in {inp_path}")
    polys, vals = [], []
    for dct in (quads, tris):
        for conn in dct.values():
            if any(n not in nodes for n in conn):
                continue
            pts = [nodes[n] for n in conn]
            h = max(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1]) for i in range(len(pts)))
            polys.append(pts)
            vals.append(h / float(l0_mm))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.8, 5.8), dpi=dpi)
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 4.0), cmap="viridis_r", edgecolors=(0.2, 0.2, 0.2, 0.28), linewidths=0.22)
    pc.set_clim(0.0, 4.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\n{len(quads)} Q4 + {len(tris)} T3 ({len(polys)} elems, min h/l0={vals.min():.3f})")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Element size h / l0 (color clipped at 4.0)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png
