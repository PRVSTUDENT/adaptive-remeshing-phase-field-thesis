# -*- coding: utf-8 -*-
"""
Authenticate 1427313.mmaster02 Step-2 Increment 124 (frozen N3_EARLY_R1 causal trigger),
verify C3-LB-CONSERVATIVE-TRANSFER-R1 on stopped N3_RES, and prepare one N3_EARLY_R1 candidate
(max_levels=1, conservative donor-parent T3/Q4 LB guard, 0 PBS submissions).
"""

from __future__ import division, print_function

import csv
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
from conformal_f1852_remesher import (  # noqa: E402
    compute_element_quality_summary,
    element_area,
    transfer_conservative_parent_lb,
)
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as g139  # noqa: E402
from scripts.validation import analyze_1427313_r3_solve as a313  # noqa: E402
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as rq  # noqa: E402
from scripts.validation import prepare_case3_n2_res_adaptive as p_n2  # noqa: E402
from scripts.validation import prepare_case3_n2_res_r3_adaptive as p_r3  # noqa: E402
from scripts.validation import prepare_case3_n3_res_adaptive as p3  # noqa: E402
from scripts.validation.prepare_case3_r5_incr_u_candidates import (  # noqa: E402
    _save_state_npz,
    _validate_incr_u_inp_strict,
)

sl = std.sl

EV313 = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve")
R3_INP = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "PK_C3_N2_RES_R3_INCR_U.inp")
R3_EQ_NPZ = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "PK_C3_N2_RES_R3_damped_equilibrium_state.npz")
R3_TRAJ_R1 = os.path.join(EV313, "n2_res_r3_1427313_trajectory_r1.csv")
EARLY_ODB_JSON = os.path.join(EV313, "early_donor_odb_extracted.json")
EARLY_COMM_CSV = os.path.join(EV313, "early_comm_123_124.csv")
DONOR_124_NPZ = os.path.join(EV313, "PK_C3_N2_RES_R3_donor_inc124_state.npz")
EARLY_OUT_DIR = os.path.join(PKG312_DIR, "n3_early_r1_adaptive")
PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
L0_MM = 0.2850


