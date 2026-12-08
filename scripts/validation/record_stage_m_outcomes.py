# -*- coding: utf-8 -*-
"""
scripts/validation/record_stage_m_outcomes.py
=============================================
Records authoritative Stage M outcomes (M0 PASS live toolchain & fail-closed gate,
M1 FAIL_DATACHECK_NO_RETRY with 0 solves consumed, M2 NOT_EXECUTED, M3 PASS_OFFLINE_CORRECTED),
copies compact M1 DC failure evidence into results/validation/evidence_stage_m_package306/,
and writes Package 306 PACKAGE_MANIFEST.json.
"""

from __future__ import division, print_function

import importlib.util
import json
import os
import shutil
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG305_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "305_method_c_case3_stage_l_full_scale")
PKG306_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "306_method_c_case3_stage_m_full_scale")
RES_DIR = os.path.join(REPO_ROOT, "results", "validation")
M1_DC_DIR = r"D:\mc3_local\stage_m\m1_c0_constr\dc"
EVID_M1 = os.path.join(RES_DIR, "evidence_stage_m_package306", "m1_dc_coord_precision_fail_no_retry")


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sl = _load("rec_m_pkg305", os.path.join(PKG305_DIR, "stage_l_full_scale.py"))
ml = _load("rec_m_pkg306", os.path.join(PKG306_DIR, "stage_m_launcher.py"))


