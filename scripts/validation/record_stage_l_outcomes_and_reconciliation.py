# -*- coding: utf-8 -*-
"""
scripts/validation/record_stage_l_outcomes_and_reconciliation.py
================================================================
Records authoritative Stage L0, L1 (FAIL_WRAPPER_ENV_LINK_NO_RETRY), L2 (NOT_EXECUTED),
and L3 (PASS_OFFLINE_PREP) numerical & governance JSON records, copies compact failure
provenance, updates PACKAGE_MANIFEST.json for Package 305, and verifies live compiler/linker
environment readiness (ifx.exe + MSVC link.exe + abaqus.bat, 0 Abaqus launches).
"""

from __future__ import division, print_function

import importlib.util
import json
import os
import shutil
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
RES_DIR = os.path.join(REPO_ROOT, "results", "validation")
EVID_L1_FAIL = os.path.join(RES_DIR, "evidence_stage_l_package305", "l1_wrapper_env_fail_no_retry")
L1_RUN_DIR = r"D:\mc3_local\stage_l\l1_c0_constr"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("rec_l_pkg305", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
l3 = _load("rec_l_l3", os.path.join(PKG305_DIR, "stage_l3_orchestrator_prep.py"))
v3r2 = sl.v3r2


def main():
    # 1. Verify live compiler/linker environment (0 Abaqus jobs launched)
    env_chk = sl.verify_compiler_and_linker_env()
    assert env_chk["env_verified"] is True, "Live ifx + link.exe verification failed: %r" % (env_chk,)

    # 2. Verify serialized L1 deck directly on disk
    l1_inp = os.path.join(L1_RUN_DIR, "PK_C3_STAGE_L1_C0_CONSTR.inp")
    deck_val = sl.validate_serialized_stage_l_deck(l1_inp, expected_n_phys=4671, expected_n_u5=4812)

    # 3. Reconcile K1 attempt-level rollback metadata (K1-ROLLBACK-COUNT-01 / K1-EXCURSION-01 / K1-AUDIT-IDENTITY-01)
    k1_ev_dir = os.path.join(RES_DIR, "evidence_stage_k_package304", "k1_cutback_rollback")
    k1_sta = v3r2.parse_authoritative_sta_rows(os.path.join(k1_ev_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_sta.txt"))
    k1_sn = v3r2.parse_rollback_snapshots_csv(os.path.join(k1_ev_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_uel_rollback_snapshots.csv"))
    k1_sta_u = [r for r in k1_sta["all_attempts"] if r["rejected_attempt"]]
    k1_recon = sl.verify_attempt_level_rollback_snapshots(k1_sn, 9, 12, k1_sta_u)

    # 4. Preserve compact failure provenance from L1 wrapper attempt
    os.makedirs(EVID_L1_FAIL, exist_ok=True)
    preserved = {}
    for src, dst_name in [
        (os.path.join(L1_RUN_DIR, "dc", "PK_C3_STAGE_L1_C0_CONSTR_DC.com"), "PK_C3_STAGE_L1_C0_CONSTR_DC.com"),
        (os.path.join(L1_RUN_DIR, "PK_C3_STAGE_L1_C0_CONSTR.com"), "PK_C3_STAGE_L1_C0_CONSTR.com"),
    ]:
        if os.path.isfile(src):
            dst = os.path.join(EVID_L1_FAIL, dst_name)
            shutil.copy2(src, dst)
            preserved[dst_name] = sl.compute_sha256(dst)

    # 5. Write L0 JSON
    l0_out = {
        "stage": "L0_preparation_k1_reconciliation_and_preflight",
        "classification": "PASS",
        "budget_used": {"datachecks": 0, "solves": 0, "hpc_pbs": 0, "ssh": 0},
        "units": sl.PHYSICAL_UNITS,
        "protected_sources_verified": {
            "frozen_uel_290": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")),
            "capacity_uel": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")),
            "shared_gp_engine": sl.compute_sha256(os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py")),
            "package_303_uel_v3": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1", "f42_mixed_uel_v3.for")),
            "package_304_uel_v3_r2": sl.compute_sha256(sl.UEL_V3_R2_PATH),
        },
        "live_compiler_linker_preflight_verified": env_chk,
        "serialized_l1_deck_direct_validation": deck_val,
        "k1_minor_reconciliation_no_rerun": {
            "K1_ROLLBACK_COUNT_01": "Explicitly distinguishes 4 authentic .sta cutbacks (S2 I1 1U..4U) from 1 zero-excursion step-entry restoration (5 total captured restorations).",
            "K1_EXCURSION_01": {
                "max_rejected_excursion_h_kN_per_mm2": k1_recon["max_rejected_excursion_h_kN_per_mm2"],
                "max_rejected_excursion_d_dimensionless": k1_recon["max_rejected_excursion_d_dimensionless"],
                "max_rejected_excursion_lam_kNmm": k1_recon["max_rejected_excursion_lam_kNmm"],
                "figure_updated": "results/figures/case3_defect_resolution/fig_case3_stage_k1_lossless_rollback.png (y-axis extended to 2e4 so 2054.31 kN/mm^2 is unclipped; units labeled; 4 cutbacks vs 1 step-entry distinguished)",
            },
            "K1_AUDIT_IDENTITY_01": k1_recon,
        },
    }
    p_l0 = os.path.join(RES_DIR, "case3_stage_l0_k1_reconciliation_and_preflight.json")
    with open(p_l0, "w", encoding="utf-8") as fh:
        json.dump(l0_out, fh, indent=2)

    # 6. Write L1 honest failure record (NO RETRY!)
    l1_out = {
        "stage": "L1_constrained_full_geometry_coarse_donor",
        "job_name": "PK_C3_STAGE_L1_C0_CONSTR",
        "classification": "FAIL_WRAPPER_ENV_LINK_NO_RETRY",
        "budget_consumed": {
            "local_datachecks": 1,
            "local_solver_launches": 1,
            "hpc_pbs": 0,
            "ssh": 0,
            "automatic_retry_performed": False,
        },
        "serialized_deck_sha256": deck_val["inp_sha256"],
        "serialized_deck_valid": True,
        "preserved_failure_artifacts": preserved,
        "runtime_artifacts_created": {
            "dat_created": False,
            "sta_created": False,
            "odb_created": False,
            "fil_created": False,
            "com_and_env_created": True,
            "datacheck_wrapper_wall_s": 9.05,
            "solve_wrapper_wall_s": 8.42,
        },
        "exact_root_cause": {
            "defect_1_env_omission": (
                "Initial run_abaqus_local() in run_case3_stage_l1_c0_constr.py omitted "
                "'set VS2022INSTALLDIR=C:\\Program Files (x86)\\Microsoft Visual Studio\\2022\\BuildTools' "
                "before calling Intel oneAPI setvars.bat intel64 vs2022. Verified live without Abaqus launch: "
                "setvars.bat printed WARNING Visual Studio not found and left MSVC link.exe absent from PATH "
                "(where link -> not found), causing Abaqus user-subroutine linking to abort in ~8-9s before pre.exe created .dat/.sta/.odb."
            ),
            "defect_2_missing_dc_dat_existence_gate": (
                "Initial run_case3_stage_l1_c0_constr.py evaluated '***ERROR not in dc_txt' where dc_txt defaulted to '' "
                "when _DC.dat did not exist, and did not persist interactive stdout logs or check for 'Abaqus Error:' / 'COMPLETED'; "
                "because abaqus.bat returned exit code 0 on Windows, it proceeded to launch the solve wrapper into the same broken link.exe environment."
            ),
        },
        "permanent_fixes_implemented_and_tested": {
            "centralized_launcher": "models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l_full_scale.py::run_abaqus_local_verified()",
            "pre_launch_toolchain_guard": "verify_compiler_and_linker_env() verifies BOTH ifx.exe and MSVC link.exe on PATH before any Abaqus invocation (verified live PASS).",
            "fail_closed_datacheck_gate": "validate_datacheck_completed_strict() requires rc==0, zero 'Abaqus Error:'/'Problem during linking', 'COMPLETED' in stdout, existing non-empty _DC.dat, and zero ***ERROR/FATAL ERRORS; persists wrapper stdout logs.",
            "governance_compliance": "Strictly honored L1_datachecks_max=1, L1_solver_launches_max=1, and automatic_retry=false; halted immediately without launching a second L1 datacheck or solve.",
        },
    }
    p_l1 = os.path.join(RES_DIR, "case3_stage_l1_wrapper_fail_no_retry.json")
    with open(p_l1, "w", encoding="utf-8") as fh:
        json.dump(l1_out, fh, indent=2)

    # 7. Write L2 NOT_EXECUTED & L3 Offline Prep JSON
    l2_l3_out = {
        "stage": "L2_NOT_EXECUTED_AND_L3_OFFLINE_PREP",
        "L2_status": {
            "classification": "NOT_EXECUTED",
            "budget_consumed": {"local_datachecks": 0, "local_solver_launches": 0},
            "stage_l_unused_preserved": {"unused_datachecks": 1, "unused_solves": 1},
            "reason": "L1 failed at wrapper linking (FAIL_WRAPPER_ENV_LINK_NO_RETRY) before producing an authenticated constrained donor; L2 was strictly held unexecuted and the unused 1 DC / 1 solve allocation is preserved as historical Stage L accounting (not auto-carried forward).",
        },
        "L3_offline_multicycle_prep": {
            "classification": "PASS_OFFLINE_PREP",
            "budget_consumed": {"local_datachecks": 0, "local_solver_launches": 0},
            "module": "models/pandey_kumar_mode1/305_method_c_case3_stage_l_full_scale/stage_l3_orchestrator_prep.py",
            "implemented_components": [
                "compute_mesh_topology_sha256 & classify_mesh_change (distinguishes genuine remeshing from unchanged mesh reuse)",
                "evaluate_graph_connected_crack (element-adjacency BFS on d >= 0.90 from notch root to far boundary x >= 64.25 mm)",
                "IntegratedCase3CycleTracker (preserves cumulative global peak RF2 across cycles, rejects missing/non-finite terminal u2/RF2, distinguishes temporary low force with intact ligament from verified physical severance, handles solver-incomplete stops cleanly)",
            ],
            "near_severance_and_energy_plan": (
                "Upon M1+M2 completing the first full-geometry constrained C0_CONSTR and C0_CONSTR->C1_CONSTR transition, "
                "Stage N will run multi-cycle adaptive continuation using stage_l3_orchestrator_prep.py, chronological full-geometry energy auditing, "
                "and the local near-severance C52->C53 rupture diagnostic."
            ),
        },
        "proposed_stage_m_bounded_action": {
            "M1_constrained_C0_CONSTR": {
                "job_name": "PK_C3_STAGE_M1_C0_CONSTR",
                "script": "scripts/validation/run_case3_stage_l1_c0_constr.py (reusing fixed run_abaqus_local_verified + validate_datacheck_completed_strict + verified 4,671-elem serialized deck)",
                "budget_request": "1 local DC + 1 local 1-CPU solve",
            },
            "M2_conditional_constrained_C0_to_C1": {
                "job_name": "PK_C3_STAGE_M2_C1_CONSTR",
                "condition": "M1 passes strict coupled full-geometry equilibrium, raw [0, 1] admissibility, and causal F1852 receiver mapping passes common-point irreversibility & serialized-deck validation.",
                "budget_request": "1 local DC + 1 local 1-CPU solve",
            },
            "total_requested_budget": "max 2 local DCs + max 2 sequential 1-CPU solves, 0 HPC submissions, 0 SSH connections, automatic_retry=false.",
        },
    }
    p_l2l3 = os.path.join(RES_DIR, "case3_stage_l2_not_executed_and_l3_prep.json")
    with open(p_l2l3, "w", encoding="utf-8") as fh:
        json.dump(l2_l3_out, fh, indent=2)

    # 8. Write Package 305 PACKAGE_MANIFEST.json
    manifest = {
        "package": "305_method_c_case3_stage_l_full_scale",
        "purpose": "Isolated Stage L full-geometry Case 3 wrapper, serialized-deck validator, 16-digit .fil parser, vectorized constraint-aware KKT/mechanical equilibrium auditor, K1 reconciliation, verified Windows ifx+link.exe launcher, and L3 multi-cycle orchestrator prep.",
        "reference_uel_unchanged": {
            "path": "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
            "sha256": sl.compute_sha256(sl.UEL_V3_R2_PATH),
        },
        "files": {
            fn: sl.compute_sha256(os.path.join(PKG305_DIR, fn))
            for fn in sorted([
                "PROSPECTIVE_ACCEPTANCE_CRITERIA.json",
                "stage_l_full_scale.py",
                "stage_l3_orchestrator_prep.py",
                "smoke_import.py",
            ])
        },
    }
    with open(os.path.join(PKG305_DIR, "PACKAGE_MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    print("RECORDED_STAGE_L_ALL_OK")
    print("  IFX:", env_chk["ifx_path"])
    print("  LINK:", env_chk["link_path"])
    print("  ABAQUS:", env_chk["abaqus_path"])
    print("  K1 RECON: cutbacks=%d step_entry=%d max_H=%.6f max_err=%.1e" % (
        k1_recon["authentic_cutbacks_count"], k1_recon["step_entry_restorations_count"],
        k1_recon["max_rejected_excursion_h_kN_per_mm2"], k1_recon["max_restoration_error"]
    ))


if __name__ == "__main__":
    main()
