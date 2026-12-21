#!/usr/bin/env python3
"""Mesh figure for the abandoned/partial Case 3 Normal benchmark deck (job 1430156)."""
from __future__ import print_function, division

import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "models" / "pandey_kumar_mode1" / "normal_baseline_20261217" / "benchmark_36h" / "case3" / "solve" / "PK_NORMAL_R3_CASE3.inp"
OUT_DIR = ROOT / "figures" / "normal_baseline_r3"
PNG = OUT_DIR / "mesh_case3_normal_1430156_ABANDONED_PARTIAL.png"
PDF = OUT_DIR / "mesh_case3_normal_1430156_ABANDONED_PARTIAL.pdf"
JSON = OUT_DIR / "mesh_case3_normal_1430156_ABANDONED_PARTIAL_stats.json"

STATUS = "ABANDONED_PARTIAL"
MODEL_USED = "reflection/beam-contributor:free (free-worker); coordinated verification commandcode-deepseek-v4.1-flash"
JOB_ID = "1430156"
L0_FALLBACK = 0.2850


def parse_header(lines):
    text = "\n".join(lines)
    def grab(rx, cast=float):
        import re
        m = re.search(rx, text, re.IGNORECASE)
        return cast(m.group(1)) if m else None
    import re
    el = re.search(r"Elements:\s*(\d+)", text)
    nd = re.search(r"Nodes:\s*(\d+)", text)
    qd = re.search(r"Quads:\s*(\d+)", text)
    tr = re.search(r"Tris:\s*(\d+)", text)
    l0 = re.search(r"l0\s*=\s*([0-9.eE+-]+)", text)
    u2 = re.search(r"u2\s*=\s*([0-9.eE+-]+)", text)
    return {
        "elements": int(el.group(1)) if el else None,
        "nodes": int(nd.group(1)) if nd else None,
        "quads": int(qd.group(1)) if qd else None,
        "tris": int(tr.group(1)) if tr else None,
        "l0": float(l0.group(1)) if l0 else L0_FALLBACK,
        "terminal_u2": float(u2.group(1)) if u2 else None,
    }


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as bf:
        for chunk in iter(lambda: bf.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    # Hash pass
    deck_sha = sha256_file(DECK)

    # Parse header (first 30 lines) without loading whole file
    with open(DECK, "r", encoding="utf-8") as f:
        head_lines = [f.readline() for _ in range(30)]
    header_claims = parse_header(head_lines)
    l0 = header_claims.get("l0") or L0_FALLBACK

    # Stream parse
    node_ids = []
    xs = []
    ys = []
    phase_quads = []
    phase_tris = []

    in_nodes = False
    phase_n = None

    with open(DECK, "r", encoding="utf-8") as f:
        for raw in f:
            s = raw.strip()
            if not s:
                continue
            if s.startswith("**"):
                continue
            if s.startswith("*"):
                up = s.upper()
                if up.startswith("*NODE"):
                    in_nodes = True
                    phase_n = None
                elif up.startswith("*ELEMENT"):
                    in_nodes = False
                    if "PHASE_QUAD" in up:
                        phase_n = 4
                    elif "PHASE_TRI" in up:
                        phase_n = 3
                    else:
                        phase_n = None
                else:
                    in_nodes = False
                    phase_n = None
                continue

            if in_nodes:
                parts = [p.strip() for p in s.split(",")]
                parts = [p for p in parts if p]
                if len(parts) < 3:
                    continue
                try:
                    nid = int(parts[0])
                    x = float(parts[1])
                    y = float(parts[2])
                except ValueError:
                    continue
                node_ids.append(nid)
                xs.append(x)
                ys.append(y)
            elif phase_n in (3, 4):
                parts = [p.strip() for p in s.split(",")]
                parts = [p for p in parts if p]
                if not parts:
                    continue
                try:
                    _eid = int(parts[0])
                    conn = [int(p) for p in parts[1:]]
                except ValueError:
                    continue
                if len(conn) != phase_n:
                    continue
                if phase_n == 4:
                    phase_quads.append(conn)
                else:
                    phase_tris.append(conn)

    # Node arrays
    node_ids_arr = np.asarray(node_ids, dtype=np.int64)
    X = np.asarray(xs, dtype=np.float64)
    Y = np.asarray(ys, dtype=np.float64)
    coords = np.column_stack((X, Y))

    id_to_idx = {nid: i for i, nid in enumerate(node_ids)}

    quad_conn = np.asarray(phase_quads, dtype=np.int64) if phase_quads else np.zeros((0, 4), dtype=np.int64)
    tri_conn = np.asarray(phase_tris, dtype=np.int64) if phase_tris else np.zeros((0, 3), dtype=np.int64)

    quad_idx = np.asarray([[id_to_idx[n] for n in row] for row in phase_quads], dtype=np.int64) if phase_quads else np.zeros((0, 4), dtype=np.int64)
    tri_idx = np.asarray([[id_to_idx[n] for n in row] for row in phase_tris], dtype=np.int64) if phase_tris else np.zeros((0, 3), dtype=np.int64)

    # Areas
    if quad_idx.shape[0] > 0:
        qpts = coords[quad_idx]  # (n,4,2)
        qx = qpts[:, :, 0]
        qy = qpts[:, :, 1]
        qx_next = np.roll(qx, -1, axis=1)
        qy_next = np.roll(qy, -1, axis=1)
        qarea = 0.5 * np.abs(np.sum(qx * qy_next - qx_next * qy, axis=1))
    else:
        qarea = np.zeros(0, dtype=np.float64)

    if tri_idx.shape[0] > 0:
        tpts = coords[tri_idx]
        tx0 = tpts[:, 0, 0]; ty0 = tpts[:, 0, 1]
        tx1 = tpts[:, 1, 0]; ty1 = tpts[:, 1, 1]
        tx2 = tpts[:, 2, 0]; ty2 = tpts[:, 2, 1]
        tarea = 0.5 * np.abs((tx1 - tx0) * (ty2 - ty0) - (tx2 - tx0) * (ty1 - ty0))
    else:
        tarea = np.zeros(0, dtype=np.float64)

    h_quad = np.sqrt(np.clip(qarea, 0.0, None))
    h_tri = np.sqrt(np.clip(tarea, 0.0, None))
    h_all = np.concatenate([h_quad, h_tri])

    # Centroids
    if quad_idx.shape[0] > 0:
        qcent = coords[quad_idx].mean(axis=1)
    else:
        qcent = np.zeros((0, 2), dtype=np.float64)
    if tri_idx.shape[0] > 0:
        tcent = coords[tri_idx].mean(axis=1)
    else:
        tcent = np.zeros((0, 2), dtype=np.float64)
    cent_all = np.concatenate([qcent, tcent], axis=0)

    n_quad = int(quad_conn.shape[0])
    n_tri = int(tri_conn.shape[0])
    n_elem = n_quad + n_tri
    n_node = int(coords.shape[0])

    # Bounding box (parsed nodes)
    bbox = {
        "min_x": float(X.min()),
        "max_x": float(X.max()),
        "min_y": float(Y.min()),
        "max_y": float(Y.max()),
    }
    diag = math.hypot(bbox["max_x"] - bbox["min_x"], bbox["max_y"] - bbox["min_y"])

    # h stats
    h_min = float(h_all.min())
    h_max = float(h_all.max())
    h_median = float(np.median(h_all))
    h_p10 = float(np.percentile(h_all, 10.0))
    h_mean = float(h_all.mean())

    # Refined region: h <= h_p10
    refined_mask = h_all <= h_p10
    h_ref = h_all[refined_mask]
    refined = {
        "definition": "h <= h_p10",
        "h_p10": h_p10,
        "element_count": int(refined_mask.sum()),
        "h_min": float(h_ref.min()),
        "h_median": float(np.median(h_ref)),
        "h_min_over_l0": float(h_ref.min() / l0),
        "h_median_over_l0": float(np.median(h_ref) / l0),
    }

    # Finest 1% elements
    thr_1pct = float(np.percentile(h_all, 1.0))
    finest_mask = h_all <= thr_1pct
    finest_centroid = cent_all[int(np.argmin(h_all))]
    cx = float(finest_centroid[0])
    cy = float(finest_centroid[1])
    window = min(10.0 * l0, 0.03 * diag)

    # Discrepancies
    discrepancies = []
    hc = header_claims
    if hc.get("elements") is not None and hc["elements"] != n_elem:
        discrepancies.append("elements: header=%d parsed=%d" % (hc["elements"], n_elem))
    if hc.get("nodes") is not None and hc["nodes"] != n_node:
        discrepancies.append("nodes: header=%d parsed=%d" % (hc["nodes"], n_node))
    if hc.get("quads") is not None and hc["quads"] != n_quad:
        discrepancies.append("quads: header=%d parsed=%d" % (hc["quads"], n_quad))
    if hc.get("tris") is not None and hc["tris"] != n_tri:
        discrepancies.append("tris: header=%d parsed=%d" % (hc["tris"], n_tri))
    # note RP node
    if n_node == (hc.get("nodes") or 0) + 1:
        discrepancies.append("node count includes RP node 999999 (not counted in header's physical node count)")

    # No display downsampling: every phase element edge is drawn.
    display_indices = np.arange(n_elem)

    def build_segments(global_indices):
        segs = []
        for gi in global_indices:
            if gi < n_quad:
                ci = quad_idx[gi]
            else:
                ci = tri_idx[gi - n_quad]
            pts = coords[ci]
            m = pts.shape[0]
            for k in range(m):
                segs.append([pts[k], pts[(k + 1) % m]])
        return segs

    segs_full = build_segments(display_indices)
    zoom_indices = np.arange(n_elem)
    segs_zoom = build_segments(zoom_indices)

    # Plot
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 2, figsize=(12.0, 6.0))
    lc_full = LineCollection(segs_full, colors="0.7", linewidths=0.1, rasterized=True)
    axes[0].add_collection(lc_full)
    axes[0].autoscale()
    axes[0].set_aspect("equal", adjustable="box")
    axes[0].set_title("(a) Full domain")

    lc_zoom = LineCollection(segs_zoom, colors="0.7", linewidths=0.35, rasterized=True)
    axes[1].add_collection(lc_zoom)
    rc = cent_all[finest_mask]; xm = 0.02 * (bbox["max_x"] - bbox["min_x"]); ym = 0.02 * (bbox["max_y"] - bbox["min_y"])
    axes[1].set_xlim(rc[:, 0].min() - xm, rc[:, 0].max() + xm)
    axes[1].set_ylim(rc[:, 1].min() - ym, rc[:, 1].max() + ym)
    axes[1].set_aspect("equal", adjustable="box")
    axes[1].set_title("(b) Refined region (h <= p10) zoom")

    title = "ABANDONED/PARTIAL - Case 3 Normal benchmark deck 1430156 (user-stopped at 29 h 09 m; no completed normal run)"
    fig.suptitle(title, fontsize=11)

    caption = (
        "Elements: %d, Nodes: %d; h_min=%.4g, h_max=%.4g (mm). "
        "Refined (h<=h_p10=%.4g): h/l0 min=%.4g, median=%.4g. "
        "mesh from benchmark deck, not an ODB rerun. "
        "All phase-element edges drawn; statistics use all elements."
        % (n_elem, n_node, h_min, h_max, h_p10,
           refined["h_min_over_l0"], refined["h_median_over_l0"])
    )
    fig.text(0.5, 0.01, caption, ha="center", va="bottom", fontsize=8)

    fig.tight_layout(rect=[0, 0.06, 1, 0.95])
    fig.savefig(PNG, dpi=200)
    fig.savefig(PDF)
    plt.close(fig)

    stats = {
        "deck_path": "models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case3/solve/PK_NORMAL_R3_CASE3.inp",
        "deck_sha256": deck_sha,
        "status": STATUS,
        "model_used": MODEL_USED,
        "job_id": JOB_ID,
        "run_status": "user-stopped at 29 h 09 m of 36 h",
        "header_claims": {
            "elements": hc.get("elements"),
            "nodes": hc.get("nodes"),
            "quads": hc.get("quads"),
            "tris": hc.get("tris"),
            "l0": hc.get("l0"),
            "terminal_u2": hc.get("terminal_u2"),
        },
        "parsed_counts": {
            "node_count": n_node,
            "element_count": n_elem,
            "quad_count": n_quad,
            "tri_count": n_tri,
        },
        "discrepancies": discrepancies,
        "l0": l0,
        "bounding_box": bbox,
        "bounding_box_diagonal": diag,
        "h_stats": {
            "h_min": h_min,
            "h_max": h_max,
            "h_median": h_median,
            "h_mean": h_mean,
            "h_p10": h_p10,
        },
        "refined_region": refined,
        "finest_1_percent": {
            "threshold_h": thr_1pct,
            "element_count": int(finest_mask.sum()),
            "centroid": [cx, cy],
        },
        "zoom_window": {
            "definition": "min(10*l0, 3% bbox diagonal)",
            "value": float(window),
            "centroid": [cx, cy],
        },
        "downsampling": {
            "panel": "none",
            "method": "all phase-element edges drawn",
            "n_elements_plotted": int(n_elem),
            "n_elements_total": int(n_elem),
            "n_segments_plotted": int(len(segs_full)),
            "note": "No display downsampling; all statistics use all elements.",
        },
        "outputs": {
            "png": str(PNG.relative_to(ROOT)).replace("\\", "/"),
            "pdf": str(PDF.relative_to(ROOT)).replace("\\", "/"),
            "stats_json": str(JSON.relative_to(ROOT)).replace("\\", "/"),
        },
    }

    with open(JSON, "w", encoding="utf-8") as jf:
        json.dump(stats, jf, indent=2)
        jf.write("\n")

    print(json.dumps(stats, indent=2))
    print("WROTE", PNG, os.path.getsize(PNG))
    print("WROTE", PDF, os.path.getsize(PDF))
    print("WROTE", JSON, os.path.getsize(JSON))


if __name__ == "__main__":
    main()

