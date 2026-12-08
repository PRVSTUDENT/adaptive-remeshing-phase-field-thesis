# -*- coding: utf-8 -*-
"""
models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/case3_uel_v3_r2.py
===========================================================================
Minimal surgical Stage K revision of Package 303 addressing V303-COMMIT-01..03,
V303-SWEEP-01, V303-ROLLBACK-AUDIT-01, V303-SCALE-01, and V303-UNITS-02 while
preserving exact Package 303 physical residuals and 4-block coupled tangents.
"""

from __future__ import print_function, division

import csv
import hashlib
import importlib.util
import math
import os
import sys

import numpy as np

PKG304_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(PKG304_DIR, "..", "..", ".."))
PKG303_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1")
UEL_V3_R2_PATH = os.path.join(PKG304_DIR, "f42_mixed_uel_v3_r2.for")
CRITERIA_PATH = os.path.join(PKG304_DIR, "PROSPECTIVE_ACCEPTANCE_CRITERIA.json")
UEL_CAPACITY = 150000

# V303-UNITS-02 corrected: 1 kN*mm = 1000 N * 0.001 m = 1.0 J = 1000 mJ
PHYSICAL_UNITS = {
    "length": "mm",
    "displacement": "mm",
    "force": "kN",
    "youngs_modulus": "kN/mm^2 (1 GPa = 1 kN/mm^2)",
    "fracture_toughness_Gc": "kN/mm",
    "adopted_thickness": "1.0 mm (plane strain)",
    "total_energy_at_t1mm": "kN*mm (1 kN*mm = 1.0 J = 1000 mJ)",
    "energy_per_unit_thickness": "kN*mm/mm = kN (1 J/mm)",
    "phase_residual_and_multiplier_at_t1mm": "kN*mm (1 J generalized force conjugate to dimensionless d)",
    "stress": "kN/mm^2 (GPa)",
}


def _load_isolated_module(module_name, file_path):
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


_v3 = _load_isolated_module(
    "pkg303_case3_uel_v3_r1",
    os.path.join(PKG303_DIR, "case3_uel_v3_r1.py"),
)

# Re-export verified helpers cleanly without duplicating math
FROZEN_UEL_SHA256 = _v3.FROZEN_UEL_SHA256
CAPACITY_UEL_SHA256 = _v3.CAPACITY_UEL_SHA256
GP_ENGINE_SHA256 = _v3.GP_ENGINE_SHA256
compute_sha256 = _v3.compute_sha256
parse_sta_file = _v3.parse_sta_file
parse_authoritative_sta_rows = _v3.parse_authoritative_sta_rows
parse_riks_lpf_from_dat = _v3.parse_riks_lpf_from_dat
parse_energy_csv_strict = _v3.parse_energy_csv_strict
parse_u5_state_audit_csv = _v3.parse_u5_state_audit_csv
parse_rollback_audit_csv = _v3.parse_rollback_audit_csv
parse_all_node_print_blocks_from_dat = _v3.parse_all_node_print_blocks_from_dat
u5_element_residual_and_tangent = _v3.u5_element_residual_and_tangent
combined_q4_t3_residual_and_tangent = _v3.combined_q4_t3_residual_and_tangent
assemble_combined_system_residuals = _v3.assemble_combined_system_residuals
build_u5_node_mapping = _v3.build_u5_node_mapping
validate_u5_node_mapping = _v3.validate_u5_node_mapping
validate_or_reject_box_bounds = _v3.validate_or_reject_box_bounds
assemble_phase_system = _v3.assemble_phase_system
solve_box_pdas = _v3.solve_box_pdas
audit_chronological_v3_run = _v3.audit_chronological_v3_run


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


