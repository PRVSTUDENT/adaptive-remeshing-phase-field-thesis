"""Mesh figure for Case 4 Normal job 1430588 (RUNNING): deck mesh only, no solution."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

ROOT = Path(__file__).resolve().parents[2]
DECK = ROOT / "models" / "pandey_kumar_mode1" / "normal_baseline_20261217" / "benchmark_longq" / "case4" / "solve" / "PK_NORMAL_R3_CASE4.inp"
OUT = ROOT / "figures" / "normal_baseline_r3"
BASE = "mesh_case4_normal_1430588_JOB_RUNNING"

L0_FALLBACK = 0.0080


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_header(text_head: str):
    claims = {}
    m = re.search(r"Elements:\s*(\d+),\s*Nodes:\s*(\d+)\s*\(Quads:\s*(\d+),\s*Tris:\s*(\d+)\)", text_head)
    if m:
        claims["elements"] = int(m.group(1))
        claims["nodes"] = int(m.group(2))
        claims["quads"] = int(m.group(3))
        claims["tris"] = int(m.group(4))
    m = re.search(r"l0\s*=\s*([\d.eE+-]+)", text_head)
    if m:
        claims["l0"] = float(m.group(1))
    m = re.search(r"u2\s*=\s*([\d.eE+-]+)", text_head)
    if m:
        claims["terminal_u2"] = float(m.group(1))
    return claims


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # read header
    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        head_lines = [next(f) for _ in range(20)]
    header_text = "".join(head_lines)
    header_claims = parse_header(header_text)
    l0 = header_claims.get("l0", L0_FALLBACK)

    # stream parse
    nodes = {}  # id -> (x, y)
    quads = []  # list of node-id tuples
    tris = []
    in_node = False
    in_quad = False
    in_tri = False

    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not s:
                continue
            up = s.upper()
            if up.startswith("*NODE") and "OUTPUT" not in up:
                in_node = True
                in_quad = in_tri = False
                continue
            if up.startswith("*ELEMENT") and "OUTPUT" not in up:
                in_node = False
                in_quad = "PHASE_QUAD" in up
                in_tri = "PHASE_TRI" in up
                continue
            if up.startswith("*") or up.startswith("**"):
                # section boundary
                in_node = in_quad = in_tri = False
                continue
            if in_node:
                parts = [p.strip() for p in s.split(",")]
                if len(parts) >= 3:
                    try:
                        nid = int(parts[0])
                        x = float(parts[1])
                        y = float(parts[2])
                        nodes[nid] = (x, y)
                    except ValueError:
                        pass
                continue
            if in_quad:
                parts = [p.strip() for p in s.split(",")]
                if len(parts) >= 5:
                    try:
                        nids = [int(p) for p in parts[1:5]]
                        quads.append(tuple(nids))
                    except ValueError:
                        pass
                continue
            if in_tri:
                parts = [p.strip() for p in s.split(",")]
                if len(parts) >= 4:
                    try:
                        nids = [int(p) for p in parts[1:4]]
                        tris.append(tuple(nids))
                    except ValueError:
                        pass
                continue

    # areas
    def tri_area(nids):
        (x1, y1) = nodes[nids[0]]
        (x2, y2) = nodes[nids[1]]
        (x3, y3) = nodes[nids[2]]
        return 0.5 * abs(x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))

    def quad_area(nids):
        pts = [nodes[n] for n in nids]
        ssum = 0.0
        for i in range(4):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % 4]
            ssum += x1 * y2 - x2 * y1
        return 0.5 * abs(ssum)

    nq = len(quads)
    nt = len(tris)
    nelem = nq + nt
    h = np.empty(nelem, dtype=float)
    centroids = np.empty((nelem, 2), dtype=float)
    idx = 0
    for nids in quads:
        h[idx] = math.sqrt(quad_area(nids))
        pts = [nodes[n] for n in nids]
        centroids[idx, 0] = sum(p[0] for p in pts) / 4.0
        centroids[idx, 1] = sum(p[1] for p in pts) / 4.0
        idx += 1
    for nids in tris:
        h[idx] = math.sqrt(tri_area(nids))
        pts = [nodes[n] for n in nids]
        centroids[idx, 0] = sum(p[0] for p in pts) / 3.0
        centroids[idx, 1] = sum(p[1] for p in pts) / 3.0
        idx += 1

    h_min = float(h.min())
    h_max = float(h.max())
    h_median = float(np.median(h))
    h_p10 = float(np.percentile(h, 10.0))

    refined_mask = h <= h_p10
    refined_h = h[refined_mask]
    refined_count = int(refined_mask.sum())
    refined_h_min = float(refined_h.min())
    refined_h_median = float(np.median(refined_h))

    # finest 1%
    k = max(1, int(round(0.01 * nelem)))
    order = np.argsort(h)
    finest_idx = order[:k]
    finest_centroid = centroids[int(finest_idx[0])]

    xs = np.array([v[0] for v in nodes.values()], dtype=float)
    ys = np.array([v[1] for v in nodes.values()], dtype=float)
    xmin, xmax = float(xs.min()), float(xs.max())
    ymin, ymax = float(ys.min()), float(ys.max())
    diag = math.hypot(xmax - xmin, ymax - ymin)
    window = min(10.0 * l0, 0.03 * diag)
    half = window / 2.0
    cx, cy = float(finest_centroid[0]), float(finest_centroid[1])
    xlim = (cx - half, cx + half)
    ylim = (cy - half, cy + half)

    # segments for mesh edges
    n_edges = 4 * nq + 3 * nt
    segs = np.empty((n_edges, 2, 2), dtype=float)
    e = 0
    for nids in quads:
        pts = [nodes[n] for n in nids]
        for i in range(4):
            segs[e, 0, 0] = pts[i][0]; segs[e, 0, 1] = pts[i][1]
            segs[e, 1, 0] = pts[(i + 1) % 4][0]; segs[e, 1, 1] = pts[(i + 1) % 4][1]
            e += 1
    for nids in tris:
        pts = [nodes[n] for n in nids]
        for i in range(3):
            segs[e, 0, 0] = pts[i][0]; segs[e, 0, 1] = pts[i][1]
            segs[e, 1, 0] = pts[(i + 1) % 3][0]; segs[e, 1, 1] = pts[(i + 1) % 3][1]
            e += 1

    # discrepancies
    discrepancies = []
    if header_claims.get("nodes") is not None and len(nodes) != header_claims["nodes"]:
        discrepancies.append(
            f"node count parsed {len(nodes)} vs header {header_claims['nodes']} "
            f"(delta {len(nodes) - header_claims['nodes']})"
        )
    if header_claims.get("elements") is not None and nelem != header_claims["elements"]:
        discrepancies.append(
            f"phase element count parsed {nelem} vs header {header_claims['elements']} "
            f"(delta {nelem - header_claims['elements']})"
        )
    if header_claims.get("quads") is not None and nq != header_claims["quads"]:
        discrepancies.append(f"quad count parsed {nq} vs header {header_claims['quads']}")
    if header_claims.get("tris") is not None and nt != header_claims["tris"]:
        discrepancies.append(f"tri count parsed {nt} vs header {header_claims['tris']}")
    if 999999 in nodes:
        discrepancies.append("parsed node set includes reference node 999999 (RP) not counted in header's 139250 physical nodes")

    caption = (
        "Case 4 Normal 1430588 - JOB RUNNING (mesh from benchmark deck; no solution) | "
        f"elements={nelem}, nodes={len(nodes)} | h_min={h_min:.6g}, h_max={h_max:.6g} | "
        f"refined h/l0 min={refined_h_min / l0:.6g}, median={refined_h_median / l0:.6g}"
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
    lc1 = LineCollection(segs, colors="0.7", linewidths=0.15, rasterized=True)
    ax1.add_collection(lc1)
    ax1.set_xlim(xmin, xmax)
    ax1.set_ylim(ymin, ymax)
    ax1.set_aspect("equal")
    ax1.set_title("(a) Full domain (seven-hole plate)")
    ax1.set_xlabel("x")
    ax1.set_ylabel("y")

    lc2 = LineCollection(segs, colors="0.7", linewidths=0.25, rasterized=True)
    ax2.add_collection(lc2)
    rc = centroids[refined_mask]; xm = 0.02 * (xmax - xmin); ym = 0.02 * (ymax - ymin)
    ax2.set_xlim(rc[:, 0].min() - xm, rc[:, 0].max() + xm)
    ax2.set_ylim(rc[:, 1].min() - ym, rc[:, 1].max() + ym)
    ax2.set_aspect("equal")
    ax2.set_title("(b) Refined region (h <= p10) zoom")

    fig.suptitle(caption.replace(" | ", chr(10)), fontsize=8.2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.86))

    png_path = OUT / f"{BASE}.png"
    pdf_path = OUT / f"{BASE}.pdf"
    fig.savefig(png_path, dpi=200)
    fig.savefig(pdf_path, dpi=200)
    plt.close(fig)

    stats = {
        "deck_path": str(DECK),
        "deck_sha256": sha256_file(DECK),
        "header_claims": header_claims,
        "parsed_counts": {
            "nodes": len(nodes),
            "elements": nelem,
            "quads_4node": nq,
            "tris_3node": nt,
        },
        "discrepancies": discrepancies,
        "bounding_box": {"xmin": xmin, "xmax": xmax, "ymin": ymin, "ymax": ymax},
        "h_stats": {
            "h_min": h_min,
            "h_max": h_max,
            "h_median": h_median,
            "h_p10": h_p10,
        },
        "refined_region": {
            "definition": "h <= h_p10",
            "element_count": refined_count,
            "h_min": refined_h_min,
            "h_median": refined_h_median,
            "h_over_l0_min": refined_h_min / l0,
            "h_over_l0_median": refined_h_median / l0,
        },
        "l0": l0,
        "terminal_u2_header": header_claims.get("terminal_u2"),
        "finest_1pct": {
            "count": k,
            "centroid": [cx, cy],
        },
        "zoom": {
            "window": window,
            "xlim": [xlim[0], xlim[1]],
            "ylim": [ylim[0], ylim[1]],
        },
        "visual_downsampling": "none (all phase-element edges drawn)",
        "status": "JOB_RUNNING",
        "job_id": "1430588",
        "model_used": "reflection/beam-contributor:free (free-worker); coordinated verification commandcode-deepseek-v4.1-flash",
    }

    stats_path = OUT / f"{BASE}_stats.json"
    stats_path.write_text(json.dumps(stats, indent=2), encoding="utf-8")

    print(json.dumps(stats, indent=2))
    print("PNG:", png_path)
    print("PDF:", pdf_path)
    print("STATS:", stats_path)


if __name__ == "__main__":
    main()
