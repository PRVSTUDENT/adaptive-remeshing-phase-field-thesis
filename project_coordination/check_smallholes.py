import csv
import json

import numpy as np

nodes_list = []
with open(r"project_coordination/logs/b8_odb_nodes.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        nodes_list.append((float(row[1]), float(row[2])))
quads = []
with open(r"project_coordination/logs/b8_odb_elements.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        conn = [int(c) for c in row[1].split()]
        if len(conn) == 4:
            quads.append((int(row[0]), conn))
eids = []
cent = []
for eid, conn in quads:
    pts = np.array([nodes_list[i - 1] for i in conn], dtype=float)
    cent.append(pts.mean(axis=0))
    eids.append(eid)
cent = np.array(cent)


def load(p):
    d = {}
    with open(p) as fh:
        r = csv.reader(fh)
        next(r)
        for row in r:
            if row[0] == "SDV1":
                d.setdefault(int(row[1]), []).append(float(row[3]))
    return {k: float(np.mean(v)) for k, v in d.items()}


v600 = load(r"project_coordination/logs/b8_v2_fields.csv")
v800 = load(r"project_coordination/logs/b8_v3_out/out_v3/fields.csv")

out = {}
for name, vals in (("inc600", v600), ("inc800", v800)):
    arr = np.array([vals.get(e, 0.0) for e in eids])
    rec = {}
    for hname, (cx, cy, rad) in (("upper_small", (20.0, 100.0, 5.0)), ("lower_small", (20.0, 20.0, 5.0)), ("central", (36.5, 51.0, 10.0))):
        distc = np.sqrt((cent[:, 0] - cx) ** 2 + (cent[:, 1] - cy) ** 2)
        ring = distc < rad + 3.0
        sub = arr[ring]
        rec[hname] = {
            "max": float(sub.max()),
            "count_gt_0.5": int((sub > 0.5).sum()),
            "count_gt_0.9": int((sub > 0.9).sum()),
            "count_gt_0.2": int((sub > 0.2).sum()),
        }
    # any damage >0.5 right of central hole (x > 46.5) or at right edge
    rec["gt0.5_x_gt_46.5"] = int(((arr > 0.5) & (cent[:, 0] > 46.5)).sum())
    rec["gt0.9_x_gt_46.5"] = int(((arr > 0.9) & (cent[:, 0] > 46.5)).sum())
    rec["gt0.5_x_gt_60"] = int(((arr > 0.5) & (cent[:, 0] > 60)).sum())
    out[name] = rec
print(json.dumps(out, indent=2))
open(r"project_coordination/logs/b8_smallhole_damage_stats.json", "w").write(json.dumps(out, indent=2) + "\n")
