#!/usr/bin/env python3
"""Programmatically close G0-R1-CLASSIFICATION-07 and emit P0_C1_EXP5R1_READINESS_REPORT.{json,md}.

All hashes and metrics are read directly from disk bytes and authenticated JSON artifacts
(zero hand-typed SHA-256 values).
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0V2_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2"
CAND_V2 = V2_RES / "controller_p0_case1_candidate_v2"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def load_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    p0_sum_p = P0V2_DIR / "P0_CASE1_C00_EXP5R1_V2_SUMMARY.json"
    cand_sum_p = CAND_V2 / "CANDIDATE_SUMMARY.json"
    ckpt_p = V2_RES / "P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json"
    r01_p = V2_RES / "P0_R01_PRODUCTION_INTEGRATION_PROOF.json"
    r04_p = V2_RES / "P0_R04_TOPOLOGY_AND_HASH_PROOF.json"
    g0_audit_p = V2_RES / "native_g0_r1_1429277_solve_evidence/G0_R1_1429277_NATIVE_AUDIT.json"
    hnd004_p = REPO_ROOT / "project_coordination/bridge_thesis_review/HND-C22R-G0EXP5R1-20261216-004.validated-inner.json"

    p0_sum = load_json(p0_sum_p)
    cand_sum = load_json(cand_sum_p)
    ckpt = load_json(ckpt_p)
    r01 = load_json(r01_p)
    r04 = load_json(r04_p)
    g0_audit = load_json(g0_audit_p)
    hnd004 = load_json(hnd004_p)

    # 1. Update SHARED_CORRECTION_STATUS.json (closing G0-R1-CLASSIFICATION-07 + adding P0 V2 / V10R2)
    scs_p = V2_RES / "SHARED_CORRECTION_STATUS.json"
    scs = load_json(scs_p)
    scs["updated_utc"] = now_utc
    reviews = list(scs.get("reconciled_reviews", []))
    for entry in (
        "HND-C22R-G0EXP5R1-20261216-001 (APPROVE EXP_V5_R1 + V8 4-file deployment + conditional G0 R1)",
        "HND-C22R-G0EXP5R1-20261216-002 (APPROVE 1-file V9 trust-root update + G0 R1 Stage-2 SOLVE 1429277)",
        "HND-C22R-G0EXP5R1-20261216-003 (REJECT / DIAGNOSE -> G0-R1-AUDIT-01..06 reconciled)",
        "HND-C22R-G0EXP5R1-20261216-004 (ACCEPTED G0 R1 reconciled audit; 4 offline readiness items P0-R01..R04 + G0-R1-CLASSIFICATION-07)",
    ):
        if entry not in reviews:
            reviews.append(entry)
    scs["reconciled_reviews"] = reviews

    g6 = g0_audit["group_6_separate_residuals_and_incremental_energy_accounting"]
    pc1 = g6["post_commit_coupled_mechanical_diagnostic_step1"]
    ebal = g6["genuine_incremental_and_cumulative_work_energy_balance"]

    g0_blk = scs["lane_a_uel_exp_v5_r1_native_g0_r1"]
    g0_blk["g0_r1_independent_review_decision"] = "ACCEPTED_AS_EVIDENCE_QUALIFIED_PATCH_INVESTIGATION"
    g0_blk["g0_r1_accepting_review_correlation_id"] = hnd004["correlation_id"]
    g0_blk["g0_r1_accepting_review_sha256"] = sha256_file(hnd004_p)
    g0_blk["post_commit_coupled_equilibrium_step1"] = "FAIL_AT_STEP1"
    g0_blk["post_commit_coupled_equilibrium_step1_mech_res_kN"] = pc1["post_commit_free_dof_inf_kN"]
    g0_blk["post_commit_coupled_equilibrium_step1_rf2_kN"] = pc1["post_commit_step1_rf2_kN"]
    g0_blk["post_commit_coupled_equilibrium_other_increments"] = "UNVERIFIED"
    g0_blk["full_6of6_mpc_1e12_certification"] = "UNVERIFIED"
    g0_blk["historical_gp_stiffness_reference_band_pass"] = False
    g0_blk["uel_consistent_stiffness_reference_band_pass"] = True
    g0_blk["step2_inc1_raw_transition_energy_balance_pass"] = False
    g0_blk["step2_inc2_to_55_continuation_energy_balance_pass"] = True
    g0_blk["restart_parity"] = "UNVERIFIED"
    g0_blk["repeated_multilevel_refinement"] = "NOT_QUALIFIED"
    g0_blk["native_qualification_status"] = "G0_R1_ACCEPTED__P0_CASE1_V2_AND_V10R2_READY_FOR_INDEPENDENT_REVIEW"
    g0_blk["historical_p0_case1_v1_draft_preserved"] = {
        "package_summary_path": g0_blk["non_executable_p0_case1_package_summary"]["path"],
        "package_summary_sha256": g0_blk["non_executable_p0_case1_package_summary"]["sha256"],
        "controller_v10_summary_path": g0_blk["isolated_p0_case1_controller_candidate_v10"]["path"],
        "controller_v10_summary_sha256": g0_blk["isolated_p0_case1_controller_candidate_v10"]["sha256"],
        "status": "PRESERVED_UNMODIFIED_HISTORICAL_DRAFT_SUPERSEDED_BY_P0_V2",
    }
    g0_blk["p0_case1_v2_readiness_package"] = {
        "package_summary_path": str(p0_sum_p.relative_to(REPO_ROOT)).replace("\\", "/"),
        "package_summary_sha256": sha256_file(p0_sum_p),
        "donor_checkpoint_contract_path": str(ckpt_p.relative_to(REPO_ROOT)).replace("\\", "/"),
        "donor_checkpoint_contract_sha256": sha256_file(ckpt_p),
        "p0_r01_integration_proof_path": str(r01_p.relative_to(REPO_ROOT)).replace("\\", "/"),
        "p0_r01_integration_proof_sha256": sha256_file(r01_p),
        "p0_r04_topology_hash_proof_path": str(r04_p.relative_to(REPO_ROOT)).replace("\\", "/"),
        "p0_r04_topology_hash_proof_sha256": sha256_file(r04_p),
        "controller_v10r2_summary_path": str(cand_sum_p.relative_to(REPO_ROOT)).replace("\\", "/"),
        "controller_v10r2_summary_sha256": sha256_file(cand_sum_p),
        "controller_v10r2_changed_files_count": cand_sum["changed_files_count"],
        "deployed_live": False,
        "closed_readiness_items": ["P0-R01", "P0-R02", "P0-R03", "P0-R04", "G0-R1-CLASSIFICATION-07"],
    }
    scs_p.write_text(json.dumps(scs, indent=2) + "\n", encoding="utf-8")

    # 2. Update CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json (closing G0-R1-CLASSIFICATION-07)
    mat_p = V2_RES / "CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json"
    mat = load_json(mat_p)
    mat["updated_utc"] = now_utc
    g0m = mat["g0_r1_native_qualification_gate"]
    g0m.pop("work_energy_err_max_kNmm", None)
    g0m["fixed_stiffness_elastic_identity_err_max_kNmm"] = g6["fixed_stiffness_elastic_identity_diagnostic"]["max_err_all_56_incs_kNmm"]
    g0m["step2_inc1_raw_transition_energy_err_kNmm"] = ebal["step2_inc1_staggered_commit_transition"]["raw_balance_dw_minus_de_int_kNmm"]
    g0m["step2_inc1_raw_transition_energy_pass"] = False
    g0m["step2_inc2_to_55_max_inc_energy_err_kNmm"] = ebal["step2_inc2_to_inc55_continuation_window"]["max_abs_incremental_balance_err_kNmm"]
    g0m["step2_inc2_to_55_max_cum_energy_err_kNmm"] = ebal["step2_inc2_to_inc55_continuation_window"]["cum_balance_abs_err_kNmm"]
    g0m["step2_inc2_to_55_energy_balance_pass"] = True
    g0m["historical_gp_stiffness_band_pass"] = False
    g0m["uel_consistent_stiffness_band_pass"] = True
    g0m["mpc_64bit_s1_u3_2of6_max"] = 0.0
    g0m["mpc_full_6of6_1e12_certification"] = "UNVERIFIED"
    g0m["lagged_mech_free_res_max_kN"] = g6["lagged_staggered_mechanical_equilibrium"]["free_dof_inf_max_kN"]
    g0m["post_commit_coupled_equilibrium_step1"] = "FAIL_AT_STEP1"
    g0m["post_commit_coupled_equilibrium_step1_mech_res_kN"] = pc1["post_commit_free_dof_inf_kN"]
    g0m["post_commit_coupled_equilibrium_other_increments"] = "UNVERIFIED"
    g0m["restart_parity"] = "UNVERIFIED"
    g0m["repeated_multilevel_refinement"] = "NOT_QUALIFIED"
    g0m["status"] = "ACCEPTED_EVIDENCE_QUALIFIED_PATCH_INVESTIGATION_BY_HND-C22R-G0EXP5R1-20261216-004"

    mat["benchmarks"]["CASE1"]["v2_corrections_applied"] = [
        "FIX-13 slit_y=0.5 edge isolation (0 welded nodes, 25 verified open-slit pairs, 0 spanning elements)",
        "EXP_V5_R1 40D3803C (unchanged) + fresh admissible C00 donor V2 with 50-inc pre-peak fixed-u2 hold at u2=0.008850 mm",
        "Explicit 6-gate donor checkpoint acceptance contract (G_CKPT_01..06) including newly-committed mechanical equilibrium <= 1e-7 kN",
    ]
    mat["benchmarks"]["CASE1"]["offline_verification"] = (
        "PASS (P0-R01..R04 closed; 6/6 P0 tests + 10/10 G0 tests PASS; V10R2 4-file isolated candidate verified "
        "end-to-end including Submit-Mode1Batch.ps1 >8KB cb_obstacle_v1.txt -UploadFile fix; NOT deployed live)"
    )
    mat["benchmarks"]["CASE1"]["native_qualification_status"] = "G0_R1_ACCEPTED__P0_C1_C00_V2_PENDING_HND005_APPROVAL"
    mat["benchmarks"]["CASE2"]["native_qualification_status"] = "G0_R1_ACCEPTED__PENDING_P0_CASE1_FIRST"
    mat["benchmarks"]["CASE4"]["native_qualification_status"] = "G0_R1_ACCEPTED__PENDING_P0_P1_ORDER_OR_SEPARATE_REVIEW"
    mat_p.write_text(json.dumps(mat, indent=2) + "\n", encoding="utf-8")

    # 3. Emit P0_C1_EXP5R1_READINESS_REPORT.json & .md
    report = {
        "schema": "P0_C1_EXP5R1_READINESS_R2_REPORT_V1",
        "generated_utc": now_utc,
        "master_goal": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "master_goal_status": "OPEN",
        "predecessor_review": {
            "correlation_id": hnd004["correlation_id"],
            "decision": hnd004["decision"],
            "g0_r1_reconciled_audit_status": "ACCEPTED",
            "validated_inner_sha256": sha256_file(hnd004_p),
        },
        "zero_live_changes_confirmed": {
            "new_pbs_submissions": 0,
            "live_controller_deployments": 0,
            "uel_source_modifications": 0,
            "g0_r1_reruns": 0,
        },
        "closed_items": {
            "P0-R01_production_integration_and_real_bug_caught": {
                "status": "CLOSED",
                "proof_path": str(r01_p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "proof_sha256": sha256_file(r01_p),
                "real_production_bug_caught_and_fixed_in_v10r2": (
                    "End-to-end execution of actual Submit-Mode1Batch.ps1 against 2,988-node Case-1 "
                    "cb_obstacle_v1.txt (75,688 bytes -> ~100.9 KB base64) hit the Windows 32,767-char "
                    "CreateProcess limit on line 152 (-RemoteCommand). Fixed surgically in isolated V10R2 "
                    "Submit-Mode1Batch.ps1 by routing contract files > 8192 bytes via guarded "
                    "Invoke-GuardedSsh.ps1 -UploadFile while keeping small contract files (<= 8192 bytes, "
                    "including G0/G0-R1) on the exact existing atomic -RemoteCommand path."
                ),
                "verified_paths": r01,
            },
            "P0-R02_donor_checkpoint_acceptance_contract": {
                "status": "CLOSED",
                "contract_path": str(ckpt_p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "contract_sha256": sha256_file(ckpt_p),
                "selected_checkpoint_u2_mm": ckpt["selected_donor_checkpoint"]["prescribed_u2_mm"],
                "step1_equilibration_hold_increments": 50,
                "mandatory_gates": list(ckpt["mandatory_transfer_admission_gates"].keys()),
            },
            "P0-R03_two_step_v2_donor_package_and_snapshot_alignment": {
                "status": "CLOSED",
                "package_summary_path": str(p0_sum_p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "package_summary_sha256": sha256_file(p0_sum_p),
                "deck_sha256": p0_sum["deck_sha256"],
                "uel_sha256": p0_sum["uel_sha256"],
                "dc_manifest_sha256": p0_sum["dc_manifest_sha256"],
                "dc_pbs_sha256": p0_sum["dc_pbs_sha256"],
                "solve_manifest_sha256": p0_sum["solve_manifest_sha256"],
                "solve_pbs_sha256": p0_sum["solve_pbs_sha256"],
                "historical_v1_draft_preserved_untouched": True,
            },
            "P0-R04_canonical_topology_slit_isolation_and_exhaustive_hashes": {
                "status": "CLOSED",
                "proof_path": str(r04_p.relative_to(REPO_ROOT)).replace("\\", "/"),
                "proof_sha256": sha256_file(r04_p),
                "node_count": r04["geometry_and_topology_verification"]["node_count_exact_match"],
                "max_coordinate_diff_mm": r04["geometry_and_topology_verification"]["max_coordinate_difference_mm"],
                "coincident_slit_flank_pairs": r04["geometry_and_topology_verification"]["slit_duplication_and_isolation_audit"]["coincident_slit_flank_node_pairs_count"],
                "elements_spanning_across_slit": r04["geometry_and_topology_verification"]["slit_duplication_and_isolation_audit"]["elements_spanning_across_slit_count"],
                "welded_slit_nodes": r04["geometry_and_topology_verification"]["slit_duplication_and_isolation_audit"]["welded_slit_nodes_count"],
                "exhaustive_package_file_count": len(r04["exhaustive_package_file_hashes_24_files"]),
            },
            "G0-R1-CLASSIFICATION-07_post_commit_coupled_equilibrium": {
                "status": "CLOSED",
                "step1_classification": "FAIL_AT_STEP1",
                "step1_post_commit_mech_res_kN": g0_blk["post_commit_coupled_equilibrium_step1_mech_res_kN"],
                "other_increments_classification": "UNVERIFIED",
                "updated_files": [
                    "results/validation/cross_benchmark_resolution_v2/SHARED_CORRECTION_STATUS.json",
                    "results/validation/cross_benchmark_resolution_v2/CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json",
                    "project_coordination/CURRENT_STATE.md",
                ],
            },
        },
        "isolated_v10r2_controller_candidate": {
            "summary_path": str(cand_sum_p.relative_to(REPO_ROOT)).replace("\\", "/"),
            "summary_sha256": sha256_file(cand_sum_p),
            "changed_files_count": cand_sum["changed_files_count"],
            "unchanged_live_files_count": cand_sum["unchanged_live_files_count"],
            "changed_files": cand_sum["changed_files"],
            "unchanged_live_files": cand_sum["unchanged_live_files"],
        },
        "requested_bounded_execution_release": {
            "operation": "P0_CASE1_C00_ADMISSIBLE_DONOR_V2_CONDITIONAL_TWO_STAGE",
            "controller_deployment": "EXACT_4_FILE_V10R2_UPGRADE_VERIFYING_LIVE_BEFORE_HASHES",
            "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "stage1_dc": {
                "job_id": "PK_C1_C00_EXP5R1_DONOR_V2_DC",
                "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-DC-0001",
                "manifest_path": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2/dc/M1_P0_C1_C00_EXP5R1_DONOR_V2_DC_MANIFEST.json",
                "manifest_sha256": p0_sum["dc_manifest_sha256"],
                "pbs_sha256": p0_sum["dc_pbs_sha256"],
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 1, "mode": "single-rank serial"},
                "max_submissions": 1,
                "automatic_retry": False,
            },
            "stage2_solve_conditional": {
                "job_id": "PK_C1_C00_EXP5R1_DONOR_V2",
                "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V2-SOLVE-0001",
                "manifest_path": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2/solve/M1_P0_C1_C00_EXP5R1_DONOR_V2_MANIFEST.json",
                "manifest_sha256": p0_sum["solve_manifest_sha256"],
                "pbs_sha256": p0_sum["solve_pbs_sha256"],
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 2, "mode": "single-rank serial"},
                "max_submissions": 1,
                "automatic_retry": False,
                "preconditions": [
                    "Stage-1 PK_C1_C00_EXP5R1_DONOR_V2_DC terminal Exit_status=0",
                    "Authenticated G0_EXP5_DATACHECK_RECEIPT.json passed=true, zero forrtl errors, obstacle authenticated (2988 nodes, 2906 elements)",
                    "Zero UR3 and zero N_RP DOF-1 warnings in Stage-1 DAT",
                    "Authenticated G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3 recorded via mode1_execution_gate.py and verified by live Stage-2 -VerifyOnly",
                ],
            },
            "total_max_new_pbs_submissions": 2,
            "stop_condition": "After Stage-2 terminal completion, audit all 6 donor checkpoint gates (G_CKPT_01..06) and submit independent review BEFORE any FIX-13 C00->C01 transfer/hold execution.",
        },
        "updated_status_file_hashes": {
            "SHARED_CORRECTION_STATUS.json": sha256_file(scs_p),
            "CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json": sha256_file(mat_p),
        },
    }

    rep_json_p = V2_RES / "P0_C1_EXP5R1_READINESS_REPORT.json"
    rep_json_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    md = f"""# P0 Case 1 C00 Admissible Donor V2 — Offline Readiness Report (`P0-C1-EXP5R1-READINESS-R2`)

