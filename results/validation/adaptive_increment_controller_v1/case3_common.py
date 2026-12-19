#!/usr/bin/env python3
"""Case 3 (Pandey-Kumar Sec 4.3) Method C shared helpers: geometry constants, donor loader,
causal-prefix selector, and offline re-equilibration checks."""
from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
ROOT = THIS_DIR.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(ROOT), str(THIS_DIR), str(V2)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import build_c2_c01_conforming_package as bc1  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

C3_L0 = 0.2850
C3_GC = 0.00228
C3_E = 210.0
C3_NU = 0.30
C3_KRES = 1.0e-7
C3_PLATE_BOUNDS = (0.0, 65.0, 0.0, 120.0)
C3_SLIT_Y = 70.0
C3_SLIT_A0 = 10.0
C3_DONOR_PKG = "P3_case3_c00_exp5_r2_donor_v1_entryq"
C3_DONOR_INP = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages" / C3_DONOR_PKG / "solve/PK_C3_C00_EXP5R2_DONOR_V1.inp"
C3_DONOR_JOB = "1430172.mmaster02"
C3_DONOR_DC_JOB = "1430168.mmaster02"
C3_BENCH_PEAK_KN = 4.231911
C3_SEVERANCE_THRESHOLD_KN = 0.05 * C3_BENCH_PEAK_KN


def detect_c3_circles(nodes, quads, tris):
    return hsm.detect_circular_hole_boundaries(
        nodes, quads, tris,
        plate_bounds=C3_PLATE_BOUNDS, slit_y=C3_SLIT_Y, slit_a0=C3_SLIT_A0,
    )


def parse_c3_mesh(inp: Path) -> Dict[str, Any]:
    m = sixg.parse_case1_inp_mesh(inp)
    # Generated Case 3 decks use N_BOTTOM=lower pin hole and N_TOP=upper pin hole.
    if not m.get("n_bottom") and m.get("n_lower_hole"):
        m["n_bottom"] = set(m["n_lower_hole"])
    if not m.get("n_top") and m.get("n_upper_hole"):
        m["n_top"] = set(m["n_upper_hole"])
    return m


