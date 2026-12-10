# -*- coding: utf-8 -*-
"""Read-only Abaqus Python extraction of first 1427313 Step-2 increment meeting frozen trigger rule."""
import collections
import json
import os
from odbAccess import openOdb

RUN_DIR = "/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_r3_adaptive"
ATT_DIR = os.path.join(RUN_DIR, "attempts", "n2_solve_1427313.mmaster02")
INP_PATH = os.path.join(RUN_DIR, "PK_C3_N2_RES_R3_INCR_U.inp")
ODB_PATH = os.path.join(ATT_DIR, "PK_C3_N2_RES_R3_INCR_U.odb")
PRES_PATH = os.path.join(RUN_DIR, "n2_res_g01_to_g05_presolve_audit.json")

with open(PRES_PATH, "r") as fh:
    pres = json.load(fh)
s586 = set(int(x) for x in pres["g02_and_g05_geometric_lineage_and_halo"]["causal_r3mm_halo_newly_refined_eids"])

nodes = {}
elems = {}
mode = None
with open(INP_PATH, "r") as fh:
    for ln in fh:
        st = ln.strip()
        if not st or st.startswith("**"):
            continue
        su = st.upper()
        if su.startswith("*"):
            mode = None
            if su == "*NODE" or su.startswith("*NODE,"):
                mode = "NODE"
            elif su.startswith("*ELEMENT,") and "TYPE=U11" in su:
                mode = "E_Q4"
            elif su.startswith("*ELEMENT,") and "TYPE=U13" in su:
                mode = "E_T3"
            continue
        pts = [p.strip() for p in st.split(",") if p.strip()]
        if mode == "NODE":
            nodes[int(pts[0])] = (float(pts[1]), float(pts[2]))
        elif mode in ("E_Q4", "E_T3"):
            elems[int(pts[0])] = [int(x) for x in pts[1:]]
umatelem_offset = 2 * len(elems)

n2e = collections.defaultdict(list)
seed_eids = []
for eid, conn in elems.items():
    for n in conn:
        n2e[n].append(eid)
    xs = [nodes[n][0] for n in conn]
    ys = [nodes[n][1] for n in conn]
    if max(xs) <= 10.6 and min(ys) <= 70.6 and max(ys) >= 69.4:
        seed_eids.append(eid)


def connected_0p5(sdv_by_eid):
    active = {e for e, v in sdv_by_eid.items() if v >= 0.5}
    seeds = [e for e in seed_eids if e in active]
    if not seeds:
        seeds = sorted(active)[:1]
    seen = set(seeds)
    q = collections.deque(seeds)
    while q:
        cur = q.popleft()
        for n in elems[cur]:
            for nb in n2e[n]:
                if nb in active and nb not in seen:
                    seen.add(nb)
                    q.append(nb)
    tip_x = max(max(nodes[n][0] for n in elems[e]) for e in seen) if seen else 0.0
    return seen, tip_x


odb = openOdb(ODB_PATH, readOnly=True)
step2 = odb.steps["Step-2-Advance"]
hold_tip_x = 12.399907975
thresh_x = hold_tip_x + 0.1

chosen_k = None
chosen_fr = None
chosen_conn = None
chosen_tip = None
chosen_hits = None

for fr in step2.frames:
    inc = int(fr.incrementNumber)
    if inc < 1:
        continue
    eb = {}
    for val in fr.fieldOutputs["SDV1"].values:
        pe = int(val.elementLabel) - umatelem_offset
        if 1 <= pe <= len(elems):
            v = float(val.data)
            if pe not in eb or v > eb[pe]:
                eb[pe] = v
    conn, tip_x = connected_0p5(eb)
    hits = sorted(conn & s586)
    if inc in (1, 100, 120, 122, 123, 124, 125, 126, 127, 128) or (len(hits) >= 1 and chosen_k is None):
        print("SCAN inc=%d tip_x=%.6f conn=%d halo_hits=%d all_s586_ge05=%d" % (
            inc, tip_x, len(conn), len(hits), sum(1 for e in s586 if eb.get(e, 0.0) >= 0.5)
        ))
    if len(hits) >= 1 and tip_x > thresh_x:
        chosen_k = inc
        chosen_fr = fr
        chosen_conn = sorted(conn)
        chosen_tip = tip_x
        chosen_hits = hits
        print("FROZEN_TRIGGER_MATCH inc=%d tip_x=%.6f hits=%s" % (inc, tip_x, hits))
        break

assert chosen_fr is not None, "No qualifying increment found!"

u_map = {int(v.nodeLabel): [float(v.data[0]), float(v.data[1])] for v in chosen_fr.fieldOutputs["U"].values}
rf_map = {int(v.nodeLabel): [float(v.data[0]), float(v.data[1])] for v in chosen_fr.fieldOutputs["RF"].values}
sdv_map = {}
for val in chosen_fr.fieldOutputs["SDV1"].values:
    pe = int(val.elementLabel) - umatelem_offset
    if 1 <= pe <= len(elems):
        v = float(val.data)
        if pe not in sdv_map or v > sdv_map[pe]:
            sdv_map[pe] = v

out_odb = {
    "step": 2,
    "inc": chosen_k,
    "frame_value": float(chosen_fr.frameValue),
    "hold_tip_x_mm": hold_tip_x,
    "connected_tip_x_mm": chosen_tip,
    "growth_past_hold_mm": chosen_tip - hold_tip_x,
    "connected_elems_count": len(chosen_conn),
    "halo_hits": chosen_hits,
    "u_inc_by_nid": u_map,
    "rf_by_nid": rf_map,
    "sdv1_by_eid": sdv_map,
}
out_json = os.path.join(RUN_DIR, "early_donor_odb_extracted.json")
with open(out_json, "w") as fh:
    json.dump(out_odb, fh)
print("WROTE_ODB_JSON", out_json, "inc=", chosen_k)
odb.close()
