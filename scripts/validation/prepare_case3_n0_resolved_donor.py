# -*- coding: utf-8 -*-
"""
Prepare Case 3 Geometrically Notch-Resolved Virgin Donor (N0_RES) Package
=========================================================================
Purpose:
  Build a purely geometric, causal initial-notch-refined Case 3 donor mesh
  (refined to h <= l0/2 = 0.1425 mm strictly around the known geometric notch
  tip (10.0, 70.0) mm with radius R_notch_mm; ZERO future crack-path knowledge!)
  using the frozen Package 304 coupled constrained UEL (DF936C9F7D970902...),
  unchanged Case 3 material parameters (E=210 kN/mm^2, nu=0.30, Gc=0.00228 kN/mm,
  l0=0.285 mm, k_res=1e-7, thickness=1 mm, plane strain), and exact validated
  8-field ROTATION controls.

Why:
  Live Control-A (1426917.mmaster02) verified INCR_U_MODE exact same-mesh Hold
  identity (+8.50e-14% RF2 diff, 1 iter) and 300-inc RIKS snap-back traversal
  (0 cutbacks, +0.943 mm crack growth). Offline coupled probes proved that the
  original coarse N1 donor (h ~ 0.65-1.0 mm = 2.3-3.5*l0 at tip x=12.32 mm)
  exhibits an intrinsic coarse-to-fine fracture-toughness jump (-12.5%) when
  refined retroactively. Starting from a notch-resolved N0_RES donor and
  triggering proactive causal F1852 remeshing while the active crack tip retains
  a resolved buffer margin eliminates this coarse-donor toughness jump and
  enables multi-cycle Method C adaptive remeshing (N0_RES -> N1_RES -> N2_RES)
  with |Delta RF2| << 5.0% at every fixed-load Hold transition.

Zero PBS submissions are executed by this script.
"""

from __future__ import division, print_function

import json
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

import conformal_f1852_remesher as cfr  # noqa: E402
import hpc_controller as ctrl  # noqa: E402
import state_transfer_and_deck as std  # noqa: E402

PROPS_MAT = (0.2850, 0.002280, 210.0, 0.30, 1.0e-7)
BASE_INP = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_n1_imfd026_r1", "PK_C3_STAGE_N1_C0_CONSTR.inp")
UEL_FROZEN = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
OUT_DIR = os.path.join(PKG312_DIR, "n0_resolved_donor")


def build_n0_res_step_lines(u2_static_mm=0.0480, u2_riks_stop_mm=0.0535, u2_riks_load_mm=0.0650, rp_nid=999999):
    """
    Validated 2-step virgin Case 3 schedule (exact match to N1 rotation controls):
      Step-1: *STATIC pre-critical ramp to u2_static_mm (below crack nucleation ~0.049 mm)
      Step-2: *STATIC, RIKS through initiation & controlled propagation up to u2_riks_stop_mm
              (stopping while crack tip remains inside resolved notch zone so the first
               proactive causal F1852 remesh snapshot is captured cleanly in .fil/snapshots).
    """
    return [
        "** ----------------------------------------------------------",
        "** STEP 1: Pre-critical constrained STATIC to u2 = %.4f mm" % u2_static_mm,
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-1, NLGEOM=NO, INC=100, UNSYMM=YES",
        "*STATIC",
        "0.05, 1.0, 1.0E-06, 0.05",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.10f" % u2_static_mm,
        "*FILE FORMAT, ASCII",
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
        "** ----------------------------------------------------------",
        "** STEP 2: Continuous constrained RIKS to u2 = %.4f mm" % u2_riks_stop_mm,
        "** ----------------------------------------------------------",
        "*STEP, NAME=Step-2, NLGEOM=NO, INC=400, UNSYMM=YES",
        "*STATIC, RIKS",
        "0.02, 1.0, 1.0E-08, 0.02, 1.0, %d, 2, %.10f" % (int(rp_nid), u2_riks_stop_mm),
        "*CONTROLS, PARAMETERS=TIME INCREMENTATION",
        "8, 12",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=DISPLACEMENT",
        "1.0E-08, 1.0E-08",
        "*CONTROLS, PARAMETERS=FIELD, FIELD=ROTATION",
        "1.0E-08, 1.0E-08, , , 1.0E-08, 1.0E-08, 1.0E-08, 1.0E-08",
        "*BOUNDARY",
        "N_LOWER_HOLE, 1, 2, 0.0",
        "N_UPPER_HOLE, 1, 1, 0.0",
        "N_RP, 1, 1, 0.0",
        "N_RP, 2, 2, %.10f" % u2_riks_load_mm,
        "*NODE FILE, FREQUENCY=1",
        "U, RF",
        "*OUTPUT, FIELD, FREQUENCY=1",
        "*NODE OUTPUT",
        "U, UR, RF, RM",
        "*ELEMENT OUTPUT, ELSET=umatelem",
        "S, MISESERI, MISESAVG, EVOL, SDV",
        "*NODE PRINT, FREQ=1, NSET=N_RP",
        "U1, U2, RF1, RF2",
        "*END STEP",
    ]