def load_c3_frame(
    ev_dir: Path,
    donor_inp: Path,
    step: int,
    inc: int,
    *,
    source_job_id: str = C3_DONOR_JOB,
    remesh_cycle: int = 0,
) -> Tuple[aic.CommittedState, Dict[str, Any], List[Dict[str, Any]]]:
    ev_dir = Path(ev_dir)
    mesh_raw = parse_c3_mesh(Path(donor_inp))
    nphys = len(mesh_raw["quads"]) + len(mesh_raw["tris"])
    dat_path = next(ev_dir.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()))
    step_idx = step - 1
    frames = odb["steps"][step_idx]["frames"]
    fr_sel = None
    for fr in frames:
        if int(fr["increment"]) == inc:
            fr_sel = fr
            break
    if fr_sel is None:
        raise RuntimeError(f"C3 frame step={step} inc={inc} not in ODB")
    d_rec = dat_incs[(step, inc)]
    dat_u = {int(n): (float(v[0]), float(v[1])) for n, v in d_rec["phys"].items()}
    d_node = {int(n): max(0.0, min(1.0, float(d_rec["phys"][n][2]))) for n in sorted(mesh_raw["nodes"])}
    u2_mm = float(d_rec["rp"]["u2"])
    dat_rf2 = float(d_rec["rp"]["rf2"])

    sdvs = fr_sel.get("sdvs", {})
    if "SDV1" not in sdvs or "SDV2" not in sdvs:
        raise RuntimeError(f"ODB frame missing SDV1/SDV2: {sorted(sdvs)}")
    labels = [int(r[0]) for r in sdvs["SDV2"]] or [0]
    dummy_offset = 0 if max(labels) <= nphys else 2 * nphys
    gp_h: Dict[Tuple[int, int], float] = {}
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

    d_elem = {}
    for eid, conn in mesh_raw["quads"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 4.0
    for eid, conn in mesh_raw["tris"].items():
        d_elem[eid] = sum(d_node[n] for n in conn) / 3.0

    mesh_model = aic.MeshModel(
        nodes=mesh_raw["nodes"], quads=mesh_raw["quads"], tris=mesh_raw["tris"],
        n_top=set(mesh_raw["n_top"]), n_bottom=set(mesh_raw["n_bottom"]), n_pin=set(mesh_raw["n_pin"]),
        elem_levels={eid: 0 for eid in list(mesh_raw["quads"]) + list(mesh_raw["tris"])},
        parent_map={}, hanging_ties=[], slit_y=C3_SLIT_Y, slit_a0=C3_SLIT_A0,
    )
    mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=itd2._mesh_to_transfer_dict(mesh_model),
        u_nodal=dat_u, d_nodal=d_node,
        E_GPa=C3_E, nu=C3_NU, Gc=C3_GC, l0=C3_L0, k_res=C3_KRES,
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

    circles = detect_c3_circles(mesh_raw["nodes"], mesh_raw["quads"], mesh_raw["tris"])
    if len(circles) != 3:
        raise RuntimeError(f"Expected 3 Case 3 holes, got {len(circles)}")
    dmax_n = max(d_node, key=lambda n: d_node[n])
    st = aic.CommittedState(
        ext_step=inc, remesh_cycle=remesh_cycle, u_ext_mm=u2_mm,
        u_disp=dat_u, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in d_node},
        rf2_kN=rf2_top_disc, rf2_top_kN=rf2_top_disc, rf2_bot_kN=rf2_bot_disc,
        e_elastic_kNmm=float(mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(mech["fracture_energy_at2"]),
        mesh=mesh_model, cumulative_internal_incs=inc,
        cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": source_job_id,
        "causal_prefix_step": step,
        "causal_prefix_inc": inc,
        "causal_prefix_t": float(fr_sel.get("frame_value", 0.0)),
        "u2_mm": u2_mm,
        "dat_rp_rf2_kN": dat_rf2,
        "discrete_rf2_top_kN": rf2_top_disc,
        "discrete_rf2_bot_kN": rf2_bot_disc,
        "donor_max_d": float(max(d_node.values())),
        "donor_max_d_xy_mm": list(mesh_raw["nodes"][dmax_n]),
        "donor_gp_max_d": float(max(float(r[2]) for r in sdvs["SDV1"])),
        "donor_e_elastic_kNmm": float(mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(mech["fracture_energy_at2"]),
        "l0_mm": C3_L0, "gc_kn_mm": C3_GC,
        "dummy_offset_used": dummy_offset,
    }
    return st, meta, circles


def scan_donor_damage(ev_dir: Path, donor_inp: Path, step: int = 1) -> List[Dict[str, Any]]:
    ev_dir = Path(ev_dir)
    mesh_raw = parse_c3_mesh(Path(donor_inp))
    dat_path = next(ev_dir.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_path)
    rows = []
    for (s, inc) in sorted(dat_incs):
        if s != step:
            continue
        rec = dat_incs[(s, inc)]
        md = max(float(v[2]) for v in rec["phys"].values())
        rows.append({"step": s, "inc": inc, "u2_mm": float(rec["rp"]["u2"]),
                     "rf2_kn": float(rec["rp"]["rf2"]), "max_d": md})
    return rows


def choose_causal_prefix(rows: List[Dict[str, Any]], target: float = 0.35, lo: float = 0.30, hi: float = 0.40) -> Dict[str, Any]:
    cands = [r for r in rows if lo <= r["max_d"] <= hi]
    if not cands:
        below = [r for r in rows if r["max_d"] < lo]
        above = [r for r in rows if r["max_d"] > hi]
        raise RuntimeError(
            f"No frame in max_d [{lo},{hi}]; last_below={below[-1] if below else None}, first_above={above[0] if above else None}"
        )
    cands.sort(key=lambda r: (abs(r["max_d"] - target), r["inc"]))
    return cands[0]


def run_c3_offline_checks(donor_state: aic.CommittedState, tr_state: aic.CommittedState, *, include_coupled80: bool = True) -> Dict[str, Any]:
    prev = (osh.L0, osh.GC, osh.E_GPA, osh.NU)
    prev6 = (sixg.L0, sixg.GC, sixg.E_GPA, sixg.NU, sixg.K_RES)
    osh.L0, osh.GC, osh.E_GPA, osh.NU = C3_L0, C3_GC, C3_E, C3_NU
    sixg.L0, sixg.GC, sixg.E_GPA, sixg.NU, sixg.K_RES = C3_L0, C3_GC, C3_E, C3_NU, C3_KRES
    # Case 3 fixes U1=0 on ALL lower pin-hole nodes (fix_bottom_u1_all=True in Abaqus decks).
    tr_eval = tr_state.clone()
    tr_eval.mesh.n_pin = set(tr_eval.mesh.n_bottom)
    try:
        sp = osh.RealMixedReeqBackend().solve_fixed_load_reequilibration(tr_eval.clone())
        r10 = osh.RealStaggeredCase1Backend(max_stag_per_inc=10, l0_mm=C3_L0, gc_kn_mm=C3_GC).solve_fixed_load_reequilibration(tr_eval.clone())
        cp = osh.RealStaggeredCase1Backend(max_stag_per_inc=80, l0_mm=C3_L0, gc_kn_mm=C3_GC).solve_fixed_load_reequilibration(tr_eval.clone()) if include_coupled80 else None
    finally:
        osh.L0, osh.GC, osh.E_GPA, osh.NU = prev
        sixg.L0, sixg.GC, sixg.E_GPA, sixg.NU, sixg.K_RES = prev6

    def _pack(res: aic.TrialStepResult) -> Dict[str, Any]:
        h_d = sum(1 for n in tr_state.d_node if res.d_node[n] < tr_state.d_node[n] - 1e-7)
        h_h = sum(1 for k in tr_state.gp_h if res.gp_h[k] < tr_state.gp_h[k] - 1e-10)
        return {
            "converged": bool(res.converged),
            "iters": int(res.internal_iters),
            "rf2_kN": float(res.rf2_top_kN),
            "rf2_jump_pct": (res.rf2_top_kN / donor_state.rf2_top_kN - 1.0) * 100.0,
            "e_el_jump_pct": (res.e_elastic_kNmm / donor_state.e_elastic_kNmm - 1.0) * 100.0,
            "e_fr_jump_pct": (res.e_fracture_kNmm / donor_state.e_fracture_kNmm - 1.0) * 100.0,
            "max_d": float(max(res.d_node.values())),
            "heal_d_gt_1e7": int(h_d),
            "heal_h_gt_1e10": int(h_h),
            "mech_res_kN": float(res.mech_free_res_kN),
            "kkt_res_kNmm": float(res.phase_kkt_res_kNmm),
        }

    out = {
        "l0_mm": C3_L0, "gc_kn_mm": C3_GC,
        "donor_elems": len(donor_state.mesh.quads) + len(donor_state.mesh.tris),
        "receiver_elems": len(tr_state.mesh.quads) + len(tr_state.mesh.tris),
        "receiver_q4": len(tr_state.mesh.quads),
        "receiver_t3": len(tr_state.mesh.tris),
        "receiver_nodes": len(tr_state.mesh.nodes),
        "single_pass": _pack(sp),
        "staggered_10inc_proxy": _pack(r10),
    }
    if cp is not None:
        out["coupled_80iter"] = _pack(cp)
    else:
        out["coupled_80iter"] = "SKIPPED_PER_CYCLE_PREFLIGHT_AUTHORITATIVE_GATE_IS_ABAQUS_SOLVE"
    return out
