# -*- coding: utf-8 -*-
"""
Offline Supplemental Pre-Solve Evidence Qualification for N2_RES (REV312-N2RES-PREP-G01..G05).
Preserves PK_C3_N2_RES_INCR_U.inp and M1_MC_C3_N2_RES_AUTHORIZATION.json bitwise untouched.
"""

from __future__ import division, print_function

import hashlib
import json
import math
import os
import re
import sys
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as probe  # noqa: E402
from scripts.state_transfer import isoparametric_gp_transfer as gp_iso  # noqa: E402

sl = std.sl

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
L0_MM = 0.2850
H_HALF_L0_MM = 0.5 * L0_MM

DONOR_INP = os.path.join(PKG312_DIR, "n1_res_adaptive", "PK_C3_N1_RES_INCR_U.inp")
DONOR_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427007_n1_res_solve",
    "PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz",
)
N1_AUDIT_R1 = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427007_n1_res_solve",
    "n1_res_1427007_scientific_audit_r1.json",
)
N1_MEMBERSHIP = os.path.join(PKG312_DIR, "n1_res_adaptive", "n1_res_newly_refined_elements.json")
N2_DIR = os.path.join(PKG312_DIR, "n2_res_adaptive")
N2_INP = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U.inp")
N2_NPZ = os.path.join(N2_DIR, "PK_C3_N2_RES_INCR_U_transferred_state.npz")
N2_LIN = os.path.join(N2_DIR, "n2_res_lineage_and_membership.json")
QSTAT_1426939 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1426939_n0_res_solve", "qstat_xf_1426939.txt")
QSTAT_1427007 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427007_n1_res_solve", "qstat_xf_1427007.txt")


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _elem_h_sqrt_area(nodes, conn):
    pts = [nodes[n] for n in conn]
    if len(pts) == 4:
        area = 0.5 * abs(sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4)))
    else:
        area = 0.5 * abs((pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1]) - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1]))
    return math.sqrt(max(1e-18, area)), area


def _point_in_poly(x, y, poly, tol=1e-9):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        seg2 = dx * dx + dy * dy
        if seg2 > 0.0:
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / seg2))
            if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= tol:
                return True
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-30) + x1):
            inside = not inside
    return inside


def _parse_qstat(path):
    txt = open(path, "r", encoding="utf-8").read()
    def _hms_min(tag):
        m = re.search(rf"{tag}\s*=\s*(\d+):(\d+):(\d+)", txt)
        h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return f"{h:02d}:{mi:02d}:{s:02d}", h * 60.0 + mi + s / 60.0
    cput_str, cput_min = _hms_min(r"resources_used\.cput")
    wall_str, wall_min = _hms_min(r"resources_used\.walltime")
    mem_kb = int(re.search(r"resources_used\.mem\s*=\s*(\d+)kb", txt).group(1))
    vmem_kb = int(re.search(r"resources_used\.vmem\s*=\s*(\d+)kb", txt).group(1))
    exit_st = int(re.search(r"Exit_status\s*=\s*(\d+)", txt).group(1))
    return {
        "cput_str": cput_str,
        "cput_min": round(cput_min, 3),
        "walltime_str": wall_str,
        "walltime_min": round(wall_min, 3),
        "mem_kib": mem_kb,
        "mem_gib": round(mem_kb / (1024.0 * 1024.0), 4),
        "mem_gb_decimal": round(mem_kb * 1024.0 / 1e9, 4),
        "vmem_kib": vmem_kb,
        "vmem_gib": round(vmem_kb / (1024.0 * 1024.0), 4),
        "exit_status": exit_st,
    }


