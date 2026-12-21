"""Mesh figure for Case 2 Normal 1430228 from the benchmark deck (mesh only)."""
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
DECK = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/benchmark_36h/case2/solve/PK_NORMAL_R3_CASE2.inp"
OUT = ROOT / "figures/normal_baseline_r3"
BASE = "mesh_case2_normal_1430228"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        header_text = "".join(next(f) for _ in range(20))
    m = re.search(r"Elements:\s*(\d+),\s*Nodes:\s*(\d+)\s*\(Quads:\s*(\d+),\s*Tris:\s*(\d+)\)", header_text)
    claims = {
        "elements": int(m.group(1)),
        "nodes": int(m.group(2)),
        "quads": int(m.group(3)),
        "tris": int(m.group(4)),
        "l0": float(re.search(r"l0\s*=\s*([\d.eE+-]+)", header_text).group(1)),
        "terminal_u2": float(re.search(r"Terminal Displacement:\s*u2\s*=\s*([\d.eE+-]+)", header_text).group(1)),
    }
    l0 = claims["l0"]

    nodes = {}
    quads = []
    tris = []
    in_node = in_q = in_t = False
    with DECK.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if not s:
                continue
            up = s.upper()
            if up.startswith("*NODE") and "OUTPUT" not in up:
                in_node, in_q, in_t = True, False, False
                continue
            if up.startswith("*ELEMENT") and "OUTPUT" not in up:
                in_node = False
                in_q = "PHASE_QUAD" in up
                in_t = "PHASE_TRI" in up
                continue
            if up.startswith("*"):
                in_node = in_q = in_t = False
                continue
            parts = [p.strip() for p in s.split(",")]
            if in_node and len(parts) >= 3:
                try:
                    nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
                except ValueError:
                    pass
            elif in_q and len(parts) >= 5:
                try:
                    quads.append(tuple(int(p) for p in parts[1:5]))
                except ValueError:
                    pass
            elif in_t and len(parts) >= 4:
                try:
                    tris.append(tuple(int(p) for p in parts[1:4]))
                except ValueError:
                    pass

    def area(ids):
        pts = [nodes[n] for n in ids]
        s = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            s += x1 * y2 - x2 * y1
        return 0.5 * abs(s)

    nelem = len(quads) + len(tris)
    h = np.empty(nelem)
    cent = np.empty((nelem, 2))
    idx = 0
    for ids in quads:
        h[idx] = math.sqrt(area(ids))
        cent[idx] = np.mean([nodes[n] for n in ids], axis=0)
        idx += 1
    for ids in tris:
        h[idx] = math.sqrt(area(ids))
        cent[idx] = np.mean([nodes[n] for n in ids], axis=0)
        idx += 1

    h_min, h_max = float(h.min()), float(h.max())
    h_med, h_p10 = float(np.median(h)), float(np.percentile(h, 10.0))
    mask = h <= h_p10
    refined = h[mask]
    k = max(1, int(round(0.01 * nelem)))
    finest = np.argsort(h)[:k]
    imin = int(finest[0])
    cx, cy = cent[imin]

    xs = np.array([v[0] for v in nodes.values()])
    ys = np.array([v[1] for v in nodes.values()])
    xmin, xmax, ymin, ymax = float(xs.min()), float(xs.max()), float(ys.min()), float(ys.max())
    diag = math.hypot(xmax - xmin, ymax - ymin)
    window = min(10.0 * l0, 0.03 * diag)
    half = window / 2.0

    segs = np.empty((4 * len(quads) + 3 * len(tris), 2, 2))
    e = 0
    for ids in quads:
        pts = [nodes[n] for n in ids]
        for i in range(4):
            segs[e] = (pts[i], pts[(i + 1) % 4])
            e += 1
    for ids in tris:
        pts = [nodes[n] for n in ids]
        for i in range(3):
            segs[e] = (pts[i], pts[(i + 1) % 3])
            e += 1

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
    for ax, lw in ((ax1, 0.15), (ax2, 0.3)):
        ax.add_collection(LineCollection(segs, colors="0.65", linewidths=lw, rasterized=True))
        ax.set_aspect("equal", adjustable="box")
    ax1.set_xlim(xmin, xmax)
    ax1.set_ylim(ymin, ymax)
    ax1.set_title("(a) Full domain")
    rc = cent[mask]; xm = 0.02 * (xmax - xmin); ym = 0.02 * (ymax - ymin)
    ax2.set_xlim(rc[:, 0].min() - xm, rc[:, 0].max() + xm)
    ax2.set_ylim(rc[:, 1].min() - ym, rc[:, 1].max() + ym)
    ax2.set_title("(b) Refined region (h <= p10) zoom")
    fig.suptitle(
        "Case 2 Normal 1430228 - mesh from benchmark deck (not an ODB rerun)\n"
        f"elements={nelem}, nodes={len(nodes)} | h_min={h_min:.4g}, h_max={h_max:.4g} | "
        f"refined h/l0 min={refined.min() / l0:.4g}, median={np.median(refined) / l0:.4g}",
        fontsize=9.5,
    )
    fig.text(0.5, 0.01,
             f"Caption: deck PK_NORMAL_R3_CASE2.inp, l0={l0} (deck units); refined region = elements with h <= p10; "
             "thin grey element edges only.",
             ha="center", fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.93))
    fig.savefig(OUT / f"{BASE}.png", dpi=200)
    fig.savefig(OUT / f"{BASE}.pdf")
    plt.close(fig)

    discrepancies = []
    if len(nodes) != claims["nodes"]:
        discrepancies.append(f"nodes parsed {len(nodes)} vs header {claims['nodes']}")
    if nelem != claims["elements"]:
        discrepancies.append(f"elements parsed {nelem} vs header {claims['elements']}")
    if len(quads) != claims["quads"]:
        discrepancies.append(f"quads parsed {len(quads)} vs header {claims['quads']}")
    if len(tris) != claims["tris"]:
        discrepancies.append(f"tris parsed {len(tris)} vs header {claims['tris']}")

    stats = {
        "case": 2,
        "job": "1430228.mmaster02",
        "status": "TERMINAL_ACCEPTED_36H_WATCHDOG",
        "deck_path": str(DECK),
        "deck_sha256": sha256_file(DECK),
        "header_claims": claims,
        "parsed_counts": {"nodes": len(nodes), "elements": nelem,
                          "quads_4node": len(quads), "tris_3node": len(tris)},
        "discrepancies": discrepancies,
        "bounding_box": {"xmin": xmin, "xmax": xmax, "ymin": ymin, "ymax": ymax},
        "h_stats": {"h_min": h_min, "h_max": h_max, "h_median": h_med, "h_p10": h_p10},
        "refined_region": {
            "definition": "elements with h <= h_p10",
            "element_count": int(mask.sum()),
            "h_min": float(refined.min()),
            "h_median": float(np.median(refined)),
            "h_over_l0_min": float(refined.min() / l0),
            "h_over_l0_median": float(np.median(refined) / l0),
        },
        "l0": l0,
        "finest_1pct": {"count": k, "centroid": [float(cx), float(cy)]},
        "zoom_window": window,
        "visual_downsampling": "none (all phase-element edges drawn)",
        "model_used": "reflection/beam-contributor:free (free-worker, script template); coordinated verification commandcode-deepseek-v4.1-flash",
    }
    (OUT / f"{BASE}_stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
