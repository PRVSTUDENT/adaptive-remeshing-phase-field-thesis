# -*- coding: utf-8 -*-
"""Diagnose topological / BC / slit-opening difference between 1429164 and 1429176."""
import gzip, json
from pathlib import Path

SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\extracted_bundles")
c1 = json.loads(gzip.open(SCRATCH / "case1_bundle.json.gz", "rb").read().decode())
topos = json.loads(gzip.open(SCRATCH / "umatelem_topos.json.gz", "rb").read().decode())

for lbl, obj, tk in [("donor_1429164", c1["donor_1429164"], "c1_don"), ("recv_1429176", c1["recv_1429176"], "c1_rec")]:
    nodes = {int(k): tuple(v) for k, v in obj["nodes"].items()}
    fr = obj["fr80_fields"] if tk == "c1_don" else obj["hold_fr1_fields"]
    u = {int(k): tuple(v) for k, v in fr["u_nodes"].items()}
    quads = {int(k): v for k, v in topos[tk]["quads"].items()}
    tris = {int(k): v for k, v in topos[tk]["tris"].items()}
    slit_nodes = [(nid, nodes[nid], u[nid]) for nid in sorted(nodes) if abs(nodes[nid][1] - 0.5) < 1e-6 and nodes[nid][0] <= 0.5001]
    from collections import defaultdict
    by_xy = defaultdict(list)
    for nid, (x, y), (ux, uy) in slit_nodes:
        by_xy[(round(x, 6), round(y, 6))].append((nid, round(ux, 8), round(uy, 8)))
    singles = {k: v for k, v in by_xy.items() if len(v) == 1}
    doubles = {k: v for k, v in by_xy.items() if len(v) == 2}
    # Check nodes with |u1| < 1e-12 near y=1 or y=0
    top_n = [(nid, nodes[nid][0], u[nid]) for nid in nodes if abs(nodes[nid][1] - 1.0) < 1e-6]
    bot_n = [(nid, nodes[nid][0], u[nid]) for nid in nodes if abs(nodes[nid][1] - 0.0) < 1e-6]
    # Check element y-spans across y=0.5 for cx < 0.5
    cross_slit = []
    for eid, conn in list(quads.items()) + list(tris.items()):
        ys = [nodes[n][1] for n in conn]
        xs = [nodes[n][0] for n in conn]
        if min(xs) < 0.499 and min(ys) < 0.5 - 1e-6 and max(ys) > 0.5 + 1e-6:
            cross_slit.append((eid, conn))
    # Compute open gap max(|uy_hi - uy_lo|)
    max_gap = max((abs(v[0][2] - v[1][2]) for v in doubles.values()), default=0.0)
    print(f"=== {lbl} ===")
    print(f"  slit nodes total={len(slit_nodes)}, single={len(singles)} (at x={sorted(singles.keys())[:5]}..{sorted(singles.keys())[-3:]}), double={len(doubles)}, max_gap_uy={max_gap:.6e}")
    print(f"  elems crossing slit y=0.5 for x<0.499: {len(cross_slit)}")
    print(f"  top nodes={len(top_n)}, max|u1_top|={max(abs(v[2][0]) for v in top_n):.3e}, min/max u2_top=({min(v[2][1] for v in top_n):.6e}, {max(v[2][1] for v in top_n):.6e})")
    print(f"  bot nodes={len(bot_n)}, max|u1_bot|={max(abs(v[2][0]) for v in bot_n):.3e}, max|u2_bot|={max(abs(v[2][1]) for v in bot_n):.3e}")
    # Check nodes shared by both y<0.5 and y>0.5 elements for x < 0.499
    nid_sides = defaultdict(set)
    for eid, conn in list(quads.items()) + list(tris.items()):
        cy = sum(nodes[n][1] for n in conn) / len(conn)
        cx = sum(nodes[n][0] for n in conn) / len(conn)
        if cx < 0.499:
            side = "U" if cy > 0.5 else "L"
            for n in conn:
                if abs(nodes[n][1] - 0.5) < 1e-6 and nodes[n][0] < 0.499:
                    nid_sides[n].add(side)
    welded = [n for n, s in nid_sides.items() if len(s) > 1]
    print(f"  welded slit nodes on x<0.499: {len(welded)} {[(w, nodes[w]) for w in welded[:5]]}")
