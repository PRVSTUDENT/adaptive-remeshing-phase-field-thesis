import csv
import collections
import numpy as np

fields = collections.defaultdict(list)
with open(r"project_coordination/logs/b8_odb_fields2.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        if len(row) != 4:
            continue
        fields[row[0]].append((int(row[1]), float(row[3])))
for k, v in fields.items():
    vals = np.array([x[1] for x in v])
    print(k, len(v), "min", vals.min(), "max", vals.max(), "mean", vals.mean())

nodes = {}
with open(r"project_coordination/logs/b8_odb_nodes.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        nodes[int(row[0])] = (float(row[1]), float(row[2]))
print("nodes", len(nodes))
elem = {}
with open(r"project_coordination/logs/b8_odb_elements.csv") as fh:
    r = csv.reader(fh)
    next(r)
    for row in r:
        conn = row[1].split()
        if conn:
            elem[int(row[0])] = conn
print("elems", len(elem), "conn lens", collections.Counter(len(v) for v in list(elem.values())[:20000]))
# element geometry: multi-node quads present?
multi = [v for v in elem.values() if len(v) > 1]
print("multi", len(multi))
labels = set(int(row[0]) for row in csv.reader(open(r"project_coordination/logs/b8_odb_elements.csv")))
missing = [e for e in fields.get("SDV1", []) if e[0] not in elem]
print("SDV1 elements missing geometry", len(missing))
# coords bounds
xs = [c[0] for c in nodes.values()]
ys = [c[1] for c in nodes.values()]
print("x", min(xs), max(xs), "y", min(ys), max(ys))
sdv = fields["SDV1"]
sdv.sort()
arr = np.array([x[1] for x in sdv])
print("sdv quantiles", np.percentile(arr, [50, 90, 99, 99.9]), "count>0.5", (arr > 0.5).sum(), ">0.9", (arr > 0.9).sum())