def build_and_verify_early_donor_124():
    """Authenticate 1427313 Step 2 Inc 124 (if not yet serialized) and check predecessor 123 monotonicity."""
    mesh = sl.parse_case3_mesh_and_sets_from_inp(R3_INP)
    nodes, quads, tris, nsets = mesh["nodes"], mesh["quads"], mesh["tris"], mesh["nsets"]
    mod = pr.build_sparse_model(nodes, quads, tris, nsets, PROPS_MAT)
    all_nids = mod["all_nids"]
    n2i = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    p_idx = np.array([n2i[n] for n in phase_nids], dtype=np.int64)
    fixed_u = {2 * n2i[n] + k for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP") for n in nsets[s] for k in (0, 1)}
    free_u = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_u], dtype=np.int64)

    if os.path.isfile(EARLY_ODB_JSON) and os.path.isfile(EARLY_COMM_CSV):
        with open(EARLY_ODB_JSON, "r", encoding="utf-8") as fh:
            odb_j = json.load(fh)
        assert int(odb_j["step"]) == 2 and int(odb_j["inc"]) == 124

        zeq = np.load(R3_EQ_NPZ)
        u_eq_map = {int(n): (float(xy[0]), float(xy[1])) for n, xy in zip(zeq["all_nids"], zeq["u_eq"])}
        d123_n, d124_n, d124_gp = {}, {}, {}
        all_elems = {**quads, **tris}
        eids_sorted = sorted(all_elems.keys())
        with open(EARLY_COMM_CSV, "r", encoding="utf-8") as cf:
            for row in csv.reader(cf):
                inc = int(row[2])
                kind = row[5].strip()
                idx1 = int(row[6])
                idx2 = int(row[7])
                if kind == "NODE":
                    nid = phase_nids[idx1 - 1]
                    assert idx2 == nid or idx2 == idx1
                    vals = [float(row[k]) for k in range(8, 14)]
                    if inc == 123:
                        d123_n[nid] = vals[1]
                    elif inc == 124:
                        d124_n[nid] = vals
                elif kind == "GP" and inc == 124:
                    eid = eids_sorted[idx1 - 1]
                    d124_gp[(eid, idx2)] = float(row[9])

        assert len(d123_n) == len(phase_nids) and len(d124_n) == len(phase_nids)
        exp_gps = len(quads) * 4 + len(tris)
        assert len(d124_gp) == exp_gps
        min_dd_123_124 = min(d124_n[n][1] - d123_n[n] for n in phase_nids)
        assert min_dd_123_124 >= -1e-9

        u_odb_map = {int(k): tuple(v) for k, v in odb_j["u_inc_by_nid"].items()}
        u_124_raw = np.zeros((len(all_nids), 2), dtype=np.float64)
        for i, n in enumerate(all_nids):
            u_124_raw[i, 0] = u_eq_map[n][0] + u_odb_map[n][0]
            u_124_raw[i, 1] = u_eq_map[n][1] + u_odb_map[n][1]

        d_124_d = {n: float(d124_n[n][1]) for n in phase_nids}
        lb_124_d = {n: float(d124_n[n][2]) for n in phase_nids}
        ub_124_d = {n: float(d124_n[n][3]) for n in phase_nids}
        lam_124_d = {n: float(d124_n[n][5]) for n in phase_nids}
        h_124_d = dict(d124_gp)

        d_f = np.array([d_124_d.get(n, 0.0) for n in all_nids], dtype=np.float64)
        lb_f = np.array([lb_124_d.get(n, 0.0) for n in all_nids], dtype=np.float64)
        l_f = np.array([lam_124_d.get(n, 0.0) for n in all_nids], dtype=np.float64)
        hq = np.array([[h_124_d[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
        ht = np.array([h_124_d[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)

        _, J0, Ru0, _, _ = g139._assemble_monolithic(mod, u_124_raw, d_f, l_f, lb_f, hq, ht, free_u, p_idx, include_kdu=True)
        Kuu = J0[: len(free_u), : len(free_u)].tocsc()
        du = spla.spsolve(Kuu, -Ru0[free_u])
        u_124_f64 = u_124_raw.copy()
        u_124_f64.ravel()[free_u] += du
        _, _, Ru1, _, _ = g139._assemble_monolithic(mod, u_124_f64, d_f, l_f, lb_f, hq, ht, free_u, p_idx, include_kdu=False)

        rf_f64_d = {int(n): (0.0, 0.0) for n in all_nids}
        for n in nsets["N_LOWER_HOLE"]:
            idx = n2i[n]
            rf_f64_d[n] = (float(Ru1[2 * idx]), float(Ru1[2 * idx + 1]))
        rf2_up = 0.0
        for n in nsets["N_UPPER_HOLE"]:
            idx = n2i[n]
            rf_f64_d[n] = (float(Ru1[2 * idx]), 0.0)
            rf2_up += float(Ru1[2 * idx + 1])
        rf_f64_d[999999] = (0.0, rf2_up)

        gp_keys = sorted(h_124_d.keys())
        np.savez(
            DONOR_124_NPZ,
            all_nids=np.array(all_nids, dtype=np.int64),
            phase_nids=np.array(phase_nids, dtype=np.int64),
            u_total_odb_f32=u_124_raw,
            u_total_f64=u_124_f64,
            u_term=u_124_f64,
            d_term=np.array([d_124_d[n] for n in phase_nids], dtype=np.float64),
            lb_term=np.array([lb_124_d[n] for n in phase_nids], dtype=np.float64),
            ub_term=np.array([ub_124_d[n] for n in phase_nids], dtype=np.float64),
            lam_term=np.array([lam_124_d[n] for n in phase_nids], dtype=np.float64),
            gp_eids=np.array([k[0] for k in gp_keys], dtype=np.int64),
            gp_kpts=np.array([k[1] for k in gp_keys], dtype=np.int64),
            h_term=np.array([h_124_d[k] for k in gp_keys], dtype=np.float64),
            terminal_step=np.array(2, dtype=np.int64),
            terminal_increment=np.array(124, dtype=np.int64),
            terminal_u2_mm=np.array(float(u_124_f64[n2i[999999], 1]), dtype=np.float64),
            terminal_rf2_kN=np.array(float(rf2_up), dtype=np.float64),
            odb_raw_max_free_mech_kN=np.array(float(np.max(np.abs(Ru0[free_u]))), dtype=np.float64),
            max_abs_du_f32_to_f64_mm=np.array(float(np.max(np.abs(du))), dtype=np.float64),
            min_dd_vs_inc123=np.array(float(min_dd_123_124), dtype=np.float64),
            odb_connected_tip_0p5_x_mm=np.array(float(odb_j["connected_tip_x_mm"]), dtype=np.float64),
            odb_growth_past_hold_mm=np.array(float(odb_j["growth_past_hold_mm"]), dtype=np.float64),
            odb_connected_elems_count=np.array(int(odb_j["connected_elems_count"]), dtype=np.int64),
            odb_halo_hits=np.array(odb_j["halo_hits"], dtype=np.int64),
            odb_frame_value=np.array(float(odb_j["frame_value"]), dtype=np.float64),
        )
        os.remove(EARLY_ODB_JSON)
        os.remove(EARLY_COMM_CSV)

    donor_sha = p_n2._sha256_file(DONOR_124_NPZ)
    donor = std.load_verified_donor_state(R3_INP, DONOR_124_NPZ, expected_npz_sha256=donor_sha)
    zd = np.load(DONOR_124_NPZ)
    u_d = donor["u_by_nid"]
    _, _, ru_chk, rd_chk, phi_chk = g139._assemble_monolithic(
        mod, zd["u_total_f64"],
        np.array([donor["d_by_nid"].get(n, 0.0) for n in all_nids]),
        np.array([donor["lam_by_nid"].get(n, 0.0) for n in all_nids]),
        np.array([donor["lb_by_nid"].get(n, 0.0) for n in all_nids]),
        np.array([[donor["h_gp"][(e, k)] for k in range(1, 5)] for e in mod["q_eids"]]),
        np.array([donor["h_gp"][(e, 1)] for e in mod["t_eids"]]),
        free_u, p_idx, include_kdu=False,
    )
    rf_chk = {int(n): (0.0, 0.0) for n in all_nids}
    for n in nsets["N_LOWER_HOLE"]:
        idx = n2i[n]
        rf_chk[n] = (float(ru_chk[2 * idx]), float(ru_chk[2 * idx + 1]))
    rf2_up = sum(float(ru_chk[2 * n2i[n] + 1]) for n in nsets["N_UPPER_HOLE"])
    for n in nsets["N_UPPER_HOLE"]:
        rf_chk[n] = (float(ru_chk[2 * n2i[n]]), 0.0)
    rf_chk[999999] = (0.0, rf2_up)
    res7 = rq.compact_7res(sl.audit_full_geometry_case3_increment(
        nodes, quads, tris, nsets, PROPS_MAT,
        u_d, rf_chk, donor["d_by_nid"], donor["lam_by_nid"], donor["h_gp"],
        donor["lb_by_nid"], {n: 1.0 for n in phase_nids}, pen_c=1.0,
    ))
    return donor, zd, res7, mod


def main():
    t0 = time.time()
    os.makedirs(EARLY_OUT_DIR, exist_ok=True)
    donor, zd_early, res7_donor, _ = build_and_verify_early_donor_124()
    dm = donor["mesh"]
    d_nodes, d_quads, d_tris = dm["nodes"], dm["quads"], dm["tris"]
    d_p_nids = sorted(set(n for d in (d_quads, d_tris) for c in d.values() for n in c))
    u2_hold = float(donor["terminal_u2_mm"])
    rf2_donor = float(donor["terminal_rf2_kN"])

    # Compare against recorded trajectory row 125 (step=2, inc=124)
    traj124 = [r for r in csv.DictReader(open(R3_TRAJ_R1, "r", encoding="utf-8")) if r["step"] == "2" and r["inc"] == "124"][0]
    print(
        f"[N3_EARLY_R1] Authenticated 1427313 Step 2 Inc 124 (seq=125/926): tip_x={float(zd_early['odb_connected_tip_0p5_x_mm']):.6f} mm, "
        f"hits={zd_early['odb_halo_hits'].tolist()}, u2={u2_hold:.8f} mm (traj {float(traj124['u2_total_mm']):.8f}), "
        f"RF2={rf2_donor:.6f} kN (traj {float(traj124['rf2_kN']):.6f}), Ru_f64={res7_donor['max_free_mech_residual_kN']:.2e}",
        flush=True,
    )

    # 1. Causal F1852 max_levels=1 mesh generation from Donor 124 ONLY
    rem = std.generate_f1852_conformal_receiver_mesh(
        d_nodes, d_quads, d_tris, donor["d_by_nid"],
        donor_u_by_nid=donor["u_by_nid"], donor_lb_by_nid=donor["lb_by_nid"],
        nsets=dm["nsets"], equations=dm["equations"],
        l0_mm=L0_MM, h_bg_mm=2.0, max_levels=1, causal_halo_radius_mm=3.0, halo_h_target_mm=0.5 * L0_MM,
    )
    r_nodes, r_quads, r_tris, r_nsets, r_eqs = rem["nodes"], rem["quads"], rem["tris"], rem["nsets"], rem["equations"]
    r_p_nids = sorted(set(n for d in (r_quads, r_tris) for c in d.values() for n in c))
    n_donor_elems = len(d_quads) + len(d_tris)
    n_recv_elems = len(r_quads) + len(r_tris)

    # 2. Apply C3-LB-CONSERVATIVE-TRANSFER-R1 directly from immutable Donor 124 parent fields
    lb_cons, lb_aud = transfer_conservative_parent_lb(
        d_nodes, d_quads, d_tris, donor["d_by_nid"],
        r_nodes, r_quads, r_tris, eval_fn=sl._eval_fe_field_at_points, return_audit=True,
    )

    # 3. Transfer GP history via frozen pkg297_r2
    h_mapped, gp_stats = std.pkg297_r2.transfer_gp_history(
        {"nodes": d_nodes, "quads": d_quads, "tris": d_tris},
        donor["h_gp"],
        {"nodes": r_nodes, "quads": r_quads, "tris": r_tris},
        limiter_mode="convex_clamp", slit_y=70.0, slit_a0=10.0, bin_size=0.4, return_audit=True,
    )
    if gp_stats.get("fallback_total_count", 0) != 0 or gp_stats.get("gp_coverage_pct", 0.0) != 100.0:
        raise RuntimeError("Unexpected GP fallback/coverage: %s" % gp_stats)

    # 4. Receiver setup & fixed-u2 coupled equilibrium recovery
    r_u_mapped = {int(n): (float(rem["u_by_nid"][n][0]), float(rem["u_by_nid"][n][1])) for n in r_nodes}
    rp_nid = int(r_nsets["N_RP"][0])
    r_u_mapped[rp_nid] = (0.0, u2_hold)
    mod = pr.build_sparse_model(r_nodes, r_quads, r_tris, r_nsets, props_mat=PROPS_MAT)
    all_nids, nid_to_idx, phase_nids = mod["all_nids"], mod["nid_to_idx"], mod["phase_nids"]
    fixed_u_dofs = {2 * nid_to_idx[n] + k for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP") for n in r_nsets[s] for k in (0, 1)}
    free_u_dofs = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_u_dofs], dtype=np.int64)
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    lb0 = pr._arr_from_nid_map(mod, lb_cons)
    h0_q = np.array([[h_mapped[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    h0_t = np.array([h_mapped[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)

    uc, dc, lc, fr_res, stag_res, conv_it, eq_trace = p3._staggered_then_monolithic_equilibration(
        mod, lb0, h_mapped, u2_hold, rf2_donor, free_u_dofs, p_idx, h0_q, h0_t,
    )
    u_eq_by_nid = {all_nids[i]: (float(uc[i, 0]), float(uc[i, 1])) for i in range(len(all_nids))}
    d_eq_by_nid = {all_nids[i]: float(dc[i]) for i in p_idx}
    lam_eq_by_nid = {all_nids[i]: float(lc[i]) for i in p_idx}
    fr_rf2 = float(fr_res["final"]["rf2_kN"])
    fr_rel_pct = float(fr_res["final"]["rel_diff_pct"])

    # 5. Serialize N3_EARLY_R1 INCR_U deck + round-trip + 7 residuals + common-point healing audit
    inp_name = "PK_C3_N3_EARLY_R1_INCR_U.inp"
    inp_path = os.path.join(EARLY_OUT_DIR, inp_name)
    npz_path = os.path.join(EARLY_OUT_DIR, "PK_C3_N3_EARLY_R1_INCR_U_transferred_state.npz")
    eq_npz_path = os.path.join(EARLY_OUT_DIR, "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz")
    np.savez(
        eq_npz_path,
        all_nids=np.array(all_nids, dtype=np.int64), phase_nids=np.array(phase_nids, dtype=np.int64),
        u_eq=np.array([u_eq_by_nid[n] for n in all_nids], dtype=np.float64),
        d_eq=np.array([d_eq_by_nid[n] for n in phase_nids], dtype=np.float64),
        lam_eq=np.array([lam_eq_by_nid[n] for n in phase_nids], dtype=np.float64),
        lb_mapped_conservative=np.array([lb_cons[n] for n in phase_nids], dtype=np.float64),
        gp_eids=np.array([k[0] for k in sorted(h_mapped)], dtype=np.int64),
        gp_kpts=np.array([k[1] for k in sorted(h_mapped)], dtype=np.int64),
        h_mapped=np.array([h_mapped[k] for k in sorted(h_mapped)], dtype=np.float64),
        donor_u2_mm=np.array([u2_hold], dtype=np.float64), donor_rf2_kN=np.array([rf2_donor], dtype=np.float64),
    )

    steps = std.build_incremental_u_step_lines_validated(
        delta_u2_mm=0.030, rp_nid=rp_nid, advance_inc_limit=450, riks_init_arc=0.02, riks_max_arc=0.05,
    )
    std.write_case3_incr_u_deck_hp(
        inp_path, r_nodes, r_quads, r_tris, r_nsets, r_eqs, PROPS_MAT, h_mapped, steps,
        u_base_by_nid=u_eq_by_nid, d_base_by_nid=d_eq_by_nid, lb_by_nid=lb_cons,
        ub_by_nid={n: 1.0 for n in r_p_nids}, lam_base_by_nid=lam_eq_by_nid, hold_u2_mm=u2_hold,
        heading="PK_C3_N3_EARLY_R1_INCR_U: CAUSAL F1852 CYCLE 3 (1427313 STEP 2 INC 124, max_levels=1)",
    )
    _save_state_npz(
        npz_path, r_nodes, r_p_nids, u_eq_by_nid, lb_cons, lb_cons, lam_eq_by_nid, h_mapped, donor, d_base_by_nid=d_eq_by_nid,
    )
    val_res = _validate_incr_u_inp_strict(inp_path, n_recv_elems, len(r_p_nids))
    mesh_aud = std.n3.audit_mesh_identity_and_quality_m3(r_nodes, r_quads, r_tris, val_res["inp_sha256"], l0_mm=L0_MM)
    geom_qual = compute_element_quality_summary(r_nodes, r_quads, r_tris, l0_mm=L0_MM)

    ic = p_r3._parse_serialized_incr_u_ic(inp_path)
    u_rt, d_rt, d_u5_rt, lb_rt, ub_rt, lam_rt, h_rt = (
        ic["u_by_nid"], ic["d_from_u11_13"], ic["d_from_u5"], ic["lb_by_nid"], ic["ub_by_nid"], ic["lam_by_nid"], ic["h_gp"]
    )
    assert max(max(abs(u_rt[n][0] - u_eq_by_nid[n][0]), abs(u_rt[n][1] - u_eq_by_nid[n][1])) for n in all_nids) <= 1e-14
    assert max(abs(d_rt[n] - d_eq_by_nid[n]) for n in phase_nids) <= 1e-14
    assert max(abs(d_u5_rt[n] - d_rt[n]) for n in phase_nids) == 0.0
    assert max(abs(lb_rt[n] - lb_cons[n]) for n in phase_nids) <= 1e-14
    assert max(abs(h_rt[k] - h_mapped[k]) / max(1.0, abs(h_mapped[k])) for k in h_mapped) <= 1e-14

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
    rf2_upper_sum = sum(float(ru_rt[2 * nid_to_idx[n] + 1]) for n in r_nsets["N_UPPER_HOLE"])
    for n in r_nsets["N_UPPER_HOLE"]:
        rf_dict_rt[n] = (float(ru_rt[2 * nid_to_idx[n]]), 0.0)
    rf_dict_rt[rp_nid] = (0.0, rf2_upper_sum)

    aud_rt = rq.compact_7res(sl.audit_full_geometry_case3_increment(
        r_nodes, r_quads, r_tris, r_nsets, PROPS_MAT,
        {n: list(u_rt[n]) for n in all_nids}, rf_dict_rt, d_rt, lam_rt, h_rt, lb_rt, ub_rt, d_prev_by_nid=lb_cons, pen_c=1.0,
    ))
    rf2_hold_eq = float(rf_dict_rt[rp_nid][1])
    rf2_diff_pct = 100.0 * (rf2_hold_eq - rf2_donor) / rf2_donor

    cp_aud = p_n2._compute_common_point_audit(
        d_nodes, d_quads, d_tris, donor["d_by_nid"], donor["lb_by_nid"], donor["u_by_nid"],
        r_nodes, r_quads, r_tris, lb_cons, lb_cons, r_u_mapped, d_eq_by_nid,
    )
    e_donor = p_n2._compute_energy_direct(d_nodes, d_quads, d_tris, donor["u_by_nid"], donor["d_by_nid"], donor["lb_by_nid"], donor["lam_by_nid"], donor["h_gp"], PROPS_MAT)
    e_mapped = p_n2._compute_energy_direct(r_nodes, r_quads, r_tris, r_u_mapped, lb_cons, lb_cons, {n: 0.0 for n in r_p_nids}, h_mapped, PROPS_MAT)
    e_eq = p_n2._compute_energy_direct(r_nodes, r_quads, r_tris, u_rt, d_rt, lb_rt, lam_rt, h_rt, PROPS_MAT)

    r_front_lb = ctrl._connected_damage_front(r_nodes, r_quads, r_tris, lb_cons, thresh=0.5)
    r_front_eq = a313.connected_elem_front_set(
        r_nodes, r_quads, r_tris,
        {eid: sum(d_rt[n] for n in conn) / len(conn) for dct in (r_quads, r_tris) for eid, conn in dct.items()},
        thresh=0.5,
    )
    r_front_nodal = ctrl._connected_damage_front(r_nodes, r_quads, r_tris, d_rt, thresh=0.5)

    # Lineage against N2_RES_R3 (12,873) & Cycle 3 3mm halo metrics
    d_vsets = {frozenset(c) for dct in (d_quads, d_tris) for c in dct.values()}
    r_all_elems = {**r_quads, **r_tris}
    new_eids = [eid for eid, c in sorted(r_all_elems.items()) if frozenset(c) not in d_vsets]
    core_pts_r = np.array([r_nodes[n] for n in r_p_nids if lb_cons[n] >= 0.5], dtype=np.float64)
    halo_eids = []
    halo_hs = []
    for eid in new_eids:
        pts = [r_nodes[n] for n in r_all_elems[eid]]
        cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
        if float(np.min((core_pts_r[:, 0] - cx) ** 2 + (core_pts_r[:, 1] - cy) ** 2)) <= 9.0:
            halo_eids.append(int(eid))
            halo_hs.append(math.sqrt(element_area(pts)))

    # Write HPC bundle (ALWAYS submission_authorized=False!)
    gate_passed = (
        abs(rf2_diff_pct) <= 5.0
        and cp_aud["healing_gate_1e7_passed"]
        and aud_rt["max_free_mech_residual_kN"] <= 1e-7
        and aud_rt["stationarity_inf_kNmm"] <= 1e-6
        and aud_rt["phi_inf_kNmm"] <= 1e-6
    )
    hpc = ctrl.write_n2_hpc_bundle(
        EARLY_OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive",
        dc_job_id="M1_MC_C3_N3_EARLY_R1_DC",
        solve_job_id="M1_MC_C3_N3_EARLY_R1_SOLVE",
        inp_name=inp_name,
        uel_src_path=p3.UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Earlier-trigger Cycle 3 causal branch N3_EARLY_R1 (%d->%d elems, max_levels=1, conservative T3/Q4 LB guard) "
            "triggered at first connected 586-halo activation (1427313 Step 2 Inc 124, seq=125/926, u2=%.8f mm, RF2=%.6f kN): "
            "frozen-d elastic=%+.4f%%, coupled Hold eq=%+.4f%%."
            % (n_donor_elems, n_recv_elems, u2_hold, rf2_donor, fr_rel_pct, rf2_diff_pct)
        ),
        dc_job_stem="PK_C3_N3_EARLY_R1_INCR_U_DC",
        solve_job_stem="PK_C3_N3_EARLY_R1_INCR_U",
        manifest_filename="M1_MC_C3_N3_EARLY_R1_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=131,
        solve_walltime_hours=4,
        acceptance_text=(
            "CANDIDATE ONLY (submission_authorized=false; 0 PBS executed). "
            + ("Datacheck release requested separately." if gate_passed else "PROMOTION STOPPED: failed frozen continuity gate.")
        ),
        dc_purpose="Case 3 N3_EARLY_R1 causal non-matching INCR_U datacheck (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N3_EARLY_R1 Hold + RIKS Advance solve (1 CPU, 16 GB, 4 h)",
    )
    man = hpc["manifest"]
    man["batch_name"] = "M1_MC_C3_N3_EARLY_R1_BATCH"
    man["submission_authorized"] = False
    man["datacheck_authorized"] = False
    man["solve_authorized"] = False
    man["promotion_stopped"] = not gate_passed
    man["candidate_gate_status"] = "READY_FOR_DATACHECK_REVIEW" if gate_passed else "BLOCKED_FIXED_U2_HOLD_FORCE_CONTINUITY_FAILED"
    with open(hpc["manifest_path"], "w", encoding="utf-8", newline="\n") as mf:
        json.dump(man, mf, indent=2)

    audit_out = {
        "schema": "PKG312_N3_EARLY_R1_PREPARATION_AUDIT_V1",
        "trigger_rule_frozen": "FIRST_CONNECTED_NEW_HALO_ACTIVATION_WITH_MINIMUM_ADVANCE (step=2, connected SDV1>=0.5 growth >0.1 mm past Hold 12.399908 mm, >=1 newly connected elem in immutable 586-elem Cycle-2 halo)",
        "candidate_gate_status": man["candidate_gate_status"],
        "promotion_stopped": not gate_passed,
        "datacheck_release_requested": bool(gate_passed),
        "donor_authentication": {
            "pbs_job_id": "1427313.mmaster02",
            "donor_step_inc": [2, 124],
            "local_accepted_sequence_index": 125,
            "global_cumulative_sequence_index_with_hold": 926,
            "global_cumulative_sequence_index_excl_dup_hold": 925,
            "odb_connected_elems_0p5": int(zd_early["odb_connected_elems_count"]),
            "odb_connected_tip_x_mm": float(zd_early["odb_connected_tip_0p5_x_mm"]),
            "odb_growth_past_hold_mm": float(zd_early["odb_growth_past_hold_mm"]),
            "odb_halo_hits_in_586": [int(x) for x in zd_early["odb_halo_hits"]],
            "odb_raw_max_free_mech_kN": float(zd_early["odb_raw_max_free_mech_kN"]),
            "max_abs_du_f32_to_f64_mm": float(zd_early["max_abs_du_f32_to_f64_mm"]),
            "min_dd_vs_inc123": float(zd_early["min_dd_vs_inc123"]),
            "donor_u2_mm": u2_hold,
            "donor_rf2_kN": rf2_donor,
            "seven_residuals_f64": res7_donor,
            "donor_npz_sha256": donor["npz_sha256"],
            "donor_inp_sha256": donor["inp_sha256"],
        },
        "mesh_and_transfer": {
            "max_levels": 1,
            "donor_elems": n_donor_elems,
            "receiver_elems": n_recv_elems,
            "added_elems": n_recv_elems - n_donor_elems,
            "receiver_quads": len(r_quads),
            "receiver_tris": len(r_tris),
            "physical_gps": len(r_quads) * 4 + len(r_tris),
            "new_3mm_halo_elems": len(halo_eids),
            "new_3mm_halo_h_over_l0_max": (max(halo_hs) / L0_MM) if halo_hs else 0.0,
            "mesh_quality": mesh_aud,
            "geometric_quality_summary": geom_qual,
            "conservative_lb_audit": lb_aud,
            "gp_history_transfer": {k: v for k, v in gp_stats.items() if not isinstance(v, (dict, list))},
        },
        "frozen_d_elastic_transfer_continuity": {
            "rf2_kN": fr_rf2,
            "diff_vs_donor_pct": fr_rel_pct,
            "ru_free_max_kN": float(fr_res["final"]["ru_free_max_kN"]),
        },
        "coupled_equilibration_and_7res": {
            "staggered_iters": len(stag_res["history"]),
            "monolithic_polish_iters": conv_it,
            "hold_rf2_kN": rf2_hold_eq,
            "hold_rf2_diff_vs_donor_pct": rf2_diff_pct,
            "hold_within_5pct": bool(abs(rf2_diff_pct) <= 5.0),
            "seven_residuals": aud_rt,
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
            "donor_1427313_inc124": e_donor,
            "mapped_pre_eq": e_mapped,
            "offline_eq_serialized": e_eq,
        },
        "hashes": {
            "PK_C3_N3_EARLY_R1_INCR_U.inp": val_res["inp_sha256"],
            "PK_C3_N3_EARLY_R1_INCR_U_transferred_state.npz": p_n2._sha256_file(npz_path),
            "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz": p_n2._sha256_file(eq_npz_path),
            "M1_MC_C3_N3_EARLY_R1_AUTHORIZATION.json": p_n2._sha256_file(hpc["manifest_path"]),
        },
        "pbs_submissions_executed": 0,
        "cumulative_pbs_submissions": 131,
        "elapsed_s": round(time.time() - t0, 2),
    }
    aud_p = os.path.join(EARLY_OUT_DIR, "n3_early_r1_preparation_audit.json")
    with open(aud_p, "w", encoding="utf-8", newline="\n") as af:
        json.dump(audit_out, af, indent=2)

    print("N3_EARLY_R1_OK", aud_p, p_n2._sha256_file(aud_p))
    print("GATE_PASSED:", gate_passed, "ELASTIC_PCT:", f"{fr_rel_pct:+.4f}%", "COUPLED_PCT:", f"{rf2_diff_pct:+.4f}%")
    print("TIP_LB->EQ:", float(r_front_lb["connected_tip_x_mm"]), "->", float(r_front_nodal["connected_tip_x_mm"]))
    print("CP_HEALING_MIN:", cp_aud["restart_lb_minus_donor_accepted_d"]["min_diff"], cp_aud["offline_equilibrated_d_minus_donor_accepted_d"]["min_diff"], "VIOLS:", cp_aud["restart_lb_minus_donor_accepted_d"]["violations_below_neg_1e7"])


if __name__ == "__main__":
    main()
