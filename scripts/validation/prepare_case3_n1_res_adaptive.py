# -*- coding: utf-8 -*-
"""
Prepare Live Non-Matching Causal Adaptive Remeshing Cycle 1: N0_RES -> N1_RES (INCR_U).

Inputs (authentic live 1426939.mmaster02 donor state, zero substitution):
  - models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/PK_C3_N0_RES_DONOR.inp
  - results/validation/evidence_stage_n2_1426939_n0_res_solve/PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz

Outputs:
  - models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n1_res_adaptive/
      PK_C3_N1_RES_INCR_U.inp
      PK_C3_N1_RES_INCR_U_transferred_state.npz
      f42_mixed_uel_v3_r2_incr_u.for
      submit_M1_MC_C3_N1_RES_DC.pbs
      submit_M1_MC_C3_N1_RES_SOLVE.pbs
      M1_MC_C3_N1_RES_AUTHORIZATION.json
      n1_res_preparation_audit.json
      f1852_marking_ids.json

Also runs the offline sparse coupled PDAS fixed-load Hold verification to measure
predicted Hold RF2 continuity against the frozen <= 5.0% acceptance gate BEFORE
any live HPC submission is requested. Zero PBS submissions are executed here.
"""

from __future__ import division, print_function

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

sl = std.sl
n3 = std.n3

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
DONOR_INP = os.path.join(PKG312_DIR, "n0_resolved_donor", "PK_C3_N0_RES_DONOR.inp")
DONOR_NPZ = os.path.join(
    REPO_ROOT,
    "results",
    "validation",
    "evidence_stage_n2_1426939_n0_res_solve",
    "PK_C3_N0_RES_DONOR_causal_checkpoint_state.npz",
)
UEL_INCR_SRC = os.path.join(PKG312_SRC, "f42_mixed_uel_v3_r2_incr_u.for")
OUT_DIR = os.path.join(PKG312_DIR, "n1_res_adaptive")


def _compute_common_point_audit(d_nodes, d_quads, d_tris, d_d, d_lb, d_u, r_nodes, r_quads, r_tris, r_d, r_lb, r_u):
    """Evaluate donor vs receiver fields on receiver nodes + receiver element centroids + donor nodes."""
    r_p_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    d_p_nids = sorted(set(n for c in list(d_quads.values()) + list(d_tris.values()) for n in c))

    # Build sample coordinates: receiver phase nodes + receiver element centroids + donor phase nodes
    pts = [r_nodes[n] for n in r_p_nids]
    for dct in (r_quads, r_tris):
        for conn in dct.values():
            xs = [r_nodes[n][0] for n in conn]
            ys = [r_nodes[n][1] for n in conn]
            pts.append((sum(xs) / len(xs), sum(ys) / len(ys)))
    pts.extend(d_nodes[n] for n in d_p_nids)
    pts_arr = np.array(pts, dtype=np.float64)

    d_d_eval, ok_dd = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_d, pts_arr)
    r_d_eval, ok_rd = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_d, pts_arr)
    d_lb_eval, ok_dlb = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_lb, pts_arr)
    r_lb_eval, ok_rlb = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_lb, pts_arr)

    d_u1 = {n: d_u[n][0] for n in d_p_nids}
    d_u2 = {n: d_u[n][1] for n in d_p_nids}
    r_u1 = {n: r_u[n][0] for n in r_p_nids}
    r_u2 = {n: r_u[n][1] for n in r_p_nids}
    du1_e, oku1 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u1, pts_arr)
    ru1_e, oku2 = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_u1, pts_arr)
    du2_e, oku3 = sl._eval_fe_field_at_points(d_nodes, d_quads, d_tris, d_u2, pts_arr)
    ru2_e, oku4 = sl._eval_fe_field_at_points(r_nodes, r_quads, r_tris, r_u2, pts_arr)

    valid = ok_dd & ok_rd & ok_dlb & ok_rlb & oku1 & oku2 & oku3 & oku4
    if not np.all(valid):
        raise RuntimeError("Incomplete common-point evaluation coverage: %d/%d" % (int(np.sum(valid)), len(pts_arr)))

    lb_diff = r_lb_eval - d_lb_eval
    d_diff = r_d_eval - d_d_eval
    return {
        "sample_count": int(len(pts_arr)),
        "coverage_pct": 100.0,
        "min_lb_diff_r_minus_d": float(np.min(lb_diff)),
        "max_lb_diff_r_minus_d": float(np.max(lb_diff)),
        "min_d_diff_r_minus_d": float(np.min(d_diff)),
        "max_abs_d_diff": float(np.max(np.abs(d_diff))),
        "max_abs_u1_diff_mm": float(np.max(np.abs(ru1_e - du1_e))),
        "max_abs_u2_diff_mm": float(np.max(np.abs(ru2_e - du2_e))),
        "healing_gate_1e7_passed": bool(float(np.min(lb_diff)) >= -1.0e-7),
    }


