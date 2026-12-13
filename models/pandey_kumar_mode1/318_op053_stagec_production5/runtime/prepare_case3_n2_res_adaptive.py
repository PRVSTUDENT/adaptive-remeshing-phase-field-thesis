# -*- coding: utf-8 -*-
"""
Prepare Live Non-Matching Causal Adaptive Remeshing Cycle 2: N1_RES -> N2_RES (INCR_U).

Inputs (authentic live 1427007.mmaster02 Cycle 1 donor state, Step 2 Increment 800, ZERO future fields):
  - models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n1_res_adaptive/PK_C3_N1_RES_INCR_U.inp
  - results/validation/evidence_stage_n2_1427007_n1_res_solve/PK_C3_N1_RES_INCR_U_causal_checkpoint_state_r1.npz
    (reconciled byte-exact with C7088C94... terminal inc800 NPZ)
  - models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n1_res_adaptive/n1_res_newly_refined_elements.json

Outputs (under models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/):
  - PK_C3_N2_RES_INCR_U.inp (Hold du2=0 + Advance RIKS du2=+0.025 mm, riks_max_arc=0.05, INC=450)
  - PK_C3_N2_RES_INCR_U_transferred_state.npz
  - f42_mixed_uel_v3_r2_incr_u.for
  - submit_M1_MC_C3_N2_RES_DC.pbs
  - submit_M1_MC_C3_N2_RES_SOLVE.pbs
  - M1_MC_C3_N2_RES_AUTHORIZATION.json (cumulative_pbs_submissions=124 before DC, max=2, automatic_retry=false)
  - n2_res_preparation_audit.json
  - n2_res_lineage_and_membership.json
  - f1852_marking_ids.json

Zero PBS submissions executed. Closes REV312-N1RES-LIVE-G04 & REV312-N1RES-LIVE-G05.
"""

from __future__ import division, print_function

import hashlib
import json
import math
import os
import sys
import time
import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
import hpc_controller as ctrl  # noqa: E402
from scripts.validation.prepare_case3_r5_incr_u_candidates import (  # noqa: E402
    _save_state_npz,
    _validate_incr_u_inp_strict,
)
from scripts.validation import probe_case3_stage_n2_physics as probe  # noqa: E402
from scripts.state_transfer import isoparametric_gp_transfer as gp_iso  # noqa: E402

sl = std.sl
n3 = std.n3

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
DONOR_REF_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427007_n1_res_solve",
    "PK_C3_N1_RES_INCR_U_terminal_state_inc800.npz",
)
N1_MEMBERSHIP_JSON = os.path.join(PKG312_DIR, "n1_res_adaptive", "n1_res_newly_refined_elements.json")
UEL_INCR_SRC = os.path.join(PKG312_SRC, "f42_mixed_uel_v3_r2_incr_u.for")
OUT_DIR = os.path.join(PKG312_DIR, "n2_res_adaptive")


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _elem_h_sqrt_area(nodes, conn):
    pts = [nodes[n] for n in conn]
    if len(pts) == 4:
        area = 0.5 * abs(
            sum(pts[i][0] * pts[(i + 1) % 4][1] - pts[(i + 1) % 4][0] * pts[i][1] for i in range(4))
        )
    else:
        area = 0.5 * abs(
            (pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1])
            - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1])
        )
    return math.sqrt(max(1e-18, area))


def _point_in_poly(x, y, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        # Allow tiny boundary tolerance
        dx, dy = x2 - x1, y2 - y1
        seg2 = dx * dx + dy * dy
        if seg2 > 0.0:
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / seg2))
            if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= 1e-10:
                return True
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-30) + x1):
            inside = not inside
    return inside


