# -*- coding: utf-8 -*-
"""
scripts/validation/audit_case3_i7_energy_decomposition.py
=========================================================
Stage I7 (Offline Energy-Balance Attribution and Decomposition, 0 solver runs):
Addresses HND-METHODC-CASE3-STAGEH-LOCAL-20261208-001 findings:
  - ENERGY-ATTRIBUTION-01: Decompose the 0.01197004 kN*mm difference between the
    4-frame centroid-release estimate (0.04428175 kN*mm) and chronological response-based
    mechanical release (0.05625179 kN*mm) across C50_B Step-2 frames vs increments.
  - ENERGY-ATTRIBUTION-02: Verify consistency of C49_AUTH mechanical release (0.10909111 kN*mm).
  - ENERGY-ATTRIBUTION-03: Document the exact strain-energy expression POS_M implemented in
    f42_mixed_uel.for (clamped positive volumetric trace + full unsplit deviatoric/shear strain).
  - Preserve advancing energy gate honestly as OPEN / NON_CONSERVATIVE without artificial closure.
"""

from __future__ import division, print_function

import csv
import hashlib
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_i7_energy_decomposition.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def integrate_step2(ev_dir, job_name):
    erows = list(csv.DictReader(open(os.path.join(ev_dir, job_name + "_uel_energy_balance.csv"), "r", encoding="utf-8")))
    crows = list(csv.DictReader(open(os.path.join(ev_dir, job_name + "_chronological_rf_u2.csv"), "r", encoding="utf-8")))
    assert len(erows) == len(crows)

    step1_end = None
    step2_pts = []
    for ec, cc in zip(erows, crows):
        rec = {
            "step": int(cc["step_number"]),
            "inc": int(cc["increment"]),
            "u2": float(cc["u2_mm"]),
            "rf2": float(cc["rf2_kN"]),
            "eel": float(ec["E_elastic_kNmm"]),
            "efr": float(ec["E_fracture_kNmm"]),
            "etot": float(ec["E_total_kNmm"]),
        }
        if rec["step"] == 1:
            step1_end = rec
        elif rec["step"] == 2:
            step2_pts.append(rec)

    all_seq = [step1_end] + step2_pts
    w_ext_all = 0.0
    for i in range(1, len(all_seq)):
        w_ext_all += 0.5 * (all_seq[i - 1]["rf2"] + all_seq[i]["rf2"]) * (all_seq[i]["u2"] - all_seq[i - 1]["u2"])

    de_el_all = all_seq[-1]["eel"] - all_seq[0]["eel"]
    de_fr_all = all_seq[-1]["efr"] - all_seq[0]["efr"]
    r_mech_all = w_ext_all - de_el_all

    # Check exact discrete point correspondence at saved ODB frames (inc 1 in Step 1 -> inc 5, 10, 13 in Step 2 for C50_B)
    sparse_pts = [all_seq[0]] + [r for r in step2_pts if r["inc"] in (5, 10, 13)] if job_name == "PK_C3_PHASE4B_C50_B_AUTH_U3" else [all_seq[0], all_seq[-1]]
    w_ext_sparse = 0.0
    for i in range(1, len(sparse_pts)):
        w_ext_sparse += 0.5 * (sparse_pts[i - 1]["rf2"] + sparse_pts[i]["rf2"]) * (sparse_pts[i]["u2"] - sparse_pts[i - 1]["u2"])
    r_mech_sparse_wext = w_ext_sparse - de_el_all

    return {
        "job_name": job_name,
        "step2_increment_count": len(step2_pts),
        "all_inc_w_ext_kNmm": w_ext_all,
        "all_inc_de_el_kNmm": de_el_all,
        "all_inc_r_mech_kNmm": r_mech_all,
        "all_inc_de_fr_kNmm": de_fr_all,
        "all_inc_residual_w_minus_detot_kNmm": w_ext_all - (de_el_all + de_fr_all),
        "sparse_frame_incs": [r["inc"] for r in sparse_pts],
        "sparse_frame_w_ext_kNmm": w_ext_sparse,
        "sparse_vs_all_w_ext_quadrature_diff_kNmm": r_mech_all - r_mech_sparse_wext,
        "sparse_frame_r_mech_from_wext_kNmm": r_mech_sparse_wext,
        "points": all_seq,
    }


