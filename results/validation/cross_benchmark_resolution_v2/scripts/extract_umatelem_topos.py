# -*- coding: utf-8 -*-
"""Quick extract of exact physical Q4/T3 connectivity from UMATELEM in C1/C2/C4 ODBs."""
from __future__ import print_function
import gzip
import json
from odbAccess import openOdb

JOBS = {
    "c1_don": "/scratchtemp/pr21vyci/runs/mode1_case1_c00_donor/attempts/pk_c1_c00_donor_t1_1429164.mmaster02/PK_C1_C00_DONOR_T1.odb",
    "c1_rec": "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/attempts/pk_c1_l1_c01_remesh_t1_1429176.mmaster02/PK_C1_L1_C01_REMESH_T1.odb",
    "c2_don": "/scratchtemp/pr21vyci/runs/mode1_case2_c00_donor/attempts/pk_c2_c00_donor_t1_1429165.mmaster02/PK_C2_C00_DONOR_T1.odb",
    "c2_rec": "/scratchtemp/pr21vyci/runs/mode1_case2_l1_c01_remesh/attempts/pk_c2_l1_c01_remesh_t1_1429179.mmaster02/PK_C2_L1_C01_REMESH_T1.odb",
    "c4": "/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext/attempts/pk_c4_committed_ext_t1_1429163.mmaster02/PK_C4_COMMITTED_EXT_T1.odb",
}
out = {}
for k, p in JOBS.items():
    odb = openOdb(path=p, readOnly=True)
    inst = list(odb.rootAssembly.instances.values())[0]
    n_phys = len(inst.elements) // 3
    off = 2 * n_phys
    quads = {}
    tris = {}
    for el in inst.elements:
        lab = int(el.label)
        if lab > off:
            pid = lab - off
            conn = [int(n) for n in el.connectivity]
            if len(conn) == 4:
                quads[str(pid)] = conn
            elif len(conn) == 3:
                tris[str(pid)] = conn
    odb.close()
    out[k] = {"n_phys": n_phys, "n_q": len(quads), "n_t": len(tris), "quads": quads, "tris": tris}

with gzip.open("/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/deep_forensics_v2/umatelem_topos.json.gz", "wb") as gz:
    gz.write(json.dumps(out))
print("TOPOS_OK", {k: (v["n_q"], v["n_t"]) for k, v in out.items()})
