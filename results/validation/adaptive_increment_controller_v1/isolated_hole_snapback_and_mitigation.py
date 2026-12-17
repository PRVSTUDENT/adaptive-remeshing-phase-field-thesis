#!/usr/bin/env python3
"""Offline parallel study (HND-016):
1. Generalized circular-hole boundary arc snap-back prototype (Case 2 & Case 4 Seven-Hole).
2. Supercritical transfer-reequilibration mitigation sweep on Case 2:
   (a) refinement footprint/ratio at 1429595 (u2=0.006950 mm, max_d=0.5855);
   (b) earlier remesh load (u2 = 0.0055..0.00695 mm) via offline RealStaggeredCase1Backend.
Zero live controller/refiner edits; zero new PBS submissions.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import donor_space_refiner_v2 as refiner  # noqa: E402
import isolated_case2_1429595_fix13_transfer as r1429  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _fit_circle_kasa(pts: List[Tuple[float, float]]) -> Tuple[float, float, float, float]:
    """Least-squares circle fit (cx, cy, r, max_radial_err)."""
    arr = np.asarray(pts, dtype=float)
    x = arr[:, 0]
    y = arr[:, 1]
    A = np.column_stack([2.0 * x, 2.0 * y, np.ones_like(x)])
    b = x * x + y * y
    c, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = float(c[0]), float(c[1])
    r = float(math.sqrt(max(0.0, c[2] + cx * cx + cy * cy)))
    err = float(np.max(np.abs(np.hypot(x - cx, y - cy) - r)))
    return cx, cy, r, err


def detect_circular_hole_boundaries(
    nodes: Dict[int, Tuple[float, float]],
    quads: Dict[int, List[int]],
    tris: Dict[int, List[int]],
    *,
    plate_bounds: Tuple[float, float, float, float] = (0.0, 1.0, 0.0, 1.0),
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    circle_rms_tol: float = 2.0e-4,
) -> List[Dict[str, Any]]:
    """Detect closed interior circular hole boundary loops from boundary degree-1 edges."""
    edge_count: Dict[Tuple[int, int], int] = defaultdict(int)
    for conn in list(quads.values()) + list(tris.values()):
        n = len(conn)
        for i in range(n):
            a, b = int(conn[i]), int(conn[(i + 1) % n])
            ek = (a, b) if a < b else (b, a)
            edge_count[ek] += 1

    adj: Dict[int, List[int]] = defaultdict(list)
    for (a, b), cnt in edge_count.items():
        if cnt != 1:
            continue
        xa, ya = nodes[a]
        xb, yb = nodes[b]
        # Exclude outer plate boundary edges and slit edges
        xmin, xmax, ymin, ymax = plate_bounds
        if (
            (abs(xa - xmin) < 1e-6 and abs(xb - xmin) < 1e-6)
            or (abs(xa - xmax) < 1e-6 and abs(xb - xmax) < 1e-6)
            or (abs(ya - ymin) < 1e-6 and abs(yb - ymin) < 1e-6)
            or (abs(ya - ymax) < 1e-6 and abs(yb - ymax) < 1e-6)
        ):
            continue
        if abs(ya - slit_y) < 1e-5 and abs(yb - slit_y) < 1e-5 and max(xa, xb) <= slit_a0 + 1e-5:
            continue
        adj[a].append(b)
        adj[b].append(a)

    visited: Set[int] = set()
    circles: List[Dict[str, Any]] = []
    for start in sorted(adj):
        if start in visited:
            continue
        comp: List[int] = []
        stack = [start]
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            comp.append(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    stack.append(nb)
        if len(comp) < 8:
            continue
        # Check closed loop (all vertices deg==2 and strictly interior to outer plate)
        if not all(len(adj[n]) == 2 for n in comp):
            continue
        pts = [nodes[n] for n in comp]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        xmin, xmax, ymin, ymax = plate_bounds
        if min(xs) <= xmin + 1e-5 or max(xs) >= xmax - 1e-5 or min(ys) <= ymin + 1e-5 or max(ys) >= ymax - 1e-5:
            continue
        cx, cy, r, max_err = _fit_circle_kasa(pts)
        if r > 1e-4 and max_err <= circle_rms_tol:
            circles.append({
                "cx": cx,
                "cy": cy,
                "r": r,
                "max_fit_err_mm": max_err,
                "n_boundary_nodes": len(comp),
                "boundary_nids": set(comp),
            })
    return circles


def apply_arc_snapback_on_ref_out(
    ref_out: Dict[str, Any],
    donor_nodes: Dict[int, Tuple[float, float]],
    donor_quads: Dict[int, List[int]],
    donor_tris: Dict[int, List[int]],
    circles: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Isolated post-bisection circular arc snap-back on hanging/split hole-rim edge midpoints."""
    # Map donor edge -> incident count (boundary iff == 1)
    edge_count: Dict[Tuple[int, int], int] = defaultdict(int)
    for conn in list(donor_quads.values()) + list(donor_tris.values()):
        n = len(conn)
        for i in range(n):
            a, b = int(conn[i]), int(conn[(i + 1) % n])
            ek = (a, b) if a < b else (b, a)
            edge_count[ek] += 1

    # Reconstruct split parent edges from midpoint coordinates (new node n > max(donor_nodes))
    max_dn = max(donor_nodes.keys())
    snapped = 0
    rejected_jacobian = 0
    snapped_nodes: List[Dict[str, Any]] = []
    r_nodes = {int(k): (float(v[0]), float(v[1])) for k, v in ref_out["nodes"].items()}
    r_quads = {int(k): list(v) for k, v in ref_out["quads"].items()}
    r_tris = {int(k): list(v) for k, v in ref_out["tris"].items()}

    # Build quick lookup from node id -> touching receiver elements
    nid_to_elems: Dict[int, List[int]] = defaultdict(list)
    for eid, conn in r_quads.items():
        for n in conn:
            nid_to_elems[n].append(eid)
    for eid, conn in r_tris.items():
        for n in conn:
            nid_to_elems[n].append(eid)

    # Identify new midpoints sitting within 1e-11 of a donor boundary edge chord midpoint
    # Pre-compute boundary edge midpoints for fast exact match
    circ_by_nid: Dict[int, Dict[str, Any]] = {}
    for c in circles:
        for bn in c["boundary_nids"]:
            circ_by_nid[bn] = c

    bnd_mid_lookup: Dict[Tuple[int, int], Tuple[int, int, Dict[str, Any]]] = {}
    for (a, b), cnt in edge_count.items():
        if cnt != 1:
            continue
        if a in circ_by_nid and b in circ_by_nid and circ_by_nid[a] is circ_by_nid[b]:
            mx = 0.5 * (donor_nodes[a][0] + donor_nodes[b][0])
            my = 0.5 * (donor_nodes[a][1] + donor_nodes[b][1])
            key = (int(round(mx * 1e9)), int(round(my * 1e9)))
            bnd_mid_lookup[key] = (a, b, circ_by_nid[a])

    for nid in sorted(n for n in r_nodes if n > max_dn):
        nx, ny = r_nodes[nid]
        key = (int(round(nx * 1e9)), int(round(ny * 1e9)))
        hit = bnd_mid_lookup.get(key)
        if hit is None:
            continue
        a, b, c = hit
        cx, cy, r = c["cx"], c["cy"], c["r"]
        # Radial projection of midpoint vector from circle center onto true radius r
        dx, dy = nx - cx, ny - cy
        dist = math.hypot(dx, dy)
        if dist < 1e-12:
            continue
        sx = cx + r * (dx / dist)
        sy = cy + r * (dy / dist)

        # Verify positive Jacobians/areas on all touching receiver elements before accepting
        old_xy = r_nodes[nid]
        r_nodes[nid] = (sx, sy)
        ok_geom = True
        for eid in nid_to_elems[nid]:
            if eid in r_quads:
                pts = [r_nodes[n] for n in r_quads[eid]]
                if refiner._q4_min_jacobian(pts) <= 1e-12 or refiner._signed_area_poly(pts) <= 1e-12:
                    ok_geom = False
                    break
            else:
                pts = [r_nodes[n] for n in r_tris[eid]]
                if refiner._signed_area_poly(pts) <= 1e-12:
                    ok_geom = False
                    break
        if ok_geom:
            snapped += 1
            snapped_nodes.append({
                "nid": nid,
                "chord_r": dist,
                "snapped_r": math.hypot(sx - cx, sy - cy),
                "shift_mm": math.hypot(sx - old_xy[0], sy - old_xy[1]),
            })
        else:
            r_nodes[nid] = old_xy
            rejected_jacobian += 1

    # Measure global geometry metrics across all detected circles
    min_r_err = []
    for c in circles:
        min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in r_nodes.values())
        min_r_err.append({
            "cx": round(c["cx"], 6),
            "cy": round(c["cy"], 6),
            "nominal_r": round(c["r"], 6),
            "fit_r": c["r"],
            "min_receiver_node_r": min_r,
            "hole_interior_untouched": bool(min_r >= c["r"] - 1.5e-5),
        })

    min_q4_jac = min(
        refiner._q4_min_jacobian([r_nodes[n] for n in conn]) for conn in r_quads.values()
    )
    min_t3_area = (
        min(refiner._signed_area_poly([r_nodes[n] for n in conn]) for conn in r_tris.values())
        if r_tris else 0.0
    )

    out = dict(ref_out)
    out["nodes"] = r_nodes
    return {
        "ref_out": out,
        "snapped_node_count": snapped,
        "rejected_jacobian_count": rejected_jacobian,
        "min_q4_jacobian": float(min_q4_jac),
        "min_t3_area": float(min_t3_area),
        "circle_checks": min_r_err,
        "snapped_nodes_sample": snapped_nodes[:5],
    }


