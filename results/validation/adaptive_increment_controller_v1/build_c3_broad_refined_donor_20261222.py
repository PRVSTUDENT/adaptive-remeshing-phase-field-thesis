#!/usr/bin/env python3
"""Build C3 broad damage/tip-derived refined donor (h<=l0/2 in 6*l0 band) from terminal c4 snapshot + base C3 donor."""
import json, math, re, sys, hashlib
from pathlib import Path
from scipy.spatial import cKDTree
REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
V1 = REPO / "results/validation/adaptive_increment_controller_v1"
PKG = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(V1)); sys.path.insert(0, str(REPO / "results/validation/cross_benchmark_resolution_v2"))
import conforming_green_refiner as cgr
import shared_deck_and_pkg_builder_v2 as sdb
import build_broad_refined_donors_20261221 as bb

BASE = PKG / "P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp"
SNAP = V1 / "autonomous_driver_v1_evidence/case3_real_v21rfd2/attempts/cycle04_att01_h0/mesh_damage_snapshot.json"
OUT = PKG / "P3_case3_broad_refined_donor_v21/PK_C3_BROAD_RFD_D0.inp"
AUD = V1 / "BROAD_REFINED_DONOR_AUDIT_case3_20261222.json"
L0 = 0.285

def main():
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    sn = {int(n[0]): (float(n[1]), float(n[2])) for n in snap["nodes"]}
    pts = []
    for row in snap.get("d_node") or []:
        nid, dv = int(row[0]), float(row[1])
        if dv >= 0.50 and nid in sn:
            pts.append(sn[nid])
    tip = snap.get("tip_xy_mm")
    if tip is not None:
        pts.append((float(tip[0]), float(tip[1])))
    pts.append((10.0, 70.0))
    uniq = sorted({(round(x, 10), round(y, 10)) for x, y in pts})
    tree = cKDTree([(float(x), float(y)) for x, y in uniq])
    band_radius = 6.0 * L0
    def pred(x, y):
        d, _ = tree.query([float(x), float(y)], k=1)
        return float(d) <= band_radius + 1e-12
    nodes, quads, tris, nsets = bb.parse_donor_deck(BASE)
    top = [n for n in nsets.get("N_TOP", []) if n in nodes]
    bot = [n for n in nsets.get("N_BOTTOM", []) if n in nodes]
    pin = [n for n in nsets.get("N_PIN", []) if n in nodes]
    if len(pin) != 1:
        raise SystemExit(f"N_PIN not single: {pin}")
    h_allowed = 0.5 * L0
    passes = []
    for it in range(1, 12):
        marked = set()
        for e, c in list(quads.items()) + list(tris.items()):
            ps = [nodes[n] for n in c]
            cx = sum(p[0] for p in ps) / len(ps); cy = sum(p[1] for p in ps) / len(ps)
            if pred(cx, cy) and bb.elem_h(nodes, c) > h_allowed + 1e-12:
                marked.add(e)
        if not marked:
            break
        ref = cgr.refine_multilevel_red_green_from_base(
            nodes, quads, tris, bottom_nids=bot, top_nids=top, pin_nids=pin,
            marked_eids_by_level=[marked], slit_y=70.0, slit_a0=10.0,
            plate_bounds=(0.0, 65.0, 0.0, 120.0), slit_thickness=0.4,
            hole_interior_tol_mm=1.5e-5)
        nodes, quads, tris = ref["nodes"], ref["quads"], ref["tris"]
        top = list(ref["top_nids"]); bot = list(ref["bottom_nids"]); pin = list(ref["pin_nids"])
        passes.append({"pass": it, "marked": len(marked), "elems": len(quads) + len(tris), "nodes": len(nodes)})
        print(json.dumps(passes[-1]), flush=True)
    band_h = []
    for c in list(quads.values()) + list(tris.values()):
        ps = [nodes[n] for n in c]
        cx = sum(p[0] for p in ps) / len(ps); cy = sum(p[1] for p in ps) / len(ps)
        if pred(cx, cy):
            band_h.append(bb.elem_h(nodes, c))
    if not band_h or max(band_h) > h_allowed + 1e-9:
        raise SystemExit(f"band max h/l0={max(band_h)/L0 if band_h else None} > 0.5")
    holes = [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]
    hole_checks = []
    for cx, cy, r in holes:
        min_r = min(math.hypot(xy[0] - cx, xy[1] - cy) for xy in nodes.values())
        hole_checks.append({"cx": cx, "cy": cy, "r": r, "min_node_r": min_r, "untouched": bool(min_r >= r - 1.5e-5)})
    if not all(h["untouched"] for h in hole_checks):
        raise SystemExit(f"hole violated: {hole_checks}")
    nphys = len(quads) + len(tris)
    tmp_head = V1 / "_tmp_c3_broad_head.inp"
    sdb.write_3layer_exp_v5_deck(
        tmp_head, nodes, quads, tris, bottom_nids=sorted(bot), top_nids=sorted(top), pin_nid=pin[0],
        rp_coords=(20.0, 100.0), l0_mm=L0, gc_kn_mm=0.00228, e_gpa=210.0, nu=0.30, k_res=1.0e-7,
        fix_top_u1=True, hanging_ties=[], d_by_nid=None, gp_h_by_elem=None,
        step_mode="DONOR_STATIC", u2_step1=0.048, u2_step2=0.048,
        job_label="PK_C3_BROAD_RFD_D0", include_nodal_phase_output=True, output_freq_step2=1)
    head = tmp_head.read_text(encoding="utf-8").replace("\r\n", "\n")
    tmp_head.unlink()
    cut = len(head)
    for kw in ("\n*AMPLITUDE", "\n*STEP"):
        i = head.find(kw)
        if i >= 0:
            cut = min(cut, i + 1)
    mesh_head = head[:cut].rstrip() + "\n"
    tmpl = BASE.read_text(encoding="utf-8").replace("\r\n", "\n")
    ti = tmpl.find("*AMPLITUDE")
    if ti < 0:
        raise SystemExit("template amplitude missing")
    tail = tmpl[ti:]
    mesh_head = mesh_head.replace("EXP_V5 Method C PK_C3_BROAD_RFD_D0", "EXP_V5_R2 Method C PK_C3_BROAD_RFD_D0")
    full = mesh_head + tail
    for needle in ("RAMP_HOLD_C3_V1_COSINE", "N_RP, 2, 2, 0.048000", "N_BOTTOM, 1, 1, 0.0",
                   "N_TOP, 1, 1, 0.0", "N_PIN, 1, 1, 0.0", "N_RP, 1, 1, 0.0"):
        if needle not in full:
            raise SystemExit(f"missing expected template content: {needle}")
    full = re.sub(r"(1\.0e-07), 4671\.0", rf"\1, {float(nphys):.1f}", full)
    if full.count(f"1.0e-07, {float(nphys):.1f}") != 4:
        raise SystemExit(f"UEL property rewrite count mismatch: {full.count(f'1.0e-07, {float(nphys):.1f}')}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(full, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(OUT.read_bytes()).hexdigest().upper()
    snap_sha = hashlib.sha256(SNAP.read_bytes()).hexdigest().upper()
    audit = {
        "case": "case3", "out": str(OUT.relative_to(REPO)).replace("\\", "/"), "sha256": sha,
        "nodes": len(nodes), "q4": len(quads), "t3": len(tris), "nphys": nphys,
        "band_elems": len(band_h), "band_h_over_l0_max": round(max(band_h) / L0, 4),
        "band_halfwidth_l0": 6.0, "passes": passes, "hole_checks": hole_checks,
        "damage_band_provenance": {
            "snapshot": str(SNAP.relative_to(REPO)).replace("\\", "/"), "snapshot_sha256": snap_sha,
            "damage_node_threshold": 0.50, "damage_points": len(pts), "unique_points": len(uniq),
            "tip_xy_mm": tip, "notch_root_xy_mm": [10.0, 70.0],
            "band_definition": "damage/tip-derived broad band: distance<=6*l0 to terminal-snapshot d>=0.50 nodes + tip + notch root; no predefined path coordinates"},
        "load_target_mm": 0.048, "base_deck": str(BASE.relative_to(REPO)).replace("\\", "/"),
    }
    AUD.write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(audit, indent=2), flush=True)

if __name__ == "__main__":
    main()