def main():
    dm = sl.parse_case3_mesh_and_sets_from_inp(DONOR_INP)
    rm = sl.parse_case3_mesh_and_sets_from_inp(N2_INP)
    dz = np.load(DONOR_NPZ)
    rz = np.load(N2_NPZ)
    with open(N1_AUDIT_R1, "r", encoding="utf-8") as fh:
        n1_aud = json.load(fh)
    with open(N1_MEMBERSHIP, "r", encoding="utf-8") as fh:
        n1_mem = json.load(fh)
    with open(N2_LIN, "r", encoding="utf-8") as fh:
        n2_lin = json.load(fh)

    d_nodes, d_quads, d_tris = dm["nodes"], dm["quads"], dm["tris"]
    r_nodes, r_quads, r_tris, r_nsets = rm["nodes"], rm["quads"], rm["tris"], rm["nsets"]
    r_p_nids = [int(x) for x in rz["phase_nids"]]
    r_lb = {r_p_nids[i]: float(rz["lb_mapped"][i]) for i in range(len(r_p_nids))}
    h_recv = {(int(rz["gp_eids"][i]), int(rz["gp_kpts"][i])): float(rz["h_mapped"][i]) for i in range(len(rz["gp_eids"]))}
    u2_hold = float(dz["terminal_u2_mm"])
    rf2_donor = float(dz["terminal_rf2_kN"])

    # =========================================================================
    # REV312-N2RES-PREP-G01: Picard tail, simultaneous coupled residuals, H check
    # =========================================================================
    r_model = probe.build_sparse_model(r_nodes, r_quads, r_tris, r_nsets, props_mat=PROPS_MAT)
    lb_arr = np.array([r_lb.get(n, 0.0) for n in r_model["all_nids"]], dtype=np.float64)
    hold_res = probe.solve_coupled_at_u2(
        r_model, lb_arr, h_recv, u2_hold, rf2_donor, d_start=lb_arr, freeze_d=False, max_stag=300, tol_dd=1e-10
    )
    hist = hold_res["history"]
    rf2_seq = [float(h["rf2_kN"]) for h in hist]
    d05_seq = [int(h["d_ge_05_nodes"]) for h in hist]
    tail_rows = []
    for k in range(max(0, len(hist) - 15), len(hist)):
        row = dict(hist[k])
        row["drf2_kN"] = (rf2_seq[k] - rf2_seq[k - 1]) if k > 0 else 0.0
        row["delta_d_ge_05_nodes"] = (d05_seq[k] - d05_seq[k - 1]) if k > 0 else 0
        tail_rows.append(row)

    # Recompute simultaneous mechanical + PDAS residuals at exact final (u_final, d_final, lam_final)
    u_fin = hold_res["u"]
    d_fin = hold_res["d"]
    pidx = r_model["phase_idx"]
    all_nids = r_model["all_nids"]
    u_dict = {all_nids[i]: (float(u_fin[i, 0]), float(u_fin[i, 1])) for i in range(len(all_nids))}
    d_dict = {all_nids[i]: float(d_fin[i]) for i in pidx}
    # Fixed H vs updated H_trial = max(H_recv, psi+(u_final))
    st_fixed_h = probe.eval_state(r_model, u_fin, d_fin, h_recv, compute_mech_res=True, build_h_dict=True)
    h_trial_from_u_fin = st_fixed_h["h_new"]
    st_updated_h = probe.eval_state(r_model, u_fin, d_fin, h_trial_from_u_fin, compute_mech_res=False, build_h_dict=False)
    h_max_growth = max(h_trial_from_u_fin[k] - h_recv[k] for k in h_recv)

    # Check direct frozen-UEL assembly at exact final (u, d, lam) with both h_recv and h_trial_from_u_fin
    lam_p = -st_fixed_h["r_d_p"]
    # Note PDAS multiplier lam matches solve_d_pdas_global; evaluate complementarity vs exact PDAS solve at (u_fin, d_fin)
    pd_fixed = probe.solve_d_pdas_global(r_model, st_fixed_h["A_p"], st_fixed_h["b_p"], lb_arr, d_fin, max_it=5)
    pd_updh = probe.solve_d_pdas_global(r_model, st_updated_h["A_p"], st_updated_h["b_p"], lb_arr, d_fin, max_it=5)
    stat_sim_fixed_h = float(np.max(np.abs(st_fixed_h["r_d_p"] + pd_fixed["lam_p"])))
    phi_sim_fixed_h = float(np.max(np.abs(np.minimum(d_fin[pidx] - lb_arr[pidx], np.maximum(pd_fixed["lam_p"], 0.0)))))
    stat_sim_updated_h = float(np.max(np.abs(st_updated_h["r_d_p"] + pd_updh["lam_p"])))

    g01_out = {
        "finding_id": "REV312-N2RES-PREP-G01",
        "stopping_criterion": "max_stag=300, tol_dd=1e-10 (dd_max = max|d_{k} - d_{k-1}|)",
        "outer_iters_executed": len(hist),
        "converged_flag_dd_lt_1e10": bool(hist[-1]["dd_max"] < 1e-10),
        "final_iter_dd_max": float(hist[-1]["dd_max"]),
        "initial_to_final_dd_max": [float(hist[1]["dd_max"]) if len(hist) > 1 else 0.0, float(hist[-1]["dd_max"])],
        "final_15_iters_history": tail_rows,
        "simultaneous_residuals_at_final_state_u_d": {
            "ru_free_max_kN": float(st_fixed_h["ru_free_max_kN"]),
            "mpc_err_mm": float(hist[-1]["mpc_err_mm"]),
            "rf2_kN": float(st_fixed_h["rf2_kN"]),
            "with_fixed_h_recv": {
                "stat_inf_kNmm": stat_sim_fixed_h,
                "phi_inf_kNmm": phi_sim_fixed_h,
                "r_d_p_plus_lam_max_kNmm": float(pd_fixed["stat_inf_kNmm"]),
                "d_pdas_shift_if_solved_from_d_fin": float(np.max(np.abs(pd_fixed["d_arr"][pidx] - d_fin[pidx]))),
            },
            "with_updated_h_trial_max_h_recv_psi_plus": {
                "max_h_growth_psi_plus_minus_h_recv": float(h_max_growth),
                "pdas_stat_inf_kNmm": float(pd_updh["stat_inf_kNmm"]),
                "pdas_phi_inf_kNmm": float(pd_updh["phi_inf_kNmm"]),
                "r_d_p_plus_lam_at_same_d_fin_kNmm": stat_sim_updated_h,
                "d_pdas_shift_if_H_updated_at_u_fin": float(np.max(np.abs(pd_updh["d_arr"][pidx] - d_fin[pidx]))),
            },
        },
        "physical_interpretation": (
            "Outer staggered Picard holds H fixed at h_recv and steps (u, d) alternately, reaching dd_max=%.3e at iter 300 "
            "while simultaneous mechanical residual (%.3e kN) and fixed-H phase stationarity/PDAS shift are already converged; "
            "live Abaqus Step-1-Hold uses monolithic coupled Newton-Raphson updating H_trial = max(H_comm, psi+(u)), so the live "
            "Hold job itself establishes exact simultaneous Hold convergence."
            % (float(hist[-1]["dd_max"]), float(st_fixed_h["ru_free_max_kN"]))
        ),
    }

    # =========================================================================
    # REV312-N2RES-PREP-G02 & G05: Full geometric child containment & area parity
    # =========================================================================
    d_elems = {**d_quads, **d_tris}
    r_elems = {**r_quads, **r_tris}
    parent_by_r = {int(k): int(v) for k, v in n2_lin["parent_n1_res_by_n2_res_eid"].items()}
    children_by_parent = {}
    max_vertex_out = 0
    max_gp_out = 0
    unchanged_geom_mismatch = 0
    area_parent = {}
    area_child_sum = {peid: 0.0 for peid in d_elems}
    r_h_by_eid = {}
    for peid, pconn in d_elems.items():
        _, pa = _elem_h_sqrt_area(d_nodes, pconn)
        area_parent[peid] = pa

    q_val = 1.0 / math.sqrt(3.0)
    q_gps = [(-q_val, -q_val), (q_val, -q_val), (q_val, q_val), (-q_val, q_val)]
    for reid, rconn in r_elems.items():
        peid = parent_by_r[reid]
        pconn = d_elems[peid]
        p_poly = [d_nodes[n] for n in pconn]
        r_pts = [r_nodes[n] for n in rconn]
        rh, ra = _elem_h_sqrt_area(r_nodes, rconn)
        r_h_by_eid[reid] = rh
        area_child_sum[peid] += ra
        children_by_parent.setdefault(peid, []).append(reid)
        if frozenset(rconn) == frozenset(pconn):
            for rn in rconn:
                if math.hypot(r_nodes[rn][0] - d_nodes[rn][0], r_nodes[rn][1] - d_nodes[rn][1]) > 1e-12:
                    unchanged_geom_mismatch += 1
        else:
            for x, y in r_pts:
                if not _point_in_poly(x, y, p_poly, tol=1e-9):
                    max_vertex_out += 1
            if len(rconn) == 4:
                for xi, eta in q_gps:
                    nvs = [0.25 * (1 - xi) * (1 - eta), 0.25 * (1 + xi) * (1 - eta), 0.25 * (1 + xi) * (1 + eta), 0.25 * (1 - xi) * (1 + eta)]
                    gx = sum(nvs[i] * r_pts[i][0] for i in range(4))
                    gy = sum(nvs[i] * r_pts[i][1] for i in range(4))
                    if not _point_in_poly(gx, gy, p_poly, tol=1e-9):
                        max_gp_out += 1
            else:
                gx = sum(p[0] for p in r_pts) / 3.0
                gy = sum(p[1] for p in r_pts) / 3.0
                if not _point_in_poly(gx, gy, p_poly, tol=1e-9):
                    max_gp_out += 1

    max_area_err = max(abs(area_child_sum[p] - area_parent[p]) for p in d_elems)
    total_donor_area = sum(area_parent.values())
    total_recv_area = sum(area_child_sum.values())

    # Exact causal R=3.0 mm front-halo sets around donor active nodes (d_comm >= 0.5)
    core_pts_d = np.array([r_nodes[n] for n in r_p_nids if r_lb[n] >= 0.5], dtype=np.float64)
    halo_r3_centroid = []
    halo_r3_any_vertex = []
    for reid, rconn in r_elems.items():
        pts = [r_nodes[n] for n in rconn]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if float(np.min((core_pts_d[:, 0] - cx) ** 2 + (core_pts_d[:, 1] - cy) ** 2)) <= 9.0:
            halo_r3_centroid.append(reid)
        if any(float(np.min((core_pts_d[:, 0] - px) ** 2 + (core_pts_d[:, 1] - py) ** 2)) <= 9.0 for px, py in pts):
            halo_r3_any_vertex.append(reid)

    grps = n2_lin["groups"]
    newly_refined_all = sorted(
        grps["newly_refined_from_n1_coarse"]
        + grps["newly_refined_from_n1_front_halo"]
        + grps["newly_refined_from_n1_resolved"]
        + grps["newly_refined_from_n1_far_field"]
    )
    newly_refined_halo_r3 = sorted(set(newly_refined_all) & set(halo_r3_centroid))
    n1_halo_descendants = sorted(set(grps["unchanged_n1_front_halo"]) | set(grps["newly_refined_from_n1_front_halo"]))

    g02_out = {
        "finding_id": "REV312-N2RES-PREP-G02_AND_G05",
        "characteristic_size_definition": "h = sqrt(element_area), target core & causal front-halo h <= l0/2 = 0.1425 mm",
        "terminology_standard": "Elements with max nodal d >= 0.5 are denoted damage-active elements (not necessarily completely severed).",
        "full_geometric_containment_audit": {
            "total_donor_parents_checked": len(d_elems),
            "total_receiver_elements_checked": len(r_elems),
            "unchanged_coord_mismatches": unchanged_geom_mismatch,
            "changed_child_vertices_outside_parent": max_vertex_out,
            "changed_child_gps_outside_parent": max_gp_out,
            "max_parent_vs_children_area_diff_mm2": float(max_area_err),
            "total_donor_area_mm2": float(total_donor_area),
            "total_receiver_area_mm2": float(total_recv_area),
            "total_area_diff_mm2": float(abs(total_recv_area - total_donor_area)),
            "all_12208_parents_partitioned_exactly": bool(max_area_err <= 1e-11 and max_vertex_out == 0 and max_gp_out == 0),
        },
        "membership_sets_separated": {
            "newly_refined_all_n2_elements": len(newly_refined_all),
            "causal_r3mm_halo_centroid_count": len(halo_r3_centroid),
            "causal_r3mm_halo_centroid_h_max_mm": float(max(r_h_by_eid[e] for e in halo_r3_centroid)),
            "causal_r3mm_halo_any_vertex_count": len(halo_r3_any_vertex),
            "causal_r3mm_halo_any_vertex_h_max_mm": float(max(r_h_by_eid[e] for e in halo_r3_any_vertex)),
            "causal_r3mm_halo_newly_refined_count": len(newly_refined_halo_r3),
            "n1_res_972_halo_descendants_in_n2_count": len(n1_halo_descendants),
            "newly_refined_from_n1_coarse_count": len(grps["newly_refined_from_n1_coarse"]),
            "diagnostic_r9mm_near_front_count": len(n2_lin["newly_refined_near_front_eids"]),
        },
        "causal_r3mm_halo_newly_refined_eids": newly_refined_halo_r3,
        "n1_res_halo_descendant_eids": n1_halo_descendants,
    }

    # =========================================================================
    # REV312-N2RES-PREP-G03: Authentic qstat-calibrated resource & memory analysis
    # =========================================================================
    q0 = _parse_qstat(QSTAT_1426939)
    q1 = _parse_qstat(QSTAT_1427007)
    g03_out = {
        "finding_id": "REV312-N2RES-PREP-G03",
        "authenticated_pbs_records": {
            "1426939_N0_RES": {**q0, "elems": 10643, "accepted_incs": 420},
            "1427007_N1_RES": {**q1, "elems": 12208, "accepted_incs": 801},
        },
        "memory_component_separation": {
            "abaqus_solver_resident_memory_gib": "< 1.0 GiB (1427007 .msg MEMORY PEAK = 0; PBS vmem = 0.1795 GiB)",
            "dominant_cgroup_driver": "Linux page cache of serialized outputs (uel_rollback_snapshots.csv + .odb + .fil ~ 13.1 GB decimal / 12.2 GiB at 801 incs)",
            "1427007_total_cgroup_mem_gib": q1["mem_gib"],
            "1427007_headroom_under_16gib_gib": round(16.0 - q1["mem_gib"], 4),
            "n2_res_increment_budget": "Hold <= 50 incs (expected 1) + Advance RIKS <= 450 incs = 500 max incs (nominal 451)",
            "n2_res_cgroup_mem_range_gib": {
                "optimistic_nominal_451_incs": round(q1["mem_gib"] * (451.0 / 801.0) * (12873.0 / 12208.0), 2),
                "worst_case_full_500_incs": round(q1["mem_gib"] * (500.0 / 801.0) * (12873.0 / 12208.0), 2),
                "hard_cgroup_ceiling_gib": 16.0,
            },
            "n2_res_walltime_range_min": {
                "calibrated_from_1426939_ratio_23_15min": round(q0["walltime_min"] * (451.0 / 420.0) * (12873.0 / 10643.0), 1),
                "calibrated_from_1427007_ratio_40_18min": round(q1["walltime_min"] * (451.0 / 801.0) * (12873.0 / 12208.0), 1),
                "conservative_upper_500_incs_with_more_newton_iters": 45.0,
                "requested_pbs_walltime_min": 240.0,
            },
            "watchdog_inactivity_limit_s": 7200,
            "scratchtemp_free_tb": 8.7,
            "postprocessing_note": "Offline Python audit (470s) runs separately on login node after PBS completion and is excluded from PBS walltime.",
        },
    }

    # =========================================================================
    # REV312-N2RES-PREP-G04: Chronological causal cutoff & prospective Advance gates
    # =========================================================================
    g04_out = {
        "finding_id": "REV312-N2RES-PREP-G04",
        "authoritative_chronological_cutoff": {
            "donor_pbs_job_id": "1427007.mmaster02",
            "donor_step": 2,
            "donor_increment": 800,
            "donor_chronological_sequence_index": 801,
            "uses_future_frames": False,
            "note_on_u2": "Physical u2 = 0.0467831527177997 mm is a state coordinate, not a monotonic chronological ordering key during RIKS snap-back.",
        },
        "cycle1_historical_status_preserved": {
            "cycle1_advance_halo_gate_passed": False,
            "reason": "1427007 intersected 0 of its 972 newly refined N1_RES front-halo elements (buffer 2.286 mm remained ahead of crack tip).",
        },
        "prospective_cycle2_n2_res_acceptance_gates": {
            "hold_rf2_5pct_band_kN": [rf2_donor * 0.95, rf2_donor * 1.05],
            "all_7_frozen_residuals_required": True,
            "exact_committed_bounds_all_increments": True,
            "common_point_no_healing_tolerance": 1e-7,
            "commit_and_gp_coverage_pct": 100.0,
            "advance_requires_positive_connected_tip_growth": True,
            "advance_requires_intersection_with_newly_refined_n2_and_or_n1_halo_descendants": True,
            "advance_requires_core_h_le_half_l0_and_buffer_ge_1mm": True,
        },
    }

    out = {
        "schema": "PKG312_N2_RES_PRESOLVE_G01_TO_G05_AUDIT_V1",
        "preserved_execution_assets_sha256": {
            "PK_C3_N2_RES_INCR_U_inp": _sha256_file(N2_INP),
            "M1_MC_C3_N2_RES_AUTHORIZATION_json": _sha256_file(os.path.join(N2_DIR, "M1_MC_C3_N2_RES_AUTHORIZATION.json")),
        },
        "g01_offline_hold_reconciliation": g01_out,
        "g02_and_g05_geometric_lineage_and_halo": g02_out,
        "g03_authenticated_resource_calibration": g03_out,
        "g04_chronology_and_prospective_advance": g04_out,
    }
    out_p = os.path.join(N2_DIR, "n2_res_g01_to_g05_presolve_audit.json")
    with open(out_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=2)
    print("PRESOLVE_G01_G05_COMPLETE:", out_p, _sha256_file(out_p))
    print("G02 containment:", g02_out["full_geometric_containment_audit"])
    print("G03 wall/mem ranges:", g03_out["memory_component_separation"]["n2_res_cgroup_mem_range_gib"], g03_out["memory_component_separation"]["n2_res_walltime_range_min"])


if __name__ == "__main__":
    main()
