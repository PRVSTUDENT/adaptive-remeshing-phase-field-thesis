#!/usr/bin/env python3
"""Assemble the Case 3 band-refined 3-layer UEL deck (RIKS and monotonic variants).

Physical mesh: case3_band_riks/PK_NORMAL_R3_CASE3_BAND_PHYS.inp
Template blocks: benchmark_36h/case3/solve/PK_NORMAL_R3_CASE3.inp (amplitude,
Step-1 cosine ramp, Step-2 RIKS) and method_a_r3/case3_longq (monotonic Step-2).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CASE = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217"
PHYS = CASE / "case3_band_riks/PK_NORMAL_R3_CASE3_BAND_PHYS.inp"
TEMPLATE_ABANDONED = CASE / "benchmark_36h/case3/solve/PK_NORMAL_R3_CASE3.inp"
TEMPLATE_METHODA = CASE / "method_a_r3/case3_longq/solve/PK_NORMAL_R3_METHODA3.inp"
UEL = CASE / "f42_mixed_uel_committed_obstacle_exp_v5_r3.for"
OUT = CASE / "case3_band_riks"

L0 = 0.285
GC = 0.002280
E_KN = 210.0
NU = 0.30
KRES = 1.0e-7
RP = (20.0, 100.0)


def parse_phys(path: Path):
    nodes, quads, tris = {}, [], []
    mode = ""
    for raw in path.open("r", encoding="utf-8", errors="replace"):
        s = raw.strip()
        if not s:
            continue
        up = s.upper()
        if up.startswith("*NODE"):
            mode = "n"; continue
        if up.startswith("*ELEMENT"):
            mode = "q" if "CPE4" in up else "t" if "CPE3" in up else ""
            continue
        if up.startswith("*"):
            mode = ""; continue
        p = [x.strip() for x in s.split(",")]
        if mode == "n" and len(p) >= 3:
            nodes[int(p[0])] = (float(p[1]), float(p[2]))
        elif mode == "q" and len(p) >= 5:
            quads.append(tuple(int(x) for x in p[1:5]))
        elif mode == "t" and len(p) >= 4:
            tris.append(tuple(int(x) for x in p[1:4]))
    return nodes, quads, tris


def extract_block(path: Path, start_prefix: str, stop_prefixes) -> str:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out, active = [], False
    for ln in lines:
        u = ln.strip().upper()
        if not active and u.startswith(start_prefix.upper()):
            active = True
        elif active and any(u.startswith(p.upper()) for p in stop_prefixes):
            break
        if active:
            out.append(ln)
    if not out:
        raise RuntimeError(f"block {start_prefix} not found in {path}")
    return "\n".join(out) + "\n"


def write_deck(dst: Path, step2_block: str, step2_name: str) -> dict:
    nodes, quads, tris = parse_phys(PHYS)
    nphys = len(quads) + len(tris)
    nnode = len(nodes)
    ids = sorted(nodes)
    remap = {nid: i for i, nid in enumerate(ids, start=1)}

    lower, upper = [], []
    for nid, (x, y) in nodes.items():
        if abs(math.hypot(x - 20.0, y - 20.0) - 5.0) < 0.02:
            lower.append(remap[nid])
        if abs(math.hypot(x - 20.0, y - 100.0) - 5.0) < 0.02:
            upper.append(remap[nid])
    if not lower or not upper:
        raise RuntimeError("pin-hole node sets are empty; geometry mismatch")

    amp = extract_block(TEMPLATE_ABANDONED, "*AMPLITUDE, NAME=COSINE_RAMP", ["*STEP", "*BOUNDARY", "*END STEP"])
    step1 = extract_block(TEMPLATE_ABANDONED, "*STEP, NAME=Step-1", ["*STEP, NAME=Step-2"])

    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("w", encoding="utf-8") as f:
        f.write("** ==========================================================\n")
        f.write("** Case 3 band-refined Normal benchmark (RIKS arc-length)\n")
        f.write("** Elements: %d, Nodes: %d (Quads: %d, Tris: %d)\n" % (nphys, nnode, len(quads), len(tris)))
        f.write("** l0=%.4f mm, h_band<=0.1425, band y=38..79 full width, graded 4 mm ramp\n" % L0)
        f.write("** UEL: f42_mixed_uel_committed_obstacle_exp_v5_r3.for (EXP_V5_R3 capacity)\n")
        f.write("** Step 2 variant: %s\n" % step2_name)
        f.write("** ==========================================================\n")
        f.write("*HEADING\nCase 3 band-refined RIKS normal baseline\n")
        f.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        f.write("*NODE, NSET=ALLNODES\n")
        for nid in ids:
            x, y = nodes[nid]
            f.write("%d, %.9e, %.9e\n" % (remap[nid], x, y))
        f.write("%d, %.9e, %.9e\n" % (999999, RP[0], RP[1]))

        if quads:
            f.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            f.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
            for k, c in enumerate(quads, start=1):
                f.write("%d, %d, %d, %d, %d\n" % (k, *(remap[n] for n in c)))
        if tris:
            f.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            f.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
            for k, c in enumerate(tris, start=1 + len(quads)):
                f.write("%d, %d, %d, %d\n" % (k, *(remap[n] for n in c)))
        off = nphys
        if quads:
            f.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            f.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
            for k, c in enumerate(quads, start=1):
                f.write("%d, %d, %d, %d, %d\n" % (k + off, *(remap[n] for n in c)))
        if tris:
            f.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            f.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
            for k, c in enumerate(tris, start=1 + len(quads)):
                f.write("%d, %d, %d, %d\n" % (k + off, *(remap[n] for n in c)))
        off2 = 2 * nphys
        if quads:
            f.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for k, c in enumerate(quads, start=1):
                f.write("%d, %d, %d, %d, %d\n" % (k + off2, *(remap[n] for n in c)))
        if tris:
            f.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for k, c in enumerate(tris, start=1 + len(quads)):
                f.write("%d, %d, %d, %d\n" % (k + off2, *(remap[n] for n in c)))

        f.write("*ELSET, ELSET=All_elem\n")
        f.write("umatelem_quad%s\n" % (", umatelem_tri" if tris else ""))
        f.write("*ELSET, ELSET=umatelem\nAll_elem\n")
        def write_nset(name, ids):
            f.write("*NSET, NSET=%s\n" % name)
            ids = list(ids)
            for i in range(0, len(ids), 16):
                f.write(", ".join(str(n) for n in ids[i:i + 16]) + "\n")

        write_nset("N_LOWER_HOLE", sorted(lower))
        write_nset("N_UPPER_HOLE", sorted(upper))
        f.write("*NSET, NSET=N_RP\n999999\n")
        f.write("*NSET, NSET=N_PHYS, GENERATE\n1, %d, 1\n" % nnode)

        props = "%.4f, %.4f, %.1f, %.2f, %.1e, %.1f\n" % (L0, GC, E_KN, NU, KRES, float(nphys))
        for setname in (["PHASE_QUAD", "DISP_QUAD"] if quads else []) + (["PHASE_TRI", "DISP_TRI"] if tris else []):
            f.write("*UEL PROPERTY, ELSET=%s\n%s" % (setname, props))
        f.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        f.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.1f, %.2f, %.1f\n" % (E_KN, NU, float(nphys)))
        f.write("*DEPVAR\n20\n")
        for nid in sorted(upper):
            f.write("*EQUATION\n2\n%d, 2, 1.0, 999999, 2, -1.0\n" % nid)

        f.write("\n" + amp)
        f.write(step1)
        f.write(step2_block)

    return {
        "deck": str(dst),
        "deck_sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
        "elements": nphys,
        "nodes_physical": nnode,
        "nodes_total": nnode + 1,
        "quads": len(quads),
        "tris": len(tris),
        "lower_hole_nodes": len(lower),
        "upper_hole_nodes": len(upper),
        "step2_variant": step2_name,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default=str(OUT))
    a = ap.parse_args()
    out = Path(a.outdir)

    riks = extract_block(TEMPLATE_ABANDONED, "*STEP, NAME=Step-2", ["*END STEP"])
    riks = riks.replace("0.0002, 1.0, 1.0E-14, 0.001, 1.0", "1.0E-4, 1.0, 1.0E-14, 0.01")
    riks = riks + "*END STEP\n"
    mono = extract_block(TEMPLATE_METHODA, "*STEP, NAME=Step-2", ["*END STEP"]) + "*END STEP\n"

    r1 = write_deck(out / "PK_NORMAL_R3_CASE3_BAND_RIKS.inp", riks, "RIKS")
    r2 = write_deck(out / "PK_NORMAL_R3_CASE3_BAND_STATIC.inp", mono, "MONOTONIC_STATIC_1430273_STYLE")
    summary = {"riks": r1, "static": r2,
               "uel": str(UEL), "uel_sha256": hashlib.sha256(UEL.read_bytes()).hexdigest(),
               "physics": {"l0": L0, "Gc": GC, "E_GPa": 210.0, "nu": NU},
               "template_abandoned": str(TEMPLATE_ABANDONED),
               "template_methoda": str(TEMPLATE_METHODA)}
    (out / "deck_build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
