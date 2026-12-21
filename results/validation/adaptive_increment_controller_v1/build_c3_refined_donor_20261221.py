#!/usr/bin/env python3
"""Build C3 virgin refined-donor deck from the path-ahead refined mesh (15320 el, notch band h<=l0/2)."""
import re, sys, json, hashlib
from pathlib import Path
REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
EXT = Path(r"D:\Master thesis\Adaptive remeshing")
sys.path.insert(0, str(REPO / "results/validation/cross_benchmark_resolution_v2"))
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402

CAND = EXT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c04_exp5_r2_pathahead_h05_entryq/solve/PK_C3_C04_PA_H05_U062235.inp"
TMPL = EXT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp"
OUT = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_refined_donor_v21/PK_C3_PA_D0RFD_H05.inp"

def parse_candidate(path):
    nodes = {}; quads = {}; tris = {}; nsets = {}
    mode = None; cur_ns = None
    with path.open("r", encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            s = line.strip()
            if not s or s.startswith("**"):
                continue
            if s.startswith("*"):
                up = s.upper()
                if up.startswith("*NODE") and "PRINT" not in up:
                    mode = "n"; cur_ns = None
                elif up.startswith("*ELEMENT") and "TYPE=U1" in up:
                    mode = "q"; cur_ns = None
                elif up.startswith("*ELEMENT") and "TYPE=U3" in up:
                    mode = "t"; cur_ns = None
                elif up.startswith("*NSET"):
                    mode = "ns"; cur_ns = s.split("NSET=")[1].strip().split(",")[0].strip()
                    nsets.setdefault(cur_ns, [])
                else:
                    mode = None; cur_ns = None
                continue
            if mode == "n":
                p = [x.strip() for x in s.split(",")]
                if len(p) >= 3:
                    try:
                        nid = int(p[0])
                        if nid < 999999:
                            nodes[nid] = (float(p[1]), float(p[2]))
                    except ValueError:
                        pass
            elif mode in ("q", "t"):
                p = [x.strip() for x in s.split(",") if x.strip()]
                if len(p) >= 4:
                    try:
                        eid = int(p[0]); conn = [int(x) for x in p[1:]]
                        if mode == "q" and len(conn) == 4:
                            quads[eid] = conn
                        elif mode == "t" and len(conn) == 3:
                            tris[eid] = conn
                    except ValueError:
                        pass
            elif mode == "ns" and cur_ns:
                for x in s.split(","):
                    x = x.strip()
                    if x.isdigit():
                        nsets[cur_ns].append(int(x))
    return nodes, quads, tris, nsets

def main():
    nodes, quads, tris, nsets = parse_candidate(CAND)
    nphys = len(quads) + len(tris)
    nn = len(nodes)
    if sorted(nodes) != list(range(1, nn + 1)):
        raise SystemExit("nodes not contiguous")
    if sorted(list(quads) + list(tris)) != list(range(1, nphys + 1)):
        raise SystemExit("phase elements not contiguous 1..nphys")
    top = [n for n in nsets.get("N_TOP", []) if n <= nn]
    bot = [n for n in nsets.get("N_BOTTOM", []) if n <= nn]
    pin_list = [n for n in nsets.get("N_PIN", []) if n <= nn]
    if len(pin_list) != 1:
        raise SystemExit(f"N_PIN not single: {pin_list}")
    if max(top) > nn or max(bot) > nn:
        raise SystemExit("NSET out of range")
    tmp_head = REPO / "results/validation/adaptive_increment_controller_v1/_c3_donor_head.inp"
    sdb.write_3layer_exp_v5_deck(
        tmp_head, nodes, quads, tris,
        bottom_nids=bot, top_nids=top, pin_nid=pin_list[0], rp_coords=(20.0, 100.0),
        l0_mm=0.285, gc_kn_mm=0.00228, e_gpa=210.0, nu=0.30, k_res=1.0e-7,
        fix_top_u1=True, hanging_ties=[], d_by_nid=None, gp_h_by_elem=None,
        step_mode="DONOR_STATIC", u2_step1=0.048, u2_step2=0.048,
        job_label="PK_C3_PA_D0RFD_H05", include_nodal_phase_output=True, output_freq_step2=1,
    )
    head = tmp_head.read_text(encoding="utf-8").replace("\r\n", "\n")
    tmp_head.unlink()
    # Keep generated mesh/head through just before its *STEP (or *AMPLITUDE)
    cut = len(head)
    for kw in ("\n*AMPLITUDE", "\n*STEP"):
        i = head.find(kw)
        if i >= 0:
            cut = min(cut, i + 1)
    mesh_head = head[:cut].rstrip() + "\n"
    # Use proven coarse C3 donor template tail from *AMPLITUDE through EOF
    tmpl = TMPL.read_text(encoding="utf-8").replace("\r\n", "\n")
    ti = tmpl.find("*AMPLITUDE")
    if ti < 0:
        raise SystemExit("template amplitude missing")
    tail = tmpl[ti:]
    # Refresh header line for new deck
    mesh_head = mesh_head.replace("EXP_V5 Method C PK_C3_PA_D0RFD_H05", "EXP_V5_R2 Method C PK_C3_PA_D0RFD_H05")
    full = mesh_head + "\n" + tail
    # Verify critical provenance and BC/amplitude retained from coarse C3 donor
    for needle in ("RAMP_HOLD_C3_V1_COSINE", "N_RP, 2, 2, 0.048000", "N_BOTTOM, 1, 1, 0.0",
                   "N_TOP, 1, 1, 0.0", "N_PIN, 1, 1, 0.0", "N_RP, 1, 1, 0.0"):
        if needle not in full:
            raise SystemExit(f"missing expected template content: {needle}")
    # Ensure UEL property cards use nphys=15320 everywhere
    full = re.sub(r"(1\.0e-07), 4671\.0", rf"\1, {float(nphys):.1f}", full)
    if full.count(f"1.0e-07, {float(nphys):.1f}") != 4:
        raise SystemExit(f"UEL property rewrite count mismatch: {full.count(f'1.0e-07, {float(nphys):.1f}')}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(full, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(OUT.read_bytes()).hexdigest().upper()
    print(json.dumps({"out": str(OUT), "nodes": nn, "quads": len(quads), "tris": len(tris),
                      "nphys": nphys, "N_TOP": len(top), "N_BOTTOM": len(bot),
                      "N_PIN": pin_list, "sha256": sha}, indent=2))

if __name__ == "__main__":
    main()
