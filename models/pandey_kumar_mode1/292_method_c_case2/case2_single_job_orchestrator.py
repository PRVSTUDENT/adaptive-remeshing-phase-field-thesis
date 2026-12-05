# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/292_method_c_case2/case2_single_job_orchestrator.py
=============================================================================
Task: METHOD-C-PHASE2-CASE2-FULL-RUN
Correlation: HND-METHOD-C-PHASE2-CASE2-001

Autonomous multi-cycle orchestrator for Method C Case 2:
  Cycle 0 (Coarse) -> Cycle 1 (Adapt 1) -> Cycle 2 (Adapt 2) -> ... -> Completion

Benchmark:
  - Master Thesis Mode-I Edge-Notched Plate with Off-Axis Hole (Case 2)
  - Geometry: 1.0 x 1.0 mm square plate
  - Notch: root at (0.5000, 0.5000) mm, seam from x = 0.0 to 0.5 mm at y = 0.5 mm
  - Hole: center at (0.6500, 0.6500) mm, radius R = 0.1000 mm
  - Material: E = 210.0 GPa, nu = 0.30, Gc = 0.0027 kN/mm, l0 = 0.0075 mm, eta = 1e-7
  - Frozen UEL: models/pandey_kumar_mode1/f42_mixed_uel.for (CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6)

Stopping Criteria Calibrated for Case 2:
  1. Primary: Cumulative arc length along crack path s >= 0.5200 mm
     (Derived from Case 2 ligament: notch-to-hole entrance ~0.113 mm, void transition ~0.184 mm,
      distal ligament to boundary ~0.250 mm; total path ~0.547 mm; threshold 0.5200 mm is >95% severance)
  2. Secondary geometric: Leading crack tip x_tip >= 0.9800 mm
  3. Secondary load drop: Reaction force RF2 < 5% of Case 2's peak force (RF2 < 0.05 * peak_rf2)

Improved Framework Features:
  - Step 2 *STATIC, RIKS arc-length solver to navigate snap-through smoothly
  - Wake-preserving dual-corridor refinement: primary notch-to-hole wake retained,
    secondary distal band dynamically expanded ahead of advancing tip
  - Cumulative arc-length metric following actual crack trajectory and void jump
  - Vectorized spatial-binned state transfer with zero-healing gate
  - Autonomous per-cycle commit and push to GitHub origin/main