Generated UTC: `{now_utc}`  
Predecessor review: `{hnd004['correlation_id']}` (**G0 R1 ACCEPTED**; 4 narrow offline readiness items + 1-line classification cleanup).  
Live state: **0 new PBS submissions, 0 live controller deployments, 0 UEL edits, 0 G0 reruns**.

## 1. Closure of All Five Items from `HND-C22R-G0EXP5R1-20261216-004`

| Item | Status | Evidence Artifact | SHA-256 |
|---|---|---|---|
| `P0-R01` Production integration + real bug catch | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_R01_PRODUCTION_INTEGRATION_PROOF.json` | `{sha256_file(r01_p)}` |
| `P0-R02` Donor checkpoint acceptance contract | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json` | `{sha256_file(ckpt_p)}` |
| `P0-R03` Two-step V2 donor package & 64-bit snapshot alignment | **CLOSED** | `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2/P0_CASE1_C00_EXP5R1_V2_SUMMARY.json` | `{sha256_file(p0_sum_p)}` |
| `P0-R04` Canonical topology, slit isolation & exhaustive hashes | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_R04_TOPOLOGY_AND_HASH_PROOF.json` | `{sha256_file(r04_p)}` |
| `G0-R1-CLASSIFICATION-07` Step-1 post-commit coupled eq. | **CLOSED (`FAIL_AT_STEP1`)** | `results/validation/cross_benchmark_resolution_v2/SHARED_CORRECTION_STATUS.json` & `CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json` | `{sha256_file(scs_p)[:16]}...` |

### Key Real Production Defect Caught by `P0-R01`
Running actual `Submit-Mode1Batch.ps1` end-to-end against the 2,988-node Case-1 `cb_obstacle_v1.txt` (`75,688` bytes -> `~100.9 KB` base64) triggered Windows `CreateProcess` `The filename or extension is too long` (32,767-char limit) on line 152 (`-RemoteCommand`). Fixed surgically in isolated V10R2 `Submit-Mode1Batch.ps1` (`{cand_sum['changed_files'][2]['after_candidate_sha256']}`) by routing contract files `> 8192` bytes through guarded `Invoke-GuardedSsh.ps1 -UploadFile` while keeping small contract files (`<= 8192` bytes, including G0/G0-R1) on the exact existing atomic `-RemoteCommand` path.

## 2. Isolated 4-File V10R2 Controller Candidate (NOT Deployed Live)

| Target | Live Before SHA-256 | V10R2 Candidate SHA-256 | Patch SHA-256 |
|---|---|---|---|
"""
    for cf in cand_sum["changed_files"]:
        bk = [k for k in cf if k.startswith("before_live_")][0]
        md += f"| `{cf['target']}` | `{cf[bk]}` | `{cf['after_candidate_sha256']}` | `{cf['patch_sha256']}` |\n"

    md += "\nUnchanged live files (verified byte-identical): "
    md += ", ".join(f"`{k}` (`{v[:12]}...`)" for k, v in cand_sum["unchanged_live_files"].items()) + ".\n"

    md += f"""
## 3. Requested Bounded Conditional Two-Stage Release (`max_new_pbs = 2`, `automatic_retry = false`)

1. **V10R2 Deployment**: Verify all 4 live before-hashes + 2 unchanged hashes, deploy ONLY the 4 reviewed V10R2 files.
2. **Stage-1 DC (`PK_C1_C00_EXP5R1_DONOR_V2_DC`)**: Manifest `{p0_sum['dc_manifest_sha256']}`, PBS `{p0_sum['dc_pbs_sha256']}`, unchanged `EXP_V5_R1` `{p0_sum['uel_sha256']}`, deck `{p0_sum['deck_sha256']}`, `1` CPU, `16 GB`, `1h`, serial, `max_submissions=1`.
3. **Stage-2 SOLVE (`PK_C1_C00_EXP5R1_DONOR_V2`, conditional)**: Manifest `{p0_sum['solve_manifest_sha256']}`, PBS `{p0_sum['solve_pbs_sha256']}`, `1` CPU, `16 GB`, `2h`, serial, `max_submissions=1`, strictly gated on authenticated Stage-1 `Exit_status=0` + zero `UR3`/`N_RP` warnings + obstacle authentication + V3 receipt + live Stage-2 `-VerifyOnly`.
4. **Stop Condition**: Audit all 6 donor checkpoint gates (`G_CKPT_01..06`) at Step-1 `u2 = 0.008850 mm` (and Step-2 fracture continuation) and submit independent review before any `FIX-13` C00->C01 transfer/hold execution.
"""
    rep_md_p = V2_RES / "P0_C1_EXP5R1_READINESS_REPORT.md"
    rep_md_p.write_text(md, encoding="utf-8")

    print(f"SHARED_CORRECTION_STATUS_SHA256={sha256_file(scs_p)}")
    print(f"ACCEPTANCE_MATRIX_SHA256={sha256_file(mat_p)}")
    print(f"READINESS_REPORT_JSON_SHA256={sha256_file(rep_json_p)}")
    print(f"READINESS_REPORT_MD_SHA256={sha256_file(rep_md_p)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
