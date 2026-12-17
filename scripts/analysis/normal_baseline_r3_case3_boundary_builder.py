# -*- coding: utf-8 -*-
"""
scripts/cost_analysis/build_all_area_refined_decks.py
======================================================
Builds the complete 3-layer Abaqus input decks and physical meshes for all 8
computational cost analysis problems using the verified Codex area-refined meshes:
1. Case 1 Normal (30,056 elements)
2. Case 2 Normal (33,085 elements)
3. Case 3 Normal (146,747 elements)
4. Case 5 Normal (155,054 elements)
5. Novel Normal (60,899 elements)
6. Complex 1 Normal (59,823 elements)
7. Complex 2 Normal (64,214 elements)
8. Complex 3 Normal (60,899 elements)
"""

from __future__ import print_function, division
import os
import sys
import math
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

CONFIGS = [
    {
        "id": "case1",
        "name": "PK_COST_CASE1_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/case1/normal/case1_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/case1/normal",
        "expected_elements": 30056,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0050,
        "step2_u2": 0.008401,
        "step2_mode": "STATIC",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "case2",
        "name": "PK_COST_CASE2_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/case2/normal/case2_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/case2/normal",
        "expected_elements": 33085,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0050,
        "step2_u2": 0.009395,
        "step2_mode": "STATIC",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "case3",
        "name": "PK_COST_CASE3_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/case3/normal/case3_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/case3/normal",
        "expected_elements": 146747,
        "l0": 0.1500,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0500,
        "step2_u2": 0.345606,
        "step2_mode": "RIKS",
        "is_mixed": False,
        "is_pin_loaded": True,
    },
    {
        "id": "case5",
        "name": "PK_COST_CASE5_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/case5/normal/case5_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/case5/normal",
        "expected_elements": 155054,
        "l0": 0.0080,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0050,
        "step2_u2": 0.010105,
        "step2_mode": "STATIC",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "novel",
        "name": "PK_COST_NOVEL_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/novel/normal/novel_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/novel/normal",
        "expected_elements": 60899,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0045,
        "step2_u2": 0.008584,
        "step2_mode": "RIKS",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "complex1",
        "name": "PK_COST_C1_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/complex1/normal/complex1_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/complex1/normal",
        "expected_elements": 59823,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0045,
        "step2_u2": 0.007064,
        "step2_mode": "RIKS",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "complex2",
        "name": "PK_COST_C2_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/complex2/normal/complex2_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/complex2/normal",
        "expected_elements": 64214,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0045,
        "step2_u2": 0.007710,
        "step2_mode": "RIKS",
        "is_mixed": False,
        "is_pin_loaded": False,
    },
    {
        "id": "complex3",
        "name": "PK_COST_C3_NORMAL",
        "msh": REPO_ROOT / "models/computational_cost_analysis/complex3/normal/complex3_paired.msh",
        "out_dir": REPO_ROOT / "models/computational_cost_analysis/complex3/normal",
        "expected_elements": 60899,
        "l0": 0.0075,
        "gc": 0.0027,
        "e": 210.0,
        "nu": 0.3,
        "k": 1.0e-7,
        "step1_u2": 0.0045,
        "step1_u1": 0.00225,
        "step2_u2": 0.008586,
        "step2_u1": 0.004293,
        "step2_mode": "RIKS",
        "is_mixed": True,
        "is_pin_loaded": False,
    },
]

def parse_msh(msh_path):
    nodes = {}
    quads = {}
    tris = {}
    with open(msh_path, "r") as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line == "$Nodes":
            i += 1
            num_nodes = int(lines[i].strip())
            i += 1
            for _ in range(num_nodes):
                parts = lines[i].split()
                nid = int(parts[0])
                nodes[nid] = (float(parts[1]), float(parts[2]))
                i += 1
            continue
        elif line == "$Elements":
            i += 1
            num_elem = int(lines[i].strip())
            i += 1
            for _ in range(num_elem):
                parts = [int(x) for x in lines[i].split()]
                eid = parts[0]
                typ = parts[1]
                ntags = parts[2]
                conn = parts[3 + ntags:]
                if typ == 2:
                    tris[eid] = conn
                elif typ == 3:
                    quads[eid] = conn
                i += 1
            continue
        i += 1
    return nodes, quads, tris

def write_wrapped_nset(out, set_name, node_list, per_line=16):
    out.write("*NSET, NSET=%s\n" % set_name)
    sorted_nodes = sorted(node_list)
    for i in range(0, len(sorted_nodes), per_line):
        chunk = sorted_nodes[i:i + per_line]
        out.write(", ".join(str(n) for n in chunk) + "\n")

