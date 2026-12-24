import csv
import os
import sys

from odbAccess import openOdb

odb_path = sys.argv[1]
outdir = sys.argv[2]
try:
    os.makedirs(outdir)
except OSError:
    pass
odb = openOdb(path=odb_path, readOnly=True)
step_keys = list(odb.steps.keys())
step = odb.steps[step_keys[-1]]
frames = step.frames
frame = frames[-1]
fo = frame.fieldOutputs

with open(os.path.join(outdir, "odb_info.csv"), "w") as fh:
    fh.write("key,value\n")
    for k in sorted(fo.keys()):
        fh.write("%s,%s\n" % (k, fo[k].description or ""))
    fh.write("step,%s\n" % step_keys[-1])
    fh.write("frame_index,%d\n" % len(frames))
    fh.write("frame_desc,%s\n" % frame.description)
    try:
        fh.write("frame_increment,%s\n" % frame.incrementNumber)
    except Exception:
        pass
    fh.write("frame_time,%s\n" % frame.frameValue)

insts = odb.rootAssembly.instances
inst = insts[list(insts.keys())[0]]
nodes = inst.nodes
elems = inst.elements
with open(os.path.join(outdir, "nodes.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "x", "y", "z"])
    for n in nodes:
        c = n.coordinates
        w.writerow([n.label, c[0], c[1], c[2]])
with open(os.path.join(outdir, "elements.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "conn"])
    for e in elems:
        w.writerow([e.label, " ".join(str(x) for x in e.connectivity)])

fields = []
for nm in ("SDV1", "SDV14", "MISESERI", "MISESAVG", "S"):
    if nm in fo.keys():
        fields.append(nm)
with open(os.path.join(outdir, "fields.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["field", "element", "component", "value"])
    for fname in fields:
        f = fo[fname]
        for v in f.values:
            if not hasattr(v, "elementLabel"):
                continue
            data = v.data
            if isinstance(data, (int, float)):
                data = (data,)
            try:
                items = list(data)
            except TypeError:
                items = [data]
            for i, d in enumerate(items):
                w.writerow([fname, v.elementLabel, i, d])

with open(os.path.join(outdir, "DONE"), "w") as fh:
    fh.write("ok\n")
odb.close()
