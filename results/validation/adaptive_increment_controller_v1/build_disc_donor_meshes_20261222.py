#!/usr/bin/env python3
"""Framework step-0 disc donor meshes: coarse global mesh + one R=4*l0 disc at notch tip (h<=l0/2), hole annuli only for C2/C4.

Uses the same conforming red-green remesh routine as autonomous cycles
(conforming_green_refiner.refine_multilevel_red_green_from_base). No hand-built meshes.
"""
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
V1 = REPO / "results/validation/adaptive_increment_controller_v1"
PKG = REPO / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
OUTDIR = V1 / "disc_donor_approval_20261222"
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(V1))
sys.path.insert(0, str(REPO / "results/validation/cross_benchmark_resolution_v2"))
import conforming_green_refiner as cgr
import shared_deck_and_pkg_builder_v2 as sdb
import build_broad_refined_donors_20261221 as bb

C4_HOLES = [
    (0.15, 0.40, 0.10),
    (0.50, 0.55, 0.10),
    (0.85, 0.50, 0.10),
    (0.30, 0.60, 0.05),
    (0.70, 0.60, 0.05),
    (0.40, 0.35, 0.05),
    (0.65, 0.35, 0.05),
]
C3_HOLES = [(36.5, 51.0, 10.0), (20.0, 20.0, 5.0), (20.0, 100.0, 5.0)]

SPECS = [
    {
        "case": "case1", "l0": 0.0075, "gc": 0.0027,
        "base": PKG / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp",
        "out_dir": PKG / "P0_case1_disc4l0_donor_v21",
        "deck": "PK_C1_DISC4L0_D0.inp", "job": "PK_C1_DISC4L0_D0",
        "notch_xy": (0.5, 0.5), "plate": (0.0, 1.0, 0.0, 1.0),
        "slit_y": 0.5, "slit_a0": 0.5, "slit_thickness": 0.0,
        "holes": [], "annulus_holes": [], "rp": (0.5, 1.0),
        "load_target": None,
        "disc_basis": "geometric notch tip (0.5, 0.5); zero-gap slit root",
    },
    {
        "case": "case2", "l0": 0.0075, "gc": 0.0027,
        "base": PKG / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp",
        "out_dir": PKG / "P1_case2_disc4l0_donor_v21",
        "deck": "PK_C2_DISC4L0_D0.inp", "job": "PK_C2_DISC4L0_D0",
        "notch_xy": (0.5, 0.5), "plate": (0.0, 1.0, 0.0, 1.0),
        "slit_y": 0.5, "slit_a0": 0.5, "slit_thickness": 0.0,
        "holes": [(0.65, 0.65, 0.10)], "annulus_holes": [(0.65, 0.65, 0.10)], "rp": (0.5, 1.0),
        "load_target": 0.004800, "quality_repair": True,
        "disc_basis": "geometric notch tip (0.5, 0.5); zero-gap slit root; + thin hole annulus",
    },
    {
        "case": "case3", "l0": 0.285, "gc": 0.00228,
        "base": PKG / "P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp",
        "out_dir": PKG / "P3_case3_disc4l0_donor_v21",
        "deck": "PK_C3_DISC4L0_D0.inp", "job": "PK_C3_DISC4L0_D0",
        "notch_xy": (10.0, 70.0), "plate": (0.0, 65.0, 0.0, 120.0),
        "slit_y": 70.0, "slit_a0": 10.0, "slit_thickness": 0.4,
        "holes": C3_HOLES, "annulus_holes": [], "rp": (20.0, 100.0),
        "load_target": None,
        "disc_basis": "geometric open-notch tip (10, 70); slit thickness 0.4 mm",
    },
    {
        "case": "case4", "l0": 0.008, "gc": 0.0027,
        "base": PKG / "P2_case4_exp5_r2_seven_hole_v7c_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp",
        "out_dir": PKG / "P2_case4_disc4l0_donor_v21",
        "deck": "PK_C4_DISC4L0_D0.inp", "job": "PK_C4_DISC4L0_D0",
        # Seven-hole base mesh has no geometric notch/slit: generalized step-0 is annuli-only.
        # First tip-disc is created later by the damage trigger at initiation.
        "notch_xy": None, "plate": (0.0, 1.0, 0.0, 1.0),
        "slit_y": -1.0, "slit_a0": -1.0, "slit_thickness": 0.0,
        "holes": C4_HOLES, "annulus_holes": C4_HOLES, "rp": (0.5, 1.0),
        "load_target": None,
        "disc_basis": "NO GEOMETRIC NOTCH/SLIT in seven-hole base donor mesh -> generalized step-0 annuli-only; no disc and no hotspot/prior-solution centre; thin annuli at all 7 holes (r+0.5*l0); first tip-disc created by damage trigger at initiation",
        "provisional": False, "annuli_only": True, "image_name": "case4_annuli_only_mesh.png",
    },
]


