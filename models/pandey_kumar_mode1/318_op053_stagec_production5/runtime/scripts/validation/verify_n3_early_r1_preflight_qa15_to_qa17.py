# -*- coding: utf-8 -*-
"""
Read-only pre-datacheck verification (REV312-N3EARLY-QA15, QA16, QA17 & QA19 metrics)
on the immutable serialized N3_EARLY_R1 candidate deck and checkpoints.
Never modifies any file in models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/.
"""

from __future__ import division, print_function

import hashlib
import json
import math
import os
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
from conformal_f1852_remesher import element_area  # noqa: E402
from scripts.validation import probe_case3_stage_n2_physics as pr  # noqa: E402
from scripts.validation import generate_1427139_forensics_and_figure as g139  # noqa: E402
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as rq  # noqa: E402
from scripts.validation import prepare_case3_n2_res_adaptive as p_n2  # noqa: E402
from scripts.validation import prepare_case3_n2_res_r3_adaptive as p_r3  # noqa: E402

sl = std.sl

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
L0_MM = 0.2850

EARLY_DIR = os.path.join(PKG312_DIR, "n3_early_r1_adaptive")
INP_PATH = os.path.join(EARLY_DIR, "PK_C3_N3_EARLY_R1_INCR_U.inp")
UEL_PATH = os.path.join(EARLY_DIR, "f42_mixed_uel_v3_r2_incr_u.for")
DC_PBS_PATH = os.path.join(EARLY_DIR, "submit_M1_MC_C3_N3_EARLY_R1_DC.pbs")
AUTH_PATH = os.path.join(EARLY_DIR, "M1_MC_C3_N3_EARLY_R1_AUTHORIZATION.json")
TRANS_NPZ_PATH = os.path.join(EARLY_DIR, "PK_C3_N3_EARLY_R1_INCR_U_transferred_state.npz")
EQ_NPZ_PATH = os.path.join(EARLY_DIR, "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz")
DONOR_NPZ_PATH = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve",
    "PK_C3_N2_RES_R3_donor_inc124_state.npz",
)
DONOR_INP_PATH = os.path.join(PKG312_DIR, "n2_res_r3_adaptive", "PK_C3_N2_RES_R3_INCR_U.inp")
OUT_JSON = os.path.join(
    REPO_ROOT, "results", "validation", "evidence_stage_n2_1427313_n2_res_r3_solve",
    "n3_early_r1_preflight_qa15_qa16_qa17_audit.json",
)


def sha256_upper(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1048576), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _load_donor_124_raw():
    d_mesh = sl.parse_case3_mesh_and_sets_from_inp(DONOR_INP_PATH)
    z = np.load(DONOR_NPZ_PATH)
    d_all_nids = [int(n) for n in z["all_nids"]]
    d_p_nids = [int(n) for n in z["phase_nids"]]
    return {
        "nodes": d_mesh["nodes"],
        "quads": d_mesh["quads"],
        "tris": d_mesh["tris"],
        "u_by_nid": {n: (float(u[0]), float(u[1])) for n, u in zip(d_all_nids, z["u_total_f64"])},
        "d_by_nid": {n: float(v) for n, v in zip(d_p_nids, z["d_term"])},
        "lb_by_nid": {n: float(v) for n, v in zip(d_p_nids, z["lb_term"])},
        "h_gp": {(int(e), int(k)): float(v) for e, k, v in zip(z["gp_eids"], z["gp_kpts"], z["h_term"])},
        "rf2_kN": float(np.asarray(z["terminal_rf2_kN"]).item()),
        "u2_mm": float(np.asarray(z["terminal_u2_mm"]).item()),
    }


