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

frames_rows = []
for step_name in sorted(odb.steps.keys()):
    step = odb.steps[step_name]
    for fi, fr in enumerate(step.frames):
        inc = ""
        try:
            inc = fr.incrementNumber
        except Exception:
            pass
        frames_rows.append([step_name, fi, inc, fr.frameValue, fr.description])
with open(os.path.join(outdir, "frames_all.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["step", "index", "increment", "frameValue", "description"])
    for r in frames_rows:
        w.writerow(r)

insts = odb.rootAssembly.instances
inst = insts[list(insts.keys())[0]]
nodes = inst.nodes
with open(os.path.join(outdir, "nodes.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "x", "y"])
    for n in nodes:
        w.writerow([n.label, n.coordinates[0], n.coordinates[1]])

type_counts = {}
elems_vis = []
for e in inst.elements:
    et = str(getattr(e, "type", "?"))
    type_counts[et] = type_counts.get(et, 0) + 1
    if et.upper().startswith("CPE"):
        elems_vis.append((e.label, et, e.connectivity))
print("element types", type_counts, "visual", len(elems_vis))
with open(os.path.join(outdir, "elements_visual.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["label", "type", "conn"])
    for lab, et, conn in elems_vis:
        w.writerow([lab, et, " ".join(str(x) for x in conn)])

# dump SDV1 (phase-field d) for every frame of every step (element-wise max over components if multi)
for step_name in sorted(odb.steps.keys()):
    step = odb.steps[step_name]
    for fi, fr in enumerate(step.frames):
        fo = fr.fieldOutputs
        if "SDV1" not in fo.keys():
            continue
        f = fo["SDV1"]
        vals = {}
        for v in f.values:
            if not hasattr(v, "elementLabel"):
                continue
            data = v.data
            if isinstance(data, (int, float)):
                data = (data,)
            try:
                arr = list(data)
            except TypeError:
                arr = [data]
            meanv = sum(arr) / float(len(arr))
            lab = v.elementLabel
            if lab not in vals or meanv > vals[lab]:
                vals[lab] = meanv
        fn = "sdv1_%s_%03d.csv" % (step_name.replace(" ", "_"), fi)
        with open(os.path.join(outdir, fn), "w") as fh:
            w = csv.writer(fh)
            w.writerow(["element", "sdv1_mean"])
            for lab in sorted(vals.keys()):
                w.writerow([lab, vals[lab]])
        print("wrote", fn, len(vals))

with open(os.path.join(outdir, "DONE"), "w") as fh:
    fh.write("ok\n")
odb.close()