def write_small_uel_v3_r2_probe_deck(
    inp_path,
    nodes,
    quads,
    tris,
    props_mat,
    h_init,
    step_lines,
    lb_vec,
    ub_vec,
    pen_c=1.0,
    commit_stat_tol=1.0e-7,
    commit_feas_tol=1.0e-9,
    snapshot_flag=1,
):
    """
    Write a Package 304 Abaqus deck with:
      - U11 (Q4) & U13 (T3) combined DOFs (1,2,3), PROPERTIES=7, VARIABLES=22;
      - U5 (1-node) DOFs (3,4), PROPERTIES=13 passing:
        (l0, Gc, E, nu, k, N_PHYS, 2.0, U5_OFFSET, PEN_C, COMMIT_STAT_TOL,
         COMMIT_FEAS_TOL, N_U5_EXPECTED, SNAPSHOT_FLAG);
      - Independent V303-SCALE-01 topology validation before writing.
    """
    l0, gc, e_mod, nu, k_res = [float(x) for x in props_mat]
    all_eids = sorted(set(quads.keys()) | set(tris.keys()))
    n_phys = max(all_eids)
    phase_elems = {**quads, **tris}
    u5_offset = 3 * n_phys
    u5_entries = build_u5_node_mapping(phase_elems, nodes, u5_offset)
    topo = validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset, u5_entries)
    nid_to_u5_slot = {int(row["nid"]): int(row["slot"]) for row in u5_entries}

    sorted_nids = sorted(nodes.keys())
    nid_to_idx = {nid: i for i, nid in enumerate(sorted_nids)}
    lb_arr, ub_arr, _ = validate_or_reject_box_bounds(
        lb_vec, ub_vec, node_ids=sorted_nids, production_strict=True
    )

    for eid in quads:
        for gpt in range(1, 5):
            hv = h_init[(eid, gpt)]
            if not math.isfinite(hv) or hv < 0.0:
                raise ValueError("Invalid H_init at Q4 elem %d gp %d: %r" % (eid, gpt, hv))
    for eid in tris:
        hv = h_init[(eid, 1)]
        if not math.isfinite(hv) or hv < 0.0:
            raise ValueError("Invalid H_init at T3 elem %d gp 1: %r" % (eid, hv))

    with open(inp_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("*HEADING\nPKG304 UEL-V3-R2 COMBINED SAME-STATE PROBE (CONSTR_MODE=2)\n")
        out.write("*PREPRINT, ECHO=NO, MODEL=NO, HISTORY=NO\n")
        out.write("*NODE\n")
        for nid in sorted_nids:
            out.write("%d, %.10f, %.10f\n" % (nid, nodes[nid][0], nodes[nid][1]))

        if quads:
            out.write("*USER ELEMENT, NODES=4, TYPE=U11, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n")
            for eid in sorted(quads.keys()):
                out.write("%d, %d, %d, %d, %d\n" % ((eid,) + quads[eid]))

        if tris:
            out.write("*USER ELEMENT, NODES=3, TYPE=U13, PROPERTIES=7, COORDINATES=2, VARIABLES=22, UNSYMM\n1, 2, 3\n")
            out.write("*ELEMENT, TYPE=U13, ELSET=COMB_TRI\n")
            for eid in sorted(tris.keys()):
                out.write("%d, %d, %d, %d\n" % ((eid,) + tris[eid]))

        out.write("*USER ELEMENT, NODES=1, TYPE=U5, PROPERTIES=13, COORDINATES=2, VARIABLES=22, UNSYMM\n3, 4\n")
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

        min_y = min(xy[1] for xy in nodes.values())
        max_y = max(xy[1] for xy in nodes.values())
        bot_nids = [n for n in sorted_nids if abs(nodes[n][1] - min_y) < 1.0e-9]
        top_nids = [n for n in sorted_nids if abs(nodes[n][1] - max_y) < 1.0e-9]
        out.write("*NSET, NSET=N_BOT\n" + ", ".join(str(x) for x in bot_nids) + "\n")
        out.write("*NSET, NSET=N_TOP\n" + ", ".join(str(x) for x in top_nids) + "\n")
        out.write("*NSET, NSET=N_SIDES\n" + ", ".join(str(x) for x in sorted_nids) + "\n")

        if quads:
            out.write("*UEL PROPERTY, ELSET=COMB_QUAD\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        if tris:
            out.write("*UEL PROPERTY, ELSET=COMB_TRI\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0\n" % (
                l0, gc, e_mod, nu, k_res, float(n_phys)
            ))
        # Abaqus *UEL PROPERTY max 8 entries per line: 8 on line 1, 5 on line 2
        out.write(
            "*UEL PROPERTY, ELSET=CONSTR_U5\n%.10f, %.10f, %.6f, %.6f, %.6e, %.1f, 2.0, %.1f,\n"
            "%.10f, %.6e, %.6e, %.1f, %.1f\n" % (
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
            h1, h2, h3, h4 = [h_init[(eid, g)] for g in range(1, 5)]
            slots = [float(nid_to_u5_slot[nid]) for nid in quads[eid]]
            sv = [0.0] * 4 + [h1, h2, h3, h4, h1, h2, h3, h4, 0.0, 0.0, 1.0 + k_res, h1, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for eid in sorted(tris.keys()):
            hv = h_init[(eid, 1)]
            slots = [float(nid_to_u5_slot[nid]) for nid in tris[eid]] + [0.0]
            sv = [0.0, 0.0, 0.0, 0.0, hv, hv, hv, hv, hv, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0 + k_res, hv, 0.0, 0.0] + slots
            out.write("%8d, " % eid + ", ".join("%14.7e" % v for v in sv[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv[15:22]) + "\n")
        for row in u5_entries:
            idx = nid_to_idx[row["nid"]]
            sv_u5 = [float(lb_arr[idx]), float(ub_arr[idx]), 0.0, float(row["nid"]), float(row["x"]), float(row["y"])] + [0.0] * 16
            out.write("%8d, " % row["u5_eid"] + ", ".join("%14.7e" % v for v in sv_u5[:7]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[7:15]) + "\n")
            out.write("  " + ", ".join("%14.7e" % v for v in sv_u5[15:22]) + "\n")

        for sline in step_lines:
            out.write(sline.rstrip("\n") + "\n")

    return {"u5_offset": u5_offset, "u5_entries": u5_entries, "n_phys": n_phys, "topology": topo}


def parse_rollback_snapshots_csv(csv_path):
    """
    V303-ROLLBACK-AUDIT-01 parser: reads lossless per-node & per-GP snapshot records
    from uel_rollback_snapshots.csv grouped chronologically by (Event, Step, Increment, Attempt, Rollback).
    """
    if not os.path.isfile(csv_path):
        raise ValueError("Missing lossless rollback snapshots CSV: %s" % csv_path)
    events = []
    cur_sig = None
    cur_blk = None
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            sig = (
                row["Event"].strip(),
                int(row["Step"]),
                int(row["Increment"]),
                int(row["Attempt"]),
                int(row["Rollback"]),
            )
            if sig != cur_sig:
                cur_sig = sig
                cur_blk = {
                    "event": sig[0],
                    "step": sig[1],
                    "increment": sig[2],
                    "attempt": sig[3],
                    "rollback": sig[4],
                    "nodes": {},
                    "gps": {},
                }
                events.append(cur_blk)
            kind = row["Kind"].strip()
            i1, i2 = int(row["Idx1"]), int(row["Idx2"])
            vals = [float(row["Val%d" % k]) for k in range(1, 7)]
            if kind == "NODE":
                cur_blk["nodes"][i1] = {
                    "slot": i1,
                    "nid": i2,
                    "d_trial": vals[0],
                    "d_comm": vals[1],
                    "lb_comm": vals[2],
                    "ub_comm": vals[3],
                    "lam_trial": vals[4],
                    "lam_comm": vals[5],
                }
            elif kind == "GP":
                cur_blk["gps"][(i1, i2)] = {
                    "eid": i1,
                    "kpt": i2,
                    "h_trial": vals[0],
                    "h_comm": vals[1],
                    "phase_trial": vals[2],
                    "phase_comm": vals[3],
                }
    return events


def verify_array_level_rollback_snapshots(events, expected_n_nodes, expected_n_gps, sta_rejected_keys):
    """
    Verify lossless per-node (d, lb, ub, lam) and per-GP (H, phase) restoration on every
    authentic cutback retry matching .sta rejected attempt keys.
    """
    last_committed = None
    verified_pairs = []
    for idx, blk in enumerate(events):
        if blk["event"] == "LOP2_COMMIT":
            last_committed = blk
        elif blk["event"] == "LOP1_BEFORE_RESTORE" and idx + 1 < len(events):
            nxt = events[idx + 1]
            if nxt["event"] != "LOP1_AFTER_RESTORE":
                continue
            key = (blk["step"], blk["increment"])
            if key not in sta_rejected_keys:
                continue
            if last_committed is None:
                raise ValueError("Cutback rollback occurred before any LOP2_COMMIT snapshot at %s" % (key,))
            if len(blk["nodes"]) != expected_n_nodes or len(nxt["nodes"]) != expected_n_nodes:
                raise ValueError("Incomplete node snapshot at %s" % (key,))
            if len(blk["gps"]) != expected_n_gps or len(nxt["gps"]) != expected_n_gps:
                raise ValueError("Incomplete GP snapshot at %s" % (key,))

            # Compute exact per-node & per-GP rejected excursion and post-restore error vs last_committed!
            d_exc = max(abs(blk["nodes"][s]["d_trial"] - last_committed["nodes"][s]["d_comm"]) for s in blk["nodes"])
            lam_exc = max(abs(blk["nodes"][s]["lam_trial"] - last_committed["nodes"][s]["lam_comm"]) for s in blk["nodes"])
            h_exc = max(abs(blk["gps"][g]["h_trial"] - last_committed["gps"][g]["h_comm"]) for g in blk["gps"])

            err_d = max(abs(nxt["nodes"][s]["d_trial"] - last_committed["nodes"][s]["d_comm"]) for s in nxt["nodes"])
            err_lb = max(abs(nxt["nodes"][s]["lb_comm"] - last_committed["nodes"][s]["lb_comm"]) for s in nxt["nodes"])
            err_ub = max(abs(nxt["nodes"][s]["ub_comm"] - last_committed["nodes"][s]["ub_comm"]) for s in nxt["nodes"])
            err_lam = max(abs(nxt["nodes"][s]["lam_trial"] - last_committed["nodes"][s]["lam_comm"]) for s in nxt["nodes"])
            err_h = max(abs(nxt["gps"][g]["h_trial"] - last_committed["gps"][g]["h_comm"]) for g in nxt["gps"])
            err_ph = max(abs(nxt["gps"][g]["phase_trial"] - last_committed["gps"][g]["phase_comm"]) for g in nxt["gps"])

            # Deterministic SHA-256 fingerprint of committed vs restored arrays
            def _fp(b, trial=False):
                parts = []
                for s in sorted(b["nodes"]):
                    nr = b["nodes"][s]
                    parts.append("%.16e,%.16e,%.16e,%.16e" % (
                        nr["d_trial" if trial else "d_comm"],
                        nr["lb_comm"], nr["ub_comm"],
                        nr["lam_trial" if trial else "lam_comm"],
                    ))
                for g in sorted(b["gps"]):
                    gr = b["gps"][g]
                    parts.append("%.16e,%.16e" % (
                        gr["h_trial" if trial else "h_comm"],
                        gr["phase_trial" if trial else "phase_comm"],
                    ))
                return hashlib.sha256(";".join(parts).encode("utf-8")).hexdigest().upper()

            fp_committed = _fp(last_committed, trial=False)
            fp_restored = _fp(nxt, trial=True)
            verified_pairs.append({
                "step": key[0],
                "increment": key[1],
                "attempt": blk["attempt"],
                "rollback": blk["rollback"],
                "prior_committed_key": [last_committed["step"], last_committed["increment"]],
                "n_nodes_checked": expected_n_nodes,
                "n_gps_checked": expected_n_gps,
                "rejected_excursion_max_d": d_exc,
                "rejected_excursion_max_lam": lam_exc,
                "rejected_excursion_max_h": h_exc,
                "restoration_err_max_d": err_d,
                "restoration_err_max_lb": err_lb,
                "restoration_err_max_ub": err_ub,
                "restoration_err_max_lam": err_lam,
                "restoration_err_max_h": err_h,
                "restoration_err_max_phase": err_ph,
                "committed_array_sha256": fp_committed,
                "restored_array_sha256": fp_restored,
                "exact_hash_match": fp_committed == fp_restored,
            })
    return verified_pairs