def _compute_energy_direct(nodes, quads, tris, u_by_nid, d_by_nid, lb_by_nid, lam_by_nid, h_gp, props_mat):
    """Compute exact frozen UEL elastic + fracture energy directly via stage_l_full_scale."""
    p_nids = sorted(set(n for c in list(quads.values()) + list(tris.values()) for n in c))
    ub1 = {n: 1.0 for n in p_nids}
    asm = sl.assemble_combined_system_residuals_fast(
        nodes, quads, tris, props_mat, u_by_nid, d_by_nid, h_gp, lb_by_nid, ub1, lam_by_nid, pen_c=1.0
    )
    ee = float(asm["e_elas_total"])
    ef = float(asm["e_frac_total"])
    return {"e_elastic_kNmm": ee, "e_fracture_kNmm": ef, "e_total_kNmm": ee + ef}


def build_n1_res_adaptive():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    donor = std.load_verified_donor_state(DONOR_INP, DONOR_NPZ)
    dm = donor["mesh"]
    d_p_nids = sorted(set(n for c in list(dm["quads"].values()) + list(dm["tris"].values()) for n in c))
    u2_hold = float(donor["terminal_u2_mm"])
    rf2_donor = float(donor["terminal_rf2_kN"])

    print(
        f"[N1_RES] Loaded verified N0_RES donor ({donor['terminal_step']},{donor['terminal_increment']}): "
        f"{len(dm['quads'])+len(dm['tris'])} elems, u2={u2_hold:.8f} mm, RF2={rf2_donor:.8f} kN",
        flush=True,
    )

    # 1. Causal F1852_MEASURED_DRIVER conformal refinement with isotropic R=3.0 mm causal front halo
    # (strictly centered on measured d >= 0.5 nodes from live 1426939.mmaster02, ZERO future corridor!)
    rem = std.generate_f1852_conformal_receiver_mesh(
        dm["nodes"], dm["quads"], dm["tris"],
        donor["d_by_nid"],
        donor_u_by_nid=donor["u_by_nid"],
        donor_lb_by_nid=donor["lb_by_nid"],
        nsets=dm["nsets"],
        equations=dm["equations"],
        l0_mm=0.285,
        h_bg_mm=2.0,
        max_levels=3,
        causal_halo_radius_mm=3.0,
        halo_h_target_mm=0.5 * 0.285,
    )
    r_nodes, r_quads, r_tris, r_nsets, r_eqs = (
        rem["nodes"], rem["quads"], rem["tris"], rem["nsets"], rem["equations"]
    )
    r_p_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    n_donor_elems = len(dm["quads"]) + len(dm["tris"])
    n_recv_elems = len(r_quads) + len(r_tris)
    print(
        f"[N1_RES] Conformal F1852 receiver mesh: {n_donor_elems} -> {n_recv_elems} elems "
        f"(+{n_recv_elems - n_donor_elems}, core_h_max={rem['core_h_max_mm']:.4f} mm, "
        f"passes={rem['pass_records']})",
        flush=True,
    )

    # 2. Frozen shared GP history transfer (6B421EB1...)
    h_recv, gp_stats = std.pkg297_r2.transfer_gp_history(
        {"nodes": dm["nodes"], "quads": dm["quads"], "tris": dm["tris"]},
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
    print(
        f"[N1_RES] GP transfer complete: {len(h_recv)} GPs, coverage={gp_stats['gp_coverage_pct']}%, "
        f"fallbacks={gp_stats['fallback_total_count']}",
        flush=True,
    )

    # 3. Ensure exact RP displacement on receiver u_by_nid
    r_u = {int(n): (float(rem["u_by_nid"][n][0]), float(rem["u_by_nid"][n][1])) for n in r_nodes}
    r_u[int(r_nsets["N_RP"][0])] = (0.0, u2_hold)

    # 4. Common-point irreversibility & transfer continuity audit
    cp_aud = _compute_common_point_audit(
        dm["nodes"], dm["quads"], dm["tris"], donor["d_by_nid"], donor["lb_by_nid"], donor["u_by_nid"],
        r_nodes, r_quads, r_tris, rem["d_by_nid"], rem["lb_by_nid"], r_u,
    )
    if not cp_aud["healing_gate_1e7_passed"]:
        raise RuntimeError("Common-point healing gate failed: %s" % cp_aud)
    print("[N1_RES] Common-point audit:", json.dumps(cp_aud), flush=True)

    # 5. Mapping energy audit (CASE3-ENERGY-01 OPEN)
    e_donor = _compute_energy_direct(
        dm["nodes"], dm["quads"], dm["tris"], donor["u_by_nid"], donor["d_by_nid"],
        donor["lb_by_nid"], donor["lam_by_nid"], donor["h_gp"], PROPS_MAT,
    )
    r_lam_zero = {n: 0.0 for n in r_p_nids}
    e_mapped = _compute_energy_direct(
        r_nodes, r_quads, r_tris, r_u, rem["lb_by_nid"],
        rem["lb_by_nid"], r_lam_zero, h_recv, PROPS_MAT,
    )
    e_map_diff = e_mapped["e_total_kNmm"] - e_donor["e_total_kNmm"]
    e_map_rel_pct = 100.0 * e_map_diff / e_donor["e_total_kNmm"] if e_donor["e_total_kNmm"] > 0 else 0.0
    print(f"[N1_RES] Mapping energy: donor={e_donor['e_total_kNmm']:.8f}, mapped={e_mapped['e_total_kNmm']:.8f}, diff={e_map_diff:+.3e} ({e_map_rel_pct:+.4f}%)", flush=True)

    # 6. Offline coupled PDAS fixed-load Hold verification on EXACT live N0_RES -> N1_RES pair!
    print("[N1_RES] Running offline sparse coupled PDAS Hold equilibrium proof...", flush=True)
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
        max_stag=100,
        tol_dd=1e-10,
    )
    hf = hold_res["final"]
    rf2_hold = float(hf["rf2_kN"])
    rf2_diff_kN = rf2_hold - rf2_donor
    rf2_rel_pct = float(hf["rel_diff_pct"])
    hold_iters = len(hold_res["history"])
    hold_converged = bool(hold_iters < 100 and float(hf["ru_free_max_kN"]) <= 1e-7 and float(hf["stat_inf_kNmm"]) <= 1e-6 and float(hf["phi_inf_kNmm"]) <= 1e-6)
    hold_within_5pct = (abs(rf2_rel_pct) <= 5.0)
    print(
        f"[N1_RES] OFFLINE COUPLED HOLD PROOF: donor RF2={rf2_donor:.6f} kN -> receiver Hold RF2={rf2_hold:.6f} kN "
        f"(diff={rf2_diff_kN:+.6f} kN, {rf2_rel_pct:+.4f}%, iters={hold_iters}, "
        f"converged={hold_converged}, within_5pct={hold_within_5pct}, "
        f"ru={hf['ru_free_max_kN']:.2e}, stat={hf['stat_inf_kNmm']:.2e}, phi={hf['phi_inf_kNmm']:.2e})",
        flush=True,
    )

    # 7. Write 2-step INCR_U receiver deck (Step-1-Hold du2=0 + Step-2-Advance RIKS du2=+0.01 mm, INC=800)
    inp_name = "PK_C3_N1_RES_INCR_U.inp"
    inp_path = os.path.join(OUT_DIR, inp_name)
    npz_path = os.path.join(OUT_DIR, "PK_C3_N1_RES_INCR_U_transferred_state.npz")
    steps = std.build_incremental_u_step_lines_validated(
        delta_u2_mm=0.01,
        rp_nid=int(r_nsets["N_RP"][0]),
        advance_inc_limit=800,
        riks_init_arc=0.02,
        riks_max_arc=0.01,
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
        heading="PK_C3_N1_RES_INCR_U: LIVE CAUSAL F1852 CYCLE 1 (N0_RES 1426939 -> N1_RES, INCR_U)",
    )
    _save_state_npz(
        npz_path, r_nodes, r_p_nids, r_u, rem["d_by_nid"], rem["lb_by_nid"],
        {n: 0.0 for n in r_p_nids}, h_recv, donor, d_base_by_nid=rem["lb_by_nid"],
    )
    val_res = _validate_incr_u_inp_strict(inp_path, n_recv_elems, len(r_p_nids))
    mesh_aud = n3.audit_mesh_identity_and_quality_m3(r_nodes, r_quads, r_tris, val_res["inp_sha256"], l0_mm=0.285)

    # Save exact discrete F1852 marking IDs for authentic visualization (REV312-B10)
    ind0 = rem["f1852_initial_indicator"]
    marking_p = os.path.join(OUT_DIR, "f1852_marking_ids.json")
    with open(marking_p, "w", encoding="utf-8") as mf:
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

    # 8. Write qualified HPC bundle (ZERO live submissions!)
    rf2_lo = rf2_donor * 0.95
    rf2_hi = rf2_donor * 1.05
    hpc = ctrl.write_n2_hpc_bundle(
        OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n1_res_adaptive",
        dc_job_id="M1_MC_C3_N1_RES_DC",
        solve_job_id="M1_MC_C3_N1_RES_SOLVE",
        inp_name=inp_name,
        uel_src_path=UEL_INCR_SRC,
        adapter="mode1-case3-methodc-incr-u-v1",
        hypothesis=(
            "Causal F1852 non-matching conformal refinement N0_RES (%d elems) -> N1_RES (%d elems) "
            "from live 1426939.mmaster02 checkpoint (%d,%d) with verified INCR_U (244B5A2C...) and shared GP transfer "
            "(6B421EB1...) satisfies frozen <=5.0%% fixed-load Hold RF2 continuity (offline coupled prediction %+.4f%%) "
            "and demonstrates genuine post-remesh spatial crack propagation during Step-2-Advance RIKS (INC=800)."
            % (n_donor_elems, n_recv_elems, donor["terminal_step"], donor["terminal_increment"], rf2_rel_pct)
        ),
        dc_job_stem="PK_C3_N1_RES_INCR_U_DC",
        solve_job_stem="PK_C3_N1_RES_INCR_U",
        manifest_filename="M1_MC_C3_N1_RES_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=122,
        solve_walltime_hours=4,
        acceptance_text=(
            "Live non-matching causal adaptive cycle 1 (N0_RES 1426939 -> N1_RES, INCR_U 244B5A2C...): "
            "Step-1-Hold *STATIC at du2=0.0 (physical u2=%.15f mm) must satisfy RF2 within [%.6f, %.6f] kN "
            "(<=5.0%% vs donor %.6f kN), all 7 frozen residual gates (mech/dir/rp<=1e-7, mpc<=1e-12, stat/phi<=1e-6, "
            "feas<=1e-7), exact physical [0,1] bounds, zero healing <=1e-7, 100%% node/GP LOP2_COMMIT coverage; "
            "trailing Step-2-Advance *STATIC, RIKS (du2=+0.01 mm, INC=800) must demonstrate verified forward spatial "
            "crack propagation ahead of Hold tip; Advance rejected if Hold fails; CASE3-ENERGY-01 remains OPEN."
            % (u2_hold, rf2_lo, rf2_hi, rf2_donor)
        ),
        dc_purpose="Case 3 N1_RES causal non-matching INCR_U datacheck (1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N1_RES causal non-matching INCR_U Hold + RIKS Advance solve (1 CPU, 16 GB, 4 h)",
    )

    gp_clean = {str(k): v for k, v in gp_stats.items() if not isinstance(v, (dict, list))}
    audit_out = {
        "schema": "PKG312_N1_RES_ADAPTIVE_PREPARATION_AUDIT_V1",
        "donor_pbs_job_id": "1426939.mmaster02",
        "donor_step_inc": [donor["terminal_step"], donor["terminal_increment"]],
        "donor_inp_sha256": donor["inp_sha256"],
        "donor_npz_sha256": donor["npz_sha256"],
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
        "pass_records": rem["pass_records"],
        "core_h_max_mm": rem["core_h_max_mm"],
        "core_h_over_l0": rem["core_h_max_mm"] / 0.285,
        "quality_summary": rem["quality_summary"],
        "transition_centroid_guards_total": rem["transition_centroid_guards_total"],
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
        "deck_validation": val_res,
        "mesh_audit_m3": mesh_aud,
        "npz_sha256": std.compute_sha256(npz_path),
        "uel_incr_u_sha256": std.compute_sha256(UEL_INCR_SRC),
        "hpc_manifest_path": hpc["manifest_path"],
        "hpc_manifest_sha256": hpc["manifest_sha256"],
        "preparation_runtime_seconds": round(time.time() - t0, 2),
    }
    aud_p = os.path.join(OUT_DIR, "n1_res_preparation_audit.json")
    with open(aud_p, "w", encoding="utf-8", newline="\n") as af:
        json.dump(audit_out, af, indent=2)
    print(f"[N1_RES] COMPLETE in {audit_out['preparation_runtime_seconds']}s -> {aud_p}", flush=True)
    return audit_out


if __name__ == "__main__":
    build_n1_res_adaptive()
