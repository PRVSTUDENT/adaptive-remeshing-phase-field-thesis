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
rec_mesh = cd["receiver_mesh"]; d_rec = cd["d_rec"]
don_mesh = cd["donor_mesh"]; d_don = cd["d_don"]
cs = core.build_intersection_cases(rec_mesh, don_mesh, d_don, bin_size=1.0)
rarr = cs["receiver_mesh_arrays"]; darr = cs["donor_mesh_arrays"]
print("n_pairs", len(cs["case_poly"]))
n_same = 0
for pid in range(min(200, len(cs["case_poly"]))):
    rkind = int(cs["case_rkind"][pid]); ridx = int(cs["case_ridx"][pid])
    dkind = int(cs["case_dkind"][pid]); didx = int(cs["case_didx"][pid])
    rconn = rarr["qconn"][ridx] if rkind == 0 else rarr["tconn"][ridx]
    dconn = darr["qconn"][didx] if dkind == 0 else darr["tconn"][didx]
    same = (rkind == dkind) and len(rconn) == len(dconn) and all(int(rconn[k]) == int(dconn[k]) for k in range(len(rconn)))
    n_same += 1 if same else 0
    if pid < 3:
        print(pid, rkind, ridx, dkind, didx, rconn, dconn, "same", same, "area", cs["case_area"][pid])
print("n_same in first 200:", n_same)
# check element ok flags
rX = rarr["X"]; rY = rarr["Y"]
bad = 0
for i in range(len(rarr["qconn"])):
    conn = rarr["qconn"][i]
    e = IC.Q4Elem([(float(rX[k]), float(rY[k])) for k in conn], [0.0] * 4)
    if not e.ok:
        bad += 1
print("bad Q4 elements (det<=0 at corners):", bad, "of", len(rarr["qconn"]))
dl = []
for i in range(len(rarr["qconn"])):
    conn = rarr["qconn"][i]
    e = IC.Q4Elem([(float(rX[k]), float(rY[k])) for k in conn], [0.0] * 4)
    dl.append(e.minDet)
dl = np.array(dl)
print("minDet: min %.3e median %.3e max %.3e n<=0 %d" % (dl.min(), np.median(dl), dl.max(), int((dl <= 0).sum())))