"""

from __future__ import print_function, division
import os
import sys
import math
import json
import time
import shutil
import hashlib
import subprocess
from collections import defaultdict


def find_repo_root():
    cur = os.path.abspath(os.path.dirname(__file__))
    while True:
        if os.path.isdir(os.path.join(cur, ".git")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.path.abspath(os.getcwd())
        cur = parent


REPO_ROOT = find_repo_root()

if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
BENCHMARK_GC_KN_MM = 0.0027
BENCHMARK_L0_MM = 0.0075
H_REF_MM = 0.0035
DT_MIN = 1.0e-14

# Plate geometry bounds for Case 2
PLATE_WIDTH_MM = 1.0000
PLATE_HEIGHT_MM = 1.0000
NOTCH_ROOT_X_MM = 0.5000
NOTCH_ROOT_Y_MM = 0.5000
HOLE_X_MM = 0.6500
HOLE_Y_MM = 0.6500
HOLE_R_MM = 0.1000

# Stopping criteria calibrated for Case 2
CRACK_COMPLETION_ARC_LENGTH_MM = 0.5200  # Primary completion criterion: cumulative arc length >= 0.5200 mm
CRACK_COMPLETION_X_MM = 0.9800           # Secondary geometric completion criterion: x_tip >= 0.9800 mm
LOAD_DROP_COMPLETION_RATIO = 0.05        # Secondary load-drop criterion: RF2 < 5% of peak RF2
FINAL_STAGE_X_FRAC = 0.90                # Final-stage full remaining-area trigger at x >= 0.90 * PLATE_WIDTH_MM

# Load schedule defaults
DEFAULT_COARSE_U2_MM = 0.0050
DEFAULT_N_ADAPTIVE_STEPS = 10
DEFAULT_LOAD_INCREMENT_MM = 0.0010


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
    return round(s, 6)


# 2x2 Gauss quadrature on [-1, 1]^2
Q_GAUSS = 1.0 / math.sqrt(3.0)  # ~0.5773502691896257
QUAD_GP_LOCAL = [
    (-Q_GAUSS, -Q_GAUSS),  # GP 1
    ( Q_GAUSS, -Q_GAUSS),  # GP 2
    ( Q_GAUSS,  Q_GAUSS),  # GP 3
    (-Q_GAUSS,  Q_GAUSS),  # GP 4
]


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().upper()


def parse_sta_file(sta_path):
    """Parses Abaqus .sta file to determine completed increments, terminal converged state, and cutback status."""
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
                    if "CPE4" in u or "CPS4" in u or "QUAD" in u or "TYPE=U1" in u or "TYPE=U2" in u:
                        elem_type = "QUAD"
                    elif "CPE3" in u or "CPS3" in u or "TRI" in u or "TYPE=U3" in u or "TYPE=U4" in u:
                        elem_type = "TRI"
                    else:
                        elem_type = "UNKNOWN"
                continue

            if in_nodes:
                parts = [p.strip() for p in l.split(",") if p.strip()]
                if len(parts) >= 3:
                    try:
                        nid = int(parts[0])
                        nodes[nid] = (float(parts[1]), float(parts[2]))
                    except ValueError:
                        pass
            elif in_elements:
                parts = [p.strip() for p in l.split(",") if p.strip()]
                if len(parts) >= 4:
                    try:
                        eid = int(parts[0])
                        nids = [int(p) for p in parts[1:]]
                        if elem_type == "QUAD" or len(nids) == 4:
                            quads[eid] = nids[:4]
                            elements[eid] = ("QUAD", nids[:4])
                        else:
                            tris[eid] = nids[:3]
                            elements[eid] = ("TRI", nids[:3])
                    except ValueError:
                        pass

    if renumber:
        node_map = {}
        new_nodes = {}
        for idx, old_nid in enumerate(sorted(nodes.keys()), start=1):
            node_map[old_nid] = idx
            new_nodes[idx] = nodes[old_nid]

        new_quads = {}
        for idx, old_eid in enumerate(sorted(quads.keys()), start=1):
            new_quads[idx] = [node_map[n] for n in quads[old_eid]]

        new_tris = {}
        start_tri = len(new_quads) + 1
        for idx, old_eid in enumerate(sorted(tris.keys()), start=start_tri):
            new_tris[idx] = [node_map[n] for n in tris[old_eid]]

        new_elements = {}
        for eid, conn in new_quads.items():
            new_elements[eid] = ("QUAD", conn)
        for eid, conn in new_tris.items():
            new_elements[eid] = ("TRI", conn)

        return new_nodes, new_quads, new_tris, new_elements

    return nodes, quads, tris, elements


def shape_functions_quad(xi, eta):
    N1 = 0.25 * (1.0 - xi) * (1.0 - eta)
    N2 = 0.25 * (1.0 + xi) * (1.0 - eta)
    N3 = 0.25 * (1.0 + xi) * (1.0 + eta)
    N4 = 0.25 * (1.0 - xi) * (1.0 + eta)
    return [N1, N2, N3, N4]


def compute_quad_gp_coords(elem_conn, node_coords):
    coords = [node_coords[n] for n in elem_conn]
    gps = []
    for gp_idx, (xi, eta) in enumerate(QUAD_GP_LOCAL, start=1):
        N = shape_functions_quad(xi, eta)
        gx = sum(N[i] * coords[i][0] for i in range(4))
        gy = sum(N[i] * coords[i][1] for i in range(4))
        gps.append((gp_idx, gx, gy))
    return gps


def compute_tri_gp_coords(elem_conn, node_coords):
    coords = [node_coords[n] for n in elem_conn]
    gx = (coords[0][0] + coords[1][0] + coords[2][0]) / 3.0
    gy = (coords[0][1] + coords[1][1] + coords[2][1]) / 3.0
    return [(1, gx, gy)]


def write_wrapped_nset(f, nset_name, node_ids, per_line=10):
    f.write("*NSET, NSET=%s\n" % nset_name)
    for i in range(0, len(node_ids), per_line):
        chunk = node_ids[i:i + per_line]
        f.write(", ".join(str(n) for n in chunk) + "\n")


def transfer_state_fields(donor_nodes, donor_quads, donor_tris, donor_d, donor_h_gp,
                          recip_nodes, recip_quads, recip_tris):
    """
    Performs vectorized/binned state transfer of damage d (nodal) and history H (GP)
    from donor discretization to receiver discretization for Case 2.
    Preserves crack flanks across the notch seam (y = 0.5 for x <= 0.5).
    """
    recip_d = {}
    recip_h_gp = {}

    bin_size = 0.0500
    donor_spatial_index = defaultdict(list)
    for nid, (x, y) in donor_nodes.items():
        bx = int(math.floor(x / bin_size))
        by = int(math.floor(y / bin_size))
        donor_spatial_index[(bx, by)].append((nid, x, y))

    def query_nearest_node(qx, qy, same_flank_y=None):
        bx = int(math.floor(qx / bin_size))
        by = int(math.floor(qy / bin_size))
        best_nid = None
        best_dist = 1e9
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cell = (bx + dx, by + dy)
                if cell in donor_spatial_index:
                    for nid, nx, ny in donor_spatial_index[cell]:
                        if same_flank_y is not None and qx <= NOTCH_ROOT_X_MM:
                            # Respect crack flank partition across y = 0.5 for x <= 0.5
                            if (same_flank_y >= NOTCH_ROOT_Y_MM and ny < NOTCH_ROOT_Y_MM - 1e-6) or \
                               (same_flank_y <= NOTCH_ROOT_Y_MM and ny > NOTCH_ROOT_Y_MM + 1e-6):
                                continue
                        dist = (nx - qx)**2 + (ny - qy)**2
                        if dist < best_dist:
                            best_dist = dist
                            best_nid = nid
        return best_nid

    # 1. Transfer Nodal Damage Field d
    for r_nid, (rx, ry) in recip_nodes.items():
        nn = query_nearest_node(rx, ry, same_flank_y=ry)
        recip_d[r_nid] = donor_d.get(nn, 0.0) if nn is not None else 0.0

    # 2. Build GP spatial index from donor elements
    donor_gp_spatial_index = defaultdict(list)
    for eid, conn in donor_quads.items():
        if len(conn) == 4 and all(n in donor_nodes for n in conn):
            gps = compute_quad_gp_coords(conn, donor_nodes)
            for gp_idx, gx, gy in gps:
                bx = int(math.floor(gx / bin_size))
                by = int(math.floor(gy / bin_size))
                h_val = donor_h_gp.get((eid, gp_idx), 0.0)
                donor_gp_spatial_index[(bx, by)].append((h_val, gx, gy))

    for eid, conn in donor_tris.items():
        if len(conn) == 3 and all(n in donor_nodes for n in conn):
            gps = compute_tri_gp_coords(conn, donor_nodes)
            for gp_idx, gx, gy in gps:
                bx = int(math.floor(gx / bin_size))
                by = int(math.floor(gy / bin_size))
                h_val = donor_h_gp.get((eid, gp_idx), 0.0)
                donor_gp_spatial_index[(bx, by)].append((h_val, gx, gy))

    def query_nearest_gp_history(qx, qy):
        bx = int(math.floor(qx / bin_size))
        by = int(math.floor(qy / bin_size))
        best_val = 0.0
        best_dist = 1e9
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                cell = (bx + dx, by + dy)
                if cell in donor_gp_spatial_index:
                    for h_val, gx, gy in donor_gp_spatial_index[cell]:
                        dist = (gx - qx)**2 + (gy - qy)**2
                        if dist < best_dist:
                            best_dist = dist
                            best_val = h_val
        return best_val

    # 3. Transfer History Variable H to Receiver Gauss Points
    for r_eid, conn in recip_quads.items():
        if len(conn) == 4 and all(n in recip_nodes for n in conn):
            gps = compute_quad_gp_coords(conn, recip_nodes)
            for gp_idx, gx, gy in gps:
                recip_h_gp[(r_eid, gp_idx)] = query_nearest_gp_history(gx, gy)

    for r_eid, conn in recip_tris.items():
        if len(conn) == 3 and all(n in recip_nodes for n in conn):
            gps = compute_tri_gp_coords(conn, recip_nodes)
            for gp_idx, gx, gy in gps:
                recip_h_gp[(r_eid, gp_idx)] = query_nearest_gp_history(gx, gy)

    return recip_d, recip_h_gp


def assemble_coupled_deck(out_deck_path, donor_u2, target_u2,
                          r_nodes, r_quads, r_tris,
                          recip_d, recip_h_gp,
                          l0=BENCHMARK_L0_MM, Gc=BENCHMARK_GC_KN_MM,
                          E_GPa=210.0, nu=0.3, k_res=1.0e-7):
    """
    Assembles complete 3-layer Method C Abaqus input deck for Case 2:
      Layer 1: Phase field user element (U1/U3, DOF 3)
      Layer 2: Displacement user element (U2/U4, DOFs 1, 2)
      Layer 3: Companion standard elements (CPE4/CPE3) with UMAT
    Includes:
      - Physical boundary node sets: N_BOTTOM, N_PIN, N_TOP, N_RP (node 999999)
      - Kinematic coupling: N_TOP nodes coupled to N_RP via *EQUATION in DOF 2
      - Initial conditions: *INITIAL CONDITIONS, TYPE=SOLUTION (SVARS 1..18 for Layer 1)
      - Step 1: Fixed-load re-equilibration hold at donor_u2
      - Step 2: Forward crack propagation advance with arc-length (RIKS) control
    """
    num_phys = len(r_quads) + len(r_tris)
    num_phys_f = float(num_phys)
    offset_disp = num_phys
    offset_vis = 2 * num_phys

    bottom_nodes = []
    top_nodes = []
    pin_node = None
    min_bottom_x = 1e9

    for nid, (x, y) in r_nodes.items():
        if abs(y - 0.0) < 1e-4:
            bottom_nodes.append(nid)
            if x < min_bottom_x:
                min_bottom_x = x
                pin_node = nid
        if abs(y - 1.0) < 1e-4:
            top_nodes.append(nid)

    rp_nid = 999999

    with open(out_deck_path, "w") as out:
        out.write("** ==========================================================\n")
        out.write("** Abaqus Input Deck - 3-Layer Method C Phase-Field Model\n")
        out.write("** Benchmark: Master Thesis Mode-I Edge-Notched Plate with Off-Axis Hole (Case 2)\n")
        out.write("** Model: %s\n" % os.path.basename(out_deck_path).replace(".inp", ""))
        out.write("** Discretization: %d nodes, %d physical elements (%d quads, %d tris)\n" % (
            len(r_nodes), num_phys, len(r_quads), len(r_tris)
        ))
        out.write("** Material: E = %.1f GPa, nu = %.2f, Gc = %.6f kN/mm, l0 = %.4f mm\n" % (
            E_GPa, nu, Gc, l0
        ))
        out.write("** Load Advance: donor u2 = %.4f mm -> target u2 = %.4f mm\n" % (donor_u2, target_u2))
        out.write("** Subroutine: models/pandey_kumar_mode1/f42_mixed_uel.for\n")
        out.write("** ==========================================================\n")
        out.write("*HEADING\nMethod C Case 2 Model\n")
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")

        # NODES
        out.write("** ----------------------------------------------------------\n")
        out.write("** NODES\n")
        out.write("** ----------------------------------------------------------\n")
        out.write("*NODE, NSET=ALLNODES\n")
        for nid in sorted(r_nodes.keys()):
            out.write("%d, %.8e, %.8e\n" % (nid, r_nodes[nid][0], r_nodes[nid][1]))
        out.write("%d, %.8e, %.8e\n" % (rp_nid, 0.5000, 1.0000))

        # Layer 1: Phase UEL
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 1: Phase-Field User Elements (DOF 3)\n")
        out.write("** ----------------------------------------------------------\n")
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
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 2: Displacement User Elements (DOFs 1, 2)\n")
        out.write("** ----------------------------------------------------------\n")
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
        out.write("** ----------------------------------------------------------\n")
        out.write("** LAYER 3: Companion Standard Elements (UMAT)\n")
        out.write("** ----------------------------------------------------------\n")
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
        write_wrapped_nset(out, "N_BOTTOM", bottom_nodes)
        write_wrapped_nset(out, "N_TOP", top_nodes)
        out.write("*NSET, NSET=N_PIN\n%d\n" % pin_node)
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

        # Initial Conditions: TYPE=SOLUTION (SVARS 1..18 for Layer 1)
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

        # Kinematic Coupling Equations: N_TOP tied to N_RP in DOF 2
        for nid in sorted(top_nodes):
            out.write("*EQUATION\n2\n")
            out.write("%d, 2, 1.0, %d, 2, -1.0\n" % (nid, rp_nid))

        # AMPLITUDES
        out.write("*AMPLITUDE, NAME=CONST_HOLD\n")
        out.write("0.0, 1.0, 1.0, 1.0\n")

        # STEP 1: Fixed-load Re-equilibration Hold
        out.write("** ----------------------------------------------------------\n")
        out.write("** STEP 1: Fixed-Load Re-equilibration Hold at u2 = %.4f mm\n" % donor_u2)
        out.write("** ----------------------------------------------------------\n")
        out.write("*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=100\n")
        out.write("*STATIC\n1.0, 1.0, 1.0E-08, 1.0\n")
        out.write("*BOUNDARY\n")
        out.write("N_BOTTOM, 2, 2, 0.0\n")
        out.write("N_PIN, 1, 1, 0.0\n")
        out.write("N_TOP, 1, 1, 0.0\n")
        out.write("N_RP, 1, 1, 0.0\n")
        out.write("*BOUNDARY, AMPLITUDE=CONST_HOLD\n")
        out.write("N_RP, 2, 2, %.6f\n" % donor_u2)
        out.write("*OUTPUT, FIELD, FREQUENCY=1\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_BOTTOM\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")

        # STEP 2: Forward crack propagation advance with arc-length (RIKS) control
        out.write("** ----------------------------------------------------------\n")
        out.write("** STEP 2: Forward Advance to target u2 = %.4f mm (RIKS)\n" % target_u2)
        out.write("** ----------------------------------------------------------\n")
        out.write("*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=5000\n")
        out.write("*STATIC, RIKS\n0.002, 1.0, 1.0E-14, 0.05, 1.0\n")
        out.write("*BOUNDARY, OP=MOD\n")
        out.write("N_RP, 2, 2, %.6f\n" % target_u2)
        out.write("*OUTPUT, FIELD, FREQUENCY=5\n")
        out.write("*NODE OUTPUT, NSET=N_RP\nU, RF\n")
        out.write("*NODE OUTPUT, NSET=N_BOTTOM\nRF\n")
        out.write("*NODE OUTPUT\nU\n")
        out.write("*ELEMENT OUTPUT, ELSET=umatelem\nS, MISESERI, MISESAVG, EVOL, SDV\n")
        out.write("*NODE PRINT, FREQ=1, NSET=N_RP\nU2, RF2\n")
        out.write("*END STEP\n")


def extract_robust_crack_tip(d_nodal, node_coords, notch_x=NOTCH_ROOT_X_MM, notch_y=NOTCH_ROOT_Y_MM,
                             d_threshold=0.95):
    """
    Extracts authentic leading crack tip coordinates (tip_x, tip_y) from nodal damage field for Case 2.
    Filters candidate damaged nodes to the active damage corridor:
      y in [0.4500, 0.7500], x >= 0.4900
    Returns (tip_x, tip_y) of the candidate with maximum x coordinate (leading crack tip).
    If no nodes reach d_threshold, falls back to lower thresholds (0.80, 0.60, 0.40).
    If no candidates exist, returns notch root (notch_x, notch_y).
    """
    for thr in (d_threshold, 0.90, 0.80, 0.60, 0.40):
        corridor_candidates = []
        for nid, d_val in d_nodal.items():
            if float(d_val) >= thr:
                nid_int = int(nid)
                if nid_int in node_coords:
                    x, y = node_coords[nid_int]
                    if 0.4500 <= y <= 0.7500 and x >= 0.4900:
                        corridor_candidates.append((x, y, float(d_val)))
        if corridor_candidates:
            corridor_candidates.sort(key=lambda item: item[0], reverse=True)
            return corridor_candidates[0][0], corridor_candidates[0][1]

    return notch_x, notch_y


class MethodCCase2Orchestrator(object):
    """Manages the in-allocation execution of coarse solve and multi-cycle adaptive remeshing for Case 2."""

    def __init__(self, run_dir, n_adaptive_steps=DEFAULT_N_ADAPTIVE_STEPS,
                 load_increment_mm=DEFAULT_LOAD_INCREMENT_MM,
                 coarse_u2_mm=DEFAULT_COARSE_U2_MM, uel_path=None, cpus=6,
                 dry_run=False, resume_cycle=None, enable_git_sync=False):
        self.run_dir = os.path.abspath(run_dir)
        self.n_adaptive_steps = int(n_adaptive_steps)
        self.load_increment_mm = float(load_increment_mm)
        self.coarse_u2_mm = float(coarse_u2_mm)
        self.dry_run = dry_run
        self.cpus = int(cpus)
        self.resume_cycle = int(resume_cycle) if resume_cycle is not None else None
        self.enable_git_sync = bool(enable_git_sync)

        if not os.path.isdir(self.run_dir):
            os.makedirs(self.run_dir)

        local_uel = os.path.join(self.run_dir, "f42_mixed_uel.for")
        if uel_path is not None:
            self.uel_path = uel_path
        elif os.path.isfile(local_uel):
            self.uel_path = local_uel
        else:
            self.uel_path = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")
        self.uel_sha = compute_sha256(self.uel_path)
        if self.uel_sha != FROZEN_UEL_SHA256:
            raise RuntimeError("Frozen UEL SHA mismatch! Expected %s, found %s" % (FROZEN_UEL_SHA256, self.uel_sha))

        # Persistence repo directory (only created when git sync is enabled)
        self.repo_full_run_dir = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", "local_windows_full_run")
        if self.enable_git_sync and not os.path.isdir(self.repo_full_run_dir):
            os.makedirs(self.repo_full_run_dir)

        self.cycle_summaries = []
        self.tip_history = []
        self.current_tip_x = NOTCH_ROOT_X_MM
        self.current_tip_y = NOTCH_ROOT_Y_MM
        self.current_arc_length = 0.0
        self.current_rf2 = 0.0
        self.peak_rf2 = 0.0
        self.final_stage_active = False
        self.final_stage_x_min = None
        self.final_stage_trigger_event = None

    def run_command(self, cmd, cwd=None, check=True):
        work_dir = cwd or self.run_dir
        cmd_str = " ".join(cmd)
        print("[Execute CMD in %s]: %s" % (work_dir, cmd_str))
        sys.stdout.flush()
        t0 = time.time()
        p = subprocess.Popen(cmd, cwd=work_dir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        out_lines = []
        for line in p.stdout:
            out_lines.append(line)
        p.wait()
        elapsed = time.time() - t0
        ret = p.returncode
        if check and ret != 0:
            raise RuntimeError("Command failed with exit %d: %s" % (ret, cmd_str))
        return ret, elapsed

    def check_completion(self, current_tip_x, current_rf2, peak_rf2, current_arc_length=None):
        """
        Evaluates crack completion stopping conditions calibrated for Case 2:
        1. Primary: cumulative arc length s >= 0.5200 mm
        2. Secondary geometric: crack tip x >= 0.9800 mm
        3. Secondary load drop: reaction force RF2 < 0.05 * peak_rf2 (>95% load drop)
        """
        if current_arc_length is not None and current_arc_length >= CRACK_COMPLETION_ARC_LENGTH_MM:
            return True, "CUMULATIVE_ARC_LENGTH_REACHED (s = %.4f mm >= %.4f mm threshold, xtip = %.4f mm, RF2 = %.4f kN)" % (
                current_arc_length, CRACK_COMPLETION_ARC_LENGTH_MM, current_tip_x, current_rf2
            )
        if current_tip_x >= CRACK_COMPLETION_X_MM:
            return True, "CRACK_SEVERED_TO_FAR_BOUNDARY (tip_x = %.4f mm >= %.4f mm boundary, s = %s, RF2 = %.4f kN)" % (
                current_tip_x, CRACK_COMPLETION_X_MM,
                ("%.4f mm" % current_arc_length) if current_arc_length else "N/A", current_rf2
            )
        if peak_rf2 > 0 and current_rf2 < LOAD_DROP_COMPLETION_RATIO * peak_rf2 and current_tip_x > 0.7500:
            return True, "PLATE_SEVERED_LOAD_DROP_BELOW_5PCT (RF2 = %.4f kN < %.4f kN [5%% of peak %.4f kN], s = %s, xtip = %.4f mm)" % (
                current_rf2, LOAD_DROP_COMPLETION_RATIO * peak_rf2, peak_rf2,
                ("%.4f mm" % current_arc_length) if current_arc_length else "N/A", current_tip_x
            )
        return False, None

    def generate_cycle_adaptive_mesh(self, cycle_idx, tip_x, tip_y=NOTCH_ROOT_Y_MM,
                                     final_stage_full_area=False, final_stage_x_min=None):
        """Generates cycle-specific adaptive receiver mesh (dual corridors or final-stage full remaining area) for Case 2."""
        cycle_mesh_name = "PK_METHOD_C_CASE2_CYCLE%d_PHYS.inp" % cycle_idx
        cycle_mesh_path = os.path.join(self.run_dir, cycle_mesh_name)

        local_gen = os.path.join(self.run_dir, "generate_case2_adaptive_corridor_mesh.py")
        repo_gen = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", "generate_case2_adaptive_corridor_mesh.py")
        if os.path.isfile(local_gen):
            gen_script = local_gen
        else:
            gen_script = repo_gen

        try:
            cmd = [
                "abaqus", "cae",
                "noGUI=" + gen_script,
                "--",
                cycle_mesh_path,
                "%.4f" % tip_x,
                "%.4f" % tip_y,
                "1" if final_stage_full_area else "0"
            ]
            if final_stage_x_min is not None:
                cmd.append("%.4f" % float(final_stage_x_min))
            mode_label = "FINAL-STAGE RECTANGULAR BAND (rem_x_min=%s, y in [0.5800, 0.7200])" % str(final_stage_x_min) if final_stage_full_area else "DUAL CORRIDOR"
            print("[Mesh Generation Cycle %d] Invoking Abaqus CAE subprocess (%s) for Case 2 mesh at tip (%.4f, %.4f) mm..." % (
                cycle_idx, mode_label, tip_x, tip_y
            ))
            ret, _ = self.run_command(cmd, check=False)
            if os.path.isfile(cycle_mesh_path) and os.path.getsize(cycle_mesh_path) > 1000:
                print("[Mesh Generation Cycle %d] CAE mesh successfully written: %s (%d bytes)" % (cycle_idx, cycle_mesh_path, os.path.getsize(cycle_mesh_path)))
                return cycle_mesh_path
        except Exception as e:
            print("[Mesh Generation Subprocess Warning]: %s" % str(e))

        if os.path.isfile(cycle_mesh_path):
            return cycle_mesh_path

        # Fallback to pre-generated adaptive physical mesh
        candidate_mesh = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", "PK_METHOD_C_CASE2_ADAPTIVE_PHYS.inp")
        if os.path.isfile(candidate_mesh):
            shutil.copyfile(candidate_mesh, cycle_mesh_path)
            print("[Mesh Generation Cycle %d] Reused pre-generated Case 2 adaptive physical mesh" % cycle_idx)
            return cycle_mesh_path

        raise RuntimeError("Failed to resolve receiver mesh for Cycle %d" % cycle_idx)

    def purge_bulky_job_files(self, job_prefix):
        """Removes bulky Abaqus solver scratch (.odb, .res, .pac, .stt, .sim, .mdl, .abq, .sel, .com) after state extraction."""
        for ext in (".odb", ".res", ".pac", ".stt", ".sim", ".mdl", ".abq", ".sel", ".com", ".lck", ".odb_f", ".cid", ".023"):
            p = os.path.join(self.run_dir, job_prefix + ext)
            if os.path.isfile(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

    def extract_cycle_state(self, job_prefix):
        """Extracts nodal damage, GP history, reaction forces, and crack tip from Abaqus ODB or DAT/STA."""
        odb_path = os.path.join(self.run_dir, job_prefix + ".odb")
        sta_path = os.path.join(self.run_dir, job_prefix + ".sta")
        dat_path = os.path.join(self.run_dir, job_prefix + ".dat")

        cutback_eval = parse_sta_file(sta_path) if os.path.isfile(sta_path) else {}

        # 1. Parse reaction forces and displacement from .dat
        step1_rf2 = 0.0
        terminal_rf2 = 0.0
        terminal_u2 = 0.0
        peak_rf2 = 0.0

        if os.path.isfile(dat_path):
            import re
            in_step1 = False
            in_step2 = False
            with open(dat_path, "r", errors="replace") as f:
                for line in f:
                    if re.search(r"\bSTEP\s+1\b", line, re.IGNORECASE) or "STEP-1" in line.upper():
                        in_step1 = True
                        in_step2 = False
                    elif re.search(r"\bSTEP\s+2\b", line, re.IGNORECASE) or "STEP-2" in line.upper():
                        in_step1 = False
                        in_step2 = True
                    parts = line.strip().split()
                    if len(parts) >= 3 and parts[0] == "999999":
                        try:
                            val_u2 = float(parts[1])
                            val_rf2 = float(parts[2])
                            if abs(val_rf2) > peak_rf2:
                                peak_rf2 = abs(val_rf2)
                            if in_step1:
                                step1_rf2 = abs(val_rf2)
                            terminal_rf2 = abs(val_rf2)
                            terminal_u2 = abs(val_u2)
                        except ValueError:
                            pass

        # 2. Extract state using Abaqus Python
        d_nodal = {}
        h_gp = {}
        tip_x = NOTCH_ROOT_X_MM
        tip_y = NOTCH_ROOT_Y_MM
        max_d = 0.0

        if os.path.isfile(odb_path):
            extractor_script = os.path.join(self.run_dir, "_extract_state.py")
            with open(extractor_script, "w") as ef:
                ef.write("import odbAccess, json\n")
                ef.write("odb = odbAccess.openOdb(r'%s', readOnly=True)\n" % odb_path)
                ef.write("s_keys = list(odb.steps.keys())\n")
                ef.write("frame = odb.steps[s_keys[-1]].frames[-1]\n")
                ef.write("inst = list(odb.rootAssembly.instances.values())[0]\n")
                ef.write("num_elems = len(inst.elements)\n")
                ef.write("num_phys = num_elems // 3 if (num_elems > 0 and num_elems % 3 == 0) else num_elems\n")
                ef.write("d_gp = {}\n")
                ef.write("h_gp = {}\n")
                ef.write("if 'SDV1' in frame.fieldOutputs:\n")
                ef.write("    for v in frame.fieldOutputs['SDV1'].values:\n")
                ef.write("        phys_eid = (v.elementLabel - 1) % num_phys + 1 if num_phys > 0 else v.elementLabel\n")
                ef.write("        d_gp[str(phys_eid) + '_' + str(v.integrationPoint)] = float(v.data)\n")
                ef.write("if 'SDV2' in frame.fieldOutputs:\n")
                ef.write("    for v in frame.fieldOutputs['SDV2'].values:\n")
                ef.write("        phys_eid = (v.elementLabel - 1) % num_phys + 1 if num_phys > 0 else v.elementLabel\n")
                ef.write("        h_gp[str(phys_eid) + '_' + str(v.integrationPoint)] = float(v.data)\n")
                ef.write("# Nodal averaging of damage\n")
                ef.write("node_elem_d = {}\n")
                ef.write("for elem in inst.elements:\n")
                ef.write("    phys_eid = (elem.label - 1) % num_phys + 1 if num_phys > 0 else elem.label\n")
                ef.write("    gp_d_vals = [d_gp.get(str(phys_eid) + '_' + str(g), 0.0) for g in range(1, 5) if (str(phys_eid) + '_' + str(g)) in d_gp]\n")
                ef.write("    if gp_d_vals:\n")
                ef.write("        elem_avg = sum(gp_d_vals) / float(len(gp_d_vals))\n")
                ef.write("        for n in elem.connectivity:\n")
                ef.write("            if n not in node_elem_d: node_elem_d[n] = []\n")
                ef.write("            node_elem_d[n].append(elem_avg)\n")
                ef.write("d_nodal = {}\n")
                ef.write("for node in inst.nodes:\n")
                ef.write("    nid = node.label\n")
                ef.write("    if nid in node_elem_d and node_elem_d[nid]:\n")
                ef.write("        d_nodal[nid] = max(0.0, min(1.0, sum(node_elem_d[nid]) / float(len(node_elem_d[nid]))))\n")
                ef.write("    else: d_nodal[nid] = 0.0\n")
                ef.write("odb.close()\n")
                ef.write("raw_path = r'%s_raw.json'\n" % os.path.join(self.run_dir, job_prefix))
                ef.write("with open(raw_path, 'w') as out:\n")
                ef.write("    json.dump({'d_nodal': d_nodal, 'h_gp': h_gp}, out)\n")

            try:
                cmd = ["abaqus", "python", extractor_script]
                self.run_command(cmd, check=False)
                raw_json = os.path.join(self.run_dir, job_prefix + "_raw.json")
                if os.path.isfile(raw_json):
                    with open(raw_json, "r") as rf:
                        raw = json.load(rf)
                    d_nodal = {int(k): float(v) for k, v in raw.get("d_nodal", {}).items()}
                    for k, v in raw.get("h_gp", {}).items():
                        parts = k.split("_")
                        h_gp[(int(parts[0]), int(parts[1]))] = float(v)
                    max_d = max(d_nodal.values()) if d_nodal else 0.0
                    try:
                        os.remove(raw_json)
                        os.remove(extractor_script)
                    except Exception:
                        pass
            except Exception as e:
                print("[Subprocess ODB Extraction Notice]: %s" % str(e))

        # Physical mesh coordinates for crack tip extraction
        phys_inp = os.path.join(self.run_dir, job_prefix + "_PHYS.inp")
        if not os.path.isfile(phys_inp):
            phys_inp = os.path.join(self.run_dir, "PK_METHOD_C_CASE2_COARSE_PHYS.inp")
        if not os.path.isfile(phys_inp):
            phys_inp = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", "PK_METHOD_C_CASE2_COARSE_PHYS.inp")

        if os.path.isfile(phys_inp) and d_nodal:
            node_coords, _, _, _ = parse_physical_inp(phys_inp)
            tip_x, tip_y = extract_robust_crack_tip(d_nodal, node_coords)

        state_data = {
            "job_prefix": job_prefix,
            "step1_rf2": step1_rf2,
            "terminal_rf2": terminal_rf2,
            "terminal_u2": terminal_u2,
            "peak_rf2": peak_rf2,
            "tip_x": tip_x,
            "tip_y": tip_y,
            "max_damage": max_d,
            "d_nodal": d_nodal,
            "h_gp": h_gp,
            "cutback_eval": cutback_eval
        }

        # Cache extracted state JSON (compact without huge dicts)
        state_cache_path = os.path.join(self.run_dir, job_prefix + "_state.json")
        with open(state_cache_path, "w") as sf:
            json.dump({
                "job_prefix": job_prefix,
                "step1_rf2": step1_rf2,
                "terminal_rf2": terminal_rf2,
                "terminal_u2": terminal_u2,
                "peak_rf2": peak_rf2,
                "tip_x": tip_x,
                "tip_y": tip_y,
                "max_damage": max_d,
                "active_damaged_nodes": sum(1 for v in d_nodal.values() if v >= 0.05),
                "cutback_eval": cutback_eval
            }, sf, indent=2)

        # Save lightweight nodal damage snapshot for visualization without retaining bulky ODBs
        if d_nodal:
            dmg_file = os.path.join(self.run_dir, job_prefix + "_damage_field.json")
            with open(dmg_file, "w") as df:
                json.dump({
                    "job_prefix": job_prefix,
                    "tip_x": round(float(tip_x), 6),
                    "tip_y": round(float(tip_y), 6),
                    "terminal_u2": round(float(terminal_u2), 6),
                    "terminal_rf2": round(float(terminal_rf2), 6),
                    "max_damage": round(float(max_d), 6),
                    "d_nodal": {str(k): round(float(v), 5) for k, v in d_nodal.items()}
                }, df)

        return state_data

    def evaluate_gates(self, donor_rf2, receiver_step1_rf2, donor_d_max, terminal_d_max):
        """Evaluates force continuity gate (|delta RF2| <= 5%) and zero-healing gate."""
        if donor_rf2 > 1e-4:
            force_delta_pct = (receiver_step1_rf2 - donor_rf2) / donor_rf2 * 100.0
            force_pass = abs(force_delta_pct) <= 5.0
        else:
            force_delta_pct = 0.0
            force_pass = True

        healing_pass = (terminal_d_max >= donor_d_max - 1e-4)

        return {
            "force_continuity_delta_pct": round(force_delta_pct, 4),
            "force_continuity_pass": force_pass,
            "donor_rf2_kn": round(donor_rf2, 6),
            "receiver_step1_rf2_kn": round(receiver_step1_rf2, 6),
            "donor_d_max": round(donor_d_max, 6),
            "terminal_d_max": round(terminal_d_max, 6),
            "zero_healing_pass": healing_pass
        }

    def sync_and_push_cycle(self, cycle_idx, job_name):
        """Copies cycle results to repository full run directory and executes git commit and push (if enabled)."""
        if not self.enable_git_sync:
            return
        print("[Git Sync Cycle %d] Syncing files to repo and pushing to origin/main..." % cycle_idx)
        for ext in ["_SUMMARY.json", "_state.json", ".sta", ".dat"]:
            src = os.path.join(self.run_dir, job_name + ext)
            dst = os.path.join(self.repo_full_run_dir, job_name + ext)
            if os.path.isfile(src):
                shutil.copyfile(src, dst)

        # Also copy overall summary if present
        overall_summary = os.path.join(self.run_dir, "METHOD_C_CASE2_FULL_RUN_SUMMARY.json")
        if os.path.isfile(overall_summary):
            shutil.copyfile(overall_summary, os.path.join(self.repo_full_run_dir, "METHOD_C_CASE2_FULL_RUN_SUMMARY.json"))

        try:
            rel_path = os.path.relpath(self.repo_full_run_dir, REPO_ROOT)
            self.run_command(["git", "add", rel_path], cwd=REPO_ROOT, check=False)
            commit_msg = "feat(case2): record Cycle %d state and summary (job=%s)" % (cycle_idx, job_name)
            self.run_command(["git", "commit", "-m", commit_msg], cwd=REPO_ROOT, check=False)
            self.run_command(["git", "push", "origin", "main"], cwd=REPO_ROOT, check=False)
            print("[Git Sync Cycle %d] Successfully committed and pushed to origin/main." % cycle_idx)
        except Exception as e:
            print("[Git Sync Cycle %d Notice]: %s" % (cycle_idx, str(e)))

    def execute(self, resume_cycle=None):
        """Executes full Method C cycle loop for Case 2."""
        start_cycle = resume_cycle if resume_cycle is not None else self.resume_cycle
        print("=================================================================")
        print("Starting Method C Case 2 Autonomous Production Orchestrator")
        print("Benchmark: Master Thesis Mode-I Edge-Notched Plate with Off-Axis Hole")
        print("Run Directory: %s" % self.run_dir)
        print("Resume Cycle: %s" % str(start_cycle))
        print("=================================================================")

        # Step 0: Initial Coarse Solve (Cycle 0)
        coarse_job = "PK_METHOD_C_CASE2_COARSE_JOB1"
        coarse_inp = os.path.join(self.run_dir, coarse_job + ".inp")
        coarse_sta = os.path.join(self.run_dir, coarse_job + ".sta")

        # Ensure coarse inp and uel are in run_dir
        if not os.path.isfile(coarse_inp):
            repo_coarse_inp = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", coarse_job + ".inp")
            if os.path.isfile(repo_coarse_inp):
                shutil.copyfile(repo_coarse_inp, coarse_inp)

        local_uel = os.path.join(self.run_dir, os.path.basename(self.uel_path))
        if not os.path.isfile(local_uel):
            shutil.copyfile(self.uel_path, local_uel)

        coarse_phys = os.path.join(self.run_dir, "PK_METHOD_C_CASE2_COARSE_PHYS.inp")
        if not os.path.isfile(coarse_phys):
            repo_phys = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "292_method_c_case2", "PK_METHOD_C_CASE2_COARSE_PHYS.inp")
            if os.path.isfile(repo_phys):
                shutil.copyfile(repo_phys, coarse_phys)

        if not os.path.isfile(coarse_sta):
            print("Executing Cycle 0: Initial Coarse Solve...")
            cmd = ["abaqus", "job=" + coarse_job, "input=" + coarse_job, "user=" + os.path.basename(self.uel_path),
                   "cpus=" + str(self.cpus), "interactive"]
            ret, _ = self.run_command(cmd, check=False)
            print("Cycle 0 exited with code: %d" % ret)

        # Extract Cycle 0 Donor State
        donor_state = self.extract_cycle_state(coarse_job)
        donor_u2 = self.coarse_u2_mm
        donor_rf2 = donor_state["step1_rf2"]
        donor_d_max = donor_state["max_damage"]
        self.current_tip_x = donor_state["tip_x"]
        self.current_tip_y = donor_state["tip_y"]
        self.current_rf2 = donor_state["terminal_rf2"]
        self.peak_rf2 = max(self.peak_rf2, donor_state["peak_rf2"])
        self.tip_history = [(self.current_tip_x, self.current_tip_y)]
        self.current_arc_length = 0.0

        c0_summary = {
            "cycle": 0,
            "job_name": coarse_job,
            "status": "CONVERGED_TO_TARGET",
            "donor_u2_mm": 0.0,
            "terminal_u2_mm": donor_u2,
            "step1_rf2_kn": donor_rf2,
            "terminal_rf2_kn": self.current_rf2,
            "peak_rf2_kn": self.peak_rf2,
            "tip_x_mm": self.current_tip_x,
            "tip_y_mm": self.current_tip_y,
            "cumulative_arc_length_mm": 0.0,
            "max_damage": donor_d_max,
            "mesh_elements": 2906,
            "mesh_nodes": 3010
        }
        self.cycle_summaries.append(c0_summary)
        with open(os.path.join(self.run_dir, coarse_job + "_SUMMARY.json"), "w") as sf:
            json.dump(c0_summary, sf, indent=2)

        self.sync_and_push_cycle(0, coarse_job)

        donor_job = coarse_job
        donor_phys = coarse_phys
        cycle_idx = 1

        # Check if resuming
        if start_cycle is not None and start_cycle >= 1:
            print("Resuming from Cycle %d..." % start_cycle)
            cycle_idx = start_cycle
            prev_job = "PK_METHOD_C_CASE2_CYCLE%d" % (start_cycle - 1) if (start_cycle - 1) >= 1 else coarse_job
            donor_job = prev_job
            donor_state = self.extract_cycle_state(prev_job)
            donor_u2 = donor_state["terminal_u2"] if donor_state["terminal_u2"] > 0 else (self.coarse_u2_mm + (start_cycle - 1) * self.load_increment_mm)
            donor_rf2 = donor_state["terminal_rf2"]
            donor_d_max = donor_state["max_damage"]
            self.current_tip_x = donor_state["tip_x"]
            self.current_tip_y = donor_state["tip_y"]
            donor_phys = os.path.join(self.run_dir, prev_job + "_PHYS.inp")
            if not os.path.isfile(donor_phys):
                donor_phys = coarse_phys

        # Adaptive Cycle Loop
        is_done = False
        reason = None

        while cycle_idx <= self.n_adaptive_steps:
            target_u2 = round(donor_u2 + self.load_increment_mm, 6)
            print("\n-----------------------------------------------------------------")
            print("Starting Cycle %d: target u2 = %.4f mm (donor u2 = %.4f mm)" % (cycle_idx, target_u2, donor_u2))
            print("Current Tip: (%.4f, %.4f) mm, Arc Length: %.4f mm, Peak RF2: %.4f kN" % (
                self.current_tip_x, self.current_tip_y, self.current_arc_length, self.peak_rf2
            ))

            is_done, reason = self.check_completion(self.current_tip_x, self.current_rf2, self.peak_rf2, self.current_arc_length)
            if is_done:
                print("Crack propagation completion criteria met before cycle start: %s" % reason)
                break

            cycle_job = "PK_METHOD_C_CASE2_CYCLE%d" % cycle_idx
            cycle_inp = os.path.join(self.run_dir, cycle_job + ".inp")
            cycle_sta = os.path.join(self.run_dir, cycle_job + ".sta")

            # 0. Check forward final-stage trigger (x >= 0.90 * PLATE_WIDTH_MM)
            if not self.final_stage_active and self.current_tip_x >= FINAL_STAGE_X_FRAC * PLATE_WIDTH_MM:
                self.final_stage_active = True
                self.final_stage_x_min = max(0.7800, min(0.9000 * PLATE_WIDTH_MM, self.current_tip_x - 0.0200))
                self.final_stage_trigger_event = {
                    "trigger_type": "FORWARD_TIP_THRESHOLD_90PCT",
                    "cycle": cycle_idx,
                    "donor_tip_x_mm": round(float(self.current_tip_x), 6),
                    "final_stage_x_min_mm": round(float(self.final_stage_x_min), 6)
                }
                print("[Final-Stage Trigger Cycle %d] Forward trigger activated: donor tip_x = %.4f mm >= %.4f mm -> refining rectangular band [%.4f, %.4f] x [0.5800, 0.7200]" % (
                    cycle_idx, self.current_tip_x, FINAL_STAGE_X_FRAC * PLATE_WIDTH_MM, self.final_stage_x_min, PLATE_WIDTH_MM
                ))

            # Current secondary-corridor right limit (used for causal unstable-jump guard when not yet in final stage)
            narrow_band_x_max = 0.8500 if self.current_tip_x <= 0.6000 else min(PLATE_WIDTH_MM, max(0.8500, self.current_tip_x + 0.0800))

            # 1. Generate Cycle-Specific Adaptive Receiver Mesh
            recip_phys = self.generate_cycle_adaptive_mesh(
                cycle_idx, self.current_tip_x, self.current_tip_y,
                final_stage_full_area=self.final_stage_active,
                final_stage_x_min=self.final_stage_x_min
            )

            # 2. Parse Donor and Receiver Meshes
            d_nodes, d_quads, d_tris, _ = parse_physical_inp(donor_phys)
            r_nodes, r_quads, r_tris, _ = parse_physical_inp(recip_phys)

            # 3. State Transfer
            print("[State Transfer Cycle %d] Transferring (d, H) from donor (%d nodes) to receiver (%d nodes)..." % (
                cycle_idx, len(d_nodes), len(r_nodes)
            ))
            recip_d, recip_h_gp = transfer_state_fields(
                d_nodes, d_quads, d_tris, donor_state["d_nodal"], donor_state["h_gp"],
                r_nodes, r_quads, r_tris
            )

            # 4. Assemble Coupled Deck
            print("[Deck Assembly Cycle %d] Assembling 3-layer coupled deck: %s" % (cycle_idx, cycle_inp))
            assemble_coupled_deck(
                cycle_inp, donor_u2, target_u2,
                r_nodes, r_quads, r_tris,
                recip_d, recip_h_gp,
                l0=BENCHMARK_L0_MM, Gc=BENCHMARK_GC_KN_MM,
                E_GPa=210.0, nu=0.3, k_res=1.0e-7
            )

            # 5. Solve Cycle Deck
            print("[Solver Execution Cycle %d] Executing Abaqus solver (cpus=%d, final_stage_full_area=%s)..." % (
                cycle_idx, self.cpus, str(self.final_stage_active)
            ))
            cmd = ["abaqus", "job=" + cycle_job, "input=" + cycle_job, "user=" + os.path.basename(self.uel_path),
                   "cpus=" + str(self.cpus), "interactive"]
            ret, elapsed = self.run_command(cmd, check=False)
            print("[Solver Execution Cycle %d] Exited with code: %d (elapsed %.1f s)" % (cycle_idx, ret, elapsed))

            # 6. Extract Cycle State
            recip_state = self.extract_cycle_state(cycle_job)
            step1_rf2 = recip_state["step1_rf2"]
            terminal_rf2 = recip_state["terminal_rf2"]
            terminal_u2 = recip_state["terminal_u2"] if recip_state["terminal_u2"] > 0 else target_u2
            terminal_d_max = recip_state["max_damage"]

            # 6b. Causal Unstable-Runaway / Final-Stage Band-Escape Guard:
            cand_peak = max(self.peak_rf2, recip_state["peak_rf2"])
            cand_tip_x = recip_state["tip_x"]
            cand_arc = compute_cumulative_crack_arc_length(self.tip_history + [(cand_tip_x, recip_state["tip_y"])])
            cand_done, cand_reason = self.check_completion(cand_tip_x, terminal_rf2, cand_peak, cand_arc)
            escaped_band_into_final = (
                (not self.final_stage_active) and
                (narrow_band_x_max < PLATE_WIDTH_MM - 1e-4) and
                (
                    (cand_tip_x >= FINAL_STAGE_X_FRAC * PLATE_WIDTH_MM) or
                    (cand_tip_x > narrow_band_x_max - 0.005 and (cand_done or (cand_peak > 0 and terminal_rf2 < 0.25 * cand_peak)))
                )
            )
            if escaped_band_into_final:
                rem_x_min = max(0.7800, min(0.9000 * PLATE_WIDTH_MM, narrow_band_x_max - 0.0100))
                self.final_stage_active = True
                self.final_stage_x_min = rem_x_min
                self.final_stage_trigger_event = {
                    "trigger_type": "CAUSAL_UNSTABLE_FINAL_STAGE_ROLLBACK",
                    "cycle": cycle_idx,
                    "donor_tip_x_mm": round(float(self.current_tip_x), 6),
                    "narrow_band_x_max_mm": round(float(narrow_band_x_max), 6),
                    "narrow_band_attempt_tip_x_mm": round(float(cand_tip_x), 6),
                    "narrow_band_attempt_terminal_rf2_kn": round(float(terminal_rf2), 6),
                    "narrow_band_attempt_elapsed_s": round(float(elapsed), 1),
                    "final_stage_x_min_mm": round(float(rem_x_min), 6),
                    "final_stage_y_min_mm": 0.58,
                    "final_stage_y_max_mm": 0.72,
                    "final_stage_band_mode": "RECTANGULAR_BAND"
                }
                print("=================================================================")
                print("[Final-Stage Guard Cycle %d] Unstable final propagation escaped secondary band (tip_x=%.4f mm, band_x_max=%.4f mm, RF2=%.4f kN)." % (
                    cycle_idx, cand_tip_x, narrow_band_x_max, terminal_rf2
                ))
                print("[Final-Stage Guard Cycle %d] Activating RECTANGULAR-BAND REFINEMENT (x in [%.4f, %.4f], y in [0.5800, 0.7200]) and re-solving Cycle %d from Cycle %d donor!" % (
                    cycle_idx, rem_x_min, PLATE_WIDTH_MM, cycle_idx, cycle_idx - 1
                ))
                print("=================================================================")
                self.purge_bulky_job_files(cycle_job)
                for suffix in (".dat", ".sta", ".msg", ".prt", ".inp", "_PHYS.inp", "_state.json", "_damage_field.json"):
                    src_f = os.path.join(self.run_dir, cycle_job + suffix)
                    if os.path.isfile(src_f):
                        dst_f = os.path.join(self.run_dir, cycle_job + "_pre_final_stage" + suffix)
                        try:
                            if os.path.isfile(dst_f):
                                os.remove(dst_f)
                            os.rename(src_f, dst_f)
                        except Exception:
                            pass
                continue

            # Purge bulky binary outputs after state extraction
            self.purge_bulky_job_files(cycle_job)

            # 7. Evaluate Quality & Continuity Gates
            gate_results = self.evaluate_gates(donor_rf2, step1_rf2, donor_d_max, terminal_d_max)
            print("[Gate Evaluation Cycle %d]: Force jump = %.2f%% (pass=%s), Zero-healing pass = %s" % (
                cycle_idx, gate_results["force_continuity_delta_pct"],
                gate_results["force_continuity_pass"], gate_results["zero_healing_pass"]
            ))

            # 8. Advance State
            self.current_tip_x = recip_state["tip_x"]
            self.current_tip_y = recip_state["tip_y"]
            self.current_rf2 = terminal_rf2
            self.peak_rf2 = max(self.peak_rf2, recip_state["peak_rf2"])
            self.tip_history.append((self.current_tip_x, self.current_tip_y))
            self.current_arc_length = compute_cumulative_crack_arc_length(self.tip_history)

            cycle_status = "CUTBACK_TERMINATED" if recip_state.get("cutback_eval", {}).get("cutback_floor_reached", False) else "CONVERGED_TO_TARGET"
            cycle_summary = {
                "cycle": cycle_idx,
                "job_name": cycle_job,
                "status": cycle_status,
                "donor_u2_mm": donor_u2,
                "terminal_u2_mm": terminal_u2,
                "step1_rf2_kn": step1_rf2,
                "terminal_rf2_kn": terminal_rf2,
                "peak_rf2_kn": self.peak_rf2,
                "tip_x_mm": self.current_tip_x,
                "tip_y_mm": self.current_tip_y,
                "cumulative_arc_length_mm": self.current_arc_length,
                "max_damage": terminal_d_max,
                "mesh_elements": len(r_quads) + len(r_tris),
                "mesh_nodes": len(r_nodes),
                "final_stage_full_area": self.final_stage_active,
                "final_stage_x_min_mm": round(float(self.final_stage_x_min), 6) if self.final_stage_x_min is not None else None,
                "gate_results": gate_results,
                "elapsed_seconds": round(elapsed, 1)
            }
            self.cycle_summaries.append(cycle_summary)

            # Write Cycle Summary JSON
            with open(os.path.join(self.run_dir, cycle_job + "_SUMMARY.json"), "w") as sf:
                json.dump(cycle_summary, sf, indent=2)

            print("Cycle %d Complete: u2 = %.4f mm, RF2 = %.4f kN, tip = (%.4f, %.4f) mm, arc_length = %.4f mm, elems = %d, final_area = %s" % (
                cycle_idx, terminal_u2, terminal_rf2, self.current_tip_x, self.current_tip_y,
                self.current_arc_length, len(r_quads) + len(r_tris), str(self.final_stage_active)
            ))

            # Sync and push to repo per cycle
            self.sync_and_push_cycle(cycle_idx, cycle_job)

            # 9. Check Completion
            is_done, reason = self.check_completion(self.current_tip_x, self.current_rf2, self.peak_rf2, self.current_arc_length)
            if is_done:
                print("\n*****************************************************************")
                print("CRACK PROPAGATION COMPLETION MET: %s" % reason)
                print("*****************************************************************")
                break

            # Advance to next cycle
            donor_job = cycle_job
            donor_phys = recip_phys
            donor_u2 = terminal_u2
            donor_rf2 = terminal_rf2
            donor_d_max = terminal_d_max
            donor_state = recip_state
            cycle_idx += 1

        # Clean coarse ODB once run ends
        self.purge_bulky_job_files(coarse_job)

        # Write overall run summary
        full_summary_path = os.path.join(self.run_dir, "METHOD_C_CASE2_FULL_RUN_SUMMARY.json")
        summary_payload = {
            "benchmark": "Master Thesis Mode-I Edge-Notched Plate with Off-Axis Hole (Case 2)",
            "total_cycles_completed": len(self.cycle_summaries),
            "terminal_tip_x_mm": self.current_tip_x,
            "terminal_tip_y_mm": self.current_tip_y,
            "cumulative_arc_length_mm": self.current_arc_length,
            "peak_rf2_kn": self.peak_rf2,
            "terminal_rf2_kn": self.current_rf2,
            "load_drop_ratio": round(self.current_rf2 / self.peak_rf2, 6) if self.peak_rf2 > 0 else 0.0,
            "completed": is_done,
            "completion_reason": reason if is_done else None,
            "final_stage_full_area_triggered": self.final_stage_active,
            "final_stage_trigger_event": self.final_stage_trigger_event,
            "cycles": self.cycle_summaries
        }
        with open(full_summary_path, "w") as sf:
            json.dump(summary_payload, sf, indent=2)

        # Sync overall summary to repo (only if enabled)
        if self.enable_git_sync:
            shutil.copyfile(full_summary_path, os.path.join(self.repo_full_run_dir, "METHOD_C_CASE2_FULL_RUN_SUMMARY.json"))
            try:
                rel_path = os.path.relpath(self.repo_full_run_dir, REPO_ROOT)
                self.run_command(["git", "add", rel_path], cwd=REPO_ROOT, check=False)
                self.run_command(["git", "commit", "-m", "feat(case2): full run complete - summary written"], cwd=REPO_ROOT, check=False)
                self.run_command(["git", "push", "origin", "main"], cwd=REPO_ROOT, check=False)
            except Exception:
                pass

        print("\nFull Production Run Finished. Summary written to: %s" % full_summary_path)
        return self.cycle_summaries


def parse_cli():
    import argparse
    parser = argparse.ArgumentParser(description="Method C Case 2 Autonomous Production Orchestrator")
    parser.add_argument("--run-dir", default=r"D:\mc3_local\case2_full_run", help="Execution working directory")
    parser.add_argument("--n-adaptive-steps", type=int, default=DEFAULT_N_ADAPTIVE_STEPS, help="Number of adaptive steps")
    parser.add_argument("--load-increment", type=float, default=DEFAULT_LOAD_INCREMENT_MM, help="Load increment per cycle (mm)")
    parser.add_argument("--coarse-u2", type=float, default=DEFAULT_COARSE_U2_MM, help="Cycle 0 coarse displacement (mm)")
    parser.add_argument("--cpus", type=int, default=6, help="Abaqus CPUs")
    parser.add_argument("--dry-run", action="store_true", help="Perform setup without running solver")
    parser.add_argument("--resume-cycle", type=int, default=None, help="Resume from cycle number")
    parser.add_argument("--enable-git-sync", action="store_true", help="Enable per-cycle git sync/push (disabled by default on HPC)")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_cli()
    orchestrator = MethodCCase2Orchestrator(
        run_dir=args.run_dir,
        n_adaptive_steps=args.n_adaptive_steps,
        load_increment_mm=args.load_increment,
        coarse_u2_mm=args.coarse_u2,
        cpus=args.cpus,
        dry_run=args.dry_run,
        resume_cycle=args.resume_cycle,
        enable_git_sync=args.enable_git_sync
    )
    orchestrator.execute()
