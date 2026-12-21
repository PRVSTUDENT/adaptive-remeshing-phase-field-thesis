#!/usr/bin/env python3
"""Build BROAD path-ahead refined donor INPs (h<=l0/2 around notch+expected path) for C1/C2."""
import json, math, re, sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
V1 = REPO / "results/validation/adaptive_increment_controller_v1"
PKG = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(V1)); sys.path.insert(0, str(REPO / "results/validation/cross_benchmark_resolution_v2"))
import conforming_green_refiner as cgr
import shared_deck_and_pkg_builder_v2 as sdb
from scipy.spatial import cKDTree

TERMINAL_SNAPSHOTS = {
    "case1": REPO / "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v21/attempts/cycle14_att01_h0/mesh_damage_snapshot.json",
    "case2": REPO / "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21/attempts/cycle32_att01_h0/mesh_damage_snapshot.json",
}


def load_terminal_damage_points(case: str, notch_center: Tuple[float, float], l0: float, d_thresh: float = 0.20):
    snap_path = TERMINAL_SNAPSHOTS[case]
    snap = json.loads(snap_path.read_text(encoding="utf-8"))
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    pts = []
    for row in snap.get("d_node") or []:
        nid, dv = int(row[0]), float(row[1])
        if dv >= d_thresh and nid in nodes:
            pts.append(nodes[nid])
    pts.append((float(notch_center[0]), float(notch_center[1])))
    # remove near-duplicate coords for KDTree stability
    uniq = sorted({(round(x, 10), round(y, 10)) for x, y in pts})
    import hashlib
    sha = hashlib.sha256(snap_path.read_bytes()).hexdigest().upper()
    return uniq, {"snapshot": str(snap_path.relative_to(REPO)).replace("\\", "/"),
                  "snapshot_sha256": sha, "damage_threshold": d_thresh,
                  "damage_node_points": len(pts), "unique_points": len(uniq)}


def parse_donor_deck(path: Path):
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}; tris: Dict[int, List[int]] = {}
    nsets: Dict[str, List[int]] = {}; mode = None; cur = None
    for line in path.open("r", encoding="utf-8", errors="ignore"):
        s = line.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            up = s.upper()
            if up.startswith("*NODE"): mode = "n"; cur = None
            elif up.startswith("*ELEMENT") and "TYPE=U1" in up: mode = "q"; cur = None
            elif up.startswith("*ELEMENT") and "TYPE=U3" in up: mode = "t"; cur = None
            elif up.startswith("*NSET"):
                mode = "ns"; cur = s.split("NSET=")[1].split(",")[0].strip(); nsets.setdefault(cur, [])
            else: mode = None; cur = None
            continue
        if mode == "n":
            p = [x.strip() for x in s.split(",")]
            if len(p) >= 3:
                try:
                    nid = int(p[0])
                    if nid < 999999: nodes[nid] = (float(p[1]), float(p[2]))
                except ValueError: pass
        elif mode in ("q", "t"):
            p = [x.strip() for x in s.split(",") if x.strip()]
            if len(p) >= 4:
                try:
                    eid = int(p[0]); conn = [int(x) for x in p[1:]]
                    if mode == "q" and len(conn) == 4: quads[eid] = conn
                    if mode == "t" and len(conn) == 3: tris[eid] = conn
                except ValueError: pass
        elif mode == "ns" and cur:
            for x in s.split(","):
                x = x.strip()
                if x.isdigit(): nsets[cur].append(int(x))
    return nodes, quads, tris, nsets


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; l2 = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def elem_h(nodes, c):
    pts = [nodes[n] for n in c]; m = len(pts)
    area = abs(sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m))) / 2.0
    return math.sqrt(area)


CASE_SPECS = [
    {
        "case": "case1", "l0": 0.0075, "gc": 0.0027, "rp": (0.5, 1.0),
        "base": PKG / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp",
        "out": PKG / "P0_case1_broad_refined_donor_v21/PK_C1_BROAD_RFD_D0.inp",
        "job": "PK_C1_BROAD_RFD_D0",
        "notch_center": (0.5, 0.5),
    },
    {
        "case": "case2", "l0": 0.0075, "gc": 0.0027, "rp": (0.5, 1.0),
        "base": PKG / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp",
        "out": PKG / "P1_case2_broad_refined_donor_v21/PK_C2_BROAD_RFD_D0.inp",
        "job": "PK_C2_BROAD_RFD_D0",
        "load_target": 0.004800,
        "notch_center": (0.5, 0.5),
    },
]


