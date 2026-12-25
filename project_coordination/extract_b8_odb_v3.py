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

counts = []
for i in range(len(frames)):
    fr = frames[i]
    fo = fr.fieldOutputs
    c = len(fo["SDV1"].values) if "SDV1" in fo.keys() else -1
    counts.append(c)
maxc = max(counts)
print("frame SDV1 counts", counts, "max", maxc)

with open(os.path.join(outdir, "frames.csv"), "w") as fh:
    w = csv.writer(fh)
    w.writerow(["index", "increment", "frameValue", "description", "sdv1_value_count"])
    for i, fr in enumerate(frames):
        inc = ""
        try:
            inc = fr.incrementNumber
        except Exception:
            pass
        w.writerow([i, inc, fr.frameValue, fr.description, counts[i]])

sel_index = -1
for i in range(len(frames) - 1, -1, -1):
    if counts[i] == maxc:
        sel_index = i
        break
frame = frames[sel_index]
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
    fh.write("sdv1_full_value_count,%d\n" % maxc)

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