def _map_receiver_lineage_to_donor(d_nodes, d_quads, d_tris, r_nodes, r_quads, r_tris, n1_mem):
    """Map every N2_RES element strictly to its N1_RES parent and N0_RES -> N1_RES lineage category."""
    n1_front_halo = set(int(e) for e in n1_mem["newly_refined_front_halo_eids"])
    n1_unch_res = set(int(e) for e in n1_mem["unchanged_donor_resolved_eids"])
    n1_far_field = set(int(e) for e in n1_mem["newly_refined_far_field_eids"])

    d_elems = {}
    d_elems.update(d_quads)
    d_elems.update(d_tris)
    n1_unch_coarse = set(int(e) for e in d_elems.keys()) - (n1_front_halo | n1_unch_res | n1_far_field)

    d_vsets = {}
    d_bboxes = []
    bin_sz = 0.5
    bins = {}
    for eid, conn in d_elems.items():
        d_vsets[frozenset(conn)] = int(eid)
        pts = [d_nodes[n] for n in conn]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs) - 1e-7, max(xs) + 1e-7, min(ys) - 1e-7, max(ys) + 1e-7
        d_bboxes.append((int(eid), pts, x0, x1, y0, y1))
        ix0, ix1 = int(math.floor(x0 / bin_sz)), int(math.floor(x1 / bin_sz))
        iy0, iy1 = int(math.floor(y0 / bin_sz)), int(math.floor(y1 / bin_sz))
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bins.setdefault((ix, iy), []).append((int(eid), pts, x0, x1, y0, y1))

    def _parent_of(eid_r, conn_r):
        vs = frozenset(conn_r)
        if vs in d_vsets:
            return d_vsets[vs], True
        pts = [r_nodes[n] for n in conn_r]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        bkey = (int(math.floor(cx / bin_sz)), int(math.floor(cy / bin_sz)))
        for deid, dpts, x0, x1, y0, y1 in bins.get(bkey, []):
            if x0 <= cx <= x1 and y0 <= cy <= y1 and _point_in_poly(cx, cy, dpts):
                return deid, False
        raise RuntimeError("Failed exact parent-element containment for N2_RES elem %d at (%.6f, %.6f)" % (eid_r, cx, cy))

    def _n1_origin(d_eid):
        if d_eid in n1_front_halo:
            return "n1_front_halo"
        if d_eid in n1_unch_res:
            return "n1_unchanged_resolved"
        if d_eid in n1_unch_coarse:
            return "n1_unchanged_coarse"
        if d_eid in n1_far_field:
            return "n1_far_field_refined"
        raise KeyError("N1_RES elem %d missing from n1_newly_refined_elements.json" % d_eid)

    r_elems = {}
    r_elems.update(r_quads)
    r_elems.update(r_tris)

    groups = {
        "unchanged_n1_front_halo": [],
        "unchanged_n1_resolved": [],
        "unchanged_n1_coarse": [],
        "unchanged_n1_far_field": [],
        "newly_refined_from_n1_coarse": [],
        "newly_refined_from_n1_front_halo": [],
        "newly_refined_from_n1_resolved": [],
        "newly_refined_from_n1_far_field": [],
    }
    newly_refined_near_front = []
    parent_by_r_eid = {}
    for reid in sorted(r_elems.keys()):
        conn = r_elems[reid]
        peid, unchanged = _parent_of(reid, conn)
        parent_by_r_eid[int(reid)] = int(peid)
        orig = _n1_origin(peid)
        pts = [r_nodes[n] for n in conn]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if unchanged:
            key = {
                "n1_front_halo": "unchanged_n1_front_halo",
                "n1_unchanged_resolved": "unchanged_n1_resolved",
                "n1_unchanged_coarse": "unchanged_n1_coarse",
                "n1_far_field_refined": "unchanged_n1_far_field",
            }[orig]
        else:
            key = {
                "n1_unchanged_coarse": "newly_refined_from_n1_coarse",
                "n1_front_halo": "newly_refined_from_n1_front_halo",
                "n1_unchanged_resolved": "newly_refined_from_n1_resolved",
                "n1_far_field_refined": "newly_refined_from_n1_far_field",
            }[orig]
            if math.hypot(cx - 10.0, cy - 70.0) <= 9.0:
                newly_refined_near_front.append(int(reid))
        groups[key].append(int(reid))

    return groups, newly_refined_near_front, parent_by_r_eid