def main():
    os.makedirs(EVID_M1, exist_ok=True)
    preserved = {}
    for src, dst_name in [
        (os.path.join(M1_DC_DIR, "PK_C3_STAGE_M1_C0_CONSTR_DC_wrapper_stdout.log"), "PK_C3_STAGE_M1_C0_CONSTR_DC_wrapper_stdout.log"),
        (os.path.join(M1_DC_DIR, "PK_C3_STAGE_M1_C0_CONSTR_DC.dat"), "PK_C3_STAGE_M1_C0_CONSTR_DC_dat.txt"),
        (os.path.join(M1_DC_DIR, "PK_C3_STAGE_M1_C0_CONSTR_DC.msg"), "PK_C3_STAGE_M1_C0_CONSTR_DC_msg.txt"),
        (ml.STAGE_M_LEDGER_PATH, "stage_m_once_only_ledger.json"),
    ]:
        if os.path.isfile(src):
            dst = os.path.join(EVID_M1, dst_name)
            shutil.copy2(src, dst)
            preserved[dst_name] = sl.compute_sha256(dst)

    ledger = json.load(open(ml.STAGE_M_LEDGER_PATH, "r", encoding="utf-8"))
    tc = ml.verify_toolchain_strict()

    # Check Stage L directory untouched
    stage_l_untouched = (
        os.path.isfile(r"D:\mc3_local\stage_l\l1_c0_constr\PK_C3_STAGE_L1_C0_CONSTR.com")
        and not os.path.isfile(r"D:\mc3_local\stage_l\l1_c0_constr\PK_C3_STAGE_L1_C0_CONSTR.sta")
    )

    out = {
        "stage": "STAGE_M_OUTCOMES_AND_M3_FIXES",
        "recorded_at_utc": ml.utc_now_iso(),
        "units": sl.PHYSICAL_UNITS,
        "protected_sources_verified": {
            "frozen_uel_290": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "f42_mixed_uel.for")),
            "capacity_uel": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "f42_mixed_uel.for")),
            "shared_gp_engine": sl.compute_sha256(os.path.join(REPO_ROOT, "scripts", "state_transfer", "isoparametric_gp_transfer.py")),
            "package_303_uel_v3": sl.compute_sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "303_method_c_case3_uel_v3_r1", "f42_mixed_uel_v3.for")),
            "package_304_uel_v3_r2": sl.compute_sha256(ml.UEL_V3_R2_PATH),
            "stage_l_failure_dir_preserved_untouched": stage_l_untouched,
        },
        "execution_accounting": {
            "Stage_M_authorized_datachecks": 2,
            "Stage_M_authorized_solves": 2,
            "Stage_M_consumed_datachecks": 1,
            "Stage_M_consumed_solves": 0,
            "Stage_M_unused_datachecks": 1,
            "Stage_M_unused_solves": 2,
            "automatic_retry_performed": False,
            "new_hpc_pbs_submissions": 0,
            "hpc_ssh_connections": 0,
            "cumulative_pbs_submissions_preserved": 113,
            "once_only_ledger": ledger,
        },
        "M0_hardened_launcher_live_qualification": {
            "classification": "PASS_LIVE_VERIFIED_COMPILE_LINK_PRE_STANDARD_AND_FAIL_CLOSED_GATE",
            "live_toolchain": tc,
            "live_abaqus_2024_milestones_verified": [
                "FlexNet license checkout succeeded (5 tokens checked out, 9994/9999 available)",
                "Intel Fortran ifx 2026.0.0 compiled f42_mixed_uel_v3_r2.for cleanly",
                "MSVC 14.44.35207 link.exe linked standardU.dll cleanly (resolving Stage L linker blocker)",
                "Abaqus pre.exe processed all 14,154 elements (4,542 U11 + 129 U13 + 4,812 U5 + 4,671 CPE) and 19,249 model variables in 0.80s CPU with ZERO errors",
                "Abaqus standard.exe entered Analysis Datacheck and executed Package 304 UEL (0.20s CPU)",
                "Hardened L1-LAUNCHER-02 datacheck gate detected user-subroutine XIT error immediately and BLOCKED solve launch (0 solves wasted!)",
            ],
        },
        "M1_constrained_coarse_donor": {
            "job_name": "PK_C3_STAGE_M1_C0_CONSTR",
            "classification": "FAIL_DATACHECK_NO_RETRY",
            "datachecks_consumed": 1,
            "solves_consumed": 0,
            "pre_exe_cpu_s": 0.80,
            "standard_dc_cpu_s": 0.20,
            "wrapper_wall_s": ledger["reservations"]["M1_DC"]["wall_s"],
            "abq_dat_model_size": {
                "number_of_elements": 14154,
                "number_of_nodes": 4813,
                "total_variables_in_model": 19249,
            },
            "exact_root_cause_from_msg": (
                "PK_C3_STAGE_M1_C0_CONSTR_DC.msg: 'ERROR: U5 coord mismatch JELEM: 14014' triggered by "
                "f42_mixed_uel_v3_r2.for line 1595 (ABS(COORDS(2,1) - SVARS(6)) > 1.D-6). "
                "Package 305 write_case3_full_scale_v3_r2_deck() serialized *INITIAL CONDITIONS, TYPE=SOLUTION "
                "using %14.7e, which truncated Node 1 y=101.913414 mm to 1.0191341e+02 (4.0e-6 mm error > 1.0e-6 mm). "
                "This was hidden on the 4x2 mm small patch where %14.7e has 1e-7 mm resolution."
            ),
            "fix_implemented_and_unit_tested": (
                "Implemented write_case3_full_scale_v3_r2_deck_hp() using %.15e (16-digit double precision, <= 256 chars/line) "
                "and validate_serialized_u5_coord_precision() in Package 306. Verified via pytest on all 4,812 U5 nodes of the actual "
                "65x120 mm Case 3 mesh: max |dx| <= 1e-12 mm, max |dy| <= 1e-12 mm (vs 1e-6 mm UEL check), max line length <= 256 chars; "
                "and confirmed the legacy M1 deck fails validate_serialized_u5_coord_precision()."
            ),
            "preserved_evidence_sha256": preserved,
        },
        "M2_conditional_constrained_C0_to_C1": {
            "classification": "NOT_EXECUTED",
            "datachecks_consumed": 0,
            "solves_consumed": 0,
            "reason": "Strictly held per M1 failure_rules (M1 datacheck failed, 0 solves launched; 1/2 DC & 2/2 solves preserved unspent as historical Stage M accounting).",
        },
        "M3_offline_orchestrator_corrections": {
            "classification": "PASS_OFFLINE_CORRECTED",
            "module": "models/pandey_kumar_mode1/306_method_c_case3_stage_m_full_scale/stage_m3_orchestrator_fixed.py",
            "closed_findings": {
                "L3_CONNECTIVITY_01": "True perimeter-edge adjacency ONLY (zero Q4 diagonal edges); diagonal-only Q4 counterexample test PASS.",
                "L3_CONNECTIVITY_02": "Degree-1 topological boundary loop extraction & two-ligament hole-aware severance check (notch->hole + hole->true right boundary); 2-ligament, island, and short-of-boundary tests PASS.",
                "L3_MESH_IDENTITY_01": "Canonical coordinate/incident-centroid physical mesh SHA-256 invariant to node/elem renumbering & cyclic/reversed connectivity; renumbering vs refinement tests PASS.",
                "L3_STOP_FORCE_01": "Oriented tensile convention + |RF2|/cumulative_peak <= 0.05; rejects large negative compressive RF2 (-2.0 kN) and nonpositive peak references.",
                "L3_STOP_PROVENANCE_01": "Strict binding of connected_crack_report to exact current (step, inc, terminal_state_sha256, AUTHENTIC_* representation) and scientific_gates_passed.",
            },
        },
        "proposed_stage_n_bounded_action": {
            "N1_constrained_C0_CONSTR": {
                "job_name": "PK_C3_STAGE_N1_C0_CONSTR",
                "run_dir": "D:\\mc3_local\\stage_n\\n1_c0_constr",
                "deck_writer": "Package 306 write_case3_full_scale_v3_r2_deck_hp (16-digit %.15e SVARS, verified <= 1e-12 mm across all 4,812 U5 nodes)",
                "reference_uel": "Unchanged Package 304 f42_mixed_uel_v3_r2.for (DF936C9F...)",
                "budget_request": "1 local DC + 1 local 1-CPU solve",
            },
            "N2_conditional_constrained_C0_to_C1": {
                "job_name": "PK_C3_STAGE_N2_C1_CONSTR",
                "condition": "N1 passes strict coupled full-geometry equilibrium, raw [0,1] admissibility, and causal F1852 receiver mapping passes common-point transfer irreversibility & HP serialized-deck validation.",
                "budget_request": "1 local DC + 1 local 1-CPU solve",
            },
            "total_requested_budget": "max 2 local DCs + max 2 sequential 1-CPU solves, 0 HPC submissions, 0 SSH connections, automatic_retry=false.",
        },
    }

    out_p = os.path.join(RES_DIR, "case3_stage_m_outcomes_and_m3_fixes.json")
    with open(out_p, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2)

    manifest = {
        "package": "306_method_c_case3_stage_m_full_scale",
        "purpose": "Stage M hardened local launcher (L1-LAUNCHER-01..05), 16-digit HP serialized deck writer & U5 coord precision validator, and corrected M3 multi-cycle orchestrator (L3-CONNECTIVITY-01..02, L3-MESH-IDENTITY-01, L3-STOP-FORCE-01, L3-STOP-PROVENANCE-01).",
        "reference_uel_unchanged": {
            "path": "models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/f42_mixed_uel_v3_r2.for",
            "sha256": sl.compute_sha256(ml.UEL_V3_R2_PATH),
        },
        "files": {
            fn: sl.compute_sha256(os.path.join(PKG306_DIR, fn))
            for fn in sorted([
                "PROSPECTIVE_ACCEPTANCE_CRITERIA.json",
                "stage_m_launcher.py",
                "stage_m3_orchestrator_fixed.py",
                "smoke_import.py",
            ])
        },
    }
    with open(os.path.join(PKG306_DIR, "PACKAGE_MANIFEST.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    print("RECORDED_STAGE_M_ALL_OK")


if __name__ == "__main__":
    main()
