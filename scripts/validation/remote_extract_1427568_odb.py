# -*- coding: utf-8 -*-
"""Read-only Abaqus Python ODB extractor for 1427568.mmaster02 (Step-1-Hold, Step-2-Advance, Step-3-Continue)."""

import json
import sys
from odbAccess import openOdb


def main():
    odb_path = sys.argv[1]
    out_path = sys.argv[2]
    odb = openOdb(odb_path, readOnly=True)
    out = {"odb": odb_path, "steps": {}}
    rp_nset = None
    for nsets in ([odb.rootAssembly.nodeSets] + [inst.nodeSets for inst in odb.rootAssembly.instances.values()]):
        for k in nsets.keys():
            if k.strip().upper() == "N_RP":
                rp_nset = nsets[k]
                break
        if rp_nset is not None:
            break
    for sname in odb.steps.keys():
        step = odb.steps[sname]
        fr_list = []
        for fr in step.frames:
            if rp_nset is not None:
                u_vals = fr.fieldOutputs["U"].getSubset(region=rp_nset).values
                rf_vals = fr.fieldOutputs["RF"].getSubset(region=rp_nset).values
                u_rp = [float(u_vals[0].data[0]), float(u_vals[0].data[1])]
                rf_rp = [float(rf_vals[0].data[0]), float(rf_vals[0].data[1])]
            else:
                u_rp = [float(v.data[0]) for v in fr.fieldOutputs["U"].values if v.nodeLabel == 999999][:1]
                if not u_rp:
                    u_match = [v for v in fr.fieldOutputs["U"].values if int(v.nodeLabel) == 999999][0]
                    rf_match = [v for v in fr.fieldOutputs["RF"].values if int(v.nodeLabel) == 999999][0]
                    u_rp = [float(u_match.data[0]), float(u_match.data[1])]
                    rf_rp = [float(rf_match.data[0]), float(rf_match.data[1])]
                else:
                    u_match = [v for v in fr.fieldOutputs["U"].values if int(v.nodeLabel) == 999999][0]
                    rf_match = [v for v in fr.fieldOutputs["RF"].values if int(v.nodeLabel) == 999999][0]
                    u_rp = [float(u_match.data[0]), float(u_match.data[1])]
                    rf_rp = [float(rf_match.data[0]), float(rf_match.data[1])]
            sdv_vals = fr.fieldOutputs["SDV1"].values
            fr_list.append({
                "increment": int(fr.incrementNumber),
                "frameValue": float(fr.frameValue),
                "U": u_rp,
                "RF": rf_rp,
                "SDV1": [[int(v.elementLabel), int(v.integrationPoint), float(v.data)] for v in sdv_vals],
            })
        out["steps"][sname] = fr_list
    odb.close()
    with open(out_path, "w") as f:
        json.dump(out, f)
    print("ODB_EXTRACTED_OK", sum(len(v) for v in out["steps"].values()))


if __name__ == "__main__":
    main()
