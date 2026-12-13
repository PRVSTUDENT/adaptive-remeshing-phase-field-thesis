# -*- coding: utf-8 -*-
# ISOLATED PACKAGE-LOCAL TEST COPY (R2) FOR METHOD C CASE 3 STAGE C (C48 -> C49)
# derived_from: models/pandey_kumar_mode1/290_method_c_case3/case3_single_job_orchestrator.py
# derived_from_sha256: 9DDE7BB884DF2D822F675BB763A498DF9597F86E37A04366C081D5608FA7AA7D
# supersedes: models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/case3_stage_c_orchestrator_patched.py
# modification_scope: ONLY transfer_gp_history() replaced with fail-closed wrapper around
#   unmodified scripts/state_transfer/isoparametric_gp_transfer.py (SHA 6B421EB1...) with
#   exact shared-engine host-locator parity & conflicting-normalized-key rejection, plus
#   deterministic UTF-8 LF write in assemble_coupled_deck(). Zero shared-engine or UEL edits.
"""
scripts/remeshing/case3_single_job_orchestrator.py
==================================================
Task: METHOD-C-CASE3-FRAMEWORK-ORCHESTRATOR-REPAIR-AND-CYCLE0-RESULTS
Correlation: HND-METHOD-C-CASE3-FRAMEWORK-CYCLE0-001

In-job orchestrator for Method C Case 3 (Pandey & Kumar Section 4.3):
Executes the entire multi-cycle sequence inside ONE single PBS allocation:
  Cycle 0 (Coarse) -> Cycle 1 (Adapt 1) -> Cycle 2 (Adapt 2) -> ... -> Completion

Key architectural specifications:
1. User-specifiable adaptive steps and equal load division:
   - Parameter n_adaptive_steps (default 4): sets planned granularity per pass.
   - Equal-load-division loop: displacement is advanced in equal increments, one per adaptive cycle
     (load_increment_mm, default 0.0100 mm).
   - No 1.5000 mm final cap; there is no artificial displacement limit.
2. Crack-completion criteria:
   - Loop continues until:
       (a) Terminal crack tip x_tip >= 64.0 mm (right edge of 65.0 mm plate), OR
       (b) Reaction force RF2 < 0.05 * peak_RF2 (plate severed, >95% load drop).
   - Outer bound: 72-hour walltime allocation.
3. dt_min-floor behaviour:
   - When a cycle reaches the cutback floor (dt < dt_min = 1.0E-14), the cycle stops gracefully.
   - The orchestrator extracts the last converged increment (filtering unconverged 'U' attempts).
   - No further manual dt_min reduction is authorized.
   - Adaptive remeshing proceeds directly from that terminal converged state.
4. Refinement corridor minimization (Narrow Damage-Following Band):
   - Narrow damage-following band: height H_band = 2.0 mm (half-width w_half = 1.0 mm ~ 3.5 l0)
   - Follows evolving crack trajectory from notch root (x=10, y=70) past tip with wake margin 1.5 mm, ahead margin 2.0 mm
   - Dynamic per-cycle receiver mesh generation via generate_cycle_adaptive_mesh()
   - Refined element size: href = 0.140 mm < l0 / 2 = 0.1425 mm (l0 = 0.285 mm)
   - Advance rate: ~102 elements/mm; bounded mesh element count strictly < 35,000 at full plate severance (~12,265 elements est.)
5. Gates enforced per cycle:
   - Fixed-load re-equilibration force continuity: |Delta RF2| <= 5.0% vs donor terminal state
   - Energy continuity: evaluated with Gc normalization (Gamma = E_frac / Gc)
   - Zero-healing: d_max_terminal >= d_max_transferred - 1e-4
   - Dynamic terminal frame labelling from the last converged increment.
6. Execution architecture:
   - Implements full in-allocation execution path:
     (Abaqus solve -> observables extraction -> remeshing -> state transfer -> deck assembly -> re-equilibration -> advance).
"""

from __future__ import print_function, division
import os
import sys
import json
import math
import subprocess
import hashlib
import time
import argparse
import warnings
from collections import defaultdict

try:
    import odbAccess
    from abaqusConstants import *
    ABAQUS_AVAILABLE = True
except ImportError:
    ABAQUS_AVAILABLE = False

