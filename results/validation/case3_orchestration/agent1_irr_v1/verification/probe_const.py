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
n_const_q = n_const_t = 0
vals = sorted(set(round(v, 15) for v in donor_d.values()))
print("n distinct donor d values (15 digits):", len(vals), "min", min(vals), "max", max(vals))
zero = sum(1 for v in donor_d.values() if v == 0.0)
one = sum(1 for v in donor_d.values() if v == 1.0)
print("nodes exactly 0:", zero, "exactly 1:", one, "n nodes", len(donor_d))
for eid, conn in m["quads"].items():
    v = [donor_d[n] for n in conn]
    if all(x == v[0] for x in v):
        n_const_q += 1
for eid, conn in m["tris"].items():
    v = [donor_d[n] for n in conn]
    if all(x == v[0] for x in v):
        n_const_t += 1
print("donor constant-field quads:", n_const_q, "tris:", n_const_t, "total elements", len(m["quads"]) + len(m["tris"]))
# distribution
allv = np.array(list(donor_d.values()))
print("quantiles", np.quantile(allv, [0, 0.25, 0.5, 0.75, 0.9, 0.99, 1.0]))
print("n d>0.5", int((allv > 0.5).sum()), "n d>0.9", int((allv > 0.9).sum()), "n d<1e-6", int((allv < 1e-6).sum()))
