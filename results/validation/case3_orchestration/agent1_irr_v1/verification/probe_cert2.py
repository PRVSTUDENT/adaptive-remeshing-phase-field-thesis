# -*- coding: utf-8 -*-
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import irr_common as C
import irr_certify as IC
import irr_t10_compare as T10
import c07_v5_transfer_core as core

cases = T10.case_definitions()
cd = [c for c in cases if c["id"] == "C_donor_retained_identity"][0]
rec_mesh = cd["receiver_mesh"]; d_rec_d = cd["d_rec"]
don_mesh = cd["donor_mesh"]; d_don_d = cd["d_don"]
cs = core.build_intersection_cases(rec_mesh, don_mesh, d_don_d, bin_size=1.0)
rarr = cs["receiver_mesh_arrays"]; darr = cs["donor_mesh_arrays"]
d_rec = [float(d_rec_d[n]) for n in rarr["nids"]]
d_don = [float(d_don_d[n]) for n in darr["nids"]]
rX = rarr["X"]; rY = rarr["Y"]
rq = rarr["qconn"]
print("max |d_rec-d_don| elementwise:", max(abs(d_rec[i] - d_don[i]) for i in range(len(d_rec))))
for pid in range(5):
    ridx = int(cs["case_ridx"][pid]); didx = int(cs["case_didx"][pid])
    rconn = rq[ridx]
    delta_vals = [d_rec[int(k)] - d_don[int(k)] for k in rconn]
    print("pid", pid, "delta_vals", delta_vals)
    DELTA = IC.make_elem(int(cs["case_rkind"][pid]),
                         [(float(rX[k]), float(rY[k])) for k in rconn], delta_vals)
    print("   DELTA.ok", DELTA.ok, "type", type(DELTA).__name__)
    poly = [(float(v[0]), float(v[1])) for v in cs["case_poly"][pid]]
    n = len(poly)
    cx = sum(v[0] for v in poly) / n
    cy = sum(v[1] for v in poly) / n
    r = max(((v[0] - cx) ** 2 + (v[1] - cy) ** 2) ** 0.5 for v in poly)
    v = DELTA.value(cx, cy)
    L = DELTA.grad_bound(poly, r)
    print("   centroid", cx, cy, "r", r, "value", v, "L", L,
          "low", None if (v is None or L is None) else v - L * r - 1e-13)