def build_deck(cfg):
    print("Processing %s..." % cfg["id"])
    nodes, raw_quads, raw_tris = parse_msh(cfg["msh"])

    # Renumber elements contiguously: quads 1..N_quad, tris N_quad+1..N_total
    quads = {}
    for idx, (old_id, conn) in enumerate(sorted(raw_quads.items()), start=1):
        quads[idx] = conn
    tris = {}
    start_tri = len(quads) + 1
    for idx, (old_id, conn) in enumerate(sorted(raw_tris.items()), start=start_tri):
        tris[idx] = conn

    num_phys = len(quads) + len(tris)
    assert num_phys == cfg["expected_elements"], f"Element count mismatch for {cfg['id']}: {num_phys} vs {cfg['expected_elements']}"

    num_phys_f = float(num_phys)
    offset_disp = num_phys
    offset_vis = 2 * num_phys
    rp_nid = 999999

    # Write Companion Physical Mesh
    phys_path = cfg["out_dir"] / (cfg["name"] + "_PHYS.inp")
    with open(phys_path, "w") as f:
        f.write("** ============================================================\n")
        f.write("** %s Area-Refined Physical Mesh\n" % cfg["id"].upper())
        f.write("** Elements: %d (Quads: %d, Tris: %d), Nodes: %d\n" % (num_phys, len(quads), len(tris), len(nodes)))
        f.write("** ============================================================\n")
        f.write("*NODE\n")
        for nid in sorted(nodes.keys()):
            f.write("%d, %.12e, %.12e\n" % (nid, nodes[nid][0], nodes[nid][1]))
        if quads:
            f.write("*ELEMENT, TYPE=CPE4, ELSET=E_QUAD\n")
            for eid in sorted(quads.keys()):
                f.write("%d, %s\n" % (eid, ", ".join(str(n) for n in quads[eid])))
        if tris:
            f.write("*ELEMENT, TYPE=CPE3, ELSET=E_TRI\n")
            for eid in sorted(tris.keys()):
                f.write("%d, %s\n" % (eid, ", ".join(str(n) for n in tris[eid])))
        f.write("*ELSET, ELSET=ALL_ELEMENTS\n")
        if quads and tris:
            f.write("E_QUAD, E_TRI\n")
        elif quads:
            f.write("E_QUAD\n")
        else:
            f.write("E_TRI\n")

    # Identify Boundary Nodes
    deck_path = cfg["out_dir"] / (cfg["name"] + ".inp")

    if cfg["is_pin_loaded"]:
        # Case 3 CTS Pin loaded
        low_hole_nodes = []
        upp_hole_nodes = []
        tol_hole = 0.20
        # Select only topology boundary nodes: the historical annulus alone also
        # captures interior mesh nodes as h decreases.
        from collections import Counter
        counts = Counter()
        for conn in list(quads.values()) + list(tris.values()):
            for a, b in zip(conn, conn[1:] + conn[:1]):
                counts[tuple(sorted((a, b)))] += 1
        boundary_nodes = {n for edge, count in counts.items() if count == 1 for n in edge}
        for nid, (x, y) in nodes.items():
            if nid not in boundary_nodes:
                continue
            if abs(math.hypot(x - 20.0, y - 20.0) - 5.0) <= tol_hole:
                low_hole_nodes.append(nid)
            if abs(math.hypot(x - 20.0, y - 100.0) - 5.0) <= tol_hole:
                upp_hole_nodes.append(nid)
        rp_coord = (20.0, 100.0)
    else:
        bottom_nodes = []
        top_nodes = []
        pin_node = None
        min_bottom_x = 1e9
        for nid, (x, y) in nodes.items():
            if abs(y - 0.0) < 1e-4:
                bottom_nodes.append(nid)
                if x < min_bottom_x:
                    min_bottom_x = x
                    pin_node = nid
            if abs(y - 1.0) < 1e-4:
                top_nodes.append(nid)
        rp_coord = (0.5, 1.0)

    with open(deck_path, "w") as out:
        out.write("** ==========================================================\n")
        out.write("** Abaqus Input Deck - 3-Layer Method C Phase-Field Model\n")
        out.write("** Benchmark: %s Area-Refined Normal Baseline\n" % cfg["id"].upper())
        out.write("** Elements: %d, Nodes: %d (Quads: %d, Tris: %d)\n" % (num_phys, len(nodes), len(quads), len(tris)))
        out.write("** Material: E = %.1f GPa, nu = %.2f, Gc = %.6f kN/mm, l0 = %.4f mm\n" % (cfg["e"], cfg["nu"], cfg["gc"], cfg["l0"]))
        out.write("** Terminal Displacement: u2 = %.6f mm\n" % cfg["step2_u2"])
        out.write("** Subroutine: f42_mixed_uel.for (CE8D5EDC... bitwise frozen)\n")
        out.write("** ==========================================================\n")
        out.write("*HEADING\n%s Area-Refined Normal Baseline Analysis\n" % cfg["id"].upper())
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")

        # NODES
        out.write("** ----------------------------------------------------------\n")
        out.write("** NODES\n")
        out.write("** ----------------------------------------------------------\n")
        out.write("*NODE, NSET=ALLNODES\n")
        for nid in sorted(nodes.keys()):
            out.write("%d, %.12e, %.12e\n" % (nid, nodes[nid][0], nodes[nid][1]))
        out.write("%d, %.12e, %.12e\n" % (rp_nid, rp_coord[0], rp_coord[1]))

        # LAYER 1: Phase UEL (DOF 3)
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 1: Phase-Field User Elements (DOF 3)\n")
        out.write("** ----------------------------------------------------------\n")
        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in quads[eid])))
        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in tris[eid])))

        # LAYER 2: Disp UEL (DOFs 1, 2)
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 2: Displacement User Elements (DOFs 1, 2)\n")
        out.write("** ----------------------------------------------------------\n")
        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in quads[eid])))
        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in tris[eid])))

        # LAYER 3: Companion Elements (UMAT)
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 3: Companion Standard Elements (UMAT)\n")
        out.write("** ----------------------------------------------------------\n")
        if quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in quads[eid])))
        if tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in tris[eid])))

        out.write("*ELSET, ELSET=All_elem\n")
        if quads and tris:
            out.write("umatelem_quad, umatelem_tri\n")
        elif quads:
            out.write("umatelem_quad\n")
        else:
            out.write("umatelem_tri\n")
        out.write("*ELSET, ELSET=umatelem\nAll_elem\n")

        # Boundary Node sets
        if cfg["is_pin_loaded"]:
            write_wrapped_nset(out, "N_LOWER_HOLE", low_hole_nodes)
            write_wrapped_nset(out, "N_UPPER_HOLE", upp_hole_nodes)
            out.write("*NSET, NSET=N_RP\n%d\n" % rp_nid)
        else:
            write_wrapped_nset(out, "N_BOTTOM", bottom_nodes)
            write_wrapped_nset(out, "N_TOP", top_nodes)
            out.write("*NSET, NSET=N_PIN\n%d\n" % pin_node)
            out.write("*NSET, NSET=N_RP\n%d\n" % rp_nid)

        # UEL Properties
        if quads:
            out.write("*UEL PROPERTY, ELSET=PHASE_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (cfg["l0"], cfg["gc"], cfg["e"], cfg["nu"], cfg["k"], num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (cfg["l0"], cfg["gc"], cfg["e"], cfg["nu"], cfg["k"], num_phys_f))
        if tris:
            out.write("*UEL PROPERTY, ELSET=PHASE_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (cfg["l0"], cfg["gc"], cfg["e"], cfg["nu"], cfg["k"], num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (cfg["l0"], cfg["gc"], cfg["e"], cfg["nu"], cfg["k"], num_phys_f))

        # Companion Solid Section & User Material
        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n")
        out.write("*USER MATERIAL, CONSTANTS=3\n")
        out.write("%.1f, %.2f, %.1f\n" % (cfg["e"], cfg["nu"], num_phys_f))
        out.write("*DEPVAR\n20\n")

        # Initial Conditions: TYPE=SOLUTION (SVARS 1..18 for Layer 1, undamaged d=0, H=0, SVAR 15 = 1.0)
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            sv = [0.0]*4 + [0.0]*4 + [0.0]*4 + [0.0, 0.0, 1.0, 0.0, 0.0, 0.0]
            card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
            card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
            card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
            out.write(card1 + "\n" + card2 + "\n" + card3 + "\n")
        for eid in sorted(tris.keys()):
            sv = [0.0]*3 + [0.0] + [0.0]*2 + [0.0]*3 + [0.0]*3 + [0.0, 0.0, 1.0, 0.0, 0.0, 0.0]
            card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
            card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
            card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
            out.write(card1 + "\n" + card2 + "\n" + card3 + "\n")

        # Kinematic Coupling Equations
        if cfg["is_pin_loaded"]:
            for nid in sorted(upp_hole_nodes):
                out.write("*EQUATION\n2\n")
                out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))
        elif cfg["is_mixed"]:
            for nid in sorted(top_nodes):
                out.write("*EQUATION\n2\n")
                out.write("%d, 1, 1.0, %d, 1, -1.0\n" % (nid, rp_nid))
                out.write("*EQUATION\n2\n")
                out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))
        else:
            for nid in sorted(top_nodes):
                out.write("*EQUATION\n2\n")
                out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))

        # STEP 1: Linear Precritical Loading
        out.write("** ----------------------------------------------------------\n")
        out.write("** STEP 1: Pre-critical Baseline Loading to uy = %.6f mm\n" % cfg["step1_u2"])
        out.write("** ----------------------------------------------------------\n")
        out.write("*STEP, NAME=Step-1, NLGEOM=NO, INC=1000\n")
        out.write("*STATIC\n")
        out.write("0.02, 1.0, 1.0E-14, 0.05\n")
        out.write("*BOUNDARY\n")
        if cfg["is_pin_loaded"]:
            out.write("N_LOWER_HOLE, 1, 2, 0.0\n")
            out.write("N_UPPER_HOLE, 1, 1, 0.0\n")
            out.write("N_RP, 1, 1, 0.0\n")
            out.write("N_RP, 2, 2, %.8e\n" % cfg["step1_u2"])
        elif cfg["is_mixed"]:
            out.write("N_BOTTOM, 1, 2, 0.0\n")
            out.write("N_RP, 1, 1, %.8e\n" % cfg["step1_u1"])
            out.write("N_RP, 2, 2, %.8e\n" % cfg["step1_u2"])
        else:
            out.write("N_BOTTOM, 2, 2, 0.0\n")
            out.write("N_PIN, 1, 1, 0.0\n")
            out.write("N_TOP, 1, 1, 0.0\n")
            out.write("N_RP, 2, 2, %.8e\n" % cfg["step1_u2"])

        out.write("*OUTPUT, FIELD, FREQUENCY=99999\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV\n")
        out.write("*OUTPUT, HISTORY, FREQUENCY=1\n")
        if cfg["is_mixed"]:
            out.write("*NODE OUTPUT, NSET=N_RP\nU1, U2, RF1, RF2\n")
            out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU1, U2, RF1, RF2\n")
        else:
            out.write("*NODE OUTPUT, NSET=N_RP\nU2, RF2\n")
            out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*EL PRINT, FREQ=0\n")
        out.write("*END STEP\n")

        # STEP 2: Fracture Propagation
        out.write("** ----------------------------------------------------------\n")
        out.write("** STEP 2: Forward Fracture Propagation to terminal uy = %.6f mm\n" % cfg["step2_u2"])
        out.write("** ----------------------------------------------------------\n")
        if cfg["step2_mode"] == "RIKS":
            out.write("*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n")
            out.write("*STATIC, RIKS\n")
            out.write("0.01, 1.0, 1.0E-14, 0.05, 1.0\n")
            out.write("*BOUNDARY, OP=MOD\n")
            if cfg["is_mixed"]:
                out.write("N_RP, 1, 1, %.8e\n" % cfg["step2_u1"])
                out.write("N_RP, 2, 2, %.8e\n" % cfg["step2_u2"])
            else:
                out.write("N_RP, 2, 2, %.8e\n" % cfg["step2_u2"])
        else:
            out.write("*STEP, NAME=Step-2, NLGEOM=NO, INC=20000\n")
            out.write("*STATIC\n")
            out.write("0.002, 1.0, 1.0E-8, 0.002\n")
            out.write("*BOUNDARY\n")
            out.write("N_RP, 2, 2, %.8e\n" % cfg["step2_u2"])

        out.write("*OUTPUT, FIELD, FREQUENCY=99999\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, SDV\n")
        out.write("*OUTPUT, HISTORY, FREQUENCY=1\n")
        if cfg["is_mixed"]:
            out.write("*NODE OUTPUT, NSET=N_RP\nU1, U2, RF1, RF2\n")
            out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU1, U2, RF1, RF2\n")
        else:
            out.write("*NODE OUTPUT, NSET=N_RP\nU2, RF2\n")
            out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*EL PRINT, FREQ=0\n")
        out.write("*END STEP\n")

    print("  -> Wrote %s (%d elements, %d nodes)" % (deck_path.name, num_phys, len(nodes)))

def main():
    for cfg in CONFIGS:
        build_deck(cfg)
    print("\nAll 8 area-refined normal decks successfully built!")

if __name__ == "__main__":
    main()
