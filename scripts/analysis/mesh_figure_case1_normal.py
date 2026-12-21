#!/usr/bin/env python3
"""Mesh figure for Case 1 Normal 1430160 from the benchmark deck."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched/candidate/solve/PK_NORMAL_R3_CASE1.inp"
OUT = ROOT / "figures/normal_baseline_r3"
PNG = OUT / "mesh_case1_normal_1430160.png"
PDF = OUT / "mesh_case1_normal_1430160.pdf"
STATS = OUT / "mesh_case1_normal_1430160_stats.json"


def parse_header() -> dict:
    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        head = [next(f) for _ in range(20)]
    blob = "".join(head)
    m = re.search(r"Elements:\s*(\d+),\s*Nodes:\s*(\d+)\s*\(Quads:\s*(\d+),\s*Tris:\s*(\d+)\)", blob)
    if not m:
        raise RuntimeError("header counts not found")
    l0m = re.search(r"l0\s*=\s*([0-9.eE+-]+)\s*mm", blob)
    u2m = re.search(r"Terminal Displacement:\s*u2\s*=\s*([0-9.eE+-]+)\s*mm", blob)
    return {
        "elements": int(m.group(1)),
        "nodes": int(m.group(2)),
        "quads": int(m.group(3)),
        "tris": int(m.group(4)),
        "l0": float(l0m.group(1)),
        "terminal_u2": float(u2m.group(1)),
    }


def parse_deck():
    nodes = {}
    quads = {}
    tris = {}
    in_nodes = False
    in_phase = False
    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            if line.startswith("*"):
                upper = line.upper()
                in_nodes = upper.startswith("*NODE")
                in_phase = upper.startswith("*ELEMENT") and "PHASE" in upper
                continue
            if in_nodes:
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    nid = int(parts[0])
                    x = float(parts[1])
                    y = float(parts[2])
                    nodes[nid] = (x, y)
            elif in_phase:
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 4:
                    eid = int(parts[0])
                    conn = [int(v) for v in parts[1:]]
                    if len(conn) == 4:
                        quads[eid] = conn
                    elif len(conn) == 3:
                        tris[eid] = conn
    return nodes, quads, tris


def polygon_area(pts):
    n = len(pts)
    s = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def main():
    header = parse_header()
    nodes, quads, tris = parse_deck()

    nelem = len(quads) + len(tris)
    nnode = len(nodes)

    xs = [p[0] for p in nodes.values()]
    ys = [p[1] for p in nodes.values()]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    diag = math.hypot(xmax - xmin, ymax - ymin)

    elem_ids = []
    elem_type = []
    elem_conn = []
    elem_h = []
    elem_cx = []
    elem_cy = []
    for eid, conn in quads.items():
        pts = [nodes[n] for n in conn]
        area = polygon_area(pts)
        h = math.sqrt(area)
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        elem_ids.append(eid)
        elem_type.append("quad")
        elem_conn.append(conn)
        elem_h.append(h)
        elem_cx.append(cx)
        elem_cy.append(cy)
    for eid, conn in tris.items():
        pts = [nodes[n] for n in conn]
        area = polygon_area(pts)
        h = math.sqrt(area)
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        elem_ids.append(eid)
        elem_type.append("tri")
        elem_conn.append(conn)
        elem_h.append(h)
        elem_cx.append(cx)
        elem_cy.append(cy)

    hs = np.asarray(elem_h, dtype=float)
    h_min = float(hs.min())
    h_max = float(hs.max())
    h_median = float(np.median(hs))
    h_p10 = float(np.percentile(hs, 10.0))

    refined_mask = hs <= h_p10
    refined_hs = hs[refined_mask]
    refined_cx = np.asarray(elem_cx)[refined_mask]
    refined_cy = np.asarray(elem_cy)[refined_mask]
    refined_count = int(refined_mask.sum())
    refined_h_min = float(refined_hs.min())
    refined_h_median = float(np.median(refined_hs))
    l0 = float(header["l0"])
    refined_h_over_l0_min = float((refined_hs / l0).min())
    refined_h_over_l0_median = float(np.median(refined_hs / l0))

    # finest 1% elements by h
    order = np.argsort(hs)
    k = max(1, int(round(0.01 * len(hs))))
    finest_idx = order[:k]
    zoom_cx = float(np.mean([elem_cx[i] for i in finest_idx]))
    zoom_cy = float(np.mean([elem_cy[i] for i in finest_idx]))
    window = min(10.0 * l0, 0.03 * diag)

    # mesh segments
    segments = []
    for conn in quads.values():
        pts = [nodes[n] for n in conn]
        for i in range(4):
            segments.append((pts[i], pts[(i + 1) % 4]))
    for conn in tris.values():
        pts = [nodes[n] for n in conn]
        for i in range(3):
            segments.append((pts[i], pts[(i + 1) % 3]))

    OUT.mkdir(parents=True, exist_ok=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))

    for ax in (ax1, ax2):
        lc = LineCollection(segments, colors="0.7", linewidths=0.2, rasterized=True)
        ax.add_collection(lc)
        ax.set_aspect("equal", adjustable="box")

    ax1.set_xlim(xmin, xmax)
    ax1.set_ylim(ymin, ymax)
    ax1.set_title("(a) Full domain", fontsize=10)

    xm = 0.02 * (xmax - xmin); ym = 0.02 * (ymax - ymin)
    ax2.set_xlim(refined_cx.min() - xm, refined_cx.max() + xm)
    ax2.set_ylim(refined_cy.min() - ym, refined_cy.max() + ym)
    ax2.set_title("(b) Refined region (h <= p10) zoom", fontsize=10)

    fig.suptitle(
        "Case 1 Normal 1430160 (mesh from benchmark deck, not ODB rerun)\n"
        f"elements={nelem}, nodes={nnode}; h_min={h_min:.4g}, h_max={h_max:.4g}; "
        f"refined region h/l0 min={refined_h_over_l0_min:.4g}, median={refined_h_over_l0_median:.4g}",
        fontsize=10,
    )
    fig.text(
        0.5,
        0.01,
        "Caption: Mesh is taken directly from the benchmark deck PK_NORMAL_R3_CASE1.inp; "
        "thin grey edges show element boundaries only (no contours).",
        ha="center",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))

    fig.savefig(PNG, dpi=200)
    fig.savefig(PDF)
    plt.close(fig)

    discrepancies = []
    if header["elements"] != nelem:
        discrepancies.append(f"elements: header={header['elements']} parsed={nelem}")
    if header["nodes"] != nnode:
        discrepancies.append(f"nodes: header={header['nodes']} parsed={nnode}")
    if header["quads"] != len(quads):
        discrepancies.append(f"quads: header={header['quads']} parsed={len(quads)}")
    if header["tris"] != len(tris):
        discrepancies.append(f"tris: header={header['tris']} parsed={len(tris)}")

    sha256 = hashlib.sha256(DECK.read_bytes()).hexdigest()

    stats = {
        "deck_path": str(DECK),
        "deck_sha256": sha256,
        "header_claims": header,
        "parsed_counts": {
            "nodes": nnode,
            "elements": nelem,
            "quads": len(quads),
            "tris": len(tris),
        },
        "count_verification": {
            "elements_match": header["elements"] == nelem,
            "nodes_match": header["nodes"] == nnode,
            "quads_match": header["quads"] == len(quads),
            "tris_match": header["tris"] == len(tris),
            "discrepancies": discrepancies,
        },
        "h_stats": {
            "h_min": h_min,
            "h_max": h_max,
            "h_median": h_median,
            "h_p10": h_p10,
        },
        "refined_region": {
            "definition": "elements with h <= h_p10",
            "element_count": refined_count,
            "h_min": refined_h_min,
            "h_median": refined_h_median,
            "h_over_l0_min": refined_h_over_l0_min,
            "h_over_l0_median": refined_h_over_l0_median,
        },
        "l0": l0,
        "model_used": "reflection/beam-contributor:free (free-worker, reported GPT-5); coordinated verification commandcode-deepseek-v4.1-flash",
    }

    STATS.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()