def main():
    summaries = []
    for spec in CASE_SPECS:
        base = spec["base"]; l0 = spec["l0"]
        dmg_pts, dmg_meta = load_terminal_damage_points(spec["case"], spec["notch_center"], l0, 0.50)
        tree = cKDTree([(float(x), float(y)) for x, y in dmg_pts])
        band_radius = 6.0 * l0
        def pred(x, y, l0):
            d, _ = tree.query([float(x), float(y)], k=1)
            return float(d) <= band_radius + 1e-12
        nodes, quads, tris, nsets = parse_donor_deck(base)
        top = [n for n in nsets.get("N_TOP", []) if n in nodes]
        bot = [n for n in nsets.get("N_BOTTOM", []) if n in nodes]
        pin = [n for n in nsets.get("N_PIN", []) if n in nodes]
        if len(pin) != 1:
            raise SystemExit(f"{spec['case']}: N_PIN must be single, got {pin[:5]}")
        h_allowed = 0.5 * l0
        passes = []
        for it in range(1, 8):
            marked = set()
            for e, c in list(quads.items()) + list(tris.items()):
                pts = [nodes[n] for n in c]
                cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
                if pred(cx, cy, l0) and elem_h(nodes, c) > h_allowed + 1e-12:
                    marked.add(e)
            if not marked:
                break
            ref = cgr.refine_multilevel_red_green_from_base(
                nodes, quads, tris, bottom_nids=bot, top_nids=top, pin_nids=pin,
                marked_eids_by_level=[marked], slit_y=0.5, slit_a0=0.5,
                plate_bounds=(0.0, 1.0, 0.0, 1.0), slit_thickness=0.0)
            nodes, quads, tris = ref["nodes"], ref["quads"], ref["tris"]
            top = list(ref["top_nids"]); bot = list(ref["bottom_nids"]); pin = list(ref["pin_nids"])
            passes.append({"pass": it, "marked": len(marked), "elems": len(quads) + len(tris),
                           "nodes": len(nodes), "q4": len(quads), "t3": len(tris)})
        band_h = []
        for c in list(quads.values()) + list(tris.values()):
            pts = [nodes[n] for n in c]
            cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
            if pred(cx, cy, l0):
                band_h.append(elem_h(nodes, c))
        if not band_h or max(band_h) > h_allowed + 1e-9:
            raise SystemExit(f"{spec['case']}: band max h/l0={max(band_h)/l0 if band_h else None} > 0.5")
        # Build virgin EXP_V5_R2 deck head, append original template loading/BC/amplitude tail
        tmp_head = V1 / f"_tmp_{spec['case']}_broad_head.inp"
        sdb.write_3layer_exp_v5_deck(
            tmp_head, nodes, quads, tris, bottom_nids=bot, top_nids=top, pin_nid=pin[0],
            rp_coords=spec["rp"], l0_mm=l0, gc_kn_mm=spec["gc"], e_gpa=210.0, nu=0.30,
            k_res=1.0e-7, fix_top_u1=True, hanging_ties=[], d_by_nid=None, gp_h_by_elem=None,
            step_mode="DONOR_STATIC", u2_step1=0.0086, u2_step2=0.0086,
            job_label=spec["job"], include_nodal_phase_output=True, output_freq_step2=1)
        head = tmp_head.read_text(encoding="utf-8").replace("\r\n", "\n").replace(
            "EXP_V5 Method C " + spec["job"], "EXP_V5_R2 Method C " + spec["job"])
        tmp_head.unlink()
        cut = len(head)
        for kw in ("\n*AMPLITUDE", "\n*STEP"):
            i = head.find(kw)
            if i >= 0: cut = min(cut, i + 1)
        mesh_head = head[:cut].rstrip() + "\n"
        tmpl = base.read_text(encoding="utf-8").replace("\r\n", "\n")
        ti = tmpl.find("*AMPLITUDE")
        if ti < 0:
            raise SystemExit(f"{spec['case']}: template has no *AMPLITUDE")
        tail = tmpl[ti:]
        if spec.get("load_target") is not None:
            old_line = "N_RP, 2, 2, 0.006950"
            if old_line not in tail:
                raise SystemExit(f"{spec['case']}: expected template target line missing")
            tail = tail.replace(old_line, f"N_RP, 2, 2, {float(spec['load_target']):.6f}")
        full = mesh_head + tail
        # Validate boundaries and loading/BC template retention and UEL prop nphys
        nphys = len(quads) + len(tris)
        full = re.sub(r"(1\.0e-07), [0-9]+\.[0-9]+", rf"\1, {float(nphys):.1f}", full)
        for needle in ("RAMP_HOLD_", "N_RP, 2, 2,", "N_TOP, 1, 1, 0.0", "N_BOTTOM, 2, 2, 0.0"):
            if needle not in full:
                raise SystemExit(f"{spec['case']}: missing template content {needle}")
        spec["out"].parent.mkdir(parents=True, exist_ok=True)
        spec["out"].write_text(full, encoding="utf-8", newline="\n")
        import hashlib
        sha = hashlib.sha256(spec["out"].read_bytes()).hexdigest().upper()
        summaries.append({
            "case": spec["case"], "out": str(spec["out"].relative_to(REPO)).replace("\\", "/"),
            "sha256": sha, "nodes": len(nodes), "q4": len(quads), "t3": len(tris),
            "nphys": nphys, "band_elems": len(band_h),
            "band_h_over_l0_max": round(max(band_h) / l0, 4),
            "band_h_over_l0_frac_le_0p5": round(sum(1 for h in band_h if h <= h_allowed) / len(band_h), 4),
            "passes": passes, "band_halfwidth_l0": 6.0,
            "load_target_mm": spec.get("load_target"),
            "load_note": ("prefix donor deck truncated at u2=0.004800 after causal max_d~0.30 trigger (u2~0.0044) to avoid post-peak static-snap nonconvergence; extended local run reached peak 0.538588 kN (-1.1% vs Normal 0.544716) before aborting in post-peak softening" if spec.get("load_target") else "full template hold loading"),
            "band_definition": "damage/tip-derived broad path-ahead band: distance<=6*l0 to terminal-snapshot damage nodes (d>=0.50) + notch center; no predefined path coordinates",
            "damage_band_provenance": dmg_meta,
        })
        print(json.dumps(summaries[-1], indent=2), flush=True)
        (V1 / f"BROAD_REFINED_DONOR_AUDIT_{spec['case']}_20261221.json").write_text(
            json.dumps(summaries[-1], indent=2) + "\n", encoding="utf-8")
    # combined audit
    (V1 / "BROAD_REFINED_DONOR_AUDIT_20261221.json").write_text(
        json.dumps({"schema": "BROAD_REFINED_DONOR_AUDIT_V1", "donors": summaries}, indent=2) + "\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
