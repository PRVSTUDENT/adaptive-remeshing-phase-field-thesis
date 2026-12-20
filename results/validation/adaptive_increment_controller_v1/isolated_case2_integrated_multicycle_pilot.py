#!/usr/bin/env python3
"""Integrated Case 2 earlier-load multi-cycle forward propagation pilot & Cycle-1 Abaqus package.

Per HND-017 Item (3):
  1. Track A (Causal Abaqus 1429595.mmaster02 Step-1 Inc-190 prefix, t=0.3800,
     u2=0.005501 mm, RF2=0.5901 kN, max_d=0.3045 < 0.50):
     - Audits recovered-stress fallback (max_d < 0.50) vs damage-envelope branch
       (max_d >= 0.50), computing an explicit offline ZZ-style recovered Mises stress
       proxy while referencing authentic Case 2 native Abaqus MISESERI (1423235.mmaster02,
       contrast_boundary_ligament_vs_bulk=8.50).
     - Applies 2:1 conforming refinement + circular-hole arc snap-back + hierarchical
       continuum certification + GAP-TG-06 + H := max(H_tr, POS_M) and tests both
       single-pass and coupled fixed-load re-equilibration.
     - Builds isolated EXP_V5_R2 Cycle-1 nonmatching receiver DC + SOLVE packages
       (PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC / PK_C2_C01_EXP5R2_EARLY_U0055_EQ) directly
       from the causal 1429595 Inc-190 transfer state (0 live controller edits, 0 PBS).
  2. Track B (Offline RealStaggeredCase1Backend Closed-Loop Multi-Cycle Pilot):
     - Drives Case 2 from u2=0 -> 0.00550 mm (ZZ_MISES_PROXY, max_d < 0.50) ->
       Cycle-1 remesh + arc snap-back + coupled re-eq (max_d crosses 0.50 into
       DAMAGE_ENVELOPE regime) -> load advance -> Cycle-2 remesh (allowed_max_level=2)
       + arc snap-back + coupled re-eq -> continued forward crack propagation toward the
       hole center (0.65, 0.65) r=0.10.
  3. Produces figures/fig_case2_integrated_multicycle_pilot.png and
     CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.{json,md}.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import shutil
import sys
from typing import Any, Dict, List, Optional, Set, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Circle
import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
FIG_DIR = THIS_DIR / "figures"

for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import donor_space_refiner_v2 as refiner  # noqa: E402
import isolated_hole_snapback_and_mitigation as snapmod  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import shared_deck_and_pkg_builder_v2 as sdb  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

_R2P_SPEC = importlib.util.spec_from_file_location("build_exp_v5_r2_c2_pilot", THIS_DIR / "build_exp_v5_r2_c2_pilot.py")
_R2P = importlib.util.module_from_spec(_R2P_SPEC)
assert _R2P_SPEC.loader is not None
_R2P_SPEC.loader.exec_module(_R2P)

EXP_V5_R2_UEL = "f42_mixed_uel_committed_obstacle_exp_v5_r2.for"
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

EV_1429595_DIR = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD"
)
C2_V4_SOLVE_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve"
C2_V4_DC_DIR = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/dc"
F1730_MISESERI_TELEMETRY = REPO_ROOT / "results/validation/f1730_case2_recovery_evidence/f1730_case2_recovery_telemetry.json"

HOLE_CX, HOLE_CY, HOLE_R = 0.65, 0.65, 0.10


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _sha256_lower(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def compute_offline_zz_mises_error_proxy(
    mesh: aic.MeshModel,
    u_disp: Dict[int, Tuple[float, float]],
    d_elem: Optional[Dict[int, float]] = None,
) -> Dict[int, float]:
    """Compute an explicit OFFLINE plane-strain ZZ-style recovered Mises stress error proxy.

    Distinct from native Abaqus *ELEMENT OUTPUT MISESERI: uses superconvergent/area-weighted
    nodal averaging of Cauchy stress (sigma = g(d)*D*eps if d_elem provided else elastic D*eps)
    and integrates ||sigma* - sigma_h||_Mises,L2(elem) / max for normalized adaptive ranking.
    """
    E = osh.E_GPA
    nu = osh.NU
    fac = E / ((1.0 + nu) * (1.0 - 2.0 * nu))
    C = np.array([
        [1.0 - nu, nu, 0.0],
        [nu, 1.0 - nu, 0.0],
        [0.0, 0.0, 0.5 * (1.0 - 2.0 * nu)],
    ]) * fac

    # Accumulate area-weighted nodal stress from element centroid stresses
    nodal_s = {nid: np.zeros(3, dtype=float) for nid in mesh.nodes}
    nodal_w = {nid: 0.0 for nid in mesh.nodes}
    elem_sig: Dict[int, np.ndarray] = {}
    elem_area: Dict[int, float] = {}

    for eid in sorted(list(mesh.quads) + list(mesh.tris)):
        conn = mesh.quads[eid] if eid in mesh.quads else mesh.tris[eid]
        pts = np.array([mesh.nodes[n] for n in conn], dtype=float)
        uv = np.array([u_disp[n] for n in conn], dtype=float)
        if len(conn) == 4:
            # 2x2 Gauss average via central xi=eta=0 shape derivative
            dN_dxi = 0.25 * np.array([[-1, 1, 1, -1], [-1, -1, 1, 1]], dtype=float)
            J = dN_dxi @ pts
            detJ = abs(float(np.linalg.det(J)))
            area = 4.0 * detJ
            dN_dx = np.linalg.solve(J, dN_dxi)
            B = np.zeros((3, 8), dtype=float)
            for a in range(4):
                B[0, 2 * a] = dN_dx[0, a]
                B[1, 2 * a + 1] = dN_dx[1, a]
                B[2, 2 * a] = dN_dx[1, a]
                B[2, 2 * a + 1] = dN_dx[0, a]
            ue = uv.reshape(-1)
        else:
            x1, y1 = pts[0]
            x2, y2 = pts[1]
            x3, y3 = pts[2]
            twiceA = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
            area = 0.5 * abs(twiceA)
            b = np.array([y2 - y3, y3 - y1, y1 - y2], dtype=float) / twiceA
            c = np.array([x3 - x2, x1 - x3, x2 - x1], dtype=float) / twiceA
            B = np.zeros((3, 6), dtype=float)
            for a in range(3):
                B[0, 2 * a] = b[a]
                B[1, 2 * a + 1] = c[a]
                B[2, 2 * a] = c[a]
                B[2, 2 * a + 1] = b[a]
            ue = uv.reshape(-1)
        eps = B @ ue
        deg = 1.0 if d_elem is None else ((1.0 - float(d_elem.get(eid, 0.0))) ** 2 + osh.K_RES)
        sig = deg * (C @ eps)
        elem_sig[eid] = sig
        elem_area[eid] = max(area, 1e-14)
        for n in conn:
            nodal_s[n] += area * sig
            nodal_w[n] += area

    nodal_rec = {n: nodal_s[n] / max(nodal_w[n], 1e-14) for n in mesh.nodes}
    err_by_eid: Dict[int, float] = {}
    for eid in elem_sig:
        conn = mesh.quads[eid] if eid in mesh.quads else mesh.tris[eid]
        sig_h = elem_sig[eid]
        sig_star = np.mean([nodal_rec[n] for n in conn], axis=0)
        ds = sig_star - sig_h
        # Out-of-plane zz for plane strain: nu*(s_xx + s_yy)
        ds_zz = nu * (ds[0] + ds[1])
        mises_err = math.sqrt(
            0.5 * ((ds[0] - ds[1]) ** 2 + (ds[1] - ds_zz) ** 2 + (ds_zz - ds[0]) ** 2 + 6.0 * (ds[2] ** 2))
        )
        # Element energy-density scaled error sqrt(A) * ||sigma* - sigma_h||_Mises
        err_by_eid[eid] = float(mises_err * math.sqrt(elem_area[eid]))
    return err_by_eid


def load_causal_1429595_inc190(inp_path: Path, ev_dir: Path) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    """Extract strictly causal Step-1 Inc-190 (t=0.3800, u2=0.005501 mm) from 1429595."""
    mesh_raw = sixg.parse_case1_inp_mesh(inp_path)
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dummy_offset = 2 * nphys

    dat_incs = sixg.g0a.parse_dat_increments(ev_dir / "PK_C2_C00_EXP5R2_DONOR_V4_EQ.dat")
    dat_190 = dat_incs[(1, 190)]
    dat_u = {int(nid): (float(vals[0]), float(vals[1])) for nid, vals in dat_190["phys"].items()}
    d_node = {int(nid): max(0.0, min(1.0, float(dat_190["phys"][nid][2]))) for nid in sorted(mesh_raw["nodes"])}
    u2_mm = float(dat_190["rp"]["u2"])
    dat_rp_rf2 = float(dat_190["rp"]["rf2"])

    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    fr190 = odb["steps"][0]["frames"][190]
    assert int(fr190["increment"]) == 190
    gp_h: Dict[Tuple[int, int], float] = {}
    for row in fr190["sdvs"]["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_h[(eid, 1)] = val
    assert len(gp_h) == 4 * len(mesh_raw["quads"]) + len(mesh_raw["tris"])

    d_elem: Dict[int, float] = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"],
        quads=mesh_raw["quads"],
        tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]),
        n_bottom=set(mesh_raw["n_bottom"]),
        n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={},
        hanging_ties=[],
        slit_y=0.50,
        slit_a0=0.50,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u,
        d_nodal=d_node,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    K_donor = sixg.assemble_mixed_mech_K_sparse(mesh_raw, d_elem_by_eid=d_elem)
    nn = len(mesh_raw["nodes"])
    u_vec = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2) in dat_u.items():
        u_vec[2 * (nid - 1)] = u1
        u_vec[2 * (nid - 1) + 1] = u2
    f_donor = K_donor @ u_vec
    rf2_top_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))

    donor_state = aic.CommittedState(
        ext_step=190,
        remesh_cycle=0,
        u_ext_mm=u2_mm,
        u_disp=dat_u,
        d_node=d_node,
        d_elem=d_elem,
        gp_h=gp_h,
        d_lb=dict(d_node),
        d_ub={nid: 1.0 for nid in d_node},
        rf2_kN=rf2_top_discrete,
        rf2_top_kN=rf2_top_discrete,
        rf2_bot_kN=rf2_bot_discrete,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model,
        cumulative_internal_incs=190,
        cumulative_internal_iters=0,
        cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429595.mmaster02",
        "causal_prefix_step": 1,
        "causal_prefix_inc": 190,
        "causal_prefix_t": float(fr190["frame_value"]),
        "held_out_future_t_range": [0.382, 1.0],
        "source_inp": str(inp_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "source_inp_sha256": _sha256_upper(inp_path),
        "odb_extract_sha256": _sha256_upper(ev_dir / "odb_extract.json.gz"),
        "dat_sha256": _sha256_upper(ev_dir / "PK_C2_C00_EXP5R2_DONOR_V4_EQ.dat"),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rp_rf2,
        "discrete_rf2_top_kN": rf2_top_discrete,
        "discrete_rf2_bot_kN": rf2_bot_discrete,
        "donor_max_d": float(max(d_node.values())),
        "donor_max_H": float(max(gp_h.values())),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
    }
    return donor_state, meta


def select_driver_marked_eids(
    state: aic.CommittedState,
    *,
    allowed_max_level: int,
    zz_top_frac: float = 0.04,
) -> Tuple[Set[int], str, Dict[str, Any]]:
    """Explicit F1852 branch selector:
    - max_d < 0.50: RECOVERED_STRESS_FALLBACK (offline ZZ Mises proxy top fraction + active tip)
    - max_d >= 0.50: DAMAGE_ENVELOPE (d_thresh=0.15, h_frac_thresh=0.10, halo_rings=1)
    """
    max_d = float(max(state.d_node.values()))
    if max_d < aic.F1852_DAMAGE_TRIGGER_MAX_D:
        branch = "RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY"
        zz_err = compute_offline_zz_mises_error_proxy(state.mesh, state.u_disp, state.d_elem)
        eligible = [
            eid for eid, val in zz_err.items()
            if state.mesh.elem_levels.get(eid, 0) < allowed_max_level
        ]
        eligible.sort(key=lambda e: zz_err[e], reverse=True)
        k_top = max(20, int(round(zz_top_frac * len(eligible))))
        marked = set(eligible[:k_top])
        # Also include tight crack-tip / active process core where d >= 0.12 so Cycle-1 resolves tip cleanly
        for eid in eligible:
            conn = state.mesh.quads.get(eid) or state.mesh.tris[eid]
            if max(state.d_node[n] for n in conn) >= 0.12:
                marked.add(eid)
        info = {
            "branch": branch,
            "max_d_at_eval": max_d,
            "threshold_d": aic.F1852_DAMAGE_TRIGGER_MAX_D,
            "zz_max_proxy": float(max(zz_err.values())),
            "zz_median_proxy": float(np.median(list(zz_err.values()))),
            "marked_count": len(marked),
        }
        return marked, branch, info

    branch = "DAMAGE_ENVELOPE"
    marked = refiner.select_causal_refinement_eids(
        state.mesh.nodes,
        state.mesh.quads,
        state.mesh.tris,
        state.d_node,
        gp_h_by_elem=state.gp_h,
        d_thresh=0.15,
        h_frac_thresh=0.10,
        halo_rings=1,
        allowed_max_level=allowed_max_level,
        elem_levels=state.mesh.elem_levels,
    )
    info = {
        "branch": branch,
        "max_d_at_eval": max_d,
        "threshold_d": aic.F1852_DAMAGE_TRIGGER_MAX_D,
        "marked_count": len(marked),
    }
    return marked, branch, info


def _interpolate_nodal_state_nonmatching(
    src_mesh: aic.MeshModel,
    dst_nodes: Dict[int, Tuple[float, float]],
    dst_quads: Dict[int, List[int]],
    dst_tris: Dict[int, List[int]],
    u_src: Dict[int, Tuple[float, float]],
    d_src: Dict[int, float],
    d_lb_src: Dict[int, float],
    *,
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    bin_size: float = 0.01,
    max_preserving: bool = False,
) -> Tuple[Dict[int, Tuple[float, float]], Dict[int, float], Dict[int, float]]:
    """Transfer (u, d, d_lb) between arbitrary nonmatching meshes using same-flank host lookup."""
    src_all = {**src_mesh.quads, **src_mesh.tris}
    bins_u, bboxes_u, bins_l, bboxes_l = cand._build_flank_spatial_index(
        src_mesh.nodes, src_all, slit_y, bin_size
    )
    upper_slit_nids: Set[int] = set()
    for eid, conn in list(dst_quads.items()) + list(dst_tris.items()):
        cy = sum(dst_nodes[n][1] for n in conn) / float(len(conn))
        cx = sum(dst_nodes[n][0] for n in conn) / float(len(conn))
        if cx <= slit_a0 + 1e-5 and cy >= slit_y - 1e-7:
            for n in conn:
                if dst_nodes[n][1] >= slit_y - 1e-9:
                    upper_slit_nids.add(n)

    # Map each destination node to an incident element connectivity for slit-flank disambiguation
    nid_rep_conn: Dict[int, List[int]] = {}
    # Flank ownership of on-slit destination nodes from incident element centroids
    # (needed for duplicated slit-flank nodes: y==slit_y alone cannot distinguish upper/lower)
    nid_side_counts: Dict[int, List[int]] = {}
    for conn in list(dst_quads.values()) + list(dst_tris.values()):
        cy = sum(dst_nodes[n][1] for n in conn) / float(len(conn))
        up = 1 if cy >= slit_y - 1e-7 else 0
        for n in conn:
            if n not in nid_rep_conn:
                nid_rep_conn[n] = conn
            cnt = nid_side_counts.setdefault(n, [0, 0])
            cnt[0 if up else 1] += 1
    nid_side_override: Dict[int, Optional[str]] = {}
    for n, cnt in nid_side_counts.items():
        if cnt[0] > 0 and cnt[1] == 0:
            nid_side_override[n] = "U"
        elif cnt[1] > 0 and cnt[0] == 0:
            nid_side_override[n] = "L"
        else:
            nid_side_override[n] = None

    u_dst: Dict[int, Tuple[float, float]] = {}
    d_dst: Dict[int, float] = {}
    lb_dst: Dict[int, float] = {}
    for nid, (gx, gy) in dst_nodes.items():
        r_conn = nid_rep_conn[nid]
        on_slit_line = abs(gy - slit_y) <= 1e-7
        r_conn_eff = r_conn if on_slit_line else [nid]
        upper_eff = upper_slit_nids if on_slit_line else set()
        slit_a0_eff = (slit_a0 - 1e-3) if (gx >= slit_a0 - 1e-7 and not on_slit_line) else slit_a0
        side_override = nid_side_override.get(nid) if on_slit_line else None
        _, host_conn, xi, eta, _, _ = cand._locate_host_donor_element(
            nid, 1, gx, gy, r_conn_eff, src_mesh.nodes,
            bins_u, bboxes_u, bins_l, bboxes_l,
            upper_eff, slit_y, slit_a0_eff, bin_size,
            containment_tol=1.0e-5, fallback_containment_tol=0.25,
            side_override=side_override,
        )
        if len(host_conn) == 4:
            xi_c = max(-1.0, min(1.0, float(xi)))
            eta_c = max(-1.0, min(1.0, float(eta)))
            w = cand.quad_nodal_shape_functions(xi_c, eta_c)
        else:
            verts = [src_mesh.nodes[n] for n in host_conn]
            l1, l2, l3, _ = cand.point_in_triangle(verts, gx, gy)
            raw_w = [max(0.0, float(l1)), max(0.0, float(l2)), max(0.0, float(l3))]
            sw = sum(raw_w)
            w = [v / sw for v in raw_w] if sw > 1e-14 else [1.0 / 3.0] * 3
        u1 = sum(w[i] * u_src[host_conn[i]][0] for i in range(len(host_conn)))
        u2 = sum(w[i] * u_src[host_conn[i]][1] for i in range(len(host_conn)))
        dv = max(0.0, min(1.0, sum(w[i] * d_src[host_conn[i]] for i in range(len(host_conn)))))
        if max_preserving:
            dv = max(dv, max(float(d_src[host_conn[i]]) for i in range(len(host_conn))))
        lbv = max(0.0, min(dv, sum(w[i] * d_lb_src[host_conn[i]] for i in range(len(host_conn)))))
        if max_preserving:
            lbv = max(lbv, dv)
        u_dst[nid] = (float(u1), float(u2))
        d_dst[nid] = float(dv)
        lb_dst[nid] = float(lbv)
    return u_dst, d_dst, lb_dst


def transfer_with_snapback_and_posm(
    donor: aic.CommittedState,
    marked: Set[int],
    circles: List[Dict[str, Any]],
    *,
    base_mesh: Optional[aic.MeshModel] = None,
    base_marked_cum: Optional[Set[int]] = None,
) -> Tuple[aic.CommittedState, Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Refine base Level-0 conforming mesh (directly if donor is L0, or cumulatively via M0)
    with circular-hole arc snap-back, then transfer & project (u, d, d_lb, H) from live donor state."""
    ref_base = base_mesh if base_mesh is not None else donor.mesh
    mark_set = base_marked_cum if base_marked_cum is not None else marked
    zero_d = {n: 0.0 for n in ref_base.nodes}
    zero_u = {n: (0.0, 0.0) for n in ref_base.nodes}
    zero_h = {
        (eid, k): 0.0
        for eid, conn in list(ref_base.quads.items()) + list(ref_base.tris.items())
        for k in range(1, (4 if len(conn) == 4 else 1) + 1)
    }

    if base_mesh is None and all(lv == 0 for lv in donor.mesh.elem_levels.values()):
        ref_out = refiner.refine_donor_space_conforming_2to1(
            donor.mesh.nodes, donor.mesh.quads, donor.mesh.tris, mark_set,
            donor.d_node, donor.u_disp, donor.d_lb, donor.gp_h,
            top_nids=donor.mesh.n_top, bottom_nids=donor.mesh.n_bottom, pin_nids=donor.mesh.n_pin,
            elem_levels=donor.mesh.elem_levels, slit_y=0.50, slit_a0=0.50,
        )
        arc_info = snapmod.apply_arc_snapback_on_ref_out(
            ref_out, donor.mesh.nodes, donor.mesh.quads, donor.mesh.tris, circles
        )
        ref_snapped = arc_info["ref_out"]
        cert = refiner.certify_hierarchical_continuum_preservation(
            donor.mesh.nodes, donor.mesh.quads, donor.mesh.tris, donor.d_node, ref_snapped, tol=aic.TOL_IRREV
        )
        u_init = ref_snapped["u_by_nid"]
        d_init = ref_snapped["d_by_nid"]
        lb_init = ref_snapped["lb_by_nid"]
    else:
        # Cumulative 2:1 conforming refinement from base M0 -> M_k, then causal state transfer from live M_{k-1}
        ref_out = refiner.refine_donor_space_conforming_2to1(
            ref_base.nodes, ref_base.quads, ref_base.tris, mark_set,
            zero_d, zero_u, zero_d, zero_h,
            top_nids=ref_base.n_top, bottom_nids=ref_base.n_bottom, pin_nids=ref_base.n_pin,
            elem_levels=ref_base.elem_levels, slit_y=0.50, slit_a0=0.50,
        )
        arc_info = snapmod.apply_arc_snapback_on_ref_out(
            ref_out, ref_base.nodes, ref_base.quads, ref_base.tris, circles
        )
        ref_snapped = arc_info["ref_out"]
        u_init, d_init, lb_init = _interpolate_nodal_state_nonmatching(
            donor.mesh, ref_snapped["nodes"], ref_snapped["quads"], ref_snapped["tris"],
            donor.u_disp, donor.d_node, donor.d_lb, slit_y=0.50, slit_a0=0.50,
        )
        cert = refiner.certify_hierarchical_continuum_preservation(
            ref_base.nodes, ref_base.quads, ref_base.tris, zero_d, ref_snapped, tol=aic.TOL_IRREV
        )

    r_mesh = aic.MeshModel(
        nodes=ref_snapped["nodes"],
        quads=ref_snapped["quads"],
        tris=ref_snapped["tris"],
        n_top=set(ref_snapped["top_nids"]),
        n_bottom=set(ref_snapped["bottom_nids"]),
        n_pin=set(ref_snapped["pin_nids"]),
        elem_levels=ref_snapped["elem_levels"],
        parent_map=ref_snapped["parent_map"],
        hanging_ties=[tuple(t) for t in ref_snapped.get("hanging_ties", [])],
        slit_y=0.50,
        slit_a0=0.50,
    )
    tr = aic.CommittedState(
        ext_step=donor.ext_step,
        remesh_cycle=donor.remesh_cycle + 1,
        u_ext_mm=donor.u_ext_mm,
        u_disp=u_init,
        d_node=d_init,
        d_elem={
            eid: sum(d_init[n] for n in (r_mesh.quads.get(eid) or r_mesh.tris[eid]))
            / (4.0 if eid in r_mesh.quads else 3.0)
            for eid in list(r_mesh.quads) + list(r_mesh.tris)
        },
        gp_h=ref_snapped["gp_h_by_elem"],
        d_lb=lb_init,
        d_ub={nid: 1.0 for nid in r_mesh.nodes},
        rf2_kN=donor.rf2_kN,
        rf2_top_kN=donor.rf2_top_kN,
        rf2_bot_kN=donor.rf2_bot_kN,
        e_elastic_kNmm=donor.e_elastic_kNmm,
        e_fracture_kNmm=donor.e_fracture_kNmm,
        mesh=r_mesh,
        cumulative_internal_incs=donor.cumulative_internal_incs,
        cumulative_internal_iters=donor.cumulative_internal_iters,
        cumulative_internal_cutbacks=donor.cumulative_internal_cutbacks,
    )
    tr_mech = cand.transfer_and_project_receiver_state(
        donor_mesh=itd2._mesh_to_transfer_dict(donor.mesh),
        donor_history_dict=donor.gp_h,
        receiver_mesh=itd2._mesh_to_transfer_dict(r_mesh),
        receiver_u_nodal=tr.u_disp,
        receiver_d_nodal=tr.d_node,
        limiter_mode="convex_clamp",
        slit_y=0.50,
        slit_a0=0.50,
        bin_size=0.01,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    tr.gp_h = dict(tr_mech["consistent_history_dict"])
    return tr, arc_info, cert, tr_mech


def build_cycle1_abaqus_package(
    tr_state: aic.CommittedState,
    donor_meta: Dict[str, Any],
    arc_info: Dict[str, Any],
    cert: Dict[str, Any],
    tr_mech: Dict[str, Any],
) -> Dict[str, Any]:
    """Build isolated EXP_V5_R2 Cycle-1 nonmatching receiver DC + SOLVE packages."""
    pkg_root = PKG_BASE / "P1_case2_c01_exp5_r2_early_u0055_entryq"
    deck_name = "PK_C2_C01_EXP5R2_EARLY_U0055.inp"
    u2_hold = float(tr_state.u_ext_mm)
    u2_adv = 0.008500
    campaign_id = "CROSSBENCH_EXP_V5_R2_P1_CASE2_C01_EARLY_U0055"
    hypothesis = (
        f"Cycle-1 nonmatching receiver built from causal 1429595.mmaster02 Inc-190 "
        f"(t=0.3800, u2={u2_hold:.6f} mm, max_d={donor_meta['donor_max_d']:.4f} < 0.50): "
        "conforming 2:1 refinement + circular-hole arc snap-back + GAP-TG-06 + H:=max(H_tr,POS_M), "
        "holding at u2=0.005501 mm (10 incs, LINE SEARCH=4) then monotonic *STATIC Step-2 advance to 0.008500 mm."
    )

    stages_spec = {
        "dc": {
            "trust_const": "LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_DC_CONTRACT_ID",
            "contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC_MANIFEST.json",
            "batch_name": "M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C01_EARLY_U0055_DC",
            "job_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC",
            "pbs": "submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_dc",
            "attempt_id": "pk_c2_c01_exp5r2_early_u0055_eq_dc-0001",
            "auth_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_EARLY_U0055_EQ_DC-0001",
            "attempt_prefix": "pk_c2_c01_exp5r2_early_u0055_eq_dc_",
            "walltime_hours": 1,
            "stage_kind": "HOLD_DATACHECK",
            "ssh_guard_var": "$isLaneBC2C01EarlyU0055DcUpload",
        },
        "solve": {
            "trust_const": "LANE_B_P1_CASE2_C01_EARLY_U0055_R2_ENTRYQ_SOLVE_CONTRACT_ID",
            "contract_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ_EXACT_BINDING_V1",
            "manifest_name": "M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ_MANIFEST.json",
            "batch_name": "M1_PK_C2_C01_EXP5R2_EARLY_U0055_EQ",
            "operation_id": "CROSSBENCH_EXP_V5_R2_P1_C2_C01_EARLY_U0055_SOLVE",
            "job_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ",
            "pbs": "submit_PK_C2_C01_EXP5R2_EARLY_U0055_EQ.pbs",
            "run_dir": "/scratchtemp/pr21vyci/runs/mode1_c2_c01_exp5r2_early_u0055_entryq_solve",
            "attempt_id": "pk_c2_c01_exp5r2_early_u0055_eq-0001",
            "auth_id": "PK_C2_C01_EXP5R2_EARLY_U0055_EQ-AUTH-0001",
            "reservation_id": "RES-PK_C2_C01_EXP5R2_EARLY_U0055_EQ-0001",
            "attempt_prefix": "pk_c2_c01_exp5r2_early_u0055_eq_",
            "walltime_hours": 4,
            "stage_kind": "NONMATCHING_TRANSFER_SOLVE",
            "ssh_guard_var": "$isLaneBC2C01EarlyU0055SolveUpload",
        },
    }

    r2_uel_src = C2_V4_DC_DIR / EXP_V5_R2_UEL
    assert r2_uel_src.is_file() and _sha256_upper(r2_uel_src) == EXP_V5_R2_UEL_SHA

    # Build canonical 3-layer deck once, then adapt Step-1-Hold / Step-2-Advance for EXP_V5_R2 monotonic *STATIC
    tmp_deck = pkg_root / "dc" / deck_name
    dstats = sdb.write_3layer_exp_v5_deck(
        tmp_deck,
        tr_state.mesh.nodes,
        tr_state.mesh.quads,
        tr_state.mesh.tris,
        bottom_nids=sorted(tr_state.mesh.n_bottom),
        top_nids=sorted(tr_state.mesh.n_top),
        pin_nid=min(tr_state.mesh.n_pin),
        rp_coords=(0.5, 1.0),
        l0_mm=osh.L0,
        gc_kn_mm=osh.GC,
        e_gpa=osh.E_GPA,
        nu=osh.NU,
        k_res=osh.K_RES,
        fix_top_u1=True,
        hanging_ties=tr_state.mesh.hanging_ties,
        d_by_nid=tr_state.d_node,
        gp_h_by_elem=tr_state.gp_h,
        step_mode="HOLD_AND_RIKS",
        u2_step1=u2_hold,
        u2_step2=u2_adv,
        job_label="PK_C2_C01_EXP5R2_EARLY_U0055",
        include_nodal_phase_output=True,
        output_freq_step2=2,
    )
    raw_txt = tmp_deck.read_text(encoding="utf-8").replace("\r\n", "\n")
    raw_txt = raw_txt.replace(
        "** Abaqus Input Deck - EXP_V5 (457CBAA0) Shared Method C\n",
        "** Abaqus Input Deck - EXP_V5_R2 (C1 Regime B, 3DCE168B) Shared Method C\n",
        1,
    )
    raw_txt = raw_txt.replace(
        "*HEADING\nEXP_V5 Method C PK_C2_C01_EXP5R2_EARLY_U0055\n",
        "*HEADING\nEXP_V5_R2 Method C PK_C2_C01_EXP5R2_EARLY_U0055\n",
        1,
    )
    old_steps = raw_txt[raw_txt.index("*AMPLITUDE, NAME=CONST_HOLD\n"):]
    new_steps = "\n".join([
        "*AMPLITUDE, NAME=CONST_HOLD",
        "0.0, 1.0, 1.0, 1.0",
        "*STEP, NAME=Step-1-Hold, NLGEOM=NO, INC=200",
        "*STATIC",
        "0.1, 1.0, 1.0e-9, 0.1",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        "4",
        "*BOUNDARY",
        "N_BOTTOM, 2, 2, 0.0",
        "N_PIN, 1, 1, 0.0",
        "N_TOP, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "*BOUNDARY, AMPLITUDE=CONST_HOLD",
        f"N_RP, 2, 2, {u2_hold:.6f}",
        "*RESTART, WRITE, FREQUENCY=1",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*NODE PRINT, FREQ=5, NSET=N_PHYS",
        "U1, U2, U3",
        "*END STEP",
        "*STEP, NAME=Step-2-Advance, NLGEOM=NO, INC=1000",
        "*STATIC",
        "0.005, 1.0, 1.0e-10, 0.005",
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "20, 20, 25, 35, 30, 4, 50, 10",
        "*CONTROLS, PARAMETERS=LINE SEARCH",
        "4",
        "*BOUNDARY, OP=MOD",
        f"N_RP, 2, 2, {u2_adv:.6f}",
        "*RESTART, WRITE, FREQUENCY=5",
        "*OUTPUT, FIELD, FREQUENCY=2",
        "*NODE OUTPUT, NSET=N_RP",
        "U, RF",
        "*NODE OUTPUT, NSET=N_BOTTOM",
        "RF",
        "*NODE OUTPUT, NSET=N_PHYS",
        "U, UR",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U2, RF2",
        "*END STEP",
        "",
    ])
    deck_txt = raw_txt[:raw_txt.index("*AMPLITUDE, NAME=CONST_HOLD\n")] + new_steps

    a6mod = sdb._load_a6_module()
    nn = len(tr_state.mesh.nodes)
    nphys = len(tr_state.mesh.quads) + len(tr_state.mesh.tris)
    bounds = [(nid, float(tr_state.d_lb.get(nid, 0.0)), 1.0) for nid in range(1, nn + 1)]
    elems = []
    for eid in range(1, nphys + 1):
        if eid in tr_state.mesh.quads:
            elems.append((eid, 1, 4, [int(x) for x in tr_state.mesh.quads[eid]]))
        else:
            elems.append((eid, 3, 3, [int(x) for x in tr_state.mesh.tris[eid]]))
    ih2, ih3 = a6mod.obst_digests(nn, bounds, elems)
    conn_bytes = "\n".join(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems).encode("ascii")
    mesh_sha = hashlib.sha256(conn_bytes).hexdigest().upper()
    d_lb_digest = a6mod.hex16(ih2)
    conn_digest = a6mod.hex16(ih3)
    ob_lines = [
        "A6OBSTACLE v1",
        f"uel_anchor={EXP_V5_R2_ANCHOR_SHA}",
        f"nphys={nphys}",
        f"nnode={nn}",
        f"mesh_sha256={mesh_sha}",
        f"d_lb_digest={d_lb_digest}",
        f"conn_digest={conn_digest}",
        "BEGIND_LB",
    ]
    ob_lines.extend(f"{nid} {vlb:.17g} {vub:.17g}" for nid, vlb, vub in bounds)
    ob_lines.extend(["ENDOFD_LB", "BEGINCONN"])
    ob_lines.extend(f"{eid} {jt} {nl} " + " ".join(str(c) for c in conn) for eid, jt, nl, conn in elems)
    ob_lines.extend(["ENDOFCONN", "ENDOFOBSTACLE"])
    ob_txt = "\n".join(ob_lines) + "\n"

    out_meta: Dict[str, Any] = {}
    src_dc_man = json.loads((C2_V4_DC_DIR / "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_DC_MANIFEST.json").read_text(encoding="utf-8"))
    src_sv_man = json.loads((C2_V4_SOLVE_DIR / "M1_PK_C2_C00_EXP5R2_DONOR_V4_EQ_MANIFEST.json").read_text(encoding="utf-8"))

    for kind in ("dc", "solve"):
        is_dc = kind == "dc"
        sub = stages_spec[kind]
        dst_dir = pkg_root / kind
        dst_dir.mkdir(parents=True, exist_ok=True)
        for fn in ("job_notifications.sh", "n2_execution_guard.py", EXP_V5_R2_UEL):
            shutil.copyfile((C2_V4_DC_DIR if is_dc else C2_V4_SOLVE_DIR) / fn, dst_dir / fn)

        _R2P.write_lf(dst_dir / deck_name, deck_txt)
        deck_sha_low = _sha256_lower(dst_dir / deck_name)
        obst_low, obst_sig_low = _R2P.write_contract_pair(dst_dir, "cb_obstacle_v1", ob_txt)

        spec = {
            "mode": "FRESH",
            "stage": 1 if is_dc else 2,
            "job_kind": "DATACHECK" if is_dc else "SOLVE",
            "job_id": sub["job_id"],
            "operation_id": sub["operation_id"],
            "contract_id": sub["contract_id"],
            "attempt_id": sub["attempt_id"],
            "auth_id": sub["auth_id"],
            "reservation_id": sub["reservation_id"],
            "attempt_prefix": sub["attempt_prefix"],
            "run_dir": sub["run_dir"],
            "pbs": sub["pbs"],
            "walltime_hours": sub["walltime_hours"],
            "deck_filename": deck_name,
            "deck_sha256": deck_sha_low,
            "nphys": nphys,
            "nnode": nn,
            "mesh_sha256": mesh_sha,
        }
        auth_txt = _R2P.build_r2_auth_txt(spec, campaign_id, EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        auth_low, auth_sig = _R2P.write_contract_pair(dst_dir, "cb_attempt_auth_v1", auth_txt)
        exec_txt = _R2P.build_r2_exec_mode_txt(spec, campaign_id, auth_low.upper(), EXP_V5_R2_UEL_SHA, EXP_V5_R2_ANCHOR_SHA)
        exec_low, exec_sig = _R2P.write_contract_pair(dst_dir, "cb_exec_mode_v3", exec_txt)

        pbs_path = dst_dir / sub["pbs"]
        _R2P.write_lf(pbs_path, _R2P.build_r2_pbs(spec, EXP_V5_R2_UEL, EXP_V5_R2_UEL_SHA))
        pbs_low = _sha256_lower(pbs_path)

        files_map = {
            deck_name: deck_sha_low,
            EXP_V5_R2_UEL: EXP_V5_R2_UEL_SHA.lower(),
            "job_notifications.sh": _sha256_lower(dst_dir / "job_notifications.sh"),
            "n2_execution_guard.py": _sha256_lower(dst_dir / "n2_execution_guard.py"),
            sub["pbs"]: pbs_low,
            "cb_exec_mode_v3.txt": exec_low,
            "cb_exec_mode_v3.sha256": exec_sig,
            "cb_attempt_auth_v1.txt": auth_low,
            "cb_attempt_auth_v1.sha256": auth_sig,
            "cb_obstacle_v1.txt": obst_low,
            "cb_obstacle_v1.sha256": obst_sig_low,
        }
        cmd = f'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq {sub["run_dir"]}/{sub["pbs"]}"'
        cmd_sha = hashlib.sha256(cmd.encode("utf-8")).hexdigest().lower()

        man = json.loads(json.dumps(src_dc_man if is_dc else src_sv_man))
        man_path = dst_dir / sub["manifest_name"]
        man_rel_win = man_path.relative_to(REPO_ROOT).as_posix().replace("/", "\\")
        man["campaign_id"] = campaign_id
        man["batch_name"] = sub["batch_name"]
        man["operation_id"] = sub["operation_id"]
        man["g0_qualification_contract"] = sub["contract_id"]
        man["stage_job_name"] = sub["job_id"]
        man["stage_kind"] = sub["stage_kind"]
        man["remote_run_dir"] = sub["run_dir"]
        man["uel_sha256"] = EXP_V5_R2_UEL_SHA
        man["uel_content_anchor_sha256"] = EXP_V5_R2_ANCHOR_SHA
        man["launched_deck_sha256"] = deck_sha_low.upper()
        man["canonical_mesh_sha256"] = mesh_sha
        man["nphys"] = nphys
        man["nnode"] = nn
        man["attempt_id"] = sub["attempt_id"]
        man["auth_id"] = sub["auth_id"]
        man["reservation_id"] = sub["reservation_id"]
        man["purpose"] = hypothesis
        man["remediation_note"] = hypothesis
        man["controller_entrypoint"] = (
            f"powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\hpc\\Invoke-Mode1Execution.ps1 -ManifestPath {man_rel_win}"
        )
        man["deck_stats"] = {
            "n_nodes": nn,
            "n_quads": len(tr_state.mesh.quads),
            "n_tris": len(tr_state.mesh.tris),
            "n_phys": nphys,
            "n_bottom": len(tr_state.mesh.n_bottom),
            "n_top": len(tr_state.mesh.n_top),
            "pin_node": min(tr_state.mesh.n_pin),
            "rp_node": 999999,
            "n_hanging_equations": 3 * len(tr_state.mesh.hanging_ties),
            "inp_sha256": deck_sha_low,
            "restart_read": False,
        }
        man["contract_summary"] = {
            "mode": "FRESH",
            "nnode": nn,
            "nphys": nphys,
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "d_lb_max": float(max(tr_state.d_lb.values())),
            "d_lb_min": float(min(tr_state.d_lb.values())),
            "contract_files": {
                k: files_map[k]
                for k in (
                    "cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                    "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256",
                    "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256",
                )
            },
        }
        man["transfer_provenance"] = {
            "donor_job": donor_meta["source_job_id"],
            "donor_step": donor_meta["causal_prefix_step"],
            "donor_inc": donor_meta["causal_prefix_inc"],
            "donor_t": donor_meta["causal_prefix_t"],
            "donor_u2_mm": donor_meta["u2_mm"],
            "step2_target_u2_mm": u2_adv,
            "step2_mode": "MONOTONIC_STATIC_LINE_SEARCH_4",
            "continuum_cert_status": cert["status"],
            "certified_area_fraction": float(cert["certified_area_fraction"]),
            "arc_snapback_snapped_nodes": arc_info["snapped_node_count"],
            "arc_snapback_rejected_jacobian": arc_info["rejected_jacobian_count"],
            "hole_interior_untouched": all(c["hole_interior_untouched"] for c in arc_info["circle_checks"]),
            "gap_tg_06_posm_gps_lifted": int(tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
        }
        if is_dc:
            man["execution_authorization_status"] = "ISOLATED_EXP_V5_R2_STAGE1_DC_CANDIDATE_PENDING_BRIDGE_REVIEW"
        else:
            man["execution_authorization_status"] = "NON_EXECUTABLE_OFFLINE_EXP_V5_R2_STAGE2_SOLVE_PENDING_DC_PASS"
            man["predecessor_dc_job_id"] = stages_spec["dc"]["job_id"]
            man["predecessor_dc_manifest_sha256"] = out_meta["dc"]["manifest_sha256"].lower()
        man["files"] = files_map
        job_entry = man["jobs"][0]
        job_entry["id"] = sub["job_id"]
        job_entry["input"] = deck_name
        job_entry["user_subroutine"] = EXP_V5_R2_UEL
        job_entry["datacheck"] = f"{stages_spec['dc']['job_id']}.dat"
        job_entry["pbs"] = sub["pbs"]
        job_entry["command"] = cmd
        job_entry["command_sha256"] = cmd_sha
        job_entry["walltime_hours"] = int(sub["walltime_hours"])
        job_entry["queue"] = "entryq"
        job_entry["purpose"] = f"[P1_C2_C01_EARLY_U0055] {hypothesis}"
        _R2P.write_lf(man_path, json.dumps(man, indent=2) + "\n")

        out_meta[kind] = {
            "key": "P1_CASE2_C01_EARLY_U0055_R2",
            "stage": 1 if is_dc else 2,
            "stage_kind": sub["stage_kind"],
            "technical_stage": man["technical_stage"],
            "campaign_id": campaign_id,
            "trust_const": sub["trust_const"],
            "contract_id": sub["contract_id"],
            "job_id": sub["job_id"],
            "operation_id": sub["operation_id"],
            "attempt_id": sub["attempt_id"],
            "auth_id": sub["auth_id"],
            "reservation_id": sub["reservation_id"],
            "attempt_prefix": sub["attempt_prefix"],
            "run_dir": sub["run_dir"],
            "pbs": sub["pbs"],
            "pbs_sha256": pbs_low.upper(),
            "command": cmd,
            "cb_exec_mode_sha256": exec_low.upper(),
            "cb_attempt_auth_sha256": auth_low.upper(),
            "uel_filename": EXP_V5_R2_UEL,
            "uel_sha256": EXP_V5_R2_UEL_SHA,
            "uel_anchor_sha256": EXP_V5_R2_ANCHOR_SHA,
            "deck_filename": deck_name,
            "deck_sha256_upper": deck_sha_low.upper(),
            "deck_heading": f"EXP_V5_R2 Method C PK_C2_C01_EXP5R2_EARLY_U0055",
            "mesh_sha256": mesh_sha,
            "d_lb_digest": d_lb_digest,
            "conn_digest": conn_digest,
            "nphys": nphys,
            "nnode": nn,
            "walltime_hours": sub["walltime_hours"],
            "obst_txt_sha256": obst_low.upper(),
            "manifest_rel": man_path.relative_to(REPO_ROOT).as_posix(),
            "manifest_sha256": _sha256_upper(man_path),
            "ssh_guard_var": sub["ssh_guard_var"],
            "u2_hold_mm": u2_hold,
            "step2_target_u2_mm": u2_adv,
            "n_quads": len(tr_state.mesh.quads),
            "n_tris": len(tr_state.mesh.tris),
            "n_hanging_ties": len(tr_state.mesh.hanging_ties),
        }
    return out_meta


def measure_crack_tip_toward_hole(state: aic.CommittedState, d_thr: float = 0.50) -> Dict[str, Any]:
    """Measure furthest broken/high-damage coordinate toward hole center (0.65, 0.65)."""
    pts_d = [(state.mesh.nodes[n][0], state.mesh.nodes[n][1], d) for n, d in state.d_node.items() if d >= d_thr]
    max_d = float(max(state.d_node.values()))
    if not pts_d:
        top_n = max(state.d_node, key=lambda n: state.d_node[n])
        x, y = state.mesh.nodes[top_n]
        dist_hole_rim = math.hypot(x - HOLE_CX, y - HOLE_CY) - HOLE_R
        return {"max_d": max_d, "n_nodes_ge_thr": 0, "tip_x": x, "tip_y": y, "dist_to_hole_rim_mm": dist_hole_rim}
    # Node closest to hole center among d >= d_thr forward of slit x>=0.50 (or furthest x)
    fwd = [p for p in pts_d if p[0] >= 0.495]
    cand_pts = fwd if fwd else pts_d
    # Furthest forward coordinate + closest to hole rim
    best = min(cand_pts, key=lambda p: math.hypot(p[0] - HOLE_CX, p[1] - HOLE_CY))
    max_x_pt = max(cand_pts, key=lambda p: p[0])
    dist_rim = math.hypot(best[0] - HOLE_CX, best[1] - HOLE_CY) - HOLE_R
    return {
        "max_d": max_d,
        "n_nodes_ge_thr": len(pts_d),
        "tip_closest_hole_xy": [best[0], best[1]],
        "tip_max_x_xy": [max_x_pt[0], max_x_pt[1]],
        "dist_to_hole_rim_mm": dist_rim,
    }


def _pack_trial(res: aic.TrialStepResult, tr: aic.CommittedState, donor: aic.CommittedState, adm: bool, reasons: List[str]) -> Dict[str, Any]:
    return {
        "converged": bool(res.converged),
        "admissible": bool(adm),
        "reasons": list(reasons),
        "iters": int(res.internal_iters),
        "rf2_kN": float(res.rf2_kN),
        "rf2_pct_vs_donor": 100.0 * (res.rf2_kN - donor.rf2_kN) / max(abs(donor.rf2_kN), 1e-12),
        "e_el_pct_vs_donor": 100.0 * (res.e_elastic_kNmm - donor.e_elastic_kNmm) / max(abs(donor.e_elastic_kNmm), 1e-12),
        "e_fr_pct_vs_donor": 100.0 * (res.e_fracture_kNmm - donor.e_fracture_kNmm) / max(abs(donor.e_fracture_kNmm), 1e-12),
        "max_d": float(max(res.d_node.values())),
        "d_healing_viol": sum(1 for n in tr.d_node if res.d_node[n] < tr.d_node[n] - 1e-7),
        "h_healing_viol": sum(1 for k in tr.gp_h if res.gp_h[k] < tr.gp_h[k] - 1e-7),
        "kkt_res": float(res.phase_kkt_res_kNmm),
    }


def run_offline_multicycle_loop(
    c2_mesh_base: aic.MeshModel,
    c2_circles: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Track B: Integrated closed-loop multi-cycle pilot in RealStaggeredCase1Backend."""
    st0 = aic.CommittedState(
        ext_step=0,
        remesh_cycle=0,
        u_ext_mm=0.0,
        u_disp={n: (0.0, 0.0) for n in c2_mesh_base.nodes},
        d_node={n: 0.0 for n in c2_mesh_base.nodes},
        d_elem={e: 0.0 for e in c2_mesh_base.elem_levels},
        gp_h={
            (e, g): 0.0
            for e in c2_mesh_base.elem_levels
            for g in range(1, (4 if e in c2_mesh_base.quads else 1) + 1)
        },
        d_lb={n: 0.0 for n in c2_mesh_base.nodes},
        d_ub={n: 1.0 for n in c2_mesh_base.nodes},
        rf2_kN=0.0,
        rf2_top_kN=0.0,
        rf2_bot_kN=0.0,
        e_elastic_kNmm=0.0,
        e_fracture_kNmm=0.0,
        mesh=c2_mesh_base,
    )
    backend_coarse = osh.RealStaggeredCase1Backend(stag_tol=1e-4, max_stag_per_inc=150, max_internal_cutbacks=1)

    # Coarse reference trajectory (for clean curve comparison at identical u2 checkpoints; stops cleanly if censored)
    schedule = [0.0020, 0.0040, 0.0050, 0.00550, 0.00580, 0.00595, 0.00610, 0.00630, 0.00655, 0.00685, 0.00715, 0.00740]
    coarse_cur = st0
    coarse_curve = []
    for idx, u_t in enumerate(schedule, start=1):
        tr_c = backend_coarse.solve_load_advance(coarse_cur, u_t)
        if not tr_c.converged:
            coarse_curve.append({
                "u2_mm": u_t,
                "censored": True,
                "reason": str(tr_c.failure_reason),
            })
            break
        coarse_cur = aic.CommittedState(
            ext_step=idx, remesh_cycle=0, u_ext_mm=float(u_t),
            u_disp=dict(tr_c.u_disp), d_node=dict(tr_c.d_node), d_elem=dict(tr_c.d_elem),
            gp_h=dict(tr_c.gp_h), d_lb=dict(tr_c.d_node), d_ub=dict(coarse_cur.d_ub),
            rf2_kN=float(tr_c.rf2_kN), rf2_top_kN=float(tr_c.rf2_top_kN), rf2_bot_kN=float(tr_c.rf2_bot_kN),
            e_elastic_kNmm=float(tr_c.e_elastic_kNmm), e_fracture_kNmm=float(tr_c.e_fracture_kNmm),
            mesh=coarse_cur.mesh,
        )
        coarse_curve.append({
            "u2_mm": u_t,
            "rf2_kN": float(tr_c.rf2_kN),
            "max_d": float(max(tr_c.d_node.values())),
            "e_fr_kNmm": float(tr_c.e_fracture_kNmm),
            "n_elems": len(coarse_cur.mesh.quads) + len(coarse_cur.mesh.tris),
            "censored": False,
        })

    # Map each M0 element centroid -> base eid for cumulative persistent-tree marking across cycles
    m0_centroid_map: Dict[Tuple[int, int], int] = {}
    for eid, conn in list(c2_mesh_base.quads.items()) + list(c2_mesh_base.tris.items()):
        cx = sum(c2_mesh_base.nodes[n][0] for n in conn) / float(len(conn))
        cy = sum(c2_mesh_base.nodes[n][1] for n in conn) / float(len(conn))
        m0_centroid_map[(int(round(cx * 1e7)), int(round(cy * 1e7)))] = eid

    # Integrated adaptive multi-cycle loop with persistent base M0 tracking:
    # Cycle 1 at u2=0.00550 mm (RECOVERED_STRESS_FALLBACK -> DAMAGE_ENVELOPE crossover)
    # Cycle 2 at u2=0.00580 mm (DAMAGE_ENVELOPE expands Level-1 corridor ahead of crack tip & hole rim via M0->M2 + M1->M2 transfer)
    backend = osh.RealStaggeredCase1Backend(stag_tol=1e-4, max_stag_per_inc=180, max_internal_cutbacks=1)
    remesh_targets = {0.00550: 1, 0.00580: 1}
    adaptive_schedule = [0.0020, 0.0040, 0.0050, 0.00550, 0.00580, 0.00586, 0.00592]
    base_marked_cum: Set[int] = set()
    cur = st0
    adaptive_curve = []
    cycles = []
    snapshots: Dict[str, aic.CommittedState] = {}

    def _advance_adaptive(state: aic.CommittedState, u_goal: float, step_idx_start: int) -> Tuple[aic.CommittedState, int, bool]:
        u_now = state.u_ext_mm
        du = u_goal - u_now
        s_idx = step_idx_start
        while u_now < u_goal - 1e-12:
            u_next = min(u_goal, u_now + du)
            print(f"  [TrackB] adv u2={u_next:.5f} (elems={len(state.mesh.quads)+len(state.mesh.tris)})", flush=True)
            tr_a = backend.solve_load_advance(state, u_next)
            if not tr_a.converged:
                du *= 0.5
                if du < 4.0e-5:
                    print(f"  [TrackB] censored/snapback at u2={u_next:.5f}", flush=True)
                    return state, s_idx, False
                continue
            s_idx += 1
            state = aic.CommittedState(
                ext_step=s_idx, remesh_cycle=state.remesh_cycle, u_ext_mm=float(u_next),
                u_disp=dict(tr_a.u_disp), d_node=dict(tr_a.d_node), d_elem=dict(tr_a.d_elem),
                gp_h=dict(tr_a.gp_h), d_lb=dict(tr_a.d_node), d_ub=dict(state.d_ub),
                rf2_kN=float(tr_a.rf2_kN), rf2_top_kN=float(tr_a.rf2_top_kN), rf2_bot_kN=float(tr_a.rf2_bot_kN),
                e_elastic_kNmm=float(tr_a.e_elastic_kNmm), e_fracture_kNmm=float(tr_a.e_fracture_kNmm),
                mesh=state.mesh,
                cumulative_internal_incs=state.cumulative_internal_incs + tr_a.internal_increments,
                cumulative_internal_iters=state.cumulative_internal_iters + tr_a.internal_iters,
                cumulative_internal_cutbacks=state.cumulative_internal_cutbacks + tr_a.internal_cutbacks,
            )
            u_now = u_next
            print(f"    -> ok rf2={state.rf2_kN:.4f} max_d={max(state.d_node.values()):.4f} it={tr_a.internal_iters}", flush=True)
            if tr_a.internal_iters <= 8 and u_now < u_goal - 1e-12:
                du = min(u_goal - u_now, max(du, 1.5e-4))
        return state, s_idx, True

    ext_counter = 0
    for u_t in adaptive_schedule:
        cur, ext_counter, ok_adv = _advance_adaptive(cur, u_t, ext_counter)
        if not ok_adv:
            break
        branch_before = "RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY" if max(cur.d_node.values()) < 0.50 else "DAMAGE_ENVELOPE"
        tip = measure_crack_tip_toward_hole(cur)
        adaptive_curve.append({
            "phase": "LOAD_ADVANCE",
            "remesh_cycle": cur.remesh_cycle,
            "u2_mm": u_t,
            "rf2_kN": cur.rf2_kN,
            "max_d": float(max(cur.d_node.values())),
            "e_fr_kNmm": cur.e_fracture_kNmm,
            "n_elems": len(cur.mesh.quads) + len(cur.mesh.tris),
            "driver_branch": branch_before,
            "tip": tip,
        })

        if u_t in remesh_targets:
            max_lvl = remesh_targets[u_t]
            donor = cur
            if u_t == 0.00550:
                snapshots["c1_donor"] = donor.clone()
            else:
                snapshots["c2_donor"] = donor.clone()

            marked, branch_name, sel_info = select_driver_marked_eids(donor, allowed_max_level=max_lvl, zz_top_frac=0.04)
            # Translate marked elements back to persistent Level-0 base M0 elements
            prev_n_cum = len(base_marked_cum)
            if donor.remesh_cycle == 0:
                base_marked_cum = set(marked)
            else:
                # For Cycle 2+, include DAMAGE_ENVELOPE with expanded halo forward in M1 and map ALL back to M0
                mk_fwd = refiner.select_causal_refinement_eids(
                    donor.mesh.nodes, donor.mesh.quads, donor.mesh.tris, donor.d_node,
                    gp_h_by_elem=donor.gp_h, d_thresh=0.10, h_frac_thresh=0.08, halo_rings=2,
                    allowed_max_level=1, elem_levels=donor.mesh.elem_levels,
                )
                for e in (marked | mk_fwd):
                    pe = donor.mesh.parent_map.get(e)
                    if pe is not None:
                        p_eid = int(pe[0]) if isinstance(pe, (tuple, list)) else int(pe)
                        base_marked_cum.add(p_eid)
                    else:
                        conn = donor.mesh.quads.get(e) or donor.mesh.tris[e]
                        cx = sum(donor.mesh.nodes[n][0] for n in conn) / float(len(conn))
                        cy = sum(donor.mesh.nodes[n][1] for n in conn) / float(len(conn))
                        b_eid = m0_centroid_map.get((int(round(cx * 1e7)), int(round(cy * 1e7))))
                        if b_eid is not None:
                            base_marked_cum.add(b_eid)
            sel_info["base_marked_cumulative"] = len(base_marked_cum)
            sel_info["base_marked_added"] = len(base_marked_cum) - prev_n_cum
            print(f"  [TrackB] Cycle {donor.remesh_cycle+1} at u2={u_t:.5f}: branch={branch_name} cum_base={len(base_marked_cum)} (+{len(base_marked_cum)-prev_n_cum})", flush=True)
            assert len(base_marked_cum) > 0, f"Empty marked set at u2={u_t}"
            tr_pre, arc_info, cert, tr_mech = transfer_with_snapback_and_posm(
                donor, marked, c2_circles,
                base_mesh=c2_mesh_base if donor.remesh_cycle > 0 else None,
                base_marked_cum=base_marked_cum if donor.remesh_cycle > 0 else None,
            )
            assert cert["status"] == "CERTIFIED" and abs(cert["certified_area_fraction"] - 1.0) < 1e-12

            sp_res = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_pre.clone())
            sp_adm, _, sp_reasons = aic.check_matched_load_remesh_admissibility(donor, tr_pre, sp_res, cert)
            cp_res = backend.solve_fixed_load_reequilibration(tr_pre.clone(), record_trace=False)
            cp_adm, _, cp_reasons = aic.check_matched_load_remesh_admissibility(donor, tr_pre, cp_res, cert)

            # Use coupled state if converged; otherwise record failure & stop cleanly while preserving evidence
            if not cp_res.converged:
                cycles.append({
                    "cycle": tr_pre.remesh_cycle,
                    "u2_mm": u_t,
                    "allowed_max_level": max_lvl,
                    "selector": sel_info,
                    "driver_branch_before": branch_name,
                    "driver_branch_after": branch_name,
                    "continuum_cert": cert["status"],
                    "certified_area_fraction": float(cert["certified_area_fraction"]),
                    "donor_elems": len(donor.mesh.quads) + len(donor.mesh.tris),
                    "receiver_elems": len(tr_pre.mesh.quads) + len(tr_pre.mesh.tris),
                    "arc_snapback": {k: v for k, v in arc_info.items() if k != "ref_out"},
                    "pre_reeq_posm_lifted": int(tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
                    "donor_metrics": {
                        "rf2_kN": donor.rf2_kN,
                        "max_d": float(max(donor.d_node.values())),
                        "e_el_kNmm": donor.e_elastic_kNmm,
                        "e_fr_kNmm": donor.e_fracture_kNmm,
                        "tip": measure_crack_tip_toward_hole(donor),
                    },
                    "single_pass": _pack_trial(sp_res, tr_pre, donor, sp_adm, sp_reasons),
                    "coupled": _pack_trial(cp_res, tr_pre, donor, cp_adm, cp_reasons),
                })
                break
            cur = aic.CommittedState(
                ext_step=donor.ext_step,
                remesh_cycle=tr_pre.remesh_cycle,
                u_ext_mm=donor.u_ext_mm,
                u_disp=dict(cp_res.u_disp),
                d_node=dict(cp_res.d_node),
                d_elem=dict(cp_res.d_elem),
                gp_h=dict(cp_res.gp_h),
                d_lb=dict(cp_res.d_node),
                d_ub=dict(tr_pre.d_ub),
                rf2_kN=float(cp_res.rf2_kN),
                rf2_top_kN=float(cp_res.rf2_top_kN),
                rf2_bot_kN=float(cp_res.rf2_bot_kN),
                e_elastic_kNmm=float(cp_res.e_elastic_kNmm),
                e_fracture_kNmm=float(cp_res.e_fracture_kNmm),
                mesh=tr_pre.mesh,
                cumulative_internal_incs=donor.cumulative_internal_incs + cp_res.internal_increments,
                cumulative_internal_iters=donor.cumulative_internal_iters + cp_res.internal_iters,
                cumulative_internal_cutbacks=donor.cumulative_internal_cutbacks + cp_res.internal_cutbacks,
            )
            if cur.remesh_cycle == 1:
                snapshots["c1_post"] = cur.clone()
            else:
                snapshots["c2_post"] = cur.clone()

            branch_after = "RECOVERED_STRESS_FALLBACK_OFFLINE_ZZ_PROXY" if max(cur.d_node.values()) < 0.50 else "DAMAGE_ENVELOPE"
            tip_after = measure_crack_tip_toward_hole(cur)
            cycles.append({
                "cycle": cur.remesh_cycle,
                "u2_mm": u_t,
                "allowed_max_level": max_lvl,
                "selector": sel_info,
                "driver_branch_before": branch_name,
                "driver_branch_after": branch_after,
                "crossover_0p50_occurred": (max(donor.d_node.values()) < 0.50 <= max(cur.d_node.values())),
                "donor_elems": len(donor.mesh.quads) + len(donor.mesh.tris),
                "receiver_elems": len(cur.mesh.quads) + len(cur.mesh.tris),
                "receiver_quads": len(cur.mesh.quads),
                "receiver_tris": len(cur.mesh.tris),
                "hanging_ties": len(cur.mesh.hanging_ties),
                "continuum_cert": cert["status"],
                "certified_area_fraction": float(cert["certified_area_fraction"]),
                "arc_snapback": {k: v for k, v in arc_info.items() if k != "ref_out"},
                "pre_reeq_posm_lifted": int(tr_mech["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
                "donor_metrics": {
                    "rf2_kN": donor.rf2_kN,
                    "max_d": float(max(donor.d_node.values())),
                    "e_el_kNmm": donor.e_elastic_kNmm,
                    "e_fr_kNmm": donor.e_fracture_kNmm,
                    "tip": measure_crack_tip_toward_hole(donor),
                },
                "single_pass": _pack_trial(sp_res, tr_pre, donor, sp_adm, sp_reasons),
                "coupled": _pack_trial(cp_res, tr_pre, donor, cp_adm, cp_reasons),
                "post_tip": tip_after,
            })
            adaptive_curve.append({
                "phase": f"REMESH_CYCLE_{cur.remesh_cycle}_POST_REEQ",
                "remesh_cycle": cur.remesh_cycle,
                "u2_mm": u_t,
                "rf2_kN": cur.rf2_kN,
                "max_d": float(max(cur.d_node.values())),
                "e_fr_kNmm": cur.e_fracture_kNmm,
                "n_elems": len(cur.mesh.quads) + len(cur.mesh.tris),
                "driver_branch": branch_after,
                "tip": tip_after,
            })

    snapshots["final"] = cur.clone()
    return {
        "coarse_reference_curve": coarse_curve,
        "adaptive_multicycle_curve": adaptive_curve,
        "cycles": cycles,
        "final_state_summary": {
            "u2_mm": cur.u_ext_mm,
            "remesh_cycles_completed": cur.remesh_cycle,
            "rf2_kN": cur.rf2_kN,
            "max_d": float(max(cur.d_node.values())),
            "e_fr_kNmm": cur.e_fracture_kNmm,
            "n_elems": len(cur.mesh.quads) + len(cur.mesh.tris),
            "tip": measure_crack_tip_toward_hole(cur),
        },
        "_snapshots": snapshots,
    }


def _plot_damage_zoom(ax: plt.Axes, state: aic.CommittedState, title: str) -> None:
    polys = []
    vals = []
    for eid, conn in state.mesh.quads.items():
        polys.append([state.mesh.nodes[n] for n in conn])
        vals.append(sum(state.d_node[n] for n in conn) / 4.0)
    for eid, conn in state.mesh.tris.items():
        polys.append([state.mesh.nodes[n] for n in conn])
        vals.append(sum(state.d_node[n] for n in conn) / 3.0)
    pc = PolyCollection(polys, array=np.asarray(vals), cmap="inferno", edgecolors="#ffffff", linewidths=0.22)
    pc.set_clim(0.0, 1.0)
    ax.add_collection(pc)
    ax.add_patch(Circle((HOLE_CX, HOLE_CY), HOLE_R, facecolor="#d9e3ea", edgecolor="#1e293b", linewidth=1.2, zorder=3))
    ax.plot([0.0, 0.50], [0.50, 0.50], color="#38bdf8", lw=1.4, ls="--", zorder=4)
    ax.set_xlim(0.45, 0.85)
    ax.set_ylim(0.38, 0.78)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9.5, fontweight="bold")
    ax.set_xlabel("x (mm)", fontsize=8.5)
    ax.set_ylabel("y (mm)", fontsize=8.5)
    ax.tick_params(labelsize=8)


def make_figure(
    track_b: Dict[str, Any],
    abaqus_1429595_u2rf: Tuple[List[float], List[float]],
    out_png: Path,
) -> str:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    snaps = track_b["_snapshots"]
    fig, axes = plt.subplots(2, 2, figsize=(13.2, 10.6), dpi=220)

    # Panel (a): Load-displacement curve
    ax = axes[0, 0]
    ab_u, ab_f = abaqus_1429595_u2rf
    ax.plot(ab_u, ab_f, color="#64748b", ls=":", lw=1.7, label="Abaqus 1429595 Coarse Prefix (2,906 el, u2<=0.00695)")
    cu = [r["u2_mm"] for r in track_b["coarse_reference_curve"] if not r.get("censored")]
    cf = [r["rf2_kN"] for r in track_b["coarse_reference_curve"] if not r.get("censored")]
    ax.plot(cu, cf, color="#0f766e", ls="--", lw=1.8, marker="o", ms=3.5, label="Offline Coarse Reference (2,906 el)")
    au = [r["u2_mm"] for r in track_b["adaptive_multicycle_curve"]]
    af = [r["rf2_kN"] for r in track_b["adaptive_multicycle_curve"]]
    ax.plot(au, af, color="#b91c1c", lw=2.2, marker="s", ms=4.2, label="Integrated Multi-Cycle Adaptive (2,906->3,260->3,392 el)")

    for cyc in track_b["cycles"]:
        is_c1 = cyc["cycle"] == 1
        ax.axvline(cyc["u2_mm"], color="#1d4ed8" if is_c1 else "#7c3aed", ls="-.", lw=1.0, alpha=0.75)
        xytext = (0.0024, 0.635) if is_c1 else (0.0026, 0.445)
        ax.annotate(
            f"Cycle {cyc['cycle']} ({cyc['donor_elems']}->{cyc['receiver_elems']} el)\n"
            f"u2={cyc['u2_mm']:.4f}, d: {cyc['donor_metrics']['max_d']:.3f}->{cyc['coupled']['max_d']:.3f}",
            xy=(cyc["u2_mm"], cyc["coupled"]["rf2_kN"]),
            xytext=xytext,
            fontsize=7.8,
            arrowprops={"arrowstyle": "->", "color": "#1e293b", "lw": 0.9},
            bbox={"boxstyle": "round,pad=0.25", "facecolor": "white", "edgecolor": "#cbd5e1", "alpha": 0.94},
        )
    ax.set_title("(a) Case 2 Load-Displacement Across Cycles 1 & 2", fontsize=10, fontweight="bold")
    ax.set_xlabel("RP Top Displacement u2 (mm)", fontsize=9)
    ax.set_ylabel("Reaction Force RF2 (kN)", fontsize=9)
    ax.grid(alpha=0.28, lw=0.6)
    ax.legend(loc="lower right", fontsize=7.6, framealpha=0.94)

    c1_d = snaps["c1_donor"]
    c1_p = snaps["c1_post"]
    fin = snaps["final"]
    c1_cyc = track_b["cycles"][0]

    _plot_damage_zoom(
        axes[0, 1],
        c1_d,
        f"(b) Pre-Cycle 1 Donor u2=0.00550 mm ({len(c1_d.mesh.quads)+len(c1_d.mesh.tris)} el)\n"
        f"max_d={max(c1_d.d_node.values()):.3f} < 0.50 (ZZ-Error Fallback)",
    )
    _plot_damage_zoom(
        axes[1, 0],
        c1_p,
        f"(c) Post-Cycle 1 Re-Eq u2=0.00550 mm ({len(c1_p.mesh.quads)+len(c1_p.mesh.tris)} el, +{c1_cyc['arc_snapback']['snapped_node_count']} snapped)\n"
        f"max_d={max(c1_p.d_node.values()):.3f} >= 0.50 (Crossed to Damage Envelope)",
    )
    _plot_damage_zoom(
        axes[1, 1],
        fin,
        f"(d) Final Propagated State u2={fin.u_ext_mm:.4f} mm ({len(fin.mesh.quads)+len(fin.mesh.tris)} el, Cyc={fin.remesh_cycle})\n"
        f"max_d={max(fin.d_node.values()):.3f}, tip-to-hole={track_b['final_state_summary']['tip']['dist_to_hole_rim_mm']:.4f} mm",
    )

    sm = plt.cm.ScalarMappable(cmap="inferno", norm=plt.Normalize(0.0, 1.0))
    sm.set_array([])
    fig.subplots_adjust(left=0.06, right=0.90, top=0.91, bottom=0.06, wspace=0.22, hspace=0.28)
    cbar_ax = fig.add_axes([0.92, 0.12, 0.018, 0.72])
    cbar = fig.colorbar(sm, cax=cbar_ax)
    cbar.set_label("Phase-Field Damage d (-)", fontsize=9)
    fig.suptitle(
        "Case 2 Single-Hole Integrated Multi-Cycle Pilot: Early-Load Remesh (u2=0.00550), Arc Snap-Back, d=0.50 Crossover & Forward Propagation",
        fontsize=11,
        fontweight="bold",
        y=0.97,
    )
    fig.savefig(out_png, dpi=220)
    plt.close(fig)
    return _sha256_upper(out_png)


def main() -> int:
    c2_inp = C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp"
    # 1. Track A: Authentic 1429595 Inc-190 causal transfer + Abaqus Cycle-1 package
    donor_190, meta_190 = load_causal_1429595_inc190(c2_inp, EV_1429595_DIR)
    c2_circles = snapmod.detect_circular_hole_boundaries(
        donor_190.mesh.nodes, donor_190.mesh.quads, donor_190.mesh.tris
    )
    assert len(c2_circles) == 1

    # Native Abaqus MISESERI reference from 1423235.mmaster02 (f1730)
    f1730 = json.loads(F1730_MISESERI_TELEMETRY.read_text(encoding="utf-8"))
    f1730_stats = f1730["error_indicator_statistics"]

    mk_190, br_190, sel_190 = select_driver_marked_eids(donor_190, allowed_max_level=1, zz_top_frac=0.04)
    tr_190, arc_190, cert_190, mech_190 = transfer_with_snapback_and_posm(donor_190, mk_190, c2_circles)
    sp_190 = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_190.clone())
    sp_adm_190, _, sp_reasons_190 = aic.check_matched_load_remesh_admissibility(donor_190, tr_190, sp_190, cert_190)
    cp_190_backend = osh.RealStaggeredCase1Backend(stag_tol=1e-4, max_stag_per_inc=80, max_internal_cutbacks=0)
    cp_190 = cp_190_backend.solve_fixed_load_reequilibration(tr_190.clone(), record_trace=False)
    cp_adm_190, _, cp_reasons_190 = aic.check_matched_load_remesh_admissibility(donor_190, tr_190, cp_190, cert_190)

    print("TRACK_A_INC190:", meta_190["u2_mm"], "max_d=", meta_190["donor_max_d"],
          "SP_adm=", sp_adm_190, "SP_rf2%=", round(100.0 * (sp_190.rf2_kN - donor_190.rf2_kN) / donor_190.rf2_kN, 3),
          "CP_conv=", cp_190.converged, "CP_max_d=", round(max(cp_190.d_node.values()), 4),
          "CP_rf2%=", round(100.0 * (cp_190.rf2_kN - donor_190.rf2_kN) / donor_190.rf2_kN, 3), flush=True)
    pkg_meta = build_cycle1_abaqus_package(tr_190, meta_190, arc_190, cert_190, mech_190)
    print("PKG_C2_C01_DC:", pkg_meta["dc"]["job_id"], pkg_meta["dc"]["manifest_sha256"][:12], "deck=", pkg_meta["dc"]["deck_sha256_upper"][:12], flush=True)

    # Extract 1429595 trajectory up to Inc 450 for figure curve
    odb_1429595 = json.loads(gzip.decompress((EV_1429595_DIR / "odb_extract.json.gz").read_bytes()))
    ab_u = [next(iter(f["rp_u"].values()))[1] for f in odb_1429595["steps"][0]["frames"][:451]]
    ab_f = [next(iter(f["rp_rf"].values()))[1] for f in odb_1429595["steps"][0]["frames"][:451]]

    # 2. Track B: Integrated Closed-Loop Multi-Cycle Forward Propagation Pilot
    track_b = run_offline_multicycle_loop(donor_190.mesh, c2_circles)

    fig_path = FIG_DIR / "fig_case2_integrated_multicycle_pilot.png"
    fig_sha = make_figure(track_b, (ab_u, ab_f), fig_path)

    report = {
        "schema": "CASE2_INTEGRATED_MULTICYCLE_PILOT_AND_C01_PKG_V1",
        "live_controller_modified": False,
        "new_pbs_submitted": 0,
        "driver_crossover_clarification": {
            "native_abaqus_miseseri_evidence": {
                "job_id": "1423235.mmaster02",
                "telemetry_relpath": str(F1730_MISESERI_TELEMETRY.relative_to(REPO_ROOT)).replace("\\", "/"),
                "telemetry_sha256": _sha256_upper(F1730_MISESERI_TELEMETRY),
                "miseseri_max": f1730_stats["miseseri_max"],
                "contrast_damaged_vs_bulk": f1730_stats["contrast_damaged_vs_bulk"],
                "contrast_boundary_ligament_vs_bulk": f1730_stats["contrast_boundary_ligament_vs_bulk"],
                "distinction_note": (
                    "Native Abaqus MISESERI is only produced by Abaqus *ELEMENT OUTPUT MISESERI on linear/recovery steps; "
                    "offline Python Track A/B uses an explicit offline ZZ-style recovered Mises error proxy when max_d < 0.50 "
                    "and never labels proxy values as native Abaqus MISESERI."
                ),
            },
            "branch_rule": "max_d < 0.50 -> RECOVERED_STRESS_FALLBACK; max_d >= 0.50 -> DAMAGE_ENVELOPE (F1852)",
        },
        "track_a_1429595_inc190_causal_cycle1": {
            "donor_meta": meta_190,
            "selector": sel_190,
            "driver_branch": br_190,
            "continuum_cert_status": cert_190["status"],
            "certified_area_fraction": float(cert_190["certified_area_fraction"]),
            "arc_snapback": {k: v for k, v in arc_190.items() if k != "ref_out"},
            "pre_reeq_posm_lifted": int(mech_190["energy_and_consistency_accounting"]["num_gps_activated_by_posm"]),
            "receiver_elems": len(tr_190.mesh.quads) + len(tr_190.mesh.tris),
            "receiver_nodes": len(tr_190.mesh.nodes),
            "hanging_ties": len(tr_190.mesh.hanging_ties),
            "single_pass": _pack_trial(sp_190, tr_190, donor_190, sp_adm_190, sp_reasons_190),
            "coupled": _pack_trial(cp_190, tr_190, donor_190, cp_adm_190, cp_reasons_190),
            "abaqus_cycle1_packages": pkg_meta,
        },
        "track_b_offline_multicycle_forward_propagation": {k: v for k, v in track_b.items() if k != "_snapshots"},
        "figure": {
            "relpath": str(fig_path.relative_to(REPO_ROOT)).replace("\\", "/"),
            "sha256": fig_sha,
        },
    }
    out_json = THIS_DIR / "CASE2_INTEGRATED_MULTICYCLE_PILOT_REPORT_20261217.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("TRACK_A_INC190:", meta_190["u2_mm"], "max_d=", meta_190["donor_max_d"],
          "SP_adm=", sp_adm_190, "SP_rf2%=", round(report["track_a_1429595_inc190_causal_cycle1"]["single_pass"]["rf2_pct_vs_donor"], 3),
          "CP_conv=", cp_190.converged, "CP_max_d=", round(report["track_a_1429595_inc190_causal_cycle1"]["coupled"]["max_d"], 4),
          "CP_rf2%=", round(report["track_a_1429595_inc190_causal_cycle1"]["coupled"]["rf2_pct_vs_donor"], 3))
    for cyc in track_b["cycles"]:
        print(f"TRACK_B_CYCLE_{cyc['cycle']}: u2={cyc['u2_mm']:.5f} branch={cyc['driver_branch_before']}->{cyc['driver_branch_after']} "
              f"elems={cyc['donor_elems']}->{cyc['receiver_elems']} snapped={cyc['arc_snapback']['snapped_node_count']} "
              f"CP(adm={cyc['coupled']['admissible']} rf2%={cyc['coupled']['rf2_pct_vs_donor']:+.2f}% d={cyc['donor_metrics']['max_d']:.4f}->{cyc['coupled']['max_d']:.4f})")
    print("TRACK_B_FINAL:", track_b["final_state_summary"])
    print("PKG_C2_C01_DC:", pkg_meta["dc"]["job_id"], pkg_meta["dc"]["manifest_sha256"][:12], "deck=", pkg_meta["dc"]["deck_sha256_upper"][:12])
    print("REPORT_JSON_SHA256:", _sha256_upper(out_json), "FIG_SHA256:", fig_sha)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
