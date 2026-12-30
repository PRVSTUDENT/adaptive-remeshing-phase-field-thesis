#!/usr/bin/env python3
"""Generic framework Step-0 refinement for fresh-start V2 validation.

Builds the coarse Step-0 donor directly at runtime from the initial coarse deck:
  * R = 6*l0 disc at the geometric notch/crack tip;
  * thin r+0.5*l0 annulus around every configured hole;
  * h <= l0/2 inside those domains;
  * no hand-built donor, no predefined crack path, no broad-band pre-refinement.

Uses the same conforming red-green remesh routine as autonomous cycle receivers.
"""
from __future__ import annotations
import hashlib, json, math, tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Tuple

import sys
THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
for _p in (str(REPO_ROOT), str(THIS_DIR), str(REPO_ROOT / "results/validation/cross_benchmark_resolution_v2")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import conforming_green_refiner as cgr  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402


def parse_coarse_deck(path: Path):
    nodes: Dict[int, Tuple[float, float]] = {}
    quads: Dict[int, List[int]] = {}; tris: Dict[int, List[int]] = {}
    nsets: Dict[str, List[int]] = {}; mode = None; cur = None
    for line in Path(path).open("r", encoding="utf-8", errors="ignore"):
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


def elem_metrics(nodes, conn):
    pts = [nodes[n] for n in conn]; m = len(pts)
    area = abs(sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m))) / 2.0
    max_edge = max(math.hypot(pts[(i + 1) % m][0] - pts[i][0], pts[(i + 1) % m][1] - pts[i][1]) for i in range(m))
    cx = sum(p[0] for p in pts) / m; cy = sum(p[1] for p in pts) / m
    return math.sqrt(area), max_edge, cx, cy


def _tri_angles(pts):
    ang = []
    for i in range(3):
        a, b, c = pts[i], pts[(i + 1) % 3], pts[(i + 2) % 3]
        ux, uy = b[0] - a[0], b[1] - a[1]; vx, vy = c[0] - a[0], c[1] - a[1]
        nu, nv = math.hypot(ux, uy), math.hypot(vx, vy)
        if nu <= 1e-15 or nv <= 1e-15: ang.append(0.0); continue
        cs = max(-1.0, min(1.0, (ux * vx + uy * vy) / (nu * nv)))
        ang.append(math.degrees(math.acos(cs)))
    return ang


def _elem_min_angle(conn, nodes):
    pts = [nodes[n] for n in conn]
    if len(conn) == 3: return min(_tri_angles(pts))
    return min(min(_tri_angles([pts[0], pts[1], pts[2]])), min(_tri_angles([pts[0], pts[2], pts[3]])))


def _elem_positive(conn, nodes):
    pts = [nodes[n] for n in conn]
    if len(conn) == 3:
        a = pts[0][0] * (pts[1][1] - pts[2][1]) + pts[1][0] * (pts[2][1] - pts[0][1]) + pts[2][0] * (pts[0][1] - pts[1][1])
        return a > 0.0
    for tri in ([pts[0], pts[1], pts[2]], [pts[0], pts[2], pts[3]]):
        a = tri[0][0] * (tri[1][1] - tri[2][1]) + tri[1][0] * (tri[2][1] - tri[0][1]) + tri[2][0] * (tri[0][1] - tri[1][1])
        if a <= 0.0: return False
    return True