def eval_exact_containing_fe(nodes, quads, tris, d_by_nid, pts_xy, bin_size=1.0):
    """
    Exact continuous FE evaluation selecting the containing donor element (minimum reference
    outside-margin across all candidates) rather than accepting the first loose-tolerance
    neighbor (which caused <=1.26e-6 outward extrapolation artifacts in legacy _eval_fe_field_at_points).
    """
    bins = {}
    elem_meta = {}

    def _add(eid, etype, conn):
        xy = np.array([nodes[n] for n in conn], dtype=np.float64)
        dloc = np.array([float(d_by_nid[n]) for n in conn], dtype=np.float64)
        xmin, ymin = float(np.min(xy[:, 0])), float(np.min(xy[:, 1]))
        xmax, ymax = float(np.max(xy[:, 0])), float(np.max(xy[:, 1]))
        elem_meta[eid] = (etype, xy, dloc, xmin, xmax, ymin, ymax)
        ix0, ix1 = int(math.floor(xmin / bin_size)), int(math.floor(xmax / bin_size))
        iy0, iy1 = int(math.floor(ymin / bin_size)), int(math.floor(ymax / bin_size))
        for ix in range(ix0, ix1 + 1):
            for iy in range(iy0, iy1 + 1):
                bins.setdefault((ix, iy), []).append(eid)

    for eid, conn in quads.items():
        _add(eid, "Q4", conn)
    for eid, conn in tris.items():
        _add(eid, "T3", conn)

    vals = np.empty(len(pts_xy), dtype=np.float64)
    in_domain = np.zeros(len(pts_xy), dtype=bool)
    max_out_margin = -float("inf")

    for idx, (px, py) in enumerate(pts_xy):
        px_f, py_f = float(px), float(py)
        bx, by = int(math.floor(px_f / bin_size)), int(math.floor(py_f / bin_size))
        best_out = float("inf")
        best_v = float("nan")
        seen = set()
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for eid in bins.get((bx + dx, by + dy), ()):
                    if eid in seen:
                        continue
                    seen.add(eid)
                    etype, xy, dloc, xmin, xmax, ymin, ymax = elem_meta[eid]
                    if px_f < xmin - 1e-6 or px_f > xmax + 1e-6 or py_f < ymin - 1e-6 or py_f > ymax + 1e-6:
                        continue
                    if etype == "T3":
                        x0, y0 = xy[0]
                        x1, y1 = xy[1]
                        x2, y2 = xy[2]
                        det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                        if abs(det) < 1e-18:
                            continue
                        l1 = ((px_f - x0) * (y2 - y0) - (x2 - x0) * (py_f - y0)) / det
                        l2 = ((x1 - x0) * (py_f - y0) - (px_f - x0) * (y1 - y0)) / det
                        l0 = 1.0 - l1 - l2
                        out = -min(l0, l1, l2)
                        val = float(l0 * dloc[0] + l1 * dloc[1] + l2 * dloc[2])
                    else:
                        xi, eta = 0.0, 0.0
                        for _ in range(15):
                            nv0 = 0.25 * (1.0 - xi) * (1.0 - eta)
                            nv1 = 0.25 * (1.0 + xi) * (1.0 - eta)
                            nv2 = 0.25 * (1.0 + xi) * (1.0 + eta)
                            nv3 = 0.25 * (1.0 - xi) * (1.0 + eta)
                            rx = nv0 * xy[0, 0] + nv1 * xy[1, 0] + nv2 * xy[2, 0] + nv3 * xy[3, 0] - px_f
                            ry = nv0 * xy[0, 1] + nv1 * xy[1, 1] + nv2 * xy[2, 1] + nv3 * xy[3, 1] - py_f
                            if abs(rx) < 1e-13 and abs(ry) < 1e-13:
                                break
                            dnx = (
                                -0.25 * (1.0 - eta),
                                0.25 * (1.0 - eta),
                                0.25 * (1.0 + eta),
                                -0.25 * (1.0 + eta),
                            )
                            dne = (
                                -0.25 * (1.0 - xi),
                                -0.25 * (1.0 + xi),
                                0.25 * (1.0 + xi),
                                0.25 * (1.0 - xi),
                            )
                            j00 = dnx[0] * xy[0, 0] + dnx[1] * xy[1, 0] + dnx[2] * xy[2, 0] + dnx[3] * xy[3, 0]
                            j01 = dne[0] * xy[0, 0] + dne[1] * xy[1, 0] + dne[2] * xy[2, 0] + dne[3] * xy[3, 0]
                            j10 = dnx[0] * xy[0, 1] + dnx[1] * xy[1, 1] + dnx[2] * xy[2, 1] + dnx[3] * xy[3, 1]
                            j11 = dne[0] * xy[0, 1] + dne[1] * xy[1, 1] + dne[2] * xy[2, 1] + dne[3] * xy[3, 1]
                            det = j00 * j11 - j01 * j10
                            if abs(det) < 1e-18:
                                break
                            xi -= (j11 * rx - j01 * ry) / det
                            eta -= (-j10 * rx + j00 * ry) / det
                        out = max(abs(xi) - 1.0, abs(eta) - 1.0)
                        val = float(
                            0.25 * (1.0 - xi) * (1.0 - eta) * dloc[0]
                            + 0.25 * (1.0 + xi) * (1.0 - eta) * dloc[1]
                            + 0.25 * (1.0 + xi) * (1.0 + eta) * dloc[2]
                            + 0.25 * (1.0 - xi) * (1.0 + eta) * dloc[3]
                        )
                    if out < best_out:
                        best_out = out
                        best_v = val
        vals[idx] = best_v
        in_domain[idx] = (best_out <= 1e-11)
        if best_out > max_out_margin:
            max_out_margin = best_out

    return vals, in_domain, float(max_out_margin)


