#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline Stage A + Stage B verification for replacing c3_orch.transfer_gp_history
with fail-closed isoparametric_gp_transfer (Method C / Package 171 scope).

Governance constraints:
- Zero HPC job submissions.
- Zero edits to f42_mixed_uel.for, shared-engine transfer scripts, or orchestrators.
- No invented acceptance thresholds; preserves all historical outcomes.
- Flags scripts/hpc/benchmark_binned_gp_transfer.py as UNTRACKED_LOCAL_ONLY (GAP-TRI-01)
  and grounds provenance strictly in committed repository files.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
CASE3_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3"
if str(CASE3_DIR) not in sys.path:
    sys.path.insert(0, str(CASE3_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import case3_single_job_orchestrator as c3_orch  # noqa: E402
from scripts.state_transfer.c3_int_to_c4_spatial_mapping import Mesh2D  # noqa: E402
from scripts.state_transfer.isoparametric_gp_transfer import (  # noqa: E402
    QUAD_GP_LOCAL,
    inverse_isoparametric_quad,
    point_in_triangle,
    quad_nodal_shape_functions,
    quad_nodal_shape_gradients,
    transfer_isoparametric_gp_history,
)
from scripts.validation.audit_method_c_transfer_irreversibility_energy import (  # noqa: E402
    elem_centroid,
    normalize_donor_fields,
    parse_inp_with_ic,
    poly_area,
    validate_donor_fields_completeness,
)

DEFAULT_OUT_JSON = REPO_ROOT / "results" / "validation" / "method_c_triangle_gp_stage_ab_audit.json"
FROZEN_UEL_290_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
FROZEN_UEL_ROOT_SHA = "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
PKG171_R12_INC_SHA = "22B331F3F55521F06D9F5E25AD653FFA13FDE10287D331375E6CF8A390BDA101"
COMMITTED_FROZEN_UEL_CASE3_PATH = (
    REPO_ROOT / "models" / "computational_cost_analysis" / "case3" / "method_c" / "f42_mixed_uel.for"
)
COMMITTED_FROZEN_UEL_171_R12_PATH = (
    REPO_ROOT / "models" / "pandey_kumar_mode1" / "171_c6_package171_r12_c3_0_adaptive_reequilibration" / "f42_mixed_uel.for"
)
OPTIONAL_LOCAL_UEL_290_PATH = CASE3_DIR / "f42_mixed_uel.for"


def format_solution_inc(history_by_elem: Dict[int, List[float]]) -> str:
    """Formats initial_conditions_solution.inc identically to build_package171_r12 without importing untracked c4_to_c5_spatial_mapping."""
    out = ["*Initial Conditions, type=SOLUTION"]
    for eid in sorted(history_by_elem.keys()):
        h1, h2, h3, h4 = history_by_elem[eid]
        out.append(f"{eid}, 0, 0, 0, 0, 0, 0, 0")
        out.append(f"0, {h1:.17e}, {h2:.17e}, {h3:.17e}, {h4:.17e}, 0, 0, 0")
        out.append("0, 0, 0")
    return "\n".join(out) + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def detect_coincident_slit_pairs(
    mesh: Dict[str, Any],
    slit_y: float,
    slit_a0: float,
) -> List[Tuple[int, int]]:
    """Detect coincident lower/upper crack-seam node pairs on y=slit_y, x<=slit_a0."""
    nodes = mesh["nodes"]
    quads = mesh.get("quads", {})
    tris = mesh.get("tris", {})
    upper_nodes = set()
    for elem_dict in (quads, tris):
        for conn in elem_dict.values():
            cy = sum(nodes[n][1] for n in conn) / float(len(conn))
            if cy >= slit_y - 1e-7:
                upper_nodes.update(conn)

    by_x: Dict[float, List[int]] = defaultdict(list)
    for nid, (x, y) in nodes.items():
        if abs(y - slit_y) < 1e-5 and x <= slit_a0 + 1e-5:
            by_x[round(x, 6)].append(nid)

    pairs: List[Tuple[int, int]] = []
    for _, nids in sorted(by_x.items()):
        if len(nids) == 2:
            n_low = min(nids, key=lambda n: n in upper_nodes)
            n_up = max(nids, key=lambda n: n in upper_nodes)
            if n_low != n_up:
                pairs.append((n_low, n_up))
    return pairs


def _build_donor_host_index(
    donor_mesh: Dict[str, Any],
    slit_y: float,
    bin_size: float,
) -> Tuple[Dict[Tuple[int, int], List[Any]], Dict[Tuple[int, int], List[Any]], List[Any], List[Any]]:
    d_nodes = donor_mesh["nodes"]
    d_all: Dict[int, Any] = {}
    d_all.update(donor_mesh.get("quads", {}))
    d_all.update(donor_mesh.get("tris", {}))

    bins_upper: Dict[Tuple[int, int], List[Any]] = defaultdict(list)
    bins_lower: Dict[Tuple[int, int], List[Any]] = defaultdict(list)
    bboxes_upper: List[Any] = []
    bboxes_lower: List[Any] = []

    for eid, conn in d_all.items():
        xs = [d_nodes[n][0] for n in conn]
        ys = [d_nodes[n][1] for n in conn]
        cx = sum(xs) / float(len(conn))
        cy = sum(ys) / float(len(conn))
        item = (eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn)
        is_up = cy >= slit_y - 1e-7
        t_list = bboxes_upper if is_up else bboxes_lower
        t_bins = bins_upper if is_up else bins_lower
        t_list.append(item)
        bx0 = max(0, int(item[1] / bin_size))
        bx1 = int(math.ceil(item[2] / bin_size))
        by0 = max(0, int(item[3] / bin_size))
        by1 = int(math.ceil(item[4] / bin_size))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                t_bins[(bx, by)].append(item)
    return bins_upper, bins_lower, bboxes_upper, bboxes_lower


def _locate_host(
    d_nodes: Dict[int, Tuple[float, float]],
    bins_upper: Dict[Tuple[int, int], List[Any]],
    bins_lower: Dict[Tuple[int, int], List[Any]],
    bboxes_upper: List[Any],
    bboxes_lower: List[Any],
    px: float,
    py: float,
    r_conn: List[int],
    upper_slit_nids: set,
    slit_y: float,
    slit_a0: float,
    bin_size: float,
    containment_tol: float = 1e-5,
) -> Tuple[Optional[int], Optional[List[int]], bool, float]:
    """Locate host donor element for (px, py) mirroring isoparametric_gp_transfer.py logic."""
    is_in_slit = px <= slit_a0 + 1e-5
    if is_in_slit:
        is_up = (py >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
        t_bins_list = [bins_upper if is_up else bins_lower]
        t_fb_list = [bboxes_upper if is_up else bboxes_lower]
    else:
        t_bins_list = [bins_upper, bins_lower]
        t_fb_list = [bboxes_upper, bboxes_lower]

    bx = max(0, int(px / bin_size))
    by = max(0, int(py / bin_size))
    direct_cand = []
    for tb in t_bins_list:
        lst = tb.get((bx, by))
        if lst:
            direct_cand.extend(lst)

    def _scan_cands(cand_list: List[Any], require_contained: bool) -> Tuple[Optional[int], Optional[List[int]], float, float]:
        b_eid = None
        b_conn = None
        b_cd = float("inf")
        b_c2 = float("inf")
        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cand_list:
            if require_contained and not (xmin - 1e-5 <= px <= xmax + 1e-5 and ymin - 1e-5 <= py <= ymax + 1e-5):
                continue
            verts = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi_c, eta_c, conv = inverse_isoparametric_quad(verts, px, py)
                if not conv:
                    continue
                cd = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
            else:
                _, _, _, cd = point_in_triangle(verts, px, py)
            if require_contained and cd > containment_tol:
                continue
            c2 = (px - cx) ** 2 + (py - cy) ** 2
            if (cd < b_cd - 1e-12) or (abs(cd - b_cd) <= 1e-12 and c2 < b_c2):
                b_cd = cd
                b_c2 = c2
                b_eid = deid
                b_conn = conn
                if require_contained and cd < 1e-10:
                    break
        return b_eid, b_conn, b_cd, b_c2

    best_eid, best_conn, best_cd, _ = _scan_cands(direct_cand, require_contained=True)
    if best_eid is not None:
        return best_eid, best_conn, False, float(best_cd)

    cand = []
    seen = set()
    for tb in t_bins_list:
        for dbx in (-1, 0, 1):
            for dby in (-1, 0, 1):
                if dbx == 0 and dby == 0:
                    continue
                for it in tb.get((bx + dbx, by + dby), []):
                    if it[0] not in seen:
                        seen.add(it[0])
                        cand.append(it)
    best_eid, best_conn, best_cd, _ = _scan_cands(cand, require_contained=True)
    if best_eid is not None:
        return best_eid, best_conn, False, float(best_cd)

    best_eid = None
    best_conn = None
    best_cd = float("inf")
    best_c2 = float("inf")
    for fb_list in t_fb_list:
        b_eid, b_conn, b_cd, b_c2 = _scan_cands(fb_list, require_contained=False)
        if b_eid is not None and (b_cd < best_cd - 1e-12 or (abs(b_cd - best_cd) <= 1e-12 and b_c2 < best_c2)):
            best_cd = b_cd
            best_c2 = b_c2
            best_eid = b_eid
            best_conn = b_conn
    return best_eid, best_conn, True, float(best_cd)


def run_candidate_isoparametric_gp_transfer(
    donor_mesh: Dict[str, Any],
    donor_history_dict: Dict[Any, Any],
    receiver_mesh: Dict[str, Any],
    limiter_mode: str = "convex_clamp",
    slit_y: float = 70.0,
    slit_a0: float = 10.0,
    bin_size: float = 0.4,
    audit_hosts: bool = True,
) -> Dict[str, Any]:
    """
    Fail-closed candidate wrapper around unmodified scripts/state_transfer/isoparametric_gp_transfer.py.

    Pre-validates donor GP history completeness (closing the L619-624 silent 0.0 nuance on
    receiver triangles without modifying the shared engine) and fails closed if any receiver
    triangle remains unmatched after unbounded fallback.
    """
    _, h_norm = normalize_donor_fields({}, donor_history_dict)
    comp = validate_donor_fields_completeness(
        donor_mesh,
        {nid: 0.0 for nid in donor_mesh["nodes"]},
        h_norm,
    )
    if not comp["complete"]:
        raise KeyError(
            "Fail-closed: Incomplete or invalid donor GP history: "
            f"missing_quad_h={comp['missing_quad_gp_h_count']}, "
            f"missing_tri_h={comp['missing_tri_gp_h_count']}, "
            f"invalid_h={comp['invalid_gp_h_count']}"
        )

    res = transfer_isoparametric_gp_history(
        donor_mesh=donor_mesh,
        donor_history_dict=h_norm,
        receiver_mesh=receiver_mesh,
        limiter_mode=limiter_mode,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
    )

    r_nodes = receiver_mesh["nodes"]
    r_quads = receiver_mesh.get("quads", {})
    r_tris = receiver_mesh.get("tris", {})
    n_quad_gps = 4 * len(r_quads)
    n_tri_gps = len(r_tris)
    n_total_gps = n_quad_gps + n_tri_gps

    tri_fallback_mappings: List[Dict[str, Any]] = []
    tri_unmatched: List[int] = []
    quad_host_types: Dict[Tuple[int, int], int] = {}
    tri_host_types: Dict[int, int] = {}

    if audit_hosts:
        d_nodes = donor_mesh["nodes"]
        bins_up, bins_lo, fb_up, fb_lo = _build_donor_host_index(donor_mesh, slit_y, bin_size)
        upper_slit_nids = {p[1] for p in receiver_mesh.get("coincident_slit_pairs", [])}

        for r_eid, r_conn in r_quads.items():
            r_coords = [r_nodes[n] for n in r_conn]
            for gp_idx, (r_xi, r_eta) in enumerate(QUAD_GP_LOCAL, start=1):
                N_r = quad_nodal_shape_functions(r_xi, r_eta)
                gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
                gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
                _, b_conn, _, _ = _locate_host(
                    d_nodes, bins_up, bins_lo, fb_up, fb_lo,
                    gx, gy, list(r_conn), upper_slit_nids, slit_y, slit_a0, bin_size,
                )
                quad_host_types[(r_eid, gp_idx)] = len(b_conn) if b_conn is not None else 0

        for r_eid, r_conn in r_tris.items():
            r_coords = [r_nodes[n] for n in r_conn]
            gx = sum(c[0] for c in r_coords) / 3.0
            gy = sum(c[1] for c in r_coords) / 3.0
            b_eid, b_conn, used_fb, cd = _locate_host(
                d_nodes, bins_up, bins_lo, fb_up, fb_lo,
                gx, gy, list(r_conn), upper_slit_nids, slit_y, slit_a0, bin_size,
            )
            if b_eid is None or b_conn is None:
                tri_unmatched.append(r_eid)
            else:
                tri_host_types[r_eid] = len(b_conn)
                if used_fb:
                    tri_fallback_mappings.append({
                        "receiver_eid": r_eid,
                        "gx": gx,
                        "gy": gy,
                        "donor_eid": b_eid,
                        "containment_dist": cd,
                    })

        if tri_unmatched:
            raise ValueError(f"Fail-closed: Unmatched receiver triangles: {tri_unmatched[:5]}")

    quad_fb_count = int(res["exceptional_mapping_count"])
    tri_fb_count = len(tri_fallback_mappings)
    total_fb = quad_fb_count + tri_fb_count
    contained_gps = n_total_gps - total_fb
    coverage_pct = (100.0 * contained_gps / n_total_gps) if n_total_gps else 100.0

    res["tri_fallback_mappings"] = tri_fallback_mappings
    res["tri_fallback_count"] = tri_fb_count
    res["quad_fallback_count"] = quad_fb_count
    res["fallback_total_count"] = total_fb
    res["uncontained_gps_count"] = total_fb
    res["unmatched_gps_count"] = len(tri_unmatched)
    res["gp_coverage_pct"] = coverage_pct
    res["quad_host_types"] = quad_host_types
    res["tri_host_types"] = tri_host_types
    return res


def compute_initial_efrac_from_nodal_d(
    mesh: Dict[str, Any],
    d_nodal: Dict[int, float],
    gc: float,
    l0: float,
) -> float:
    """Reconstruct continuum AT2 phase-field fracture energy integral from nodal damage."""
    nodes = mesh["nodes"]
    total = 0.0
    for _, conn in mesh["quads"].items():
        coords = [nodes[n] for n in conn]
        d_vals = [float(d_nodal[n]) for n in conn]
        for xi, eta in QUAD_GP_LOCAL:
            N = quad_nodal_shape_functions(xi, eta)
            dxi, deta = quad_nodal_shape_gradients(xi, eta)
            j11 = sum(dxi[i] * coords[i][0] for i in range(4))
            j12 = sum(deta[i] * coords[i][0] for i in range(4))
            j21 = sum(dxi[i] * coords[i][1] for i in range(4))
            j22 = sum(deta[i] * coords[i][1] for i in range(4))
            detj = j11 * j22 - j12 * j21
            d_gp = sum(N[i] * d_vals[i] for i in range(4))
            dd_dxi = sum(dxi[i] * d_vals[i] for i in range(4))
            dd_deta = sum(deta[i] * d_vals[i] for i in range(4))
            dd_dx = (j22 * dd_dxi - j21 * dd_deta) / detj
            dd_dy = (-j12 * dd_dxi + j11 * dd_deta) / detj
            psi_f = gc * (0.5 * (d_gp ** 2) / l0 + 0.5 * l0 * (dd_dx ** 2 + dd_dy ** 2))
            total += psi_f * abs(detj)
    for _, conn in mesh["tris"].items():
        (x1, y1), (x2, y2), (x3, y3) = [nodes[n] for n in conn]
        d1, d2, d3 = [float(d_nodal[n]) for n in conn]
        det2 = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
        area = 0.5 * abs(det2)
        d_c = (d1 + d2 + d3) / 3.0
        dd_dx = ((y2 - y3) * d1 + (y3 - y1) * d2 + (y1 - y2) * d3) / det2
        dd_dy = ((x3 - x2) * d1 + (x1 - x3) * d2 + (x2 - x1) * d3) / det2
        psi_f = gc * (0.5 * (d_c ** 2) / l0 + 0.5 * l0 * (dd_dx ** 2 + dd_dy ** 2))
        total += psi_f * area
    return float(total)


def _divergence_stats(arr_a: np.ndarray, arr_b: np.ndarray) -> Dict[str, Any]:
    if arr_a.size == 0:
        return {
            "count": 0,
            "max_abs_diff_mpa": 0.0,
            "mae_mpa": 0.0,
            "rms_diff_mpa": 0.0,
            "count_gt_1e12": 0,
            "count_gt_1e4": 0,
            "count_gt_1e0": 0,
            "max_cand_mpa": 0.0,
            "max_legacy_mpa": 0.0,
        }
    diff = np.abs(arr_a - arr_b)
    return {
        "count": int(arr_a.size),
        "max_abs_diff_mpa": float(np.max(diff)),
        "mae_mpa": float(np.mean(diff)),
        "rms_diff_mpa": float(np.sqrt(np.mean(diff ** 2))),
        "count_gt_1e12": int(np.sum(diff > 1e-12)),
        "count_gt_1e4": int(np.sum(diff > 1e-4)),
        "count_gt_1e0": int(np.sum(diff > 1.0)),
        "max_cand_mpa": float(np.max(arr_a)),
        "max_legacy_mpa": float(np.max(arr_b)),
    }


def run_stage_a_synthetic_checks() -> Dict[str, Any]:
    """Run synthetic T1-T6 verification checks and return structured summary."""
    # T1: 1-GP donor tri -> receiver quad
    m_t1_d = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    m_t1_r = {"nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)}, "quads": {10: [1, 2, 3, 4]}, "tris": {}}
    h_t1 = {(1, 1): 12.5}
    t1_cand = run_candidate_isoparametric_gp_transfer(m_t1_d, h_t1, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t1_leg = c3_orch.transfer_gp_history(m_t1_d, h_t1, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t1_cand_vals = [t1_cand["transferred_history_dict"][(10, g)] for g in range(1, 5)]
    t1_leg_vals = [t1_leg[(10, g)] for g in range(1, 5)]
    t1_cand_err = max(abs(v - 12.5) for v in t1_cand_vals)
    t1_leg_err = max(abs(v - 12.5) for v in t1_leg_vals)

    # T2: 4-GP linear donor quad -> off-centroid receiver tri
    m_t2_d = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (2.0, 2.0), 4: (0.0, 2.0)}, "quads": {1: [1, 2, 3, 4]}, "tris": {}}
    h_fn = lambda x, y: 1.5 + 4.0 * x + 6.0 * y
    h_t2 = {}
    for gi, (xi, eta) in enumerate(QUAD_GP_LOCAL, start=1):
        N = quad_nodal_shape_functions(xi, eta)
        gx = sum(N[i] * m_t2_d["nodes"][i + 1][0] for i in range(4))
        gy = sum(N[i] * m_t2_d["nodes"][i + 1][1] for i in range(4))
        h_t2[(1, gi)] = h_fn(gx, gy)
    m_t2_r = {"nodes": {1: (1.2, 1.3), 2: (1.8, 1.3), 3: (1.5, 1.9)}, "quads": {}, "tris": {20: [1, 2, 3]}}
    rx_c = (1.2 + 1.8 + 1.5) / 3.0
    ry_c = (1.3 + 1.3 + 1.9) / 3.0
    t2_exact = h_fn(rx_c, ry_c)
    t2_cand = run_candidate_isoparametric_gp_transfer(m_t2_d, h_t2, m_t2_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t2_leg = c3_orch.transfer_gp_history(m_t2_d, h_t2, m_t2_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t2_cand_val = t2_cand["transferred_history_dict"][(20, 1)]
    t2_leg_val = t2_leg[(20, 1)]

    # T3: Tri -> Tri congruent + shifted
    m_t3_r_same = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    m_t3_r_shift = {"nodes": {1: (0.1, 0.1), 2: (0.9, 0.1), 3: (0.1, 0.9)}, "quads": {}, "tris": {30: [1, 2, 3]}}
    t3_same = run_candidate_isoparametric_gp_transfer(m_t1_d, h_t1, m_t3_r_same, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t3_shift = run_candidate_isoparametric_gp_transfer(m_t1_d, h_t1, m_t3_r_shift, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    t3_leg = c3_orch.transfer_gp_history(m_t1_d, h_t1, m_t3_r_shift, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)

    # T4: Slit flank separation across y=70.0, x<=10.0
    m_t4_d = {
        "nodes": {
            1: (0.0, 70.0), 2: (5.0, 70.0), 3: (5.0, 71.0), 4: (0.0, 71.0),
            5: (0.0, 69.0), 6: (5.0, 69.0), 7: (5.0, 70.0), 8: (0.0, 70.0),
        },
        "quads": {},
        "tris": {1: [1, 2, 3], 2: [1, 3, 4], 3: [5, 6, 7], 4: [5, 7, 8]},
    }
    h_t4 = {(1, 1): 20.0, (2, 1): 20.0, (3, 1): 0.5, (4, 1): 0.5}
    m_t4_r = {
        "nodes": {
            1: (0.5, 70.0), 2: (2.5, 70.0), 3: (2.5, 70.8), 4: (0.5, 70.8),
            5: (0.5, 69.2), 6: (2.5, 69.2), 7: (2.5, 70.0), 8: (0.5, 70.0),
            9: (2.5, 70.0), 10: (4.5, 70.0), 11: (3.5, 70.6),
            12: (2.5, 70.0), 13: (4.5, 70.0), 14: (3.5, 69.4),
        },
        "quads": {10: [1, 2, 3, 4], 11: [5, 6, 7, 8]},
        "tris": {12: [9, 10, 11], 13: [12, 13, 14]},
        "coincident_slit_pairs": [(7, 2), (8, 1)],
    }
    t4_cand = run_candidate_isoparametric_gp_transfer(m_t4_d, h_t4, m_t4_r, slit_y=70.0, slit_a0=10.0, bin_size=1.0)
    t4_upper_vals = [t4_cand["transferred_history_dict"][(10, g)] for g in range(1, 5)] + [t4_cand["transferred_history_dict"][(12, 1)]]
    t4_lower_vals = [t4_cand["transferred_history_dict"][(11, g)] for g in range(1, 5)] + [t4_cand["transferred_history_dict"][(13, 1)]]
    t4_max_leakage = max([abs(v - 20.0) for v in t4_upper_vals] + [abs(v - 0.5) for v in t4_lower_vals])

    # T5: Missing key fail-closed & out-of-bbox fallback
    t5_missing_raises_cand = False
    try:
        run_candidate_isoparametric_gp_transfer(m_t1_d, {}, m_t3_r_same, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    except KeyError:
        t5_missing_raises_cand = True

    t5_missing_quad_raises_raw = False
    try:
        transfer_isoparametric_gp_history(m_t1_d, {}, m_t1_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    except KeyError:
        t5_missing_quad_raises_raw = True

    t5_missing_tri_raw_silent = transfer_isoparametric_gp_history(
        m_t1_d, {}, m_t3_r_same, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0
    )["transferred_history_dict"][(1, 1)]

    m_t5_d = {"nodes": {1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0)}, "quads": {1: [1, 2, 3, 4]}, "tris": {}}
    h_t5 = {(1, 1): 4.0, (1, 2): 8.0, (1, 3): 8.0, (1, 4): 4.0}
    m_t5_r = {
        "nodes": {
            1: (1.01, 70.1), 2: (1.02, 70.1), 3: (1.02, 70.9), 4: (1.01, 70.9),
            5: (1.02, 70.2), 6: (1.06, 70.2), 7: (1.04, 70.8),
        },
        "quads": {10: [1, 2, 3, 4]},
        "tris": {11: [5, 6, 7]},
    }
    t5_fb_cand = run_candidate_isoparametric_gp_transfer(m_t5_d, h_t5, m_t5_r, slit_y=70.0, slit_a0=0.5, bin_size=0.5)
    t5_fb_leg = c3_orch.transfer_gp_history(m_t5_d, h_t5, m_t5_r, slit_y=70.0, slit_a0=0.5, bin_size=0.5)

    # T6: Convex clamp bounds & frozen UEL hashes
    h_t6_donor = {(1, 1): 0.0, (1, 2): 10.0, (1, 3): 0.0, (1, 4): 0.0}
    m_t6_r = {
        "nodes": {
            1: (0.85, 70.02), 2: (0.98, 70.02), 3: (0.98, 70.15), 4: (0.85, 70.15),
            5: (0.02, 70.02), 6: (0.12, 70.02), 7: (0.05, 70.12),
        },
        "quads": {10: [1, 2, 3, 4]},
        "tris": {11: [5, 6, 7]},
    }
    t6_cand = run_candidate_isoparametric_gp_transfer(m_t5_d, h_t6_donor, m_t6_r, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5)
    t6_vals = list(t6_cand["transferred_history_dict"].values())
    uel_case3_committed_sha = sha256_file(COMMITTED_FROZEN_UEL_CASE3_PATH)
    uel_171_r12_committed_sha = sha256_file(COMMITTED_FROZEN_UEL_171_R12_PATH)
    uel_root_sha = sha256_file(REPO_ROOT / "models" / "pandey_kumar_mode1" / "f42_mixed_uel.for")
    uel_290_local_sha = sha256_file(OPTIONAL_LOCAL_UEL_290_PATH) if OPTIONAL_LOCAL_UEL_290_PATH.is_file() else None
    uel_290_local_ok = (uel_290_local_sha is None) or (uel_290_local_sha == FROZEN_UEL_290_SHA)

    return {
        "T1_tri_to_quad": {
            "passed": bool(t1_cand_err <= 1e-14 and abs(t1_leg_vals[0] - 12.5 / 3.0) <= 1e-12),
            "expected_h_mpa": 12.5,
            "candidate_max_abs_err_mpa": t1_cand_err,
            "legacy_values_mpa": t1_leg_vals,
            "legacy_max_abs_err_mpa": t1_leg_err,
        },
        "T2_quad_to_tri": {
            "passed": bool(abs(t2_cand_val - t2_exact) <= 1e-12 and abs(t2_leg_val - t2_exact) > 1.0),
            "exact_h_mpa": t2_exact,
            "candidate_h_mpa": t2_cand_val,
            "candidate_abs_err_mpa": abs(t2_cand_val - t2_exact),
            "legacy_unweighted_mean_h_mpa": t2_leg_val,
            "legacy_abs_err_mpa": abs(t2_leg_val - t2_exact),
        },
        "T3_tri_to_tri": {
            "passed": bool(
                abs(t3_same["transferred_history_dict"][(1, 1)] - 12.5) <= 1e-14
                and abs(t3_shift["transferred_history_dict"][(30, 1)] - 12.5) <= 1e-14
                and abs(t3_leg[(30, 1)] - 12.5 / 3.0) <= 1e-12
            ),
            "same_mesh_err_mpa": abs(t3_same["transferred_history_dict"][(1, 1)] - 12.5),
            "shifted_mesh_cand_err_mpa": abs(t3_shift["transferred_history_dict"][(30, 1)] - 12.5),
            "shifted_mesh_legacy_h_mpa": t3_leg[(30, 1)],
        },
        "T4_slit_flank_separation": {
            "passed": bool(t4_max_leakage <= 1e-14),
            "max_cross_flank_err_mpa": t4_max_leakage,
        },
        "T5_missing_and_out_of_domain_fail_closed": {
            "passed": bool(
                t5_missing_raises_cand
                and t5_missing_quad_raises_raw
                and t5_fb_cand["quad_fallback_count"] > 0
                and t5_fb_cand["tri_fallback_count"] > 0
                and all(v > 0.0 for v in t5_fb_cand["transferred_history_dict"].values())
                and all(v == 0.0 for v in t5_fb_leg.values())
            ),
            "candidate_missing_tri_key_raises": t5_missing_raises_cand,
            "raw_isoparametric_missing_quad_tri_raises": t5_missing_quad_raises_raw,
            "raw_isoparametric_l621_missing_tri_tri_silent_return": t5_missing_tri_raw_silent,
            "out_of_bbox_quad_fallback_count": t5_fb_cand["quad_fallback_count"],
            "out_of_bbox_tri_fallback_count": t5_fb_cand["tri_fallback_count"],
            "out_of_bbox_legacy_returns_zero": all(v == 0.0 for v in t5_fb_leg.values()),
        },
        "T6_frozen_physics_and_bounds": {
            "passed": bool(
                min(t6_vals) >= 0.0
                and max(t6_vals) <= 10.0 + 1e-14
                and uel_case3_committed_sha == FROZEN_UEL_290_SHA
                and uel_171_r12_committed_sha == FROZEN_UEL_290_SHA
                and uel_root_sha == FROZEN_UEL_ROOT_SHA
                and uel_290_local_ok
            ),
            "min_h_mpa": float(min(t6_vals)),
            "max_h_mpa": float(max(t6_vals)),
            "uel_case3_committed_sha256": uel_case3_committed_sha,
            "uel_171_r12_committed_sha256": uel_171_r12_committed_sha,
            "uel_root_sha256": uel_root_sha,
            "uel_290_local_optional_sha256": uel_290_local_sha,
            "uel_290_git_tracking_status": "UNTRACKED_LOCAL_ONLY (GAP-TRI-09)",
        },
    }


def run_stage_b_transition(
    name: str,
    donor_inp: Path,
    donor_state: Path,
    recv_inp: Path,
    bin_size: float,
    slit_y: float = 70.0,
    slit_a0: float = 10.0,
    compare_recv_inp_ic: bool = False,
    local_ic_inp_optional: Optional[Path] = None,
) -> Dict[str, Any]:
    """Run offline legacy-vs-candidate transfer comparison on one mixed-mesh transition."""
    print(f"  [Stage B] Running {name} (bin_size={bin_size})...", flush=True)
    d_mesh = parse_inp_with_ic(donor_inp)
    r_mesh = parse_inp_with_ic(recv_inp)
    d_st = json.loads(donor_state.read_text(encoding="utf-8"))
    d_d_norm, d_h_norm = normalize_donor_fields(d_st["d_nodal"], d_st["h_gp"])

    d_mesh["coincident_slit_pairs"] = detect_coincident_slit_pairs(d_mesh, slit_y, slit_a0)
    r_mesh["coincident_slit_pairs"] = detect_coincident_slit_pairs(r_mesh, slit_y, slit_a0)

    # Legacy c3_orch.transfer_gp_history + transfer_nodal_fields
    _, recip_d_map = c3_orch.transfer_nodal_fields(
        d_mesh, d_st["u_nodal"], d_st["d_nodal"], r_mesh, slit_y=slit_y, slit_a0=slit_a0, bin_size=bin_size
    )
    leg_h_dict = c3_orch.transfer_gp_history(
        d_mesh, d_st["h_gp"], r_mesh, limiter_mode="convex_clamp", slit_y=slit_y, slit_a0=slit_a0, bin_size=bin_size
    )
    cand_res = run_candidate_isoparametric_gp_transfer(
        d_mesh, d_h_norm, r_mesh, limiter_mode="convex_clamp", slit_y=slit_y, slit_a0=slit_a0, bin_size=bin_size, audit_hosts=True
    )
    cand_h_dict = cand_res["transferred_history_dict"]
    quad_host_types = cand_res["quad_host_types"]
    tri_host_types = cand_res["tri_host_types"]

    r_nodes = r_mesh["nodes"]
    d_nodes = d_mesh["nodes"]
    r_quads = r_mesh["quads"]
    r_tris = r_mesh["tris"]

    # Gather arrays per family
    q_cand, q_leg, q_w = [], [], []
    q_trihost_cand, q_trihost_leg = [], []
    q_quadhost_cand, q_quadhost_leg = [], []
    for eid in sorted(r_quads.keys()):
        area = poly_area([r_nodes[n] for n in r_quads[eid]])
        for gp_i in range(1, 5):
            vc = cand_h_dict[(eid, gp_i)]
            vl = leg_h_dict[(eid, gp_i)]
            q_cand.append(vc)
            q_leg.append(vl)
            q_w.append(0.25 * area)
            ht = quad_host_types.get((eid, gp_i), 0)
            if ht == 3:
                q_trihost_cand.append(vc)
                q_trihost_leg.append(vl)
            elif ht == 4:
                q_quadhost_cand.append(vc)
                q_quadhost_leg.append(vl)

    t_cand, t_leg, t_w = [], [], []
    t_trihost_cand, t_trihost_leg = [], []
    t_quadhost_cand, t_quadhost_leg = [], []
    for eid in sorted(r_tris.keys()):
        area = poly_area([r_nodes[n] for n in r_tris[eid]])
        vc = cand_h_dict[(eid, 1)]
        vl = leg_h_dict[(eid, 1)]
        t_cand.append(vc)
        t_leg.append(vl)
        t_w.append(area)
        ht = tri_host_types.get(eid, 0)
        if ht == 3:
            t_trihost_cand.append(vc)
            t_trihost_leg.append(vl)
        elif ht == 4:
            t_quadhost_cand.append(vc)
            t_quadhost_leg.append(vl)

    q_cand_a = np.asarray(q_cand, dtype=np.float64)
    q_leg_a = np.asarray(q_leg, dtype=np.float64)
    q_w_a = np.asarray(q_w, dtype=np.float64)
    t_cand_a = np.asarray(t_cand, dtype=np.float64)
    t_leg_a = np.asarray(t_leg, dtype=np.float64)
    t_w_a = np.asarray(t_w, dtype=np.float64)

    all_cand_a = np.concatenate([q_cand_a, t_cand_a])
    all_leg_a = np.concatenate([q_leg_a, t_leg_a])

    # Donor integrals
    d_quad_int = 0.0
    for eid, conn in d_mesh["quads"].items():
        area = poly_area([d_nodes[n] for n in conn])
        d_quad_int += area * (sum(d_h_norm[(eid, k)] for k in range(1, 5)) / 4.0)
    d_tri_int = 0.0
    for eid, conn in d_mesh["tris"].items():
        area = poly_area([d_nodes[n] for n in conn])
        tkey = (eid, 1) if (eid, 1) in d_h_norm else (eid, 0)
        d_tri_int += area * d_h_norm[tkey]
    d_tot_int = d_quad_int + d_tri_int

    cand_quad_int = float(np.sum(q_w_a * q_cand_a))
    cand_tri_int = float(np.sum(t_w_a * t_cand_a))
    cand_tot_int = cand_quad_int + cand_tri_int

    leg_quad_int = float(np.sum(q_w_a * q_leg_a))
    leg_tri_int = float(np.sum(t_w_a * t_leg_a))
    leg_tot_int = leg_quad_int + leg_tri_int

    # Determine material props from receiver (or donor)
    props = r_mesh.get("uel_props") or d_mesh.get("uel_props") or {"l0": 0.285, "gc": 0.00228, "E": 210.0, "nu": 0.3, "k": 1e-7}
    efrac_d_init = compute_initial_efrac_from_nodal_d(r_mesh, recip_d_map, float(props["gc"]), float(props["l0"]))

    # Optional comparison vs actual historical *INITIAL CONDITIONS, TYPE=SOLUTION
    ic_check: Optional[Dict[str, Any]] = None
    ic_path_used = recv_inp if (compare_recv_inp_ic and len(r_mesh["ic_svars"]) > 0) else None
    ic_provenance = "committed_repo_inp"
    if ic_path_used is None and local_ic_inp_optional is not None and local_ic_inp_optional.is_file():
        ic_path_used = local_ic_inp_optional
        ic_provenance = "local_only_not_committed_to_git"
    if ic_path_used is not None:
        ic_mesh = r_mesh if ic_path_used == recv_inp else parse_inp_with_ic(ic_path_used)
        ic_svars = ic_mesh["ic_svars"]
        ic_q, q_c_ref, q_l_ref = [], [], []
        for eid in sorted(r_quads.keys()):
            sv = ic_svars[eid]
            for gp_i in range(4):
                ic_q.append(sv[8 + gp_i])
                q_c_ref.append(cand_h_dict[(eid, gp_i + 1)])
                q_l_ref.append(leg_h_dict[(eid, gp_i + 1)])
        ic_t, t_c_ref, t_l_ref = [], [], []
        for eid in sorted(r_tris.keys()):
            sv = ic_svars[eid]
            ic_t.append(sv[6])
            t_c_ref.append(cand_h_dict[(eid, 1)])
            t_l_ref.append(leg_h_dict[(eid, 1)])
        ic_q_a = np.asarray(ic_q, dtype=np.float64)
        ic_t_a = np.asarray(ic_t, dtype=np.float64)
        ic_check = {
            "source_file": str(ic_path_used.relative_to(REPO_ROOT)).replace("\\", "/") if ic_path_used.is_relative_to(REPO_ROOT) else str(ic_path_used),
            "provenance": ic_provenance,
            "sha256": sha256_file(ic_path_used),
            "quad_ic_vs_candidate_max_mpa": float(np.max(np.abs(ic_q_a - np.asarray(q_c_ref)))),
            "quad_ic_vs_legacy_max_mpa": float(np.max(np.abs(ic_q_a - np.asarray(q_l_ref)))),
            "tri_ic_vs_candidate_max_mpa": float(np.max(np.abs(ic_t_a - np.asarray(t_c_ref)))),
            "tri_ic_vs_legacy_max_mpa": float(np.max(np.abs(ic_t_a - np.asarray(t_l_ref)))),
        }

    return {
        "transition": name,
        "causal_cutoff": {
            "donor_state_file": str(donor_state.relative_to(REPO_ROOT)).replace("\\", "/"),
            "donor_state_sha256": sha256_file(donor_state),
            "donor_inp_sha256": sha256_file(donor_inp),
            "recv_inp_sha256": sha256_file(recv_inp),
            "donor_terminal_u2_mm": d_st.get("terminal_u2"),
            "uses_future_frames": False,
        },
        "uel_props": props,
        "mesh_counts": {
            "donor_quads": len(d_mesh["quads"]),
            "donor_tris": len(d_mesh["tris"]),
            "recv_quads": len(r_quads),
            "recv_tris": len(r_tris),
            "recv_tri_pct": (100.0 * len(r_tris) / (len(r_quads) + len(r_tris))),
            "n_quad_gps": int(q_cand_a.size),
            "n_tri_gps": int(t_cand_a.size),
            "n_total_gps": int(all_cand_a.size),
        },
        "coverage_and_bounds": {
            "candidate_gp_coverage_pct": cand_res["gp_coverage_pct"],
            "candidate_quad_fallback_count": cand_res["quad_fallback_count"],
            "candidate_tri_fallback_count": cand_res["tri_fallback_count"],
            "candidate_uncontained_gps_count": cand_res["uncontained_gps_count"],
            "candidate_unmatched_gps_count": cand_res["unmatched_gps_count"],
            "candidate_extrapolation_count": cand_res["extrapolation_count"],
            "candidate_clamped_count": cand_res["clamped_count"],
            "candidate_negative_prevented_count": cand_res["negative_prevented_count"],
            "candidate_min_h_mpa": float(np.min(all_cand_a)),
            "candidate_max_h_mpa": float(np.max(all_cand_a)),
            "donor_max_h_mpa": float(max(d_h_norm.values())),
        },
        "per_family_divergence_cand_vs_legacy": {
            "all_gps": _divergence_stats(all_cand_a, all_leg_a),
            "receiver_quads_all": _divergence_stats(q_cand_a, q_leg_a),
            "receiver_quads_from_donor_tris_H1_over_3": _divergence_stats(
                np.asarray(q_trihost_cand, dtype=np.float64),
                np.asarray(q_trihost_leg, dtype=np.float64),
            ),
            "receiver_quads_from_donor_quads": _divergence_stats(
                np.asarray(q_quadhost_cand, dtype=np.float64),
                np.asarray(q_quadhost_leg, dtype=np.float64),
            ),
            "receiver_tris_all": _divergence_stats(t_cand_a, t_leg_a),
            "receiver_tris_from_donor_tris_H1_over_3": _divergence_stats(
                np.asarray(t_trihost_cand, dtype=np.float64),
                np.asarray(t_trihost_leg, dtype=np.float64),
            ),
            "receiver_tris_from_donor_quads_mean_vs_bilinear": _divergence_stats(
                np.asarray(t_quadhost_cand, dtype=np.float64),
                np.asarray(t_quadhost_leg, dtype=np.float64),
            ),
        },
        "reconstructed_domain_integrals": {
            "donor_int_h_total_kN": d_tot_int,
            "donor_int_h_quads_kN": d_quad_int,
            "donor_int_h_tris_kN": d_tri_int,
            "legacy_int_h_total_kN": leg_tot_int,
            "legacy_int_h_quads_kN": leg_quad_int,
            "legacy_int_h_tris_kN": leg_tri_int,
            "legacy_vs_donor_int_h_delta_pct": ((leg_tot_int - d_tot_int) / d_tot_int) * 100.0,
            "candidate_int_h_total_kN": cand_tot_int,
            "candidate_int_h_quads_kN": cand_quad_int,
            "candidate_int_h_tris_kN": cand_tri_int,
            "candidate_vs_donor_int_h_delta_pct": ((cand_tot_int - d_tot_int) / d_tot_int) * 100.0,
            "candidate_vs_legacy_int_h_tri_delta_pct": ((cand_tri_int - leg_tri_int) / leg_tri_int) * 100.0 if leg_tri_int > 0 else 0.0,
            "reconstructed_initial_efrac_from_d_kNmm": efrac_d_init,
        },
        "historical_inp_ic_comparison": ic_check,
    }


def verify_package171_r12_bitwise() -> Dict[str, Any]:
    """Verify Package 171 R12 pure-quad transfer produces bitwise-identical initial_conditions_solution.inc."""
    pkg_r11_dir = REPO_ROOT / "models" / "pandey_kumar_mode1" / "171_c6_package171_r11_c3_0_adaptive_reequilibration"
    pkg_r12_dir = REPO_ROOT / "models" / "pandey_kumar_mode1" / "171_c6_package171_r12_c3_0_adaptive_reequilibration"
    c5_inp = REPO_ROOT / "models" / "pandey_kumar_mode1" / "172_c5_same_mesh_old_control" / "P172_MECHANICAL_DC.inp"
    c6_inp = pkg_r11_dir / "P171_MECHANICAL_DC.inp"
    cp03_path = REPO_ROOT / "models" / "pandey_kumar_mode1" / "167_c5_package167_r3_c2_2_continuation" / "evidence" / "1419566.mmaster02" / "converged_checkpoint_03.json"
    inc_path = pkg_r12_dir / "initial_conditions_solution.inc"
    manifest_path = pkg_r12_dir / "PACKAGE_MANIFEST.json"
    uel_path = pkg_r12_dir / "f42_mixed_uel.for"

    m_c5 = Mesh2D.from_inp(c5_inp, name="C5_Donor", max_physical_node=13278)
    m_c6 = Mesh2D.from_inp(c6_inp, name="C6_Receiver", max_physical_node=15559)
    cp03 = json.loads(cp03_path.read_text(encoding="utf-8"))
    donor_history = {(int(r[0]), int(r[1])): float(r[2]) for r in cp03["history"]}

    res = transfer_isoparametric_gp_history(
        donor_mesh={"nodes": m_c5.nodes, "elements": m_c5.elements},
        donor_history_dict=donor_history,
        receiver_mesh={
            "nodes": m_c6.nodes,
            "elements": m_c6.elements,
            "coincident_slit_pairs": [(p[0], p[1]) for p in m_c6.seam_pairs],
        },
        limiter_mode="convex_clamp",
        slit_y=0.050,
        slit_a0=0.040,
        bin_size=0.005,
    )
    rebuilt_inc_bytes = format_solution_inc(res["transferred_history"]).encode("utf-8")
    rebuilt_sha = sha256_bytes(rebuilt_inc_bytes)
    on_disk_sha = sha256_file(inc_path)

    return {
        "c5_donor_elements": len(m_c5.elements),
        "c6_receiver_elements": len(m_c6.elements),
        "triangle_elements_count": 0,
        "cp03_sha256": sha256_file(cp03_path),
        "package_manifest_sha256": sha256_file(manifest_path),
        "package_uel_sha256": sha256_file(uel_path),
        "expected_inc_sha256": PKG171_R12_INC_SHA,
        "on_disk_inc_sha256": on_disk_sha,
        "in_memory_rebuilt_inc_sha256": rebuilt_sha,
        "bitwise_identical": bool(rebuilt_sha == on_disk_sha == PKG171_R12_INC_SHA),
        "extrapolation_count": int(res["extrapolation_count"]),
        "clamped_count": int(res["clamped_count"]),
        "negative_prevented_count": int(res["negative_prevented_count"]),
        "exceptional_mapping_count": int(res["exceptional_mapping_count"]),
    }


def verify_case125_isolation() -> Dict[str, Any]:
    """Verify Case 1/2/5 orchestrators are isolated from transfer_gp_history and unchanged."""
    targets = [
        ("case1_291", REPO_ROOT / "models" / "pandey_kumar_mode1" / "291_method_c_case1" / "case1_single_job_orchestrator.py", "5EE59E772B1B0FC7F28752A422AA8209467F24E9CF0866C36C00D1E0C1557D7B"),
        ("case2_292", REPO_ROOT / "models" / "pandey_kumar_mode1" / "292_method_c_case2" / "case2_single_job_orchestrator.py", "22141D5684F93BF01422463AC452755F4CE0F3D902D83664773676393873CF8F"),
        ("case2_cost", REPO_ROOT / "models" / "computational_cost_analysis" / "case2" / "method_c" / "case2_single_job_orchestrator.py", "A060C9DE169DB0C179050769CE6A75F5DE63B62B29CB688B92715E7B0C8EC06D"),
        ("case5_cost", REPO_ROOT / "models" / "computational_cost_analysis" / "case5" / "method_c" / "case5_single_job_orchestrator.py", "C55FC4F62B7C0B23FA8ECCF0A814B9D45FD24AB9A9EC937493C011AB4A8A7C24"),
    ]
    rows = []
    all_isolated = True
    for label, path, expected_sha in targets:
        text = path.read_text(encoding="utf-8")
        actual_sha = sha256_file(path)
        tree = ast.parse(text, filename=str(path))
        fn_defs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        names_used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        attrs_used = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        tgp_refs = int("transfer_gp_history" in text)
        iso_refs = int("isoparametric_gp_transfer" in text)
        has_tsf = "transfer_state_fields" in fn_defs
        has_tri_coords = "compute_tri_gp_coords" in fn_defs or "compute_tri_gp_coords" in names_used or "compute_tri_gp_coords" in attrs_used
        ok = (actual_sha == expected_sha) and (tgp_refs == 0) and (iso_refs == 0) and has_tsf and has_tri_coords
        if not ok:
            all_isolated = False
        rows.append({
            "label": label,
            "path": str(path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "expected_sha256": expected_sha,
            "actual_sha256": actual_sha,
            "sha_match": actual_sha == expected_sha,
            "transfer_gp_history_occurrences": tgp_refs,
            "isoparametric_gp_transfer_occurrences": iso_refs,
            "defines_transfer_state_fields": has_tsf,
            "uses_compute_tri_gp_coords": has_tri_coords,
            "isolated": ok,
        })
    return {"all_isolated": all_isolated, "orchestrators": rows}


def run_all_stage_ab() -> Dict[str, Any]:
    p1b = CASE3_DIR / "phase1b_wake_preserving_validation"
    p1d = CASE3_DIR / "phase1d_hold_force_investigation"
    full = CASE3_DIR / "local_windows_full_run"
    local_p1b_dir = Path(r"D:\mc3_local\validation_phase1b")

    stage_a = run_stage_a_synthetic_checks()
    print("[Stage A] Synthetic T1-T6 complete.", flush=True)

    transitions = [
        run_stage_b_transition(
            name="JOB3 (1424778) -> JOB4 (1424780)",
            donor_inp=CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE2_REFINED_JOB3.inp",
            donor_state=CASE3_DIR / "donor_case3_cycle2_state.json",
            recv_inp=CASE3_DIR / "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4.inp",
            bin_size=0.4,
            compare_recv_inp_ic=True,
        ),
        run_stage_b_transition(
            name="phase1b C48 -> C49",
            donor_inp=p1d / "PK_METHOD_C_CASE3_CYCLE48_PHYS.inp",
            donor_state=full / "PK_METHOD_C_CASE3_CYCLE48_state.json",
            recv_inp=p1b / "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
            bin_size=0.4,
            local_ic_inp_optional=local_p1b_dir / "PK_METHOD_C_CASE3_CYCLE49.inp",
        ),
        run_stage_b_transition(
            name="phase1b C49 -> C50",
            donor_inp=p1b / "PK_METHOD_C_CASE3_CYCLE49_PHYS.inp",
            donor_state=p1b / "PK_METHOD_C_CASE3_CYCLE49_state.json",
            recv_inp=p1b / "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp",
            bin_size=0.4,
            local_ic_inp_optional=local_p1b_dir / "PK_METHOD_C_CASE3_CYCLE50.inp",
        ),
        run_stage_b_transition(
            name="phase1b C50 -> C51",
            donor_inp=p1b / "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp",
            donor_state=p1b / "PK_METHOD_C_CASE3_CYCLE50_state.json",
            recv_inp=p1b / "PK_METHOD_C_CASE3_CYCLE51_PHYS.inp",
            bin_size=0.4,
            local_ic_inp_optional=local_p1b_dir / "PK_METHOD_C_CASE3_CYCLE51.inp",
        ),
        run_stage_b_transition(
            name="phase1b C51 -> C52",
            donor_inp=p1b / "PK_METHOD_C_CASE3_CYCLE51_PHYS.inp",
            donor_state=p1b / "PK_METHOD_C_CASE3_CYCLE51_state.json",
            recv_inp=p1b / "PK_METHOD_C_CASE3_CYCLE52_PHYS.inp",
            bin_size=0.4,
            local_ic_inp_optional=local_p1b_dir / "PK_METHOD_C_CASE3_CYCLE52.inp",
        ),
    ]
    print("[Stage B] Mixed-mesh transitions complete.", flush=True)

    pkg171 = verify_package171_r12_bitwise()
    print("[Stage B] Package 171 R12 bitwise check complete.", flush=True)
    case125 = verify_case125_isolation()
    print("[Stage B] Case 1/2/5 isolation check complete.", flush=True)

    source_hashes = {
        "frozen_uel_case3_committed": {
            "path": "models/computational_cost_analysis/case3/method_c/f42_mixed_uel.for",
            "sha256": sha256_file(COMMITTED_FROZEN_UEL_CASE3_PATH),
        },
        "frozen_uel_171_r12_committed": {
            "path": "models/pandey_kumar_mode1/171_c6_package171_r12_c3_0_adaptive_reequilibration/f42_mixed_uel.for",
            "sha256": sha256_file(COMMITTED_FROZEN_UEL_171_R12_PATH),
        },
        "frozen_uel_290_gap_tri_09": {
            "path": "models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for",
            "git_tracking_status": "UNTRACKED_LOCAL_ONLY (GAP-TRI-09; absent from committed repo history, verified identical to committed copies when present locally)",
            "local_optional_sha256": sha256_file(OPTIONAL_LOCAL_UEL_290_PATH) if OPTIONAL_LOCAL_UEL_290_PATH.is_file() else None,
        },
        "frozen_uel_root": {"path": "models/pandey_kumar_mode1/f42_mixed_uel.for", "sha256": sha256_file(REPO_ROOT / "models" / "pandey_kumar_mode1" / "f42_mixed_uel.for")},
        "spatial_mesh_reader_committed_gap_tri_08": {
            "path": "scripts/state_transfer/c3_int_to_c4_spatial_mapping.py",
            "sha256": sha256_file(REPO_ROOT / "scripts" / "state_transfer" / "c3_int_to_c4_spatial_mapping.py"),
            "note": "GAP-TRI-08 clean-checkout replacement for untracked c4_to_c5_spatial_mapping.py; identical Mesh2D nodes/elements/seam_pairs on C5 and C6.",
        },
        "isoparametric_gp_transfer": {"path": "scripts/state_transfer/isoparametric_gp_transfer.py", "sha256": sha256_file(REPO_ROOT / "scripts" / "state_transfer" / "isoparametric_gp_transfer.py")},
        "build_package171_r12": {"path": "scripts/state_transfer/build_package171_r12.py", "sha256": sha256_file(REPO_ROOT / "scripts" / "state_transfer" / "build_package171_r12.py")},
        "c3_orch_290": {"path": "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py", "sha256": sha256_file(CASE3_DIR / "case3_single_job_orchestrator.py")},
        "c3_orch_scripts_remeshing": {"path": "scripts/remeshing/case3_single_job_orchestrator.py", "sha256": sha256_file(REPO_ROOT / "scripts" / "remeshing" / "case3_single_job_orchestrator.py")},
        "c3_orch_290_rerun": {"path": "models/pandey_kumar_mode1/290_method_c_case3_rerun/case3_single_job_orchestrator.py", "sha256": sha256_file(REPO_ROOT / "models" / "pandey_kumar_mode1" / "290_method_c_case3_rerun" / "case3_single_job_orchestrator.py")},
        "c3_orch_cost_case3": {"path": "models/computational_cost_analysis/case3/method_c/case3_single_job_orchestrator.py", "sha256": sha256_file(REPO_ROOT / "models" / "computational_cost_analysis" / "case3" / "method_c" / "case3_single_job_orchestrator.py")},
        "benchmark_binned_gp_transfer_gap_tri_01": {
            "path": "scripts/hpc/benchmark_binned_gp_transfer.py",
            "git_tracking_status": "UNTRACKED_LOCAL_ONLY (GAP-TRI-01; absent from committed repo history, not used as committed provenance)",
        },
    }

    return {
        "audit_id": "METHOD-C-TRIANGLE-GP-STAGE-AB-20261206",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "governance": {
            "hpc_submissions": 0,
            "uel_edits": 0,
            "shared_engine_edits": 0,
            "orchestrator_edits": 0,
            "stage_c_executed": False,
            "causal_evidence_status": "PLANNED (Stage A-B offline only; downstream Step-1-Hold solver check deferred to Stage C pending independent review)",
        },
        "source_hashes": source_hashes,
        "stage_a_synthetic_t1_t6": stage_a,
        "stage_b_mixed_mesh_transitions": transitions,
        "stage_b_package171_r12_bitwise": pkg171,
        "stage_b_case125_isolation": case125,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT_JSON)
    args = parser.parse_args()

    result = run_all_stage_ab()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