def main():
    c50b = integrate_step2(
        os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b", "comp_b_authentic_u3"),
        "PK_C3_PHASE4B_C50_B_AUTH_U3",
    )
    c49 = integrate_step2(
        os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b", "c49_auth_donor"),
        "PK_C3_PHASE4B_C49_AUTH_DONOR",
    )
    # Cross-check with C50_B Stage H3 4-frame value (0.04428175 kN*mm)
    r_mech_4frame_dbar = 0.04428175
    r_mech_all = c50b["all_inc_r_mech_kNmm"]
    gap_01 = r_mech_all - r_mech_4frame_dbar
    quad_w_gap = c50b["sparse_vs_all_w_ext_quadrature_diff_kNmm"]
    nonlin_4frame_gap = (c50b["sparse_frame_r_mech_from_wext_kNmm"] - r_mech_4frame_dbar)

    # Exact derivation of frozen UEL constitutive / driving expressions (lines 408-532 of f42_mixed_uel.for)
    payload = {
        "audit_id": "STAGE_I7_OFFLINE_ENERGY_DECOMPOSITION",
        "execution": {"abaqus_runs": 0, "datachecks": 0, "hpc_submissions": 0, "ssh": 0},
        "energy_attribution_01_c50b_decomposition": {
            "chronological_all_13_inc_w_ext_kNmm": c50b["all_inc_w_ext_kNmm"],
            "chronological_all_13_inc_de_el_kNmm": c50b["all_inc_de_el_kNmm"],
            "chronological_all_13_inc_r_mech_kNmm": r_mech_all,
            "chronological_all_13_inc_de_fr_kNmm": c50b["all_inc_de_fr_kNmm"],
            "chronological_all_13_inc_residual_kNmm": c50b["all_inc_residual_w_minus_detot_kNmm"],
            "saved_4_odb_frames_increments": c50b["sparse_frame_incs"],
            "saved_4_odb_frames_w_ext_trapezoid_kNmm": c50b["sparse_frame_w_ext_kNmm"],
            "saved_4_odb_frames_r_mech_from_wext_kNmm": c50b["sparse_frame_r_mech_from_wext_kNmm"],
            "saved_4_odb_frames_centroid_integral_r_mech_kNmm": r_mech_4frame_dbar,
            "total_01_discrepancy_kNmm": gap_01,
            "component_w_ext_13inc_vs_4frame_quadrature_kNmm": quad_w_gap,
            "unresolved_sparse_field_and_formulation_discrepancy_kNmm": nonlin_4frame_gap,
            "physical_interpretation": (
                "Because PK_C3_PHASE4B_C50_B_AUTH_U3.odb saved only 4 Step-2 field frames (*OUTPUT, FIELD, FREQUENCY=5: "
                "Step1-End plus Step2 inc 5, 10, 13) across a 13-increment RIKS curve with softening/reversal, "
                "4-frame trapezoidal integration omits sub-interval RIKS path work (%+.6f kN*mm), while the remaining "
                "difference (%+.6f kN*mm) represents an unresolved sparse-field integration and formulation discrepancy "
                "(centroid-degraded mechanical work vs GP history-driven phase-field evolution), not an independently closed "
                "nonlinear work measurement; both terms sum arithmetically to %.6f kN*mm."
                % (quad_w_gap, nonlin_4frame_gap, gap_01)
            ),
            "unit_convention": {
                "modulus_and_stress": "kN/mm^2 (1 GPa = 1 kN/mm^2)",
                "force": "kN",
                "displacement": "mm",
                "energy_per_1mm_thickness": "kN*mm (mJ at t=1.0 mm)",
            },
        },
        "energy_attribution_02_c49_consistency": {
            "c49_auth_step2_w_ext_kNmm": c49["all_inc_w_ext_kNmm"],
            "c49_auth_step2_de_el_kNmm": c49["all_inc_de_el_kNmm"],
            "c49_auth_step2_r_mech_kNmm": c49["all_inc_r_mech_kNmm"],
            "c49_auth_step2_de_fr_kNmm": c49["all_inc_de_fr_kNmm"],
            "c49_auth_step2_residual_kNmm": c49["all_inc_residual_w_minus_detot_kNmm"],
            "narrative_typo_corrected_in_h3_audit_script": True,
        },
        "energy_attribution_03_exact_uel_constitutive_equations": {
            "plane_strain_lame_params": {
                "C12_0": "lambda = E*nu / ((1 + nu)*(1 - 2*nu))",
                "C33_0": "mu = E / (2*(1 + nu))",
                "C11_0": "lambda + 2*mu = E*(1 - nu) / ((1 + nu)*(1 - 2*nu))",
            },
            "implemented_POS_M_lines_524_525_795_796": (
                "POS_M = 0.5*lambda*(max(0, eps_11 + eps_22))^2 + mu*(eps_11^2 + eps_22^2 + 2*eps_12^2)"
            ),
            "exact_undeg_isotropic_psi_0": (
                "psi_0 = 0.5*lambda*(eps_11 + eps_22)^2 + mu*(eps_11^2 + eps_22^2 + 2*eps_12^2)"
            ),
            "is_exact_spectral_Miehe_split": False,
            "distinction": (
                "POS_M omits only the compressive volumetric Lame term 0.5*lambda*<tr(eps)>_-^2 when tr(eps) < 0, "
                "while retaining the FULL unsplit shear/normal norm mu*(eps:eps) (including negative principal strain components). "
                "For tr(eps) >= 0, POS_M == psi_0 identically."
            ),
            "mechanical_centroid_degradation_derivative": (
                "Psi_el,e(u, d_bar_e) = ((1 - d_bar_e)^2 + k) * sum_gp w_gp * psi_0(eps_gp), where d_bar_e = (1/m)*sum_{a=1..m} d_a. "
                "Hence the exact variational derivative is dPsi_el,e/dd_a = -(2/m)*(1 - d_bar_e)*sum_gp w_gp*psi_0(eps_gp)."
            ),
            "mismatch_with_implemented_phase_residual": (
                "Implemented JTYPE=1/3 solves (K_frac + sum_e sum_gp w_gp*2*H_gp*N*N^T) d = sum_e sum_gp w_gp*2*H_gp*N, using nodal-interpolated D_PT "
                "and irreversible Gauss-point history H_gp >= POS_M instead of centroid-degraded instantaneous -(2/m)*(1-d_bar_e)*psi_0, plus staggered single-pass lag "
                "and baseline Newton trial-iterate H accumulation (UEL-HISTORY-TRIAL-01)."
            ),
            "kkt_constraint_work_note": (
                "In Package 302 UEL-v2 (JTYPE=5), ENERGY(1..8)=0 identically: Lagrange multipliers enforce box complementarity on d without "
                "injecting artificial multiplier work into ALLSE/fracture energy balance."
            ),
        },
        "energy_gate_status": "OPEN_NON_CONSERVATIVE_IN_ADVANCING_SOFTENING_STEP",
        "proposed_future_energy_consistent_variant_design_not_implemented": (
            "If separate energy closure is later authorized, replace centroid D_AVG in JTYPE=2/4 with GP-wise degradation g(N_vec . d), "
            "align driving energy psi_+ degradation split with mechanical stiffness split, and compare monolithic/staggered residual balance on Stage I benchmark."
        ),
    }
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    print("WROTE", OUT_JSON, "sha256=", sha256_file(OUT_JSON))
    print("C50_B gap_01=", gap_01, "quad_w_gap=", quad_w_gap, "nonlin_4frame_gap=", nonlin_4frame_gap)


if __name__ == "__main__":
    main()
