#!/usr/bin/env python3
"""Audit refined-donor notch/hole-band h/l0 metrics for frozen v2.3.0 V21RFD donor decks."""
import json, math
from pathlib import Path

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
PKG = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
FILES = [
    ("case1", PKG / "P0_case1_refined_donor_v21/PK_C1_PA_D0R2_V8H05.inp", 0.0075, "notch", (0.5, 0.5), None),
    ("case2", PKG / "P1_case2_refined_donor_v21/PK_C2_PA_D0_H05_COS.inp", 0.0075, "notch", (0.5, 0.5), None),
    ("case4", PKG / "P2_case4_refined_donor_v21/PK_C4_PA_D0_HOLES2L0.inp", 0.008, "hole_rims",
     [(0.65, 0.35, 0.05), (0.15, 0.40, 0.10), (0.50, 0.55, 0.10), (0.85, 0.50, 0.10),
      (0.30, 0.60, 0.05), (0.70, 0.60, 0.05), (0.40, 0.35, 0.05)], None),
    ("case3", PKG / "P3_case3_refined_donor_v21/PK_C3_PA_D0RFD_H05.inp", 0.285, "notch", (10.0, 70.0), None),
]

def parse_phase_mesh(path):
    nodes = {}; elems = {}; mode = None
    with path.open("r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                up = s.upper()
                if "TYPE=U1" in up or "TYPE=U3" in up:
                    mode = "e"
                elif up.startswith("*NODE"):
                    mode = "n"
                else:
                    mode = None
                continue
            if mode == "n":
                p = [x.strip() for x in s.split(",")]
                if len(p) >= 3:
                    try:
                        nid = int(p[0])
                        if nid < 999999:
                            nodes[nid] = (float(p[1]), float(p[2]))
                    except ValueError:
                        pass
            elif mode == "e":
                p = [x.strip() for x in s.split(",") if x.strip()]
                if len(p) >= 4:
                    try:
                        eid = int(p[0]); conn = [int(x) for x in p[1:]]
                        if len(conn) in (3, 4):
                            elems[eid] = conn
                    except ValueError:
                        pass
    return nodes, elems

def stats(vals):
    if not vals:
        return None
    vals = sorted(vals)
    return {"n": len(vals), "median": vals[len(vals) // 2], "max": vals[-1]}

def main():
    out = {}
    for case, path, l0, kind, ref, _ in FILES:
        nodes, elems = parse_phase_mesh(path)
        band = {}
        radii = (0.5, 1.0, 3.0)
        if kind == "notch":
            nx, ny = ref
            for mult in radii:
                he = []; hs = []
                for conn in elems.values():
                    if any(n not in nodes for n in conn):
                        continue
                    pts = [nodes[n] for n in conn]
                    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
                    if math.hypot(cx - nx, cy - ny) > mult * l0:
                        continue
                    edges = [math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
                    area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                                   for i in range(len(pts)))) / 2.0
                    he.append(max(edges) / l0); hs.append(math.sqrt(area) / l0)
                band[f"r{mult}l0"] = {"h_max_edge_over_l0": stats(he), "h_sqrt_area_over_l0": stats(hs)}
        else:
            for mult in radii:
                he = []; hs = []
                for conn in elems.values():
                    if any(n not in nodes for n in conn):
                        continue
                    pts = [nodes[n] for n in conn]
                    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
                    if not any(abs(math.hypot(cx - hx, cy - hy) - r) <= mult * l0 for hx, hy, r in ref):
                        continue
                    edges = [math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
                    area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                                   for i in range(len(pts)))) / 2.0
                    he.append(max(edges) / l0); hs.append(math.sqrt(area) / l0)
                band[f"rim_r{mult}l0"] = {"h_max_edge_over_l0": stats(he), "h_sqrt_area_over_l0": stats(hs)}
        out[case] = {"inp": str(path.relative_to(REPO)).replace("\\", "/"), "l0_mm": l0,
                     "nodes": len(nodes), "phase_elems": len(elems), "kind": kind, "bands": band}
    report = REPO / "results/validation/adaptive_increment_controller_v1/refined_donor_h_l0_audit.json"
    report.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))

if __name__ == "__main__":
    main()
