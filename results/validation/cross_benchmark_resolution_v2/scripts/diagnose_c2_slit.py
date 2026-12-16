# -*- coding: utf-8 -*-
"""Verify Case 2 donor vs receiver slit topology."""
import gzip, json
from collections import defaultdict
from pathlib import Path

SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\extracted_bundles")
c2 = json.loads(gzip.open(SCRATCH / "case2_bundle.json.gz", "rb").read().decode())
topos = json.loads(gzip.open(SCRATCH / "umatelem_topos.json.gz", "rb").read().decode())

for lbl, obj, tk in [("c2_don_1429165", c2["donor_1429165"], "c2_don"), ("c2_rec_1429179", c2["recv_1429179"], "c2_rec")]:
    nodes = {int(k): tuple(v) for k, v in obj["nodes"].items()}
    quads = {int(k): v for k, v in topos[tk]["quads"].items()}
    tris = {int(k): v for k, v in topos[tk]["tris"].items()}
    slit_nodes = [(nid, nodes[nid]) for nid in sorted(nodes) if abs(nodes[nid][1] - 0.5) < 1e-6 and nodes[nid][0] <= 0.5001]
    by_xy = defaultdict(list)
    for nid, (x, y) in slit_nodes:
        by_xy[(round(x, 6), round(y, 6))].append(nid)
    singles = sorted(k for k, v in by_xy.items() if len(v) == 1)
    doubles = sorted(k for k, v in by_xy.items() if len(v) == 2)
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
    print(f"{lbl}: slit_total={len(slit_nodes)}, single={len(singles)} {singles[:4]}..{singles[-2:]}, double={len(doubles)}, welded_x_lt_0.499={len(welded)}")
