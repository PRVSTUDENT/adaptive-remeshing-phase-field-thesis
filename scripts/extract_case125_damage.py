import os
import sys
import json
import odbAccess

def parse_physical_inp(inp_path):
    nodes = {}
    elements = []
    in_nodes = False
    in_elements = False
    elem_type = None

    with open(inp_path, "r") as f:
        for line in f:
            l = line.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                in_nodes = False
                in_elements = False
                u = l.upper()
                if u.startswith("*NODE"):
                    in_nodes = True
                elif u.startswith("*ELEMENT") and "OUTPUT" not in u:
                    in_elements = True
                    if "CPE4" in u or "CPS4" in u or "QUAD" in u or "U1" in u or "U2" in u:
                        elem_type = "QUAD"
                    elif "CPE3" in u or "CPS3" in u or "TRI" in u or "U3" in u or "U4" in u:
                        elem_type = "TRI"
                    else:
                        elem_type = "UNKNOWN"
                continue
            if in_nodes:
                parts = [p.strip() for p in l.split(",") if p.strip()]
                if len(parts) >= 3:
                    try:
                        nid = int(parts[0])
                        nodes[nid] = [float(parts[1]), float(parts[2])]
                    except ValueError:
                        pass
            elif in_elements:
                parts = [p.strip() for p in l.split(",") if p.strip()]
                try:
                    conn = [int(p) for p in parts[1:]]
                    if len(conn) == 4:
                        elements.append(conn)
                    elif len(conn) == 3:
                        elements.append(conn)
                except ValueError:
                    pass
    return nodes, elements

def extract_case_cycle(phys_path, odb_path, out_json):
    if not os.path.exists(phys_path):
        print("Missing PHYS: %s" % phys_path)
        return False
    if not os.path.exists(odb_path):
        print("Missing ODB: %s" % odb_path)
        return False

    nodes, elements = parse_physical_inp(phys_path)
    print("Parsed %s: %d nodes, %d elements" % (phys_path, len(nodes), len(elements)))

    odb = odbAccess.openOdb(odb_path, readOnly=True)
    s_keys = list(odb.steps.keys())
    frame = odb.steps[s_keys[-1]].frames[-1]

    inst = list(odb.rootAssembly.instances.values())[0]
    num_elems = len(inst.elements)
    num_phys = len(elements)

    sdv1 = frame.fieldOutputs['SDV1']
    d_gp = {}
    for val in sdv1.values:
        eid = val.elementLabel
        phys_eid = (eid - 1) % num_phys + 1 if num_phys > 0 else eid
        d_gp["%d_%d" % (phys_eid, val.integrationPoint)] = float(val.data)

    node_elem_d = {}
    for eid_idx, conn in enumerate(elements):
        phys_eid = eid_idx + 1
        gp_d_vals = [d_gp.get("%d_%d" % (phys_eid, g), 0.0) for g in range(1, 5) if "%d_%d" % (phys_eid, g) in d_gp]
        if gp_d_vals:
            elem_avg = sum(gp_d_vals) / float(len(gp_d_vals))
            for n in conn:
                if n not in node_elem_d:
                    node_elem_d[n] = []
                node_elem_d[n].append(elem_avg)

    d_nodal = {}
    for nid in nodes:
        if nid in node_elem_d and node_elem_d[nid]:
            d_nodal[nid] = round(max(0.0, min(1.0, sum(node_elem_d[nid]) / float(len(node_elem_d[nid])))), 6)
        else:
            d_nodal[nid] = 0.0

    max_d = max(d_nodal.values()) if d_nodal else 0.0
    odb.close()

    data = {
        "num_phys_elements": len(elements),
        "num_nodes": len(nodes),
        "max_damage": max_d,
        "node_coords": nodes,
        "elements": elements,
        "d_nodal": d_nodal
    }
    with open(out_json, "w") as f:
        json.dump(data, f)
    print("Saved %s: %d elements, %d nodes, max_d=%.4f" % (out_json, len(elements), len(nodes), max_d))
    return True

if __name__ == "__main__":
    out_dir = r"D:\Master thesis\Adaptive remeshing\docs\meetings\2026-12-02\extracted_data"

    # Case 5
    c5_dir = r"D:\mc3_local\case5_full_run"
    c5_jobs = [
        ("case5_cycle0", "PK_METHOD_C_CASE5_COARSE_PHYS.inp", "PK_METHOD_C_CASE5_COARSE_JOB1.odb")
    ] + [
        ("case5_cycle%d" % i, "PK_METHOD_C_CASE5_CYCLE%d_PHYS.inp" % i, "PK_METHOD_C_CASE5_CYCLE%d.odb" % i) for i in range(1, 11)
    ]
    for tag, phys, odb in c5_jobs:
        extract_case_cycle(os.path.join(c5_dir, phys), os.path.join(c5_dir, odb), os.path.join(out_dir, tag + ".json"))

    print("ALL CASE 5 EXTRACTIONS COMPLETE")
