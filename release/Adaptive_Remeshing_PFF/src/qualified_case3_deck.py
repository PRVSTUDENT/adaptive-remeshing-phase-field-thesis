"""Recorded Case 3 incremental U deck helpers; offline port pending review.

models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/pdas_phase_field.py sha256=6444074C987E296C4FFDB6B113104F3C7B1A45A87DB140376E6DDACE906CD8B9
models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/case3_uel_v2_r1.py sha256=649439EA19569EF0922F96B76F656C86C36E7171AF676728C758EC413EE9DF2E
models/pandey_kumar_mode1/303_method_c_case3_uel_v3_r1/case3_uel_v3_r1.py sha256=D5018DC6D8F0E79B3C57546B0C3087F477116847AAF0423F2A309EFED33AD994
models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/case3_uel_v3_r2.py sha256=A6EAE14724D035DE1E960D2C7E593DE84D0CE90BB328AEE39320066130F6C26F
models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py sha256=757A68BDF2694917D6B3176B83FD4E1E1BDAE02BF4579DAF74D45D8EB1870D74
models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/state_transfer_and_deck.py sha256=B83338FEC1F48C323735E3A7CAE6D51893CA84A2C273F33A2496B54B85FD684A
"""

import hashlib
import math
import re
import numpy as np
from types import SimpleNamespace
UEL_CAPACITY = 150000

class InfeasibleBoundsError(ValueError):
    """Raised fail-closed when physical or box feasibility (0 <= d_lower <= d_upper <= 1) is violated."""

    def __init__(self, violating_nodes, max_excess, reason="lower_exceeds_upper"):
        self.violating_nodes = violating_nodes
        self.max_excess = float(max_excess)
        self.reason = reason
        sample = violating_nodes[:10]
        super(InfeasibleBoundsError, self).__init__(
            "Fail-closed: Infeasible phase-field box bounds (%s) at %d nodes (max_excess=%.6e; sample=%r)"
            % (reason, len(violating_nodes), max_excess, sample)
        )

def validate_or_reject_box_bounds(
    d_lower,
    d_upper=1.0,
    node_ids=None,
    production_strict=True,
    eq_tol=1e-15,
):
    """
    P300-PDAS-02: Strict validation separating exact physical admissibility
    (0.0 <= d_lower <= d_upper <= 1.0) from numerical equal-bound identification (eq_tol).
    Never silently clips or overlooks negative lower bounds or upper > 1.
    """
    lb = np.asarray(d_lower, dtype=np.float64)
    ub = np.full_like(lb, float(d_upper)) if np.ndim(d_upper) == 0 else np.asarray(d_upper, dtype=np.float64)
    if lb.shape != ub.shape:
        raise ValueError("Fail-closed: d_lower shape %s != d_upper shape %s" % (lb.shape, ub.shape))
    if not (np.all(np.isfinite(lb)) and np.all(np.isfinite(ub))):
        raise ValueError("Fail-closed: Non-finite box bounds supplied.")

    if production_strict:
        neg_lb = np.where(lb < 0.0)[0]
        if len(neg_lb) > 0:
            viols = [
                (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(-lb[i]))
                for i in neg_lb
            ]
            raise InfeasibleBoundsError(viols, float(np.max(-lb[neg_lb])), reason="negative_lower_bound")
        over_ub = np.where(ub > 1.0)[0]
        if len(over_ub) > 0:
            viols = [
                (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(ub[i] - 1.0))
                for i in over_ub
            ]
            raise InfeasibleBoundsError(viols, float(np.max(ub[over_ub] - 1.0)), reason="upper_exceeds_one")

    excess = lb - ub
    bad = np.where(excess > 0.0)[0]
    if len(bad) > 0:
        viols = [
            (int(node_ids[i]) if node_ids is not None else int(i), float(lb[i]), float(ub[i]), float(excess[i]))
            for i in bad
        ]
        raise InfeasibleBoundsError(viols, float(np.max(excess[bad])), reason="lower_exceeds_upper")

    tied_mask = np.abs(ub - lb) <= float(eq_tol)
    return lb, ub, tied_mask

