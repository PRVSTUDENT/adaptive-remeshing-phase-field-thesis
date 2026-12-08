# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/case3_uel_v2_r1.py
===========================================================================
Isolated Package 302 Stage I implementation for the constrained phase-field
UEL research variant (f42_mixed_uel_v2.for).

Preserves all frozen baselines (CE8D5EDC..., D9C47D11..., 6B421EB1...) and
historical packages (171 R12, 296..301). Reuses verified Package 301 helpers
without duplicating mesh, boundary, or extraction logic.
"""

from __future__ import print_function, division

import importlib.util
import math
import os
import sys

import numpy as np

PKG302_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG302_DIR, "..", "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
UEL_V2_PATH = os.path.join(PKG302_DIR, "f42_mixed_uel_v2.for")
CRITERIA_PATH = os.path.join(PKG302_DIR, "PROSPECTIVE_ACCEPTANCE_CRITERIA.json")
UEL_CAPACITY = 150000


def _load_isolated_module(module_name, file_path):
    """Load module under an explicit unique sys.modules key to avoid package collisions."""
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_r4 = _load_isolated_module(
    "pkg301_case3_defect_resolution_r4",
    os.path.join(PKG301_DIR, "case3_defect_resolution_r4.py"),
)
_pdas = _load_isolated_module(
    "pkg301_pdas_phase_field",
    os.path.join(PKG301_DIR, "pdas_phase_field.py"),
)

# Re-export verified helpers cleanly
FROZEN_UEL_SHA256 = _r4.FROZEN_UEL_SHA256
CAPACITY_UEL_SHA256 = "D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114"
GP_ENGINE_SHA256 = "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"
compute_sha256 = _r4.compute_sha256
parse_sta_file = _r4.parse_sta_file
parse_node_print_u3_from_dat = _r4.parse_node_print_u3_from_dat
extract_topological_boundary_sets = _r4.extract_topological_boundary_sets
verify_graph_crack_connectivity = _r4.verify_graph_crack_connectivity
transfer_nodal_fields_audited = _r4.transfer_nodal_fields_audited

InfeasibleBoundsError = _pdas.InfeasibleBoundsError
assemble_phase_system = _pdas.assemble_phase_system
validate_or_reject_box_bounds = _pdas.validate_or_reject_box_bounds
compute_kkt_metrics = _pdas.compute_kkt_metrics
solve_box_pdas = _pdas.solve_box_pdas


def u5_element_residual_and_tangent(d, lam, lb, ub, pen_c=1.0, eq_tol=1.0e-14):
    """
    Exact mathematical mirror of JTYPE=5 in f42_mixed_uel_v2.for.

    Equations:
      R_1^(U5) = +lam                          (RHS(1,1) = -lam, so global r_d + lam = 0)
      R_2^(U5) = Phi(d, lam) = pen_c * (Proj_[lb, ub](d + lam/pen_c) - d)
      AMATRX   = dR^(U5) / d[d, lam]

    Returns dict with rhs (2,), amatrx (2,2), phi, branch (0=FREE, 1=AL, 2=AU, 3=EQ),
    branch_name, and decomposed nonnegative multipliers (lam_L, lam_U).
    """
    if not (math.isfinite(d) and math.isfinite(lam) and math.isfinite(lb) and math.isfinite(ub)):
        raise ValueError("Non-finite input to u5_element_residual_and_tangent")
    if pen_c <= 0.0 or not math.isfinite(pen_c):
        raise ValueError("pen_c must be finite positive, got %r" % (pen_c,))
    if lb > ub:
        raise InfeasibleBoundsError([0], max_excess=float(lb - ub), reason="lower_exceeds_upper")

    z_val = d + lam / pen_c
    if abs(ub - lb) <= eq_tol:
        branch = 3
        branch_name = "EQUAL_BOUND"
        phi_val = pen_c * (lb - d)
        a21, a22 = -pen_c, 0.0
    elif z_val < lb:
        branch = 1
        branch_name = "ACTIVE_LOWER"
        phi_val = pen_c * (lb - d)
        a21, a22 = -pen_c, 0.0
    elif z_val > ub:
        branch = 2
        branch_name = "ACTIVE_UPPER"
        phi_val = pen_c * (ub - d)
        a21, a22 = -pen_c, 0.0
    else:
        branch = 0
        branch_name = "FREE"
        phi_val = lam
        a21, a22 = 0.0, 1.0

    rhs = np.array([-lam, -phi_val], dtype=np.float64)
    amatrx = np.array([[0.0, 1.0], [a21, a22]], dtype=np.float64)
    lam_l = max(0.0, -lam)
    lam_u = max(0.0, lam)
    return {
        "rhs": rhs,
        "amatrx": amatrx,
        "residual": np.array([lam, phi_val], dtype=np.float64),
        "phi": float(phi_val),
        "branch": branch,
        "branch_name": branch_name,
        "z_val": float(z_val),
        "lam_l": float(lam_l),
        "lam_u": float(lam_u),
    }


def solve_coupled_phase_u5_system(
    mesh,
    h_gp,
    props,
    lb,
    ub,
    pen_c=1.0,
    tol=1.0e-13,
    max_iter=30,
    d_init=None,
    lam_init=None,
):
    """
    Solve global [K_d + U5] coupled primal-dual complementarity system via semismooth Newton.

    Global unknowns per phase node i in 0..n-1: (d_i, lam_i).
    Uses strictly validated Package 301 physical assembly K_d(H), f_d(H) and
    exact JTYPE=5 residual/tangent assembly.
    """
    nids, nid_to_idx, k_sparse, f_vec = assemble_phase_system(mesh, h_gp, l0=props[0], Gc=props[1])
    k_mat = k_sparse.toarray()
    n = len(nids)
    lb_arr, ub_arr, _ = validate_or_reject_box_bounds(lb, ub, node_ids=nids, production_strict=True)

    d_vec = np.zeros(n, dtype=np.float64) if d_init is None else np.asarray(d_init, dtype=np.float64).copy()
    lam_vec = np.zeros(n, dtype=np.float64) if lam_init is None else np.asarray(lam_init, dtype=np.float64).copy()
    if d_vec.shape != (n,) or lam_vec.shape != (n,):
        raise ValueError("Initial state shape mismatch")

    history = []
    branches = np.zeros(n, dtype=np.int64)
    for it in range(1, max_iter + 1):
        r_phys = k_mat.dot(d_vec) - f_vec
        jac = np.zeros((2 * n, 2 * n), dtype=np.float64)
        rhs = np.zeros(2 * n, dtype=np.float64)
        jac[:n, :n] = k_mat
        rhs[:n] = -r_phys

        phi_vec = np.zeros(n, dtype=np.float64)
        for i in range(n):
            u5 = u5_element_residual_and_tangent(d_vec[i], lam_vec[i], lb_arr[i], ub_arr[i], pen_c=pen_c)
            branches[i] = u5["branch"]
            phi_vec[i] = u5["phi"]
            rhs[i] += u5["rhs"][0]
            rhs[n + i] += u5["rhs"][1]
            jac[i, i] += u5["amatrx"][0, 0]
            jac[i, n + i] += u5["amatrx"][0, 1]
            jac[n + i, i] += u5["amatrx"][1, 0]
            jac[n + i, n + i] += u5["amatrx"][1, 1]

        res_inf = float(np.max(np.abs(rhs)))
        history.append({"iter": it, "res_inf": res_inf, "phi_inf": float(np.max(np.abs(phi_vec)))})
        if res_inf <= tol and float(np.max(np.abs(phi_vec))) <= tol:
            break

        delta = np.linalg.solve(jac, rhs)
        d_vec += delta[:n]
        lam_vec += delta[n:]

    r_phys_final = k_mat.dot(d_vec) - f_vec
    lam_l = np.maximum(0.0, -lam_vec)
    lam_u = np.maximum(0.0, lam_vec)
    act_l_mask = (branches == 1) | ((branches == 3) & (lam_vec < 0.0))
    act_u_mask = (branches == 2) | ((branches == 3) & (lam_vec >= 0.0))
    kkt = compute_kkt_metrics(k_sparse, f_vec, d_vec, lb_arr, ub_arr, act_l_mask, act_u_mask)
    max_phi = float(
        max(
            abs(u5_element_residual_and_tangent(d_vec[i], lam_vec[i], lb_arr[i], ub_arr[i], pen_c=pen_c)["phi"])
            for i in range(n)
        )
    )
    kkt["max_phi_abs"] = max_phi
    kkt["stationarity_u5_inf"] = float(np.max(np.abs(r_phys_final + lam_vec)))
    kkt["equal_bound_nodes"] = [int(nids[i]) for i in range(n) if branches[i] == 3]
    kkt["active_lower_nodes_u5"] = [int(nids[i]) for i in range(n) if branches[i] == 1]
    kkt["active_upper_nodes_u5"] = [int(nids[i]) for i in range(n) if branches[i] == 2]
    kkt["free_nodes_u5"] = [int(nids[i]) for i in range(n) if branches[i] == 0]
    kkt["newton_iters"] = len(history)
    kkt["kkt_pass"] = (
        kkt["primal_violation_inf"] <= 1.0e-12
        and kkt["dual_lower_violation_inf"] <= 1.0e-12
        and kkt["dual_upper_violation_inf"] <= 1.0e-12
        and kkt["stationarity_inf"] <= 1.0e-12
        and kkt["stationarity_u5_inf"] <= 1.0e-12
        and kkt["max_phi_abs"] <= 1.0e-12
    )
    return {
        "nids": nids,
        "nid_to_idx": nid_to_idx,
        "d": d_vec,
        "lam": lam_vec,
        "lam_l": lam_l,
        "lam_u": lam_u,
        "r_phys": r_phys_final,
        "branches": branches,
        "kkt": kkt,
        "history": history,
        "k_mat": k_mat,
        "f_vec": f_vec,
    }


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


def simulate_uel_v2_trial_iteration_sequence(
    attempt_pos_m_sequences,
    h_committed_init=0.0,
    d_lb_init=0.0,
    constr_mode=1,
):
    """
    Deterministic model of UEXTERNALDB(LOP=1/2) + UEL history/damage trial logic.

    Demonstrates UEL-HISTORY-TRIAL-01 and V2-COMMIT-ROLLBACK-01:
      - attempt_pos_m_sequences: list of attempts [(iter_pos_m, iter_d_trial, converged_bool), ...]
        where each item has 'iters': list of (pos_m, d_trial) and 'converged': bool.
      - constr_mode=0 (legacy trial-max): SV_H_TRIAL = max(SV_H_TRIAL, pos_m) retains transient iterate spikes!
      - constr_mode=1 (UEL-v2): SV_H_TRIAL = max(SV_H_COMMITTED, pos_m) forgets transient iterate spikes,
        and LOP=1 on failed/cutback retry resets trial state cleanly from committed!
    """
    h_committed = float(h_committed_init)
    h_trial = h_committed
    lb_committed = float(d_lb_init)
    d_committed = lb_committed
    d_trial = d_committed
    events = []

    for att_idx, att in enumerate(attempt_pos_m_sequences, start=1):
        # LOP=1 restore from committed
        h_trial = h_committed
        d_trial = d_committed
        events.append({"event": "LOP1_RESTORE", "attempt": att_idx, "h_trial": h_trial, "h_committed": h_committed, "lb_committed": lb_committed})
        for it_idx, (pos_m, d_it) in enumerate(att["iters"], start=1):
            d_trial = float(d_it)
            if constr_mode == 0:
                if pos_m > h_trial:
                    h_trial = float(pos_m)
            else:
                h_trial = max(h_committed, float(pos_m))
            events.append({"event": "ITER", "attempt": att_idx, "iter": it_idx, "pos_m": float(pos_m), "h_trial": h_trial, "d_trial": d_trial})
        if att.get("converged", False):
            if d_trial < lb_committed - 1.0e-12 or d_trial > 1.0 + 1.0e-12:
                events.append({"event": "LOP2_REJECT_ABORT", "attempt": att_idx, "d_trial": d_trial, "lb_committed": lb_committed})
                raise InfeasibleBoundsError(
                    [0], max_excess=max(lb_committed - d_trial, d_trial - 1.0), reason="commit_gate_rejected"
                )
            h_committed = h_trial
            d_committed = d_trial
            lb_committed = max(lb_committed, min(1.0, d_trial))
            events.append({"event": "LOP2_COMMIT", "attempt": att_idx, "h_committed": h_committed, "d_committed": d_committed, "lb_committed": lb_committed})
        else:
            events.append({"event": "ATTEMPT_FAILED_CUTBACK", "attempt": att_idx, "h_trial_abandoned": h_trial, "d_trial_abandoned": d_trial})
            # Final LOP=1 restore before next attempt / caller inspection
            h_trial = h_committed
            d_trial = d_committed

    return {
        "h_committed": h_committed,
        "h_trial": h_trial,
        "lb_committed": lb_committed,
        "d_committed": d_committed,
        "d_trial": d_trial,
        "events": events,
    }


def write_9node_uel_v2_probe_deck(
    inp_path,
    nodes,
    quads,
    tris,
    props_mat,
    h_init,
    step_lines,
    constr_mode=1,
    lb_vec=None,
    ub_vec=None,
    pen_c=1.0,
    tight_controls=True,
    u3_node_print=True,
):
    """
    Write 9-node (or small) Q4/T3 Abaqus deck for either disabled parity (constr_mode=0,
    6-property exact original ABI) or U5-constrained probe (constr_mode=1, 7/9-property ABI).
    """
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    assert all_eids == list(range(1, n_phys + 1)), "Probe requires contiguous 1..N_PHYS elements"

    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = build_u5_node_mapping(phase_elems, nodes, u5_offset) if constr_mode == 1 else []
    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}

    if constr_mode == 1:
        lb_arr, ub_arr, _ = validate_or_reject_box_bounds(lb_vec, ub_vec, node_ids=sorted_nids, production_strict=True)
        expected_phase_nids = set(nid for conn in phase_elems.values() for nid in conn)
        validate_u5_node_mapping(u5_entries, expected_phase_nids, u5_offset, nodes)
    else:
        lb_arr = ub_arr = None

    # Validate finite non-negative GP history
    for eid in quads:
        for gpt in range(1, 5):
            hv = h_init[(eid, gpt)]
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d: %r" % (eid, gpt, hv))
    for eid in tris:
        hv = h_init[(eid, 1)]
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1: %r" % (eid, hv))

    nprops_14 = 7 if constr_mode == 1 else 6

    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nPKG302 UEL-V2 PROBE (CONSTR_MODE=%d)\n*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n" % constr_mode)
        out.write("*NODE\n")
        for nid in sorted_nids:
            out.write("%d, %.10f, %.10f\n" % (nid, nodes[nid][0], nodes[nid][1]))

        out.write("*USER ELEMENT, NODES=4, TYPE=U1, PROPERTIES=%d, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n" % nprops_14)
        out.write("*ELEMENT, TYPE=U1, ELSET=PHASE_QUAD\n")
        for eid in sorted(quads.keys()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))

        out.write("*USER ELEMENT, NODES=3, TYPE=U3, PROPERTIES=%d, COORDINATES=2, VARIABLES=18, UNSYMM\n3\n" % nprops_14)
        out.write("*ELEMENT, TYPE=U3, ELSET=PHASE_TRI\n")
        for eid in sorted(tris.keys()):
            out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=4, TYPE=U2, PROPERTIES=%d, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n" % nprops_14)
        out.write("*ELEMENT, TYPE=U2, ELSET=DISP_QUAD\n")
        for eid in sorted(quads.keys()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + n_phys,) + quads[eid]))

        out.write("*USER ELEMENT, NODES=3, TYPE=U4, PROPERTIES=%d, COORDINATES=2, VARIABLES=18, UNSYMM\n1, 2\n" % nprops_14)
        out.write("*ELEMENT, TYPE=U4, ELSET=DISP_TRI\n")
        for eid in sorted(tris.keys()):
            out.write("%d, %d, %d, %d\n" % ((eid + n_phys,) + tris[eid]))

        if constr_mode == 1:
            out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=9, COORDINATES=2, VARIABLES=18, UNSYMM\n3, 4\n")
            out.write("*ELEMENT, TYPE=U5, ELSET=CONSTR_U5\n")
            for row in u5_entries:
                out.write("%d, %d\n" % (row["u5_eid"], row["nid"]))

        out.write("*ELEMENT, TYPE=CPE4, ELSET=umatelem_quad\n")
        for eid in sorted(quads.keys()):
            out.write("%d, %d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + quads[eid]))

        out.write("*ELEMENT, TYPE=CPE3, ELSET=umatelem_tri\n")
        for eid in sorted(tris.keys()):
            out.write("%d, %d, %d, %d\n" % ((eid + 2 * n_phys,) + tris[eid]))

        out.write("*ELSET, ELSET=All_elem\numatelem_quad, umatelem_tri\n*ELSET, ELSET=umatelem\nAll_elem\n")
        min_y = min(xy[1] for xy in nodes.values())
        max_y = max(xy[1] for xy in nodes.values())
        bot_nids = [n for n in sorted_nids if abs(nodes[n][1] - min_y) < 1.0e-9]
        top_nids = [n for n in sorted_nids if abs(nodes[n][1] - max_y) < 1.0e-9]
        out.write("*NSET, NSET=N_BOT\n" + ", ".join(str(x) for x in bot_nids) + "\n")
        out.write("*NSET, NSET=N_TOP\n" + ", ".join(str(x) for x in top_nids) + "\n")
        out.write("*NSET, NSET=N_SIDES\n" + ", ".join(str(x) for x in sorted_nids) + "\n")

        for elset in ("PHASE_QUAD", "DISP_QUAD", "PHASE_TRI", "DISP_TRI"):
            if constr_mode == 1:
                out.write("*UEL PROPERTY, ELSET=%s\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 1.0\n" % (elset, l0, gc, e_mod, nu, k_res, float(n_phys)))
            else:
                out.write("*UEL PROPERTY, ELSET=%s\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f\n" % (elset, l0, gc, e_mod, nu, k_res, float(n_phys)))

        if constr_mode == 1:
            out.write("*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 1.0, %.1f,\n%.10f\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys), float(u5_offset), float(pen_c)
            ))

        out.write("*SOLID SECTION, ELSET=All_elem, MATERIAL=DUMMY_MAT\n1.0\n")
        out.write("*MATERIAL, NAME=DUMMY_MAT\n*USER MATERIAL, CONSTANTS=3\n%.6f, %.6f, %.1f\n*DEPVAR\n20\n" % (e_mod, nu, float(n_phys)))

        out.write("*INITIAL CONDITIONS, TYPE=SOLUTION\n")
        for eid in sorted(quads.keys()):
            h1, h2, h3, h4 = [h_init[(eid, g)] for g in range(1, 5)]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        for eid in sorted(tris.keys()):
            hv = h_init[(eid, 1)]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0]
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:18]) + "\n")
        if constr_mode == 1:
            for row in u5_entries:
                idx = nid_to_idx[row["nid"]]
                sv_u5 = [float(lb_arr[idx]), float(ub_arr[idx]), 0.0, float(row["nid"]), float(row["x"]), float(row["y"])] + [0.0] * 12
                out.write("%8d, " % row["u5_eid"] + ", ".join("%14.7e" % v for v in sv_u5[:7]) + "\n")
                out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[7:15]) + "\n")
                out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[15:18]) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")
            if constr_mode == 1 and tight_controls and sline.strip().upper().startswith("*STATIC"):
                # *CONTROLS is step-level in Abaqus: tighten field residuals after procedure keyword if not explicit
                pass

    return {"u5_offset": u5_offset, "u5_entries": u5_entries, "n_phys": n_phys}


def parse_all_node_print_blocks_from_dat(dat_path, component_names=("U3", "UR1")):
    """
    Parse every *NODE PRINT table matching exact column headers in one pass over .dat.

    Returns list of dicts sorted chronologically as printed in .dat:
      [{"step": int, "increment": int, "values": {nid: {comp: float}}}, ...]
    """
    import re
    target_set = tuple(component_names)
    blocks = []
    cur_step = None
    cur_inc = None
    in_table = False
    col_map = None
    cur_values = {}

    step_banner_re = re.compile(r"^\s*S\s*T\s*E\s*P\s+(\d+)\b", re.I)
    inc_re = re.compile(r"^\s*INCREMENT\s+(\d+)\s+SUMMARY", re.I)
    num_row_re = re.compile(r"^\s*(\d+)\s+([-+0-9.EeDd]+(?:\s+[-+0-9.EeDd]+)*)\s*$")

    def flush_block():
        nonlocal in_table, col_map, cur_values
        if in_table and cur_values and cur_step is not None and cur_inc is not None:
            blocks.append({"step": cur_step, "increment": cur_inc, "values": dict(cur_values)})
        in_table = False
        col_map = None
        cur_values = {}

    with open(dat_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            ms = step_banner_re.match(line)
            if ms:
                flush_block()
                cur_step = int(ms.group(1))
                continue
            mi = inc_re.match(line)
            if mi:
                flush_block()
                cur_inc = int(mi.group(1))
                continue
            tokens = line.split()
            if tokens and tokens[0] == "NODE":
                col_headers = [t for t in tokens[1:] if t != "FOOT-"]
                if all(c in col_headers for c in target_set):
                    flush_block()
                    col_map = {c: col_headers.index(c) for c in target_set}
                    in_table = True
                    cur_values = {}
                    continue
            if in_table:
                s = line.strip()
                if not s or s == "NOTE":
                    continue
                if s.startswith("MAXIMUM") or s.startswith("MINIMUM") or s.startswith("THE FOLLOWING"):
                    if cur_values:
                        flush_block()
                    continue
                mr = num_row_re.match(line)
                if mr:
                    nid = int(mr.group(1))
                    vals = [float(x.replace("D", "E").replace("d", "e")) for x in mr.group(2).split()]
                    row_dict = {}
                    ok = True
                    for c, idx in col_map.items():
                        if idx < len(vals):
                            row_dict[c] = vals[idx]
                        else:
                            ok = False
                    if ok:
                        cur_values[nid] = row_dict
                elif cur_values:
                    flush_block()
    flush_block()
    return blocks
