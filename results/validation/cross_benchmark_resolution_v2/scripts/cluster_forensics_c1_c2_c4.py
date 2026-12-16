# -*- coding: utf-8 -*-
"""Read-only cluster forensic extraction for Case 4 (1429163) and Case 1/2 (1429164/1429176, 1429165/1429179)."""
from __future__ import print_function
import json
import os
from odbAccess import openOdb


def inspect_c4():
    adir = "/scratchtemp/pr21vyci/runs/mode1_case4_f1721_ext/attempts/pk_c4_committed_ext_t1_1429163.mmaster02"
    sta_p = os.path.join(adir, "PK_C4_COMMITTED_EXT_T1.sta")
    msg_p = os.path.join(adir, "PK_C4_COMMITTED_EXT_T1.msg")
    odb_p = os.path.join(adir, "PK_C4_COMMITTED_EXT_T1.odb")

    cutbacks = []
    accepted_s1 = 0
    accepted_s2 = 0
    for ln in open(sta_p, "r"):
        parts = ln.split()
        if len(parts) >= 9 and parts[0].isdigit() and parts[1].isdigit():
            st, inc = int(parts[0]), int(parts[1])
            att = parts[2]
            if att.endswith("U"):
                cutbacks.append(ln.strip())
            else:
                if st == 1:
                    accepted_s1 += 1
                elif st == 2:
                    accepted_s2 += 1

    # Check first divergence in MSG
    msg_errs = []
    with open(msg_p, "r") as mf:
        lines = mf.readlines()
    for i, ln in enumerate(lines):
        if "DIVERG" in ln or "***ERROR" in ln or "EQUILIBRIUM NOT ACHIEVED" in ln or "CUTBACK" in ln or "CONVERGENCE CHECKS" in ln and i > len(lines) - 120:
            msg_errs.append((i + 1, ln.rstrip("\r\n")))

    odb = openOdb(path=odb_p, readOnly=True)
    s1 = odb.steps["Step-1"]
    s2 = odb.steps["Step-2"]
    inst = list(odb.rootAssembly.instances.values())[0]
    rp_set = inst.nodeSets["N_RP"]
    rp_nid = int(rp_set.nodes[0].label)

    last_frames = []
    for idx in range(max(0, len(s2.frames) - 10), len(s2.frames)):
        fr = s2.frames[idx]
        u2 = [float(v.data[1]) for v in fr.fieldOutputs["U"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
        rf2 = [float(v.data[1]) for v in fr.fieldOutputs["RF"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
        last_frames.append({
            "frame": idx,
            "desc": fr.description,
            "frameValue": float(fr.frameValue),
            "u2_mm": u2,
            "rf2_kN": rf2,
        })

    hist_e = {}
    try:
        reg = list(s2.historyRegions.values())[0]
        for k in ("ALLSE", "ALLWK", "ETOTAL"):
            if k in reg.historyOutputs:
                data = reg.historyOutputs[k].data
                hist_e[k] = data[-5:]
    except Exception:
        pass

    n_s1_frames = len(s1.frames)
    n_s2_frames = len(s2.frames)
    odb.close()
    return {
        "accepted_s1": accepted_s1,
        "accepted_s2": accepted_s2,
        "n_s1_frames": n_s1_frames,
        "n_s2_frames": n_s2_frames,
        "cutbacks": cutbacks,
        "msg_tail_signals": msg_errs[-20:],
        "last_10_s2_frames": last_frames,
        "s2_hist_energies_tail": hist_e,
    }


def inspect_c1_c2_energies():
    targets = [
        ("c1_donor_1429164", "/scratchtemp/pr21vyci/runs/mode1_case1_c00_donor/attempts/pk_c1_c00_donor_t1_1429164.mmaster02/PK_C1_C00_DONOR_T1.odb", "Step-2", 80),
        ("c1_recv_1429176", "/scratchtemp/pr21vyci/runs/mode1_case1_l1_c01_remesh/attempts/pk_c1_l1_c01_remesh_t1_1429176.mmaster02/PK_C1_L1_C01_REMESH_T1.odb", "Step-1-Hold", -1),
        ("c2_donor_1429165", "/scratchtemp/pr21vyci/runs/mode1_case2_c00_donor/attempts/pk_c2_c00_donor_t1_1429165.mmaster02/PK_C2_C00_DONOR_T1.odb", "Step-2", 47),
        ("c2_recv_1429179", "/scratchtemp/pr21vyci/runs/mode1_case2_l1_c01_remesh/attempts/pk_c2_l1_c01_remesh_t1_1429179.mmaster02/PK_C2_L1_C01_REMESH_T1.odb", "Step-1-Hold", -1),
    ]
    out = {}
    for key, odb_p, sname, fidx in targets:
        odb = openOdb(path=odb_p, readOnly=True)
        step = odb.steps[sname]
        idx = (len(step.frames) - 1) if fidx < 0 else fidx
        fr = step.frames[idx]
        inst = list(odb.rootAssembly.instances.values())[0]
        n_phys = len(inst.elements) // 3
        offset_vis = 2 * n_phys
        rp_set = inst.nodeSets["N_RP"]
        rp_nid = int(rp_set.nodes[0].label)
        u2 = [float(v.data[1]) for v in fr.fieldOutputs["U"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]
        rf2 = [float(v.data[1]) for v in fr.fieldOutputs["RF"].getSubset(region=rp_set).values if int(v.nodeLabel) == rp_nid][0]

        umat = inst.elementSets["UMATELEM"] if "UMATELEM" in inst.elementSets else inst.elementSets["umatelem"]
        svals = [v.data for v in fr.fieldOutputs["S"].getSubset(region=umat).values]
        evols = {int(v.elementLabel) - offset_vis: float(v.data) for v in fr.fieldOutputs["EVOL"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis}
        sdv1 = [float(v.data) for v in fr.fieldOutputs["SDV1"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis]
        sdv2 = [float(v.data) for v in fr.fieldOutputs["SDV2"].getSubset(region=umat).values if int(v.elementLabel) > offset_vis]

        hist = {}
        try:
            reg = list(step.historyRegions.values())[0]
            for hk in ("ALLSE", "ALLWK", "ALLIE", "ETOTAL"):
                if hk in reg.historyOutputs:
                    data = reg.historyOutputs[hk].data
                    hist[hk] = data[idx] if idx < len(data) else data[-1]
        except Exception:
            pass

        # Read uel_energy_balance.csv row at hold or target
        ueb_p = os.path.join(os.path.dirname(odb_p), "uel_energy_balance.csv")
        ueb_match = None
        if os.path.isfile(ueb_p):
            import csv
            rows = list(csv.DictReader(open(ueb_p)))
            for r in rows:
                st_r = int(r["Step"])
                if sname == "Step-1-Hold" and st_r == 1:
                    ueb_match = r
                elif sname == "Step-2" and st_r == 2 and abs(float(r["StepTime"]) - float(fr.frameValue)) < 0.015:
                    ueb_match = r
                    break

        out[key] = {
            "step": sname,
            "frame": idx,
            "desc": str(fr.description),
            "frameValue": float(fr.frameValue),
            "n_phys": n_phys,
            "total_area": sum(evols.values()),
            "u2_mm": u2,
            "rf2_kN": rf2,
            "sdv1_min_max": [min(sdv1), max(sdv1)],
            "sdv2_min_max": [min(sdv2), max(sdv2)],
            "hist": hist,
            "ueb_row": ueb_match,
        }
        odb.close()
    return out


def main():
    res = {"case4": inspect_c4(), "case12_energies": inspect_c1_c2_energies()}
    with open("/scratchtemp/pr21vyci/c1_c2_c4_forensics.json", "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