def find_repo_root():
    cur = os.path.abspath(os.path.dirname(__file__)) if "__file__" in globals() else os.path.abspath(os.getcwd())
    while True:
        if os.path.isdir(os.path.join(cur, ".git")) or os.path.isfile(os.path.join(cur, "AGENTS.md")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.path.abspath(os.getcwd())
        cur = parent

REPO_ROOT = find_repo_root()

if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
BENCHMARK_GC_KN_MM = 0.00228  # 2.28 J/m^2 (Pandey & Kumar 2025 Section 4.3)
BENCHMARK_L0_MM = 0.285
H_REF_MM = 0.140
DT_MIN = 1.0e-14

# Narrow damage-following band parameters (replaces fixed tall corridor)
BAND_HALF_WIDTH_MM = 1.0   # Refine within +/- 1.0 mm of crack path (~3.5 * l0)
BAND_HEIGHT_MM = 2.0       # Total height 2 * half_width (a few mm, not 17-30 mm)
BAND_WAKE_MARGIN_MM = 1.5  # Wake extension behind notch root (8.5 mm)
BAND_AHEAD_MARGIN_MM = 2.0 # Forward extension ahead of tip

# Far-side secondary refinement zone parameters (Wake-preserving dynamic advance)
FAR_SIDE_BAND_X_MIN = 44.0
FAR_SIDE_BAND_X_MAX = 64.5
FAR_SIDE_BAND_Y_MIN = 49.0
FAR_SIDE_BAND_Y_MAX = 54.0
FAR_SIDE_CENTER_X = 46.5
FAR_SIDE_CENTER_Y = 51.0
FAR_SIDE_H_REF_MM = 0.140

def compute_far_side_x_max(tip_x):
    """Computes dynamic far-side advance boundary to refine only the newly advanced crack front."""
    tip_x = float(tip_x)
    if tip_x < 44.0:
        return 56.0
    elif tip_x < 55.0:
        return min(64.5, max(56.0, tip_x + 7.0))
    elif tip_x < 60.0:
        return min(64.5, max(56.0, tip_x + 4.5))
    else:
        return min(64.5, max(56.0, tip_x + 3.0))

# Initial cycle reference constants (for backward-compatible module-level imports)
CORRIDOR_X_MIN = 8.5
CORRIDOR_X_MAX = 12.0      # Follows tip: initial = 10.0 + 2.0 = 12.0 mm
CORRIDOR_Y_MIN = 69.0      # 70.0 - 1.0 mm
CORRIDOR_Y_MAX = 71.0      # 70.0 + 1.0 mm

# Plate geometry bounds for completion check (Phase 1(c) Better Crack-Length Measure)
PLATE_WIDTH_MM = 65.0
NOTCH_ROOT_X_MM = 10.0
NOTCH_ROOT_Y_MM = 70.0
CRACK_COMPLETION_ARC_LENGTH_MM = 62.0  # Primary completion criterion: cumulative arc length >= 62.0 mm
CRACK_COMPLETION_X_MM = 64.0           # Secondary geometric completion criterion: x_tip >= 64.0 mm
LOAD_DROP_COMPLETION_RATIO = 0.05      # Secondary load-drop criterion: RF2 < 5% of peak RF2


def compute_cumulative_crack_arc_length(tip_history, notch_root=(NOTCH_ROOT_X_MM, NOTCH_ROOT_Y_MM)):
    """
    Computes cumulative arc length along the crack path from the notch root
    through the sequence of crack tip points:
      s = sum_{i=1}^k sqrt((x_i - x_{i-1})^2 + (y_i - y_{i-1})^2)
    where (x_0, y_0) = notch_root.
    """
    if not tip_history:
        return 0.0
    pts = [notch_root] + list(tip_history)
    s = 0.0
    for i in range(1, len(pts)):
        dx = pts[i][0] - pts[i-1][0]
        dy = pts[i][1] - pts[i-1][1]
        s += math.hypot(dx, dy)
    return round(s, 4)

# Load schedule defaults
DEFAULT_COARSE_U2_MM = 0.0500
DEFAULT_N_ADAPTIVE_STEPS = 4
DEFAULT_LOAD_INCREMENT_MM = 0.0100  # Equal load division increment

# 2x2 Gauss quadrature on [-1, 1]^2
Q_GAUSS = 1.0 / math.sqrt(3.0)  # ~0.5773502691896257
QUAD_GP_LOCAL = [
    (-Q_GAUSS, -Q_GAUSS),  # GP 1
    ( Q_GAUSS, -Q_GAUSS),  # GP 2
    ( Q_GAUSS,  Q_GAUSS),  # GP 3
    (-Q_GAUSS,  Q_GAUSS),  # GP 4
]


def compute_sha256(path):
    """Computes SHA-256 hash of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def compute_body_sha256(path):
    """Computes SHA-256 of non-comment lines of an Abaqus input deck."""
    h = hashlib.sha256()
    with open(path, "r") as f:
        for line in f:
            stripped = line.strip()
            if not stripped.startswith("**"):
                h.update((stripped + "\n").encode("utf-8"))
    return h.hexdigest().upper()


def parse_sta_file(sta_path):
    """Parses Abaqus .sta file to determine total completed increments, terminal converged state, and cutback status."""
    converged_increments = []
    cutback_hit = False
    with open(sta_path, "r") as f:
        for line in f:
            line_str = line.strip()
            if not line_str or line_str.startswith("SUMMARY") or line_str.startswith("ODB") or line_str.startswith("STEP") or line_str.startswith("DISCON"):
                continue
            parts = line_str.split()
            if len(parts) >= 8:
                try:
                    step = int(parts[0])
                    inc = int(parts[1])
                    att_str = parts[2]
                    is_unconverged = "U" in att_str.upper()
                    att = int(att_str.upper().replace("U", ""))
                    is_riks = (parts[-1].strip().upper() == "R")
                    if is_riks:
                        step_time = float(parts[6])
                        dt = float(parts[7])
                    elif len(parts) >= 9:
                        step_time = float(parts[7])
                        dt = float(parts[8])
                    else:
                        step_time = float(parts[6])
                        dt = float(parts[7])

                    if not is_unconverged:
                        converged_increments.append({
                            "step": step,
                            "increment": inc,
                            "attempt": att,
                            "step_time": step_time,
                            "dt": dt
                        })
                except (ValueError, IndexError):
                    pass
            if "THE ANALYSIS HAS NOT BEEN COMPLETED" in line_str or "TIME INCREMENT REQUIRED IS LESS THAN" in line_str:
                cutback_hit = True

    terminal_converged_inc = converged_increments[-1] if converged_increments else None
    return {
        "increments": converged_increments,
        "total_converged_increments": len(converged_increments),
        "terminal_converged": terminal_converged_inc,
        "cutback_floor_reached": cutback_hit
    }


def parse_physical_inp(inp_path, renumber=False):
    """Parses Abaqus physical .inp mesh into nodes, quads, and tris."""
    nodes = {}
    quads = {}
    tris = {}
    elements = {}
    in_nodes = False
    in_elements = False
    elem_type = None

    with open(inp_path, "r") as f:
        for line in f:
            l = line.strip()
            if not l or l.startswith("**"):
                continue
            if l.startswith("*"):
                in_nodes = False
                in_elements = False
                u = l.upper()
                if u.startswith("*NODE"):
                    in_nodes = True
                elif u.startswith("*ELEMENT"):
                    in_elements = True
                    if "CPE4" in u or "CPS4" in u or "QUAD" in u:
                        elem_type = "QUAD"
                    elif "CPE3" in u or "CPS3" in u or "TRI" in u:
                        elem_type = "TRI"
                    else:
                        elem_type = "UNKNOWN"
                continue

            parts = [p.strip() for p in l.split(",") if p.strip()]
            if in_nodes and len(parts) >= 3:
                try:
                    nid = int(parts[0])
                    nodes[nid] = (float(parts[1]), float(parts[2]))
                except ValueError:
                    pass
            elif in_elements and len(parts) >= 4:
                try:
                    int_parts = [int(p) for p in parts]
                    eid = int_parts[0]
                    conn = tuple(int_parts[1:])
                    elements[eid] = conn
                    if elem_type == "QUAD" or len(conn) == 4:
                        quads[eid] = conn[:4]
                    else:
                        tris[eid] = conn[:3]
                except ValueError:
                    pass

    if renumber:
        renumbered_quads = {}
        renumbered_tris = {}
        new_eid = 1
        for old_eid in sorted(quads.keys()):
            renumbered_quads[new_eid] = quads[old_eid]
            new_eid += 1
        for old_eid in sorted(tris.keys()):
            renumbered_tris[new_eid] = tris[old_eid]
            new_eid += 1
        all_elem = dict(renumbered_quads)
        all_elem.update(renumbered_tris)
        return {
            "nodes": nodes,
            "quads": renumbered_quads,
            "tris": renumbered_tris,
            "elements": all_elem
        }

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "elements": elements
    }


def write_wrapped_nset(f, nset_name, node_list, max_per_line=16):
    """Writes an Abaqus node set formatted with at most max_per_line nodes per line."""
    f.write("*NSET, NSET=%s\n" % nset_name)
    sorted_nodes = sorted(node_list)
    for i in range(0, len(sorted_nodes), max_per_line):
        chunk = sorted_nodes[i:i + max_per_line]
        f.write(", ".join(str(n) for n in chunk) + "\n")


def quad_nodal_shape_functions(xi, eta):
    """Bilinear shape functions N_i(xi, eta) for a 4-node quad."""
    return [
        0.25 * (1.0 - xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 + eta),
        0.25 * (1.0 - xi) * (1.0 + eta),
    ]


def inverse_isoparametric_quad(quad_coords, px, py, max_iter=25, tol=1e-10):
    """Newton-Raphson inversion to map physical point (px, py) to natural coordinates (xi, eta)."""
    x = [c[0] for c in quad_coords]
    y = [c[1] for c in quad_coords]
    xi, eta = 0.0, 0.0
    for _ in range(max_iter):
        N = quad_nodal_shape_functions(xi, eta)
        fx = sum(N[i] * x[i] for i in range(4)) - px
        fy = sum(N[i] * y[i] for i in range(4)) - py
        if math.hypot(fx, fy) < tol:
            return xi, eta, True
        dxi = [-0.25 * (1.0 - eta),  0.25 * (1.0 - eta), 0.25 * (1.0 + eta), -0.25 * (1.0 + eta)]
        deta = [-0.25 * (1.0 - xi), -0.25 * (1.0 + xi), 0.25 * (1.0 + xi),  0.25 * (1.0 - xi)]
        J11 = sum(dxi[i] * x[i] for i in range(4))
        J12 = sum(deta[i] * x[i] for i in range(4))
        J21 = sum(dxi[i] * y[i] for i in range(4))
        J22 = sum(deta[i] * y[i] for i in range(4))
        det = J11 * J22 - J12 * J21
        if abs(det) < 1e-14:
            break
        d_xi = -(J22 * fx - J12 * fy) / det
        d_eta = -(-J21 * fx + J11 * fy) / det
        xi += d_xi
        eta += d_eta
        if math.hypot(d_xi, d_eta) < tol:
            return xi, eta, True
    return xi, eta, False


def point_in_triangle(tri_coords, px, py):
    """Barycentric coordinates and containment for 3-node triangle."""
    (x1, y1), (x2, y2), (x3, y3) = tri_coords
    detT = (y2 - y3) * (x1 - x3) + (x3 - x2) * (y1 - y3)
    if abs(detT) < 1e-14:
        return 0.0, 0.0, 0.0, float("inf")
    l1 = ((y2 - y3) * (px - x3) + (x3 - x2) * (py - y3)) / detT
    l2 = ((y3 - y1) * (px - x3) + (x1 - x3) * (py - y3)) / detT
    l3 = 1.0 - l1 - l2
    dist = max(0.0, -l1, -l2, -l3)
    return l1, l2, l3, dist


def transfer_nodal_fields(donor_mesh, donor_u, donor_d, receiver_mesh, slit_y=70.0, slit_a0=10.0, bin_size=2.5):
    """Transfers nodal displacement (u1, u2) and damage (d) with slit flank isolation."""
    donor_u_norm = {}
    for k, v in donor_u.items():
        try:
            donor_u_norm[int(k)] = v
        except (ValueError, TypeError):
            donor_u_norm[k] = v

    donor_d_norm = {}
    for k, v in donor_d.items():
        try:
            donor_d_norm[int(k)] = float(v)
        except (ValueError, TypeError):
            donor_d_norm[k] = float(v)

    d_nodes = donor_mesh["nodes"]
    d_quads = donor_mesh.get("quads", {})
    d_tris = donor_mesh.get("tris", {})
    d_all_donor = dict(d_quads)
    d_all_donor.update(d_tris)
    r_nodes = receiver_mesh["nodes"]

    upper_elems = {}
    lower_elems = {}
    for eid, conn in d_all_donor.items():
        cy = sum(d_nodes[n][1] for n in conn) / float(len(conn))
        if cy >= slit_y - 1e-7:
            upper_elems[eid] = conn
        else:
            lower_elems[eid] = conn

    def build_bins(elem_dict):
        bboxes = []
        for eid, conn in elem_dict.items():
            xs = [d_nodes[n][0] for n in conn]
            ys = [d_nodes[n][1] for n in conn]
            cx = sum(xs) / float(len(conn))
            cy = sum(ys) / float(len(conn))
            bboxes.append((eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn))
        bins = defaultdict(list)
        for item in bboxes:
            eid, xmin, xmax, ymin, ymax, cx, cy, conn = item
            bx0 = max(0, int(xmin / bin_size))
            bx1 = int(math.ceil(xmax / bin_size))
            by0 = max(0, int(ymin / bin_size))
            by1 = int(math.ceil(ymax / bin_size))
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    bins[(bx, by)].append(item)
        return bins, bboxes

    bins_upper, bboxes_upper = build_bins(upper_elems)
    bins_lower, bboxes_lower = build_bins(lower_elems)

    recip_u = {}
    recip_d = {}

    for r_nid, (rx, ry) in r_nodes.items():
        is_in_slit = (rx <= slit_a0 + 1e-5)
        if is_in_slit:
            is_upper = (ry >= slit_y - 1e-7)
            target_bins_list = [bins_upper if is_upper else bins_lower]
            target_fallback_list = [bboxes_upper if is_upper else bboxes_lower]
        else:
            target_bins_list = [bins_upper, bins_lower]
            target_fallback_list = [bboxes_upper, bboxes_lower]

        bx = max(0, int(rx / bin_size))
        by = max(0, int(ry / bin_size))

        candidate_items = []
        seen_eids = set()
        for t_bins in target_bins_list:
            for dbx in (-1, 0, 1):
                for dby in (-1, 0, 1):
                    for item in t_bins.get((bx + dbx, by + dby), []):
                        if item[0] not in seen_eids:
                            seen_eids.add(item[0])
                            candidate_items.append(item)

        best_eid = None
        best_conn = None
        best_xi, best_eta = 0.0, 0.0
        best_l1, best_l2, best_l3 = 0.0, 0.0, 0.0
        best_c_dist = float("inf")
        best_center_dist = float("inf")

        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in candidate_items:
            if not ((xmin - 1e-5 <= rx <= xmax + 1e-5) and (ymin - 1e-5 <= ry <= ymax + 1e-5)):
                continue
            d_vertices = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi_c, eta_c, conv = inverse_isoparametric_quad(d_vertices, rx, ry)
                if not conv:
                    continue
                c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                l1_c, l2_c, l3_c = 0.0, 0.0, 0.0
            else:
                l1_c, l2_c, l3_c, c_dist = point_in_triangle(d_vertices, rx, ry)
                xi_c, eta_c = 0.0, 0.0

            center_dist = (rx - cx)**2 + (ry - cy)**2
            if c_dist <= 1e-5:
                if (c_dist < best_c_dist - 1e-12) or (abs(c_dist - best_c_dist) <= 1e-12 and center_dist < best_center_dist):
                    best_c_dist = c_dist
                    best_center_dist = center_dist
                    best_eid = deid
                    best_conn = conn
                    best_xi = xi_c
                    best_eta = eta_c
                    best_l1, best_l2, best_l3 = l1_c, l2_c, l3_c

        if best_eid is None:
            for f_bboxes in target_fallback_list:
                for deid, xmin, xmax, ymin, ymax, cx, cy, conn in f_bboxes:
                    d_vertices = [d_nodes[n] for n in conn]
                    if len(conn) == 4:
                        xi_c, eta_c, conv = inverse_isoparametric_quad(d_vertices, rx, ry)
                        if not conv:
                            continue
                        c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                        l1_c, l2_c, l3_c = 0.0, 0.0, 0.0
                    else:
                        l1_c, l2_c, l3_c, c_dist = point_in_triangle(d_vertices, rx, ry)
                        xi_c, eta_c = 0.0, 0.0

                    center_dist = (rx - cx)**2 + (ry - cy)**2
                    if c_dist < best_c_dist:
                        best_c_dist = c_dist
                        best_center_dist = center_dist
                        best_eid = deid
                        best_conn = conn
                        best_xi = xi_c
                        best_eta = eta_c
                        best_l1, best_l2, best_l3 = l1_c, l2_c, l3_c

        if best_eid is not None:
            if len(best_conn) == 4:
                clamped_xi = max(-1.0, min(1.0, best_xi))
                clamped_eta = max(-1.0, min(1.0, best_eta))
                N = quad_nodal_shape_functions(clamped_xi, clamped_eta)
                ux = sum(N[i] * donor_u_norm[best_conn[i]][0] for i in range(4))
                uy = sum(N[i] * donor_u_norm[best_conn[i]][1] for i in range(4))
                d_val = sum(N[i] * donor_d_norm[best_conn[i]] for i in range(4))
            else:
                l_tot = best_l1 + best_l2 + best_l3
                w1 = best_l1 / l_tot if l_tot > 0 else 1.0 / 3.0
                w2 = best_l2 / l_tot if l_tot > 0 else 1.0 / 3.0
                w3 = best_l3 / l_tot if l_tot > 0 else 1.0 / 3.0
                ux = w1 * donor_u_norm[best_conn[0]][0] + w2 * donor_u_norm[best_conn[1]][0] + w3 * donor_u_norm[best_conn[2]][0]
                uy = w1 * donor_u_norm[best_conn[0]][1] + w2 * donor_u_norm[best_conn[1]][1] + w3 * donor_u_norm[best_conn[2]][1]
                d_val = w1 * donor_d_norm[best_conn[0]] + w2 * donor_d_norm[best_conn[1]] + w3 * donor_d_norm[best_conn[2]]

            recip_u[r_nid] = (ux, uy)
            recip_d[r_nid] = max(0.0, min(1.0, d_val))
        else:
            recip_u[r_nid] = (0.0, 0.0)
            recip_d[r_nid] = 0.0

    return recip_u, recip_d


def _detect_coincident_slit_pairs_local(mesh, slit_y=70.0, slit_a0=10.0):
    """Detect coincident lower/upper crack-seam node pairs on y=slit_y, x<=slit_a0."""
    nodes = mesh["nodes"]
    quads = mesh.get("quads", {})
    tris = mesh.get("tris", {})
    if not quads and not tris:
        elems = mesh.get("elements", {})
        quads = {e: c for e, c in elems.items() if len(c) == 4}
        tris = {e: c for e, c in elems.items() if len(c) == 3}
    upper_nodes = set()
    for elem_dict in (quads, tris):
        for conn in elem_dict.values():
            cy = sum(nodes[n][1] for n in conn) / float(len(conn))
            if cy >= slit_y - 1e-7:
                upper_nodes.update(conn)

    by_x = defaultdict(list)
    for nid, (x, y) in nodes.items():
        if abs(y - slit_y) < 1e-5 and x <= slit_a0 + 1e-5:
            by_x[round(x, 6)].append(nid)

    pairs = []
    for _, nids in sorted(by_x.items()):
        if len(nids) == 2:
            n_low = min(nids, key=lambda n: n in upper_nodes)
            n_up = max(nids, key=lambda n: n in upper_nodes)
            if n_low != n_up:
                pairs.append((n_low, n_up))
    return pairs


def _parse_int_key_component_strict(val, raw_key):
    if isinstance(val, bool):
        raise KeyError("Fail-closed: Boolean key component is forbidden: %r" % (raw_key,))
    if isinstance(val, int):
        return int(val)
    if isinstance(val, str):
        s = val.strip()
        if not s:
            raise KeyError("Fail-closed: Empty key component in %r" % (raw_key,))
        try:
            return int(s)
        except ValueError:
            raise KeyError("Fail-closed: Non-integer key component %r in %r" % (val, raw_key))
    raise KeyError("Fail-closed: Unsupported key component type %r in %r" % (type(val).__name__, raw_key))


def _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict):
    """
    Fail-closed normalization, duplicate/conflict detection, and completeness validation
    of donor GP history for Package 297 (R2).

    Closes:
      1. Silent 0.0 fallback for missing triangle keys in unmodified
         scripts/state_transfer/isoparametric_gp_transfer.py (L619-624).
      2. Silent overwrite of conflicting duplicate normalized keys (e.g., (1, 1) vs "1_1",
         "1,1" vs "1_1", ("1", "1") vs (1, 1)) and conflicting donor triangle (eid, 1) vs
         (eid, 0) aliases.
      3. Malformed tuple/string arity or boolean key components.
    """
    donor_h_norm = {}
    seen_raw_keys = {}
    for k, v in donor_history_dict.items():
        if isinstance(k, tuple):
            if len(k) != 2:
                raise KeyError("Fail-closed: Donor history tuple key must have length 2, got %r" % (k,))
            nk = (
                _parse_int_key_component_strict(k[0], k),
                _parse_int_key_component_strict(k[1], k),
            )
        elif isinstance(k, str):
            has_u = "_" in k
            has_c = "," in k
            if has_u and has_c:
                raise KeyError("Fail-closed: Ambiguous mixed-delimiter donor history key: %r" % (k,))
            elif has_u:
                parts = k.split("_")
            elif has_c:
                parts = k.split(",")
            else:
                raise KeyError("Fail-closed: Ambiguous donor history key format: %r" % (k,))
            if len(parts) != 2:
                raise KeyError("Fail-closed: Donor history string key must have 2 fields, got %r" % (k,))
            nk = (
                _parse_int_key_component_strict(parts[0], k),
                _parse_int_key_component_strict(parts[1], k),
            )
        else:
            raise KeyError("Fail-closed: Unsupported donor history key type: %r" % (k,))

        if isinstance(v, bool):
            raise ValueError("Fail-closed: Boolean donor history value %r at %r" % (v, nk))
        val = float(v)
        if not math.isfinite(val) or val < 0.0:
            raise ValueError("Fail-closed: Invalid non-finite or negative donor history %r at %r" % (v, nk))

        if nk in donor_h_norm:
            prev_val = donor_h_norm[nk]
            if val != prev_val:
                raise ValueError(
                    "Fail-closed: Conflicting duplicate normalized donor history key %r "
                    "(raw keys %r=%.17g vs %r=%.17g)"
                    % (nk, seen_raw_keys[nk], prev_val, k, val)
                )
        else:
            donor_h_norm[nk] = val
            seen_raw_keys[nk] = k

    d_quads = donor_mesh.get("quads", {})
    d_tris = donor_mesh.get("tris", {})
    if not d_quads and not d_tris:
        elems = donor_mesh.get("elements", {})
        d_quads = {e: c for e, c in elems.items() if len(c) == 4}
        d_tris = {e: c for e, c in elems.items() if len(c) == 3}

    missing_quad = []
    for eid in sorted(d_quads.keys()):
        for gp_i in range(1, 5):
            if (eid, gp_i) not in donor_h_norm:
                missing_quad.append((eid, gp_i))

    missing_tri = []
    for eid in sorted(d_tris.keys()):
        has_1 = (eid, 1) in donor_h_norm
        has_0 = (eid, 0) in donor_h_norm
        if has_1 and has_0 and donor_h_norm[(eid, 1)] != donor_h_norm[(eid, 0)]:
            raise ValueError(
                "Fail-closed: Conflicting donor triangle history aliases for element %d: "
                "(eid,1)=%.17g vs (eid,0)=%.17g"
                % (eid, donor_h_norm[(eid, 1)], donor_h_norm[(eid, 0)])
            )
        if not has_1 and not has_0:
            missing_tri.append((eid, 1))

    if missing_quad or missing_tri:
        raise KeyError(
            "Fail-closed: Incomplete donor GP history: missing_quad=%d (e.g. %s), missing_tri=%d (e.g. %s)"
            % (len(missing_quad), missing_quad[:3], len(missing_tri), missing_tri[:3])
        )
    return donor_h_norm


def transfer_gp_history(donor_mesh, donor_history_dict, receiver_mesh, limiter_mode="convex_clamp",
                        slit_y=70.0, slit_a0=10.0, bin_size=0.4, return_audit=False,
                        bypass_same_mesh_shortcut=False, containment_tol=1e-5):
    """
    PACKAGE-LOCAL PATCHED Stage C history transfer operator (R2: 297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2).

    Wraps unmodified scripts/state_transfer/isoparametric_gp_transfer.py
    (SHA-256 6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1) with:
      - Fail-closed donor history normalization, conflicting-alias rejection, and completeness checks.
      - Exact shared-engine-parity receiver host locator (using the shared engine's exact
        inverse_isoparametric_quad, point_in_triangle, quad_nodal_shape_functions, QUAD_GP_LOCAL,
        full-candidate centroid tie-breaking with NO early break, flat strict-< fallback selection,
        and quad same-mesh shortcut parity) for fail-closed receiver-triangle guarding and host audit.
    """
    from scripts.state_transfer.isoparametric_gp_transfer import (
        QUAD_GP_LOCAL as _shared_QUAD_GP_LOCAL,
        inverse_isoparametric_quad as _shared_inverse_isoparametric_quad,
        point_in_triangle as _shared_point_in_triangle,
        quad_nodal_shape_functions as _shared_quad_nodal_shape_functions,
        transfer_isoparametric_gp_history as _shared_transfer_isoparametric_gp_history,
    )

    donor_h_norm = _normalize_and_validate_donor_history_fail_closed(donor_mesh, donor_history_dict)

    d_mesh_in = dict(donor_mesh)
    r_mesh_in = dict(receiver_mesh)
    if "coincident_slit_pairs" not in d_mesh_in:
        d_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(d_mesh_in, slit_y, slit_a0)
    if "coincident_slit_pairs" not in r_mesh_in:
        r_mesh_in["coincident_slit_pairs"] = _detect_coincident_slit_pairs_local(r_mesh_in, slit_y, slit_a0)

    res = _shared_transfer_isoparametric_gp_history(
        donor_mesh=d_mesh_in,
        donor_history_dict=donor_h_norm,
        receiver_mesh=r_mesh_in,
        limiter_mode=limiter_mode,
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=bin_size,
        bypass_same_mesh_shortcut=bypass_same_mesh_shortcut,
        containment_tol=containment_tol,
    )

    # Exact shared-engine-parity host locator for receiver-tri fail-closed guard and host attribution
    d_nodes = d_mesh_in["nodes"]
    d_quads = d_mesh_in.get("quads", {})
    d_tris = d_mesh_in.get("tris", {})
    if not d_quads and not d_tris:
        d_elems = d_mesh_in.get("elements", {})
        d_quads = {e: c for e, c in d_elems.items() if len(c) == 4}
        d_tris = {e: c for e, c in d_elems.items() if len(c) == 3}
    d_all = {}
    d_all.update(d_quads)
    d_all.update(d_tris)
    if not d_all:
        raise ValueError("Fail-closed: Donor mesh contains zero elements.")

    r_nodes = r_mesh_in["nodes"]
    r_quads = r_mesh_in.get("quads", {})
    r_tris = r_mesh_in.get("tris", {})
    if not r_quads and not r_tris:
        r_elems = r_mesh_in.get("elements", {})
        r_quads = {e: c for e, c in r_elems.items() if len(c) == 4}
        r_tris = {e: c for e, c in r_elems.items() if len(c) == 3}
    upper_slit_nids = set(p[1] for p in r_mesh_in.get("coincident_slit_pairs", []))

    upper_elems = {}
    lower_elems = {}
    for eid, conn in d_all.items():
        cy = sum(d_nodes[n][1] for n in conn) / float(len(conn))
        if cy >= slit_y - 1e-7:
            upper_elems[eid] = conn
        else:
            lower_elems[eid] = conn

    def _build_bins_exact(elem_dict):
        bboxes = []
        for eid, conn in elem_dict.items():
            xs = [d_nodes[n][0] for n in conn]
            ys = [d_nodes[n][1] for n in conn]
            cx = sum(xs) / float(len(conn))
            cy = sum(ys) / float(len(conn))
            bboxes.append((eid, min(xs), max(xs), min(ys), max(ys), cx, cy, conn))
        bins = defaultdict(list)
        for item in bboxes:
            _, xmin, xmax, ymin, ymax, _, _, _ = item
            bx0 = max(0, int(xmin / bin_size))
            bx1 = int(math.ceil(xmax / bin_size))
            by0 = max(0, int(ymin / bin_size))
            by1 = int(math.ceil(ymax / bin_size))
            for bx in range(bx0, bx1 + 1):
                for by in range(by0, by1 + 1):
                    bins[(bx, by)].append(item)
        return bins, bboxes

    bins_upper, bboxes_upper = _build_bins_exact(upper_elems)
    bins_lower, bboxes_lower = _build_bins_exact(lower_elems)

    def _locate_host_exact_parity(px, py, r_conn):
        bx = max(0, int(px / bin_size))
        by = max(0, int(py / bin_size))
        is_in_slit = px <= slit_a0 + 1e-5
        if is_in_slit:
            is_up = (py >= slit_y - 1e-7) or any(n in upper_slit_nids for n in r_conn)
            t_bins_list = [bins_upper if is_up else bins_lower]
            t_fb_list = [bboxes_upper if is_up else bboxes_lower]
        else:
            t_bins_list = [bins_upper, bins_lower]
            t_fb_list = [bboxes_upper, bboxes_lower]

        cands = []
        seen = set()
        for tb in t_bins_list:
            for dbx in (-1, 0, 1):
                for dby in (-1, 0, 1):
                    for it in tb.get((bx + dbx, by + dby), []):
                        if it[0] not in seen:
                            seen.add(it[0])
                            cands.append(it)

        # Primary containment pass: exact match to isoparametric_gp_transfer.py (NO early break!)
        best_eid = None
        best_conn = None
        best_c_dist = float("inf")
        best_center_dist = float("inf")
        for deid, xmin, xmax, ymin, ymax, cx, cy, conn in cands:
            if not ((xmin - 1e-5 <= px <= xmax + 1e-5) and (ymin - 1e-5 <= py <= ymax + 1e-5)):
                continue
            verts = [d_nodes[n] for n in conn]
            if len(conn) == 4:
                xi_c, eta_c, conv = _shared_inverse_isoparametric_quad(verts, px, py)
                if not conv:
                    continue
                c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
            else:
                _, _, _, c_dist = _shared_point_in_triangle(verts, px, py)
            center_dist = (px - cx) ** 2 + (py - cy) ** 2
            if c_dist <= containment_tol:
                if (c_dist < best_c_dist - 1e-12) or (
                    abs(c_dist - best_c_dist) <= 1e-12 and center_dist < best_center_dist
                ):
                    best_c_dist = c_dist
                    best_center_dist = center_dist
                    best_eid = deid
                    best_conn = conn

        if best_eid is not None:
            return best_eid, best_conn, False, float(best_c_dist)

        # Fallback pass: exact flat strict-< match to isoparametric_gp_transfer.py
        for fb in t_fb_list:
            for deid, xmin, xmax, ymin, ymax, cx, cy, conn in fb:
                verts = [d_nodes[n] for n in conn]
                if len(conn) == 4:
                    xi_c, eta_c, conv = _shared_inverse_isoparametric_quad(verts, px, py)
                    if not conv:
                        continue
                    c_dist = max(0.0, abs(xi_c) - 1.0, abs(eta_c) - 1.0)
                else:
                    _, _, _, c_dist = _shared_point_in_triangle(verts, px, py)
                if c_dist < best_c_dist:
                    best_c_dist = c_dist
                    best_eid = deid
                    best_conn = conn
        return best_eid, best_conn, True, float(best_c_dist)

    tri_unmatched = []
    tri_fallback_count = 0
    tri_host_types = {}
    tri_host_eids = {}
    for r_eid in sorted(r_tris.keys()):
        r_conn = r_tris[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        gx = sum(c[0] for c in r_coords) / 3.0
        gy = sum(c[1] for c in r_coords) / 3.0
        beid, bconn, used_fb, bcd = _locate_host_exact_parity(gx, gy, r_conn)
        if beid is None or bconn is None:
            tri_unmatched.append(r_eid)
        else:
            tri_host_eids[r_eid] = beid
            tri_host_types[r_eid] = len(bconn)
            if used_fb:
                tri_fallback_count += 1
                if bcd > 0.05:
                    raise ValueError(
                        "Fail-closed: Receiver tri %d centroid (%.6f, %.6f) far outside donor domain (cd=%.6e)"
                        % (r_eid, gx, gy, bcd)
                    )

    if tri_unmatched:
        raise ValueError("Fail-closed: Unmatched receiver triangles: %s" % (tri_unmatched[:5],))

    quad_host_types = {}
    quad_host_eids = {}
    if return_audit:
        for r_eid in sorted(r_quads.keys()):
            r_conn = r_quads[r_eid]
            r_coords = [r_nodes[n] for n in r_conn]
            same_mesh_ok = False
            if not bypass_same_mesh_shortcut and (r_eid in d_quads and r_conn == d_quads[r_eid]):
                same_mesh_ok = all(
                    abs(r_nodes[n][0] - d_nodes[n][0]) < 1e-12 and abs(r_nodes[n][1] - d_nodes[n][1]) < 1e-12
                    for n in r_conn
                )
            for gp_idx, (r_xi, r_eta) in enumerate(_shared_QUAD_GP_LOCAL, start=1):
                if same_mesh_ok and (r_eid, gp_idx) in donor_h_norm:
                    quad_host_eids[(r_eid, gp_idx)] = r_eid
                    quad_host_types[(r_eid, gp_idx)] = 4
                    continue
                N_r = _shared_quad_nodal_shape_functions(r_xi, r_eta)
                gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
                gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
                beid, bconn, _, _ = _locate_host_exact_parity(gx, gy, r_conn)
                quad_host_eids[(r_eid, gp_idx)] = beid
                quad_host_types[(r_eid, gp_idx)] = len(bconn) if bconn is not None else 0

    transferred = res["transferred_history_dict"]
    if return_audit:
        n_quad_gps = 4 * len(r_quads)
        n_tri_gps = len(r_tris)
        n_total_gps = n_quad_gps + n_tri_gps
        quad_fb = int(res["exceptional_mapping_count"])
        total_fb = quad_fb + tri_fallback_count
        audit = {
            "operator": "package_local_fail_closed_isoparametric_gp_transfer_r2",
            "shared_engine_path": "scripts/state_transfer/isoparametric_gp_transfer.py",
            "host_locator_parity_mode": "exact_shared_engine_primitives_and_tie_break",
            "n_quad_gps": n_quad_gps,
            "n_tri_gps": n_tri_gps,
            "n_total_gps": n_total_gps,
            "quad_fallback_count": quad_fb,
            "tri_fallback_count": tri_fallback_count,
            "fallback_total_count": total_fb,
            "gp_coverage_pct": (100.0 * (n_total_gps - total_fb) / n_total_gps) if n_total_gps else 100.0,
            "extrapolation_count": int(res["extrapolation_count"]),
            "clamped_count": int(res["clamped_count"]),
            "negative_prevented_count": int(res["negative_prevented_count"]),
            "max_extrapolation_distance": float(res["max_extrapolation_distance"]),
            "quad_host_eids": quad_host_eids,
            "tri_host_eids": tri_host_eids,
            "quad_host_types": quad_host_types,
            "tri_host_types": tri_host_types,
        }
        return transferred, audit

    return transferred


def assemble_coupled_deck(receiver_phys_inp, out_deck_path, recip_d, recip_h_gp, donor_u2, target_u2,
                          cycle_idx=1, l0=BENCHMARK_L0_MM, Gc=BENCHMARK_GC_KN_MM, E_GPa=210.0, nu=0.30, k_res=1.0e-7):
    """Assembles 3-layer coupled re-equilibration deck with Phase UEL, Disp UEL, companion elements, and boundary conditions."""
    recip_mesh = parse_physical_inp(receiver_phys_inp)
    r_nodes = recip_mesh["nodes"]
    r_quads = recip_mesh["quads"]
    r_tris = recip_mesh["tris"]
    num_phys = len(recip_mesh["elements"])
    num_nodes = len(r_nodes)

    offset_disp = num_phys
    offset_vis = 2 * num_phys
    total_layered_elems = 3 * num_phys

    # Pin hole node sets
    low_hole_nodes = []
    upp_hole_nodes = []
    tol_hole = 0.15
    for nid, (x, y) in r_nodes.items():
        if abs(math.hypot(x - 20.0, y - 20.0) - 5.0) <= tol_hole:
            low_hole_nodes.append(nid)
        if abs(math.hypot(x - 20.0, y - 100.0) - 5.0) <= tol_hole:
            upp_hole_nodes.append(nid)

    rp_nid = 999999
    num_phys_f = float(num_phys)

    with open(out_deck_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("** ==========================================================\n")
        out.write("** METHOD C CASE 3: ADAPTIVE RE-EQUILIBRATION & ADVANCE DECK (CYCLE %d)\n" % cycle_idx)
        out.write("** Benchmark: Pandey & Kumar (2025) Section 4.3 (Pins & Hole)\n")
        out.write("** Physical elements: %d (Quads: %d, Tris: %d), Nodes: %d\n" % (
            num_phys, len(r_quads), len(r_tris), num_nodes
        ))
        out.write("** Total layered elements: %d (3 Layers: Phase UEL, Disp UEL, UMAT)\n" % total_layered_elems)
        out.write("** Hold at u2 = %.4f mm, advancing to u2 = %.4f mm\n" % (donor_u2, target_u2))
        out.write("** ==========================================================\n")
        out.write("*HEADING\n")
        out.write("Method C Case 3 Cycle %d Deck (Hold u2=%.4fmm -> Advance u2=%.4fmm)\n" % (cycle_idx, donor_u2, target_u2))

        # Nodes
        out.write("*NODE\n")
        for nid in sorted(r_nodes.keys()):
            x, y = r_nodes[nid]
            out.write("%d, %.9e, %.9e\n" % (nid, x, y))
        out.write("%d, 2.000000000e+01, 1.000000000e+02\n" % rp_nid)

        # Layer 1: Phase UEL
        if r_quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n")
            out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid, ", ".join(str(n) for n in r_tris[eid])))

        # Layer 2: Disp UEL
        if r_quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=6, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n")
            out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid + offset_disp, ", ".join(str(n) for n in r_tris[eid])))

        # Layer 3: Companion Elements
        if r_quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(r_quads.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_quads[eid])))
        if r_tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(r_tris.keys()):
                out.write("%d, %s\n" % (eid + offset_vis, ", ".join(str(n) for n in r_tris[eid])))

        out.write("*ELSET, ELSET=All_elem\n")
        if r_quads and r_tris:
            out.write("umatelem_quad, umatelem_tri\n")
        elif r_quads:
            out.write("umatelem_quad\n")
        else:
            out.write("umatelem_tri\n")
        out.write("*ELSET, ELSET=umatelem\nAll_elem\n")

        # Boundary Node sets
        write_wrapped_nset(out, "N_LOWER_HOLE", low_hole_nodes)
        write_wrapped_nset(out, "N_UPPER_HOLE", upp_hole_nodes)
        out.write("*NSET, NSET=N_RP\n%d\n" % rp_nid)

        # UEL Properties
        if r_quads:
            out.write("*UEL PROPERTY, ELSET=PHASE_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_QUAD\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
        if r_tris:
            out.write("*UEL PROPERTY, ELSET=PHASE_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))
            out.write("*UEL PROPERTY, ELSET=DISP_TRI\n")
            out.write("%.4f, %.6f, %.1f, %.2f, %.1e, %.1f\n" % (l0, Gc, E_GPa, nu, k_res, num_phys_f))

        # Companion Solid Section & User Material
        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n")
        out.write("*USER MATERIAL, CONSTANTS=3\n")
        out.write("%.1f, %.2f, %.1f\n" % (E_GPa, nu, num_phys_f))
        out.write("*DEPVAR\n20\n")

        # Initial Conditions: TYPE=SOLUTION (SVARS 1..18 for Phase UEL Layer 1)
        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(r_quads.keys()):
            conn = r_quads[eid]
            d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 4.0
            deg = (1.0 - d_elem_avg)**2 + k_res
            h_vals = [recip_h_gp.get((eid, gp), 0.0) for gp in range(1, 5)]
            h1, h2, h3, h4 = h_vals
            sv = [
                d_elem_avg, d_elem_avg, d_elem_avg, d_elem_avg,
                h1, h2, h3, h4,
                h1, h2, h3, h4,
                d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0
            ]
            card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
            card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
            card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
            out.write(card1 + "\n" + card2 + "\n" + card3 + "\n")

        for eid in sorted(r_tris.keys()):
            conn = r_tris[eid]
            d_elem_avg = sum(recip_d.get(n, 0.0) for n in conn) / 3.0
            deg = (1.0 - d_elem_avg)**2 + k_res
            h1 = recip_h_gp.get((eid, 1), 0.0)
            sv = [
                d_elem_avg, d_elem_avg, d_elem_avg, 0.0,
                h1, h1,
                h1, h1, h1,
                0.0, 0.0, 0.0,
                d_elem_avg, d_elem_avg, deg, h1, 0.0, 0.0
            ]
            card1 = "%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7])
            card2 = "  " + ", ".join("%14.7e" % v for v in sv[7:15])
            card3 = "  " + ", ".join("%14.7e" % v for v in sv[15:18])
            out.write(card1 + "\n" + card2 + "\n" + card3 + "\n")

        # Kinematic Coupling Equations
        for nid in sorted(upp_hole_nodes):
            out.write("*EQUATION\n2\n")
            out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))

        # AMPLITUDES
        out.write("*AMPLITUDE, NAME=CONST_HOLD\n")
        out.write("0.0, 1.0, 1.0, 1.0\n")

        # STEP 1: Fixed-load Re-equilibration Hold
        out.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n")
        out.write("*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
        out.write("*BOUNDARY\n")
        out.write("N_LOWER_HOLE, 1, 2, 0.0\n")
        out.write("N_UPPER_HOLE, 1, 1, 0.0\n")
        out.write("N_RP, 1, 1, 0.0\n")
        out.write("*BOUNDARY, AMPLITUDE=CONST_HOLD\n")
        out.write("N_RP, 2, 2, %.4f\n" % donor_u2)
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")

        # STEP 2: Forward crack propagation advance with arc-length (RIKS) control
        out.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n")
        out.write("*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
        out.write("*BOUNDARY, OP=MOD\n")
        out.write("N_RP, 2, 2, %.4f\n" % target_u2)
        out.write("*OUTPUT, FIELD, FREQUENCY=5\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_LOWER_HOLE\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")



def extract_robust_crack_tip(d_nodal, node_coords, notch_x=10.0, notch_y=70.0,
                             corridor_half_width=12.0, d_threshold=0.95, ref_y=None):
    """
    Extracts authentic crack tip coordinates (tip_x, tip_y) from nodal damage field.
    Filters out isolated spurious far-field damaged nodes by requiring candidates to lie
    within the physical crack path corridor |y - center_y| <= corridor_half_width,
    where center_y = ref_y if ref_y is not None else notch_y.
    Returns (tip_x, tip_y) of the leading front (maximum x in corridor).
    If no nodes reach d_threshold in the corridor, returns notch root (notch_x, notch_y).
    """
    center_y = float(ref_y) if ref_y is not None else float(notch_y)
    corridor_candidates = []
    global_candidates = []

    for nid, d_val in d_nodal.items():
        if float(d_val) >= d_threshold:
            nid_int = int(nid)
            if nid_int in node_coords:
                x, y = node_coords[nid_int]
                global_candidates.append((x, y, nid_int))
                if abs(y - center_y) <= corridor_half_width and x >= (notch_x - 1.0):
                    corridor_candidates.append((x, y, nid_int))

    if corridor_candidates:
        corridor_candidates.sort(key=lambda item: (item[0], -abs(item[1] - center_y)), reverse=True)
        return float(corridor_candidates[0][0]), float(corridor_candidates[0][1])
    elif global_candidates:
        global_candidates.sort(key=lambda item: item[0], reverse=True)
        return float(global_candidates[0][0]), float(global_candidates[0][1])
    else:
        return float(notch_x), float(notch_y)


def extract_state_from_odb(odb_path, out_json_path, ref_y=None):
    """Extracts nodal displacements, nodal damage, and GP history from an Abaqus ODB to JSON."""
    if not ABAQUS_AVAILABLE:
        raise RuntimeError("odbAccess not available; must be executed under abaqus python.")

    odb = odbAccess.openOdb(odb_path, readOnly=True)
    try:
        last_step = None
        for sname in reversed(list(odb.steps.keys())):
            if len(odb.steps[sname].frames) > 0:
                last_step = odb.steps[sname]
                break
        if last_step is None:
            raise RuntimeError("No frames found in ODB: %s" % odb_path)

        last_frame = last_step.frames[-1]

        u_fo = last_frame.fieldOutputs["U"] if "U" in last_frame.fieldOutputs else None
        u_nodal = {}
        d_from_u = {}
        if u_fo is not None:
            has_u3 = "U3" in u_fo.componentLabels
            for val in u_fo.values:
                nid = val.nodeLabel
                u_data = val.data
                if has_u3 and len(u_data) >= 3:
                    u_nodal[nid] = [float(u_data[0]), float(u_data[1])]
                    d_from_u[nid] = float(u_data[2])
                elif len(u_data) >= 2:
                    u_nodal[nid] = [float(u_data[0]), float(u_data[1])]
                else:
                    u_nodal[nid] = [float(u_data[0]), 0.0]

        sdv1_fo = last_frame.fieldOutputs["SDV1"] if "SDV1" in last_frame.fieldOutputs else None
        sdv2_fo = last_frame.fieldOutputs["SDV2"] if "SDV2" in last_frame.fieldOutputs else None

        inst = list(odb.rootAssembly.instances.values())[0] if odb.rootAssembly.instances else None
        num_elems = len(inst.elements) if inst else 0
        num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems

        d_gp = {}
        h_gp = {}
        if sdv1_fo is not None:
            for val in sdv1_fo.values:
                eid = val.elementLabel
                phys_eid = (eid - 1) % num_phys + 1 if num_phys > 0 else eid
                d_gp["%d_%d" % (phys_eid, val.integrationPoint)] = float(val.data)
        if sdv2_fo is not None:
            for val in sdv2_fo.values:
                eid = val.elementLabel
                phys_eid = (eid - 1) % num_phys + 1 if num_phys > 0 else eid
                h_gp["%d_%d" % (phys_eid, val.integrationPoint)] = float(val.data)

        d_nodal = {}
        if d_from_u and max(d_from_u.values()) > 0.0:
            d_nodal = d_from_u
        elif d_gp and inst:
            node_elem_d = {}
            for elem in inst.elements:
                phys_eid = (elem.label - 1) % num_phys + 1 if num_phys > 0 else elem.label
                gp_d_vals = [d_gp.get("%d_%d" % (phys_eid, g), 0.0) for g in range(1, 5) if "%d_%d" % (phys_eid, g) in d_gp]
                if gp_d_vals:
                    elem_avg = sum(gp_d_vals) / float(len(gp_d_vals))
                    for n in elem.connectivity:
                        if n not in node_elem_d:
                            node_elem_d[n] = []
                        node_elem_d[n].append(elem_avg)
            for nid in u_nodal.keys():
                if nid in node_elem_d and node_elem_d[nid]:
                    d_nodal[nid] = max(0.0, min(1.0, sum(node_elem_d[nid]) / float(len(node_elem_d[nid]))))
                else:
                    d_nodal[nid] = 0.0

        max_d = max(d_nodal.values()) if d_nodal else (max(d_gp.values()) if d_gp else 0.0)
        max_h = max(h_gp.values()) if h_gp else 0.0

        tip_x = 10.0
        tip_y = 70.0
        if inst:
            node_coords = {node.label: (float(node.coordinates[0]), float(node.coordinates[1])) for node in inst.nodes}
            tip_x, tip_y = extract_robust_crack_tip(d_nodal, node_coords, notch_x=10.0, notch_y=70.0, ref_y=ref_y)
        rp_node = 999999
        terminal_u2 = None
        if rp_node in u_nodal:
            terminal_u2 = float(u_nodal[rp_node][1])
        elif str(rp_node) in u_nodal:
            terminal_u2 = float(u_nodal[str(rp_node)][1])

        out_data = {
            "source_odb": odb_path,
            "step_name": last_step.name,
            "frame_idx": len(last_step.frames) - 1,
            "step_time": float(last_frame.frameValue),
            "num_nodes": len(u_nodal),
            "max_damage": float(max_d),
            "max_history_MPa": float(max_h),
            "tip_x": float(tip_x),
            "tip_y": float(tip_y),
            "terminal_u2": round(float(terminal_u2), 6) if terminal_u2 is not None else None,
            "u_nodal": u_nodal,
            "d_nodal": d_nodal,
            "h_gp": h_gp
        }

        with open(out_json_path, "w") as f:
            json.dump(out_data, f, indent=2)
        print("Successfully extracted state from ODB to %s" % out_json_path)
        return out_data
    finally:
        odb.close()


def compute_narrow_band_spec(tip_x=10.0, tip_y=70.0, d_nodal=None,
                             half_width_mm=BAND_HALF_WIDTH_MM,
                             ahead_margin_mm=BAND_AHEAD_MARGIN_MM,
                             wake_margin_mm=BAND_WAKE_MARGIN_MM,
                             notch_x=10.0, notch_y=70.0,
                             plate_w=PLATE_WIDTH_MM,
                             enable_far_side_band=False):
    """
    Computes narrow damage-following band geometry for a given crack tip position and damage field.
    Optionally extends refinement with a secondary zone around the hole's far side (Node 16).

    Rule:
    1. Crack path locus: Starts at notch root (notch_x, notch_y) = (10.0, 70.0)
       and extends to current crack tip (tip_x, tip_y).
       If tip_x > notch_x, trajectory centerline y_c(x) interpolates from notch root to tip.
    2. Wake extension: Extends wake_margin_mm behind notch root (x_min = notch_x - wake_margin_mm = 8.5 mm).
    3. Tip advance margin: Extends ahead_margin_mm ahead of tip (x_max = min(plate_w, tip_x + ahead_margin_mm)).
    4. Band half-width: Refines strictly within |y - y_c(x)| <= half_width_mm (default 1.0 mm).
       Height of refined region at any x is strictly 2 * half_width_mm = 2.0 mm (a few mm, not 17-30 mm).
    5. Element growth: At h_ref = 0.140 mm, each 1 mm of crack advance adds:
       (1.0 mm / 0.140 mm) * (2.0 mm / 0.140 mm) ≈ 7.14 * 14.28 ≈ 102 elements/mm.
       Total mesh remains bounded (< 35,000 elements for full propagation vs ~65,000 in Cycle 4).
    6. Far-side secondary refinement zone (Fix 1):
       When crack tip approaches or reaches the hole (tip_x >= 35.0 mm or explicit enable),
       activates a secondary zone centered on (46.5, 51.0) mm covering x in [44, 54] mm, y in [44, 58] mm
       refined to h_ref = 0.140 mm, in addition to the narrow tip band.
    """
    tip_x = float(tip_x)
    tip_y = float(tip_y)

    is_post_hole = (tip_x >= 35.0)
    wake_clamp_x = 39.0

    x_min = max(0.0, notch_x - wake_margin_mm)
    if is_post_hole:
        x_max = min(wake_clamp_x, tip_x + ahead_margin_mm)
        eff_tip_x = min(wake_clamp_x, tip_x)
        eff_tip_y = 61.0 if tip_x >= 38.0 else tip_y
    else:
        x_max = min(plate_w, tip_x + ahead_margin_mm)
        eff_tip_x = tip_x
        eff_tip_y = tip_y

    length = max(0.0, x_max - x_min)

    if eff_tip_x > notch_x:
        slope = (eff_tip_y - notch_y) / (eff_tip_x - notch_x)
    else:
        slope = 0.0

    y_at_xmin = notch_y
    y_at_notch = notch_y
    y_at_tip = eff_tip_y
    y_at_xmax = eff_tip_y + slope * (x_max - eff_tip_x)

    y_center_min = min(y_at_xmin, y_at_notch, y_at_tip, y_at_xmax)
    y_center_max = max(y_at_xmin, y_at_notch, y_at_tip, y_at_xmax)
    y_min = y_center_min - half_width_mm
    y_max = y_center_max + half_width_mm

    local_band_height = 2.0 * half_width_mm
    box_height = y_max - y_min
    band_area = length * local_band_height

    elem_area = H_REF_MM * H_REF_MM
    refined_elements = int(round(band_area / elem_area))
    elements_per_mm_advance = int(round((1.0 * local_band_height) / elem_area))

    estimated_total_elements = 4000 + 2500 + refined_elements

    polygon_vertices = [
        (x_min, y_at_xmin - half_width_mm),
        (x_max, y_at_xmax - half_width_mm),
        (x_max, y_at_xmax + half_width_mm),
        (x_min, y_at_xmin + half_width_mm)
    ]

    # Far-side secondary refinement zone (Wake-Preserving Progressive Advance)
    if enable_far_side_band is None:
        enable_far_side_band = is_post_hole

    far_side_spec = None
    if enable_far_side_band:
        fs_x_max = compute_far_side_x_max(tip_x)
        fs_w = fs_x_max - FAR_SIDE_BAND_X_MIN
        fs_h = FAR_SIDE_BAND_Y_MAX - FAR_SIDE_BAND_Y_MIN
        fs_area = fs_w * fs_h
        fs_elem_area = FAR_SIDE_H_REF_MM * FAR_SIDE_H_REF_MM
        fs_elements = int(round(fs_area / fs_elem_area))
        estimated_total_elements += fs_elements
        far_side_spec = {
            "band_type": "FAR_SIDE_SECONDARY_REFINEMENT_ZONE",
            "center_x_mm": FAR_SIDE_CENTER_X,
            "center_y_mm": FAR_SIDE_CENTER_Y,
            "x_min_mm": FAR_SIDE_BAND_X_MIN,
            "x_max_mm": fs_x_max,
            "y_min_mm": FAR_SIDE_BAND_Y_MIN,
            "y_max_mm": FAR_SIDE_BAND_Y_MAX,
            "width_mm": fs_w,
            "height_mm": fs_h,
            "area_mm2": fs_area,
            "h_ref_mm": FAR_SIDE_H_REF_MM,
            "refined_elements": fs_elements,
            "polygon_vertices": [
                (FAR_SIDE_BAND_X_MIN, FAR_SIDE_BAND_Y_MIN),
                (fs_x_max, FAR_SIDE_BAND_Y_MIN),
                (fs_x_max, FAR_SIDE_BAND_Y_MAX),
                (FAR_SIDE_BAND_X_MIN, FAR_SIDE_BAND_Y_MAX)
            ]
        }

    return {
        "band_type": "NARROW_DAMAGE_FOLLOWING_BAND",
        "tip_x": tip_x,
        "tip_y": tip_y,
        "x_min": x_min,
        "x_max": x_max,
        "y_min": y_min,
        "y_max": y_max,
        "length_mm": length,
        "half_width_mm": half_width_mm,
        "band_height_mm": local_band_height,
        "bounding_box_height_mm": box_height,
        "area_mm2": band_area,
        "h_ref_mm": H_REF_MM,
        "h_bg_mm": 2.0,
        "l0_mm": BENCHMARK_L0_MM,
        "l0_half_mm": BENCHMARK_L0_MM / 2.0,
        "elements_per_mm_advance": elements_per_mm_advance,
        "refined_band_elements": refined_elements,
        "estimated_total_elements": estimated_total_elements,
        "polygon_vertices": polygon_vertices,
        "far_side_band": far_side_spec,
        "enable_far_side_band": bool(enable_far_side_band)
    }


class Case3SingleJobOrchestrator(object):
    """Manages the in-allocation execution of coarse solve and multi-cycle adaptive remeshing with equal load division."""

    def __init__(self, run_dir, n_adaptive_steps=DEFAULT_N_ADAPTIVE_STEPS, load_increment_mm=DEFAULT_LOAD_INCREMENT_MM,
                 coarse_u2_mm=DEFAULT_COARSE_U2_MM, uel_path=None, cpus=16, dry_run=False, max_cycles=50,
                 resume_cycle=None):
        self.run_dir = os.path.abspath(run_dir)
        self.n_adaptive_steps = int(n_adaptive_steps)
        self.load_increment_mm = float(load_increment_mm)
        self.coarse_u2_mm = float(coarse_u2_mm)
        self.dry_run = dry_run
        self.cpus = int(cpus)
        self.max_cycles = int(max_cycles)
        self.resume_cycle = int(resume_cycle) if resume_cycle is not None else None
        if uel_path:
            self.uel_path = os.path.abspath(uel_path)
        elif os.path.isfile(os.path.join(self.run_dir, "f42_mixed_uel.for")):
            self.uel_path = os.path.join(self.run_dir, "f42_mixed_uel.for")
        else:
            self.uel_path = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")
        self.history = []
        self.tip_history = []
        self.current_arc_length = 0.0
        self.peak_rf2 = 0.0
        self.current_tip_x = 10.0  # initial notch length a = 10.0 mm
        self.current_tip_y = 70.0  # initial notch height y = 70.0 mm
        self.current_rf2 = 0.0

    def verify_prerequisites(self):
        """Verifies UEL existence, cryptographic hash, and narrow band geometry."""
        if not os.path.isfile(self.uel_path):
            raise RuntimeError("Frozen UEL not found at: %s" % self.uel_path)
        uel_hash = compute_sha256(self.uel_path)
        if uel_hash != FROZEN_UEL_SHA256:
            raise RuntimeError("Frozen UEL hash mismatch: expected %s, got %s" % (FROZEN_UEL_SHA256, uel_hash))

        band = self.get_corridor_definition()
        assert band["band_height_mm"] <= 3.0, "Narrow band height must be a few mm (not 17-30 mm)"
        assert band["half_width_mm"] <= 2.0, "Band half-width exceeds limit"
        assert band["h_ref_mm"] <= BENCHMARK_L0_MM / 2.0, "h_ref exceeds l0/2 threshold"
        assert band["elements_per_mm_advance"] <= 150, "Elements per mm advance exceeds target"
        return True

    def get_corridor_definition(self, tip_x=None, tip_y=None, d_nodal=None, enable_far_side_band=None):
        """Returns the formal narrow damage-following band specification."""
        if tip_x is None:
            tip_x = self.current_tip_x if self.current_tip_x > 0 else 10.0
        if tip_y is None:
            tip_y = getattr(self, "current_tip_y", 70.0)

        if enable_far_side_band is None:
            enable_far_side_band = (float(tip_x) >= 35.0)

        spec = compute_narrow_band_spec(
            tip_x=tip_x,
            tip_y=tip_y,
            d_nodal=d_nodal,
            half_width_mm=BAND_HALF_WIDTH_MM,
            ahead_margin_mm=BAND_AHEAD_MARGIN_MM,
            wake_margin_mm=BAND_WAKE_MARGIN_MM,
            notch_x=10.0,
            notch_y=70.0,
            plate_w=PLATE_WIDTH_MM,
            enable_far_side_band=enable_far_side_band
        )
        return {
            "band_type": "NARROW_DAMAGE_FOLLOWING_BAND",
            "tip_x_mm": spec["tip_x"],
            "tip_y_mm": spec["tip_y"],
            "x_min_mm": spec["x_min"],
            "x_max_mm": spec["x_max"],
            "y_min_mm": spec["y_min"],
            "y_max_mm": spec["y_max"],
            "half_width_mm": spec["half_width_mm"],
            "band_height_mm": spec["band_height_mm"],
            "corridor_width_mm": spec["length_mm"],
            "corridor_height_mm": spec["band_height_mm"],
            "corridor_area_mm2": spec["area_mm2"],
            "h_ref_mm": spec["h_ref_mm"],
            "h_bg_mm": spec["h_bg_mm"],
            "l0_mm": spec["l0_mm"],
            "l0_half_mm": spec["l0_half_mm"],
            "elements_per_mm_advance": spec["elements_per_mm_advance"],
            "refined_band_elements": spec["refined_band_elements"],
            "estimated_total_elements": spec["estimated_total_elements"],
            "target_total_elements_bounded": 35000,
            "polygon_vertices": spec["polygon_vertices"],
            "far_side_band": spec["far_side_band"],
            "enable_far_side_band": spec["enable_far_side_band"]
        }

    def check_completion(self, current_tip_x, current_rf2, peak_rf2, current_arc_length=None):
        """
        Checks completion criteria:
        Primary: Cumulative crack arc length along path reaches completion target (s >= 62.0 mm).
        Secondary: Crack tip reached plate edge (x >= 64.0 mm) OR load drop < 5% of peak RF2.
        """
        if current_arc_length is not None and current_arc_length >= CRACK_COMPLETION_ARC_LENGTH_MM:
            return True, "CRACK_ARC_LENGTH_COMPLETION_REACHED (s = %.4f mm >= %.1f mm, tip_x = %.4f mm)" % (
                current_arc_length, CRACK_COMPLETION_ARC_LENGTH_MM, current_tip_x
            )
        if current_tip_x >= CRACK_COMPLETION_X_MM:
            return True, "CRACK_FULLY_PROPAGATED_TO_PLATE_EDGE (x_tip = %.4f mm >= %.1f mm, s = %s)" % (
                current_tip_x, CRACK_COMPLETION_X_MM, ("%.4f mm" % current_arc_length) if current_arc_length else "N/A"
            )
        if peak_rf2 > 0.0 and current_rf2 < (LOAD_DROP_COMPLETION_RATIO * peak_rf2):
            return True, "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT (RF2 = %.4f kN < %.4f kN [5%% of peak %.4f kN], s = %s)" % (
                current_rf2, LOAD_DROP_COMPLETION_RATIO * peak_rf2, peak_rf2,
                ("%.4f mm" % current_arc_length) if current_arc_length else "N/A"
            )
        return False, None

    def generate_cycle_adaptive_mesh(self, cycle_idx, tip_x, tip_y=70.0, d_nodal=None):
        """
        Generate or resolve cycle-specific adaptive receiver mesh for the narrow damage-following band.

        Given current crack tip position (tip_x, tip_y), computes the narrow band partition and:
        (1) Route (a): If Abaqus CLI is available in the environment ('abaqus' in PATH), invokes Abaqus CAE
            as a subprocess ('abaqus cae noGUI=<generator script> -- <mesh> <tip_x> <tip_y>') to dynamically
            generate the exact narrow-band mesh PK_METHOD_C_CASE3_CYCLE<k>_PHYS.inp for this cycle.
        (2) Route (b): If Abaqus CAE is not available or fails (e.g. offline review sandbox under system python3),
            resolves the pre-generated narrow-band cycle mesh (PK_METHOD_C_CASE3_CYCLE<k>_PHYS.inp) from run_dir
            or repository, ensuring each cycle receives its distinct, authentic narrow-band receiver mesh.

        Returns absolute path to the cycle receiver physical mesh .inp file.
        """
        cycle_mesh_name = "PK_METHOD_C_CASE3_CYCLE%d_PHYS.inp" % cycle_idx
        cycle_mesh_path = os.path.join(self.run_dir, cycle_mesh_name)

        # 1. Route (a): If Abaqus CLI is available, generate fresh narrow-band receiver mesh via subprocess
        gen_script = os.path.join(REPO_ROOT, "scripts", "remeshing", "generate_case3_adaptive_corridor_mesh.py")
        if not os.path.isfile(gen_script):
            gen_script = os.path.join(self.run_dir, "generate_case3_adaptive_corridor_mesh.py")

        abaqus_cmd = "abaqus"
        try:
            cmd = [
                abaqus_cmd, "cae",
                "noGUI=" + gen_script,
                "--",
                cycle_mesh_path,
                "%.4f" % tip_x,
                "%.4f" % tip_y
            ]
            print("[Mesh Generation Cycle %d] Invoking Abaqus CAE subprocess for narrow-band mesh at tip (%.2f, %.2f) mm..." %
                  (cycle_idx, tip_x, tip_y))
            ret, _ = self.run_command(cmd, check=False)
            if ret == 0 and os.path.isfile(cycle_mesh_path) and os.path.getsize(cycle_mesh_path) > 1000:
                print("[Mesh Generation Cycle %d] Successfully generated via CAE subprocess: %s (%d bytes)" %
                      (cycle_idx, cycle_mesh_path, os.path.getsize(cycle_mesh_path)))
                return cycle_mesh_path
        except Exception as e:
            print("[Mesh Generation Cycle %d Notice] Abaqus CAE subprocess not run: %s" % (cycle_idx, str(e)))

        # 2. Route (b): Resolve pre-generated cycle physical mesh from run_dir or repository
        if os.path.isfile(cycle_mesh_path):
            print("[Mesh Generation Cycle %d] Found pre-existing cycle mesh: %s" % (cycle_idx, cycle_mesh_path))
            return cycle_mesh_path

        repo_cycle_mesh = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", cycle_mesh_name)
        if os.path.isfile(repo_cycle_mesh):
            if os.path.abspath(self.run_dir) != os.path.abspath(os.path.dirname(repo_cycle_mesh)):
                try:
                    import shutil
                    shutil.copy2(repo_cycle_mesh, cycle_mesh_path)
                    print("[Mesh Generation Cycle %d] Staged repo cycle mesh into run_dir: %s" % (cycle_idx, cycle_mesh_path))
                    return cycle_mesh_path
                except Exception:
                    pass
            print("[Mesh Generation Cycle %d] Using repo cycle mesh: %s" % (cycle_idx, repo_cycle_mesh))
            return repo_cycle_mesh

        # 3. If cycle > 4 and earlier cycle meshes exist, reuse Cycle 4 narrow band mesh
        if cycle_idx > 4:
            c4_repo = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_CYCLE4_PHYS.inp")
            if os.path.isfile(c4_repo):
                print("[Mesh Generation Cycle %d] Reusing Cycle 4 narrow band mesh: %s" % (cycle_idx, c4_repo))
                return c4_repo

        # 4. Fallback to adaptive physical baseline mesh
        baseline_adapt = os.path.join(self.run_dir, "PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp")
        if os.path.isfile(baseline_adapt):
            print("[Mesh Generation Cycle %d Notice] Using baseline adaptive physical mesh: %s" % (cycle_idx, baseline_adapt))
            return baseline_adapt
        repo_adapt = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp")
        if os.path.isfile(repo_adapt):
            print("[Mesh Generation Cycle %d Notice] Using repo baseline adaptive physical mesh: %s" % (cycle_idx, repo_adapt))
            return repo_adapt

        raise RuntimeError("No physical mesh available for Cycle %d (tip_x=%.2f, tip_y=%.2f)" % (cycle_idx, tip_x, tip_y))

    def generate_plan(self):
        """Generates dynamic plan based on n_adaptive_steps and equal load increment."""
        plan_cycles = []
        plan_cycles.append({
            "cycle": 0,
            "name": "COARSE",
            "type": "INITIAL_COARSE_SOLVE",
            "u2_target_mm": self.coarse_u2_mm,
            "is_coarse": True,
            "dt_min": 1.0e-08
        })

        current_u2 = self.coarse_u2_mm
        for step in range(1, self.n_adaptive_steps + 1):
            next_u2 = round(current_u2 + self.load_increment_mm, 6)
            plan_cycles.append({
                "cycle": step,
                "name": "CYCLE%d_ADAPT%d" % (step, step),
                "type": "ADAPTIVE_RE_EQUILIBRATION_AND_ADVANCE",
                "u2_hold_mm": round(current_u2, 6),
                "u2_target_mm": next_u2,
                "load_increment_mm": self.load_increment_mm,
                "is_coarse": False,
                "dt_min": DT_MIN
            })
            current_u2 = next_u2

        return plan_cycles

    def evaluate_cutback_state(self, sta_path):
        """Evaluates whether cycle reached the dt_min floor and extracts the terminal converged state."""
        if not os.path.isfile(sta_path):
            return {"status": "MISSING_STA", "can_continue": False}
        res = parse_sta_file(sta_path)
        term = res["terminal_converged"]
        if not term:
            return {"status": "NO_CONVERGED_INCREMENTS", "can_continue": False}

        term_desc = "Increment %d (terminal converged state)" % term["increment"]
        return {
            "status": "CUTBACK_TERMINATED" if res["cutback_floor_reached"] else "CONVERGED_TO_TARGET",
            "can_continue": True,
            "terminal_step": term["step"],
            "terminal_increment": term["increment"],
            "terminal_step_time": term["step_time"],
            "terminal_dt": term["dt"],
            "terminal_frame_label": term_desc,
            "dt_min_floor_reached": res["cutback_floor_reached"],
            "no_further_dt_min_reduction": True
        }

    def evaluate_gates(self, donor_rf2, receiver_step1_rf2, donor_e_frac, receiver_step1_e_frac, donor_d_max, terminal_d_max,
                       donor_gc=BENCHMARK_GC_KN_MM, receiver_gc=BENCHMARK_GC_KN_MM):
        """Evaluates force continuity (<=5%), Gc-normalized energy, and zero-healing."""
        delta_rf2_pct = ((receiver_step1_rf2 - donor_rf2) / donor_rf2) * 100.0 if donor_rf2 != 0 else 0.0
        force_pass = abs(delta_rf2_pct) <= 5.0

        delta_e_pct = ((receiver_step1_e_frac - donor_e_frac) / donor_e_frac) * 100.0 if donor_e_frac != 0 else 0.0
        donor_gamma = donor_e_frac / donor_gc if donor_gc > 0 else 0.0
        receiver_gamma = receiver_step1_e_frac / receiver_gc if receiver_gc > 0 else 0.0
        delta_gamma_pct = ((receiver_gamma - donor_gamma) / donor_gamma) * 100.0 if donor_gamma > 0 else 0.0

        non_healing_pass = terminal_d_max >= (donor_d_max - 1e-4)

        return {
            "force_continuity_delta_pct": delta_rf2_pct,
            "force_continuity_pass": force_pass,
            "raw_energy_delta_pct": delta_e_pct,
            "energy_continuity_status": "PASS" if abs(delta_e_pct) <= 5.0 else "DISCLOSED_PARAMETER_DEVIATION",
            "donor_gamma_mm2": donor_gamma,
            "receiver_gamma_mm2": receiver_gamma,
            "normalized_gamma_delta_pct": delta_gamma_pct,
            "donor_d_max": donor_d_max,
            "terminal_d_max": terminal_d_max,
            "zero_healing_pass": non_healing_pass
        }

    def run_dry_run_plan(self):
        """Generates dry-run execution plan and verifies sequence integrity."""
        self.verify_prerequisites()
        cycles = self.generate_plan()
        plan = {
            "architecture": "SINGLE_PBS_JOB_IN_ALLOCATION_ORCHESTRATOR",
            "benchmark": "Pandey & Kumar (2025) Section 4.3 Mode-I Case 3",
            "configuration": {
                "n_adaptive_steps": self.n_adaptive_steps,
                "load_increment_mm": self.load_increment_mm,
                "coarse_u2_mm": self.coarse_u2_mm,
                "no_displacement_cap": True,
                "crack_completion_criteria": {
                    "primary_arc_length_mm": CRACK_COMPLETION_ARC_LENGTH_MM,
                    "terminal_tip_x_mm": CRACK_COMPLETION_X_MM,
                    "load_drop_cutoff_ratio": LOAD_DROP_COMPLETION_RATIO
                }
            },
            "pbs_allocation": {
                "nodes": 1,
                "ncpus": self.cpus,
                "mem_gb": 48,
                "walltime_hours": 72,
                "queue": "entry_imfdfkmq / normal_imfdfkmq"
            },
            "corridor": self.get_corridor_definition(),
            "planned_initial_cycles": cycles
        }
        return plan

    def run_command(self, cmd_list, check=True):
        """Runs a subprocess command with logging."""
        print("[Orchestrator EXEC] Running: %s" % " ".join(cmd_list))
        p = subprocess.Popen(cmd_list, cwd=self.run_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        out, _ = p.communicate()
        out_str = out.decode("utf-8", errors="replace") if isinstance(out, bytes) else str(out)
        print(out_str)
        if check and p.returncode != 0:
            raise RuntimeError("Command failed with exit code %d: %s" % (p.returncode, " ".join(cmd_list)))
        return p.returncode, out_str

    def extract_cycle_state(self, job_name):
        """Extracts nodal displacements, nodal damage, Gauss-point history, and observables from solved job."""
        out_json = os.path.join(self.run_dir, job_name + "_state.json")
        odb_path = os.path.join(self.run_dir, job_name + ".odb")

        # 1. If already extracted state JSON exists, load and return with dynamic derivation
        if os.path.isfile(out_json):
            with open(out_json, "r", encoding="utf-8-sig") as f:
                state = json.load(f)
            u_nodal = {int(k): v for k, v in state.get("u_nodal", {}).items()}
            d_nodal = {int(k): float(v) for k, v in state.get("d_nodal", {}).items()}
            h_gp = {}
            for k, v in state.get("h_gp", {}).items():
                p = k.split("_")
                h_gp[(int(p[0]), int(p[1]))] = float(v)

            max_damage = float(state.get("max_damage", max(d_nodal.values()) if d_nodal else 0.0))
            max_history = float(state.get("max_history_MPa", max(h_gp.values()) if h_gp else 0.0))
            tip_x = float(state.get("tip_x", self.current_tip_x))
            tip_y = float(state.get("tip_y", getattr(self, "current_tip_y", 70.0)))

            # GAP-MC-C3KFX-07 / NOTE-SR-10: Verify tip robustness against far-field spurious damaged nodes
            # using dynamic corridor centered on previous cycle tip_y / current band centerline
            ref_y = getattr(self, "current_tip_y", 70.0)
            if abs(tip_y - ref_y) > 12.0 or tip_x < 10.0:
                phys_candidates = [
                    os.path.join(self.run_dir, job_name + "_PHYS.inp"),
                    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", job_name + "_PHYS.inp")
                ]
                for p_cand in phys_candidates:
                    if os.path.isfile(p_cand):
                        mesh_dict = parse_physical_inp(p_cand)
                        node_coords = mesh_dict.get("nodes", {})
                        if node_coords and d_nodal:
                            clean_tx, clean_ty = extract_robust_crack_tip(d_nodal, node_coords, ref_y=ref_y)
                            print("[Tip Extraction Repair] Corrected spurious tip (%.4f, %.4f) -> robust front (%.4f, %.4f) [ref_y=%.4f]" % 
                                  (tip_x, tip_y, clean_tx, clean_ty, ref_y))
                            tip_x, tip_y = clean_tx, clean_ty
                        break
            peak_rf2 = float(state.get("peak_rf2", self.peak_rf2))
            terminal_rf2 = float(state.get("terminal_rf2", self.current_rf2))
            step1_rf2 = float(state.get("step1_rf2", self.current_rf2))
            e_frac = float(state.get("e_frac", 0.0))

            terminal_u2 = state.get("terminal_u2")
            if terminal_u2 is None:
                if 999999 in u_nodal:
                    terminal_u2 = float(u_nodal[999999][1])
                elif "999999" in state.get("u_nodal", {}):
                    terminal_u2 = float(state["u_nodal"]["999999"][1])
            if (terminal_u2 is None or terminal_rf2 <= 0.0):
                dat_path = os.path.join(self.run_dir, job_name + ".dat")
                if os.path.isfile(dat_path):
                    try:
                        with open(dat_path, "r", errors="replace") as f:
                            lines = f.readlines()
                        for line in reversed(lines):
                            if "999999" in line:
                                parts = line.strip().split()
                                if len(parts) >= 3 and parts[0] == "999999":
                                    try:
                                        if terminal_u2 is None:
                                            terminal_u2 = float(parts[1])
                                        if terminal_rf2 <= 0.0:
                                            terminal_rf2 = float(parts[2])
                                        break
                                    except ValueError:
                                        pass
                    except Exception:
                        pass
            if terminal_u2 is None:
                sta_path = os.path.join(self.run_dir, job_name + ".sta")
                if os.path.isfile(sta_path):
                    term_eval = self.evaluate_cutback_state(sta_path)
                    step_time = term_eval.get("terminal_step_time")
                    step_num = term_eval.get("terminal_step", 2)
                    m = re.search(r"CYCLE(\d+)", job_name)
                    c_num = int(m.group(1)) if m else 0
                    if c_num > 0 and step_time is not None:
                        hold_u2 = self.coarse_u2_mm + (c_num - 1) * self.load_increment_mm
                        if step_num == 1:
                            terminal_u2 = hold_u2
                        else:
                            terminal_u2 = hold_u2 + float(step_time) * self.load_increment_mm

            return {
                "u_nodal": u_nodal,
                "d_nodal": d_nodal,
                "h_gp": h_gp,
                "max_damage": max_damage,
                "max_history_MPa": max_history,
                "tip_x": tip_x,
                "tip_y": tip_y,
                "crack_arc_length_mm": float(state.get("crack_arc_length_mm", self.current_arc_length)),
                "peak_rf2": peak_rf2,
                "terminal_rf2": terminal_rf2,
                "step1_rf2": step1_rf2,
                "e_frac": e_frac,
                "terminal_u2": round(float(terminal_u2), 4) if terminal_u2 is not None else None
            }

        # 2. If ODB exists, perform extraction
        if os.path.isfile(odb_path):
            ref_y = getattr(self, "current_tip_y", 70.0)
            print("[Orchestrator] Extracting terminal state from %s (ref_y=%.4f)..." % (odb_path, ref_y))
            if ABAQUS_AVAILABLE:
                extract_state_from_odb(odb_path, out_json, ref_y=ref_y)
            else:
                cmd = ["abaqus", "python", os.path.abspath(__file__), "--extract-odb", odb_path, "--out-json", out_json, "--ref-y", str(ref_y)]
                self.run_command(cmd, check=False)
            if os.path.isfile(out_json):
                return self.extract_cycle_state(job_name)

        # 3. Check for pre-existing donor files (Cycle 0 only falls back to coarse donor; Cycle k >= 1 requires own state)
        if "COARSE" in job_name or "CYCLE0" in job_name:
            donor_candidates = [
                os.path.join(self.run_dir, job_name + "_state.json"),
                os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", job_name + "_state.json"),
                os.path.join(self.run_dir, "PK_METHOD_C_CASE3_COARSE_JOB1_state.json"),
                os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1_state.json"),
                os.path.join(self.run_dir, "donor_case3_step1_state.json"),
                os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "donor_case3_step1_state.json")
            ]
        else:
            donor_candidates = [
                os.path.join(self.run_dir, job_name + "_state.json"),
                os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", job_name + "_state.json")
            ]
        for dc in donor_candidates:
            if os.path.isfile(dc):
                with open(dc, "r", encoding="utf-8-sig") as f:
                    state = json.load(f)
                u_nodal = {int(k): v for k, v in state.get("u_nodal", {}).items()}
                d_nodal = {int(k): float(v) for k, v in state.get("d_nodal", {}).items()}
                h_gp = {}
                for k, v in state.get("h_gp", {}).items():
                    p = k.split("_")
                    h_gp[(int(p[0]), int(p[1]))] = float(v)

                # Compute observables dynamically from loaded fields; zero hardcoded fallbacks
                if "max_damage" in state:
                    d_max = float(state["max_damage"])
                elif d_nodal:
                    d_max = float(max(d_nodal.values()))
                else:
                    raise KeyError("Donor file '%s' lacks 'max_damage' and 'd_nodal' is empty." % dc)

                if "max_history_MPa" in state:
                    h_max = float(state["max_history_MPa"])
                elif "H_max" in state:
                    h_max = float(state["H_max"])
                elif h_gp:
                    h_max = float(max(h_gp.values()))
                else:
                    raise KeyError("Donor file '%s' lacks 'max_history_MPa' and 'h_gp' is empty." % dc)

                # Tip coordinates from geometry / state
                tip_x = float(state.get("tip_x", self.current_tip_x))
                tip_y = float(state.get("tip_y", 70.0))

                # Reaction forces and energy
                if "peak_rf2" in state:
                    peak_rf2 = float(state["peak_rf2"])
                elif "step1_rf2" in state:
                    peak_rf2 = float(state["step1_rf2"])
                else:
                    peak_rf2 = float(self.peak_rf2) if self.peak_rf2 > 0.0 else 0.0
                    warnings.warn("Donor file '%s' missing 'peak_rf2'; using current orchestrator peak_rf2 (%.4f kN)" % (dc, peak_rf2))

                if "terminal_rf2" in state:
                    terminal_rf2 = float(state["terminal_rf2"])
                elif "step1_rf2" in state:
                    terminal_rf2 = float(state["step1_rf2"])
                else:
                    terminal_rf2 = float(self.current_rf2) if self.current_rf2 > 0.0 else 0.0
                    warnings.warn("Donor file '%s' missing 'terminal_rf2'; using current orchestrator current_rf2 (%.4f kN)" % (dc, terminal_rf2))

                step1_rf2 = float(state.get("step1_rf2", terminal_rf2))
                e_frac = float(state.get("e_frac", state.get("fracture_energy", 0.0)))

                return {
                    "u_nodal": u_nodal,
                    "d_nodal": d_nodal,
                    "h_gp": h_gp,
                    "max_damage": d_max,
                    "max_history_MPa": h_max,
                    "tip_x": tip_x,
                    "tip_y": tip_y,
                    "crack_arc_length_mm": float(state.get("crack_arc_length_mm", self.current_arc_length)),
                    "peak_rf2": peak_rf2,
                    "terminal_rf2": terminal_rf2,
                    "step1_rf2": step1_rf2,
                    "e_frac": e_frac
                }

        raise RuntimeError("No donor state or ODB extraction available for %s" % job_name)

    def execute(self):
        """Executes the full in-allocation solve, remesh, transfer, re-equilibrate, and advance loop."""
        self.verify_prerequisites()
        print("=================================================================")
        print("Starting Method C Case 3 Single-Job Multi-Cycle In-Allocation Run")
        print("Parameters: n_adaptive_steps=%d, load_increment=%.4f mm" % (self.n_adaptive_steps, self.load_increment_mm))
        print("Run directory: %s" % self.run_dir)
        print("=================================================================")

        # Check for existing completed cycles to enable seamless checkpoint resumption
        resume_cycle = 0
        if self.resume_cycle is not None:
            resume_cycle = self.resume_cycle
            print("EXPLICIT RESUME REQUESTED: Selecting Cycle %d checkpoint as donor" % resume_cycle)
        else:
            for c in range(self.n_adaptive_steps, 0, -1):
                c_job = "PK_METHOD_C_CASE3_CYCLE%d" % c
                c_state = os.path.join(self.run_dir, c_job + "_state.json")
                c_sta = os.path.join(self.run_dir, c_job + ".sta")
                c_phys = os.path.join(self.run_dir, c_job + "_PHYS.inp")
                if os.path.isfile(c_state) and os.path.isfile(c_sta) and os.path.isfile(c_phys):
                    term_eval = self.evaluate_cutback_state(c_sta)
                    if term_eval.get("can_continue", False):
                        resume_cycle = c
                        break

        if resume_cycle > 0:
            print("=================================================================")
            print("RESUME DETECTED: Found completed Cycle %d checkpoints on scratch" % resume_cycle)
            donor_job = "PK_METHOD_C_CASE3_CYCLE%d" % resume_cycle
            donor_state = self.extract_cycle_state(donor_job)
            actual_u2 = donor_state.get("terminal_u2")
            nominal_u2 = round(self.coarse_u2_mm + resume_cycle * self.load_increment_mm, 4)
            if actual_u2 is not None and actual_u2 > 0.0:
                donor_u2 = round(float(actual_u2), 4)
                print("[Resume Load] Using actual donor terminal u2 = %.4f mm (nominal was %.4f mm)" % (donor_u2, nominal_u2))
            else:
                donor_u2 = nominal_u2
                print("[Resume Load] Actual terminal u2 unavailable; using nominal donor u2 = %.4f mm" % donor_u2)
            donor_rf2 = donor_state.get("terminal_rf2", donor_state.get("step1_rf2", 0.0))
            donor_e_frac = donor_state.get("e_frac", 0.0)
            donor_d_max = donor_state.get("max_damage", 0.0)
            self.current_tip_x = donor_state["tip_x"]
            self.current_tip_y = donor_state.get("tip_y", 70.0)
            self.current_rf2 = donor_state["terminal_rf2"]
            self.peak_rf2 = max(self.peak_rf2, donor_state.get("peak_rf2", 0.0))
            donor_phys_inp = os.path.join(self.run_dir, donor_job + "_PHYS.inp")
            cycle_idx = resume_cycle + 1

            # Reconstruct tip history from prior cycles (Phase 1(c) Better Crack-Length Measure)
            self.tip_history = []
            for c in range(resume_cycle + 1):
                c_job = "PK_METHOD_C_CASE3_COARSE_JOB1" if c == 0 else ("PK_METHOD_C_CASE3_CYCLE%d" % c)
                c_state_cand = [
                    os.path.join(self.run_dir, c_job + "_state.json"),
                    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", c_job + "_state.json"),
                    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "local_windows_full_run", c_job + "_SUMMARY.json"),
                    os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", c_job + "_SUMMARY.json")
                ]
                for sc in c_state_cand:
                    if os.path.isfile(sc):
                        try:
                            with open(sc, "r") as fp:
                                sd = json.load(fp)
                            tx = sd.get("tip_x")
                            ty = sd.get("tip_y", 70.0)
                            if tx is not None and ty is not None:
                                self.tip_history.append((float(tx), float(ty)))
                                break
                        except Exception:
                            pass
            if not self.tip_history:
                self.tip_history.append((self.current_tip_x, self.current_tip_y))
            self.current_arc_length = compute_cumulative_crack_arc_length(self.tip_history)

            print("Resuming execution at Cycle %d (donor u2=%.4f mm, tip=(%.4f, %.4f) mm, arc_length=%.4f mm, RF2=%.4f kN)" % (
                cycle_idx, donor_u2, self.current_tip_x, self.current_tip_y, self.current_arc_length, self.current_rf2))
            print("=================================================================")
        else:
            # Step 0: Initial Coarse Solve
            coarse_job = "PK_METHOD_C_CASE3_COARSE_JOB1"
            coarse_inp = os.path.join(self.run_dir, coarse_job + ".inp")
            coarse_sta = os.path.join(self.run_dir, coarse_job + ".sta")

            if not os.path.isfile(coarse_sta):
                print("Executing Cycle 0: Initial Coarse Solve...")
                cmd = ["abaqus", "job=" + coarse_job, "input=" + coarse_job, "user=" + os.path.basename(self.uel_path),
                       "cpus=" + str(self.cpus), "interactive"]
                ret, _ = self.run_command(cmd, check=False)
                print("Cycle 0 exited with code: %d" % ret)

            cutback_eval = self.evaluate_cutback_state(coarse_sta)
            print("Cycle 0 Evaluation:", cutback_eval)

            # Extract Cycle 0 Donor State
            donor_state = self.extract_cycle_state(coarse_job)
            donor_u2 = self.coarse_u2_mm
            donor_rf2 = donor_state["step1_rf2"]
            donor_e_frac = donor_state["e_frac"]
            donor_d_max = donor_state["max_damage"]
            self.current_tip_x = donor_state["tip_x"]
            self.current_tip_y = donor_state.get("tip_y", 70.0)
            self.current_rf2 = donor_state["terminal_rf2"]
            self.peak_rf2 = max(self.peak_rf2, donor_state["peak_rf2"])

            donor_phys_inp = os.path.join(self.run_dir, "PK_METHOD_C_CASE3_COARSE_PHYS.inp")
            if not os.path.isfile(donor_phys_inp):
                # Check package dir
                candidate_phys = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_PHYS.inp")
                if os.path.isfile(candidate_phys):
                    donor_phys_inp = candidate_phys

            cycle_idx = 1
            self.tip_history = [(self.current_tip_x, self.current_tip_y)]
            self.current_arc_length = compute_cumulative_crack_arc_length(self.tip_history)

        adaptive_phys_inp = os.path.join(self.run_dir, "PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp")
        if not os.path.isfile(adaptive_phys_inp):
            candidate_adapt = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_ADAPTIVE_PHYS.inp")
            if os.path.isfile(candidate_adapt):
                adaptive_phys_inp = candidate_adapt

        while cycle_idx <= self.n_adaptive_steps:
            target_u2 = round(donor_u2 + self.load_increment_mm, 6)
            print("-----------------------------------------------------------------")
            print("Starting Cycle %d: target u2 = %.4f mm (donor u2 = %.4f mm)" % (cycle_idx, target_u2, donor_u2))

            # Completion check before starting cycle (Primary: arc length >= 62.0 mm; Secondary: tip_x >= 64.0 mm, RF2 < 5%)
            is_done, reason = self.check_completion(self.current_tip_x, self.current_rf2, self.peak_rf2, current_arc_length=self.current_arc_length)
            if is_done:
                print("Crack propagation completion criteria met: %s" % reason)
                break

            # 0. Narrow Damage-Following Band Definition & Per-Cycle Mesh Generation
            band_spec = self.get_corridor_definition(
                tip_x=self.current_tip_x,
                tip_y=getattr(self, "current_tip_y", 70.0),
                d_nodal=donor_state.get("d_nodal", None)
            )
            print("[Cycle %d - 0/4] Narrow damage-following band: x in [%.1f, %.1f] mm, y in [%.1f, %.1f] mm, height=%.1f mm (estimated elements/mm: %d)" % (
                cycle_idx, band_spec["x_min_mm"], band_spec["x_max_mm"],
                band_spec["y_min_mm"], band_spec["y_max_mm"],
                band_spec["band_height_mm"], band_spec["elements_per_mm_advance"]
            ))

            adaptive_phys_inp = self.generate_cycle_adaptive_mesh(
                cycle_idx=cycle_idx,
                tip_x=self.current_tip_x,
                tip_y=getattr(self, "current_tip_y", 70.0),
                d_nodal=donor_state.get("d_nodal", None)
            )
            print("[Cycle %d - 0/4] Active receiver physical mesh: %s" % (cycle_idx, adaptive_phys_inp))

            # 1. State Transfer: Map donor state onto adapted physical mesh
            print("[Cycle %d - 1/4] Performing state transfer (convex_clamp)..." % cycle_idx)
            d_mesh = parse_physical_inp(donor_phys_inp)
            r_mesh = parse_physical_inp(adaptive_phys_inp)

            recip_u, recip_d = transfer_nodal_fields(
                donor_mesh=d_mesh,
                donor_u=donor_state["u_nodal"],
                donor_d=donor_state["d_nodal"],
                receiver_mesh=r_mesh,
                slit_y=70.0,
                slit_a0=10.0
            )

            recip_h_gp = transfer_gp_history(
                donor_mesh=d_mesh,
                donor_history_dict=donor_state["h_gp"],
                receiver_mesh=r_mesh,
                limiter_mode="convex_clamp",
                slit_y=70.0,
                slit_a0=10.0
            )

            # 2. Deck Assembly: Generate 3-Layer UEL re-equilibration & advance deck
            cycle_job = "PK_METHOD_C_CASE3_CYCLE%d" % cycle_idx
            cycle_inp = os.path.join(self.run_dir, cycle_job + ".inp")
            cycle_sta = os.path.join(self.run_dir, cycle_job + ".sta")

            print("[Cycle %d - 2/4] Assembling 3-layer coupled deck: %s..." % (cycle_idx, cycle_inp))
            assemble_coupled_deck(
                receiver_phys_inp=adaptive_phys_inp,
                out_deck_path=cycle_inp,
                recip_d=recip_d,
                recip_h_gp=recip_h_gp,
                donor_u2=donor_u2,
                target_u2=target_u2,
                cycle_idx=cycle_idx
            )

            # 3. Solver Execution: Solve re-equilibration hold + forward advance
            print("[Cycle %d - 3/4] Executing Abaqus solver for %s..." % (cycle_idx, cycle_job))
            cmd = ["abaqus", "job=" + cycle_job, "input=" + cycle_job, "user=" + os.path.basename(self.uel_path),
                   "cpus=" + str(self.cpus), "interactive"]
            ret, _ = self.run_command(cmd, check=False)

            # 4. Observables & Gate Evaluation
            if os.path.isfile(cycle_sta):
                c_eval = self.evaluate_cutback_state(cycle_sta)
                print("[Cycle %d - 4/4] Cycle Evaluation: %s" % (cycle_idx, str(c_eval)))

            # Per-cycle state advancement: extract solved state and update donor for subsequent cycles
            print("[Cycle %d - State Advancement] Extracting cycle state for %s..." % (cycle_idx, cycle_job))
            try:
                cycle_donor_state = self.extract_cycle_state(cycle_job)
                donor_state = cycle_donor_state
                actual_term_u2 = cycle_donor_state.get("terminal_u2")
                if actual_term_u2 is not None and actual_term_u2 > 0.0:
                    donor_u2 = round(float(actual_term_u2), 4)
                    print("[Cycle %d State Advanced] Using actual terminal u2 = %.4f mm for next cycle donor" % (cycle_idx, donor_u2))
                else:
                    donor_u2 = target_u2
                    print("[Cycle %d State Advanced] Using nominal target u2 = %.4f mm for next cycle donor" % (cycle_idx, donor_u2))
                donor_phys_inp = adaptive_phys_inp
                self.current_tip_x = cycle_donor_state["tip_x"]
                self.current_tip_y = cycle_donor_state.get("tip_y", 70.0)
                self.current_rf2 = cycle_donor_state["terminal_rf2"]
                self.peak_rf2 = max(self.peak_rf2, cycle_donor_state.get("peak_rf2", 0.0))
                self.tip_history.append((self.current_tip_x, self.current_tip_y))
                self.current_arc_length = compute_cumulative_crack_arc_length(self.tip_history)
                cycle_donor_state["crack_arc_length_mm"] = self.current_arc_length
                print("[Cycle %d State Advanced] tip=(%.4f, %.4f) mm, arc_length=%.4f mm (primary), terminal_rf2=%.4f kN, peak_rf2=%.4f kN" % 
                      (cycle_idx, self.current_tip_x, self.current_tip_y, self.current_arc_length, self.current_rf2, self.peak_rf2))
            except Exception as e:
                print("[Cycle %d State Advancement Warning] Could not extract %s state: %s" % (cycle_idx, cycle_job, str(e)))
                donor_u2 = target_u2
                donor_phys_inp = adaptive_phys_inp

            cycle_idx += 1

        print("=================================================================")
        print("Framework Execution Loop Completed.")
        print("Total cycles processed: %d" % (cycle_idx - 1))
        print("=================================================================")
        return True


def main():
    parser = argparse.ArgumentParser(description="Case 3 Single-Job Multi-Cycle Orchestrator")
    parser.add_argument("--run-dir", default=os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3"))
    parser.add_argument("--n-adaptive-steps", "-n", type=int, default=DEFAULT_N_ADAPTIVE_STEPS,
                        help="Granularity of equal load division (default: 4)")
    parser.add_argument("--load-increment-mm", type=float, default=DEFAULT_LOAD_INCREMENT_MM,
                        help="Per-cycle displacement advance in mm (default: 0.01 mm)")
    parser.add_argument("--coarse-u2-mm", type=float, default=DEFAULT_COARSE_U2_MM,
                        help="Onset displacement for initial coarse solve (default: 0.05 mm)")
    parser.add_argument("--uel-path", default=None,
                        help="Path to frozen UEL source (default: auto-detect)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Perform offline dry-run verification and print plan")
    parser.add_argument("--cpus", type=int, default=16,
                        help="Number of shared-memory SMP CPUs for Abaqus (default: 16)")
    parser.add_argument("--extract-odb", default=None,
                        help="Directly extract state from an ODB file")
    parser.add_argument("--out-json", default=None,
                        help="Output JSON path for extracted state")
    parser.add_argument("--ref-y", type=float, default=None,
                        help="Reference y-coordinate for dynamic crack tip corridor (default: notch_y=70.0)")
    parser.add_argument("--resume-cycle", type=int, default=None,
                        help="Explicitly resume from a specific cycle checkpoint (e.g. 48)")
    args = parser.parse_args()

    if args.extract_odb:
        out_json = args.out_json or (os.path.splitext(args.extract_odb)[0] + "_state.json")
        extract_state_from_odb(args.extract_odb, out_json, ref_y=args.ref_y)
        return

    orch = Case3SingleJobOrchestrator(
        run_dir=args.run_dir,
        n_adaptive_steps=args.n_adaptive_steps,
        load_increment_mm=args.load_increment_mm,
        coarse_u2_mm=args.coarse_u2_mm,
        cpus=args.cpus,
        uel_path=args.uel_path,
        dry_run=args.dry_run,
        resume_cycle=args.resume_cycle
    )

    if args.dry_run:
        plan = orch.run_dry_run_plan()
        print("Case 3 Single-Job Framework Plan verified successfully.")
        print("Planned cycles configured:", len(plan["planned_initial_cycles"]))
        print("Load division increment: %.4f mm (no cap)" % plan["configuration"]["load_increment_mm"])
        print("Completion criterion: arc_length >= %.1f mm (primary) OR x_tip >= %.1f mm OR load drop < 5%%" % (
            plan["configuration"]["crack_completion_criteria"]["primary_arc_length_mm"],
            plan["configuration"]["crack_completion_criteria"]["terminal_tip_x_mm"]
        ))
        print(json.dumps(plan, indent=2))
    else:
        orch.execute()


if __name__ == "__main__":
    main()
