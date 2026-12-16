# -*- coding: utf-8 -*-
from __future__ import print_function
import glob
from odbAccess import openOdb

CANDIDATES = [
    "/scratch9/pr21vyci/runs/mode1_pk_f1768_case1_donor_prep/PK_F1769_C1_DONOR.odb",
    "/scratch9/pr21vyci/runs/f1735_case2_adapted_fracture/PK_F1735_CASE_2_FRAC.odb",
    "/scratch9/pr21vyci/runs/f1752_case2_continuation/PK_F1752_CASE_2_CONTINUATION.odb",
] + sorted(
    glob.glob("/scratch9/pr21vyci/runs/f1731_case2_pilot/*.odb")
    + glob.glob("/scratch9/pr21vyci/runs/f1732_case2_calibrated/*.odb")
    + glob.glob("/scratch9/pr21vyci/runs/mode1_pk_f1739_case1_fracture*/*.odb")
    + glob.glob("/scratch9/pr21vyci/runs/mode1_pk_f1772_case1_remesh/*.odb")
)

for p in CANDIDATES:
    try:
        odb = openOdb(path=p, readOnly=True)
    except Exception as e:
        print("ERR", p, e)
        continue
    inst = list(odb.rootAssembly.instances.values())[0]
    print("ODB:", p, "nodes=", len(inst.nodes), "nphys=", len(inst.elements)//3)
    for sname, st in odb.steps.items():
        u_full = []
        for idx, fr in enumerate(st.frames):
            nu = len(fr.fieldOutputs["U"].values) if "U" in fr.fieldOutputs else 0
            ns = len(fr.fieldOutputs["SDV1"].values) if "SDV1" in fr.fieldOutputs else 0
            if nu > 100 and ns > 0:
                u_full.append((idx, round(float(fr.frameValue), 6), nu, ns))
        print("  STEP:", sname, "n_frames=", len(st.frames), "u_full_count=", len(u_full), "sample=", u_full[:2], u_full[-2:] if len(u_full)>2 else [])
    odb.close()