def elem_metrics(nodes, conn):
    pts = [nodes[n] for n in conn]
    m = len(pts)
    area = abs(sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m))) / 2.0
    h_sqrt = math.sqrt(area)
    max_edge = max(math.hypot(pts[(i + 1) % m][0] - pts[i][0], pts[(i + 1) % m][1] - pts[i][1]) for i in range(m))
    cx = sum(p[0] for p in pts) / m
    cy = sum(p[1] for p in pts) / m
    return h_sqrt, max_edge, cx, cy


def _tri_angles(pts):
    ang = []
    for i in range(3):
        a = pts[i]
        b = pts[(i + 1) % 3]
        c = pts[(i + 2) % 3]
        ux, uy = b[0] - a[0], b[1] - a[1]
        vx, vy = c[0] - a[0], c[1] - a[1]
        nu = math.hypot(ux, uy)
        nv = math.hypot(vx, vy)
        if nu <= 1e-15 or nv <= 1e-15:
            ang.append(0.0)
            continue
        cs = max(-1.0, min(1.0, (ux * vx + uy * vy) / (nu * nv)))
        ang.append(math.degrees(math.acos(cs)))
    return ang


def _elem_min_angle(conn, nodes):
    pts = [nodes[n] for n in conn]
    if len(conn) == 3:
        return min(_tri_angles(pts))
    return min(min(_tri_angles([pts[0], pts[1], pts[2]])), min(_tri_angles([pts[0], pts[2], pts[3]])))


def _elem_positive(conn, nodes):
    pts = [nodes[n] for n in conn]
    if len(conn) == 3:
        a = pts[0][0] * (pts[1][1] - pts[2][1]) + pts[1][0] * (pts[2][1] - pts[0][1]) + pts[2][0] * (pts[0][1] - pts[1][1])
        return a > 0.0
    # Q4: positive on both split triangles from node 0
    for tri in ([pts[0], pts[1], pts[2]], [pts[0], pts[2], pts[3]]):
        a = tri[0][0] * (tri[1][1] - tri[2][1]) + tri[1][0] * (tri[2][1] - tri[0][1]) + tri[2][0] * (tri[0][1] - tri[1][1])
        if a <= 0.0:
            return False
    return True


