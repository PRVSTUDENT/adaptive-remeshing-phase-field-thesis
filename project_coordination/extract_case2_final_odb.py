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
step_keys = sorted(odb.steps.keys())
print("steps", step_keys)

frames_rows = []
for sn in step_keys:
    st = odb.steps[sn]
    for fi, fr in enumerate(st.frames):
        inc = ""
        try:
            inc = fr.incrementNumber
        except Exception:
            pass
        c = len(fr.fieldOutputs["SDV1"].values) if "SDV1" in fr.fieldOutputs.keys() else -1
        frames_rows.append([sn, fi, inc, fr.frameValue, fr.description, c])
with open(os.path.join(outdir, "frames_all.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["step", "index", "increment", "frameValue", "description", "sdv1_values"])
    for r in frames_rows:
        w.writerow(r)

last_step = step_keys[-1]
st = odb.steps[last_step]
counts = [r[5] for r in frames_rows if r[0] == last_step]
maxc = max(counts)
sel = None
for fi in range(len(st.frames) - 1, -1, -1):
    fr = st.frames[fi]
    fo = fr.fieldOutputs
    if "SDV1" in fo.keys() and len(fo["SDV1"].values) == maxc:
        sel = fr
        sel_i = fi
        break
print("selected", last_step, sel_i, sel.description, "values", maxc)

insts = odb.rootAssembly.instances
inst = insts[list(insts.keys())[0]]
nodes = inst.nodes
with open(os.path.join(outdir, "nodes.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "x", "y"])
    for n in nodes:
        w.writerow([n.label, n.coordinates[0], n.coordinates[1]])
tc = {}
vis = []
for e in inst.elements:
    et = str(getattr(e, "type", "?"))
    tc[et] = tc.get(et, 0) + 1
    if et.upper().startswith("CPE"):
        vis.append((e.label, et, e.connectivity))
print("types", tc, "visual", len(vis))
with open(os.path.join(outdir, "elements_visual.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "type", "conn"])
    for lab, et, conn in vis:
        w.writerow([lab, et, " ".join(str(x) for x in conn)])

fo = sel.fieldOutputs
with open(os.path.join(outdir, "fields.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["field", "element", "component", "value"])
    for v in fo["SDV1"].values:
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
            w.writerow(["SDV1", v.elementLabel, i, d])

with open(os.path.join(outdir, "odb_info.csv"), "w") as fh:
    fh.write("step,%s\n" % last_step)
    fh.write("selected_index,%d\n" % sel_i)
    fh.write("selected_desc,%s\n" % sel.description)
    fh.write("selected_frame_value,%s\n" % sel.frameValue)
    try:
        fh.write("selected_increment,%s\n" % sel.incrementNumber)
    except Exception:
        pass
    fh.write("sdv1_full_count,%d\n" % maxc)
    fh.write("elements_total,%d\n" % len(inst.elements))
    fh.write("nodes_total,%d\n" % len(nodes))
with open(os.path.join(outdir, "DONE"), "w") as fh:
    fh.write("ok\n")
odb.close()
