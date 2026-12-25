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

with open(os.path.join(outdir, "frames.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["index", "increment", "frameValue", "description"])
    for i, fr in enumerate(frames):
        wrt = ""
        try:
            wrt = fr.description
        except Exception:
            pass
        inc = ""
        try:
            inc = fr.incrementNumber
        except Exception:
            pass
        w.writerow([i, inc, fr.frameValue, wrt])

insts = odb.rootAssembly.instances
inst = insts[list(insts.keys())[0]]
nodes = inst.nodes
elems = inst.elements
nphys = len(elems)

# choose last frame whose SDV1 has values for every element
selected = None
sel_index = -1
for i in range(len(frames) - 1, -1, -1):
    fr = frames[i]
    fo = fr.fieldOutputs
    if "SDV1" in fo.keys() and len(fo["SDV1"].values) >= nphys:
        selected = fr
        sel_index = i
        break
if selected is None:
    raise RuntimeError("no complete frame with SDV1")

frame = selected
fo = frame.fieldOutputs
with open(os.path.join(outdir, "odb_info.csv"), "w") as fh:
    fh.write("key,value\n")
    fh.write("step,%s\n" % step_keys[-1])
    fh.write("frame_count,%d\n" % len(frames))
    fh.write("selected_frame_index,%d\n" % sel_index)
    fh.write("selected_frame_desc,%s\n" % frame.description)
    try:
        fh.write("selected_frame_increment,%s\n" % frame.incrementNumber)
    except Exception:
        pass
    fh.write("selected_frame_time,%s\n" % frame.frameValue)
    fh.write("elements,%d\n" % nphys)
    fh.write("nodes,%d\n" % len(nodes))
    fh.write("fields,%s\n" % ",".join(sorted(fo.keys())))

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

with open(os.path.join(outdir, "fields.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["field", "element", "component", "value"])
    for fname in ("SDV1",):
        if fname not in fo.keys():
            continue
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