def repair_slivers_constrained(nodes, quads, tris, *, fixed, circles, slit_y, slit_a0, plate_bounds,
                               in_disc_region, in_annulus, h_allowed, min_angle_deg=15.0, max_sweeps=30):
    """Constrained Laplacian smoothing for sliver triangles; preserves boundaries/holes/slit and h limits."""
    from collections import defaultdict
    nbrs = defaultdict(set)
    incident = defaultdict(list)
    for conn in list(quads.values()) + list(tris.values()):
        for n in conn:
            incident[n].append(conn)
        for i in range(len(conn)):
            a, b = conn[i], conn[(i + 1) % len(conn)]
            nbrs[a].add(b)
            nbrs[b].add(a)

    def bad_elem(conn):
        return _elem_min_angle(conn, nodes) < min_angle_deg or not _elem_positive(conn, nodes)

    def h_ok(conn):
        h_sqrt, max_edge, _, _ = elem_metrics(nodes, conn)
        if (in_disc_region(conn) or in_annulus(conn)) and (h_sqrt > h_allowed + 1e-12 or max_edge > h_allowed + 1e-12):
            return False
        return True

    initial_tris_bad = sum(1 for c in tris.values() if _elem_min_angle(c, nodes) < min_angle_deg)
    initial_all_bad = sum(1 for c in list(quads.values()) + list(tris.values()) if bad_elem(c))
    max_move = 0.0
    moved_total = 0
    sweeps_used = 0
    for _ in range(max_sweeps):
        sweeps_used += 1
        moved = 0
        # collect nodes touching a distorted element
        bad_nodes = set()
        for conn in list(quads.values()) + list(tris.values()):
            if bad_elem(conn):
                bad_nodes.update(n for n in conn if n not in fixed)
        for n in sorted(bad_nodes):
            incs = incident[n]
            old_bad = sum(1 for c in incs if bad_elem(c))
            old_min = min(_elem_min_angle(c, nodes) for c in incs)
            xs = [nodes[m][0] for m in nbrs[n]]
            ys = [nodes[m][1] for m in nbrs[n]]
            if not xs:
                continue
            cand = (sum(xs) / len(xs), sum(ys) / len(ys))
            oldxy = nodes[n]
            accepted = False
            for alpha in (1.0, 0.75, 0.5, 0.25):
                trial = (oldxy[0] + alpha * (cand[0] - oldxy[0]), oldxy[1] + alpha * (cand[1] - oldxy[1]))
                step = math.hypot(trial[0] - oldxy[0], trial[1] - oldxy[1])
                if step <= 1e-12:
                    continue
                nodes[n] = trial
                if not all(_elem_positive(c, nodes) and h_ok(c) for c in incs):
                    nodes[n] = oldxy
                    continue
                new_bad = sum(1 for c in incs if bad_elem(c))
                new_min = min(_elem_min_angle(c, nodes) for c in incs)
                if new_bad < old_bad or (new_bad == old_bad and new_min > old_min + 1e-6):
                    max_move = max(max_move, step)
                    moved += 1
                    moved_total += 1
                    accepted = True
                    break
                nodes[n] = oldxy
            if not accepted:
                nodes[n] = oldxy
        if moved == 0:
            break
    final_tris_bad = sum(1 for c in tris.values() if _elem_min_angle(c, nodes) < min_angle_deg)
    final_all_bad = sum(1 for c in list(quads.values()) + list(tris.values()) if bad_elem(c))
    return {
        "method": "constrained Laplacian smoothing (fixed plate/slit/hole/boundary nodes; positive Jacobians; h limits enforced)",
        "min_angle_deg": min_angle_deg, "sweeps_used": sweeps_used,
        "nodes_moved": moved_total, "max_node_move_mm": max_move,
        "initial_tris_bad_lt15": initial_tris_bad, "final_tris_bad_lt15": final_tris_bad,
        "initial_all_bad_lt15": initial_all_bad, "final_all_bad_lt15": final_all_bad,
    }


