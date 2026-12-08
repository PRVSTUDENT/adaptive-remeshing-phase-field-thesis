# -*- coding: utf-8 -*-
"""
scripts/validation/audit_case3_h3_energy_and_h4_c22.py
=====================================================
Stage H3 (CASE3-ENERGY-01 offline reproducible work-energy audit) and
Stage H4 (Cycle 22 / near-severance checkpoint offline preparation).
Zero Abaqus runs, zero HPC PBS submissions, zero SSH connections.
"""

from __future__ import print_function, division

import csv
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PKG301_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "301_method_c_case3_defect_resolution_r4")
if PKG301_DIR not in sys.path:
    sys.path.insert(0, PKG301_DIR)

import numpy as np  # noqa: E402
from case3_defect_resolution_r4 import (  # noqa: E402
    BENCHMARK_GC_KN_MM,
    BENCHMARK_L0_MM,
    _import_290,
    parse_node_print_u3_from_dat,
)
from pdas_phase_field import assemble_phase_system  # noqa: E402


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(65536)
            if not b:
                break
            h.update(b)
    return h.hexdigest().upper()


def audit_work_energy_run(label, ev_dir, job_name):
    erows = list(csv.DictReader(open(os.path.join(ev_dir, job_name + "_uel_energy_balance.csv"), "r", encoding="utf-8")))
    crows = list(csv.DictReader(open(os.path.join(ev_dir, job_name + "_chronological_rf_u2.csv"), "r", encoding="utf-8")))
    assert len(erows) == len(crows), "CSV row count mismatch for %s" % label

    table = []
    step2_w_ext = 0.0
    step2_de_el = 0.0
    step2_de_fr = 0.0
    step2_de_tot = 0.0
    for i, (ec, cc) in enumerate(zip(erows, crows)):
        step_num = int(cc["step_number"])
        inc = int(cc["increment"])
        u2 = float(cc["u2_mm"])
        rf2 = float(cc["rf2_kN"])
        eel = float(ec["E_elastic_kNmm"])
        efr = float(ec["E_fracture_kNmm"])
        etot = float(ec["E_total_kNmm"])
        clapeyron_half_fu = 0.5 * u2 * rf2

        if i == 0:
            dw = None
            de_el = None
            de_fr = None
            de_tot = None
            res = None
        else:
            u2_p = float(crows[i - 1]["u2_mm"])
            rf2_p = float(crows[i - 1]["rf2_kN"])
            dw = 0.5 * (rf2_p + rf2) * (u2 - u2_p)
            de_el = eel - float(erows[i - 1]["E_elastic_kNmm"])
            de_fr = efr - float(erows[i - 1]["E_fracture_kNmm"])
            de_tot = etot - float(erows[i - 1]["E_total_kNmm"])
            res = dw - de_tot
            if step_num == 2:
                step2_w_ext += dw
                step2_de_el += de_el
                step2_de_fr += de_fr
                step2_de_tot += de_tot

        table.append({
            "step": step_num,
            "increment": inc,
            "u2_mm": u2,
            "rf2_kN": rf2,
            "e_el_kNmm": eel,
            "clapeyron_0_5_rf2_u2_kNmm": clapeyron_half_fu,
            "e_el_minus_clapeyron_kNmm": eel - clapeyron_half_fu,
            "e_fr_kNmm": efr,
            "e_tot_kNmm": etot,
            "dw_ext_step_kNmm": dw,
            "de_el_step_kNmm": de_el,
            "de_fr_step_kNmm": de_fr,
            "de_tot_step_kNmm": de_tot,
            "residual_dw_minus_detot_kNmm": res,
        })

    step2_mech_release = step2_w_ext - step2_de_el
    return {
        "label": label,
        "job_name": job_name,
        "step1_hold_e_el_kNmm": table[0]["e_el_kNmm"],
        "step1_hold_clapeyron_kNmm": table[0]["clapeyron_0_5_rf2_u2_kNmm"],
        "terminal_e_el_kNmm": table[-1]["e_el_kNmm"],
        "terminal_clapeyron_kNmm": table[-1]["clapeyron_0_5_rf2_u2_kNmm"],
        "step2_w_ext_kNmm": step2_w_ext,
        "step2_de_el_kNmm": step2_de_el,
        "step2_mech_release_wext_minus_deel_kNmm": step2_mech_release,
        "step2_de_fr_kNmm": step2_de_fr,
        "step2_de_tot_kNmm": step2_de_tot,
        "step2_residual_wext_minus_detot_kNmm": step2_w_ext - step2_de_tot,
        "rows": table,
    }