def build_u5_node_mapping(phase_elements, nodes_dict, u5_offset, capacity=UEL_CAPACITY):
    """
    Implement V2-NODE-IDENTITY-01:
      - Physical phase node set = union of vertices of JTYPE=1/3 elements ONLY
        (automatically excludes mechanical RP and UMAT-only entities).
      - Sparse/nonconsecutive node labels and coincident slit-flank nodes are kept
        distinct by exact node label.
      - Sequential compact slots 1..N_ph_nodes map via JELEM = u5_offset + slot.
    """
    if not isinstance(u5_offset, int) or u5_offset < 2 * len(phase_elements):
        raise ValueError("u5_offset=%r must be >= 2*len(phase_elements)=%d" % (u5_offset, 2 * len(phase_elements)))

    phase_nid_set = set()
    for conn in phase_elements.values():
        for nid in conn:
            if nid not in nodes_dict:
                raise ValueError("Phase element references missing node ID %d" % nid)
            phase_nid_set.add(int(nid))

    sorted_nids = sorted(phase_nid_set)
    if len(sorted_nids) > capacity:
        raise ValueError("Phase node count %d exceeds UEL capacity %d" % (len(sorted_nids), capacity))

    entries = []
    for slot, nid in enumerate(sorted_nids, start=1):
        eid_u5 = u5_offset + slot
        xy = nodes_dict[nid]
        entries.append({
            "u5_eid": eid_u5,
            "slot": slot,
            "nid": nid,
            "x": float(xy[0]),
            "y": float(xy[1]),
        })
    return entries

def validate_u5_node_mapping(entries, expected_phase_nids, u5_offset, nodes_dict, capacity=UEL_CAPACITY):
    """Validate completeness, uniqueness, bijection, coordinate match, and capacity before solver launch."""
    seen_eids = set()
    seen_slots = set()
    seen_nids = set()
    expected_set = set(int(x) for x in expected_phase_nids)
    for row in entries:
        eid = int(row["u5_eid"])
        slot = int(row["slot"])
        nid = int(row["nid"])
        if eid != u5_offset + slot:
            raise ValueError("U5 element ID %d inconsistent with offset %d + slot %d" % (eid, u5_offset, slot))
        if slot < 1 or slot > capacity:
            raise ValueError("U5 slot %d out of [1, %d]" % (slot, capacity))
        if eid in seen_eids:
            raise ValueError("Duplicate U5 element ID %d" % eid)
        if slot in seen_slots:
            raise ValueError("Duplicate U5 slot %d" % slot)
        if nid in seen_nids:
            raise ValueError("Duplicate U5 mapping for node %d" % nid)
        if nid not in nodes_dict:
            raise ValueError("Mapped node %d missing from nodes_dict" % nid)
        xy = nodes_dict[nid]
        if abs(float(row["x"]) - float(xy[0])) > 1.0e-9 or abs(float(row["y"]) - float(xy[1])) > 1.0e-9:
            raise ValueError("Coordinate mismatch for U5 node %d" % nid)
        seen_eids.add(eid)
        seen_slots.add(slot)
        seen_nids.add(nid)

    missing = expected_set - seen_nids
    extra = seen_nids - expected_set
    if missing:
        raise ValueError("Missing U5 mappings for %d phase nodes (first=%s)" % (len(missing), sorted(missing)[:5]))
    if extra:
        raise ValueError("Unexpected extra U5 mappings for %d non-phase nodes (first=%s)" % (len(extra), sorted(extra)[:5]))
    return True

def _shape_q4(xi, eta):
    n = np.array([
        0.25 * (1.0 - xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 - eta),
        0.25 * (1.0 + xi) * (1.0 + eta),
        0.25 * (1.0 - xi) * (1.0 + eta),
    ], dtype=np.float64)
    dn = np.array([
        [-0.25 * (1.0 - eta), 0.25 * (1.0 - eta), 0.25 * (1.0 + eta), -0.25 * (1.0 + eta)],
        [-0.25 * (1.0 - xi), -0.25 * (1.0 + xi), 0.25 * (1.0 + xi), 0.25 * (1.0 - xi)],
    ], dtype=np.float64)
    return n, dn

def _shape_t3():
    xi = 0.333333333333333
    eta = 0.333333333333333
    n = np.array([xi, eta, 1.0 - xi - eta], dtype=np.float64)
    dn = np.array([
        [1.0, 0.0, -1.0],
        [0.0, 1.0, -1.0],
    ], dtype=np.float64)
    return n, dn

_v3 = SimpleNamespace(_shape_q4=_shape_q4, _shape_t3=_shape_t3)

def validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset, u5_entries, capacity=UEL_CAPACITY):
    """
    V303-SCALE-01 / V303-SWEEP-01 strict pre-datacheck topology authenticator:
      - Verifies contiguous 1..N_PHYS physical elements (Q4+T3 disjoint);
      - Verifies positive Jacobian detJ > 0 at every GP of every Q4/T3 element;
      - Verifies complete unique physical phase-node bijection to U5 slots 1..N_U5
        (excluding non-physical RPs or orphan nodes);
      - Verifies unique visualization element IDs 2*N_PHYS + eid and U5 IDs u5_offset + slot;
      - Verifies all counts strictly inside UEL_CAPACITY.
    """
    q_eids = set(int(e) for e in quads.keys())
    t_eids = set(int(e) for e in tris.keys())
    if q_eids & t_eids:
        raise ValueError("Overlapping Q4 and T3 element IDs: %s" % sorted(q_eids & t_eids)[:5])
    all_eids = sorted(q_eids | t_eids)
    n_phys = len(all_eids)
    if n_phys == 0 or all_eids != list(range(1, n_phys + 1)):
        raise ValueError("Physical element IDs must be contiguous 1..%d" % n_phys)
    if n_phys > capacity:
        raise ValueError("N_PHYS=%d exceeds capacity=%d" % (n_phys, capacity))

    phase_elems = {**quads, **tris}
    expected_phase_nids = set(int(nid) for conn in phase_elems.values() for nid in conn)
    validate_u5_node_mapping(u5_entries, expected_phase_nids, u5_offset, nodes, capacity=capacity)
    if u5_offset < 3 * n_phys:
        raise ValueError("u5_offset=%d must be >= 3*N_PHYS=%d to avoid CPE visualization collision" % (u5_offset, 3 * n_phys))

    nid_to_slot = {int(r["nid"]): int(r["slot"]) for r in u5_entries}
    n_u5 = len(u5_entries)
    if sorted(nid_to_slot.values()) != list(range(1, n_u5 + 1)):
        raise ValueError("U5 slots must be contiguous 1..%d" % n_u5)

    # Verify positive Jacobian at every GP and valid vertex-to-U5 slot mapping
    min_detj = float("inf")
    gp4 = [(-0.577350269189626, -0.577350269189626), (0.577350269189626, -0.577350269189626),
           (0.577350269189626, 0.577350269189626), (-0.577350269189626, 0.577350269189626)]
    for eid, conn in quads.items():
        if len(conn) != 4 or len(set(conn)) != 4:
            raise ValueError("Invalid Q4 connectivity at elem %d: %r" % (eid, conn))
        coords = np.array([nodes[n] for n in conn], dtype=np.float64)
        for n in conn:
            if n not in nid_to_slot:
                raise ValueError("Q4 elem %d node %d missing U5 slot" % (eid, n))
        for xi, eta in gp4:
            _, dn = _v3._shape_q4(xi, eta)
            jac = dn.dot(coords)
            detj = float(jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0])
            if not math.isfinite(detj) or detj <= 0.0:
                raise ValueError("Non-positive Jacobian at Q4 elem %d: detJ=%r" % (eid, detj))
            min_detj = min(min_detj, detj)
    for eid, conn in tris.items():
        if len(conn) != 3 or len(set(conn)) != 3:
            raise ValueError("Invalid T3 connectivity at elem %d: %r" % (eid, conn))
        coords = np.array([nodes[n] for n in conn], dtype=np.float64)
        for n in conn:
            if n not in nid_to_slot:
                raise ValueError("T3 elem %d node %d missing U5 slot" % (eid, n))
        _, dn = _v3._shape_t3()
        jac = dn.dot(coords)
        detj = float(jac[0, 0] * jac[1, 1] - jac[0, 1] * jac[1, 0])
        if not math.isfinite(detj) or detj <= 0.0:
            raise ValueError("Non-positive Jacobian at T3 elem %d: detJ=%r" % (eid, detj))
        min_detj = min(min_detj, detj)

    # Check coincident-coordinate distinct node IDs (e.g. sharp slit/notch flanks)
    coord_buckets = {}
    for nid in expected_phase_nids:
        k = (round(float(nodes[nid][0]), 7), round(float(nodes[nid][1]), 7))
        coord_buckets.setdefault(k, []).append(nid)
    coincident_pairs = sum(1 for v in coord_buckets.values() if len(v) > 1)

    return {
        "n_phys_elements": n_phys,
        "n_quads": len(quads),
        "n_tris": len(tris),
        "n_u5_nodes": n_u5,
        "n_non_phase_nodes_excluded": len(nodes) - n_u5,
        "coincident_coordinate_groups": coincident_pairs,
        "min_gp_detj": float(min_detj),
        "u5_offset": int(u5_offset),
        "max_element_id": int(u5_offset + n_u5),
        "topology_valid": True,
    }