def refine_step0(spec):
    nodes, quads, tris, nsets = bb.parse_donor_deck(spec["base"])
    base_nphys = len(quads) + len(tris)
    top = [n for n in nsets.get("N_TOP", []) if n in nodes]
    bot = [n for n in nsets.get("N_BOTTOM", []) if n in nodes]
    pin = [n for n in nsets.get("N_PIN", []) if n in nodes]
    if len(pin) != 1:
        raise SystemExit(f"{spec['case']}: N_PIN must be single, got {pin[:5]}")
    l0 = float(spec["l0"])
    R = float(spec.get("disc_radius_l0", 4.0)) * l0
    h_allowed = 0.5 * l0
    notch_xy = spec.get("notch_xy")
    notch_present = notch_xy is not None
    if notch_present:
        tx, ty = float(notch_xy[0]), float(notch_xy[1])
    annulus_tol = 2.0e-4

    def in_disc_region(conn):
        # generalized step-0: disc only if a geometric notch tip exists
        if not notch_present:
            return False
        h, _, cx, cy = elem_metrics(nodes_cur, conn)
        if math.hypot(cx - tx, cy - ty) <= R + 1e-12:
            return True
        return any(math.hypot(nodes_cur[n][0] - tx, nodes_cur[n][1] - ty) <= R + 1e-12 for n in conn)

    def in_annulus(conn):
        if not spec["annulus_holes"]:
            return False
        pts = [nodes_cur[n] for n in conn]
        for hx, hy, rr in spec["annulus_holes"]:
            # thin annulus: element vertices touching hole boundary or centroid within r+0.5*l0
            for x, y in pts:
                if abs(math.hypot(x - hx, y - hy) - rr) <= annulus_tol:
                    return True
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            if math.hypot(cx - hx, cy - hy) <= rr + 0.5 * l0:
                return True
        return False

    passes = []
    nodes_cur, quads_cur, tris_cur = nodes, quads, tris
    for it in range(1, 14):
        marked = set()
        for e, c in list(quads_cur.items()) + list(tris_cur.items()):
            h_sqrt, max_edge, _, _ = elem_metrics(nodes_cur, c)
            if (h_sqrt > h_allowed + 1e-12 or max_edge > h_allowed + 1e-12) and (in_disc_region(c) or in_annulus(c)):
                marked.add(e)
        if not marked:
            break
        ref = cgr.refine_multilevel_red_green_from_base(
            nodes_cur, quads_cur, tris_cur, bottom_nids=bot, top_nids=top, pin_nids=pin,
            marked_eids_by_level=[marked], slit_y=spec["slit_y"], slit_a0=spec["slit_a0"],
            plate_bounds=spec["plate"], slit_thickness=spec["slit_thickness"],
            hole_interior_tol_mm=1.5e-5)
        nodes_cur, quads_cur, tris_cur = ref["nodes"], ref["quads"], ref["tris"]
        top = list(ref["top_nids"]); bot = list(ref["bottom_nids"]); pin = list(ref["pin_nids"])
        passes.append({
            "pass": it, "marked": len(marked),
            "elems": len(quads_cur) + len(tris_cur), "nodes": len(nodes_cur),
            "q4": len(quads_cur), "t3": len(tris_cur),
        })
        print(spec["case"], json.dumps(passes[-1]), flush=True)
    nodes_cur = {int(k): (float(v[0]), float(v[1])) for k, v in nodes_cur.items()}
    quads_cur = {int(k): list(v) for k, v in quads_cur.items()}
    tris_cur = {int(k): list(v) for k, v in tris_cur.items()}

    repair_info = None
    if spec.get("quality_repair"):
        # preserve boundaries, slit flanks, holes and BC nodes
        x0b, x1b, y0b, y1b = spec["plate"]
        fixed = set(int(n) for n in top) | set(int(n) for n in bot) | set(int(n) for n in pin)
        for n, (x, y) in nodes_cur.items():
            if abs(x - x0b) <= 1e-9 or abs(x - x1b) <= 1e-9 or abs(y - y0b) <= 1e-9 or abs(y - y1b) <= 1e-9:
                fixed.add(n)
            if spec["slit_a0"] > 0 and abs(y - spec["slit_y"]) <= 2e-3 and x <= spec["slit_a0"] + 2e-3:
                fixed.add(n)
            for hx, hy, rr in spec["holes"]:
                if abs(math.hypot(x - hx, y - hy) - rr) <= 5e-5:
                    fixed.add(n)
        circles = [{"cx": hx, "cy": hy, "r": rr} for hx, hy, rr in spec["holes"]]
        repair_info = repair_slivers_constrained(
            nodes_cur, quads_cur, tris_cur, fixed=fixed, circles=circles,
            slit_y=spec["slit_y"], slit_a0=spec["slit_a0"], plate_bounds=spec["plate"],
            in_disc_region=in_disc_region, in_annulus=in_annulus, h_allowed=h_allowed,
            min_angle_deg=15.0, max_sweeps=30)
        print(spec["case"], "quality_repair", json.dumps(repair_info), flush=True)

    disc_h = []
    disc_h_edge = []
    disc_centroids = []
    disc_elems = 0
    ann_h = []
    ann_elems = 0
    for e, c in list(quads_cur.items()) + list(tris_cur.items()):
        h_sqrt, max_edge, cx, cy = elem_metrics(nodes_cur, c)
        if in_disc_region(c):
            disc_elems += 1
            disc_h.append(h_sqrt)
            disc_h_edge.append(max_edge)
            disc_centroids.append((cx, cy))
        if in_annulus(c):
            ann_elems += 1
            ann_h.append(h_sqrt)
    if notch_present and (not disc_h or max(disc_h) > h_allowed + 1e-9 or max(disc_h_edge) > h_allowed + 1e-9):
        raise SystemExit(f"{spec['case']}: disc max h_sqrt/l0={max(disc_h)/l0 if disc_h else None} max_edge/l0={max(disc_h_edge)/l0 if disc_h_edge else None} > 0.5")
    if not notch_present and disc_h:
        raise SystemExit(f"{spec['case']}: annuli-only case must not refine any disc region")
    if spec.get("annulus_holes") and (not ann_h or max(ann_h) > h_allowed + 1e-9):
        raise SystemExit(f"{spec['case']}: annulus max h/l0={max(ann_h)/l0 if ann_h else None} > 0.5")
    hole_checks = []
    for hx, hy, rr in spec["holes"]:
        min_r = min(math.hypot(xy[0] - hx, xy[1] - hy) for xy in nodes_cur.values())
        hole_checks.append({"cx": hx, "cy": hy, "r": rr, "min_node_r": min_r,
                            "untouched": bool(min_r >= rr - 1.5e-5)})
    if not all(h["untouched"] for h in hole_checks):
        raise SystemExit(f"{spec['case']}: hole violated: {hole_checks}")

    nphys = len(quads_cur) + len(tris_cur)
    tmp_head = V1 / f"_tmp_{spec['case']}_disc{str(spec.get('disc_radius_l0', 4.0)).replace('.', 'p')}l0_head.inp"
    sdb.write_3layer_exp_v5_deck(
        tmp_head, nodes_cur, quads_cur, tris_cur, bottom_nids=sorted(bot), top_nids=sorted(top), pin_nid=pin[0],
        rp_coords=spec["rp"], l0_mm=l0, gc_kn_mm=spec["gc"], e_gpa=210.0, nu=0.30, k_res=1.0e-7,
        fix_top_u1=True, hanging_ties=[], d_by_nid=None, gp_h_by_elem=None,
        step_mode="DONOR_STATIC", u2_step1=0.0086 if l0 < 0.01 else 0.048,
        u2_step2=0.0086 if l0 < 0.01 else 0.048,
        job_label=spec["job"], include_nodal_phase_output=True, output_freq_step2=1)
    head = tmp_head.read_text(encoding="utf-8").replace("\r\n", "\n")
    tmp_head.unlink()
    cut = len(head)
    for kw in ("\n*AMPLITUDE", "\n*STEP"):
        i = head.find(kw)
        if i >= 0:
            cut = min(cut, i + 1)
    mesh_head = head[:cut].rstrip() + "\n"
    tmpl = spec["base"].read_text(encoding="utf-8").replace("\r\n", "\n")
    ti = tmpl.find("*AMPLITUDE")
    if ti < 0:
        raise SystemExit(f"{spec['case']}: template amplitude missing")
    tail = tmpl[ti:]
    if spec["load_target"] is not None:
        old_line = "N_RP, 2, 2, 0.006950"
        if old_line not in tail:
            raise SystemExit(f"{spec['case']}: template target line missing")
        tail = tail.replace(old_line, f"N_RP, 2, 2, {float(spec['load_target']):.6f}")
    full = mesh_head + tail
    full = full.replace("EXP_V5 Method C " + spec["job"], "EXP_V5_R2 Method C " + spec["job"])
    old_prop = f"1.0e-07, {float(base_nphys):.1f}"
    new_prop = f"1.0e-07, {float(nphys):.1f}"
    if full.count(new_prop) == 4:
        pass
    elif full.count(old_prop) == 4:
        full = full.replace(old_prop, new_prop)
    else:
        raise SystemExit(f"{spec['case']}: UEL prop new count {full.count(new_prop)} / old count {full.count(old_prop)} != 4")
    for needle in ("RAMP_HOLD", "N_RP, 2, 2,", "N_TOP, 1, 1, 0.0", "N_PIN, 1, 1, 0.0"):
        if needle not in full:
            raise SystemExit(f"{spec['case']}: missing template content {needle}")
    spec["out_dir"].mkdir(parents=True, exist_ok=True)
    out = spec["out_dir"] / spec["deck"]
    out.write_text(full, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(out.read_bytes()).hexdigest().upper()
    base_sha = hashlib.sha256(spec["base"].read_bytes()).hexdigest().upper()
    audit = {
        "case": spec["case"], "provisional": bool(spec.get("provisional", False)),
        "annuli_only": bool(spec.get("annuli_only", False)),
        "notch_tip_present": bool(notch_present),
        "disc_basis": spec["disc_basis"], "disc_center_xy_mm": list(notch_xy) if notch_present else None,
        "disc_radius_l0": float(spec.get("disc_radius_l0", 4.0)) if notch_present else None, "l0_mm": l0,
        "h_allowed_over_l0": 0.5, "annulus_width_over_l0": 0.5,
        "base_deck": str(spec["base"].relative_to(REPO)).replace("\\", "/"),
        "base_sha256": base_sha, "base_nphys": base_nphys,
        "out_deck": str(out.relative_to(REPO)).replace("\\", "/"), "out_sha256": sha,
        "nodes": len(nodes_cur), "q4": len(quads_cur), "t3": len(tris_cur), "nphys": nphys,
        "disc_elems": disc_elems,
        "disc_h_sqrt_area_over_l0_max": round(max(disc_h) / l0, 6) if disc_h else None,
        "disc_h_sqrt_area_over_l0_median": round(sorted(disc_h)[len(disc_h)//2] / l0, 6) if disc_h else None,
        "disc_h_max_edge_over_l0_max": round(max(disc_h_edge) / l0, 6) if disc_h_edge else None,
        "disc_frac_h_le_0p5": round(sum(1 for h in disc_h if h <= h_allowed) / len(disc_h), 6) if disc_h else None,
        "disc_frac_h_edge_le_0p5": round(sum(1 for h in disc_h_edge if h <= h_allowed) / len(disc_h_edge), 6) if disc_h_edge else None,
        "annulus_elems": ann_elems,
        "annulus_h_over_l0_max": round(max(ann_h) / l0, 6) if ann_h else None,
        "hole_checks": hole_checks, "passes": passes,
        "quality_repair": repair_info,
        "remesh_routine": "conforming_green_refiner.refine_multilevel_red_green_from_base (same routine as autonomous cycle receivers)",
        "properties": {"e_gpa": 210.0, "nu": 0.30, "gc_kn_mm": spec["gc"], "k_res": 1.0e-7,
                       "load_target_mm": spec["load_target"] if spec["load_target"] is not None else "base_template"},
        "status": "FRAMEWORK_REFINED_DONOR_MESH_BUILT_AWAITING_OWNER_VISUAL_APPROVAL_NO_SUBMISSION",
    }
    print(spec["case"], "audit", json.dumps({k: audit[k] for k in (
        "nphys", "nodes", "disc_elems", "disc_h_sqrt_area_over_l0_max", "disc_h_max_edge_over_l0_max",
        "disc_frac_h_le_0p5", "annulus_elems", "annulus_h_over_l0_max")}), flush=True)
    return audit, nodes_cur, quads_cur, tris_cur


def plot_case(spec, audit, nodes, quads, tris, out_png):
    l0 = float(spec["l0"])
    notch_present = spec.get("notch_xy") is not None
    R = (float(spec.get("disc_radius_l0", 4.0)) * l0) if notch_present else None
    tx, ty = (spec["notch_xy"] if notch_present else (None, None))
    all_conns = list(quads.values()) + list(tris.values())
    polys = [[nodes[n] for n in c] for c in all_conns]
    vals = []
    for c in all_conns:
        h_sqrt, _, _, _ = elem_metrics(nodes, c)
        vals.append(h_sqrt / l0)
    x0, x1, y0, y1 = spec["plate"]
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.2), dpi=170,
                             gridspec_kw={"width_ratios": [1.05, 1.0]})
    for ax in axes:
        ax.set_aspect("equal")
        ax.set_facecolor("white")
    vmax = max(2.0, min(max(vals), 5.0))
    pc = PolyCollection(polys, array=vals, cmap="viridis", edgecolors="0.15", linewidths=0.10,
                        clim=(0.15, vmax))
    axes[0].add_collection(pc)
    for hx, hy, rr in spec["holes"]:
        axes[0].add_patch(Circle((hx, hy), rr, facecolor="white", edgecolor="black", linewidth=0.8, zorder=5))
    if notch_present:
        axes[0].add_patch(Circle((tx, ty), R, fill=False, edgecolor="red", linewidth=1.4, linestyle="--", zorder=8))
        axes[0].plot([tx], [ty], marker="*", color="red", ms=9, zorder=9)
    axes[0].set_xlim(x0 - 0.02 * (x1 - x0), x1 + 0.02 * (x1 - x0))
    axes[0].set_ylim(y0 - 0.02 * (y1 - y0), y1 + 0.02 * (y1 - y0))
    axes[0].set_title(f"{spec['case'].upper()} full plate  (nphys={audit['nphys']})", fontsize=11)
    axes[0].set_xlabel("x [mm]"); axes[0].set_ylabel("y [mm]")
    ax = axes[1]
    pc2 = PolyCollection(polys, array=vals, cmap="viridis", edgecolors="0.15", linewidths=0.20,
                         clim=(0.10, max(0.75, min(vmax, 1.0))))
    ax.add_collection(pc2)
    for hx, hy, rr in spec["holes"]:
        ax.add_patch(Circle((hx, hy), rr, facecolor="white", edgecolor="black", linewidth=0.9, zorder=5))
    if notch_present:
        zm = R + 3.0 * l0
        ax.add_patch(Circle((tx, ty), R, fill=False, edgecolor="red", linewidth=1.7, linestyle="--", zorder=8))
        ax.plot([tx], [ty], marker="*", color="red", ms=11, zorder=9)
        ax.set_xlim(tx - zm, tx + zm); ax.set_ylim(ty - zm, ty + zm)
        ax.set_title(f"{spec['case'].upper()} disc zoom R=4*l0  max h/l0(area)={audit['disc_h_sqrt_area_over_l0_max']:.3f}", fontsize=11)
        title_note = (f" + thin {len(spec['annulus_holes'])} hole annulus/annuli" if spec.get("annulus_holes") else " (disc only; no path band)")
        footer = (f"l0={l0} mm; R=4*l0={R:.4g} mm; disc centre={spec['notch_xy']}; black=coarse far field; "
                  f"h<=l0/2 inside disc={audit['disc_frac_h_le_0p5']*100:.1f}% (max sqrt-area h/l0={audit['disc_h_sqrt_area_over_l0_max']:.3f}, "
                  f"max-edge h/l0={audit['disc_h_max_edge_over_l0_max']:.3f}){title_note}")
    else:
        ax.set_xlim(0.05, 0.95); ax.set_ylim(0.05, 0.95)
        ax.set_title(f"{spec['case'].upper()} ANNULI-ONLY zoom (no notch, no disc)  max annulus h/l0(area)={audit['annulus_h_over_l0_max']:.3f}", fontsize=11)
        footer = (f"l0={l0} mm; NO geometric notch/slit -> generalized step-0 annuli-only; no disc and no hotspot/prior-solution centre; "
                  f"thin annuli at {len(spec['annulus_holes'])} holes (r+0.5*l0), max h/l0={audit['annulus_h_over_l0_max']:.3f}; "
                  f"first tip-disc created by damage trigger at initiation")
    ax.set_xlabel("x [mm]")
    fig.text(0.02, 0.015, footer, fontsize=8.5)
    fig.colorbar(pc2, ax=axes, fraction=0.025, pad=0.02, label="sqrt(area) h / l0")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, bbox_inches="tight")
    plt.close(fig)