def eval_variant_c_on_marked(
    donor_state: aic.CommittedState,
    marked: Set[int],
    *,
    circles: Optional[List[Dict[str, Any]]] = None,
    snap_arcs: bool = False,
    tag: str = "",
) -> Dict[str, Any]:
    ref_out = refiner.refine_donor_space_conforming_2to1(
        donor_state.mesh.nodes,
        donor_state.mesh.quads,
        donor_state.mesh.tris,
        marked,
        donor_state.d_node,
        donor_state.u_disp,
        donor_state.d_lb,
        donor_state.gp_h,
        top_nids=donor_state.mesh.n_top,
        bottom_nids=donor_state.mesh.n_bottom,
        pin_nids=donor_state.mesh.n_pin,
        elem_levels=donor_state.mesh.elem_levels,
        slit_y=0.50,
        slit_a0=0.50,
    )
    arc_info = None
    if snap_arcs and circles:
        arc_info = apply_arc_snapback_on_ref_out(
            ref_out, donor_state.mesh.nodes, donor_state.mesh.quads, donor_state.mesh.tris, circles
        )
        ref_out = arc_info["ref_out"]

    cert = refiner.certify_hierarchical_continuum_preservation(
        donor_state.mesh.nodes,
        donor_state.mesh.quads,
        donor_state.mesh.tris,
        donor_state.d_node,
        ref_out,
        tol=aic.TOL_IRREV,
    )
    r_mesh = aic.MeshModel(
        nodes=ref_out["nodes"],
        quads=ref_out["quads"],
        tris=ref_out["tris"],
        n_top=set(ref_out["top_nids"]),
        n_bottom=set(ref_out["bottom_nids"]),
        n_pin=set(ref_out["pin_nids"]),
        elem_levels=ref_out["elem_levels"],
        parent_map=ref_out["parent_map"],
        hanging_ties=[tuple(t) for t in ref_out.get("hanging_ties", [])],
        slit_y=0.50,
        slit_a0=0.50,
    )
    tr = aic.CommittedState(
        ext_step=donor_state.ext_step,
        remesh_cycle=donor_state.remesh_cycle + 1,
        u_ext_mm=donor_state.u_ext_mm,
        u_disp=ref_out["u_by_nid"],
        d_node=ref_out["d_by_nid"],
        d_elem={
            eid: sum(ref_out["d_by_nid"][n] for n in (r_mesh.quads.get(eid) or r_mesh.tris[eid]))
            / (4.0 if eid in r_mesh.quads else 3.0)
            for eid in list(r_mesh.quads) + list(r_mesh.tris)
        },
        gp_h=ref_out["gp_h_by_elem"],
        d_lb=ref_out["lb_by_nid"],
        d_ub={nid: 1.0 for nid in r_mesh.nodes},
        rf2_kN=donor_state.rf2_kN,
        rf2_top_kN=donor_state.rf2_top_kN,
        rf2_bot_kN=donor_state.rf2_bot_kN,
        e_elastic_kNmm=donor_state.e_elastic_kNmm,
        e_fracture_kNmm=donor_state.e_fracture_kNmm,
        mesh=r_mesh,
    )
    tr_mech = cand.transfer_and_project_receiver_state(
        donor_mesh=itd2._mesh_to_transfer_dict(donor_state.mesh),
        donor_history_dict=donor_state.gp_h,
        receiver_mesh=itd2._mesh_to_transfer_dict(r_mesh),
        receiver_u_nodal=tr.u_disp,
        receiver_d_nodal=tr.d_node,
        limiter_mode="convex_clamp",
        slit_y=0.50,
        slit_a0=0.50,
        bin_size=0.01,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    tr.gp_h = dict(tr_mech["consistent_history_dict"])

    sp_res = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr.clone())
    sp_adm, sp_metrics, sp_reasons = aic.check_matched_load_remesh_admissibility(donor_state, tr, sp_res, cert)

    cp_backend = osh.RealStaggeredCase1Backend(stag_tol=1e-4, max_stag_per_inc=80, max_internal_cutbacks=0)
    cp_res = cp_backend.solve_fixed_load_reequilibration(tr.clone(), record_trace=False)
    cp_adm, _, cp_reasons = aic.check_matched_load_remesh_admissibility(donor_state, tr, cp_res, cert)

    def _pack(res: aic.TrialStepResult, adm: bool, reasons: List[str]) -> Dict[str, Any]:
        return {
            "converged": bool(res.converged),
            "admissible": bool(adm),
            "reasons": list(reasons),
            "iters": int(res.internal_iters),
            "rf2_kN": float(res.rf2_kN),
            "rf2_pct_vs_donor": 100.0 * (res.rf2_kN - donor_state.rf2_kN) / max(abs(donor_state.rf2_kN), 1e-12),
            "e_el_pct_vs_donor": 100.0 * (res.e_elastic_kNmm - donor_state.e_elastic_kNmm) / max(abs(donor_state.e_elastic_kNmm), 1e-12),
            "e_fr_pct_vs_donor": 100.0 * (res.e_fracture_kNmm - donor_state.e_fracture_kNmm) / max(abs(donor_state.e_fracture_kNmm), 1e-12),
            "max_d": float(max(res.d_node.values())),
            "d_healing_viol": sum(1 for n in tr.d_node if res.d_node[n] < tr.d_node[n] - 1e-7),
            "h_healing_viol": sum(1 for k in tr.gp_h if res.gp_h[k] < tr.gp_h[k] - 1e-7),
            "kkt_res": float(res.phase_kkt_res_kNmm),
        }

    return {
        "tag": tag,
        "marked_parents": len(marked),
        "receiver_elems": len(r_mesh.quads) + len(r_mesh.tris),
        "hanging_ties": len(r_mesh.hanging_ties),
        "continuum_cert_status": cert["status"],
        "certified_area_fraction": float(cert["certified_area_fraction"]),
        "arc_snapback": {k: v for k, v in arc_info.items() if k != "ref_out"} if arc_info else None,
        "pre_reeq_posm_lifted": int(tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
        "single_pass": _pack(sp_res, sp_adm, sp_reasons),
        "coupled": _pack(cp_res, cp_adm, cp_reasons),
    }


def main() -> int:
    # 1. Load real 1429595 Case 2 donor state
    c2_inp = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    )
    ev_dir = Path(
        r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD"
    )
    donor_1429595, meta_1429595 = r1429.load_real_1429595_donor_state(c2_inp, ev_dir)

    # Detect holes on Case 2 automatically
    c2_circles = detect_circular_hole_boundaries(
        donor_1429595.mesh.nodes, donor_1429595.mesh.quads, donor_1429595.mesh.tris
    )
    marked_base = refiner.select_causal_refinement_eids(
        donor_1429595.mesh.nodes,
        donor_1429595.mesh.quads,
        donor_1429595.mesh.tris,
        donor_1429595.d_node,
        gp_h_by_elem=donor_1429595.gp_h,
        d_thresh=0.15,
        h_frac_thresh=0.10,
        halo_rings=1,
        allowed_max_level=1,
        elem_levels=donor_1429595.mesh.elem_levels,
    )

    c2_snap_off = eval_variant_c_on_marked(donor_1429595, marked_base, circles=c2_circles, snap_arcs=False, tag="c2_1429595_snap_off")
    c2_snap_on = eval_variant_c_on_marked(donor_1429595, marked_base, circles=c2_circles, snap_arcs=True, tag="c2_1429595_snap_on")

    # 2. Geometric verification on Case 4 Seven-Hole V4 mesh (all 7 holes detected automatically)
    c4_inp = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P2_case4_exp5_r2_seven_hole_v4_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp"
    )
    c4_mesh_raw = sixg.parse_case1_inp_mesh(c4_inp)
    c4_circles = detect_circular_hole_boundaries(
        c4_mesh_raw["nodes"], c4_mesh_raw["quads"], c4_mesh_raw["tris"], slit_y=0.50, slit_a0=0.50
    )
    # Mark all elements touching any hole rim in Case 4 to stress-test multi-hole arc snap-back
    c4_rim_eids: Set[int] = set()
    c4_rim_nids = set().union(*(c["boundary_nids"] for c in c4_circles))
    for eid, conn in list(c4_mesh_raw["quads"].items()) + list(c4_mesh_raw["tris"].items()):
        if any(n in c4_rim_nids for n in conn):
            c4_rim_eids.add(eid)
    c4_d0 = {n: 0.0 for n in c4_mesh_raw["nodes"]}
    c4_u0 = {n: (0.0, 0.0) for n in c4_mesh_raw["nodes"]}
    c4_h0 = {
        (eid, k): 0.0
        for eid, conn in list(c4_mesh_raw["quads"].items()) + list(c4_mesh_raw["tris"].items())
        for k in range(1, (4 if len(conn) == 4 else 1) + 1)
    }
    c4_levels = {eid: 0 for eid in list(c4_mesh_raw["quads"]) + list(c4_mesh_raw["tris"])}
    c4_ref_raw = refiner.refine_donor_space_conforming_2to1(
        c4_mesh_raw["nodes"], c4_mesh_raw["quads"], c4_mesh_raw["tris"],
        c4_rim_eids, c4_d0, c4_u0, c4_d0, c4_h0,
        top_nids=c4_mesh_raw["n_top"], bottom_nids=c4_mesh_raw["n_bottom"], pin_nids=c4_mesh_raw["n_pin"],
        elem_levels=c4_levels,
    )
    c4_before_min_r = [
        {
            "cx": round(c["cx"], 6), "cy": round(c["cy"], 6), "fit_r": round(c["r"], 6),
            "min_r_before": min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in c4_ref_raw["nodes"].values()),
        }
        for c in c4_circles
    ]
    c4_snap = apply_arc_snapback_on_ref_out(
        c4_ref_raw, c4_mesh_raw["nodes"], c4_mesh_raw["quads"], c4_mesh_raw["tris"], c4_circles
    )

    # 3. Supercritical mitigation Option A: Refinement footprint/ratio sweep on 1429595 (with arc snap-back ON)
    footprint_sweep = []
    for label, d_th, h_fr, halo in [
        ("baseline_d015_h010_halo1", 0.15, 0.10, 1),
        ("tighter_d025_h025_halo0", 0.25, 0.25, 0),
        ("tip_only_d040_h050_halo0", 0.40, 0.50, 0),
        ("apex_d052_h080_halo0", 0.52, 0.80, 0),
    ]:
        mk = refiner.select_causal_refinement_eids(
            donor_1429595.mesh.nodes, donor_1429595.mesh.quads, donor_1429595.mesh.tris,
            donor_1429595.d_node, gp_h_by_elem=donor_1429595.gp_h,
            d_thresh=d_th, h_frac_thresh=h_fr, halo_rings=halo, allowed_max_level=1,
            elem_levels=donor_1429595.mesh.elem_levels,
        )
        res = eval_variant_c_on_marked(donor_1429595, mk, circles=c2_circles, snap_arcs=True, tag=label)
        footprint_sweep.append(res)

    # 4. Supercritical mitigation Option B: Earlier remesh load sweep on Case 2 using offline RealStaggeredCase1Backend
    c2_mesh = aic.MeshModel(
        nodes=donor_1429595.mesh.nodes, quads=donor_1429595.mesh.quads, tris=donor_1429595.mesh.tris,
        n_top=donor_1429595.mesh.n_top, n_bottom=donor_1429595.mesh.n_bottom, n_pin=donor_1429595.mesh.n_pin,
        elem_levels={e: 0 for e in list(donor_1429595.mesh.quads) + list(donor_1429595.mesh.tris)},
        slit_y=0.50, slit_a0=0.50,
    )
    st0 = aic.CommittedState(
        ext_step=0, remesh_cycle=0, u_ext_mm=0.0,
        u_disp={n: (0.0, 0.0) for n in c2_mesh.nodes},
        d_node={n: 0.0 for n in c2_mesh.nodes},
        d_elem={e: 0.0 for e in c2_mesh.elem_levels},
        gp_h={k: 0.0 for k in donor_1429595.gp_h},
        d_lb={n: 0.0 for n in c2_mesh.nodes},
        d_ub={n: 1.0 for n in c2_mesh.nodes},
        rf2_kN=0.0, rf2_top_kN=0.0, rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0, e_fracture_kNmm=0.0,
        mesh=c2_mesh,
    )
    backend = osh.RealStaggeredCase1Backend(stag_tol=1e-4, max_stag_per_inc=80, max_internal_cutbacks=1)
    # Ramp smoothly to match Case 2 schedule checkpoints
    ramp_u2 = [0.0020, 0.0040, 0.0050, 0.0055, 0.0058, 0.0061, 0.0063, 0.0065, 0.0067, 0.00695]
    eval_u2 = {0.0055, 0.0061, 0.0065, 0.00695}
    cur = st0
    earlier_load_sweep = []
    for step_idx, u_t in enumerate(ramp_u2, start=1):
        tr_adv = backend.solve_load_advance(cur, u_t)
        assert tr_adv.converged, f"Offline Case 2 coarse ramp failed at u2={u_t}"
        cur = aic.CommittedState(
            ext_step=step_idx,
            remesh_cycle=cur.remesh_cycle,
            u_ext_mm=float(u_t),
            u_disp=dict(tr_adv.u_disp),
            d_node=dict(tr_adv.d_node),
            d_elem=dict(tr_adv.d_elem),
            gp_h=dict(tr_adv.gp_h),
            d_lb=dict(tr_adv.d_node),
            d_ub=dict(cur.d_ub),
            rf2_kN=float(tr_adv.rf2_kN),
            rf2_top_kN=float(tr_adv.rf2_top_kN),
            rf2_bot_kN=float(tr_adv.rf2_bot_kN),
            e_elastic_kNmm=float(tr_adv.e_elastic_kNmm),
            e_fracture_kNmm=float(tr_adv.e_fracture_kNmm),
            mesh=cur.mesh,
            cumulative_internal_incs=cur.cumulative_internal_incs + tr_adv.internal_increments,
            cumulative_internal_iters=cur.cumulative_internal_iters + tr_adv.internal_iters,
            cumulative_internal_cutbacks=cur.cumulative_internal_cutbacks + tr_adv.internal_cutbacks,
        )
        if u_t in eval_u2:
            mk = refiner.select_causal_refinement_eids(
                cur.mesh.nodes, cur.mesh.quads, cur.mesh.tris, cur.d_node,
                gp_h_by_elem=cur.gp_h, d_thresh=0.15, h_frac_thresh=0.10,
                halo_rings=1, allowed_max_level=1, elem_levels=cur.mesh.elem_levels,
            )
            res = eval_variant_c_on_marked(cur, mk, circles=c2_circles, snap_arcs=True, tag=f"earlier_u2_{u_t:.5f}")
            res["donor_u2_mm"] = u_t
            res["donor_max_d"] = float(max(cur.d_node.values()))
            res["donor_rf2_kN"] = float(cur.rf2_kN)
            res["donor_e_fr_kNmm"] = float(cur.e_fracture_kNmm)
            earlier_load_sweep.append(res)

    report = {
        "schema": "ISOLATED_HOLE_ARC_SNAPBACK_AND_MITIGATION_STUDY_V1",
        "live_code_edits": 0,
        "new_pbs_submitted": 0,
        "case2_hole_detection": [
            {k: v for k, v in c.items() if k != "boundary_nids"} for c in c2_circles
        ],
        "case2_1429595_snapback_comparison": {
            "without_snapback": c2_snap_off,
            "with_snapback": c2_snap_on,
        },
        "case4_sevenhole_snapback_geometry": {
            "detected_holes_count": len(c4_circles),
            "holes": [{k: v for k, v in c.items() if k != "boundary_nids"} for c in c4_circles],
            "rim_parents_marked": len(c4_rim_eids),
            "before_min_r_per_hole": c4_before_min_r,
            "after_snapback": {k: v for k, v in c4_snap.items() if k != "ref_out"},
        },
        "mitigation_option_a_footprint_sweep_at_1429595": footprint_sweep,
        "mitigation_option_b_earlier_remesh_load_sweep": earlier_load_sweep,
    }
    out_json = THIS_DIR / "ISOLATED_HOLE_SNAPBACK_AND_MITIGATION_REPORT_20261217.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", out_json, "SHA256:", _sha256_upper(out_json))
    print("C2_SNAP_OFF:", c2_snap_off["arc_snapback"], "SP:", c2_snap_off["single_pass"]["rf2_pct_vs_donor"], c2_snap_off["single_pass"]["e_fr_pct_vs_donor"])
    print("C2_SNAP_ON :", c2_snap_on["arc_snapback"], "SP:", c2_snap_on["single_pass"]["rf2_pct_vs_donor"], c2_snap_on["single_pass"]["e_fr_pct_vs_donor"])
    print("C4_7HOLE   :", len(c4_circles), "holes, snapped=", c4_snap["snapped_node_count"], "rejected=", c4_snap["rejected_jacobian_count"], "min_jac=", c4_snap["min_q4_jacobian"])
    print("=== OPTION A FOOTPRINT SWEEP (1429595, u2=0.00695) ===")
    for r in footprint_sweep:
        print(f"  {r['tag']}: marked={r['marked_parents']} SP(adm={r['single_pass']['admissible']} rf2={r['single_pass']['rf2_pct_vs_donor']:+.2f}% efr={r['single_pass']['e_fr_pct_vs_donor']:+.2f}% d={r['single_pass']['max_d']:.4f}) CP(conv={r['coupled']['converged']} it={r['coupled']['iters']} rf2={r['coupled']['rf2_pct_vs_donor']:+.2f}% efr={r['coupled']['e_fr_pct_vs_donor']:+.2f}% d={r['coupled']['max_d']:.4f})")
    print("=== OPTION B EARLIER REMESH LOAD SWEEP (Case 2 offline R2-matched) ===")
    for r in earlier_load_sweep:
        print(f"  u2={r['donor_u2_mm']:.5f} donor_d={r['donor_max_d']:.4f} marked={r['marked_parents']} | SP(adm={r['single_pass']['admissible']} rf2={r['single_pass']['rf2_pct_vs_donor']:+.2f}% efr={r['single_pass']['e_fr_pct_vs_donor']:+.2f}% d={r['single_pass']['max_d']:.4f}) | CP(conv={r['coupled']['converged']} adm={r['coupled']['admissible']} it={r['coupled']['iters']} rf2={r['coupled']['rf2_pct_vs_donor']:+.2f}% efr={r['coupled']['e_fr_pct_vs_donor']:+.2f}% d={r['coupled']['max_d']:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