def build_package(r_notch_mm=3.0, historical_cum_pbs=120):
    os.makedirs(OUT_DIR, exist_ok=True)
    uel_sha = std.compute_sha256(UEL_FROZEN)
    if uel_sha != std.EXPECTED_UEL_V3_R2_SHA256:
        raise ValueError("Frozen Package 304 UEL mismatch: %s" % uel_sha)
    base_sha = std.compute_sha256(BASE_INP)
    if base_sha != std.EXPECTED_N1_INP_SHA256:
        raise ValueError("Base N1 geometry deck mismatch: %s" % base_sha)

    m_base = std.sl.parse_case3_mesh_and_sets_from_inp(BASE_INP)
    nodes, quads, tris, nsets, eqs = (
        m_base["nodes"], m_base["quads"], m_base["tris"], m_base["nsets"], m_base["equations"]
    )
    # Purely geometric isotropic notch-tip field around known (10.0, 70.0) mm (no future crack path!)
    d_geom = {
        nid: float(np.exp(-np.log(2.0) * (np.hypot(x - 10.0, y - 70.0) / float(r_notch_mm)) ** 2))
        for nid, (x, y) in nodes.items()
    }
    rem = cfr.generate_f1852_conformal_receiver_mesh(
        nodes, quads, tris, d_geom,
        nsets=nsets, equations=eqs,
        l0_mm=0.285, h_bg_mm=2.0, max_levels=2,
    )
    r_nodes, r_quads, r_tris = rem["nodes"], rem["quads"], rem["tris"]
    r_nsets, r_eqs = rem["nsets"], rem["equations"]
    r_phase_nids = sorted(set(n for c in list(r_quads.values()) + list(r_tris.values()) for n in c))
    n_phys = len(r_quads) + len(r_tris)

    h_zero = {(e, g): 0.0 for e in r_quads for g in range(1, 5)}
    h_zero.update({(e, 1): 0.0 for e in r_tris})
    lb_zero = {n: 0.0 for n in r_phase_nids}
    ub_one = {n: 1.0 for n in r_phase_nids}

    job_stem = "PK_C3_N0_RES_DONOR"
    inp_path = os.path.join(OUT_DIR, job_stem + ".inp")
    step_lines = build_n0_res_step_lines(rp_nid=int(r_nsets["N_RP"][0]))
    std.ml.write_case3_full_scale_v3_r2_deck_hp(
        inp_path,
        r_nodes, r_quads, r_tris, r_nsets, r_eqs,
        PROPS_MAT, h_zero, step_lines, lb_zero, ub_one,
        pen_c=1.0, commit_stat_tol=1.0e-6, commit_feas_tol=1.0e-7, snapshot_flag=1,
        heading="PK_C3_N0_RES_DONOR: GEOMETRICALLY NOTCH-RESOLVED VIRGIN CASE 3 DONOR (R=%.1fmm)" % r_notch_mm,
    )
    deck_val = std.sn.validate_serialized_stage_n_deck_strict(
        inp_path, expected_n_phys=n_phys, expected_n_u5=len(r_phase_nids), max_coord_err=1.0e-12
    )
    mesh_audit = std.n3.audit_mesh_identity_and_quality_m3(
        r_nodes, r_quads, r_tris, deck_val["inp_sha256"], l0_mm=0.285
    )

    bundle = ctrl.write_n2_hpc_bundle(
        OUT_DIR,
        remote_run_dir="/scratchtemp/pr21vyci/runs/mode1_312_case3_n0_resolved_donor",
        dc_job_id="M1_MC_C3_N0_RES_DC",
        solve_job_id="M1_MC_C3_N0_RES_SOLVE",
        inp_name=job_stem + ".inp",
        uel_src_path=UEL_FROZEN,
        adapter="mode1-case3-methodc-v1",
        dc_job_stem=job_stem + "_DC",
        solve_job_stem=job_stem,
        manifest_filename="M1_MC_C3_N0_RES_AUTHORIZATION.json",
        historical_cumulative_pbs_submissions=historical_cum_pbs,
        solve_walltime_hours=4,
        acceptance_text=(
            "Virgin geometrically notch-resolved Case 3 donor N0_RES (R_notch=%.1f mm, h/l0<=0.5 around "
            "known geometric notch (10,70) mm, frozen Package 304 UEL DF936C9F...): Step-1 *STATIC to "
            "u2=0.0480 mm + Step-2 *STATIC, RIKS to u2=0.0535 mm. Must pass all frozen residuals "
            "(mech/dir/rp<=1e-7, mpc<=1e-12, stat/phi<=1e-6), 100%% LOP2_COMMIT/GP coverage, exact "
            "terminal raw [0,1] bounds at the proactive causal remesh snapshot (buffer>=1.0 mm inside "
            "h<=l0/2 zone), and yield an authentic donor NPZ for N0_RES -> N1_RES -> N2_RES adaptive cycles."
            % r_notch_mm
        ),
        dc_purpose="Case 3 N0_RES notch-resolved virgin donor datacheck (frozen UEL DF936C9F, 1 CPU, 16 GB, 1 h)",
        solve_purpose="Case 3 N0_RES notch-resolved virgin donor solve (Step-1 STATIC + Step-2 RIKS, 1 CPU, 16 GB, 4 h)",
    )
    summary = {
        "schema": "PKG312_N0_RESOLVED_DONOR_V1",
        "r_notch_mm": float(r_notch_mm),
        "uel_sha256": uel_sha,
        "base_geometry_inp_sha256": base_sha,
        "inp_path": inp_path,
        "inp_sha256": deck_val["inp_sha256"],
        "n_quads": len(r_quads),
        "n_tris": len(r_tris),
        "n_phys_elements": n_phys,
        "n_phase_nodes": len(r_phase_nids),
        "n_all_nodes": len(r_nodes),
        "core_h_max_mm": float(rem["core_h_max_mm"]),
        "core_h_over_l0": float(rem["core_h_max_mm"] / 0.285),
        "quality_summary": rem["quality_summary"],
        "mesh_audit_M3_MESH_02": mesh_audit,
        "deck_validation": deck_val,
        "manifest_path": bundle["manifest_path"],
        "manifest_sha256": bundle["manifest_sha256"],
    }
    sum_p = os.path.join(OUT_DIR, "N0_RES_SUMMARY.json")
    with open(sum_p, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps({
        "n_phys_elements": n_phys,
        "n_phase_nodes": len(r_phase_nids),
        "core_h_over_l0": round(summary["core_h_over_l0"], 4),
        "inp_sha256": summary["inp_sha256"],
        "manifest_sha256": summary["manifest_sha256"],
    }, indent=2))
    return summary


if __name__ == "__main__":
    build_package()