def main():
    OUTDIR.mkdir(parents=True, exist_ok=True)
    selected = {a.lower() for a in sys.argv[1:]}
    audit_path = OUTDIR / "disc_donor_step0_audit.json"
    old_audit = {}
    if audit_path.exists():
        for d in json.loads(audit_path.read_text(encoding="utf-8")).get("donors", []):
            old_audit[d["case"]] = d
    audits = []
    for spec in SPECS:
        if selected and spec["case"] not in selected and spec["case"] in old_audit:
            audits.append(old_audit[spec["case"]])
            continue
        audit, nodes, quads, tris = refine_step0(spec)
        image_name = spec.get("image_name") or f"{spec['case']}_disc4l0_mesh.png"
        png = OUTDIR / image_name
        plot_case(spec, audit, nodes, quads, tris, png)
        audit["image"] = str(png.relative_to(REPO)).replace("\\", "/")
        audit["image_sha256"] = hashlib.sha256(png.read_bytes()).hexdigest().upper()
        audits.append(audit)
    from PIL import Image
    ims = [Image.open(REPO / a["image"]).convert("RGB") for a in audits]
    w = max(im.width for im in ims); h = max(im.height for im in ims)
    comp = Image.new("RGB", (2 * w, 2 * h), "white")
    for i, im in enumerate(ims):
        comp.paste(im, ((i % 2) * w, (i // 2) * h))
    comp_path = OUTDIR / "cases1_4_disc4l0_composite.png"
    comp.save(comp_path)
    summary = {
        "schema": "DISC_DONOR_STEP0_APPROVAL_V2_GENERALIZED",
        "status": "CASES1-3_OWNER_APPROVED; CASE4_OPTION1_ANNULI_ONLY_OWNER_DIRECTED",
        "framework_remesh_routine": "conforming_green_refiner.refine_multilevel_red_green_from_base",
        "step0_policy": "coarse global base mesh + disc R=4*l0 only at each geometric notch tip if present; thin annulus r+0.5*l0 at every hole; no geometric notch -> annuli-only; no hotspot/prior-solution centre; first tip-disc created later by damage trigger at initiation",
        "disc_radius_l0": 4.0, "disc_h_over_l0_limit": 0.5,
        "composite_image": str(comp_path.relative_to(REPO)).replace("\\", "/"),
        "composite_image_sha256": hashlib.sha256(comp_path.read_bytes()).hexdigest().upper(),
        "donors": audits,
    }
    audit_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"composite": summary["composite_image"], "donors": [
        {"case": a["case"], "nphys": a["nphys"], "disc_elems": a["disc_elems"],
         "disc_h_sqrt_max": a["disc_h_sqrt_area_over_l0_max"], "disc_h_edge_max": a["disc_h_max_edge_over_l0_max"],
         "annulus_elems": a["annulus_elems"], "annulus_h_max": a["annulus_h_over_l0_max"],
         "annuli_only": a.get("annuli_only")} for a in audits]}, indent=2))


if __name__ == "__main__":
    main()
