# Read-only ODB extraction for C22 first-increment forensics (D1-D4 inputs).
# Runs remotely under abaqus python. Writes compact CSV/JSON summaries remotely.
import json, csv, os
from odbAccess import openOdb

RUN = "/scratchtemp/pr21vyci/runs/mode1_324_c22_factorial_v3"
SPECS = [
    ("S01", RUN + "/attempts/v3fact_s01_solve_1428436.mmaster02/PK_C22V3_S01.odb"),
    ("P20", RUN + "/attempts/v3fact_p20_solve_1428434.mmaster02/PK_C22V3_P20.odb"),
    ("V2F111", "/scratchtemp/pr21vyci/runs/mode1_323_c22_factorial_v2/attempts/v2fact_F111_solve_1428423.mmaster02/PK_C22_V2_F111.odb"),
]
OUTDIR = RUN + "/forensics"

def sdv_at(fo_values, want_label, want_ip):
    for v in fo_values:
        if v.elementLabel == want_label and v.integrationPoint == want_ip:
            return v.data
    return None

def extract(tag, path):
    odb = openOdb(path, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    coords = {}
    for n in inst.nodes:
        coords[n.label] = (float(n.coordinates[0]), float(n.coordinates[1]))
    # element connectivity (physical layer only: first instance elements)
    conn = {}
    for e in inst.elements:
        conn[e.label] = list(e.connectivity)
    step = list(odb.steps.values())[0]
    # last frame = accepted terminal (S01/P20 inc1 for P20: frames 0..2, use frame index1? P20 has 3 frames: initial, inc1, inc2-attempt?)
    # Use second frame (index 1) when available for P20 (accepted inc1), else last.
    fi = 1 if (tag == "P20" and len(step.frames) >= 2) else len(step.frames) - 1
    fr = step.frames[fi]
    out = {"tag": tag, "path": path, "n_frames": len(step.frames), "used_frame": fi}
    # Nodal U (vector may be len2 or len3 depending on DOFs requested; record raw)
    urows = []
    if "U" in fr.fieldOutputs:
        for v in fr.fieldOutputs["U"].values:
            d = list(v.data)
            urows.append((v.nodeLabel,) + tuple(float(x) for x in d))
    out["U_rows"] = len(urows)
    out["U_dim_sample"] = len(urows[0]) - 1 if urows else 0
    # RF at RP 999999
    rfs = []
    if "RF" in fr.fieldOutputs:
        for v in fr.fieldOutputs["RF"].values:
            if v.nodeLabel == 999999:
                rfs.append(list(v.data))
    out["RF_999999"] = rfs
    # Element SDVs: write per-element SDV1..SDV20 at IP1 (and count IPs)
    sdv_keys = [k for k in sorted(fr.fieldOutputs.keys()) if k.startswith("SDV")]
    # element labels present in SDV fields
    elabels = set()
    if "SDV1" in fr.fieldOutputs:
        for v in fr.fieldOutputs["SDV1"].values:
            elabels.add(v.elementLabel)
    out["sdv_elem_count"] = len(elabels)
    out["sdv_keys"] = sdv_keys
    # coords for nodes 361, 20416, 999999
    out["special_nodes"] = {str(n): list(coords.get(n, (None, None))) for n in (361, 20416, 999999)}
    # adjacent elements for special nodes (physical connectivity)
    adj = {361: [], 20416: []}
    for el, ns in conn.items():
        if 361 in ns: adj[361].append(el)
        if 20416 in ns: adj[20416].append(el)
    out["adjacent_elems_361"] = adj[361][:20]
    out["adjacent_elems_20416"] = adj[20416][:20]
    os.path.exists(OUTDIR) or os.makedirs(OUTDIR)
    # SDV dump: elementLabel, integrationPoint, SDV1..SDV20 (missing -> empty)
    sdv_rows = {}
    for k in sdv_keys:
        for v in fr.fieldOutputs[k].values:
            key = (v.elementLabel, v.integrationPoint)
            row = sdv_rows.setdefault(key, {})
            try:
                row[k] = float(v.data)
            except Exception:
                row[k] = str(v.data)
    odb.close()
    with open(os.path.join(OUTDIR, tag + "_SDV.csv"), "w") as f:
        w = csv.writer(f)
        w.writerow(["element", "ip"] + sdv_keys)
        for (el, ip) in sorted(sdv_rows.keys()):
            w.writerow([el, ip] + [sdv_rows[(el, ip)].get(k, "") for k in sdv_keys])
    out["sdv_rows"] = len(sdv_rows)
    # write CSVs
    os.path.exists(OUTDIR) or os.makedirs(OUTDIR)
    with open(os.path.join(OUTDIR, tag + "_U.csv"), "w") as f:
        w = csv.writer(f)
        w.writerow(["node", "ncomp"] + ["u%d" % i for i in range((max([len(r)-1 for r in urows]) if urows else 0))])
        for r in urows:
            w.writerow(list(r))
    with open(os.path.join(OUTDIR, tag + "_coords.json"), "w") as f:
        json.dump({"coords": {str(k): [float(x) for x in v] for k, v in coords.items()}, "summary": out}, f, default=lambda o: float(o))
    return out

if __name__ == "__main__":
    res = []
    for tag, path in SPECS:
        try:
            res.append(extract(tag, path))
        except Exception as e:
            res.append({"tag": tag, "path": path, "fatal": str(e)})
    print("FORENSICS_EXTRACT_JSON_BEGIN")
    print(json.dumps(res, default=lambda o: float(o)))
    print("FORENSICS_EXTRACT_JSON_END")
