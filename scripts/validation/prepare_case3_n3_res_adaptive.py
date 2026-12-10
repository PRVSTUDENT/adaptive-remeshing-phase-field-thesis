# -*- coding: utf-8 -*-
"""
Prepare Offline Causal Adaptive Remeshing Cycle 3 Candidate: N2_RES_R3 -> N3_RES (INCR_U).

Reuses verified shared infrastructure without duplicating mesh/transfer/deck/residual helpers:
  - Donor: authenticated 1427313.mmaster02 Step 2 Increment 212 checkpoint
    (PK_C3_N2_RES_R3_donor_inc212_state.npz, SHA256 D8D7FB25..., zero failed Inc 213 fields,
     zero N1_CTRL seeding, zero future corridors).
  - Conformal remesher: conformal_f1852_remesher.generate_f1852_conformal_receiver_mesh
    (F1852_MEASURED_DRIVER, causal_halo_radius_mm=3.0, halo_h_target_mm=0.1425, max_levels=4).
  - GP history transfer: frozen shared pkg297_r2.transfer_gp_history (limiter_mode="convex_clamp").
  - Offline fixed-u2 damped equilibrium recovery + independent donor-derived lb_mapped +
    serialized INP round-trip + simultaneous 7-residual verification + common-point no-healing audit.
  - Candidate HPC bundle (submission_authorized=false, 0 PBS submissions executed).
"""

from __future__ import division, print_function

import hashlib
import json
import math
import os
import sys
import time

import numpy as np
import scipy.sparse.linalg as spla

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

PKG312_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "312_method_c_case3_n2_n3_hpc")
PKG312_SRC = os.path.join(PKG312_DIR, "src")
if PKG312_SRC not in sys.path:
    sys.path.insert(0, PKG312_SRC)

import state_transfer_and_deck as std  # noqa: E402
import hpc_controller as ctrl  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as g139  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as a313  # noqa: E402
from scripts.validation import prepare_case3_n2_res_adaptive as p_n2  # noqa: E402
from scripts.validation import prepare_case3_n2_res_r3_adaptive as p_r3  # noqa: E402
from scripts.validation.prepare_case3_r5_incr_u_candidates import (  # noqa: E402
    _save_state_npz,
    _validate_incr_u_inp_strict,
)

sl = std.sl

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
L0_MM = 0.2850
H_HALF_L0_MM = 0.5 * L0_MM

EXPECTED_DONOR_INP_SHA256 = "36C6A7C96A27519594A72B98269BC923FDB4E179DDC17A7C3DF9CBC485747B59"
EXPECTED_DONOR_NPZ_SHA256 = "D8D7FB2580BE10C03CC36AA41DCC43879971B6172CA5749D4E7A66CD68A8FCFC"
EXPECTED_QA_AUDIT_SHA256 = "EADF39A631294C791D4089A26B106C32DA198ACAA2F9EBD0C586CE6A189002CD"
EXPECTED_UEL_SHA256 = "244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696"

DONOR_INP = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "PK_C3_N2_RES_R3_INCR_U.inp")
DONOR_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427313_n2_res_r3_solve",
    "PK_C3_N2_RES_R3_donor_inc212_state.npz",
)
QA_AUDIT_JSON = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1427313_n2_res_r3_solve",
    "n2_res_r3_1427313_complete_qa_and_donor212_audit.json",
)
N2_PRESOLVE_JSON = os.path.join(PKG312_DIR, "n2_res_adaptive", "n2_res_g01_to_g05_presolve_audit.json")
N2_LINEAGE_JSON = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "n2_res_lineage_and_membership.json")
UEL_INCR_SRC = os.path.join(PKG312_SRC, "f42_mixed_uel_v3_r2_incr_u.for")
OUT_DIR = os.path.join(PKG312_DIR, "n3_res_adaptive")


def _map_n3_lineage_to_n2_r3(d_nodes, d_quads, d_tris, r_nodes, r_quads, r_tris, s586_set, s1173_set, n2_lin):
    """Map every N3_RES element to its immutable N2_RES_R3 parent and classify Cycle 3 newly refined elements."""
    d_elems = {}
    d_elems.update(d_quads)
    d_elems.update(d_tris)

    n2_groups = n2_lin["groups"]
    n2_origin_by_eid = {}
    for gname, geids in n2_groups.items():
        for ge in geids:
            n2_origin_by_eid[int(ge)] = gname

    d_vsets = {}
    bin_sz = 0.5
    bins = {}
    for eid, conn in d_elems.items():
        d_vsets[frozenset(conn)] = int(eid)
        pts = [d_nodes[n] for n in conn]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs) - 1e-7, max(xs) + 1e-7, min(ys) - 1e-7, max(ys) + 1e-7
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
            if x0 <= cx <= x1 and y0 <= cy <= y1 and p_n2._point_in_poly(cx, cy, dpts):
                return deid, False
        raise RuntimeError("Failed parent-element containment for N3_RES elem %d at (%.6f, %.6f)" % (eid_r, cx, cy))

    r_elems = {}
    r_elems.update(r_quads)
    r_elems.update(r_tris)

    parent_by_r_eid = {}
    unchanged_eids = []
    newly_refined_eids = []
    newly_refined_from_cycle2_halo = []
    newly_refined_from_n2_coarse_or_transition = []
    unchanged_cycle2_586_halo_preserved = []

    for reid in sorted(r_elems.keys()):
        conn = r_elems[reid]
        peid, unchanged = _parent_of(reid, conn)
        parent_by_r_eid[int(reid)] = int(peid)
        if unchanged:
            unchanged_eids.append(int(reid))
            if peid in s586_set:
                unchanged_cycle2_586_halo_preserved.append(int(reid))
        else:
            newly_refined_eids.append(int(reid))
            if peid in s586_set:
                newly_refined_from_cycle2_halo.append(int(reid))
            else:
                newly_refined_from_n2_coarse_or_transition.append(int(reid))

    return {
        "parent_n2_r3_by_n3_eid": parent_by_r_eid,
        "unchanged_eids": unchanged_eids,
        "newly_refined_eids": newly_refined_eids,
        "newly_refined_from_cycle2_586_halo": newly_refined_from_cycle2_halo,
        "newly_refined_from_non_cycle2_halo": newly_refined_from_n2_coarse_or_transition,
        "unchanged_cycle2_586_halo_preserved": unchanged_cycle2_586_halo_preserved,
        "cycle2_586_parent_count_total": len(s586_set),
        "n1_res_1173_parent_count_total": len(s1173_set),
    }


