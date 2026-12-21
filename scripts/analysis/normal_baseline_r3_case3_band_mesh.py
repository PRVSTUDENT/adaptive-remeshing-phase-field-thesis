#!/usr/bin/env python3
"""Band-refined physical mesh for the Case 3 Pandey-Kumar plate (gmsh).

Geometry (mm): 65 x 120 plate, edge slot y=70 to x=10 (opening 0.4),
central hole (36.5, 51) r=10, pin holes (20, 20) r=5 and (20, 100) r=5.
Band y in [38, 79] full width with h <= 0.1425 (l0/2, l0=0.285); graded
transition to coarse mesh outside. Writes a physical CPE4/CPE3 INP plus stats.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

import gmsh

ROOT = Path(__file__).resolve().parents[2]


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def build(h_band: float, h_coarse: float, ramp: float, out_inp: Path, stats_json: Path) -> dict:
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add("case3_band")

    occ = gmsh.model.occ
    plate = occ.addRectangle(0.0, 0.0, 0.0, 65.0, 120.0)
    slot = occ.addRectangle(-1.0, 69.8, 0.0, 11.0, 0.4)
    hole_c = occ.addDisk(36.5, 51.0, 0.0, 10.0, 10.0)
    hole_low = occ.addDisk(20.0, 20.0, 0.0, 5.0, 5.0)
    hole_up = occ.addDisk(20.0, 100.0, 0.0, 5.0, 5.0)

    plate_map, _ = occ.cut([(2, plate)], [(2, slot), (2, hole_c), (2, hole_low), (2, hole_up)])
    occ.synchronize()

    surfaces = [tag for dim, tag in plate_map if dim == 2]
    if not surfaces:
        raise RuntimeError("plate cut produced no surface")

    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 1)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_band * 0.6)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h_coarse)

    box = gmsh.model.mesh.field.add("Box")
    gmsh.model.mesh.field.setNumber(box, "VIn", h_band)
    gmsh.model.mesh.field.setNumber(box, "VOut", h_coarse)
    gmsh.model.mesh.field.setNumber(box, "XMin", 0.0)
    gmsh.model.mesh.field.setNumber(box, "XMax", 65.0)
    gmsh.model.mesh.field.setNumber(box, "YMin", 38.0)
    gmsh.model.mesh.field.setNumber(box, "YMax", 79.0)
    gmsh.model.mesh.field.setNumber(box, "ZMin", -1.0)
    gmsh.model.mesh.field.setNumber(box, "ZMax", 1.0)
    gmsh.model.mesh.field.setNumber(box, "Thickness", ramp)

    # band Box field alone: coarse outside, smooth 3 mm grading at band edges
    gmsh.model.mesh.field.setAsBackgroundMesh(box)

    gmsh.option.setNumber("Mesh.Algorithm", 6)
    gmsh.option.setNumber("Mesh.RecombineAll", 1)
    gmsh.option.setNumber("Mesh.RecombinationAlgorithm", 3)
    gmsh.option.setNumber("Mesh.RecombineOptimizeTopology", 5)
    gmsh.option.setNumber("Mesh.ElementOrder", 1)

    gmsh.model.mesh.generate(2)
    gmsh.model.mesh.optimize("Laplace2D")

    node_tags, coords, _ = gmsh.model.mesh.getNodes()
    coords = np.asarray(coords, dtype=float).reshape(-1, 3)[:, :2]
    id_map = {int(t): i for i, t in enumerate(node_tags)}

    quads, tris = [], []
    etypes, _, enodes = gmsh.model.mesh.getElements(2)
    for etype, conn in zip(etypes, enodes):
        npe = 4 if etype == 3 else 3 if etype == 2 else 0
        if npe == 0:
            continue
        conn = np.asarray(conn, dtype=int).reshape(-1, npe)
        target = quads if npe == 4 else tris
        for row in conn:
            target.append([id_map[int(n)] for n in row])

    gmsh.finalize()

    nphys = len(quads) + len(tris)
    xy = coords
    area = np.zeros(nphys)
    cent = np.zeros((nphys, 2))
    idx = 0
    for conn in quads:
        pts = xy[conn]
        s = 0.0
        for k in range(4):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % 4]
            s += x1 * y2 - x2 * y1
        area[idx] = 0.5 * abs(s)
        cent[idx] = pts.mean(axis=0)
        idx += 1
    for conn in tris:
        pts = xy[conn]
        x1, y1 = pts[0]
        x2, y2 = pts[1]
        x3, y3 = pts[2]
        area[idx] = 0.5 * abs(x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
        cent[idx] = pts.mean(axis=0)
        idx += 1
    h = np.sqrt(area)

    h_edge = np.zeros(nphys)
    idx = 0
    for conn in quads:
        pts = xy[conn]
        h_edge[idx] = max(math.dist(pts[k], pts[(k + 1) % 4]) for k in range(4))
        idx += 1
    for conn in tris:
        pts = xy[conn]
        h_edge[idx] = max(math.dist(pts[k], pts[(k + 1) % 3]) for k in range(3))
        idx += 1

    band = (cent[:, 1] >= 38.0) & (cent[:, 1] <= 79.0)
    h_band_stats = {
        "count": int(band.sum()),
        "h_min": float(h[band].min()),
        "h_median": float(np.median(h[band])),
        "h_max": float(h[band].max()),
        "h_p99": float(np.percentile(h[band], 99)),
        "fraction_le_l0_half": float((h[band] <= 0.1425).mean()),
        "edge_h_median": float(np.median(h_edge[band])),
        "edge_h_p99": float(np.percentile(h_edge[band], 99)),
        "edge_fraction_le_l0_half": float((h_edge[band] <= 0.1425).mean()),
    }
    outside = ~band
    h_out_stats = {
        "count": int(outside.sum()),
        "h_min": float(h[outside].min()),
        "h_median": float(np.median(h[outside])),
        "h_max": float(h[outside].max()),
    }

    out_inp.parent.mkdir(parents=True, exist_ok=True)
    with out_inp.open("w", encoding="utf-8") as f:
        f.write("** Band-refined Case 3 physical mesh (gmsh). h_band=%.4f ramp=%.2f h_coarse=%.3f\n"
                % (h_band, ramp, h_coarse))
        f.write("** Elements: %d, Nodes: %d (Quads: %d, Tris: %d)\n"
                % (nphys, len(xy), len(quads), len(tris)))
        f.write("*NODE, NSET=ALLNODES\n")
        for i, (x, y) in enumerate(xy, start=1):
            f.write("%d, %.9e, %.9e\n" % (i, x, y))
        if quads:
            f.write("*ELEMENT, TYPE=CPE4, ELSET=PHYS_QUAD\n")
            for eid, conn in enumerate(quads, start=1):
                f.write("%d, %d, %d, %d, %d\n" % (eid, conn[0] + 1, conn[1] + 1, conn[2] + 1, conn[3] + 1))
        if tris:
            off = len(quads)
            f.write("*ELEMENT, TYPE=CPE3, ELSET=PHYS_TRI\n")
            for k, conn in enumerate(tris, start=1):
                f.write("%d, %d, %d, %d\n" % (off + k, conn[0] + 1, conn[1] + 1, conn[2] + 1))

    stats = {
        "mesh": "case3_band_gmsh",
        "h_band_target": h_band,
        "h_coarse": h_coarse,
        "ramp_mm": ramp,
        "elements": nphys,
        "nodes": len(xy),
        "quads": len(quads),
        "tris": len(tris),
        "quad_fraction": len(quads) / max(1, nphys),
        "band_definition": "element centroid y in [38,79]",
        "band_stats": h_band_stats,
        "outside_stats": h_out_stats,
        "h_overall_min": float(h.min()),
        "h_overall_max": float(h.max()),
        "inp": str(out_inp),
        "inp_sha256": hashlib.sha256(out_inp.read_bytes()).hexdigest(),
        "model_used": "coordinator commandcode-deepseek-v4.1-flash (gmsh band mesher); free-worker subagents did not run shell in this lane",
    }
    stats_json.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(json.dumps(stats, indent=2))
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--h-band", type=float, default=0.1425)
    ap.add_argument("--h-coarse", type=float, default=0.50)
    ap.add_argument("--ramp", type=float, default=3.0)
    ap.add_argument("--out", default=str(ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/case3_band_riks/PK_NORMAL_R3_CASE3_BAND_PHYS.inp"))
    ap.add_argument("--stats", default=str(ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217/case3_band_riks/mesh_stats.json"))
    a = ap.parse_args()
    build(a.h_band, a.h_coarse, a.ramp, Path(a.out), Path(a.stats))