_qualified_v3r2 = SimpleNamespace(build_u5_node_mapping=build_u5_node_mapping, validate_full_scale_v3_r2_topology=validate_full_scale_v3_r2_topology, validate_or_reject_box_bounds=validate_or_reject_box_bounds)

def parse_case3_mesh_and_sets_from_inp(inp_path):
    """
    Parse physical nodes, Q4/T3 elements (layer 1 U1/U3 or U11/U13 or CPE4/CPE3),
    boundary NSETs (N_LOWER_HOLE, N_UPPER_HOLE, N_RP), and *EQUATION definitions
    directly from an authentic Case 3 .inp file.
    """
    nodes = {}
    quads = {}
    tris = {}
    cpe_quads = {}
    cpe_tris = {}
    nsets = {}
    equations = []

    mode = None
    cur_nset = None
    eq_expect_terms = False
    with open(inp_path, "r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("**"):
                continue
            up = line.upper()
            if up.startswith("*"):
                mode = None
                cur_nset = None
                eq_expect_terms = False
                if up.startswith("*NODE") and not any(
                    up.startswith(k) for k in ("*NODE OUTPUT", "*NODE PRINT", "*NODE FILE")
                ):
                    mode = "NODE"
                elif up.startswith("*ELEMENT"):
                    if "TYPE=U1" in up and "TYPE=U11" not in up and "TYPE=U13" not in up:
                        mode = "Q4"
                    elif "TYPE=U11" in up:
                        mode = "Q4"
                    elif "TYPE=U3" in up or "TYPE=U13" in up:
                        mode = "T3"
                    elif "TYPE=CPE4" in up:
                        mode = "CPE4"
                    elif "TYPE=CPE3" in up:
                        mode = "CPE3"
                elif up.startswith("*NSET"):
                    m = re.search(r"NSET\s*=\s*([^,\s]+)", line, re.I)
                    if m:
                        cur_nset = m.group(1).strip()
                        nsets.setdefault(cur_nset, [])
                        mode = "NSET"
                elif up.startswith("*EQUATION"):
                    mode = "EQ_COUNT"
                continue

            parts = [p.strip() for p in line.split(",") if p.strip()]
            if mode == "NODE":
                nid = int(parts[0])
                nodes[nid] = (float(parts[1]), float(parts[2]))
            elif mode == "Q4":
                eid = int(parts[0])
                quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "T3":
                eid = int(parts[0])
                tris[eid] = tuple(int(p) for p in parts[1:4])
            elif mode == "CPE4":
                eid = int(parts[0])
                cpe_quads[eid] = tuple(int(p) for p in parts[1:5])
            elif mode == "CPE3":
                eid = int(parts[0])
                cpe_tris[eid] = tuple(int(p) for p in parts[1:4])
            elif mode == "NSET" and cur_nset is not None:
                for p in parts:
                    nsets[cur_nset].append(int(p))
            elif mode == "EQ_COUNT":
                n_terms = int(parts[0])
                mode = "EQ_TERMS"
                eq_expect_terms = n_terms
            elif mode == "EQ_TERMS":
                terms = []
                for k in range(0, len(parts), 3):
                    terms.append((int(parts[k]), int(parts[k + 1]), float(parts[k + 2])))
                equations.append(terms)
                mode = None
                eq_expect_terms = False

    if not quads and not tris and (cpe_quads or cpe_tris):
        quads = cpe_quads
        tris = cpe_tris

    return {
        "nodes": nodes,
        "quads": quads,
        "tris": tris,
        "nsets": nsets,
        "equations": equations,
    }

def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()

def _build_constrained_step_body(
    step_name,
    method_lines,
    u2_bc_mm,
    inc_limit=100,
    include_time_controls=False,
    include_file_format_ascii=False,
):
    lines = [
        "*STEP, NAME=%s, NLGEOM=NO, INC=%d, UNSYMM=YES" % (step_name, int(inc_limit)),
    ] + list(method_lines)
    if include_time_controls:
        lines += [
            "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
            "8, 12",
        ]
    lines += [
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.15e" % float(u2_bc_mm),
    ]
    if include_file_format_ascii:
        lines.append("*FILE FORMAT, ASCII")
    lines += [
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
    ]
    return lines

def build_incremental_u_step_lines_validated(
    delta_u2_mm=0.01,
    rp_nid=999999,
    advance_inc_limit=300,
    riks_init_arc=0.02,
    riks_max_arc=0.01,
):
    """
    Build clean 2-step genuine incremental-displacement Hold + Advance-RIKS schedule
    for INCR_U_MODE (U_LOC = U_BASE + U_ABAQUS, D_LOC = D_BASE + d_Abaqus).
    RIKS is strictly the LAST step in the deck (fixing 1426886 Abaqus pre error).
    """
    d_u2 = float(delta_u2_mm)
    if not math.isfinite(d_u2) or d_u2 <= 0.0:
        raise ValueError("Invalid continuation displacement increment: %r" % delta_u2_mm)
    lines = _build_constrained_step_body(
        step_name="Step-1-Hold",
        method_lines=["*STATIC", "1.0, 1.0, 1.0E-06, 1.0"],
        u2_bc_mm=0.0,
        inc_limit=50,
        include_time_controls=True,
        include_file_format_ascii=True,
    )
    lines.extend(
        _build_constrained_step_body(
            step_name="Step-2-Advance",
            method_lines=[
                "*STATIC, RIKS",
                "%.6g, 1.0, 1.0E-08, %.6g, , %d, 2, %.15e" % (float(riks_init_arc), float(riks_max_arc), int(rp_nid), d_u2),
            ],
            u2_bc_mm=d_u2,
            inc_limit=int(advance_inc_limit),
            include_time_controls=True,
            include_file_format_ascii=False,
        )
    )
    return lines

def write_case3_incr_u_deck_hp(
    inp_path,
    nodes,
    quads,
    tris,
    nsets,
    equations,
    props_mat,
    h_init,
    step_lines,
    u_base_by_nid,
    d_base_by_nid,
    lb_by_nid,
    ub_by_nid,
    lam_base_by_nid=None,
    hold_u2_mm=0.0,
    bc_tol_mm=1.0e-10,
    pen_c=1.0,
    commit_stat_tol=1.0e-6,
    commit_feas_tol=1.0e-7,
    snapshot_flag=1,
    heading="PKG312 REV312-R4-G01 INCR_U GENUINE MECHANICAL STATE INITIALIZATION",
):
    """
    High-precision serializer for isolated candidate f42_mixed_uel_v3_r2_incr_u.for
    encoding U_BASE (SVARS 23..30) and D_BASE (SVARS 31..34) on JTYPE=11/13 (NSVARS=34, PROPS(8)=1.0)
    and LB_0/LAM_0 on JTYPE=5 (PROPS(14)=1.0), enforcing kinematic boundary compatibility.
    """
    v3r2 = _qualified_v3r2
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = v3r2.build_u5_node_mapping(phase_elems, nodes, u5_offset)
    topo = v3r2.validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset, u5_entries)
    nid_to_u5_slot = {int(row["nid"]): int(row["slot"]) for row in u5_entries}

    phase_nids = sorted(int(r["nid"]) for r in u5_entries)
    lb_vec = np.array([float(lb_by_nid[n]) for n in phase_nids], dtype=np.float64)
    ub_vec = np.array([float(ub_by_nid[n]) for n in phase_nids], dtype=np.float64)
    lb_arr, ub_arr, _ = v3r2.validate_or_reject_box_bounds(lb_vec, ub_vec, node_ids=phase_nids, production_strict=True)
    lb_valid = {n: float(lb_arr[i]) for i, n in enumerate(phase_nids)}
    ub_valid = {n: float(ub_arr[i]) for i, n in enumerate(phase_nids)}

    u_clean = {int(n): (float(u_base_by_nid[n][0]), float(u_base_by_nid[n][1])) for n in nodes}
    for ln in nsets.get("N_LOWER_HOLE", []):
        ux, uy = u_clean[int(ln)]
        if max(abs(ux), abs(uy)) > bc_tol_mm:
            raise ValueError("N_LOWER_HOLE u_base deviates by %.3e > %.3e mm" % (max(abs(ux), abs(uy)), bc_tol_mm))
        u_clean[int(ln)] = (0.0, 0.0)
    for un in nsets.get("N_UPPER_HOLE", []) + nsets.get("N_RP", []):
        ux, uy = u_clean[int(un)]
        err = max(abs(ux), abs(uy - float(hold_u2_mm)))
        if err > bc_tol_mm:
            raise ValueError("N_UPPER_HOLE/N_RP u_base deviates by %.3e > %.3e mm" % (err, bc_tol_mm))
        u_clean[int(un)] = (0.0, float(hold_u2_mm))

    d_clean = {}
    for n in phase_nids:
        dv = float(d_base_by_nid[n])
        if not math.isfinite(dv) or dv < 0.0 or dv > 1.0:
            raise ValueError("Invalid d_base at node %d: %r" % (n, dv))
        d_clean[n] = dv
    lam_clean = {n: float((lam_base_by_nid or {}).get(n, 0.0)) for n in phase_nids}

    for eid in quads:
        for gpt in range(1, 5):
            hv = float(h_init[(eid, gpt)])
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d" % (eid, gpt))
    for eid in tris:
        hv = float(h_init[(eid, 1)])
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1" % eid)

    def _write_sv_record(out_fh, eid_val, sv_vals):
        # First line: eid + up to 7 values; continuation lines: up to 8 values each (<256 chars)
        out_fh.write("%d, " % eid_val + ", ".join("%.15e" % v for v in sv_vals[:7]) + "\n")
        for idx in range(7, len(sv_vals), 8):
            out_fh.write(" " + ", ".join("%.15e" % v for v in sv_vals[idx : idx + 8]) + "\n")

    sorted_all_nids = sorted(nodes.keys())
    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\n%s\n" % heading)
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        out.write("*NODE, NSET=ALLNODES\n")
        for nid in sorted_all_nids:
            out.write("%d, %.15e, %.15e\n" % (nid, nodes[nid][0], nodes[nid][1]))

        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U11, PROPERTIES=8, COORDINATES=2, VARIABLES=34, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))
        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=8, COORDINATES=2, VARIABLES=34, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U13, ELSET=COMB_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=14, COORDINATES=2, VARIABLES=34, UNSYMM\n3, 4\n")
        out.write("*ELEMENT, TYPE=U5, ELSET=CONSTR_U5\n")
        for row in u5_entries:
            out.write("%d, %d\n" % (row["u5_eid"], row["nid"]))

        if quads:
            out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + quads[eid]))
        if tris:
            out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + tris[eid]))

        all_vis = [x for x, flag in [("umatelem_quad", bool(quads)), ("umatelem_tri", bool(tris))] if flag]
        out.write("*ELSET, ELSET=All_elem\n" + ", ".join(all_vis) + "\n*ELSET, ELSET=umatelem\nAll_elem\n")

        for ns_name in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP"):
            if ns_name in nsets:
                out.write("*NSET, NSET=%s\n" % ns_name)
                vals = nsets[ns_name]
                for i in range(0, len(vals), 16):
                    out.write(", ".join(str(v) for v in vals[i : i + 16]) + "\n")

        if quads:
            out.write("*UEL PROPERTY, ELSET=COMB_QUAD\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        if tris:
            out.write("*UEL PROPERTY, ELSET=COMB_TRI\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        out.write(
            "*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, %.1f,\n"
            "%.10f, %.6e, %.6e, %.1f, %.1f, 1.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys), float(u5_offset),
                float(pen_c), float(commit_stat_tol), float(commit_feas_tol),
                float(len(u5_entries)), float(snapshot_flag),
            )
        )

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.6f, %.6f, %.1f\n*DEPVAR\n20\n" % (
            e_mod, nu, float(n_phys)
        ))

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [float(h_init[(eid, g)]) for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            u_b = [v for nid in quads[eid] for v in u_clean[nid]]
            d_b = [d_clean[nid] for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots + u_b + d_b
            _write_sv_record(out, eid, sv)
        for eid in sorted(tris.keys()):
            hv = float(h_init[(eid, 1)])
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            u_b = [v for nid in tris[eid] for v in u_clean[nid]] + [0.0, 0.0]
            d_b = [d_clean[nid] for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots + u_b + d_b
            _write_sv_record(out, eid, sv)
        for row in u5_entries:
            nid = int(row["nid"])
            sv_u5 = [lb_valid[nid], ub_valid[nid], lam_clean[nid], float(nid), float(row["x"]), float(row["y"]), d_clean[nid]] + [0.0] * 27
            _write_sv_record(out, row["u5_eid"], sv_u5)

        for eq_terms in equations:
            out.write("*EQUATION\n%d\n" % len(eq_terms))
            out.write(", ".join("%d, %d, %.6f" % (n, d, c) for (n, d, c) in eq_terms) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {
        "inp_path": inp_path,
        "inp_sha256": compute_sha256(inp_path),
        "n_phys": n_phys,
        "n_u5": len(u5_entries),
        "u5_offset": u5_offset,
        "topology": topo,
    }