def _compute_common_point_audit(
    d_nodes, d_quads, d_tris, d_d, d_lb, d_u,
    r_nodes, r_quads, r_tris, r_d_ung, r_lb, r_u, r_d_equil
):
    """Evaluate donor committed physical d and lb vs receiver restart lb, offline equilibrated d, and u."""
    r_p_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    d_p_nids = sorted(set(n for c in list(d_quads.values()) + list(d_tris.values()) for n in c))

    pts = []
    pt_tags = []
    for n in r_p_nids:
        pts.append(r_nodes[n])
        pt_tags.append(("recv_node", n))
    for dct, kind in ((r_quads, "recv_q4_ctr"), (r_tris, "recv_t3_ctr")):
        for eid, conn in dct.items():
            xs = [r_nodes[n][0] for n in conn]
            ys = [r_nodes[n][1] for n in conn]
            pts.append((sum(xs) / len(xs), sum(ys) / len(ys)))
            pt_tags.append((kind, eid))
    for n in d_p_nids:
        pts.append(d_nodes[n])
        pt_tags.append(("donor_node", n))
    pts_arr = np.array(pts, dtype=np.float64)

    d_d_eval, ok_dd = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_d, pts_arr)
    d_lb_eval, ok_dlb = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_lb, pts_arr)
    r_lb_eval, ok_rlb = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_lb, pts_arr)
    r_eq_eval, ok_req = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_d_equil, pts_arr)
    r_ung_eval, ok_rung = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_d_ung, pts_arr)

    d_u1 = {n: d_u[n][0] for n in d_p_nids}
    d_u2 = {n: d_u[n][1] for n in d_p_nids}
    r_u1 = {n: r_u[n][0] for n in r_p_nids}
    r_u2 = {n: r_u[n][1] for n in r_p_nids}
    du1_e, oku1 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u1, pts_arr)
    ru1_e, oku2 = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_u1, pts_arr)
    du2_e, oku3 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u2, pts_arr)
    ru2_e, oku4 = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_u2, pts_arr)

    valid = ok_dd & ok_dlb & ok_rlb & ok_req & ok_rung & oku1 & oku2 & oku3 & oku4
    if not np.all(valid):
        raise RuntimeError("Incomplete common-point evaluation coverage: %d/%d" % (int(np.sum(valid)), len(pts_arr)))

    def _summ(diff_arr, label):
        idx = int(np.argmin(diff_arr))
        return {
            "comparison": label,
            "sample_count": int(len(diff_arr)),
            "min_diff": float(diff_arr[idx]),
            "max_diff": float(np.max(diff_arr)),
            "violations_below_neg_1e7": int(np.sum(diff_arr < -1.0e-7)),
            "passes_1e7_no_healing_gate": bool(float(diff_arr[idx]) >= -1.0e-7),
            "min_location_xy_mm": [float(pts_arr[idx, 0]), float(pts_arr[idx, 1])],
            "min_sample_tag": [pt_tags[idx][0], int(pt_tags[idx][1])],
        }

    lb_vs_d = r_lb_eval - d_d_eval
    eq_vs_d = r_eq_eval - d_d_eval
    lb_vs_lb = r_lb_eval - d_lb_eval
    ung_vs_d = r_ung_eval - d_d_eval

    return {
        "sample_count": int(len(pts_arr)),
        "coverage_pct": 100.0,
        "restart_lb_minus_donor_accepted_d": _summ(lb_vs_d, "receiver_restart_lb - donor_accepted_physical_d"),
        "offline_equilibrated_d_minus_donor_accepted_d": _summ(eq_vs_d, "offline_equilibrated_receiver_d - donor_accepted_physical_d"),
        "restart_lb_minus_donor_committed_lb": _summ(lb_vs_lb, "receiver_restart_lb - donor_committed_lb"),
        "unguarded_intermediate_d_minus_donor_accepted_d_diagnostic": _summ(ung_vs_d, "unguarded_intermediate_d (not serialized) - donor_accepted_physical_d"),
        "max_abs_u1_diff_mm": float(np.max(np.abs(ru1_e - du1_e))),
        "max_abs_u2_diff_mm": float(np.max(np.abs(ru2_e - du2_e))),
        "healing_gate_1e7_passed": bool(float(np.min(lb_vs_d)) >= -1.0e-7 and float(np.min(eq_vs_d)) >= -1.0e-7),
    }


def _compute_energy_direct(nodes, quads, tris, u_by_nid, d_by_nid, lb_by_nid, lam_by_nid, h_gp, props_mat):
    p_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    ub1 = {n: 1.0 for n in p_nids}
    asm = sl.assemble_combined_system_residuals_fast(
        nodes, quads, tris, props_mat, u_by_nid, d_by_nid, h_gp, lb_by_nid, ub1, lam_by_nid, pen_c=1.0
    )
    ee = float(asm["e_elas_total"])
    ef = float(asm["e_frac_total"])
    return {"e_elastic_kNmm": ee, "e_fracture_kNmm": ef, "e_total_kNmm": ee + ef}