def main():
    expected_hashes = {
        "PK_C3_N3_EARLY_R1_INCR_U.inp": ("7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47", INP_PATH),
        "f42_mixed_uel_v3_r2_incr_u.for": ("244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696", UEL_PATH),
        "submit_M1_MC_C3_N3_EARLY_R1_DC.pbs": ("78A9E970903E7BDA575964B2C4F04122729E2372B420C3D286420B74BBB10B23", DC_PBS_PATH),
        "M1_MC_C3_N3_EARLY_R1_AUTHORIZATION.json": ("736726C3AE0526DC0FF887B1B2F4D8EBA2A6C6E57DA70D3986B498C235DC351B", AUTH_PATH),
        "PK_C3_N3_EARLY_R1_INCR_U_transferred_state.npz": ("35170F7BA00848D1EE4A9DC28E9FB9DD724A0F009000B1F135D6E9CE0325E798", TRANS_NPZ_PATH),
        "PK_C3_N3_EARLY_R1_damped_equilibrium_state.npz": ("890D1B11ECD21CC7D53990372186C7A49031035875FDDE3DE42100EF0796C55F", EQ_NPZ_PATH),
        "PK_C3_N2_RES_R3_donor_inc124_state.npz": ("264CD1FB46754F7E28B1EF5EE621DA51F25EB188C98FDADFCD0EC23EFDCA63E3", DONOR_NPZ_PATH),
    }
    observed_hashes = {}
    for label, (exp_sha, path) in expected_hashes.items():
        obs = sha256_upper(path)
        assert obs == exp_sha, "Hash mismatch for %s: %s != %s" % (label, obs, exp_sha)
        observed_hashes[label] = obs

    recv_mesh = sl.parse_case3_mesh_and_sets_from_inp(INP_PATH)
    r_nodes, r_quads, r_tris, r_nsets = (
        recv_mesh["nodes"], recv_mesh["quads"], recv_mesh["tris"], recv_mesh["nsets"]
    )
    ic = p_r3._parse_serialized_incr_u_ic(INP_PATH)
    u_rt = ic["u_by_nid"]
    d_rt = ic["d_from_u11_13"]
    d_u5_rt = ic["d_from_u5"]
    lb_rt = ic["lb_by_nid"]
    ub_rt = ic["ub_by_nid"]
    lam_rt = ic["lam_by_nid"]
    h_rt = ic["h_gp"]

    elem_counts_by_type = {}
    with open(INP_PATH, "r", encoding="utf-8") as fh:
        cur_type = None
        for ln in fh:
            su = ln.strip().upper()
            if su.startswith("*ELEMENT"):
                if "TYPE=U11" in su:
                    cur_type = "U11"
                elif "TYPE=U13" in su:
                    cur_type = "U13"
                elif "TYPE=U5" in su:
                    cur_type = "U5"
                else:
                    cur_type = "OTHER"
                continue
            if su.startswith("*"):
                cur_type = None
                continue
            if cur_type and su and not su.startswith("**"):
                elem_counts_by_type[cur_type] = elem_counts_by_type.get(cur_type, 0) + 1

    donor = _load_donor_124_raw()
    d_nodes, d_quads, d_tris = donor["nodes"], donor["quads"], donor["tris"]
    d_d_map = donor["d_by_nid"]

    mod = pr.build_sparse_model(r_nodes, r_quads, r_tris, r_nsets, props_mat=PROPS_MAT)
    all_nids = mod["all_nids"]
    nid_to_idx = mod["nid_to_idx"]
    phase_nids = mod["phase_nids"]
    p_idx = np.array([nid_to_idx[n] for n in phase_nids], dtype=np.int64)
    fixed_u_dofs = {2 * nid_to_idx[n] + k for s in ("N_LOWER_HOLE", "N_UPPER_HOLE", "N_RP") for n in r_nsets[s] for k in (0, 1)}
    free_u_dofs = np.array([k for k in range(2 * len(all_nids)) if k not in fixed_u_dofs], dtype=np.int64)

    z_eq = np.load(EQ_NPZ_PATH)
    z_tr = np.load(TRANS_NPZ_PATH)

    u_eq_map = {int(n): (float(xy[0]), float(xy[1])) for n, xy in zip(z_eq["all_nids"], z_eq["u_eq"])}
    d_eq_map = {int(n): float(v) for n, v in zip(z_eq["phase_nids"], z_eq["d_eq"])}
    lam_eq_map = {int(n): float(v) for n, v in zip(z_eq["phase_nids"], z_eq["lam_eq"])}
    lb_eq_map = {int(n): float(v) for n, v in zip(z_eq["phase_nids"], z_eq["lb_mapped_conservative"])}
    h_eq_map = {(int(e), int(k)): float(v) for e, k, v in zip(z_eq["gp_eids"], z_eq["gp_kpts"], z_eq["h_mapped"])}

    u_tr_map = {int(n): (float(xy[0]), float(xy[1])) for n, xy in zip(z_tr["all_nids"], z_tr["u_mapped"])}
    d_base_tr_map = {int(n): float(v) for n, v in zip(z_tr["phase_nids"], z_tr["d_base"])}
    lb_tr_map = {int(n): float(v) for n, v in zip(z_tr["phase_nids"], z_tr["lb_mapped"])}
    lam_tr_map = {int(n): float(v) for n, v in zip(z_tr["phase_nids"], z_tr["lam_base"])}
    h_tr_map = {(int(e), int(k)): float(v) for e, k, v in zip(z_tr["gp_eids"], z_tr["gp_kpts"], z_tr["h_mapped"])}

    rt_errors = {
        "vs_equilibrium_checkpoint": {
            "u_base_max_abs_diff_mm": max(max(abs(u_rt[n][0] - u_eq_map[n][0]), abs(u_rt[n][1] - u_eq_map[n][1])) for n in all_nids),
            "d_base_u11_13_max_abs_diff": max(abs(d_rt[n] - d_eq_map[n]) for n in phase_nids),
            "d_u5_vs_d_u11_13_max_abs_diff": max(abs(d_u5_rt[n] - d_rt[n]) for n in phase_nids),
            "lb_max_abs_diff": max(abs(lb_rt[n] - lb_eq_map[n]) for n in phase_nids),
            "ub_max_abs_diff_vs_1": max(abs(ub_rt[n] - 1.0) for n in phase_nids),
            "lam_max_abs_diff": max(abs(lam_rt[n] - lam_eq_map[n]) for n in phase_nids),
            "h_gp_max_abs_diff": max(abs(h_rt[k] - h_eq_map[k]) for k in h_rt),
            "h_gp_max_rel_diff": max(abs(h_rt[k] - h_eq_map[k]) / max(1.0, abs(h_eq_map[k])) for k in h_rt),
        },
        "vs_transferred_state_npz": {
            "u_base_max_abs_diff_mm": max(max(abs(u_rt[n][0] - u_tr_map[n][0]), abs(u_rt[n][1] - u_tr_map[n][1])) for n in all_nids),
            "d_base_u11_13_max_abs_diff": max(abs(d_rt[n] - d_base_tr_map[n]) for n in phase_nids),
            "lb_max_abs_diff": max(abs(lb_rt[n] - lb_tr_map[n]) for n in phase_nids),
            "lam_max_abs_diff": max(abs(lam_rt[n] - lam_tr_map[n]) for n in phase_nids),
            "h_gp_max_abs_diff": max(abs(h_rt[k] - h_tr_map[k]) for k in h_rt),
            "h_gp_max_rel_diff": max(abs(h_rt[k] - h_tr_map[k]) / max(1.0, abs(h_tr_map[k])) for k in h_rt),
        },
    }

    uc_rt = pr._u_arr_from_nid_map(mod, u_rt)
    dc_rt = pr._arr_from_nid_map(mod, d_rt)
    lc_rt = pr._arr_from_nid_map(mod, lam_rt)
    lb_rt_arr = pr._arr_from_nid_map(mod, lb_rt)
    hq_rt = np.array([[h_rt[(e, k)] for k in range(1, 5)] for e in mod["q_eids"]], dtype=np.float64)
    ht_rt = np.array([h_rt[(e, 1)] for e in mod["t_eids"]], dtype=np.float64)
    _, _, ru_rt, _, _ = g139._assemble_monolithic(mod, uc_rt, dc_rt, lc_rt, lb_rt_arr, hq_rt, ht_rt, free_u_dofs, p_idx, include_kdu=True)
    rp_nid = int(r_nsets["N_RP"][0])
    rf_dict_rt = {n: (0.0, 0.0) for n in all_nids}
    for n in r_nsets["N_LOWER_HOLE"]:
        idx = nid_to_idx[n]
        rf_dict_rt[n] = (float(ru_rt[2 * idx]), float(ru_rt[2 * idx + 1]))
    rf2_upper_sum = sum(float(ru_rt[2 * nid_to_idx[n] + 1]) for n in r_nsets["N_UPPER_HOLE"])
    for n in r_nsets["N_UPPER_HOLE"]:
        rf_dict_rt[n] = (float(ru_rt[2 * nid_to_idx[n]]), 0.0)
    rf_dict_rt[rp_nid] = (0.0, rf2_upper_sum)

    aud_rt = rq.compact_7res(p_n2.sl.audit_full_geometry_case3_increment(
        r_nodes, r_quads, r_tris, r_nsets, PROPS_MAT,
        {n: list(u_rt[n]) for n in all_nids}, rf_dict_rt, d_rt, lam_rt, h_rt, lb_rt, ub_rt, d_prev_by_nid=lb_rt, pen_c=1.0,
    ))
    rf2_rt = float(rf_dict_rt[rp_nid][1])
    rf2_err_pct = 100.0 * (rf2_rt - donor["rf2_kN"]) / donor["rf2_kN"]
    e_eq_rt = p_n2._compute_energy_direct(r_nodes, r_quads, r_tris, u_rt, d_rt, lb_rt, lam_rt, h_rt, PROPS_MAT)

    d_phase_set = set(int(n) for n in d_d_map)
    shared_orig_nids = sorted(n for n in phase_nids if n in d_phase_set)
    new_desc_nids = sorted(n for n in phase_nids if n not in d_phase_set)
    orig_lb_diffs = [lb_rt[n] - d_d_map[n] for n in shared_orig_nids]
    orig_abs_max = float(max(abs(x) for x in orig_lb_diffs))
    orig_modified_gt_1e13 = [int(n) for n in shared_orig_nids if abs(lb_rt[n] - d_d_map[n]) > 1e-13]

    d_elems_by_conn = {}
    for dct in (d_quads, d_tris):
        for eid, conn in dct.items():
            d_elems_by_conn[tuple(int(x) for x in conn)] = int(eid)
    unchanged_eids = []
    changed_quads = {}
    changed_tris = {}
    for eid, conn in r_quads.items():
        tc = tuple(int(x) for x in conn)
        if tc in d_elems_by_conn and all(abs(r_nodes[n][0] - d_nodes[n][0]) == 0.0 and abs(r_nodes[n][1] - d_nodes[n][1]) == 0.0 for n in tc):
            unchanged_eids.append(int(eid))
        else:
            changed_quads[int(eid)] = conn
    for eid, conn in r_tris.items():
        tc = tuple(int(x) for x in conn)
        if tc in d_elems_by_conn and all(abs(r_nodes[n][0] - d_nodes[n][0]) == 0.0 and abs(r_nodes[n][1] - d_nodes[n][1]) == 0.0 for n in tc):
            unchanged_eids.append(int(eid))
        else:
            changed_tris[int(eid)] = conn

    unchanged_node_max_diff = float(max(
        (abs(lb_rt[n] - d_d_map[n]) for eid in unchanged_eids for n in (r_quads.get(eid) or r_tris[eid])),
        default=0.0,
    ))

    # QA15 dense templates (strictly denser than remesher)
    bary_t3_dense = []
    n_t = 25
    for i in range(n_t + 1):
        for j in range(n_t + 1 - i):
            k = n_t - i - j
            bary_t3_dense.append(("interior" if (i > 0 and j > 0 and k > 0) else "edge_or_vertex", (i / float(n_t), j / float(n_t), k / float(n_t))))
    for t in np.linspace(0.0, 1.0, 51):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            w = [0.0, 0.0, 0.0]
            w[a] = float(1.0 - t)
            w[b] = float(t)
            bary_t3_dense.append(("edge", tuple(w)))
    for eps in (1e-6, 1e-5, 1e-4, 5e-4, 1e-3, 5e-3, 1e-2):
        for a in range(3):
            for b in range(3):
                if a != b:
                    w = [0.0, 0.0, 0.0]
                    w[a] = 1.0 - eps
                    w[b] = eps
                    bary_t3_dense.append(("near_vertex", tuple(w)))
    bmat_t3 = np.array([w for _, w in bary_t3_dense], dtype=np.float64)
    cats_t3 = [c for c, _ in bary_t3_dense]

    bary_q4_dense = []
    cats_q4 = []
    q_pts = np.linspace(-1.0, 1.0, 25)
    for u in q_pts:
        for v in q_pts:
            bary_q4_dense.append((
                0.25 * (1.0 - u) * (1.0 - v),
                0.25 * (1.0 + u) * (1.0 - v),
                0.25 * (1.0 + u) * (1.0 + v),
                0.25 * (1.0 - u) * (1.0 + v),
            ))
            cats_q4.append("edge_or_vertex" if (abs(abs(u) - 1.0) < 1e-12 or abs(abs(v) - 1.0) < 1e-12) else "interior")
    for eps in (1e-6, 1e-5, 1e-4, 1e-3, 1e-2):
        for sg_u in (-1.0, 1.0):
            for sg_v in (-1.0, 1.0):
                for du, dv in ((eps, 0.0), (0.0, eps), (eps, eps)):
                    u = sg_u - math.copysign(du, sg_u)
                    v = sg_v - math.copysign(dv, sg_v)
                    bary_q4_dense.append((
                        0.25 * (1.0 - u) * (1.0 - v),
                        0.25 * (1.0 + u) * (1.0 - v),
                        0.25 * (1.0 + u) * (1.0 + v),
                        0.25 * (1.0 - u) * (1.0 + v),
                    ))
                    cats_q4.append("near_vertex")
    bmat_q4 = np.array(bary_q4_dense, dtype=np.float64)

    s_pts = []
    s_lb_vals = []
    s_meta = []
    for eid, conn in sorted(changed_tris.items()):
        xy = np.array([r_nodes[int(n)] for n in conn], dtype=np.float64)
        lbs = np.array([lb_rt[int(n)] for n in conn], dtype=np.float64)
        has_cap = any(lb_rt[int(n)] >= 1.0 - 1e-12 for n in conn)
        is_trans = any(int(n) in d_phase_set for n in conn)
        pts = bmat_t3 @ xy
        vals = bmat_t3 @ lbs
        s_pts.append(pts)
        s_lb_vals.append(vals)
        for p, c in zip(pts, cats_t3):
            s_meta.append((eid, float(p[0]), float(p[1]), c, has_cap, is_trans, "T3"))

    for eid, conn in sorted(changed_quads.items()):
        xy = np.array([r_nodes[int(n)] for n in conn], dtype=np.float64)
        lbs = np.array([lb_rt[int(n)] for n in conn], dtype=np.float64)
        has_cap = any(lb_rt[int(n)] >= 1.0 - 1e-12 for n in conn)
        pts = bmat_q4 @ xy
        vals = bmat_q4 @ lbs
        s_pts.append(pts)
        s_lb_vals.append(vals)
        for p, c in zip(pts, cats_q4):
            s_meta.append((eid, float(p[0]), float(p[1]), c, has_cap, False, "Q4"))

    all_s_pts = np.vstack(s_pts)
    all_s_lb = np.concatenate(s_lb_vals)
    d_donor_dense, ok_dense, max_out_margin = eval_exact_containing_fe(d_nodes, d_quads, d_tris, d_d_map, all_s_pts)
    assert bool(np.all(ok_dense)), "Dense evaluation had %d out-of-domain points (max_out=%g)" % (int(np.sum(~ok_dense)), max_out_margin)
    d_donor_dense = np.clip(d_donor_dense, 0.0, 1.0)
    diffs = all_s_lb - d_donor_dense
    worst_idx = int(np.argmin(diffs))
    w_meta = s_meta[worst_idx]
    violations_1e7 = int(np.sum(diffs < -1.0e-7))

    cat_mins = {}
    for cat in ("near_vertex", "edge", "edge_or_vertex", "interior"):
        idxs = [i for i, m in enumerate(s_meta) if m[3] == cat]
        if idxs:
            k = idxs[int(np.argmin(diffs[idxs]))]
            cat_mins[cat] = {"count": len(idxs), "min_diff": float(diffs[k]), "eid": int(s_meta[k][0]), "xy_mm": [s_meta[k][1], s_meta[k][2]]}
    cap_idxs = [i for i, m in enumerate(s_meta) if m[4]]
    trans_idxs = [i for i, m in enumerate(s_meta) if m[5]]
    capped_min = float(np.min(diffs[cap_idxs])) if cap_idxs else None
    trans_min = float(np.min(diffs[trans_idxs])) if trans_idxs else None

    d_vsets = {frozenset(c) for dct in (d_quads, d_tris) for c in dct.values()}
    r_all_elems = {**r_quads, **r_tris}
    new_eids = [eid for eid, c in sorted(r_all_elems.items()) if frozenset(c) not in d_vsets]
    core_pts_r = np.array([r_nodes[n] for n in phase_nids if lb_rt[n] >= 0.5], dtype=np.float64)
    halo_eids = []
    halo_ratios = []
    halo_gt_0p5 = []
    for eid in new_eids:
        pts = [r_nodes[n] for n in r_all_elems[eid]]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if float(np.min((core_pts_r[:, 0] - cx) ** 2 + (core_pts_r[:, 1] - cy) ** 2)) <= 9.0:
            hr = math.sqrt(element_area(pts)) / L0_MM
            halo_eids.append(int(eid))
            halo_ratios.append(hr)
            if hr > 0.5:
                halo_gt_0p5.append((int(eid), cx, cy, hr))

    out = {
        "schema": "PKG312_N3_EARLY_R1_PREFLIGHT_QA15_16_17_AUDIT_V1",
        "immutable_hashes_verified": observed_hashes,
        "QA15_dense_serialized_lower_bound": {
            "evaluator": "eval_exact_containing_fe (strict minimum reference outside-margin)",
            "legacy_loose_eval_diagnostic_note": "Legacy _eval_fe_field_at_points used first-match tolerance out<=1e-5 (Q4) / min_l>=-1e-6 (T3), causing 95 apparent neighbor-extrapolation artifacts down to -1.264e-6 near shared vertices such as eid 11595 (true containing donor 11085 diff=+2.220e-15).",
            "changed_elements_checked": len(changed_tris) + len(changed_quads),
            "changed_tris_checked": len(changed_tris),
            "changed_quads_checked": len(changed_quads),
            "unchanged_elements_skipped_in_changed_loop": len(unchanged_eids),
            "dense_samples_total": int(len(all_s_pts)),
            "all_points_inside_donor_domain": bool(np.all(ok_dense)),
            "max_donor_outside_margin": max_out_margin,
            "violations_below_minus_1e7": violations_1e7,
            "worst_diff": float(diffs[worst_idx]),
            "worst_element_id": int(w_meta[0]),
            "worst_element_type": w_meta[6],
            "worst_category": w_meta[3],
            "worst_xy_mm": [w_meta[1], w_meta[2]],
            "capped_node_elements_samples": len(cap_idxs),
            "capped_node_elements_min_diff": capped_min,
            "transition_triangle_samples": len(trans_idxs),
            "transition_triangle_min_diff": trans_min,
            "category_minima": cat_mins,
            "passed": (violations_1e7 == 0 and bool(np.all(ok_dense))),
        },
        "QA16_original_donor_preservation": {
            "shared_original_phase_nodes": len(shared_orig_nids),
            "new_descendant_phase_nodes": len(new_desc_nids),
            "original_donor_nodal_lb_max_abs_diff": orig_abs_max,
            "original_donor_nodal_lb_min_signed_diff": float(min(orig_lb_diffs)),
            "original_donor_nodal_lb_max_signed_diff": float(max(orig_lb_diffs)),
            "original_nodes_modified_gt_1e13": orig_modified_gt_1e13,
            "unchanged_original_elements_count": len(unchanged_eids),
            "unchanged_elements_nodal_lb_max_abs_diff": unchanged_node_max_diff,
            "donor_fallback_triggered_on_n3_early_r1": (len(orig_modified_gt_1e13) > 0),
            "passed": (len(orig_modified_gt_1e13) == 0 and orig_abs_max <= 1e-13 and unchanged_node_max_diff <= 1e-13),
        },
        "QA17_serialized_deck_roundtrip_and_7res": {
            "inp_element_counts_by_abaqus_type": elem_counts_by_type,
            "physical_elements": len(r_quads) + len(r_tris),
            "physical_gps": len(h_rt),
            "roundtrip_field_errors": rt_errors,
            "reconstructed_7_residuals": aud_rt,
            "reconstructed_hold_rf2_kN": rf2_rt,
            "reconstructed_force_continuity_pct_vs_donor": rf2_err_pct,
            "reconstructed_energies_kNmm": e_eq_rt,
            "passed": (
                abs(rf2_err_pct) <= 5.0
                and aud_rt["max_free_mech_residual_kN"] <= 1e-7
                and aud_rt["stationarity_inf_kNmm"] <= 1e-6
                and aud_rt["phi_inf_kNmm"] <= 1e-6
                and rt_errors["vs_equilibrium_checkpoint"]["u_base_max_abs_diff_mm"] <= 1e-14
                and rt_errors["vs_equilibrium_checkpoint"]["d_base_u11_13_max_abs_diff"] <= 1e-14
                and rt_errors["vs_equilibrium_checkpoint"]["lb_max_abs_diff"] <= 1e-14
                and rt_errors["vs_equilibrium_checkpoint"]["h_gp_max_rel_diff"] <= 1e-14
            ),
        },
        "QA19_early_halo_resolution_distribution": {
            "new_3mm_halo_elements": len(halo_eids),
            "h_over_l0_min": float(min(halo_ratios)),
            "h_over_l0_median": float(np.median(halo_ratios)),
            "h_over_l0_max": float(max(halo_ratios)),
            "elements_exceeding_0p5_count": len(halo_gt_0p5),
            "elements_exceeding_0p5_pct": (100.0 * len(halo_gt_0p5) / len(halo_eids)) if halo_eids else 0.0,
            "gt_0p5_centroid_x_range_mm": [min(x[1] for x in halo_gt_0p5), max(x[1] for x in halo_gt_0p5)] if halo_gt_0p5 else None,
            "gt_0p5_centroid_y_range_mm": [min(x[2] for x in halo_gt_0p5), max(x[2] for x in halo_gt_0p5)] if halo_gt_0p5 else None,
            "gt_0p5_worst_examples": [{"eid": x[0], "cx_mm": x[1], "cy_mm": x[2], "h_over_l0": x[3]} for x in sorted(halo_gt_0p5, key=lambda t: -t[3])[:10]],
        },
    }
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)
    print("WROTE:", OUT_JSON)
    print("QA15:", json.dumps(out["QA15_dense_serialized_lower_bound"], indent=2))
    print("QA16_PASSED:", out["QA16_original_donor_preservation"]["passed"])
    print("QA17_PASSED:", out["QA17_serialized_deck_roundtrip_and_7res"]["passed"])
    assert out["QA15_dense_serialized_lower_bound"]["passed"]
    assert out["QA16_original_donor_preservation"]["passed"]
    assert out["QA17_serialized_deck_roundtrip_and_7res"]["passed"]


if __name__ == "__main__":
    main()
