#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Isolated Transfer-Fix Candidate: GAP-TG-06 + H := max(H_transferred, POS_M_receiver)
====================================================================================
Research task: Method C state-transfer remediation candidate (isolated offline artifact).
Does NOT modify live case3_single_job_orchestrator.py, isoparametric_gp_transfer.py,
or frozen UEL source files (f42_mixed_uel_committed_obstacle_exp_v5_r1.for).

Addresses:
1. GAP-TG-06 defects:
   - Removes spurious /3 divisor on 1-GP triangular donor history values
     (used both in Case 3 orchestrator and unguarded tri reads).
   - Replaces unweighted 4-GP quad average on triangular receivers with true
     inverse-isoparametric mapping (xi, eta) + bilinear M_k(xi, eta) + convex_clamp.
   - Removes premature bbox clipping in host fallback search so boundary GPs can
     resolve nearest same-flank host elements within containment_tol_fallback.
   - Fails closed with KeyError / ValueError on missing, non-finite, negative, or
     unresolved donor history rather than silently substituting 0.0.
   - Preserves FIX-13 slit-flank separation (y >= slit_y vs y < slit_y for gx <= slit_a0).

2. Thermodynamic driving-force consistency correction:
   - Computes receiver POS_M(eps_receiver) for both 4-GP Q4 and 1-GP T3 elements
     using the exact plane-strain constitutive split from
     f42_mixed_uel_committed_obstacle_exp_v5_r1.for (C12_0, C33_0, E_POS = max(0, e11+e22)).
   - Enforces H_consistent := max(H_transferred, POS_M_receiver) at every GP.
   - Reports explicit before/after elastic, AT2 fracture, history-integral, and
     total energy accounting across Q4 and T3 elements.
