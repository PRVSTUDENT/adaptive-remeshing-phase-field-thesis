#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Isolated Transfer Driver V2 (Offline Integration of GAP-TG-06 + H >= POS_M Candidate)
=====================================================================================
Integrates transfer_gap_tg06_posm_candidate.py in an ISOLATED branch copy (0 live edits
to adaptive_increment_controller.py, case3_single_job_orchestrator.py,
isoparametric_gp_transfer.py, or frozen EXP_V5_R1 UEL).

Runs offline verification on the authentic 1429465.mmaster02 (Case 1 V5, Step 1 Inc 456,
u2=0.0088500 mm, max_d=0.726540) donor snapshot -> causal FIX-13 refined receiver mesh,
comparing:
  (A) legacy_gap_tg06_buggy (tri H/3 attenuation + unweighted quad mean on tri receivers)
  (B) gap_tg06_fixed_only (GAP-TG-06 fixed without POS_M consistency lift)
  (C) gap_tg06_fixed_plus_posm_lift (full candidate: GAP-TG-06 fixed + H:=max(H_tr, POS_M))
followed by sparse Q4/T3 fixed-load re-equilibration at u2=0.0088500 mm.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[2]
V2_DIR = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
for _p in (str(REPO_ROOT), str(THIS_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402
from scripts.state_transfer.isoparametric_gp_transfer import (  # noqa: E402
    QUAD_GP_LOCAL,
    quad_nodal_shape_functions,
)


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _mesh_to_transfer_dict(mesh: aic.MeshModel) -> Dict[str, Any]:
    return {
        "nodes": {int(k): (float(v[0]), float(v[1])) for k, v in mesh.nodes.items()},
        "quads": {int(k): [int(n) for n in v] for k, v in mesh.quads.items()},
        "tris": {int(k): [int(n) for n in v] for k, v in mesh.tris.items()},
        "coincident_slit_pairs": [],
    }


def _legacy_gap_tg06_buggy_transfer(
    donor_mesh_dict: Dict[str, Any],
    donor_history_dict: Dict[Tuple[int, int], float],
    receiver_mesh_dict: Dict[str, Any],
    slit_y: float = 0.50,
    slit_a0: float = 0.50,
    bin_size: float = 0.01,
) -> Dict[Tuple[int, int], float]:
    """
    Faithfully reproduces the GAP-TG-06 bugs present in case3_single_job_orchestrator.py:
      - Donor triangle host: sums (eid, 1..3) / 3 -> H_1 / 3 (3x attenuation)
      - Receiver triangle on donor quad host: unweighted mean of 4 donor GPs
    Uses the same host locator to isolate purely the GAP-TG-06 numerical attenuation/averaging.
    """
    d_nodes, d_quads, d_tris = cand._normalize_mesh_elements(donor_mesh_dict)
    d_all_donor = {**d_quads, **d_tris}
    r_nodes, r_quads, r_tris = cand._normalize_mesh_elements(receiver_mesh_dict)
    bins_u, bboxes_u, bins_l, bboxes_l = cand._build_flank_spatial_index(
        d_nodes, d_all_donor, slit_y=slit_y, bin_size=bin_size
    )
    out: Dict[Tuple[int, int], float] = {}

    for r_eid in sorted(r_quads):
        r_conn = r_quads[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        for gp_idx, (r_xi, r_eta) in enumerate(QUAD_GP_LOCAL, start=1):
            N_r = quad_nodal_shape_functions(r_xi, r_eta)
            gx = sum(N_r[i] * r_coords[i][0] for i in range(4))
            gy = sum(N_r[i] * r_coords[i][1] for i in range(4))
            host_eid, host_conn, xi_c, eta_c, _, _ = cand._locate_host_donor_element(
                r_eid, gp_idx, gx, gy, r_conn, d_nodes,
                bins_u, bboxes_u, bins_l, bboxes_l, set(),
                slit_y, slit_a0, bin_size, 1e-5, 0.05,
            )
            if len(host_conn) == 3:
                # Reproduces GAP-TG-06 L694: sum([donor.get((eid, k), 0.0) for k in 1..3]) / 3
                gp_h = [float(donor_history_dict.get((host_eid, k), 0.0)) for k in range(1, 4)]
                out[(r_eid, gp_idx)] = max(0.0, sum(gp_h) / 3.0)
            else:
                h_val, _ = cand._evaluate_host_history(
                    donor_history_dict, host_eid, host_conn, xi_c, eta_c, "convex_clamp"
                )
                out[(r_eid, gp_idx)] = h_val

    for r_eid in sorted(r_tris):
        r_conn = r_tris[r_eid]
        r_coords = [r_nodes[n] for n in r_conn]
        gx = sum(c[0] for c in r_coords) / 3.0
        gy = sum(c[1] for c in r_coords) / 3.0
        host_eid, host_conn, _, _, _, _ = cand._locate_host_donor_element(
            r_eid, 1, gx, gy, r_conn, d_nodes,
            bins_u, bboxes_u, bins_l, bboxes_l, set(),
            slit_y, slit_a0, bin_size, 1e-5, 0.05,
        )
        # Reproduces GAP-TG-06 L733-735: unweighted mean over 4 (quad) or 3 (tri -> /3!)
        gp_range = range(1, 5) if len(host_conn) == 4 else range(1, 4)
        gp_h = [float(donor_history_dict.get((host_eid, k), 0.0)) for k in gp_range]
        out[(r_eid, 1)] = max(0.0, sum(gp_h) / float(len(gp_h)))

    return out


def _summarize_lift_distribution(
    raw_h: Dict[Tuple[int, int], float],
    consistent_h: Dict[Tuple[int, int], float],
    r_quads: Dict[int, List[int]],
    r_tris: Dict[int, List[int]],
) -> Dict[str, Any]:
    all_lifts: List[float] = []
    pos_lifts: List[float] = []
    q4_pos: List[float] = []
    t3_pos: List[float] = []
    rel_pos: List[float] = []

    for gp_key in sorted(consistent_h):
        eid, _g = gp_key
        h0 = float(raw_h[gp_key])
        h1 = float(consistent_h[gp_key])
        lift = h1 - h0
        all_lifts.append(lift)
        if lift > 1e-15:
            pos_lifts.append(lift)
            if eid in r_quads:
                q4_pos.append(lift)
            elif eid in r_tris:
                t3_pos.append(lift)
            rel_pos.append(lift / max(h0, 1e-12))

    def _quantiles(arr: List[float]) -> Dict[str, float]:
        if not arr:
            return {"count": 0, "min": 0.0, "p50": 0.0, "p90": 0.0, "p95": 0.0, "p99": 0.0, "max": 0.0, "mean": 0.0}
        a = np.array(arr, dtype=float)
        return {
            "count": int(a.size),
            "min": float(np.min(a)),
            "p50": float(np.percentile(a, 50)),
            "p90": float(np.percentile(a, 90)),
            "p95": float(np.percentile(a, 95)),
            "p99": float(np.percentile(a, 99)),
            "max": float(np.max(a)),
            "mean": float(np.mean(a)),
        }

    n_total = len(all_lifts)
    return {
        "total_receiver_gps": n_total,
        "lifted_gp_count": len(pos_lifts),
        "lifted_gp_fraction": float(len(pos_lifts) / max(1, n_total)),
        "q4_lifted_gp_count": len(q4_pos),
        "t3_lifted_gp_count": len(t3_pos),
        "absolute_lift_positive_gps": _quantiles(pos_lifts),
        "relative_lift_ratio_positive_gps": _quantiles(rel_pos),
        "q4_positive_lift_stats": _quantiles(q4_pos),
        "t3_positive_lift_stats": _quantiles(t3_pos),
    }


def load_real_1429465_donor_state(
    inp_path: Path,
    ev_dir: Path,
) -> Tuple[aic.CommittedState, Dict[str, Any]]:
    """
    Loads the authentic 1429465.mmaster02 (Case 1 V5, Step 1 Inc 456, u2=0.0088500 mm)
    donor snapshot into a CommittedState using unmodified 64-bit cb_committed_state_v3.bin
    and ODB Step-1 Inc-456 nodal displacements (U1, U2).
    """
    mesh_raw = sixg.parse_case1_inp_mesh(inp_path)
    snap = sixg.g0a.parse_fortran_snapshot_bin(ev_dir / "cb_committed_state_v3.bin")
    odb = json.loads(gzip.decompress((ev_dir / "odb_extract.json.gz").read_bytes()).decode("utf-8"))

    ckpt_step, ckpt_inc = int(snap["step"]), int(snap["inc"])
    odb_u: Optional[Dict[int, Tuple[float, float]]] = None
    odb_rp_u2: Optional[float] = None
    odb_rp_rf2: Optional[float] = None
    for st in odb["steps"]:
        if st["step_name"] == f"Step-{ckpt_step}":
            for fr in st["frames"]:
                if int(fr["increment"]) == ckpt_inc and "phys_u" in fr:
                    odb_u = {int(k): (float(v[0]), float(v[1])) for k, v in fr["phys_u"].items()}
                    rp_u = fr.get("rp_u", {})
                    rp_rf = fr.get("rp_rf", {})
                    if "999999" in rp_u:
                        odb_rp_u2 = float(rp_u["999999"][1])
                    if "999999" in rp_rf:
                        odb_rp_rf2 = float(rp_rf["999999"][1])
                    break
    if odb_u is None:
        raise RuntimeError(f"Could not find Step-{ckpt_step} Inc {ckpt_inc} phys_u in odb_extract.json.gz")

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

    d_node = {int(nid): max(0.0, min(1.0, float(snap["dn_c"][nid]))) for nid in sorted(mesh_raw["nodes"])}
    d_elem = {int(eid): float(snap["sv_phase_committed"][eid]) for eid in sorted(list(mesh_raw["quads"]) + list(mesh_raw["tris"]))}
    gp_h: Dict[Tuple[int, int], float] = {}
    for eid in sorted(mesh_raw["quads"]):
        for g in range(1, 5):
            gp_h[(eid, g)] = float(snap["sv_h_committed"][eid][g - 1])
    for eid in sorted(mesh_raw["tris"]):
        gp_h[(eid, 1)] = float(snap["sv_h_committed"][eid][0])

    # Compute exact discrete donor mechanics/energies on the donor mesh
    donor_mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=_mesh_to_transfer_dict(mesh_model),
        u_nodal=odb_u,
        d_nodal=d_node,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    # Compute exact discrete donor RF2 via sparse K(d_elem) * u_full
    K_donor = sixg.assemble_mixed_mech_K_sparse(mesh_raw, d_elem_by_eid=d_elem)
    nn = len(mesh_raw["nodes"])
    u_vec = np.zeros(2 * nn, dtype=float)
    for nid, (u1, u2) in odb_u.items():
        u_vec[2 * (nid - 1)] = u1
        u_vec[2 * (nid - 1) + 1] = u2
    f_donor = K_donor @ u_vec
    rf2_top_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_top"]))
    rf2_bot_discrete = float(sum(f_donor[2 * (n - 1) + 1] for n in mesh_raw["n_bottom"]))

    u2_mm = float(odb_rp_u2 if odb_rp_u2 is not None else 0.00885)
    donor_state = aic.CommittedState(
        ext_step=ckpt_inc,
        remesh_cycle=0,
        u_ext_mm=u2_mm,
        u_disp=odb_u,
        d_node=d_node,
        d_elem=d_elem,
        gp_h=gp_h,
        d_lb=dict(d_node),
        d_ub={nid: 1.0 for nid in d_node},
        rf2_kN=rf2_top_discrete,
        rf2_top_kN=rf2_top_discrete,
        rf2_bot_kN=rf2_bot_discrete,
        e_elastic_kNmm=float(donor_mech["elastic_energy_degraded"]),
        e_fracture_kNmm=float(donor_mech["fracture_energy_at2"]),
        mesh=mesh_model,
        cumulative_internal_incs=ckpt_inc,
        cumulative_internal_iters=0,
        cumulative_internal_cutbacks=0,
    )
    meta = {
        "source_job_id": "1429465.mmaster02",
        "source_inp": str(inp_path.relative_to(REPO_ROOT)).replace("\\", "/"),
        "source_inp_sha256": _sha256_upper(inp_path),
        "snapshot_step": ckpt_step,
        "snapshot_inc": ckpt_inc,
        "snapshot_step_time": float(snap["step_time"]),
        "snapshot_imix8_verified": bool(snap["imix8_digest_verified"]),
        "u2_mm": u2_mm,
        "odb_rp_rf2_kN": odb_rp_rf2,
        "discrete_donor_rf2_top_kN": rf2_top_discrete,
        "discrete_donor_rf2_bot_kN": rf2_bot_discrete,
        "donor_e_elastic_kNmm": float(donor_mech["elastic_energy_degraded"]),
        "donor_e_fracture_kNmm": float(donor_mech["fracture_energy_at2"]),
        "donor_e_total_kNmm": float(donor_mech["total_internal_energy"]),
        "donor_h_integral": float(sum(donor_mech["gp_weights"][k] * gp_h[k] for k in gp_h)),
        "donor_pos_m_integral": float(donor_mech["pos_m_integral"]),
        "donor_max_d": float(max(d_node.values())),
        "donor_nodes": len(mesh_raw["nodes"]),
        "donor_quads": len(mesh_raw["quads"]),
        "donor_tris": len(mesh_raw["tris"]),
        "donor_active_gps": len(gp_h),
    }
    return donor_state, meta


def run_snapshot_fix13_transfer_verification(
    donor_state: aic.CommittedState,
    donor_meta: Dict[str, Any],
    allowed_max_level: int = 1,
) -> Dict[str, Any]:
    """
    Runs causal FIX-13 refinement on donor_state and evaluates three GP-history transfer
    operators + real sparse Q4/T3 fixed-load re-equilibration side by side.
    """
    cfg = aic.ControllerConfig(remesh_enabled=True, max_remesh_cycles=1, allowed_max_level=allowed_max_level)
    ok_rm, prep, note = aic.evaluate_causal_refinement_and_transfer(donor_state, cfg)
    if not ok_rm or prep is None:
        raise RuntimeError(f"Causal FIX-13 refinement did not trigger: {note}")
    base_transferred, cert, marked = prep

    d_mesh_dict = _mesh_to_transfer_dict(donor_state.mesh)
    r_mesh_dict = _mesh_to_transfer_dict(base_transferred.mesh)
    slit_y = float(donor_state.mesh.slit_y if donor_state.mesh.slit_y is not None else 0.50)
    slit_a0 = float(donor_state.mesh.slit_a0 if donor_state.mesh.slit_a0 is not None else 0.50)

    # 1. Precompute receiver mechanics & POS_M on prolonged (u, d)
    r_mech = cand.compute_receiver_gp_mechanics_and_energies(
        receiver_mesh=r_mesh_dict,
        u_nodal=base_transferred.u_disp,
        d_nodal=base_transferred.d_node,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )

    # 2. Evaluate three transfer operators
    h_legacy = _legacy_gap_tg06_buggy_transfer(
        d_mesh_dict, donor_state.gp_h, r_mesh_dict, slit_y=slit_y, slit_a0=slit_a0, bin_size=0.01
    )
    cand_full = cand.transfer_and_project_receiver_state(
        donor_mesh=d_mesh_dict,
        donor_history_dict=donor_state.gp_h,
        receiver_mesh=r_mesh_dict,
        receiver_u_nodal=base_transferred.u_disp,
        receiver_d_nodal=base_transferred.d_node,
        limiter_mode="convex_clamp",
        slit_y=slit_y,
        slit_a0=slit_a0,
        bin_size=0.01,
        E_GPa=osh.E_GPA,
        nu=osh.NU,
        Gc=osh.GC,
        l0=osh.L0,
        k_res=osh.K_RES,
    )
    h_fixed_raw = cand_full["transferred_history_raw_dict"]
    h_fixed_posm = cand_full["consistent_history_dict"]

    lift_dist = _summarize_lift_distribution(
        h_fixed_raw, h_fixed_posm, base_transferred.mesh.quads, base_transferred.mesh.tris
    )

    # Quantify exact legacy GAP-TG-06 attenuation on receiver GPs mapped from donor triangles
    legacy_vs_fixed_diffs = [h_fixed_raw[k] - h_legacy[k] for k in sorted(h_fixed_raw)]
    legacy_attenuated_count = sum(1 for x in legacy_vs_fixed_diffs if x > 1e-12)
    legacy_max_attenuation = float(max(legacy_vs_fixed_diffs)) if legacy_vs_fixed_diffs else 0.0
    legacy_h_int = float(sum(r_mech["gp_weights"][k] * h_legacy[k] for k in h_legacy))
    fixed_raw_h_int = float(sum(r_mech["gp_weights"][k] * h_fixed_raw[k] for k in h_fixed_raw))
    fixed_posm_h_int = float(sum(r_mech["gp_weights"][k] * h_fixed_posm[k] for k in h_fixed_posm))

    # 3. Evaluate BOTH single-pass fixed-H re-equilibration (RealMixedReeqBackend)
    #    AND full coupled staggered re-equilibration (RealStaggeredCase1Backend)
    #    to separate fixed-H continuity from supercritical crack-tip propagation.
    backend_single = osh.RealMixedReeqBackend()
    backend_staggered = osh.RealStaggeredCase1Backend()
    donor_rf2 = float(donor_state.rf2_kN)
    donor_eel = float(donor_state.e_elastic_kNmm)
    donor_efr = float(donor_state.e_fracture_kNmm)
    donor_etot = donor_eel + donor_efr

    def _summarize_reeq(tr_state: aic.CommittedState, h_map: Dict[Tuple[int, int], float], reeq: aic.TrialStepResult) -> Dict[str, Any]:
        admissible, adm_metrics, adm_reasons = aic.check_matched_load_remesh_admissibility(
            donor_state, tr_state, reeq, cert
        )
        dd_vals = [float(reeq.d_node[n] - tr_state.d_lb[n]) for n in tr_state.d_lb]
        dh_vals = [float(reeq.gp_h[k] - tr_state.gp_h[k]) for k in tr_state.gp_h]
        d_heal_viol = sum(1 for x in dd_vals if x < -aic.TOL_IRREV)
        h_heal_viol = sum(1 for x in dh_vals if x < -aic.TOL_IRREV)
        pre_posm_viol = [max(0.0, r_mech["pos_m_dict"][k] - h_map[k]) for k in h_map]
        reeq_mech = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=r_mesh_dict,
            u_nodal=reeq.u_disp,
            d_nodal=reeq.d_node,
            E_GPa=osh.E_GPA,
            nu=osh.NU,
            Gc=osh.GC,
            l0=osh.L0,
            k_res=osh.K_RES,
        )
        post_posm_viol = [max(0.0, reeq_mech["pos_m_dict"][k] - reeq.gp_h[k]) for k in reeq.gp_h]
        e_tot_reeq = float(reeq.e_elastic_kNmm + reeq.e_fracture_kNmm)
        return {
            "converged": bool(reeq.converged),
            "admissible": bool(admissible),
            "admissibility_reasons": list(adm_reasons),
            "internal_iters": int(reeq.internal_iters),
            "pre_reeq_h_integral": float(sum(r_mech["gp_weights"][k] * h_map[k] for k in h_map)),
            "pre_reeq_posm_violation_count": int(sum(1 for x in pre_posm_viol if x > 1e-15)),
            "pre_reeq_posm_violation_max": float(max(pre_posm_viol)),
            "post_reeq_posm_violation_max": float(max(post_posm_viol)),
            "rf2_kN": float(reeq.rf2_kN),
            "force_change_pct_vs_donor": 100.0 * (float(reeq.rf2_kN) - donor_rf2) / max(abs(donor_rf2), 1e-12),
            "e_elastic_kNmm": float(reeq.e_elastic_kNmm),
            "elastic_energy_change_pct_vs_donor": 100.0 * (float(reeq.e_elastic_kNmm) - donor_eel) / max(abs(donor_eel), 1e-12),
            "e_fracture_kNmm": float(reeq.e_fracture_kNmm),
            "fracture_energy_change_pct_vs_donor": 100.0 * (float(reeq.e_fracture_kNmm) - donor_efr) / max(abs(donor_efr), 1e-12),
            "e_total_kNmm": e_tot_reeq,
            "total_energy_change_pct_vs_donor": 100.0 * (e_tot_reeq - donor_etot) / max(abs(donor_etot), 1e-12),
            "max_d_after_reeq": float(max(reeq.d_node.values())),
            "mech_free_res_kN": float(reeq.mech_free_res_kN),
            "phase_kkt_res_kNmm": float(reeq.phase_kkt_res_kNmm),
            "d_healing_violations_gt_1e7": int(d_heal_viol),
            "h_healing_violations_gt_1e7": int(h_heal_viol),
            "min_dd_vs_prolonged": float(min(dd_vals)),
            "min_dh_vs_transferred": float(min(dh_vals)),
            "admissibility_metrics": adm_metrics,
        }

    variant_results: Dict[str, Any] = {}
    for vname, h_map in (
        ("A_legacy_gap_tg06_buggy", h_legacy),
        ("B_gap_tg06_fixed_only", h_fixed_raw),
        ("C_gap_tg06_fixed_plus_posm_lift", h_fixed_posm),
    ):
        tr_state = base_transferred.clone()
        tr_state.gp_h = dict(h_map)
        reeq_single = backend_single.solve_fixed_load_reequilibration(tr_state.clone())
        reeq_stag = backend_staggered.solve_fixed_load_reequilibration(tr_state.clone())
        variant_results[vname] = {
            "single_pass_fixed_h_reeq": _summarize_reeq(tr_state, h_map, reeq_single),
            "full_staggered_coupled_reeq": _summarize_reeq(tr_state, h_map, reeq_stag),
        }

    return {
        "schema": "ISOLATED_TRANSFER_FIX_REAL_SNAPSHOT_VERIFICATION_V1",
        "live_code_edits": 0,
        "donor_metadata": donor_meta,
        "fix13_receiver_mesh": {
            "marked_parent_elements": len(marked),
            "receiver_nodes": len(base_transferred.mesh.nodes),
            "receiver_quads": len(base_transferred.mesh.quads),
            "receiver_tris": len(base_transferred.mesh.tris),
            "receiver_active_gps": len(h_fixed_posm),
            "hanging_ties": len(base_transferred.mesh.hanging_ties),
            "continuum_certification_status": cert["status"],
            "certified_area_fraction": float(cert["certified_area_fraction"]),
        },
        "pre_reeq_prolonged_mechanics": {
            "domain_area": float(r_mech["domain_area"]),
            "elastic_energy_degraded_kNmm": float(r_mech["elastic_energy_degraded"]),
            "fracture_energy_at2_kNmm": float(r_mech["fracture_energy_at2"]),
            "total_internal_energy_kNmm": float(r_mech["total_internal_energy"]),
            "pos_m_integral": float(r_mech["pos_m_integral"]),
            "legacy_gap_tg06_h_integral": legacy_h_int,
            "gap_tg06_fixed_raw_h_integral": fixed_raw_h_int,
            "gap_tg06_fixed_plus_posm_h_integral": fixed_posm_h_int,
            "legacy_attenuated_gp_count": int(legacy_attenuated_count),
            "legacy_max_attenuation": legacy_max_attenuation,
        },
        "transfer_diagnostics": cand_full["transfer_diagnostics"],
        "pos_m_energy_and_consistency_accounting": cand_full["energy_and_consistency_accounting"],
        "h_lift_magnitude_distribution": lift_dist,
        "variant_reequilibration_comparison": variant_results,
    }


def main() -> int:
    inp_path = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P0_case1_c00_exp5_r1_donor_v5_entryq/solve/PK_C1_C00_EXP5R1_DONOR_V5.inp"
    )
    ev_dir = Path(
        r"C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev\P0_CASE1_V5"
    )
    donor_state, donor_meta = load_real_1429465_donor_state(inp_path, ev_dir)
    report = run_snapshot_fix13_transfer_verification(donor_state, donor_meta, allowed_max_level=1)
    out_json = THIS_DIR / "REAL_1429465_SNAPSHOT_FIX13_TRANSFER_REPORT_20261217.json"
    out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", out_json, "SHA256:", _sha256_upper(out_json))
    for k, vdict in report["variant_reequilibration_comparison"].items():
        for mode, v in vdict.items():
            print(
                f"VARIANT {k} [{mode}]: conv={v['converged']} adm={v['admissible']} "
                f"RF2={v['rf2_kN']:.6f} ({v['force_change_pct_vs_donor']:+.3f}%) "
                f"E_el={v['e_elastic_kNmm']:.6e} ({v['elastic_energy_change_pct_vs_donor']:+.3f}%) "
                f"E_fr={v['e_fracture_kNmm']:.6e} ({v['fracture_energy_change_pct_vs_donor']:+.3f}%) "
                f"max_d={v['max_d_after_reeq']:.4f} heal_d={v['d_healing_violations_gt_1e7']} "
                f"heal_h={v['h_healing_violations_gt_1e7']} pre_posm={v['pre_reeq_posm_violation_count']} "
                f"post_posm={v['post_reeq_posm_violation_max']:.2e} mech={v['mech_free_res_kN']:.2e} kkt={v['phase_kkt_res_kNmm']:.2e}"
            )
    print("H_LIFT_DIST:", json.dumps(report["h_lift_magnitude_distribution"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