def build_n2_res_adaptive():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    if not os.path.isfile(DONOR_NPZ):
        raise FileNotFoundError("Missing reconciled N1_RES causal donor checkpoint: %s" % DONOR_NPZ)

    donor = std.load_verified_donor_state(DONOR_INP, DONOR_NPZ)
    dm = donor["mesh"]
    d_nodes, d_quads, d_tris = dm["nodes"], dm["quads"], dm["tris"]
    d_p_nids = sorted(set(n for c in list(d_quads.values()) + list(d_tris.values()) for n in c))
    u2_hold = float(donor["terminal_u2_mm"])
    rf2_donor = float(donor["terminal_rf2_kN"])

    # Verify byte-level or array-level parity with preserved inc800 NPZ if present
    ref_parity = None
    if os.path.isfile(DONOR_REF_NPZ):
        rz_ref = np.load(DONOR_REF_NPZ)
        d_key = "d_term" if "d_term" in rz_ref.files else "d"
        h_key = "h_term" if "h_term" in rz_ref.files else "h_gp"
        d_ref = {int(rz_ref["phase_nids"][i]): float(rz_ref[d_key][i]) for i in range(len(rz_ref["phase_nids"]))}
        h_ref = {(int(rz_ref["gp_eids"][i]), int(rz_ref["gp_kpts"][i])): float(rz_ref[h_key][i]) for i in range(len(rz_ref["gp_eids"]))}
        ref_parity = {
            "terminal_inc800_npz_sha256": _sha256_file(DONOR_REF_NPZ),
            "causal_r1_npz_sha256": donor["npz_sha256"],
            "max_abs_d_diff": float(max(abs(donor["d_by_nid"][n] - d_ref[n]) for n in d_p_nids)),
            "max_abs_h_diff": float(max(abs(donor["h_gp"][k] - h_ref[k]) for k in donor["h_gp"])),
        }
        assert ref_parity["max_abs_d_diff"] == 0.0 and ref_parity["max_abs_h_diff"] == 0.0

    print(
        f"[N2_RES] Loaded verified N1_RES donor ({donor['terminal_step']},{donor['terminal_increment']}): "
        f"{len(d_quads)+len(d_tris)} elems, u2={u2_hold:.8f} mm, RF2={rf2_donor:.8f} kN",
        flush=True,
    )

    # 1. Causal F1852_MEASURED_DRIVER conformal refinement with R=3.0 mm causal front halo
    rem = std.generate_f1852_conformal_receiver_mesh(
        d_nodes, d_quads, d_tris,
        donor["d_by_nid"],
        donor_u_by_nid=donor["u_by_nid"],
        donor_lb_by_nid=donor["lb_by_nid"],
        nsets=dm["nsets"],
        equations=dm["equations"],
        l0_mm=L0_MM,
        h_bg_mm=2.0,
        max_levels=4,
        causal_halo_radius_mm=3.0,
        halo_h_target_mm=H_HALF_L0_MM,
    )
    r_nodes, r_quads, r_tris, r_nsets, r_eqs = (
        rem["nodes"], rem["quads"], rem["tris"], rem["nsets"], rem["equations"]
    )
    r_p_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    n_donor_elems = len(d_quads) + len(d_tris)
    n_recv_elems = len(r_quads) + len(r_tris)
    print(
        f"[N2_RES] Conformal F1852 receiver mesh: {n_donor_elems} -> {n_recv_elems} elems "
        f"(+{n_recv_elems - n_donor_elems}, core_h_max={rem['core_h_max_mm']:.4f} mm, passes={rem['pass_records']})",
        flush=True,
    )

    # Check post-refinement front-halo resolution h <= l0/2 strictly
    core_pts_r = np.array([r_nodes[n] for n in r_p_nids if rem["lb_by_nid"][n] >= 0.5], dtype=np.float64)
    halo_hs = []
    for dct in (r_quads, r_tris):
        for eid, conn in dct.items():
            pts = [r_nodes[n] for n in conn]
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            if float(np.min((core_pts_r[:, 0] - cx) ** 2 + (core_pts_r[:, 1] - cy) ** 2)) <= 9.0:
                halo_hs.append(_elem_h_sqrt_area(r_nodes, conn))
    halo_h_max_mm = float(max(halo_hs)) if halo_hs else 0.0

    # 2. Explicit spatial parent-child lineage back to N1_RES & N0_RES
    with open(N1_MEMBERSHIP_JSON, "r", encoding="utf-8") as mf:
        n1_mem = json.load(mf)
    lin_groups, newly_refined_near_front, parent_by_r_eid = _map_receiver_lineage_to_donor(
        d_nodes, d_quads, d_tris, r_nodes, r_quads, r_tris, n1_mem
    )

    # 3. Frozen shared GP history transfer (6B421EB1...)
    h_recv, gp_stats = std.pkg297_r2.transfer_gp_history(
        {"nodes": d_nodes, "quads": d_quads, "tris": d_tris},
        donor["h_gp"],
        {"nodes": r_nodes, "quads": r_quads, "tris": r_tris},
        limiter_mode="convex_clamp",
        slit_y=70.0,
        slit_a0=10.0,
        bin_size=0.4,
        return_audit=True,
    )
    if gp_stats.get("fallback_total_count", 0) != 0 or gp_stats.get("gp_coverage_pct", 0.0) != 100.0:
        raise RuntimeError("Unexpected GP transfer fallback/coverage: %s" % gp_stats)
    exceptional_cnt = len(gp_stats.get("exceptional_mappings", []))
    if exceptional_cnt != 0:
        raise RuntimeError("Unexpected exceptional GP mappings: %d" % exceptional_cnt)

    # 4. Exact RP displacement on receiver u_by_nid
    r_u = {int(n): (float(rem["u_by_nid"][n][0]), float(rem["u_by_nid"][n][1])) for n in r_nodes}
    r_u[int(r_nsets["N_RP"][0])] = (0.0, u2_hold)

    # 5. Offline sparse coupled PDAS fixed-load Hold verification BEFORE common-point audit
    print("[N2_RES] Running offline sparse coupled PDAS Hold equilibrium proof...", flush=True)
    r_model = probe.build_sparse_model(r_nodes, r_quads, r_tris, r_nsets, props_mat=PROPS_MAT)
    lb_arr = np.array([rem["lb_by_nid"].get(n, 0.0) for n in r_model["all_nids"]], dtype=np.float64)
    hold_res = probe.solve_coupled_at_u2(
        r_model,
        lb_arr,
        h_recv,
        u2_hold,
        rf2_donor,
        d_start=lb_arr,
        freeze_d=False,
        max_stag=300,
        tol_dd=1e-10,
    )
    hf = hold_res["final"]
    all_r_nids = r_model["all_nids"]
    r_d_equil = {all_r_nids[i]: float(hold_res["d"][i]) for i in range(len(all_r_nids)) if all_r_nids[i] in rem["lb_by_nid"]}
    rf2_hold = float(hf["rf2_kN"])
    rf2_diff_kN = rf2_hold - rf2_donor
    rf2_rel_pct = float(hf["rel_diff_pct"])
    hold_iters = len(hold_res["history"])
    hold_converged = bool(hold_iters < 300 and float(hf["ru_free_max_kN"]) <= 1e-7 and float(hf["stat_inf_kNmm"]) <= 1e-6 and float(hf["phi_inf_kNmm"]) <= 1e-6)
    hold_within_5pct = (abs(rf2_rel_pct) <= 5.0)
    print(
        f"[N2_RES] OFFLINE COUPLED HOLD PROOF: donor RF2={rf2_donor:.6f} kN -> receiver Hold RF2={rf2_hold:.6f} kN "
        f"(diff={rf2_diff_kN:+.6f} kN, {rf2_rel_pct:+.4f}%, iters={hold_iters}, converged={hold_converged}, within_5pct={hold_within_5pct})",
        flush=True,
    )

    # 6. Full common-point audit (restart_lb AND offline_equilibrated_d vs donor committed physical d)
    cp_aud = _compute_common_point_audit(
        d_nodes, d_quads, d_tris, donor["d_by_nid"], donor["lb_by_nid"], donor["u_by_nid"],
        r_nodes, r_quads, r_tris, rem["d_by_nid"], rem["lb_by_nid"], r_u, r_d_equil,
    )
    if not cp_aud["healing_gate_1e7_passed"]:
        raise RuntimeError("Common-point healing gate failed: %s" % cp_aud)
    print("[N2_RES] Common-point audit:", json.dumps(cp_aud), flush=True)

    # 7. Mapping energy audit (CASE3-ENERGY-01 OPEN)
    e_donor = _compute_energy_direct(
        d_nodes, d_quads, d_tris, donor["u_by_nid"], donor["d_by_nid"],
        donor["lb_by_nid"], donor["lam_by_nid"], donor["h_gp"], PROPS_MAT,
    )
    r_lam_zero = {n: 0.0 for n in r_p_nids}
    e_mapped = _compute_energy_direct(
        r_nodes, r_quads, r_tris, r_u, rem["lb_by_nid"],
        rem["lb_by_nid"], r_lam_zero, h_recv, PROPS_MAT,
    )
    e_map_diff = e_mapped["e_total_kNmm"] - e_donor["e_total_kNmm"]
    e_map_rel_pct = 100.0 * e_map_diff / e_donor["e_total_kNmm"] if e_donor["e_total_kNmm"] > 0 else 0.0

    # 8. Write 2-step INCR_U receiver deck with REV312-N1RES-LIVE-G05 RIKS tuning:
    #    Step-1-Hold (du2=0) + Step-2-Advance (du2=+0.025 mm, riks_max_arc=0.05, INC=450)
    inp_name = "PK_C3_N2_RES_INCR_U.inp"
    inp_path = os.path.join(OUT_DIR, inp_name)
    npz_path = os.path.join(OUT_DIR, "PK_C3_N2_RES_INCR_U_transferred_state.npz")
    steps = std.build_incremental_u_step_lines_validated(
        delta_u2_mm=0.025,
        rp_nid=int(r_nsets["N_RP"][0]),
        advance_inc_limit=450,
        riks_init_arc=0.02,
        riks_max_arc=0.05,
    )
    ub1_r = {n: 1.0 for n in r_p_nids}
    std.write_case3_incr_u_deck_hp(
        inp_path,
        r_nodes, r_quads, r_tris, r_nsets, r_eqs,
        PROPS_MAT,
        h_recv,
        steps,
        u_base_by_nid=r_u,
        d_base_by_nid=rem["lb_by_nid"],
        lb_by_nid=rem["lb_by_nid"],
        ub_by_nid=ub1_r,
        lam_base_by_nid={n: 0.0 for n in r_p_nids},
        hold_u2_mm=u2_hold,
        heading="PK_C3_N2_RES_INCR_U: LIVE CAUSAL F1852 CYCLE 2 (N1_RES 1427007 -> N2_RES, INCR_U)",
    )
    _save_state_npz(
        npz_path, r_nodes, r_p_nids, r_u, rem["d_by_nid"], rem["lb_by_nid"],
        {n: 0.0 for n in r_p_nids}, h_recv, donor, d_base_by_nid=rem["lb_by_nid"],
    )
    val_res = _validate_incr_u_inp_strict(inp_path, n_recv_elems, len(r_p_nids))
    mesh_aud = n3.audit_mesh_identity_and_quality_m3(r_nodes, r_quads, r_tris, val_res["inp_sha256"], l0_mm=L0_MM)

    # Save exact discrete F1852 marking IDs & causal parent-child lineage
    ind0 = rem["f1852_initial_indicator"]
    marking_p = os.path.join(OUT_DIR, "f1852_marking_ids.json")
    with open(marking_p, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(
            {
                "donor_inp_sha256": donor["inp_sha256"],
                "donor_npz_sha256": donor["npz_sha256"],
                "driver_selected": ind0.get("selected_driver"),
                "causal_halo_radius_mm": 3.0,
                "seed_core_elements_ge_05": sorted(int(x) for x in ind0["seed_core_elements_ge_05"]),
                "halo_marked_elements": sorted(int(x) for x in ind0.get("halo_marked_elements", [])),
                "pass1_marked_elements": sorted(int(x) for x in ind0["marked_elements"]),
            },
            mf,
            indent=2,
        )

    lineage_p = os.path.join(OUT_DIR, "n2_res_lineage_and_membership.json")
    with open(lineage_p, "w", encoding="utf-8", newline="\n") as lf:
        json.dump(
            {
                "schema": "PKG312_N2_RES_CAUSAL_LINEAGE_V1",
                "donor_inp_sha256": donor["inp_sha256"],
                "donor_npz_sha256": donor["npz_sha256"],
                "receiver_inp_sha256": val_res["inp_sha256"],
                "total_receiver_elements": n_recv_elems,
                "counts": {k: len(v) for k, v in lin_groups.items()},
                "newly_refined_near_front_count": len(newly_refined_near_front),
                "newly_refined_near_front_eids": newly_refined_near_front,
                "groups": lin_groups,
                "parent_n1_res_by_n2_res_eid": {str(k): v for k, v in sorted(parent_by_r_eid.items())},
            },
            lf,
            indent=2,
        )

    # Quantitative resource scaling model (REV312-N1RES-LIVE-G05) calibrated from 1426939 (420 inc) & 1427007 (801 inc)
    resource_model = {
        "abaqus_peak_solver_memory_gb_observed": "< 1.0 GB (1427007.msg MEMORY PEAK = 0)",
        "calibration_1426939": {"increments": 420, "elems": 10643, "pbs_mem_gb": 7.06, "walltime_min": 14.35, "disk_gb": 6.3},
        "calibration_1427007": {"increments": 801, "elems": 12208, "pbs_mem_gb": 14.23, "walltime_min": 56.60, "disk_gb": 13.1},
        "n2_res_budget_design": {
            "elems": n_recv_elems,
            "riks_delta_u2_mm": 0.025,
            "riks_init_arc": 0.02,
            "riks_max_arc": 0.05,
            "advance_inc_limit": 450,
            "max_total_accepted_increments": 451,
            "estimated_total_written_output_gb": round(13.1 * (451.0 / 801.0) * (n_recv_elems / 12208.0), 2),
            "estimated_pbs_cgroup_mem_gb": round(14.23 * (451.0 / 801.0) * (n_recv_elems / 12208.0), 2),
            "requested_pbs_mem_gb": 16,
            "estimated_walltime_min": round(56.60 * (451.0 / 801.0) * (n_recv_elems / 12208.0), 2),
            "requested_walltime_hours": 4,
            "scratchtemp_free_tb": 8.7,
        },
    }

    # 9. Write qualified HPC bundle (ZERO live submissions!)
    rf2_lo = rf2_donor * 0.95
    rf2_hi = rf2_donor * 1.05
    hpc = ctrl.write_n2_hpc_bundle(
        OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive",
        dc_job_id="M1_MC_C3_N2_RES_DC",
        solve_job_id="M1_MC_C3_N2_RES_SOLVE",
        inp_name=inp_name,
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Causal F1852 Cycle 2 non-matching conformal refinement N1_RES (%d elems) -> N2_RES (%d elems) "
            "from verified live 1427007.mmaster02 checkpoint (%d,%d) with INCR_U (244B5A2C...), shared GP transfer "
            "(6B421EB1...), and RIKS max_arc=0.05 (du2=+0.025 mm, INC=450) satisfies <=5.0%% fixed-load Hold RF2 "
            "continuity (offline coupled prediction %+.4f%%) and produces spatial propagation into newly refined N2_RES "
            "halo elements within <=16 GB PBS cgroup RAM and <=4 h walltime."
            % (n_donor_elems, n_recv_elems, donor["terminal_step"], donor["terminal_increment"], rf2_rel_pct)
        ),
        dc_job_stem="PK_C3_N2_RES_INCR_U_DC",
        solve_job_stem="PK_C3_N2_RES_INCR_U",
        manifest_filename="M1_MC_C3_N2_RES_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=124,
        solve_walltime_hours=4,
        acceptance_text=(
            "Live non-matching causal adaptive Cycle 2 (N1_RES 1427007 -> N2_RES, INCR_U 244B5A2C...): "
            "Step-1-Hold *STATIC at du2=0.0 (physical u2=%.15f mm) must satisfy RF2 within [%.6f, %.6f] kN "
            "(<=5.0%% vs donor %.6f kN), all 7 frozen residual gates, exact [0,1] bounds, zero healing <=1e-7, "
            "and 100%% LOP2_COMMIT coverage; Step-2-Advance RIKS (du2=+0.025 mm, max_arc=0.05, INC=450) must extend "
            "the connected crack into newly refined N2_RES elements; CASE3-ENERGY-01 remains OPEN."
            % (u2_hold, rf2_lo, rf2_hi, rf2_donor)
        ),
        dc_purpose="Case 3 N2_RES causal non-matching INCR_U datacheck (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N2_RES causal non-matching INCR_U Hold + RIKS Advance solve (1 CPU, 16 GB, 4 h)",
    )

    gp_clean = {str(k): v for k, v in gp_stats.items() if not isinstance(v, (dict, list))}
    gp_clean["exceptional_mappings_count"] = exceptional_cnt
    audit_out = {
        "schema": "PKG312_N2_RES_ADAPTIVE_PREPARATION_AUDIT_V1",
        "donor_pbs_job_id": "1427007.mmaster02",
        "donor_step_inc": [donor["terminal_step"], donor["terminal_increment"]],
        "donor_inp_sha256": donor["inp_sha256"],
        "donor_npz_sha256": donor["npz_sha256"],
        "donor_ref_inc800_parity": ref_parity,
        "donor_u2_mm": u2_hold,
        "donor_rf2_kN": rf2_donor,
        "hold_acceptance_band_kN": [rf2_lo, rf2_hi],
        "donor_elems": n_donor_elems,
        "receiver_elems": n_recv_elems,
        "added_elems": n_recv_elems - n_donor_elems,
        "elem_growth_pct": round(100.0 * (n_recv_elems - n_donor_elems) / n_donor_elems, 2),
        "receiver_quads": len(r_quads),
        "receiver_tris": len(r_tris),
        "receiver_phase_nodes": len(r_p_nids),
        "receiver_gps": len(h_recv),
        "f1852_seed_count": len(ind0["seed_core_elements_ge_05"]),
        "f1852_pass1_marked_count": len(ind0["marked_elements"]),
        "f1852_pass1_halo_marked_count": len(ind0.get("halo_marked_elements", [])),
        "pass_records": rem["pass_records"],
        "core_h_max_mm": rem["core_h_max_mm"],
        "core_h_over_l0": rem["core_h_max_mm"] / L0_MM,
        "front_halo_h_max_mm": halo_h_max_mm,
        "front_halo_h_over_l0": halo_h_max_mm / L0_MM,
        "quality_summary": rem["quality_summary"],
        "transition_centroid_guards_total": rem["transition_centroid_guards_total"],
        "lineage_counts": {k: len(v) for k, v in lin_groups.items()},
        "lineage_json_sha256": _sha256_file(lineage_p),
        "f1852_marking_ids_sha256": _sha256_file(marking_p),
        "gp_transfer_audit": gp_clean,
        "common_point_audit": cp_aud,
        "mapping_energy_CASE3_ENERGY_01_OPEN": {
            "donor": e_donor,
            "mapped": e_mapped,
            "diff_kNmm": e_map_diff,
            "rel_diff_pct": e_map_rel_pct,
        },
        "offline_coupled_pdas_hold_proof": {
            "converged": hold_converged,
            "iters": hold_iters,
            "receiver_hold_rf2_kN": rf2_hold,
            "diff_kN": rf2_diff_kN,
            "rel_diff_pct": rf2_rel_pct,
            "within_5pct_gate": hold_within_5pct,
            "receiver_hold_d_max": float(hf["d_max"]),
            "receiver_hold_d_min": float(hf["d_min"]),
            "receiver_hold_e_elas_kNmm": float(hf["e_el_kNmm"]),
            "receiver_hold_e_frac_kNmm": float(hf["e_fr_kNmm"]),
            "receiver_hold_e_total_kNmm": float(hf["e_tot_kNmm"]),
            "ru_free_max_kN": float(hf["ru_free_max_kN"]),
            "stat_inf_kNmm": float(hf["stat_inf_kNmm"]),
            "phi_inf_kNmm": float(hf["phi_inf_kNmm"]),
        },
        "resource_scaling_model_G05": resource_model,
        "deck_validation": val_res,
        "mesh_audit_m3": mesh_aud,
        "npz_sha256": std.compute_sha256(npz_path),
        "uel_incr_u_sha256": std.compute_sha256(UEL_INCR_SRC),
        "hpc_manifest_path": hpc["manifest_path"],
        "hpc_manifest_sha256": hpc["manifest_sha256"],
        "preparation_runtime_seconds": round(time.time() - t0, 2),
    }
    aud_p = os.path.join(OUT_DIR, "n2_res_preparation_audit.json")
    with open(aud_p, "w", encoding="utf-8", newline="\n") as af:
        json.dump(audit_out, af, indent=2)
    print(f"[N2_RES] COMPLETE in {audit_out['preparation_runtime_seconds']}s -> {aud_p}", flush=True)
    return audit_out


if __name__ == "__main__":
    build_n2_res_adaptive()