"""

from __future__ import annotations

from collections import defaultdict
import math
from pathlib import Path
import sys
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.state_transfer.isoparametric_gp_transfer import (  # noqa: E402
    Q_GAUSS,
    QUAD_GP_LOCAL,
    inverse_isoparametric_quad,
    point_in_triangle,
    quad_nodal_shape_functions,
    quad_nodal_shape_gradients,
    reconstruct_gp_history,
)

# Canonical benchmark/frozen-UEL defaults (Pandey & Kumar / Case 1 material)
DEFAULT_E_GPA = 210.0
DEFAULT_NU = 0.30
DEFAULT_GC_KN_MM = 0.0027
DEFAULT_L0_MM = 0.0075
DEFAULT_K_RES = 1.0e-7

# Exact 1-GP triangle natural location & weight matching JTYPE=3/4 in f42_mixed_uel
TRI_GP_LOCAL = (1.0 / 3.0, 1.0 / 3.0)
TRI_GP_WEIGHT = 0.5
QUAD_GP_WEIGHT = 1.0


def _normalize_mesh_elements(mesh: Dict[str, Any]) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, List[int]], Dict[int, List[int]]]:
    nodes = mesh["nodes"]
    quads = dict(mesh.get("quads", {}))
    tris = dict(mesh.get("tris", {}))
    if not quads and not tris:
        elems = mesh.get("elements", {})
        quads = {e: list(c) for e, c in elems.items() if len(c) == 4}
        tris = {e: list(c) for e, c in elems.items() if len(c) == 3}
    return nodes, quads, tris


def _build_flank_spatial_index(
    d_nodes: Dict[int, Tuple[float, float]],
    d_all_donor: Dict[int, List[int]],
    slit_y: float,
    bin_size: float,
) -> Tuple[
    Dict[Tuple[int, int], List[Tuple[Any, ...]]],
    List[Tuple[Any, ...]],
    Dict[Tuple[int, int], List[Tuple[Any, ...]]],
    List[Tuple[Any, ...]],
]:
    upper_elems: Dict[int, List[int]] = {}
    lower_elems: Dict[int, List[int]] = {}
    for eid, conn in d_all_donor.items():
        cy = sum(d_nodes[n][1] for n in conn) / float(len(conn))
        if cy >= slit_y - 1e-7:
            upper_elems[eid] = conn
        else:
            lower_elems[eid] = conn

    def _build(elem_dict: Dict[int, List[int]]):
        bboxes: List[Tuple[Any, ...]] = []
        for eid, conn in elem_dict.items():
            xs = [d_nodes[n][0] for n in conn]
            ys = [d_nodes[n][1] for n in conn]
            cx = sum(xs) / float(len(conn))
            cy = sum(ys) / float(len(conn))
            bboxes.append((eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn))
        bins: Dict[Tuple[int, int], List[Tuple[Any, ...]]] = defaultdict(list)
        for item in bboxes:
            _, xmin, xmax, ymin, ymax, _, _, _ = item
            bx0 = int(math.floor(xmin / bin_size))
            bx1 = int(math.ceil(xmax / bin_size))
            by0 = int(math.floor(ymin / bin_size))
            by1 = int(math.ceil(ymax / bin_size))
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    bins[(bx, by)].append(item)
        return bins, bboxes

    bins_u, bboxes_u = _build(upper_elems)
    bins_l, bboxes_l = _build(lower_elems)
    return bins_u, bboxes_u, bins_l, bboxes_l


def _locate_host_donor_element(
    r_eid: int,
    gp_idx: int,
    gx: float,
    gy: float,
    r_conn: Sequence[int],
    d_nodes: Dict[int, Tuple[float, float]],
    bins_upper: Dict[Tuple[int, int], List[Tuple[Any, ...]]],
    bboxes_upper: List[Tuple[Any, ...]],
    bins_lower: Dict[Tuple[int, int], List[Tuple[Any, ...]]],
    bboxes_lower: List[Tuple[Any, ...]],
    upper_slit_nids: set,
    slit_y: float,
    slit_a0: float,
    bin_size: float,
    containment_tol: float,
    fallback_containment_tol: float,
    side_override: Optional[str] = None,
) -> Tuple[int, List[int], float, float, float, bool]:
    """
    Finds the unique host donor element containing (gx, gy), preserving FIX-13
    slit-flank isolation and performing unclipped same-flank fallback search
    when spatial-bin containment misses boundary points.

    side_override: optional 'U' or 'L' flank ownership for a point exactly on the slit line
    (duplicated slit-flank nodes); overrides the geometric y>=slit_y rule.
    """
    at_slit_tip = (
        abs(gx - slit_a0) <= 1e-5
        and abs(gy - slit_y) <= 1e-5
    )
    is_in_slit = (gx <= slit_a0 + 1e-5) and not at_slit_tip
    if is_in_slit:
        if side_override == "U":
            is_upper = True
        elif side_override == "L":
            is_upper = False
        else:
            is_upper = (gy >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
        target_bins_list = [bins_upper if is_upper else bins_lower]
        target_fallback_list = [bboxes_upper if is_upper else bboxes_lower]
    else:
        target_bins_list = [bins_upper, bins_lower]
        target_fallback_list = [bboxes_upper, bboxes_lower]

    bx = int(math.floor(gx / bin_size))
    by = int(math.floor(gy / bin_size))

    candidate_items = []
    seen_eids = set()
    for t_bins in target_bins_list:
        for dbx in (-1, 0, 1):
            for dby in (-1, 0, 1):
                for item in t_bins.get((bx + dbx, by + dby), []):
                    if item[0] not in seen_eids:
                        seen_eids.add(item[0])
                        candidate_items.append(item)

    best_eid: Optional[int] = None
    best_conn: Optional[List[int]] = None
    best_xi, best_eta = 0.0, 0.0
    best_c_dist = float("inf")
    best_center_dist = float("inf")

    for deid, xmin, xmax, ymin, ymax, cx, cy, conn in candidate_items:
        # Loose bbox pre-filter in bin sweep only; true containment comes from inverse map
        if not ((xmin - 1e-4 <= gx <= xmax + 1e-4) and (ymin - 1e-4 <= gy <= ymax + 1e-4)):
            continue
        d_vertices = [d_nodes[n] for n in conn]
        if len(conn) == 4:
            xi_c, eta_c, conv = inverse_isoparametric_quad(d_vertices, gx, gy)
            if not conv:
                continue
            c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
        else:
            _, _, _, c_dist = point_in_triangle(d_vertices, gx, gy)
            xi_c, eta_c = TRI_GP_LOCAL
        center_dist = (gx - cx) ** 2 + (gy - cy) ** 2
        if c_dist <= containment_tol:
            if (c_dist < best_containment_dist_or_inf(best_c_dist) - 1e-12) or (
                abs(c_dist - best_c_dist) <= 1e-12 and center_dist < best_center_dist
            ):
                best_c_dist = c_dist
                best_center_dist = center_dist
                best_eid = deid
                best_conn = conn
                best_xi = xi_c
                best_eta = eta_c

    used_fallback = False
    if best_eid is None:
        used_fallback = True
        # IMPORTANT (GAP-TG-06 fix): NO bbox clipping in fallback search!
        # Only same-flank lists (when is_in_slit) are searched, preserving FIX-13.
        for f_bboxes in target_fallback_list:
            for deid, _xmin, _xmax, _ymin, _ymax, cx, cy, conn in f_bboxes:
                d_vertices = [d_nodes[n] for n in conn]
                if len(conn) == 4:
                    xi_c, eta_c, conv = inverse_isoparametric_quad(d_vertices, gx, gy)
                    if not conv:
                        continue
                    c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                else:
                    _, _, _, c_dist = point_in_triangle(d_vertices, gx, gy)
                    xi_c, eta_c = TRI_GP_LOCAL
                center_dist = (gx - cx) ** 2 + (gy - cy) ** 2
                if (c_dist < best_c_dist - 1e-12) or (
                    abs(c_dist - best_c_dist) <= 1e-12 and center_dist < best_center_dist
                ):
                    best_c_dist = c_dist
                    best_center_dist = center_dist
                    best_eid = deid
                    best_conn = conn
                    best_xi = xi_c
                    best_eta = eta_c

        if best_eid is None or best_c_dist > fallback_containment_tol:
            raise ValueError(
                f"Fail-closed: Unresolved host element for receiver GP ({r_eid}, {gp_idx}) "
                f"at ({gx:.6f}, {gy:.6f}). Min containment dist = {best_c_dist:.6e}"
            )

    assert best_eid is not None and best_conn is not None
    return best_eid, best_conn, best_xi, best_eta, best_c_dist, used_fallback


def best_containment_dist_or_inf(val: float) -> float:
    return val


def _evaluate_host_history(
    donor_history_dict: Dict[Tuple[int, int], float],
    host_eid: int,
    host_conn: Sequence[int],
    xi: float,
    eta: float,
    limiter_mode: str,
    allow_zero_based_tri_key: bool = True,
) -> Tuple[float, Dict[str, Any]]:
    """
    Unified GAP-TG-06 host-history evaluator for BOTH quad and tri receiver points:
      - Triangle donor: strict single-GP read (host_eid, 1) (or (host_eid, 0) fallback if enabled),
        NEVER divides by 3, fails closed on missing/non-finite/negative key.
      - Quad donor: reads (host_eid, 1..4), fails closed on missing/non-finite/negative key,
        clamps (xi, eta) into [-1, 1]^2, evaluates M_k(xi, eta) with limiter_mode.
    """
    if len(host_conn) == 3:
        tri_key = (host_eid, 1)
        if tri_key not in donor_history_dict and allow_zero_based_tri_key and (host_eid, 0) in donor_history_dict:
            tri_key = (host_eid, 0)
        if tri_key not in donor_history_dict:
            raise KeyError(
                f"Fail-closed: Missing donor history value for triangular element {host_eid} "
                f"(checked key (eid, 1){' and (eid, 0)' if allow_zero_based_tri_key else ''})."
            )
        h_val = float(donor_history_dict[tri_key])
        if not math.isfinite(h_val) or h_val < 0.0:
            raise ValueError(f"Fail-closed: Invalid triangular donor history {h_val} at {tri_key}.")
        return h_val, {
            "host_type": "T3",
            "outside_gp_box": False,
            "clamped": False,
            "negative_prevented": False,
            "extrap_dist": 0.0,
        }

    if len(host_conn) != 4:
        raise ValueError(f"Unsupported donor host element {host_eid} with {len(host_conn)} nodes.")

    donor_vals: List[float] = []
    for g in range(1, 5):
        key = (host_eid, g)
        if key not in donor_history_dict:
            raise KeyError(f"Fail-closed: Missing donor history value for quad element {host_eid}, GP {g}.")
        val = float(donor_history_dict[key])
        if not math.isfinite(val) or val < 0.0:
            raise ValueError(f"Fail-closed: Invalid quad donor history {val} at {key}.")
        donor_vals.append(val)

    d_xi = max(-1.0, min(1.0, xi))
    d_eta = max(-1.0, min(1.0, eta))
    is_outside = (abs(d_xi) > Q_GAUSS + 1e-9) or (abs(d_eta) > Q_GAUSS + 1e-9)
    extrap_dist = max(max(0.0, abs(d_xi) - Q_GAUSS), max(0.0, abs(d_eta) - Q_GAUSS)) if is_outside else 0.0

    h_raw = reconstruct_gp_history(donor_vals, d_xi, d_eta, limiter_mode="none")
    h_lim = reconstruct_gp_history(donor_vals, d_xi, d_eta, limiter_mode=limiter_mode)
    if not math.isfinite(h_lim) or h_lim < 0.0:
        raise ValueError(f"Fail-closed: Invalid reconstructed history {h_lim} from host quad {host_eid}.")

    return h_lim, {
        "host_type": "Q4",
        "outside_gp_box": is_outside,
        "clamped": abs(h_lim - h_raw) > 1e-12,
        "negative_prevented": h_raw < 0.0,
        "extrap_dist": extrap_dist,
    }


def transfer_gp_history_gap_tg06_fixed(
    donor_mesh: Dict[str, Any],
    donor_history_dict: Dict[Tuple[int, int], float],
    receiver_mesh: Dict[str, Any],
    limiter_mode: str = "convex_clamp",
    slit_y: float = 0.050,
    slit_a0: float = 0.040,
    bin_size: float = 0.005,
    bypass_same_mesh_shortcut: bool = False,
    containment_tol: float = 1e-5,
    fallback_containment_tol: float = 0.05,
    allow_zero_based_tri_key: bool = True,
    max_preserving: bool = False,
) -> Dict[str, Any]:
    """
    Replaces both buggy Case-3 transfer_gp_history and partial tri fallback with one
    unified GAP-TG-06-corrected GP history transfer operator across Q4 and T3 receivers.
    """
    d_nodes, d_quads, d_tris = _normalize_mesh_elements(donor_mesh)
    d_all_donor = {**d_quads, **d_tris}
    r_nodes, r_quads, r_tris = _normalize_mesh_elements(receiver_mesh)
    # V19: H is transferred by donor local interpolation / shape-function sampling only.
    # Receiver H is capped at the donor local interpolated value; it is NEVER raised to
    # the host-element maximum (the V18 element-max floor inflated E_FR +114% on C4 V18
    # and broke the Step-1 hold gate).
    max_preserving_raised_count = 0

    for (deid, g), h_val in donor_history_dict.items():
        if not math.isfinite(float(h_val)) or float(h_val) < 0.0:
            raise ValueError(f"Fail-closed: Donor history at ({deid}, {g}) is invalid: {h_val}")

    bins_upper, bboxes_upper, bins_lower, bboxes_lower = _build_flank_spatial_index(
        d_nodes=d_nodes,
        d_all_donor=d_all_donor,
        slit_y=slit_y,
        bin_size=bin_size,
    )
    r_slit_pairs = receiver_mesh.get("coincident_slit_pairs", [])
    upper_slit_nids = {p[1] for p in r_slit_pairs}

    result_history: Dict[int, List[float]] = {}
    result_history_dict: Dict[Tuple[int, int], float] = {}

    extrapolation_count = 0
    clamped_count = 0
    negative_prevented_count = 0
    max_extrap_dist = 0.0
    fallback_count = 0
    tri_host_reads = 0
    quad_host_reads = 0
    exceptional_mappings: List[Dict[str, Any]] = []
    cross_flank_violations = 0

    def _process_receiver_gp(
        r_eid: int,
        r_conn: List[int],
        gp_idx: int,
        gx: float,
        gy: float,
    ) -> float:
        nonlocal extrapolation_count, clamped_count, negative_prevented_count
        nonlocal max_extrap_dist, fallback_count, tri_host_reads, quad_host_reads
        nonlocal cross_flank_violations, max_preserving_raised_count

        host_eid, host_conn, xi_c, eta_c, c_dist, used_fallback = _locate_host_donor_element(
            r_eid=r_eid,
            gp_idx=gp_idx,
            gx=gx,
            gy=gy,
            r_conn=r_conn,
            d_nodes=d_nodes,
            bins_upper=bins_upper,
            bboxes_upper=bboxes_upper,
            bins_lower=bins_lower,
            bboxes_lower=bboxes_lower,
            upper_slit_nids=upper_slit_nids,
            slit_y=slit_y,
            slit_a0=slit_a0,
            bin_size=bin_size,
            containment_tol=containment_tol,
            fallback_containment_tol=fallback_containment_tol,
        )
        if gx <= slit_a0 + 1e-5:
            host_cy = sum(d_nodes[n][1] for n in host_conn) / float(len(host_conn))
            r_is_upper = (gy >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
            h_is_upper = host_cy >= slit_y - 1e-7
            if r_is_upper != h_is_upper:
                cross_flank_violations += 1

        if used_fallback:
            fallback_count += 1
            exceptional_mappings.append(
                {
                    "receiver_eid": r_eid,
                    "gp_idx": gp_idx,
                    "gx": gx,
                    "gy": gy,
                    "donor_eid": host_eid,
                    "containment_dist": float(c_dist),
                    "reason": "unclipped_same_flank_fallback",
                }
            )

        h_val, meta = _evaluate_host_history(
            donor_history_dict=donor_history_dict,
            host_eid=host_eid,
            host_conn=host_conn,
            xi=xi_c,
            eta=eta_c,
            limiter_mode=limiter_mode,
            allow_zero_based_tri_key=allow_zero_based_tri_key,
        )
        if meta["host_type"] == "T3":
            tri_host_reads += 1
        else:
            quad_host_reads += 1
        if meta["outside_gp_box"]:
            extrapolation_count += 1
            max_extrap_dist = max(max_extrap_dist, meta["extrap_dist"])
        if meta["clamped"]:
            clamped_count += 1
        if meta["negative_prevented"]:
            negative_prevented_count += 1
        return h_val

    for r_eid in sorted(r_quads):
        r_conn = r_quads[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        elem_h: List[float] = []
        for gp_idx, (r_xi, r_eta) in enumerate(QUAD_GP_LOCAL, start=1):
            if not bypass_same_mesh_shortcut and r_eid in d_quads and list(r_conn) == list(d_quads[r_eid]):
                if all(
                    abs(r_nodes[n][0] - d_nodes[n][0]) < 1e-12 and abs(r_nodes[n][1] - d_nodes[n][1]) < 1e-12
                    for n in r_conn
                ):
                    key = (r_eid, gp_idx)
                    if key not in donor_history_dict:
                        raise KeyError(f"Fail-closed: Missing same-mesh donor history key {key}.")
                    val = float(donor_history_dict[key])
                    if not math.isfinite(val) or val < 0.0:
                        raise ValueError(f"Fail-closed: Invalid same-mesh donor history {val} at {key}.")
                    elem_h.append(val)
                    result_history_dict[(r_eid, gp_idx)] = val
                    quad_host_reads += 1
                    continue
            N_r = quad_nodal_shape_functions(r_xi, r_eta)
            gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
            gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
            h_val = _process_receiver_gp(r_eid, r_conn, gp_idx, gx, gy)
            elem_h.append(h_val)
            result_history_dict[(r_eid, gp_idx)] = h_val
        result_history[r_eid] = elem_h

    for r_eid in sorted(r_tris):
        r_conn = r_tris[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        if not bypass_same_mesh_shortcut and r_eid in d_tris and list(r_conn) == list(d_tris[r_eid]):
            if all(
                abs(r_nodes[n][0] - d_nodes[n][0]) < 1e-12 and abs(r_nodes[n][1] - d_nodes[n][1]) < 1e-12
                for n in r_conn
            ):
                tri_key = (r_eid, 1)
                if tri_key not in donor_history_dict and allow_zero_based_tri_key and (r_eid, 0) in donor_history_dict:
                    tri_key = (r_eid, 0)
                if tri_key not in donor_history_dict:
                    raise KeyError(f"Fail-closed: Missing same-mesh tri donor history key ({r_eid}, 1).")
                val = float(donor_history_dict[tri_key])
                if not math.isfinite(val) or val < 0.0:
                    raise ValueError(f"Fail-closed: Invalid same-mesh tri donor history {val} at {tri_key}.")
                result_history[r_eid] = [val]
                result_history_dict[(r_eid, 1)] = val
                tri_host_reads += 1
                continue
        gx = sum(c[0] for c in r_coords) / 3.0
        gy = sum(c[1] for c in r_coords) / 3.0
        h_val = _process_receiver_gp(r_eid, r_conn, 1, gx, gy)
        result_history[r_eid] = [h_val]
        result_history_dict[(r_eid, 1)] = h_val

    return {
        "transferred_history": result_history,
        "transferred_history_dict": result_history_dict,
        "extrapolation_count": extrapolation_count,
        "clamped_count": clamped_count,
        "negative_prevented_count": negative_prevented_count,
        "max_extrapolation_distance": max_extrap_dist,
        "fallback_count": fallback_count,
        "tri_host_reads": tri_host_reads,
        "quad_host_reads": quad_host_reads,
        "cross_flank_violations": cross_flank_violations,
        "exceptional_mappings": exceptional_mappings,
        "limiter_mode": limiter_mode,
        "gap_tg_06_fixed": True,
        "max_preserving": bool(max_preserving),
        "max_preserving_raised_count": int(max_preserving_raised_count),
        "h_transfer_policy": "donor_local_interpolation_cap",
    }


def lame_plane_strain_constants(E_GPa: float = DEFAULT_E_GPA, nu: float = DEFAULT_NU) -> Tuple[float, float, float]:
    """Exact plane-strain C11_0, C12_0, C33_0 matching f42_mixed_uel JTYPE 2/4."""
    c11_0 = E_GPa * (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c12_0 = E_GPa * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    c33_0 = E_GPa / (2.0 * (1.0 + nu))
    return c11_0, c12_0, c33_0


def compute_pos_m_and_elastic_density(
    strain_voigt: Tuple[float, float, float],
    d_elem: float,
    E_GPa: float = DEFAULT_E_GPA,
    nu: float = DEFAULT_NU,
    k_res: float = DEFAULT_K_RES,
) -> Tuple[float, float, float]:
    """
    Given Voigt strain (e11, e22, gamma12) and element average phase field d_elem,
    returns (pos_m, psi_e_undamaged, psi_e_degraded) matching f42_mixed_uel.
    """
    e11, e22, gamma12 = strain_voigt
    e12 = 0.5 * gamma12
    c11_0, c12_0, c33_0 = lame_plane_strain_constants(E_GPa=E_GPa, nu=nu)

    tr_e = e11 + e22
    e_pos = tr_e if tr_e > 0.0 else 0.0
    pos_m = 0.5 * c12_0 * (e_pos ** 2) + c33_0 * (e11 ** 2 + e22 ** 2 + 2.0 * (e12 ** 2))

    sig11_0 = c11_0 * e11 + c12_0 * e22
    sig22_0 = c12_0 * e11 + c11_0 * e22
    sig12_0 = c33_0 * gamma12
    psi_e_undeg = 0.5 * (sig11_0 * e11 + sig22_0 * e22 + sig12_0 * gamma12)

    deg = (1.0 - d_elem) ** 2 + k_res
    psi_e_deg = deg * psi_e_undeg
    return pos_m, psi_e_undeg, psi_e_deg


def compute_receiver_gp_mechanics_and_energies(
    receiver_mesh: Dict[str, Any],
    u_nodal: Dict[int, Tuple[float, float]],
    d_nodal: Dict[int, float],
    E_GPa: float = DEFAULT_E_GPA,
    nu: float = DEFAULT_NU,
    Gc: float = DEFAULT_GC_KN_MM,
    l0: float = DEFAULT_L0_MM,
    k_res: float = DEFAULT_K_RES,
) -> Dict[str, Any]:
    """
    Evaluates exact discrete UEL kinematics at every receiver GP (4 per Q4, 1 per T3):
      - physical integration weight cjac = detJ * wt
      - POS_M_receiver from transferred u_nodal
      - degraded & undamaged elastic strain energy densities & element totals
      - AT2 fracture energy density & element totals from transferred d_nodal
    """
    r_nodes, r_quads, r_tris = _normalize_mesh_elements(receiver_mesh)

    pos_m_dict: Dict[Tuple[int, int], float] = {}
    gp_weights: Dict[Tuple[int, int], float] = {}
    gp_deg_factor: Dict[Tuple[int, int], float] = {}

    domain_area = 0.0
    elastic_energy_degraded = 0.0
    elastic_energy_undamaged = 0.0
    fracture_energy_at2 = 0.0
    pos_m_integral = 0.0

    # Q4 elements (JTYPE 1/2: 2x2 Gauss quadrature)
    d_ntri_1 = (1.0, 0.0, -1.0)
    d_ntri_2 = (0.0, 1.0, -1.0)
    tri_n = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)

    for eid in sorted(r_quads):
        conn = r_quads[eid]
        coords = [r_nodes[n] for n in conn]
        u_elem = [u_nodal[n] for n in conn]
        d_elem_nodal = [max(0.0, min(1.0, float(d_nodal[n]))) for n in conn]
        d_avg = sum(d_elem_nodal) / 4.0
        deg = (1.0 - d_avg) ** 2 + k_res

        for gp_idx, (xi, eta) in enumerate(QUAD_GP_LOCAL, start=1):
            n_vec = quad_nodal_shape_functions(xi, eta)
            dxi, deta = quad_nodal_shape_gradients(xi, eta)

            j11 = sum(dxi[i] * coords[i][0] for i in range(4))
            j12 = sum(dxi[i] * coords[i][1] for i in range(4))
            j21 = sum(deta[i] * coords[i][0] for i in range(4))
            j22 = sum(deta[i] * coords[i][1] for i in range(4))
            detj = j11 * j22 - j12 * j21
            if detj <= 0.0 or not math.isfinite(detj):
                raise ValueError(f"Fail-closed: Non-positive Q4 Jacobian detJ={detj} in elem {eid}, GP {gp_idx}.")
            cjac = detj * QUAD_GP_WEIGHT

            inv_j11 = j22 / detj
            inv_j12 = -j12 / detj
            inv_j21 = -j21 / detj
            inv_j22 = j11 / detj

            e11 = e22 = gamma12 = 0.0
            grad_dx = grad_dy = 0.0
            d_pt = 0.0
            for i in range(4):
                dn_dx = inv_j11 * dxi[i] + inv_j12 * deta[i]
                dn_dy = inv_j21 * dxi[i] + inv_j22 * deta[i]
                e11 += dn_dx * u_elem[i][0]
                e22 += dn_dy * u_elem[i][1]
                gamma12 += dn_dy * u_elem[i][0] + dn_dx * u_elem[i][1]
                d_pt += n_vec[i] * d_elem_nodal[i]
                grad_dx += dn_dx * d_elem_nodal[i]
                grad_dy += dn_dy * d_elem_nodal[i]

            pos_m, psi_e_undeg, psi_e_deg = compute_pos_m_and_elastic_density(
                (e11, e22, gamma12), d_avg, E_GPa=E_GPa, nu=nu, k_res=k_res
            )
            psi_f_pt = Gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * (grad_dx ** 2 + grad_dy ** 2))

            pos_m_dict[(eid, gp_idx)] = pos_m
            gp_weights[(eid, gp_idx)] = cjac
            gp_deg_factor[(eid, gp_idx)] = deg

            domain_area += cjac
            elastic_energy_degraded += cjac * psi_e_deg
            elastic_energy_undamaged += cjac * psi_e_undeg
            fracture_energy_at2 += cjac * psi_f_pt
            pos_m_integral += cjac * pos_m

    # T3 elements (JTYPE 3/4: 1-GP constant strain / gradient)
    for eid in sorted(r_tris):
        conn = r_tris[eid]
        coords = [r_nodes[n] for n in conn]
        u_elem = [u_nodal[n] for n in conn]
        d_elem_nodal = [max(0.0, min(1.0, float(d_nodal[n]))) for n in conn]
        d_avg = sum(d_elem_nodal) / 3.0
        deg = (1.0 - d_avg) ** 2 + k_res

        j11 = sum(d_ntri_1[i] * coords[i][0] for i in range(3))
        j12 = sum(d_ntri_1[i] * coords[i][1] for i in range(3))
        j21 = sum(d_ntri_2[i] * coords[i][0] for i in range(3))
        j22 = sum(d_ntri_2[i] * coords[i][1] for i in range(3))
        detj = j11 * j22 - j12 * j21
        if detj <= 0.0 or not math.isfinite(detj):
            raise ValueError(f"Fail-closed: Non-positive T3 Jacobian detJ={detj} in elem {eid}.")
        cjac = detj * TRI_GP_WEIGHT

        inv_j11 = j22 / detj
        inv_j12 = -j12 / detj
        inv_j21 = -j21 / detj
        inv_j22 = j11 / detj

        e11 = e22 = gamma12 = 0.0
        grad_dx = grad_dy = 0.0
        d_pt = 0.0
        for i in range(3):
            dn_dx = inv_j11 * d_ntri_1[i] + inv_j12 * d_ntri_2[i]
            dn_dy = inv_j21 * d_ntri_1[i] + inv_j22 * d_ntri_2[i]
            e11 += dn_dx * u_elem[i][0]
            e22 += dn_dy * u_elem[i][1]
            gamma12 += dn_dy * u_elem[i][0] + dn_dx * u_elem[i][1]
            d_pt += tri_n[i] * d_elem_nodal[i]
            grad_dx += dn_dx * d_elem_nodal[i]
            grad_dy += dn_dy * d_elem_nodal[i]

        pos_m, psi_e_undeg, psi_e_deg = compute_pos_m_and_elastic_density(
            (e11, e22, gamma12), d_avg, E_GPa=E_GPa, nu=nu, k_res=k_res
        )
        psi_f_pt = Gc * (0.5 * (d_pt ** 2) / l0 + 0.5 * l0 * (grad_dx ** 2 + grad_dy ** 2))

        pos_m_dict[(eid, 1)] = pos_m
        gp_weights[(eid, 1)] = cjac
        gp_deg_factor[(eid, 1)] = deg

        domain_area += cjac
        elastic_energy_degraded += cjac * psi_e_deg
        elastic_energy_undamaged += cjac * psi_e_undeg
        fracture_energy_at2 += cjac * psi_f_pt
        pos_m_integral += cjac * pos_m

    return {
        "pos_m_dict": pos_m_dict,
        "gp_weights": gp_weights,
        "gp_deg_factor": gp_deg_factor,
        "domain_area": domain_area,
        "elastic_energy_degraded": elastic_energy_degraded,
        "elastic_energy_undamaged": elastic_energy_undamaged,
        "fracture_energy_at2": fracture_energy_at2,
        "total_internal_energy": elastic_energy_degraded + fracture_energy_at2,
        "pos_m_integral": pos_m_integral,
    }


def apply_pos_m_consistency_projection(
    transferred_history_dict: Dict[Tuple[int, int], float],
    receiver_mechanics: Dict[str, Any],
) -> Tuple[Dict[Tuple[int, int], float], Dict[str, Any]]:
    """
    Applies pointwise thermodynamic consistency:
        H_consistent(gp) := max(H_transferred(gp), POS_M_receiver(gp))
    and produces explicit energy/history accounting before vs after projection.
    """
    pos_m_dict: Dict[Tuple[int, int], float] = receiver_mechanics["pos_m_dict"]
    gp_weights: Dict[Tuple[int, int], float] = receiver_mechanics["gp_weights"]
    gp_deg_factor: Dict[Tuple[int, int], float] = receiver_mechanics["gp_deg_factor"]

    consistent_history_dict: Dict[Tuple[int, int], float] = {}
    h_integral_transferred = 0.0
    h_integral_consistent = 0.0
    degraded_hist_work_before = 0.0
    degraded_hist_work_after = 0.0
    num_activated = 0
    max_h_raise = 0.0
    inconsistency_before_max = 0.0
    inconsistency_after_max = 0.0
    min_h_consistent = float("inf")
    max_h_consistent = 0.0

    for gp_key in sorted(pos_m_dict):
        if gp_key not in transferred_history_dict:
            raise KeyError(f"Fail-closed: Transferred history missing receiver GP {gp_key}.")
        h_tr = float(transferred_history_dict[gp_key])
        pos_m = float(pos_m_dict[gp_key])
        if not (math.isfinite(h_tr) and h_tr >= 0.0 and math.isfinite(pos_m) and pos_m >= 0.0):
            raise ValueError(f"Fail-closed: Invalid H_tr={h_tr} or POS_M={pos_m} at {gp_key}.")

        h_cons = pos_m if pos_m > h_tr else h_tr
        diff = pos_m - h_tr
        if diff > 1e-15:
            num_activated += 1
            inconsistency_before_max = max(inconsistency_before_max, diff)
        raise_amt = h_cons - h_tr
        if raise_amt > max_h_raise:
            max_h_raise = raise_amt
        inconsistency_after_max = max(inconsistency_after_max, max(0.0, pos_m - h_cons))

        w = gp_weights[gp_key]
        deg = gp_deg_factor[gp_key]
        h_integral_transferred += w * h_tr
        h_integral_consistent += w * h_cons
        degraded_hist_work_before += w * deg * h_tr
        degraded_hist_work_after += w * deg * h_cons

        min_h_consistent = min(min_h_consistent, h_cons)
        max_h_consistent = max(max_h_consistent, h_cons)
        consistent_history_dict[gp_key] = h_cons

    e_elas = float(receiver_mechanics["elastic_energy_degraded"])
    e_frac = float(receiver_mechanics["fracture_energy_at2"])
    pos_m_int = float(receiver_mechanics["pos_m_integral"])

    accounting = {
        "num_gps_total": len(pos_m_dict),
        "num_gps_activated_by_posm": num_activated,
        "max_h_raise": max_h_raise,
        "pos_m_inconsistency_before_max": inconsistency_before_max,
        "pos_m_inconsistency_after_max": inconsistency_after_max,
        "min_h_consistent": 0.0 if not pos_m_dict else min_h_consistent,
        "max_h_consistent": max_h_consistent,
        "domain_area": float(receiver_mechanics["domain_area"]),
        "h_integral_transferred": h_integral_transferred,
        "h_integral_posm_floor": pos_m_int,
        "h_integral_consistent": h_integral_consistent,
        "h_activation_delta_integral": h_integral_consistent - h_integral_transferred,
        "elastic_energy_degraded": e_elas,
        "elastic_energy_undamaged": float(receiver_mechanics["elastic_energy_undamaged"]),
        "fracture_energy_at2": e_frac,
        "total_internal_energy": e_elas + e_frac,
        "degraded_history_work_before": degraded_hist_work_before,
        "degraded_history_work_after": degraded_hist_work_after,
        "effective_driving_total_before": degraded_hist_work_before + e_frac,
        "effective_driving_total_after": degraded_hist_work_after + e_frac,
    }
    return consistent_history_dict, accounting


def transfer_and_project_receiver_state(
    donor_mesh: Dict[str, Any],
    donor_history_dict: Dict[Tuple[int, int], float],
    receiver_mesh: Dict[str, Any],
    receiver_u_nodal: Dict[int, Tuple[float, float]],
    receiver_d_nodal: Dict[int, float],
    limiter_mode: str = "convex_clamp",
    slit_y: float = 0.050,
    slit_a0: float = 0.040,
    bin_size: float = 0.005,
    bypass_same_mesh_shortcut: bool = False,
    E_GPa: float = DEFAULT_E_GPA,
    nu: float = DEFAULT_NU,
    Gc: float = DEFAULT_GC_KN_MM,
    l0: float = DEFAULT_L0_MM,
    k_res: float = DEFAULT_K_RES,
    max_preserving: bool = False,
) -> Dict[str, Any]:
    """
    End-to-end isolated candidate pipeline:
      1. GAP-TG-06-corrected GP history transfer (strict tri 1-GP, quad M_k + convex_clamp,
         unclipped same-flank fallback, FIX-13 slit isolation, fail-closed integrity).
      2. Receiver POS_M(eps) and AT2/elastic discrete energy evaluation on Q4 + T3 mesh.
      3. Consistency projection H_consistent := max(H_transferred, POS_M_receiver).
    """
    gp_res = transfer_gp_history_gap_tg06_fixed(
        donor_mesh=donor_mesh,
        donor_history_dict=donor_history_dict,
        receiver_mesh=receiver_mesh,
        limiter_mode=limiter_mode,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
        bypass_same_mesh_shortcut=bypass_same_mesh_shortcut,
        max_preserving=max_preserving,
    )
    mech = compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=receiver_mesh,
        u_nodal=receiver_u_nodal,
        d_nodal=receiver_d_nodal,
        E_GPa=E_GPa,
        nu=nu,
        Gc=Gc,
        l0=l0,
        k_res=k_res,
    )
    consistent_dict, accounting = apply_pos_m_consistency_projection(
        transferred_history_dict=gp_res["transferred_history_dict"],
        receiver_mechanics=mech,
    )

    _, r_quads, r_tris = _normalize_mesh_elements(receiver_mesh)
    consistent_by_elem: Dict[int, List[float]] = {}
    for eid in sorted(r_quads):
        consistent_by_elem[eid] = [consistent_dict[(eid, g)] for g in range(1, 5)]
    for eid in sorted(r_tris):
        consistent_by_elem[eid] = [consistent_dict[(eid, 1)]]

    return {
        "transferred_history_raw_dict": gp_res["transferred_history_dict"],
        "consistent_history_dict": consistent_dict,
        "consistent_history_by_elem": consistent_by_elem,
        "pos_m_dict": mech["pos_m_dict"],
        "transfer_diagnostics": {
            k: gp_res[k]
            for k in (
                "extrapolation_count",
                "clamped_count",
                "negative_prevented_count",
                "max_extrapolation_distance",
                "fallback_count",
                "tri_host_reads",
                "quad_host_reads",
                "cross_flank_violations",
                "exceptional_mappings",
                "limiter_mode",
                "gap_tg_06_fixed",
                "max_preserving",
                "max_preserving_raised_count",
                "h_transfer_policy",
            )
        },
        "energy_and_consistency_accounting": accounting,
    }


def describe_isolated_candidate_scope() -> Dict[str, Any]:
    """Documents live targets intentionally left untouched until independent review APPROVE."""
    return {
        "candidate_module": "results/validation/adaptive_increment_controller_v1/transfer_gap_tg06_posm_candidate.py",
        "untouched_live_targets": [
            "models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py",
            "scripts/state_transfer/isoparametric_gp_transfer.py",
            "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
        ],
        "frozen_uel_unchanged": True,
        "defects_addressed": [
            "GAP-TG-06: tri /3 attenuation removed (strict 1-GP (eid,1)/(eid,0))",
            "GAP-TG-06: unweighted 4-GP quad average on tri receivers replaced by M_k(xi,eta) + convex_clamp",
            "GAP-TG-06: unclipped same-flank fallback search (no premature bbox skip)",
            "GAP-TG-06: fail-closed KeyError/ValueError on missing/invalid keys (no silent 0.0)",
            "Thermodynamics: H_consistent := max(H_transferred, POS_M_receiver) with Q4/T3 energy audit",
        ],
    }