def repair_slivers_constrained(nodes, quads, tris, *, fixed, in_disc_region, in_annulus, h_allowed,
                               min_angle_deg=15.0, max_sweeps=30):
    nbrs = defaultdict(set); incident = defaultdict(list)
    for conn in list(quads.values()) + list(tris.values()):
        for n in conn: incident[n].append(conn)
        for i in range(len(conn)):
            a, b = conn[i], conn[(i + 1) % len(conn)]
            nbrs[a].add(b); nbrs[b].add(a)
    def bad_elem(conn): return _elem_min_angle(conn, nodes) < min_angle_deg or not _elem_positive(conn, nodes)
    def h_ok(conn):
        h_sqrt, max_edge, _, _ = elem_metrics(nodes, conn)
        if (in_disc_region(conn) or in_annulus(conn)) and (h_sqrt > h_allowed + 1e-12 or max_edge > h_allowed + 1e-12):
            return False
        return True
    initial_bad = sum(1 for c in list(quads.values()) + list(tris.values()) if bad_elem(c))
    moved_total = 0; max_move = 0.0; sweeps_used = 0
    for _ in range(max_sweeps):
        sweeps_used += 1; moved = 0
        bad_nodes = set()
        for conn in list(quads.values()) + list(tris.values()):
            if bad_elem(conn): bad_nodes.update(n for n in conn if n not in fixed)
        for n in sorted(bad_nodes):
            incs = incident[n]
            old_bad = sum(1 for c in incs if bad_elem(c)); old_min = min(_elem_min_angle(c, nodes) for c in incs)
            xs = [nodes[m][0] for m in nbrs[n]]; ys = [nodes[m][1] for m in nbrs[n]]
            if not xs: continue
            cand = (sum(xs) / len(xs), sum(ys) / len(ys)); oldxy = nodes[n]; accepted = False
            for alpha in (1.0, 0.75, 0.5, 0.25):
                trial = (oldxy[0] + alpha * (cand[0] - oldxy[0]), oldxy[1] + alpha * (cand[1] - oldxy[1]))
                step = math.hypot(trial[0] - oldxy[0], trial[1] - oldxy[1])
                if step <= 1e-12: continue
                nodes[n] = trial
                if not all(_elem_positive(c, nodes) and h_ok(c) for c in incs):
                    nodes[n] = oldxy; continue
                new_bad = sum(1 for c in incs if bad_elem(c)); new_min = min(_elem_min_angle(c, nodes) for c in incs)
                if new_bad < old_bad or (new_bad == old_bad and new_min > old_min + 1e-6):
                    max_move = max(max_move, step); moved += 1; moved_total += 1; accepted = True; break
                nodes[n] = oldxy
            if not accepted: nodes[n] = oldxy
        if moved == 0: break
    final_bad = sum(1 for c in list(quads.values()) + list(tris.values()) if bad_elem(c))
    return {"method": "constrained Laplacian smoothing (fixed plate/slit/hole/BC nodes; positive Jacobians; h limits enforced)",
            "min_angle_deg": min_angle_deg, "sweeps_used": sweeps_used, "nodes_moved": moved_total,
            "max_node_move_mm": max_move, "initial_all_bad_lt15": initial_bad, "final_all_bad_lt15": final_bad}


def _step0_spec(cfg: Dict[str, Any]):
    s0 = (cfg.get("coarse_donor") or {}).get("fresh_start_step0") or {}
    geom = cfg["geometry"]; l0 = float(cfg["l0_mm"])
    disc_enabled = bool(s0.get("disc_enabled", True))
    disc_center = s0.get("disc_center_xy_mm")
    if disc_center is None:
        disc_center = [float(geom.get("notch_root_x_mm", geom.get("slit_a0", 0.0))), float(geom["slit_y"])]
    if not disc_enabled:
        disc_center = [0.0, 0.0]
    annuli = s0.get("annulus_holes")
    if annuli is None:
        annuli = []
        if geom.get("hole_center") is not None and geom.get("hole_radius") is not None:
            annuli.append({"x": float(geom["hole_center"][0]), "y": float(geom["hole_center"][1]), "r": float(geom["hole_radius"])})
        for v in geom.get("voids") or []:
            annuli.append({"x": float(v["x"]), "y": float(v["y"]), "r": float(v["r"])})
    annuli = [{"x": float(h["x"]), "y": float(h["y"]), "r": float(h["r"])} for h in annuli]
    pb = tuple(float(x) for x in geom["plate_bounds"])
    rp = tuple(float(x) for x in (s0.get("rp_coords_mm") or geom.get("rp_coords_mm") or [0.0, pb[3]]))
    return {
        "l0": l0, "disc_center": (float(disc_center[0]), float(disc_center[1])),
        "disc_enabled": disc_enabled,
        "disc_radius_l0": float(s0.get("disc_radius_l0_mult", 6.0)) if disc_enabled else 0.0,
        "annuli": annuli, "annulus_width_l0": float(s0.get("annulus_width_l0_mult", 0.5)),
        "h_over_l0_limit": float(s0.get("h_over_l0_limit", 0.5)), "plate": pb,
        "slit_y": float(geom["slit_y"]), "slit_a0": float(geom["slit_a0"]),
        "slit_thickness": float(geom.get("slit_thickness_mm", 0.0)),
        "rp_coords": rp, "load_target_u2_mm": s0.get("load_target_u2_mm"),
        "min_angle_deg": float(s0.get("min_angle_deg", 15.0)),
        "quality_repair": bool(s0.get("quality_repair", True)),
    }


