#!/usr/bin/env python3
"""generate_mesh_images.py: Strict Q4/T3 mesh & h/l0 renderer from .inp or cycle JSON."""
import json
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
                nid = int(parts[0])
                if nid in nodes:
                    raise ValueError(f"Duplicate node ID {nid} in {inp_path}")
                nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4" and len(parts) >= 5:
                eid = int(parts[0])
                if eid in quads:
                    raise ValueError(f"Duplicate quad ID {eid} in {inp_path}")
                quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3" and len(parts) >= 4:
                eid = int(parts[0])
                if eid in tris:
                    raise ValueError(f"Duplicate tri ID {eid} in {inp_path}")
                tris[eid] = tuple(int(p) for p in parts[1:4])
    return nodes, quads, tris


def load_cycle_json_mesh_and_damage(json_path):
    """Strict loader for authentic extracted cycle JSON (node_coords, elements, d_nodal)."""
    with open(json_path, "r", encoding="utf-8") as fh:
        obj = json.load(fh)
    raw_nodes = obj["node_coords"]
    raw_elems = obj["elements"]
    raw_d = obj["d_nodal"]
    nodes = {}
    if isinstance(raw_nodes, dict):
        for k, v in raw_nodes.items():
            nid = int(k)
            x, y = float(v[0]), float(v[1])
            if not (math.isfinite(x) and math.isfinite(y)):
                raise ValueError(f"Non-finite coordinate at node {nid} in {json_path}")
            nodes[nid] = (x, y)
    else:
        for idx, v in enumerate(raw_nodes, 1):
            nodes[idx] = (float(v[0]), float(v[1]))
    d_map = {}
    if isinstance(raw_d, dict):
        for k, v in raw_d.items():
            nid = int(k)
            fv = float(v)
            if not math.isfinite(fv):
                raise ValueError(f"Non-finite damage at node {nid} in {json_path}")
            d_map[nid] = fv
    else:
        for idx, v in enumerate(raw_d, 1):
            d_map[idx] = float(v)

    elems = []
    it = raw_elems.values() if isinstance(raw_elems, dict) else raw_elems
    for conn in it:
        c = [int(n) for n in conn]
        if len(c) not in (3, 4):
            raise ValueError(f"Unsupported element connectivity length {len(c)} in {json_path}")
        for n in c:
            if n not in nodes or n not in d_map:
                raise ValueError(f"RELEASE-G08 FAIL-CLOSED: missing node/damage binding for node {n} in {json_path}")
        elems.append(c)
    return nodes, elems, d_map, obj


def plot_mesh_polygons(nodes, elems, l0_mm, out_png, title, dpi=180, zoom=None):
    polys, vals = [], []
    for conn in elems:
        pts = [nodes[n] for n in conn]
        h = max(math.hypot(pts[(i + 1) % len(pts)][0] - pts[i][0], pts[(i + 1) % len(pts)][1] - pts[i][1]) for i in range(len(pts)))
        polys.append(pts)
        vals.append(h / float(l0_mm))
    vals = np.asarray(vals, dtype=np.float64)
    fig, ax = plt.subplots(figsize=(6.4, 5.6), dpi=dpi)
    pc = PolyCollection(polys, array=np.clip(vals, 0.0, 4.0), cmap="viridis_r", edgecolors=(0.15, 0.15, 0.15, 0.28), linewidths=0.2)
    pc.set_clim(0.0, 4.0)
    ax.add_collection(pc)
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    ax.set_xlim(*(zoom[0] if zoom else (min(xs), max(xs))))
    ax.set_ylim(*(zoom[1] if zoom else (min(ys), max(ys))))
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)")
    ax.set_ylabel("y (mm)")
    ax.set_title(f"{title}\n{len(polys)} elems | min h/l0={vals.min():.3f}, median={np.median(vals):.3f} (l0={l0_mm} mm)")
    cb = plt.colorbar(pc, ax=ax, fraction=0.046, pad=0.03)
    cb.set_label("Element size h / l0 (color clipped at 4.0)")
    plt.tight_layout()
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)
    return out_png


def plot_mesh_h_over_l0(inp_path, l0_mm, out_png, title, dpi=180, zoom=None):
    nodes, quads, tris = parse_inp_mesh(inp_path)
    elems = list(quads.values()) + list(tris.values())
    if not nodes or not elems:
        raise ValueError(f"Malformed or empty mesh in {inp_path}")
    return plot_mesh_polygons(nodes, elems, l0_mm, out_png, title, dpi=dpi, zoom=zoom)