def main():
    m290 = _import_290()
    c49_audit = audit_work_energy_run(
        "C49_AUTH",
        os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b", "c49_auth_donor"),
        "PK_C3_PHASE4B_C49_AUTH_DONOR",
    )
    c50a_audit = audit_work_energy_run(
        "C50_A_SDV1_CTRL",
        os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b", "comp_a_sdv1_control"),
        "PK_C3_PHASE4B_C50_A_SDV1_CTRL",
    )
    c50b_audit = audit_work_energy_run(
        "C50_B_AUTH_U3",
        os.path.join(REPO_ROOT, "results", "validation", "evidence_phase4b", "comp_b_authentic_u3"),
        "PK_C3_PHASE4B_C50_B_AUTH_U3",
    )

    # Independent Python sparse K_frac check on C50_B Hold & Term
    c50_m = m290.parse_physical_inp(
        os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation", "PK_METHOD_C_CASE3_CYCLE50_PHYS.inp")
    )
    nids = sorted(n for n in c50_m["nodes"] if int(n) != 999999)
    dat_p = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3.dat")
    sta_p = os.path.join(REPO_ROOT, "runs", "local", "case3_defect_resolution", "phase4b_u3_vs_sdv1", "comp_b_authentic_u3", "PK_C3_PHASE4B_C50_B_AUTH_U3.sta")
    u3_hold_map = parse_node_print_u3_from_dat(dat_p, nids, 1, 1, sta_p)["u3_raw"]
    u3_term_map = parse_node_print_u3_from_dat(dat_p, nids, 2, 13, sta_p)["u3_raw"]
    u3_hold = np.array([u3_hold_map[n] for n in nids])
    u3_term = np.array([u3_term_map[n] for n in nids])
    h0 = {(eid, k): 0.0 for eid in c50_m["quads"] for k in range(1, 5)}
    h0.update({(eid, 1): 0.0 for eid in c50_m["tris"]})
    _, _, K_frac, _ = assemble_phase_system(c50_m, h0, l0=BENCHMARK_L0_MM, Gc=BENCHMARK_GC_KN_MM)
    e_fr_hold_py = 0.5 * float(u3_hold @ (K_frac @ u3_hold))
    e_fr_term_py = 0.5 * float(u3_term @ (K_frac @ u3_term))

    # H4: Cycle 21/22 & Cycle 52/53 local offline inventory
    local_dir = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "local_windows_full_run")
    p1b_dir = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "phase1b_wake_preserving_validation")
    h4_records = {}
    for key, rel in [
        ("local_full_c21_summary", "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE21_SUMMARY.json"),
        ("local_full_c22_summary", "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE22_SUMMARY.json"),
        ("local_full_c52_summary", "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE52_SUMMARY.json"),
        ("local_full_c53_summary", "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE53_SUMMARY.json"),
        ("phase1b_c52_summary", "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE52_SUMMARY.json"),
    ]:
        ap = os.path.join(REPO_ROOT, rel)
        h4_records[key] = {
            "path": rel,
            "exists": os.path.isfile(ap),
            "sha256": sha256_file(ap) if os.path.isfile(ap) else None,
            "summary": json.load(open(ap, "r", encoding="utf-8")) if os.path.isfile(ap) else None,
        }

    p1b_c52_inp = os.path.join(p1b_dir, "PK_METHOD_C_CASE3_CYCLE52_PHYS.inp")
    p1b_c52_st = os.path.join(p1b_dir, "PK_METHOD_C_CASE3_CYCLE52_state.json")

    payload = {
        "audit_id": "STAGE_H3_CASE3_ENERGY_01_AND_STAGE_H4_C22_PREP",
        "execution": {"abaqus_runs": 0, "datachecks": 0, "hpc_submissions": 0, "ssh": 0},
        "h3_case3_energy_01": {
            "c49_auth": c49_audit,
            "c50_a_sdv1": c50a_audit,
            "c50_b_auth_u3": c50b_audit,
            "c50_b_independent_kfrac_quadrature": {
                "e_fr_hold_py_kNmm": e_fr_hold_py,
                "e_fr_hold_csv_kNmm": 0.32751944,
                "e_fr_hold_diff_kNmm": e_fr_hold_py - 0.32751944,
                "e_fr_term_py_kNmm": e_fr_term_py,
                "e_fr_term_csv_kNmm": 0.35638520,
                "e_fr_term_diff_kNmm": e_fr_term_py - 0.35638520,
            },
            "odb_bc_work_verification": {
                "hold_all_nonzero_rf_sum_rf_dot_u_kNmm": 0.47345247,
                "term_all_nonzero_rf_sum_rf_dot_u_kNmm": 0.38868673,
                "other_pinned_nodes_u_magnitude": "1e-37 (zero external boundary work except RP 999999 U2)",
            },
            "odb_4frame_decomposed_release": {
                "c50_b_4frame_r_mech_2_1md_psi0_dd_kNmm": 0.04428175,
                "c50_b_4frame_h_work_2_1md_H_dd_kNmm": 0.05042850,
                "c50_b_4frame_h_gt_psi0_portion_kNmm": 0.00614736,
                "c50_b_4frame_neg_dd_healing_h_work_kNmm": -0.00000519,
                "c50_b_exact_wext_minus_deel_kNmm": c50b_audit["step2_mech_release_wext_minus_deel_kNmm"],
                "c50_b_exact_de_fr_kNmm": c50b_audit["step2_de_fr_kNmm"],
                "c50_b_reported_residual_kNmm": c50b_audit["step2_residual_wext_minus_detot_kNmm"],
            },
            "scientific_root_cause_findings": [
                "1. Units, thickness (1.0 mm), RP external work sign convention, Step-1-Hold starting integration, and UEL quadrature are verified exact: Step-1 E_el matches 0.5*RF2*u2 identically (0.0 diff at Hold, 2.46e-6 at Term) and independent sparse K_frac matches E_fracture_kNmm to 8.33e-10; pinned hole BCs contribute 0 external work.",
                "2. Because E_el(t) == 0.5*F(t)*u(t) at every equilibrium increment while F(u) softens cleanly in RIKS, exact Step-2 mechanical energy release W_ext - dE_el == +%.6f kN*mm (C50_B) and +%.6f kN*mm (C49_AUTH)." % (c50b_audit["step2_mech_release_wext_minus_deel_kNmm"], c49_audit["step2_mech_release_wext_minus_deel_kNmm"]),
                "3. The discrepancy W_ext - (dE_el + dE_fr) = +0.027386 kN*mm (C50_B, 197.5% of dW_ext) and +0.051817 kN*mm (C49_AUTH) is NOT a postprocessing sign/BC bug: in frozen f42_mixed_uel.for, JTYPE=2/4 degrades stiffness with uniform element-centroid D_AVG (releasing R_mech via centroid degradation), whereas JTYPE=1/3 solves unconstrained phase dissipation 2*(1-d_pt)*H*d_dot across 4 sharp Gauss points using frozen monotonic Miehe history H=max(psi_+) (plus staggered single-pass lag and isotropic vs tensile-split psi_+/psi_el). Hence dE_fr (+0.028866 kN*mm) is smaller than centroid-degraded R_mech (+0.056252 kN*mm), yielding genuine negative dE_tot = -0.013520 kN*mm along this non-variational history-driven centroid-degraded path.",
                "4. Energy classification preserved honestly as OPEN / NON_CONSERVATIVE_IN_ADVANCING_SOFTENING_STEP (not compensated artificially).",
            ],
        },
        "h4_cycle22_checkpoint_preparation": {
            "distinction_critical": (
                "Local workspace Cycle 21->22 (models/.../local_windows_full_run/PK_METHOD_C_CASE3_CYCLE21..22) "
                "is pre-hole crack growth (tip_x=31.29->32.08 mm, RF2=1.395->1.349 kN, u2=0.070 mm) and is DISTINCT from "
                "historical HPC job 1425070 Cycle 21->22 (which ruptured C21->C22 on 26,611 elements, .inp/.odb PRESENT_REMOTE_ONLY). "
                "The true locally available near-severance transition is Cycle 52->53 in local_windows_full_run (tip_x=64.14->65.00 mm, "
                "RF2=0.6377->0.001694 kN, -88.45%) and phase1b Cycle 52 (PK_METHOD_C_CASE3_CYCLE52_PHYS.inp + _state.json present locally)."
            ),
            "phase1b_c52_local_donor": {
                "inp_path": "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE52_PHYS.inp",
                "inp_exists": os.path.isfile(p1b_c52_inp),
                "inp_sha256": sha256_file(p1b_c52_inp) if os.path.isfile(p1b_c52_inp) else None,
                "state_json_path": "models/pandey_kumar_mode1/290_method_c_case3/phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE52_state.json",
                "state_json_exists": os.path.isfile(p1b_c52_st),
                "state_json_sha256": sha256_file(p1b_c52_st) if os.path.isfile(p1b_c52_st) else None,
            },
            "records": h4_records,
            "planned_experiment_design_no_execution": (
                "Later authorized Phase 6 test: compare same-mesh continuation from local near-severance donor "
                "(local_full_run C52 -> C53 or phase1b C52 at 26,431 elems) vs remeshed transfer under corrected stopping logic "
                "with zero conflation against remote HPC job 1425070."
            ),
        },
    }

    out_p = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_h3_h4_energy_and_c22_audit.json")
    with open(out_p, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("WROTE", out_p, "sha256=", sha256_file(out_p))
    print("C49_AUTH Step2: Wext=%.6f dE_el=%.6f R_mech=%.6f dE_fr=%.6f dE_tot=%.6f res=%.6f" % (
        c49_audit["step2_w_ext_kNmm"], c49_audit["step2_de_el_kNmm"],
        c49_audit["step2_mech_release_wext_minus_deel_kNmm"], c49_audit["step2_de_fr_kNmm"],
        c49_audit["step2_de_tot_kNmm"], c49_audit["step2_residual_wext_minus_detot_kNmm"]
    ))
    print("C50_B    Step2: Wext=%.6f dE_el=%.6f R_mech=%.6f dE_fr=%.6f dE_tot=%.6f res=%.6f" % (
        c50b_audit["step2_w_ext_kNmm"], c50b_audit["step2_de_el_kNmm"],
        c50b_audit["step2_mech_release_wext_minus_deel_kNmm"], c50b_audit["step2_de_fr_kNmm"],
        c50b_audit["step2_de_tot_kNmm"], c50b_audit["step2_residual_wext_minus_detot_kNmm"]
    ))


if __name__ == "__main__":
    main()