def generate_step0_mesh(cfg: Dict[str, Any], base_deck: Path):
    spec = _step0_spec(cfg)
    nodes, quads, tris, nsets = parse_coarse_deck(Path(base_deck))
    base_nphys = len(quads) + len(tris)
    top = [n for n in nsets.get("N_TOP", []) if n in nodes]
    bot = [n for n in nsets.get("N_BOTTOM", []) if n in nodes]
    pin = [n for n in nsets.get("N_PIN", []) if n in nodes]
    if len(pin) != 1: raise RuntimeError(f"Step-0: N_PIN must be single, got {pin[:5]}")
    l0 = spec["l0"]; R = spec["disc_radius_l0"] * l0; h_allowed = spec["h_over_l0_limit"] * l0
    ann_tol = 2.0e-4
    tx, ty = spec["disc_center"]
    nodes_cur, quads_cur, tris_cur = nodes, quads, tris

    def in_disc(conn):
        if not spec["disc_enabled"]:
            return False
        h, _, cx, cy = elem_metrics(nodes_cur, conn)
        if math.hypot(cx - tx, cy - ty) <= R + 1e-12: return True
        return any(math.hypot(nodes_cur[n][0] - tx, nodes_cur[n][1] - ty) <= R + 1e-12 for n in conn)

    def in_annulus(conn):
        if not spec["annuli"]: return False
        pts = [nodes_cur[n] for n in conn]
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
        for h in spec["annuli"]:
            hx, hy, rr = h["x"], h["y"], h["r"]
            for x, y in pts:
                if abs(math.hypot(x - hx, y - hy) - rr) <= ann_tol: return True
            if math.hypot(cx - hx, cy - hy) <= rr + spec["annulus_width_l0"] * l0: return True
        return False

    passes = []
    for it in range(1, 17):
        marked = set()
        for e, c in list(quads_cur.items()) + list(tris_cur.items()):
            h_sqrt, max_edge, _, _ = elem_metrics(nodes_cur, c)
            if (h_sqrt > h_allowed + 1e-12 or max_edge > h_allowed + 1e-12) and (in_disc(c) or in_annulus(c)):
                marked.add(e)
        if not marked: break
        ref = cgr.refine_multilevel_red_green_from_base(
            nodes_cur, quads_cur, tris_cur, bottom_nids=bot, top_nids=top, pin_nids=pin,
            marked_eids_by_level=[marked], slit_y=spec["slit_y"], slit_a0=spec["slit_a0"],
            plate_bounds=spec["plate"], slit_thickness=spec["slit_thickness"],
            hole_interior_tol_mm=1.5e-5)
        nodes_cur, quads_cur, tris_cur = ref["nodes"], ref["quads"], ref["tris"]
        top = list(ref["top_nids"]); bot = list(ref["bottom_nids"]); pin = list(ref["pin_nids"])
        passes.append({"pass": it, "marked": len(marked), "elems": len(quads_cur) + len(tris_cur),
                       "nodes": len(nodes_cur), "q4": len(quads_cur), "t3": len(tris_cur)})

    repair_info = None
    if spec["quality_repair"]:
        x0b, x1b, y0b, y1b = spec["plate"]
        fixed = set(int(n) for n in top) | set(int(n) for n in bot) | set(int(n) for n in pin)
        for n, (x, y) in nodes_cur.items():
            if abs(x - x0b) <= 1e-9 or abs(x - x1b) <= 1e-9 or abs(y - y0b) <= 1e-9 or abs(y - y1b) <= 1e-9:
                fixed.add(n)
            if spec["slit_a0"] > 0 and abs(y - spec["slit_y"]) <= 2e-3 and x <= spec["slit_a0"] + 2e-3:
                fixed.add(n)
            for h in spec["annuli"]:
                if abs(math.hypot(x - h["x"], y - h["y"]) - h["r"]) <= 5e-5:
                    fixed.add(n)
        repair_info = repair_slivers_constrained(
            nodes_cur, quads_cur, tris_cur, fixed=fixed, in_disc_region=in_disc, in_annulus=in_annulus,
            h_allowed=h_allowed, min_angle_deg=spec["min_angle_deg"], max_sweeps=30)

    nodes_cur = {int(k): (float(v[0]), float(v[1])) for k, v in nodes_cur.items()}
    quads_cur = {int(k): [int(x) for x in v] for k, v in quads_cur.items()}
    tris_cur = {int(k): [int(x) for x in v] for k, v in tris_cur.items()}
    disc_h, ann_h, disc_elems, ann_elems = [], [], 0, 0
    outside_union_refined = []
    for e, c in list(quads_cur.items()) + list(tris_cur.items()):
        h_sqrt, _, cx, cy = elem_metrics(nodes_cur, c)
        d_in = in_disc(c); a_in = in_annulus(c)
        if d_in: disc_elems += 1; disc_h.append(h_sqrt)
        if a_in: ann_elems += 1; ann_h.append(h_sqrt)
        if not (d_in or a_in) and h_sqrt <= h_allowed + 1e-9:
            outside_union_refined.append((e, round(cx, 5), round(cy, 5), round(h_sqrt, 6)))
    if spec["disc_enabled"]:
        if disc_elems == 0 or max(disc_h) > h_allowed + 1e-9:
            raise RuntimeError(f"Step-0 disc h limit failed: disc_elems={disc_elems}, max_h={max(disc_h) if disc_h else None}, limit={h_allowed}")
    elif disc_elems != 0:
        raise RuntimeError(f"Step-0 disc disabled but disc_elems={disc_elems}")
    if spec["annuli"] and (ann_elems == 0 or max(ann_h) > h_allowed + 1e-9):
        raise RuntimeError(f"Step-0 annulus h limit failed: ann_elems={ann_elems}, max_h={max(ann_h) if ann_h else None}, limit={h_allowed}")
    hole_checks = []
    for h in spec["annuli"]:
        min_r = min(math.hypot(xy[0] - h["x"], xy[1] - h["y"]) for xy in nodes_cur.values())
        hole_checks.append({"cx": h["x"], "cy": h["y"], "r": h["r"], "min_node_r": min_r,
                            "untouched": bool(min_r >= h["r"] - 1.5e-5)})
    if not all(h["untouched"] for h in hole_checks):
        raise RuntimeError(f"Step-0 hole violated: {hole_checks}")
    nphys = len(quads_cur) + len(tris_cur)
    if spec["disc_enabled"] and spec["annuli"]:
        policy = "R=6*l0 disc at geometric notch/crack tip + thin r+0.5*l0 annulus around every hole; h<=l0/2; no hand-built donor; no predefined crack path; no broad-band pre-refinement"
    elif spec["annuli"]:
        policy = "annuli-only: thin r+0.5*l0 annulus around every hole; h<=l0/2; no notch disc; no hand-built donor; no predefined crack path; no broad-band pre-refinement"
    elif spec["disc_enabled"]:
        policy = "R=6*l0 disc at geometric notch/crack tip only; h<=l0/2; no annuli; no hand-built donor; no predefined crack path; no broad-band pre-refinement"
    else:
        policy = "no Step-0 refinement domains enabled (identity coarse mesh)"
    audit = {
        "case_id": cfg.get("case_id"), "framework_version": cfg.get("framework_version"), "l0_mm": l0,
        "base_deck": str(base_deck), "base_deck_sha256": hashlib.sha256(Path(base_deck).read_bytes()).hexdigest().upper(),
        "base_nphys": base_nphys, "base_nodes": len(nodes),
        "nphys": nphys, "nodes": len(nodes_cur), "q4": len(quads_cur), "t3": len(tris_cur),
        "disc_enabled": bool(spec["disc_enabled"]),
        "step0_policy": policy,
        "disc_center_xy_mm": [tx, ty] if spec["disc_enabled"] else None, "disc_radius_l0_mult": spec["disc_radius_l0"], "disc_radius_mm": R if spec["disc_enabled"] else 0.0,
        "disc_elems": disc_elems, "disc_max_h_sqrt_area_mm": max(disc_h) if disc_h else None,
        "disc_max_h_sqrt_area_over_l0": (max(disc_h) / l0) if disc_h else None,
        "annulus_holes": spec["annuli"], "annulus_width_l0_mult": spec["annulus_width_l0"],
        "annulus_elems": ann_elems, "annulus_max_h_sqrt_area_mm": max(ann_h) if ann_h else None,
        "annulus_max_h_sqrt_area_over_l0": max(ann_h) / l0 if ann_h else None,
        "h_limit_mm": h_allowed, "h_limit_over_l0": spec["h_over_l0_limit"],
        "outside_union_refined_elems_count": len(outside_union_refined),
        "outside_union_refined_examples": outside_union_refined[:5],
        "hole_checks": hole_checks,
        "passes": passes, "quality_repair": repair_info,
        "remesh_routine": "conforming_green_refiner.refine_multilevel_red_green_from_base (same framework routine as cycle receiver)",
    }
    return audit, nodes_cur, quads_cur, tris_cur, top, bot, pin, spec