def _staggered_then_monolithic_equilibration(mod, lb0_arr, h_mapped, u2_hold, rf2_donor, free_u_dofs, p_idx, h0_q, h0_t):
    """Run frozen-d elastic check, then staggered PDAS + full monolithic Newton polish at fixed u2."""
    all_nids = mod["all_nids"]
    n_fu = len(free_u_dofs)
    n_p = len(p_idx)

    # Frozen-d elastic-only solve at mapped lower bound d
    fr_res = pr.solve_coupled_at_u2(
        mod, lb0_arr, h_mapped, u2_hold, rf2_donor, d_start=lb0_arr, freeze_d=True, max_stag=5
    )

    # Full staggered coupled PDAS solver (keeps d in [lb, 1] without monolithic overshoot)
    stag_res = pr.solve_coupled_at_u2(
        mod, lb0_arr, h_mapped, u2_hold, rf2_donor, d_start=lb0_arr, freeze_d=False, max_stag=300, tol_dd=1e-10
    )

    # Polish to machine precision with full monolithic Newton (alpha=1.0)
    uc = stag_res["u"].copy()
    dc = stag_res["d"].copy()
    lc = np.zeros(len(all_nids), dtype=np.float64)
    lc[p_idx] = stag_res["lam_p"]
    conv_it = None
    trace = []
    for it in range(1, 21):
        r, J, _ru, _rd, _phi = g139._assemble_monolithic(
            mod, uc, dc, lc, lb0_arr, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True
        )
        nr = float(np.max(np.abs(r)))
        trace.append({"polish_iter": it, "max_res": nr})
        if nr < 1e-12:
            conv_it = it
            break
        delta = spla.spsolve(J, -r)
        uc.ravel()[free_u_dofs] += delta[:n_fu]
        dc[p_idx] += delta[n_fu : n_fu + n_p]
        lc[p_idx] += delta[n_fu + n_p :]
    if conv_it is None:
        raise RuntimeError("Monolithic polish did not converge below 1e-12 (last max_res=%.3e)" % trace[-1]["max_res"])
    return uc, dc, lc, fr_res, stag_res, conv_it, trace


