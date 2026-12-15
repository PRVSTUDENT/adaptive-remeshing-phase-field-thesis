# -*- coding: utf-8 -*-
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import irr_common as C
import c07_current_transfer_and_hold_audit as prev
import c07_v5_transfer_core as core

donor_d = {int(k): float(v) for k, v in json.load(open(C.DONOR_STATE))["d_nodal"].items()}
m = prev.parse_layered_deck_mesh(C.DECK_C06)
nodes = m["nodes"]
e_vals = []
for eid, conn in m["quads"].items():
    d = [donor_d[n] for n in conn]
    e = d[0] - d[1] + d[2] - d[3]
    e_vals.append(abs(e))
e_vals = np.array(e_vals)
print("Q4 cross-term |e|: n=%d min=%.3e median=%.3e max=%.3e" % (len(e_vals), e_vals.min(), np.median(e_vals), e_vals.max()))
for th in (0.0, 1e-16, 1e-12, 1e-8, 1e-6, 1e-4):
    print("   |e| <= %.0e : %d" % (th, int((e_vals <= th).sum())))

# T3 edge sharing analysis: how many T3 have all 3 edges shared with other T3 only
from collections import defaultdict
edge_adj = defaultdict(list)
def key(a, b):
    return (min(a, b), max(a, b))
for eid, conn in m["tris"].items():
    for i in range(3):
        edge_adj[key(conn[i], conn[(i + 1) % 3])].append(("t", eid))
for eid, conn in m["quads"].items():
    for i in range(4):
        edge_adj[key(conn[i], conn[(i + 1) % 4])].append(("q", eid))
n_tri_interior = 0
tri_set = set(m["tris"].keys())
for eid, conn in m["tris"].items():
    ok = True
    for i in range(3):
        adj = edge_adj[key(conn[i], conn[(i + 1) % 3])]
        types = set(t for t, _ in adj)
        if types != {"t"} or len(adj) != 2:
            ok = False
    if ok:
        n_tri_interior += 1
print("T3 elements whose 3 edges are shared only with T3 (both sides):", n_tri_interior, "of", len(m["tris"]))
n_tri_quad_adj = 0
for eid, conn in m["tris"].items():
    for i in range(3):
        adj = edge_adj[key(conn[i], conn[(i + 1) % 3])]
        if any(t == "q" for t, _ in adj):
            n_tri_quad_adj += 1
            break
print("T3 elements touching a Q4 neighbour:", n_tri_quad_adj)