def write_step0_deck(cfg: Dict[str, Any], base_deck: Path, out_deck: Path, job_label: str):
    audit, nodes, quads, tris, top, bot, pin, spec = generate_step0_mesh(cfg, base_deck)
    l0 = spec["l0"]; mat = cfg["material"]; nphys = len(quads) + len(tris)
    out_deck = Path(out_deck); out_deck.parent.mkdir(parents=True, exist_ok=True)
    tmp_head = out_deck.parent / f"_step0_head_{out_deck.stem}.inp"
    sdb.write_3layer_exp_v5_deck(
        tmp_head, nodes, quads, tris, bottom_nids=sorted(bot), top_nids=sorted(top), pin_nid=pin[0],
        rp_coords=spec["rp_coords"], l0_mm=l0, gc_kn_mm=float(mat.get("gc_kn_mm", 0.0027)),
        e_gpa=float(mat.get("E_gpa", 210.0)), nu=float(mat.get("nu", 0.30)),
        k_res=float(mat.get("k_res", 1.0e-7)), fix_top_u1=True, hanging_ties=[],
        d_by_nid=None, gp_h_by_elem=None, step_mode="DONOR_STATIC",
        u2_step1=(0.0086 if l0 < 0.01 else 0.048), u2_step2=(0.0086 if l0 < 0.01 else 0.048),
        job_label=job_label, include_nodal_phase_output=True, output_freq_step2=1)
    head = tmp_head.read_text(encoding="utf-8").replace("\r\n", "\n"); tmp_head.unlink()
    cut = len(head)
    for kw in ("\n*AMPLITUDE", "\n*STEP"):
        i = head.find(kw)
        if i >= 0: cut = min(cut, i + 1)
    mesh_head = head[:cut].rstrip() + "\n"
    tmpl = Path(base_deck).read_text(encoding="utf-8").replace("\r\n", "\n")
    ti = tmpl.find("*AMPLITUDE")
    if ti < 0: raise RuntimeError(f"Step-0: base template amplitude missing in {base_deck}")
    tail = tmpl[ti:]
    if spec.get("load_target_u2_mm") is not None:
        import re
        newval = f"N_RP, 2, 2, {float(spec['load_target_u2_mm']):.6f}"
        tail, n = re.subn(r"(?m)^N_RP,\s*2,\s*2,\s*[0-9eE+.\-]+\s*$", newval, tail, count=1)
        if n != 1: raise RuntimeError("Step-0: could not replace N_RP target line in base tail")
    full = mesh_head + tail
    full = full.replace("EXP_V5 Method C " + job_label, "EXP_V5_R2 Method C " + job_label)
    old_prop = f"1.0e-07, {float(audit['base_nphys']):.1f}"; new_prop = f"1.0e-07, {float(nphys):.1f}"
    if full.count(new_prop) == 4:
        pass
    elif full.count(old_prop) == 4:
        full = full.replace(old_prop, new_prop)
    else:
        raise RuntimeError(f"Step-0: UEL prop count new={full.count(new_prop)} old={full.count(old_prop)} != 4")
    out_deck.write_bytes(full.replace("\r\n", "\n").encode("utf-8"))
    audit["out_deck"] = str(out_deck); audit["out_deck_sha256"] = hashlib.sha256(out_deck.read_bytes()).hexdigest().upper()
    audit["initial_coarse_elems"] = audit["base_nphys"]; audit["step0_refined_elems"] = audit["nphys"]
    return audit, nodes, quads, tris