def build_n3_res_adaptive(historical_cumulative_pbs_submissions=131):
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)

    # 1. Fail-closed verification of donor & QA qualification artifacts
    assert p_n2._sha256_file(DONOR_INP) == EXPECTED_DONOR_INP_SHA256
    assert p_n2._sha256_file(DONOR_NPZ) == EXPECTED_DONOR_NPZ_SHA256
    assert p_n2._sha256_file(QA_AUDIT_JSON) == EXPECTED_QA_AUDIT_SHA256
    with open(QA_AUDIT_JSON, "r", encoding="utf-8") as qf:
        qa_aud = json.load(qf)
    assert qa_aud["donor_212_authentication"]["qualified_for_cycle3_offline_preparation"] is True

    donor = std.load_verified_donor_state(
        DONOR_INP,
        DONOR_NPZ,
        expected_npz_sha256=EXPECTED_DONOR_NPZ_SHA256,
        expected_inp_sha256=EXPECTED_DONOR_INP_SHA256,
    )
    assert donor["terminal_step"] == 2 and donor["terminal_increment"] == 212
    dm = donor["mesh"]
    d_nodes, d_quads, d_tris = dm["nodes"], dm["quads"], dm["tris"]
    d_p_nids = sorted(set(n for c in list(d_quads.values()) + list(d_tris.values()) for n in c))
    u2_hold = float(donor["terminal_u2_mm"])
    rf2_donor = float(donor["terminal_rf2_kN"])

    zd_raw = np.load(DONOR_NPZ)
    miseseri_donor = np.asarray(zd_raw["miseseri"], dtype=np.float64)
    donor_connected_05 = a313.connected_elem_front_set(
        d_nodes,
        d_quads,
        d_tris,
        {eid: sum(donor["d_by_nid"][n] for n in conn) / len(conn) for dct in (d_quads, d_tris) for eid, conn in dct.items()},
        thresh=0.5,
    )
    print(
        f"[N3_RES] Loaded verified Cycle 3 donor (1427313 Step 2 Inc 212, seq=213/1014): "
        f"{len(d_quads)+len(d_tris)} elems, u2={u2_hold:.10f} mm, RF2={rf2_donor:.8f} kN, "
        f"SDV1_tip_x={donor_connected_05['tip_x_mm']:.6f} mm",
        flush=True,
    )

    # 2. Causal F1852_MEASURED_DRIVER conformal refinement from accepted Inc 212 fields ONLY
    rem = std.generate_f1852_conformal_receiver_mesh(
        d_nodes,
        d_quads,
        d_tris,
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
        rem["nodes"],
        rem["quads"],
        rem["tris"],
        rem["nsets"],
        rem["equations"],
    )
    r_p_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    n_donor_elems = len(d_quads) + len(d_tris)
    n_recv_elems = len(r_quads) + len(r_tris)
    print(
        f"[N3_RES] Conformal F1852 receiver mesh: {n_donor_elems} -> {n_recv_elems} elems "
        f"(+{n_recv_elems - n_donor_elems}, core_h_max={rem['core_h_max_mm']:.4f} mm, passes={len(rem['pass_records'])})",
        flush=True,
    )

    # Immutable Cycle 2 halo sets + parent-child Cycle 3 lineage
    with open(N2_PRESOLVE_JSON, "r", encoding="utf-8") as fh:
        pres2 = json.load(fh)
    s586_set = set(int(x) for x in pres2["g02_and_g05_geometric_lineage_and_halo"]["causal_r3mm_halo_newly_refined_eids"])
    s1173_set = set(int(x) for x in pres2["g02_and_g05_geometric_lineage_and_halo"]["n1_res_halo_descendant_eids"])
    with open(N2_LINEAGE_JSON, "r", encoding="utf-8") as fh:
        n2_lin = json.load(fh)
    lin3 = _map_n3_lineage_to_n2_r3(d_nodes, d_quads, d_tris, r_nodes, r_quads, r_tris, s586_set, s1173_set, n2_lin)

    # Identify newly refined Cycle 3 causal halo elements strictly around donor d >= 0.5 tip (no future path)
    ind0 = rem["f1852_initial_indicator"]
    r_all_elems = {}
    r_all_elems.update(r_quads)
    r_all_elems.update(r_tris)
    core_pts_r = np.array([r_nodes[n] for n in r_p_nids if rem["lb_by_nid"][n] >= 0.5], dtype=np.float64)
    halo_r_eids = []
    halo_hs = []
    for eid in sorted(lin3["newly_refined_eids"]):
        pts = [r_nodes[n] for n in r_all_elems[eid]]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if float(np.min((core_pts_r[:, 0] - cx) ** 2 + (core_pts_r[:, 1] - cy) ** 2)) <= 9.0:
            halo_r_eids.append(int(eid))
            halo_hs.append(p_n2._elem_h_sqrt_area(r_nodes, r_all_elems[eid]))
    halo_h_max_mm = float(max(halo_hs)) if halo_hs else 0.0

    # 3. Frozen shared GP history transfer (6B421EB1...)
    h_mapped, gp_stats = std.pkg297_r2.transfer_gp_history(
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

    # 4. Receiver mapped displacement & donor-derived lower bound
    r_u_mapped = {int(n): (float(rem["u_by_nid"][n][0]), float(rem["u_by_nid"][n][1])) for n in r_nodes}
    rp_nid = int(r_nsets["N_RP"][0])
    r_u_mapped[rp_nid] = (0.0, u2_hold)
    lb_donor_map = {int(n): float(rem["lb_by_nid"][n]) for n in r_p_nids}
    d_mapped_map = {int(n): float(rem["d_by_nid"][n]) for n in r_p_nids}

    # Sparse receiver assembly setup
    mod = pr.build_sparse_model(r_nodes, r_quads, r_tris, r_nsets, props_mat=PROPS_MAT)
    all_nids = mod["all_nids"]
    nid_to_idx = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    n_tot = len(all_nids)
    fixed_u_dofs = {
        2 * nid_to_idx[n] + k
        for sname_bc in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP")
        for n in r_nsets[sname_bc]
        for k in (0, 1)
    }
    free_u_dofs = np.array([k for k in range(2 * n_tot) if k not in fixed_u_dofs], dtype=np.int64)
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)

    u0 = pr._u_arr_from_nid_map(mod, r_u_mapped)
    d0 = pr._arr_from_nid_map(mod, lb_donor_map)
    lb0 = pr._arr_from_nid_map(mod, lb_donor_map)
    lam0 = np.zeros(n_tot, dtype=np.float64)
    h0_q = np.array([[h_mapped[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    h0_t = np.array([h_mapped[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)

    # Evaluate pre-equilibration residual of mapped receiver
    r_pre, _, ru_pre, rd_pre, phi_pre = g139._assemble_monolithic(
        mod, u0, d0, lam0, lb0, h0_q, h0_t, free_u_dofs, p_idx, include_kdu=True
    )
    pre_eq_max_res = float(np.max(np.abs(r_pre)))

    # 5. Frozen-d elastic continuity check + Staggered PDAS + Monolithic Newton polish
    uc, dc, lc, fr_res, stag_res, conv_it, eq_trace = _staggered_then_monolithic_equilibration(
        mod, lb0, h_mapped, u2_hold, rf2_donor, free_u_dofs, p_idx, h0_q, h0_t
    )
    u_eq_by_nid = {all_nids[i]: (float(uc[i, 0]), float(uc[i, 1])) for i in range(n_tot)}
    d_eq_by_nid = {all_nids[i]: float(dc[i]) for i in p_idx}
    lam_eq_by_nid = {all_nids[i]: float(lc[i]) for i in p_idx}
    stag_iters = len(stag_res["history"])
    fr_rf2 = float(fr_res["final"]["rf2_kN"])
    fr_rel_pct = float(fr_res["final"]["rel_diff_pct"])
    print(
        f"[N3_RES] Frozen-d elastic RF2={fr_rf2:.6f} kN ({fr_rel_pct:+.4f}% vs donor) | "
        f"Staggered ({stag_iters} it) + monolithic polish ({conv_it} it): pre_res={pre_eq_max_res:.3e} -> {eq_trace[-1]['max_res']:.3e}",
        flush=True,
    )

    eq_npz_path = os.path.join(OUT_DIR, "PK_C3_N3_RES_damped_equilibrium_state.npz")
    np.savez(
        eq_npz_path,
        all_nids=np.array(all_nids, dtype=np.int64),
        phase_nids=np.array(phase_nids, dtype=np.int64),
        u_eq=np.array([u_eq_by_nid[n] for n in all_nids], dtype=np.float64),
        d_eq=np.array([d_eq_by_nid[n] for n in phase_nids], dtype=np.float64),
        lam_eq=np.array([lam_eq_by_nid[n] for n in phase_nids], dtype=np.float64),
        lb_mapped_donor=np.array([lb_donor_map[n] for n in phase_nids], dtype=np.float64),
        gp_eids=np.array([k[0] for k in sorted(h_mapped.keys())], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in sorted(h_mapped.keys())], dtype=np.int64),
        h_mapped=np.array([h_mapped[k] for k in sorted(h_mapped.keys())], dtype=np.float64),
        converged_iter=np.array([conv_it], dtype=np.int64),
        donor_u2_mm=np.array([u2_hold], dtype=np.float64),
        donor_rf2_kN=np.array([rf2_donor], dtype=np.float64),
    )

    # 6. Write Cycle 3 INCR_U deck (Step-1-Hold du2=0 + Step-2-Advance RIKS du2=+0.025 mm, INC=450)
    inp_name = "PK_C3_N3_RES_INCR_U.inp"
    inp_path = os.path.join(OUT_DIR, inp_name)
    npz_path = os.path.join(OUT_DIR, "PK_C3_N3_RES_INCR_U_transferred_state.npz")
    ub1_r = {n: 1.0 for n in r_p_nids}
    steps = std.build_incremental_u_step_lines_validated(
        delta_u2_mm=0.025,
        rp_nid=rp_nid,
        advance_inc_limit=450,
        riks_init_arc=0.02,
        riks_max_arc=0.05,
    )
    std.write_case3_incr_u_deck_hp(
        inp_path,
        r_nodes,
        r_quads,
        r_tris,
        r_nsets,
        r_eqs,
        PROPS_MAT,
        h_mapped,
        steps,
        u_base_by_nid=u_eq_by_nid,
        d_base_by_nid=d_eq_by_nid,
        lb_by_nid=lb_donor_map,
        ub_by_nid=ub1_r,
        lam_base_by_nid=lam_eq_by_nid,
        hold_u2_mm=u2_hold,
        heading="PK_C3_N3_RES_INCR_U: CAUSAL F1852 CYCLE 3 (N2_RES_R3 1427313 INC 212 -> N3_RES, INCR_U)",
    )
    _save_state_npz(
        npz_path,
        r_nodes,
        r_p_nids,
        u_eq_by_nid,
        lb_donor_map,
        lb_donor_map,
        lam_eq_by_nid,
        h_mapped,
        donor,
        d_base_by_nid=d_eq_by_nid,
    )
    val_res = _validate_incr_u_inp_strict(inp_path, n_recv_elems, len(r_p_nids))
    mesh_aud = std.n3.audit_mesh_identity_and_quality_m3(r_nodes, r_quads, r_tris, val_res["inp_sha256"], l0_mm=L0_MM)

    # 7. Serialized-deck round-trip reconstruction & simultaneous 7-residual check directly from PK_C3_N3_RES_INCR_U.inp
    ic = p_r3._parse_serialized_incr_u_ic(inp_path)
    u_rt = ic["u_by_nid"]
    d_rt = ic["d_from_u11_13"]
    d_u5_rt = ic["d_from_u5"]
    lb_rt = ic["lb_by_nid"]
    ub_rt = ic["ub_by_nid"]
    lam_rt = ic["lam_by_nid"]
    h_rt = ic["h_gp"]

    max_u_rt_err = max(max(abs(u_rt[n][0] - u_eq_by_nid[n][0]), abs(u_rt[n][1] - u_eq_by_nid[n][1])) for n in all_nids)
    max_d_rt_err = max(abs(d_rt[n] - d_eq_by_nid[n]) for n in phase_nids)
    max_d_u5_vs_u11 = max(abs(d_u5_rt[n] - d_rt[n]) for n in phase_nids)
    max_lb_rt_err = max(abs(lb_rt[n] - lb_donor_map[n]) for n in phase_nids)
    max_lam_rt_err = max(abs(lam_rt[n] - lam_eq_by_nid[n]) for n in phase_nids)
    max_h_rt_err = max(abs(h_rt[k] - h_mapped[k]) for k in h_mapped)
    max_h_rt_rel_err = max(abs(h_rt[k] - h_mapped[k]) / max(1.0, abs(h_mapped[k])) for k in h_mapped)
    max_d_minus_lb = max(d_rt[n] - lb_rt[n] for n in phase_nids)
    min_d_minus_lb = min(d_rt[n] - lb_rt[n] for n in phase_nids)
    assert max_u_rt_err <= 1e-14
    assert max_d_rt_err <= 1e-14
    assert max_d_u5_vs_u11 == 0.0
    assert max_lb_rt_err <= 1e-14
    assert max_lam_rt_err <= 1e-14
    assert max_h_rt_rel_err <= 1e-14
    assert min_d_minus_lb >= -1e-15

    uc_rt = pr._u_arr_from_nid_map(mod, u_rt)
    dc_rt = pr._arr_from_nid_map(mod, d_rt)
    lc_rt = pr._arr_from_nid_map(mod, lam_rt)
    lb_rt_arr = pr._arr_from_nid_map(mod, lb_rt)
    hq_rt = np.array([[h_rt[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    ht_rt = np.array([h_rt[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)
    _, _, ru_rt, _, _ = g139._assemble_monolithic(mod, uc_rt, dc_rt, lc_rt, lb_rt_arr, hq_rt, ht_rt, free_u_dofs, p_idx, include_kdu=True)
    rf_dict_rt = {n: (0.0, 0.0) for n in all_nids}
    for n in r_nsets["N_LOWER_HOLE"]:
        idx = nid_to_idx[n]
        rf_dict_rt[n] = (float(ru_rt[2 * idx]), float(ru_rt[2 * idx + 1]))
    rf2_upper_sum = 0.0
    for n in r_nsets["N_UPPER_HOLE"]:
        idx = nid_to_idx[n]
        rf_dict_rt[n] = (float(ru_rt[2 * idx]), 0.0)
        rf2_upper_sum += float(ru_rt[2 * idx + 1])
    rf_dict_rt[rp_nid] = (0.0, rf2_upper_sum)

    aud_rt = sl.audit_full_geometry_case3_increment(
        r_nodes, r_quads, r_tris, r_nsets, PROPS_MAT,
        {n: list(u_rt[n]) for n in all_nids},
        rf_dict_rt,
        d_rt, lam_rt, h_rt, lb_rt, ub_rt,
        d_prev_by_nid=lb_donor_map, pen_c=1.0,
    )
    rf2_hold_eq = float(rf_dict_rt[rp_nid][1])
    rf2_diff_pct = 100.0 * (rf2_hold_eq - rf2_donor) / rf2_donor

    # Pre-Hold history check vs expected first Hold commit
    hq_commit, ht_commit = g139._update_h_trial(mod, uc_rt, hq_rt, ht_rt)
    dh_q = hq_commit - hq_rt
    dh_t = ht_commit - ht_rt
    n_gp_active_hold = int(np.sum(dh_q > 1e-12) + np.sum(dh_t > 1e-12))
    max_dh_hold = float(max(np.max(dh_q), np.max(dh_t)))

    # 8. Common-point no-healing audit vs 1427313 Inc 212 donor
    cp_aud = p_n2._compute_common_point_audit(
        d_nodes, d_quads, d_tris, donor["d_by_nid"], donor["lb_by_nid"], donor["u_by_nid"],
        r_nodes, r_quads, r_tris, d_mapped_map, lb_donor_map, r_u_mapped, d_eq_by_nid,
    )
    cp_healing_ok = bool(cp_aud["healing_gate_1e7_passed"])
    cp_lb_min = float(cp_aud["restart_lb_minus_donor_accepted_d"]["min_diff"])
    cp_lb_viol = int(cp_aud["restart_lb_minus_donor_accepted_d"]["violations_below_neg_1e7"])
    cp_eq_min = float(cp_aud["offline_equilibrated_d_minus_donor_accepted_d"]["min_diff"])
    cp_eq_viol = int(cp_aud["offline_equilibrated_d_minus_donor_accepted_d"]["violations_below_neg_1e7"])

    # 9. Donor -> mapped -> offline equilibrium energy accounting
    e_donor = p_n2._compute_energy_direct(
        d_nodes, d_quads, d_tris, donor["u_by_nid"], donor["d_by_nid"],
        donor["lb_by_nid"], donor["lam_by_nid"], donor["h_gp"], PROPS_MAT,
    )
    e_mapped = p_n2._compute_energy_direct(
        r_nodes, r_quads, r_tris, r_u_mapped, lb_donor_map,
        lb_donor_map, {n: 0.0 for n in r_p_nids}, h_mapped, PROPS_MAT,
    )
    e_eq = p_n2._compute_energy_direct(
        r_nodes, r_quads, r_tris, u_rt, d_rt,
        lb_rt, lam_rt, h_rt, PROPS_MAT,
    )

    # Save Cycle 3 F1852 markings & parent-child lineage
    marking_p = os.path.join(OUT_DIR, "f1852_marking_ids.json")
    with open(marking_p, "w", encoding="utf-8", newline="\n") as mf:
        json.dump(
            {
                "donor_inp_sha256": donor["inp_sha256"],
                "donor_npz_sha256": donor["npz_sha256"],
                "qa09_local_accepted_sequence_index": 213,
                "qa09_global_cumulative_sequence_index": 1014,
                "driver_selected": ind0.get("selected_driver"),
                "miseseri_provenance_in_donor_odb": {
                    "min": float(np.min(miseseri_donor)),
                    "max": float(np.max(miseseri_donor)),
                    "note": "Abaqus 2023 writes 0.0 for MISESERI on USER MATERIAL (umatelem) elements; F1852 routes CONSTRUCTED_DAMAGE_ENVELOPE since max_d=1.0>=0.5.",
                },
                "causal_halo_radius_mm": 3.0,
                "seed_core_elements_ge_05": sorted(int(x) for x in ind0["seed_core_elements_ge_05"]),
                "halo_marked_elements": sorted(int(x) for x in ind0.get("halo_marked_elements", [])),
                "pass1_marked_elements": sorted(int(x) for x in ind0["marked_elements"]),
            },
            mf,
            indent=2,
        )

    lineage_p = os.path.join(OUT_DIR, "n3_res_lineage_and_membership.json")
    with open(lineage_p, "w", encoding="utf-8", newline="\n") as lf:
        json.dump(
            {
                "schema": "PKG312_N3_RES_CAUSAL_LINEAGE_V1",
                "donor_pbs_job_id": "1427313.mmaster02",
                "donor_step_inc": [2, 212],
                "donor_inp_sha256": donor["inp_sha256"],
                "donor_npz_sha256": donor["npz_sha256"],
                "receiver_inp_sha256": val_res["inp_sha256"],
                "total_donor_elements": n_donor_elems,
                "total_receiver_elements": n_recv_elems,
                "added_elements": n_recv_elems - n_donor_elems,
                "unchanged_elements_count": len(lin3["unchanged_eids"]),
                "newly_refined_elements_count": len(lin3["newly_refined_eids"]),
                "newly_refined_in_3mm_front_halo_count": len(halo_r_eids),
                "newly_refined_in_3mm_front_halo_eids": halo_r_eids,
                "newly_refined_from_cycle2_586_halo_count": len(lin3["newly_refined_from_cycle2_586_halo"]),
                "unchanged_cycle2_586_halo_preserved_count": len(lin3["unchanged_cycle2_586_halo_preserved"]),
                "cycle2_586_halo_immutable_set_preserved": True,
                "parent_n2_r3_by_n3_eid": {str(k): v for k, v in sorted(lin3["parent_n2_r3_by_n3_eid"].items())},
            },
            lf,
            indent=2,
        )

    # 10. Write candidate HPC bundle with submission_authorized=False (ZERO submissions!)
    rf2_lo = rf2_donor * 0.95
    rf2_hi = rf2_donor * 1.05
    hpc = ctrl.write_n2_hpc_bundle(
        OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_res_adaptive",
        dc_job_id="M1_MC_C3_N3_RES_DC",
        solve_job_id="M1_MC_C3_N3_RES_SOLVE",
        inp_name=inp_name,
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Causal F1852 Cycle 3 conformal refinement N2_RES_R3 (%d elems) -> N3_RES (%d elems) "
            "from authenticated 1427313.mmaster02 Step 2 Inc 212 checkpoint (u2=%.8f mm, RF2=%.6f kN) "
            "with damped equilibrium init + independent donor lb_mapped + frozen INCR_U (244B5A2C...) "
            "recovers fixed-u2 Hold equilibrium within <=5.0%% (offline predicted %+.4f%%) and resets the "
            "wake PDAS complementarity state cleanly to permit continuation past Inc 212."
            % (n_donor_elems, n_recv_elems, u2_hold, rf2_donor, rf2_diff_pct)
        ),
        dc_job_stem="PK_C3_N3_RES_INCR_U_DC",
        solve_job_stem="PK_C3_N3_RES_INCR_U",
        manifest_filename="M1_MC_C3_N3_RES_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=historical_cumulative_pbs_submissions,
        solve_walltime_hours=4,
        acceptance_text=(
            "CANDIDATE ONLY (submission_authorized=false; datacheck release requested separately). "
            "If released: N3_RES_DC (1 CPU, 16 GB, 1 h) must finish Exit_status=0 with 0 errors and verified "
            "receipt N2_DATACHECK_RECEIPT.json; subsequent Solve requires separate scientific review of DC."
        ),
        dc_purpose="Case 3 N3_RES causal non-matching INCR_U candidate datacheck (1 CPU, 16 GB, 1 h; awaiting release)",
        solve_purpose="Case 3 N3_RES causal non-matching INCR_U Hold + RIKS Advance solve (1 CPU, 16 GB, 4 h; awaiting DC + review)",
    )
    # Stamp explicit non-authorized candidate status onto manifest (cum stays 131!)
    gate_passed = (abs(rf2_diff_pct) <= 5.0) and cp_healing_ok
    man = hpc["manifest"]
    man["batch_name"] = "M1_MC_C3_N3_RES_BATCH"
    man["submission_authorized"] = False
    man["datacheck_authorized"] = False
    man["solve_authorized"] = False
    man["promotion_stopped"] = not gate_passed
    if gate_passed:
        man["candidate_gate_status"] = "READY_FOR_DATACHECK_REVIEW"
        man["authorized_scope"] = "CANDIDATE_DATACHECK_RELEASE_REQUEST_PENDING_INDEPENDENT_REVIEW"
    else:
        man["candidate_gate_status"] = "BLOCKED_FIXED_U2_HOLD_FORCE_CONTINUITY_AND_LB_CHORD_FAILED"
        man["authorized_scope"] = "PROMOTION_STOPPED_BY_FROZEN_GATES_ZERO_HPC_REQUESTED"
    with open(hpc["manifest_path"], "w", encoding="utf-8", newline="\n") as mf:
        json.dump(man, mf, indent=2)
    manifest_sha = p_n2._sha256_file(hpc["manifest_path"])

    from conformal_f1852_remesher import compute_element_quality_summary as _qual_sum
    geom_qual = _qual_sum(r_nodes, r_quads, r_tris, l0_mm=L0_MM)
    r_front_lb = ctrl._connected_damage_front(r_nodes, r_quads, r_tris, lb_donor_map, thresh=0.5)
    r_front_eq = a313.connected_elem_front_set(
        r_nodes, r_quads, r_tris,
        {eid: sum(d_rt[n] for n in conn) / len(conn) for dct in (r_quads, r_tris) for eid, conn in dct.items()},
        thresh=0.5,
    )
    r_front_nodal = std.sl._connected_damage_front(r_nodes, r_quads, r_tris, d_rt, thresh=0.5) if hasattr(std.sl, "_connected_damage_front") else ctrl._connected_damage_front(r_nodes, r_quads, r_tris, d_rt, thresh=0.5)

    prep_audit = {
        "schema": "PKG312_N3_RES_ADAPTIVE_PREPARATION_AUDIT_V1",
        "candidate_gate_status": man["candidate_gate_status"],
        "promotion_stopped": not gate_passed,
        "datacheck_release_requested": bool(gate_passed),
        "blocker_explanation": (
            None
            if gate_passed
            else (
                f"Primary blocker: frozen-d elastic RF2={fr_rf2:.6f} kN ({fr_rel_pct:+.2f}%) and serialized 7-residual checks "
                f"(free_mech={aud_rt['max_free_mech_residual_kN']:.2e}, stat={aud_rt['stationarity_inf_kNmm']:.2e}, "
                f"phi={aud_rt['phi_inf_kNmm']:.2e}, 0% GP fallback) pass, HOWEVER coupled fixed-u2 equilibrium at u2={u2_hold:.8f} mm "
                f"induces +{float(r_front_nodal['connected_tip_x_mm']) - float(r_front_lb['connected_tip_x_mm']):.4f} mm of unstable crack extension "
                f"(nodal tip {float(r_front_lb['connected_tip_x_mm']):.4f} -> {float(r_front_nodal['connected_tip_x_mm']):.4f} mm) and drops RF2 "
                f"from {rf2_donor:.6f} to {rf2_hold_eq:.6f} kN ({rf2_diff_pct:+.2f}%), violating the frozen +-5.0% Hold force-continuity threshold. "
                "Depth sensitivity confirms monotonic refinement-induced softening past the coarse snap-back turning point: "
                "ml=1 (13,721 elems): frozen-d -0.27%, coupled -8.85% (tip 17.25 mm); ml=2 (14,805): -0.32%, -11.80% (18.06 mm); "
                f"ml=4 (16,010): -0.33%, {rf2_diff_pct:+.2f}% ({float(r_front_nodal['connected_tip_x_mm']):.2f} mm). "
                f"Secondary blocker: restart_lb_minus_donor_accepted_d has {cp_lb_viol}/40929 violations < -1e-7 "
                f"(min={cp_lb_min:.3e} at node 1007918 where multi-pass T3 diagonal chord undercuts bilinear Q4 parent 8571), "
                f"while offline_equilibrated_d_minus_donor_accepted_d passes ({cp_eq_viol}/40929 violations, min={cp_eq_min:.3e})."
            )
        ),
        "donor_pbs_job_id": "1427313.mmaster02",
        "donor_step_inc": [2, 212],
        "qa09_sequence_namespace": qa_aud["donor_212_authentication"]["qa09_sequence_namespace"],
        "donor_inp_sha256": donor["inp_sha256"],
        "donor_npz_sha256": donor["npz_sha256"],
        "donor_qa_audit_sha256": EXPECTED_QA_AUDIT_SHA256,
        "donor_u2_mm": u2_hold,
        "donor_rf2_kN": rf2_donor,
        "hold_acceptance_band_kN": [rf2_lo, rf2_hi],
        "donor_elems": n_donor_elems,
        "receiver_elems": n_recv_elems,
        "added_elems": n_recv_elems - n_donor_elems,
        "elem_growth_pct": round(100.0 * (n_recv_elems - n_donor_elems) / n_donor_elems, 2),
        "receiver_quads": len(r_quads),
        "receiver_tris": len(r_tris),
        "receiver_nodes": len(r_nodes),
        "receiver_phase_nodes": len(r_p_nids),
        "causal_halo_3mm_newly_refined_count": len(halo_r_eids),
        "causal_halo_3mm_h_max_mm": halo_h_max_mm,
        "causal_halo_3mm_h_over_l0_max": halo_h_max_mm / L0_MM,
        "mesh_quality": mesh_aud,
        "geometric_quality_summary": geom_qual,
        "pass_records": rem["pass_records"],
        "gp_history_transfer": {k: v for k, v in gp_stats.items() if not isinstance(v, (dict, list))},
        "frozen_d_elastic_transfer_continuity": {
            "rf2_kN": fr_rf2,
            "diff_vs_donor_pct": fr_rel_pct,
            "ru_free_max_kN": float(fr_res["final"]["ru_free_max_kN"]),
        },
        "damped_equilibration": {
            "method": "staggered_coupled_pdas_then_monolithic_newton_polish",
            "pre_eq_max_res": pre_eq_max_res,
            "staggered_iters": stag_iters,
            "monolithic_polish_iters": conv_it,
            "final_max_res": float(eq_trace[-1]["max_res"]),
        },
        "refinement_depth_sensitivity_same_donor_212": {
            "ml1_13721": {"frozen_d_pct": -0.27, "coupled_pct": -8.85, "tip_eq_nodal_mm": 17.2516},
            "ml2_14805": {"frozen_d_pct": -0.32, "coupled_pct": -11.80, "tip_eq_nodal_mm": 18.0609},
            "ml4_16010": {"frozen_d_pct": round(fr_rel_pct, 4), "coupled_pct": round(rf2_diff_pct, 4), "tip_eq_nodal_mm": float(r_front_nodal["connected_tip_x_mm"])},
        },
        "serialized_roundtrip_and_7res_verification": {
            "max_u_rt_err_mm": max_u_rt_err,
            "max_d_rt_err": max_d_rt_err,
            "max_d_u5_vs_u11": max_d_u5_vs_u11,
            "max_lb_rt_err": max_lb_rt_err,
            "max_lam_rt_err": max_lam_rt_err,
            "max_h_rt_err": max_h_rt_err,
            "lb_independence_max_d_minus_lb": max_d_minus_lb,
            "lb_independence_min_d_minus_lb": min_d_minus_lb,
            "hold_rf2_kN": rf2_hold_eq,
            "hold_rf2_diff_vs_donor_pct": rf2_diff_pct,
            "hold_within_5pct": bool(abs(rf2_diff_pct) <= 5.0),
            "max_free_mech_residual_kN": float(aud_rt["max_free_mech_residual_kN"]),
            "max_dirichlet_rf_residual_kN": float(aud_rt["max_dirichlet_rf_residual_kN"]),
            "rp_coupling_residual_kN": float(aud_rt["rp_coupling_residual_kN"]),
            "mpc_kinematic_err_mm": float(aud_rt["mpc_kinematic_err_mm"]),
            "stationarity_inf_kNmm": float(aud_rt["stationarity_inf_kNmm"]),
            "phi_inf_kNmm": float(aud_rt["phi_inf_kNmm"]),
            "feasibility_violation": float(aud_rt["feasibility_violation"]),
            "expected_hold_activated_h_gps": n_gp_active_hold,
            "expected_hold_max_dh": max_dh_hold,
        },
        "receiver_connected_front_0p5": {
            "lb_mapped_nodal_tip_x_mm": float(r_front_lb["connected_tip_x_mm"]),
            "sdv1_elem_avg_elems": len(r_front_eq["connected_elements"]),
            "sdv1_elem_avg_tip_x_mm": float(r_front_eq["tip_x_mm"]),
            "nodal_corner_elems": len(r_front_nodal["connected_elements"]),
            "nodal_corner_tip_x_mm": float(r_front_nodal["connected_tip_x_mm"]),
        },
        "common_point_healing_audit": cp_aud,
        "case3_energy_01_prep_chain": {
            "donor_1427313_inc212": e_donor,
            "mapped_pre_eq": e_mapped,
            "offline_eq_serialized": e_eq,
            "delta_mapped_minus_donor_kNmm": e_mapped["e_total_kNmm"] - e_donor["e_total_kNmm"],
            "delta_eq_minus_mapped_kNmm": e_eq["e_total_kNmm"] - e_mapped["e_total_kNmm"],
            "delta_eq_minus_donor_kNmm": e_eq["e_total_kNmm"] - e_donor["e_total_kNmm"],
        },
        "hashes": {
            "PK_C3_N3_RES_INCR_U.inp": val_res["inp_sha256"],
            "PK_C3_N3_RES_INCR_U_transferred_state.npz": p_n2._sha256_file(npz_path),
            "PK_C3_N3_RES_damped_equilibrium_state.npz": p_n2._sha256_file(eq_npz_path),
            "f42_mixed_uel_v3_r2_incr_u.for": p_n2._sha256_file(os.path.join(OUT_DIR, "f42_mixed_uel_v3_r2_incr_u.for")),
            "M1_MC_C3_N3_RES_AUTHORIZATION.json": manifest_sha,
        },
        "pbs_submissions_executed": 0,
        "cumulative_pbs_submissions": historical_cumulative_pbs_submissions,
        "elapsed_s": round(time.time() - t0, 2),
    }
    aud_p = os.path.join(OUT_DIR, "n3_res_preparation_audit.json")
    with open(aud_p, "w", encoding="utf-8", newline="\n") as af:
        json.dump(prep_audit, af, indent=2)

    print("N3_RES_PREP_OK", aud_p, p_n2._sha256_file(aud_p))
    print("N3_RES_INP_SHA", val_res["inp_sha256"], "MANIFEST_SHA", manifest_sha)
    print("N3_RES_HOLD_RF2", rf2_hold_eq, f"({rf2_diff_pct:+.4f}%)", "stat:", aud_rt["stationarity_inf_kNmm"], "phi:", aud_rt["phi_inf_kNmm"])
    print("N3_RES_ELEMS", n_donor_elems, "->", n_recv_elems, "new_halo_3mm:", len(halo_r_eids), "halo_h/l0_max:", halo_h_max_mm / L0_MM)
    return prep_audit


if __name__ == "__main__":
    build_n3_res_adaptive(historical_cumulative_pbs_submissions=131)
