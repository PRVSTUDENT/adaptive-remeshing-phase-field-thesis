#!/usr/bin/env python3
"""Shared causal helpers for CASE2_PATHAHEAD_RERUN_V1 (Case 2 Method C rerun).

- Case 2 constants: 1x1 mm plate, 0.002 mm thick edge notch y=0.499/0.501 to x=0.50,
  circular hole (0.65, 0.65) r=0.10 mm, l0=0.0075 mm, Gc=0.0027 kN/mm, E=210 GPa,
  nu=0.30, k_res=1e-7, frozen EXP_V5_R2 UEL 3DCE168B...
- Loads strictly causal frames from harvested DAT + ODB extracts.
- Builds the refined-notch donor mesh (symmetric disc r<=4*l0 around (0.50,0.50),
  h<=0.0030 mm) and per-cycle conforming Q4+T3 path-ahead receiver meshes.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import path_ahead_gate as pag  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

L0_MM = 0.0075
GC_KN_MM = 0.0027
E_GPA = 210.0
NU = 0.30
K_RES = 1.0e-7
PLATE_BOUNDS = (0.0, 1.0, 0.0, 1.0)
SLIT_Y = 0.50
SLIT_A0 = 0.50
SLIT_THICKNESS = 0.002
HOLE_CX, HOLE_CY, HOLE_R = 0.65, 0.65, 0.10
NOTCH_TIP = (0.50, 0.50)
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
C00_DONOR_INP = PKG_BASE / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
C00_DONOR_EV = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD"
)
EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
EXP_V5_R2_ANCHOR_SHA = "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()


def parse_case2_mesh(inp: Path) -> Dict[str, Any]:
    return sixg.parse_case1_inp_mesh(Path(inp))


def detect_case2_circles(nodes, quads, tris) -> List[Dict[str, Any]]:
    return hsm.detect_circular_hole_boundaries(
        nodes, quads, tris, plate_bounds=PLATE_BOUNDS, slit_y=SLIT_Y, slit_a0=SLIT_A0
    )


def load_case2_frame(
    ev_dir: Path,
    donor_inp: Path,
    step: int,
    inc: int,
    *,
    source_job_id: str = "",
    remesh_cycle: int = 0,
) -> Tuple[aic.CommittedState, Dict[str, Any], List[Dict[str, Any]]]:
    ev_dir = Path(ev_dir)
    mesh_raw = parse_case2_mesh(Path(donor_inp))
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dat_path = next(ev_dir.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    step_idx = int(step) - 1
    frames = odb["steps"][step_idx]["frames"]
    fr_sel = None
    for fr in frames:
        if int(fr["increment"]) == int(inc):
            fr_sel = fr
            break
    if fr_sel is None:
        incs = [int(f["increment"]) for f in frames]
        raise RuntimeError(f"Case2 frame step={step} inc={inc} not in ODB (have {incs[:5]}..{incs[-3:]})")
    d_rec = dat_incs[(int(step), int(inc))]
    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    sdvs = fr_sel.get("sdvs", {})
    if "SDV1" not in sdvs or "SDV2" not in sdvs:
        raise RuntimeError(f"ODB frame missing SDV1/SDV2: {sorted(sdvs)}")
    labels = [int(r[0]) for r in sdvs["SDV2"]] or [0]
    dummy_offset = 0 if max(labels) <= nphys else 2 * nphys
    gp_d: Dict[Tuple[int, int], float] = {}
    gp_h: Dict[Tuple[int, int], float] = {}
    for row in sdvs["SDV1"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_d[(eid, gp)] = float(row[2])
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_d[(eid, 1)] = float(row[2])
    for row in sdvs["SDV2"]:
        eid = int(row[0]) - dummy_offset
        gp = int(row[1])
        val = max(0.0, float(row[2]))
        if eid in mesh_raw["quads"] and 1 <= gp <= 4:
            gp_h[(eid, gp)] = val
        elif eid in mesh_raw["tris"] and gp == 1:
            gp_h[(eid, 1)] = val
    expect_gp = 4 * len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    if len(gp_h) != expect_gp:
        raise RuntimeError(f"gp_h count {len(gp_h)} != {expect_gp}")

    d_elem: Dict[int, float] = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"], quads=mesh_raw["quads"], tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={}, hanging_ties=[], slit_y=SLIT_Y, slit_a0=SLIT_A0,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u, d_nodal=d_node,
        E_GPa=E_GPA, nu=NU, Gc=GC_KN_MM, l0=L0_MM, k_res=K_RES,
    )
    K_donor = sixg.assemble_mixed_mech_K_sparse(mesh_raw, d_elem_by_eid=d_elem)
    nn = len(mesh_raw["nodes"])
    u_vec = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2) in dat_u.items():
        u_vec[2 * (nid - 1)] = u1
        u_vec[2 * (nid - 1) + 1] = u2
    f_donor = K_donor @ u_vec
    rf2_top_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_disc = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))

    circles = detect_case2_circles(mesh_raw["nodes"], mesh_raw["quads"], mesh_raw["tris"])
    dmax_n = max(d_node, key=lambda n: d_node[n])
    st = aic.CommittedState(
        ext_step=int(inc), remesh_cycle=int(remesh_cycle), u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=int(inc),
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": source_job_id,
        "causal_prefix_step": int(step),
        "causal_prefix_inc": int(inc),
        "causal_prefix_t": float(fr_sel.get("frame_value", 0.0)),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "discrete_rf2_bot_kN": rf2_bot_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_max_d_xy_mm": [float(mesh_raw["nodes"][dmax_n][0]), float(mesh_raw["nodes"][dmax_n][1])],
        "donor_gp_max_d": float(max(v for v in gp_d.values())) if gp_d else None,
        "donor_max_H": float(max(gp_h.values())) if gp_h else 0.0,
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "donor_inp": str(Path(donor_inp).relative_to(REPO_ROOT).as_posix()),
        "donor_inp_sha256": sha256_upper(Path(donor_inp)),
        "dat_file": dat_path.name,
        "dat_sha256": sha256_upper(dat_path),
        "odb_extract_sha256": sha256_upper(ev_dir / "odb_extract.json.gz"),
        "dummy_offset_used": int(dummy_offset),
        "n_elems": int(len(mesh_raw["quads"]) + len(mesh_raw["tris"])),
        "n_nodes": int(len(mesh_raw["nodes"])),
    }
    return st, meta, circles


def scan_donor_damage(ev_dir: Path, donor_inp: Path, step: int = 1) -> List[Dict[str, Any]]:
    ev_dir = Path(ev_dir)
    mesh_raw = parse_case2_mesh(Path(donor_inp))
    dat_path = next(ev_dir.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    rows: List[Dict[str, Any]] = []
    for (s, inc) in sorted(dat_incs):
        if int(s) != int(step):
            continue
        rec = dat_incs[(s, inc)]
        phys = rec["phys"]
        md = max(float(phys[n][2]) for n in mesh_raw["nodes"] if n in phys)
        rows.append({
            "step": int(s), "inc": int(inc),
            "u2_mm": float(rec["rp"]["u2"]),
            "rf2_kN": float(rec["rp"]["rf2"]),
            "max_d": md,
        })
    return rows


def choose_causal_prefix(
    rows: List[Dict[str, Any]],
    *,
    target: float = 0.30,
    lo: float = 0.30,
    hi: float = 0.45,
) -> Dict[str, Any]:
    if not rows:
        raise RuntimeError("No rows for causal prefix selection")
    in_band = [r for r in rows if lo <= r["max_d"] <= hi]
    if in_band:
        best = min(in_band, key=lambda r: (abs(r["max_d"] - target), r["inc"]))
        first_cross = min((r for r in rows if r["max_d"] >= lo), key=lambda r: r["inc"])
        out = dict(first_cross)
        out["selection"] = "first_frame_crossing_max_d_lo"
        out["nearest_target_frame"] = {"inc": best["inc"], "max_d": best["max_d"], "u2_mm": best["u2_mm"]}
        return out
    above = [r for r in rows if r["max_d"] >= lo]
    if above:
        out = dict(min(above, key=lambda r: r["inc"]))
        out["selection"] = "first_frame_above_lo_outside_hi_band"
        return out
    out = dict(max(rows, key=lambda r: r["max_d"]))
    out["selection"] = "max_d_below_lo_fallback"
    return out


def compute_zz_error(donor_state: aic.CommittedState) -> Dict[int, float]:
    return pilot.compute_offline_zz_mises_error_proxy(
        donor_state.mesh, donor_state.u_disp, donor_state.d_elem
    )


def _map_scalar_to_new_elems(
    old_nodes, old_quads, old_tris, old_vals: Dict[int, float],
    new_nodes, new_quads, new_tris,
) -> Dict[int, float]:
    from scipy.spatial import cKDTree

    old_all = {**old_quads, **old_tris}
    old_ids = sorted(old_all)
    old_cent = np.array([
        [sum(old_nodes[int(n)][0] for n in old_all[e]) / len(old_all[e]),
         sum(old_nodes[int(n)][1] for n in old_all[e]) / len(old_all[e])]
        for e in old_ids
    ], dtype=float)
    tree = cKDTree(old_cent)
    new_all = {**new_quads, **new_tris}
    new_ids = sorted(new_all)
    new_cent = np.array([
        [sum(new_nodes[int(n)][0] for n in new_all[e]) / len(new_all[e]),
         sum(new_nodes[int(n)][1] for n in new_all[e]) / len(new_all[e])]
        for e in new_ids
    ], dtype=float)
    _, idx = tree.query(new_cent)
    return {int(e): float(old_vals.get(int(old_ids[int(j)]), 0.0)) for e, j in zip(new_ids, idx)}


def build_refined_donor_mesh(
    base_mesh: Dict[str, Any],
    *,
    l0_mm: float = L0_MM,
    h_target_ratio: float = pag.H_TARGET_RATIO,
    lookahead_l0: float = pag.LOOKAHEAD_L0,
    max_passes: int = 6,
    center: Tuple[float, float] = NOTCH_TIP,
) -> Dict[str, Any]:
    nodes = {int(k): (float(v[0]), float(v[1])) for k, v in base_mesh["nodes"].items()}
    quads = {int(k): [int(x) for x in v] for k, v in base_mesh["quads"].items()}
    tris = {int(k): [int(x) for x in v] for k, v in base_mesh["tris"].items()}
    bot, top, pin = set(base_mesh["n_bottom"]), set(base_mesh["n_top"]), set(base_mesh["n_pin"])
    h_target = float(h_target_ratio) * float(l0_mm)
    radius = float(lookahead_l0) * float(l0_mm)
    passes: List[Dict[str, Any]] = []
    last_ref = None
    for ip in range(1, int(max_passes) + 1):
        geo = pag.element_geometry(nodes, quads, tris)
        marked: Set[int] = set()
        band_h: List[float] = []
        for eid, g in geo.items():
            if math.hypot(g["cx"] - center[0], g["cy"] - center[1]) <= radius + 1e-12:
                band_h.append(g["h_mean"])
                if g["h_mean"] > h_target + 1e-12:
                    marked.add(eid)
        band_h.sort()
        if not marked:
            passes.append({
                "pass": ip, "marked": 0, "status": "converged",
                "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris),
                "nodes": len(nodes), "band_h_max_mm": round(band_h[-1], 7),
            })
            break
        last_ref = cgr.refine_multilevel_red_green_from_base(
            nodes, quads, tris,
            bottom_nids=bot, top_nids=top, pin_nids=pin,
            marked_eids_by_level=[marked],
            slit_y=SLIT_Y, slit_a0=SLIT_A0, slit_thickness=SLIT_THICKNESS,
            plate_bounds=PLATE_BOUNDS, hole_interior_tol_mm=1.0e-5,
        )
        nodes = last_ref["nodes"]
        quads = last_ref["quads"]
        tris = last_ref["tris"]
        bot, top, pin = set(last_ref["bottom_nids"]), set(last_ref["top_nids"]), set(last_ref["pin_nids"])
        geo2 = pag.element_geometry(nodes, quads, tris)
        band2 = sorted(
            g["h_mean"] for g in geo2.values()
            if math.hypot(g["cx"] - center[0], g["cy"] - center[1]) <= radius + 1e-12
        )
        passes.append({
            "pass": ip, "marked": len(marked), "status": "refined",
            "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris),
            "nodes": len(nodes),
            "band_h_min_mm": round(band2[0], 7) if band2 else None,
            "band_h_median_mm": round(band2[len(band2) // 2], 7) if band2 else None,
            "band_h_max_mm": round(band2[-1], 7) if band2 else None,
            "band_h_max_over_l0": round(band2[-1] / l0_mm, 5) if band2 else None,
        })
    circles = detect_case2_circles(nodes, quads, tris)
    conf = cgr.verify_mesh_strictly_conforming(
        nodes, quads, tris, plate_bounds=PLATE_BOUNDS, slit_y=SLIT_Y, slit_a0=SLIT_A0,
        slit_thickness=SLIT_THICKNESS, circles=circles,
    )
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(x - c["cx"], y - c["cy"]) for x, y in nodes.values())
        hole_checks.append({
            "cx": c["cx"], "cy": c["cy"], "r": c["r"],
            "min_node_radius_mm": min_r,
            "hole_interior_untouched": bool(min_r >= c["r"] - 1.0e-5),
        })
    geo_final = pag.element_geometry(nodes, quads, tris)
    band = sorted(
        g["h_mean"] for g in geo_final.values()
        if math.hypot(g["cx"] - center[0], g["cy"] - center[1]) <= radius + 1e-12
    )
    ahead = []
    for g in geo_final.values():
        if g["cx"] >= 0.495 and math.hypot(g["cx"] - center[0], g["cy"] - center[1]) <= 3.0 * l0_mm:
            ahead.append(g["h_mean"])
    ahead.sort()
    near_coarse_edge = float("inf")
    for eid, g in geo_final.items():
        if g["h_mean"] > 0.5 * l0_mm + 1e-12:
            de = pag.dist_point_to_poly_edges(center[0], center[1], g["pts"])
            near_coarse_edge = min(near_coarse_edge, de)
    return {
        "nodes": nodes, "quads": quads, "tris": tris,
        "top_nids": top, "bottom_nids": bot, "pin_nids": pin,
        "hanging_ties": [],
        "conformity": conf,
        "hole_checks": hole_checks,
        "green_q4_split_count": 0,
        "green_t3_split_count": len(tris),
        "passes": passes,
        "h_target_mm": round(h_target, 7),
        "lookahead_radius_mm": round(radius, 7),
        "band_elems": len(band),
        "band_h_min_mm": round(band[0], 7) if band else None,
        "band_h_median_mm": round(band[len(band) // 2], 7) if band else None,
        "band_h_max_mm": round(band[-1], 7) if band else None,
        "band_h_max_over_l0": round(band[-1] / l0_mm, 5) if band else None,
        "ahead_r3l0_elems": len(ahead),
        "ahead_r3l0_h_median_mm": round(ahead[len(ahead) // 2], 7) if ahead else None,
        "ahead_r3l0_h_max_mm": round(ahead[-1], 7) if ahead else None,
        "ahead_r3l0_max_h_over_l0": round(ahead[-1] / l0_mm, 5) if ahead else None,
        "tip_to_nearest_coarse_edge_mm": None if near_coarse_edge == float("inf") else round(near_coarse_edge, 7),
    }


def build_pathahead_receiver_mesh(
    donor_state: aic.CommittedState,
    *,
    tip_xy: Optional[Tuple[float, float]] = None,
    l0_mm: float = L0_MM,
    h_target_ratio: float = pag.H_TARGET_RATIO,
    lookahead_l0: float = pag.LOOKAHEAD_L0,
    mark_radius_l0: Optional[float] = None,
    zz_top_frac: float = 0.02,
    d_damage_mark: float = pag.D_DAMAGE_MARK,
    exclude_bc_rings: int = pag.EXCLUDE_BC_RINGS,
    max_passes: int = 6,
    zz_err: Optional[Dict[int, float]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    m = donor_state.mesh
    nodes = dict(m.nodes)
    quads = {int(k): list(v) for k, v in m.quads.items()}
    tris = {int(k): list(v) for k, v in m.tris.items()}
    bot, top, pin = set(m.n_bottom), set(m.n_top), set(m.n_pin)
    bc_nodes = set(m.n_top) | set(m.n_bottom) | set(m.n_pin)
    cur_d_elem = dict(donor_state.d_elem)
    if tip_xy is None:
        tipinfo = pag.locate_tip(m.nodes, donor_state.d_node, d_thr=pag.D_TIP)
        tip_xy = (tipinfo["leading_tip_xy"][0], tipinfo["leading_tip_xy"][1])
    if zz_err is None:
        zz_err = compute_zz_error(donor_state)
    cur_zz = dict(zz_err)
    passes: List[Dict[str, Any]] = []
    marking_summary: Dict[str, Any] = {}
    all_marked_history: List[int] = []

    target_parent_polys: List[List[Tuple[float, float]]] = []
    initial_target_parent_count = 0
    for ip in range(1, int(max_passes) + 1):
        if ip == 1:
            mk = pag.select_refinement_marking(
                nodes, quads, tris, cur_d_elem,
                tip_xy=tip_xy, l0_mm=l0_mm, h_target_ratio=h_target_ratio,
                bc_nodes=bc_nodes, exclude_bc_rings=exclude_bc_rings,
                lookahead_l0=lookahead_l0, mark_radius_l0=mark_radius_l0,
                hole=(HOLE_CX, HOLE_CY, HOLE_R),
                d_damage_mark=d_damage_mark, d_max_intact=pag.D_MAX_INTACT,
                zz_err=cur_zz, zz_top_frac=zz_top_frac,
                apply_damage_envelope=True, apply_zz=True,
            )
            geo0 = pag.element_geometry(nodes, quads, tris)
            target_parent_polys = [geo0[int(e)]["pts"] for e in mk["target_required_eids"]]
            initial_target_parent_count = len(target_parent_polys)
            marking_summary = {
                "h_target_mm": mk["h_target_mm"],
                "mark_radius_mm": mk["mark_radius_mm"],
                "annulus_active": mk["annulus_active"],
                "tip_to_hole_rim_mm": mk["tip_to_hole_rim_mm"],
                "bc_collar_elems_excluded": mk["bc_collar_elems_excluded"],
                "initial_pass_counts": {
                    "lookahead": len(mk["lookahead_mark_eids"]),
                    "damage": len(mk["damage_mark_eids"]),
                    "annulus": len(mk["annulus_mark_eids"]),
                    "zz_one_level": len(mk["one_level_eids"]),
                },
                "target_parent_count": int(initial_target_parent_count),
            }
            marked = set(mk["target_required_eids"]) | set(mk["one_level_eids"])
        else:
            if not target_parent_polys:
                passes.append({
                    "pass": ip, "marked": 0, "status": "converged",
                    "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris), "nodes": len(nodes),
                })
                break
            from matplotlib.path import Path as MplPath
            all_cur = {**quads, **tris}
            cur_ids = sorted(all_cur)
            cur_cent = np.array([
                [sum(nodes[int(n)][0] for n in all_cur[e]) / len(all_cur[e]),
                 sum(nodes[int(n)][1] for n in all_cur[e]) / len(all_cur[e])]
                for e in cur_ids
            ], dtype=float)
            inside_mask = np.zeros(len(cur_ids), dtype=bool)
            for poly in target_parent_polys:
                if len(poly) >= 3:
                    inside_mask |= MplPath(np.asarray(poly, dtype=float)).contains_points(cur_cent, radius=1e-12)
            geo_now = pag.element_geometry(nodes, quads, tris)
            marked = set()
            h_target_mm = float(h_target_ratio) * float(l0_mm)
            for e, is_in in zip(cur_ids, inside_mask):
                if bool(is_in) and geo_now[int(e)]["h_mean"] > h_target_mm + 1e-12:
                    marked.add(int(e))
        if not marked:
            passes.append({
                "pass": ip, "marked": 0, "status": "converged",
                "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris), "nodes": len(nodes),
            })
            break
        ref = cgr.refine_multilevel_red_green_from_base(
            nodes, quads, tris,
            bottom_nids=bot, top_nids=top, pin_nids=pin,
            marked_eids_by_level=[marked],
            slit_y=SLIT_Y, slit_a0=SLIT_A0, slit_thickness=SLIT_THICKNESS,
            plate_bounds=PLATE_BOUNDS, hole_interior_tol_mm=1.0e-5,
        )
        old_n, old_q, old_t = nodes, quads, tris
        nodes, quads, tris = ref["nodes"], ref["quads"], ref["tris"]
        bot, top, pin = set(ref["bottom_nids"]), set(ref["top_nids"]), set(ref["pin_nids"])
        cur_d_elem = _map_scalar_to_new_elems(old_n, old_q, old_t, cur_d_elem, nodes, quads, tris)
        all_marked_history.extend(sorted(int(e) for e in marked))
        geo2 = pag.element_geometry(nodes, quads, tris)
        in_la = [g["h_mean"] for g in geo2.values()
                 if math.hypot(g["cx"] - tip_xy[0], g["cy"] - tip_xy[1]) <= lookahead_l0 * l0_mm + 1e-12]
        passes.append({
            "pass": ip, "marked": len(marked), "status": "refined",
            "elems": len(quads) + len(tris), "q4": len(quads), "t3": len(tris), "nodes": len(nodes),
            "lookahead_max_h_over_l0": round(max(in_la) / l0_mm, 5) if in_la else None,
            "lookahead_n_elems": len(in_la),
        })

    circles = detect_case2_circles(nodes, quads, tris)
    conf = cgr.verify_mesh_strictly_conforming(
        nodes, quads, tris, plate_bounds=PLATE_BOUNDS, slit_y=SLIT_Y, slit_a0=SLIT_A0,
        slit_thickness=SLIT_THICKNESS, circles=circles,
    )
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(x - c["cx"], y - c["cy"]) for x, y in nodes.values())
        hole_checks.append({
            "cx": c["cx"], "cy": c["cy"], "r": c["r"],
            "min_node_radius_mm": min_r,
            "hole_interior_untouched": bool(min_r >= c["r"] - 1.0e-5),
        })
        if not hole_checks[-1]["hole_interior_untouched"]:
            raise ValueError(f"Hole interior violated: min_r={min_r} < {c['r'] - 1e-5}")

    geo_f = pag.element_geometry(nodes, quads, tris)
    la_h = sorted(
        g["h_mean"] for g in geo_f.values()
        if math.hypot(g["cx"] - tip_xy[0], g["cy"] - tip_xy[1]) <= lookahead_l0 * l0_mm + 1e-12
    )
    ann_h = []
    if marking_summary.get("annulus_active"):
        ann_h = sorted(
            g["h_mean"] for g in geo_f.values()
            if abs(math.hypot(g["cx"] - HOLE_CX, g["cy"] - HOLE_CY) - HOLE_R) <= lookahead_l0 * l0_mm + 1e-12
        )
    ref_out = {
        "nodes": nodes, "quads": quads, "tris": tris,
        "top_nids": top, "bottom_nids": bot, "pin_nids": pin,
        "hanging_ties": [],
        "conformity": conf,
        "hole_checks": hole_checks,
        "green_q4_split_count": 0,
        "green_t3_split_count": len(tris),
        "passes": passes,
        "marking_summary": marking_summary,
        "h_target_mm": round(h_target_ratio * l0_mm, 7),
        "tip_xy_used_mm": [round(tip_xy[0], 7), round(tip_xy[1], 7)],
        "n_elements_refined_total": len(all_marked_history),
        "lookahead_ball_elems": len(la_h),
        "lookahead_h_median_mm": round(la_h[len(la_h) // 2], 7) if la_h else None,
        "lookahead_h_max_mm": round(la_h[-1], 7) if la_h else None,
        "lookahead_max_h_over_l0": round(la_h[-1] / l0_mm, 5) if la_h else None,
        "annulus_elems_after": len(ann_h),
        "annulus_h_max_mm": round(ann_h[-1], 7) if ann_h else None,
        "annulus_max_h_over_l0": round(ann_h[-1] / l0_mm, 5) if ann_h else None,
    }
    return ref_out, marking_summary


def run_offline_checks(
    donor_state: aic.CommittedState,
    tr_state: aic.CommittedState,
    *,
    include_coupled: bool = True,
) -> Dict[str, Any]:
    sp_res = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_state.clone())
    sp_heal = sum(1 for n in tr_state.mesh.nodes if sp_res.d_node[n] < tr_state.d_lb[n] - 1e-7)

    def _pct(new: float, old: float) -> float:
        return 100.0 * (new - old) / (abs(old) if abs(old) > 1e-18 else 1.0)

    out: Dict[str, Any] = {
        "donor_elems": len(donor_state.mesh.quads) + len(donor_state.mesh.tris),
        "receiver_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "receiver_q4": len(tr_state.mesh.quads),
        "receiver_t3": len(tr_state.mesh.tris),
        "receiver_nodes": len(tr_state.mesh.nodes),
        "single_pass": {
            "converged": bool(sp_res.converged),
            "rf2_kN": float(sp_res.rf2_top_kN),
            "rf2_jump_pct": _pct(sp_res.rf2_top_kN, donor_state.rf2_top_kN),
            "e_el_jump_pct": _pct(sp_res.e_elastic_kNmm, donor_state.e_elastic_kNmm),
            "e_fr_jump_pct": _pct(sp_res.e_fracture_kNmm, donor_state.e_fracture_kNmm),
            "max_d": float(max(sp_res.d_node.values())),
            "heal_d_gt_1e7": int(sp_heal),
        },
    }
    if include_coupled:
        cp_res = osh.RealStaggeredCase1Backend().solve_fixed_load_reequilibration(tr_state.clone(), record_trace=True)
        cp_heal = sum(1 for n in tr_state.mesh.nodes if cp_res.d_node[n] < tr_state.d_lb[n] - 1e-7)
        out["coupled"] = {
            "converged": bool(cp_res.converged),
            "rf2_kN": float(cp_res.rf2_top_kN),
            "rf2_jump_pct": _pct(cp_res.rf2_top_kN, donor_state.rf2_top_kN),
            "e_el_jump_pct": _pct(cp_res.e_elastic_kNmm, donor_state.e_elastic_kNmm),
            "e_fr_jump_pct": _pct(cp_res.e_fracture_kNmm, donor_state.e_fracture_kNmm),
            "max_d": float(max(cp_res.d_node.values())),
            "heal_d_gt_1e7": int(cp_heal),
            "mech_res_kN": float(cp_res.mech_free_res_kN),
            "kkt_res_kNmm": float(cp_res.phase_kkt_res_kNmm),
        }
    return out
