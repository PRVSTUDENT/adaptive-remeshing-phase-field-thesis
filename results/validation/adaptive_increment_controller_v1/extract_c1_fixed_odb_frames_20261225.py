import gzip, json, sys
from pathlib import Path

ODB = Path(
    r"D:\Master thesis\normal-baselines-20261217\models\pandey_kumar_mode1\normal_baseline_20261217"
    r"\harvest_20261218\1430160_terminal\PK_NORM_R3_CASE1_EQ.odb"
)
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "fixed_c1_frames.json.gz"
WANT = {('Step-1', 220), ('Step-2', 160), ('Step-2', 180), ('Step-2', 200),
        ('Step-2', 300), ('Step-2', 400), ('Step-2', 500)}

from odbAccess import openOdb  # noqa: E402

odb = openOdb(str(ODB), readOnly=True)
asm = odb.rootAssembly
inst = asm.instances['PART-1-1']
nodes = {int(n.label): [float(n.coordinates[0]), float(n.coordinates[1])] for n in inst.nodes}
quads = {}
tris = {}
for e in inst.elements:
    if e.type == 'CPE4':
        quads[int(e.label)] = [int(x) for x in e.connectivity]
    elif e.type == 'CPE3':
        tris[int(e.label)] = [int(x) for x in e.connectivity]
phys_nodes = sorted({n for c in list(quads.values()) + list(tris.values()) for n in c})
nodes_phys = {str(n): nodes[n] for n in phys_nodes if n in nodes}
n_rp = inst.nodeSets['N_RP']
phys_elem = set(quads) | set(tris)
out = {"nodes": nodes_phys, "quads": {str(k): v for k, v in quads.items()},
       "tris": {str(k): v for k, v in tris.items()}, "frames": []}
for sname, st in odb.steps.items():
    for fr in st.frames:
        if (sname, int(fr.incrementNumber)) not in WANT:
            continue
        u_vals = {str(int(v.nodeLabel)): [float(v.data[0]), float(v.data[1])]
                  for v in fr.fieldOutputs['U'].values if int(v.nodeLabel) in phys_nodes}
        rp_u = {str(int(v.nodeLabel)): [float(x) for x in v.data]
                for v in fr.fieldOutputs['U'].getSubset(region=n_rp).values}
        rp_rf = {str(int(v.nodeLabel)): [float(x) for x in v.data]
                 for v in fr.fieldOutputs['RF'].getSubset(region=n_rp).values}
        sdv1 = {}
        for v in fr.fieldOutputs['SDV1'].values:
            eid = int(v.elementLabel)
            if eid in phys_elem:
                gp = int(getattr(v, 'integrationPoint', 1) or 1)
                sdv1.setdefault(str(eid), {})[str(gp)] = float(v.data)
        out["frames"].append({"step": sname, "inc": int(fr.incrementNumber), "u": u_vals,
                              "sdv1": sdv1, "rp_u": rp_u, "rp_rf": rp_rf})
odb.close()
with gzip.open(str(OUT), 'wb', compresslevel=1) as gz:
    gz.write(json.dumps(out, separators=(',', ':')).encode('utf-8'))
print("WROTE", OUT)
