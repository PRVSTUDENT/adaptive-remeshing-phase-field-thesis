#!/usr/bin/env python3
"""Programmatically assemble HND-C22R-G0EXP5R1-20261216-007 from disk bytes and verify all GitHub URLs return HTTP 200."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE_URL = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HND_ID = "HND-C22R-G0EXP5R1-20261216-007"
DRAFT_PATH = REPO_ROOT / f"project_coordination/bridge_thesis_review/{HND_ID}.request-draft.txt"


def sha256_upper(rel: str) -> str:
    return hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest().upper()


def blob_url(commit: str, rel: str) -> str:
    return f"{BASE_URL}/blob/{commit}/{rel}"


def ref_obj(commit: str, rel: str) -> dict:
    return {
        "path": rel,
        "url": blob_url(commit, rel),
        "sha256": sha256_upper(rel),
    }


def collect_urls(obj, out: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.startswith("https://github.com/"):
                out.add(v)
            else:
                collect_urls(v, out)
    elif isinstance(obj, list):
        for item in obj:
            collect_urls(item, out)


def main() -> int:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    dirty_scope = subprocess.check_output(
        [
            "git", "status", "--short", "--",
            ".agents/scripts/Invoke-GuardedSsh.ps1",
            "scripts/hpc/exp_v5_g0_patch_trust_root.py",
            "scripts/hpc/preflight_package49_authorization.py",
            "scripts/hpc/Submit-Mode1Batch.ps1",
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3",
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4",
            "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3",
            "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4",
            "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence",
        ],
        cwd=REPO_ROOT,
        text=True,
    ).strip()
    if dirty_scope:
        raise RuntimeError(f"Refusing to build HND-007 from uncommitted artifacts:\n{dirty_scope}")

    v4_sum = json.loads((REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/P0_CASE1_C00_EXP5R1_V4_SUMMARY.json").read_text(encoding="utf-8"))
    v10r4_cand = json.loads((REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
    rcpt_1429325 = json.loads((REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json").read_text(encoding="utf-8"))
    v10r3_rcpt = json.loads((REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/V10R3_LIVE_DEPLOYMENT_RECEIPT.json").read_text(encoding="utf-8"))

    changed_v10r4 = []
    for entry in v10r4_cand["changed_files"]:
        item = dict(entry)
        item["candidate_sha256_verified"] = sha256_upper(entry["candidate_path"])
        item["patch_sha256_verified"] = sha256_upper(entry["patch_path"])
        item["candidate_url"] = blob_url(commit, entry["candidate_path"])
        item["patch_url"] = blob_url(commit, entry["patch_path"])
        changed_v10r4.append(item)

    payload = {
        "correlation_id": HND_ID,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CBV2_P0_1429325_DC_PASS_V3_PREQSUB_ABORT_AND_V4_SOLVE_RELEASE",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "predecessor_review_id": "HND-C22R-G0EXP5R1-20261216-006",
        "reviewed_commit": commit,
        "branch": "agy/gap-f1640-10-r1-implementation",
        "github_commit_url": f"{BASE_URL}/commit/{commit}",
        "review_type": "STAGE1_1429325_DC_PASS_AND_P0_V4_SOLVE_WITH_ISOLATED_V10R4_CONTROLLER",
        "image_manifest": [
            {
                "state": "CASE1_CANONICAL_AND_FIX13_MESH_TOPOLOGY_UNCHANGED_SINCE_HND_005",
                "repository_relative_path": "results/validation/cross_benchmark_resolution_v2/figures/fig02_c1_c2_c4_fix13_meshes_review.png",
                "github_blob_url": blob_url(commit, "results/validation/cross_benchmark_resolution_v2/figures/fig02_c1_c2_c4_fix13_meshes_review.png"),
                "source_revision": "EXP_V5_R1 (40D3803C) / PK_C1_C00_EXP5R1_DONOR_V3 (FC10EA02)",
                "artifact_sha256": sha256_upper("results/validation/cross_benchmark_resolution_v2/figures/fig02_c1_c2_c4_fix13_meshes_review.png"),
                "http_status_verified": 200,
            }
        ],
        "v10r3_deployment_and_1429325_stage1_dc_pass": {
            "p0_v3_integration_01_proof": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/P0_V3_INTEGRATION_01_PROOF.json"),
            "v10r3_deployment_receipt": {
                **ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v3/V10R3_LIVE_DEPLOYMENT_RECEIPT.json"),
                "live_hashes_verified_at_deployment": v10r3_rcpt.get("deployed_files", v10r3_rcpt.get("live_after_hashes")),
            },
            "stage1_live_preflight_proof": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/P0_C1_V3_STAGE1_LIVE_PREFLIGHT_PROOF.json"),
            "native_1429325_pbs_job_id": "1429325.mmaster02",
            "consumed_v3_dc_reservation": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
            "consumed_v3_dc_controller_reservation": rcpt_1429325["controller_res_id"],
            "scheduler_exit_status": 0,
            "abaqus_datacheck_complete": True,
            "stage1_terminal_receipt": ref_obj(commit, "project_coordination/p0_c1_v3_stage1_terminal_receipt.json"),
            "stage1_receipt_sha256_field": rcpt_1429325["receipt_sha256"],
            "stage2_live_preflight_proof": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/P0_C1_V3_STAGE2_LIVE_PREFLIGHT_PROOF.json"),
            "raw_evidence_1429325": {
                "qstat_xf_txt": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/qstat_xf_1429325.txt"),
                "qstat_terminal_json": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/qstat_terminal_1429325.json"),
                "datacheck_receipt": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/G0_EXP5_DATACHECK_RECEIPT.json"),
                "exec_record": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/PK_C1_C00_EXP5R1_DONOR_V3_DC_exec_record.json"),
                "dat": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/PK_C1_C00_EXP5R1_DONOR_V3_DC.dat"),
                "msg": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/PK_C1_C00_EXP5R1_DONOR_V3_DC.msg"),
                "stdout_log": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/PK_C1_C00_EXP5R1_DONOR_V3_DC_stdout.log"),
                "pbs_log": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/native_p0_c1_1429325_dc_evidence/submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.log"),
            },
        },
        "v3_solve_pre_qsub_abort_forensics": {
            "consumed_v3_solve_reservation": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
            "consumed_v3_solve_controller_reservation": "RES-M1C3-N2-5E5842D18EAD-PK_C1_C00_EXP5R1_DONOR_V3",
            "reservation_preserved_unreset": True,
            "failure_site": "scripts/hpc/Submit-Mode1Batch.ps1 lines 136 then 157 (before qsub line 238)",
            "exact_error": "Program 'powershell.exe' failed to run: Access is denied inside 6-iteration foreach($cfn) contract-file spawn loop",
            "pbs_jobs_created": 0,
            "verified_empty_submission_receipt": True,
            "mode1_execution_ledger": ref_obj(commit, "project_coordination/MODE1_EXECUTION_LEDGER.json"),
            "mode1_batch_submissions": ref_obj(commit, "project_coordination/MODE1_BATCH_SUBMISSIONS.json"),
        },
        "corrective_p0_v4_solve_and_v10r4_controller": {
            "reuses_authenticated_1429325_stage1_dc": True,
            "unchanged_deck": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/PK_C1_C00_EXP5R1_DONOR_V3.inp"),
            "unchanged_uel": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"),
            "unchanged_obstacle": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/cb_obstacle_v1.txt"),
            "v4_summary": {
                **ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/P0_CASE1_C00_EXP5R1_V4_SUMMARY.json"),
                "contents": v4_sum,
            },
            "v4_solve_manifest": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"),
            "v4_solve_pbs": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"),
            "isolated_v10r4_controller_candidate": {
                **ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/CANDIDATE_SUMMARY.json"),
                "deployed_live": False,
                "base_live_controller_version": v10r4_cand["base_live_controller_version"],
                "changed_files_count": v10r4_cand["changed_files_count"],
                "unchanged_live_files_count": v10r4_cand["unchanged_live_files_count"],
                "changed_files": changed_v10r4,
                "unchanged_live_files": v10r4_cand["unchanged_live_files"],
            },
            "regression_tests": {
                "v4_test_suite": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/tests/test_p0_case1_exp5r1_v4_candidate.py"),
                "v4_suite_result": "4/4 PASSED in 10.12s (proves pre-reservation staging aborts before qsub-safety-gate leaving ledger clean; real 1429325 Stage-2 preflight + reserve + 5-call SSH submit; G0 R1 small-cb-only backward compat)",
                "v3_suite_result": "3/3 PASSED across task-3841 + test_live_v10r2_rejects_unapproved_v3_draft (0.47s)",
                "g0_suite_result": "10/10 PASSED in task-3786 & task-3841 against live V10R3",
            },
        },
        "requested_bounded_execution_release": {
            "operation": "P0_CASE1_C00_ADMISSIBLE_DONOR_V4_SINGLE_JOB_SOLVE_REUSING_1429325",
            "controller_deployment": "EXACT_4_FILE_V10R4_UPGRADE_FROM_LIVE_V10R3",
            "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "reuses_authenticated_stage1_dc": "1429325.mmaster02 (project_coordination/p0_c1_v3_stage1_terminal_receipt.json)",
            "solve_job": {
                "job_id": "PK_C1_C00_EXP5R1_DONOR_V4",
                "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
                "manifest_path": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json",
                "manifest_sha256": sha256_upper("models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"),
                "pbs_sha256": sha256_upper("models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"),
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 2, "execution": "single-rank serial"},
                "max_submissions": 1,
                "automatic_retry": False,
                "receipt_flag": "-G0Stage1ReceiptPath project_coordination/p0_c1_v3_stage1_terminal_receipt.json",
            },
            "total_max_new_pbs_submissions": 1,
            "stop_condition": "After terminal PK_C1_C00_EXP5R1_DONOR_V4 execution, run full 6-gate Q4(4-pt)/T3(1-pt) checkpoint audit G_CKPT_01..06 with 11,360 active vs 264 T3 storage history accounting and submit independent review BEFORE any FIX-13 C00->C01 adaptive transfer.",
        },
        "preserved_baselines": {
            "case3_b45k_running": "1429182.mmaster02 (R, walltime=06:11:17, cpu=97%, untouched)",
            "rc03_v4_r3_dc": "1429183.mmaster02 (F, Exit_status=0)",
            "frozen_production_uel": "CE8D5EDC",
            "protected_job": "1424916",
            "preserved_rules": ["H15", "HOLD_AT_V3", "F1852", "registered_tolerances_unchanged"],
        },
        "request": (
            f"Please inspect commit {commit} covering: "
            "(1) V10R3 deployment receipt + native Stage-1 V3 Datacheck 1429325.mmaster02 PASS (Exit_status=0, 17s, ANALYSIS DATACHECK COMPLETE, obstacle authenticated 2988/2906, zero UR3/N_RP/forrtl warnings) + p0_c1_v3_stage1_terminal_receipt.json; "
            "(2) V3 Stage-2 SOLVE pre-qsub abort forensics (RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001 consumed legitimately by qsub-safety-gate.ps1:136, then Submit-Mode1Batch.ps1:157 failed with Windows CreateProcess Access is denied before qsub; 0 PBS jobs created, reservation preserved unreset); and "
            "(3) Corrective P0 V4 SOLVE reusing unchanged PK_C1_C00_EXP5R1_DONOR_V3.inp (FC10EA02) + EXP_V5_R1 (40D3803C) + passed Stage-1 DC 1429325, alongside isolated 4-file V10R4 controller candidate (batching <=8KB cb_* files into 1 atomic SSH call + 1 -UploadFile for cb_obstacle_v1.txt BEFORE qsub-safety-gate reservation; 4/4 V4 + 3/3 V3 + 10/10 G0 tests PASS). "
            "Request APPROVE for exact 4-file V10R4 deployment + single-job PK_C1_C00_EXP5R1_DONOR_V4 SOLVE execution (1 CPU, 16 GB, 2h, serial, max_submissions=1, automatic_retry=false)."
        ),
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                "Native Stage-1 datacheck 1429325.mmaster02 passed (Exit_status=0) on Case 1 under EXP_V5_R1 40D3803C with unchanged FC10EA02 deck, "
                "but Windows CreateProcess Access-denied in Submit-Mode1Batch.ps1:157 aborted V3 SOLVE before qsub; native Step-1 equilibrated donor reaction force, "
                "newly-committed mechanical equilibrium, 11,360-pt Q4/T3 committed-history parity, and zero damage healing remain unmeasured until P0 V4 SOLVE executes."
            ),
            "expected_numerical_result": (
                "Independent approval of exact 4-file V10R4 deployment and single-job PK_C1_C00_EXP5R1_DONOR_V4 SOLVE reusing passed 1429325.mmaster02 "
                "to acquire the Step-1 equilibrated donor checkpoint (u2=0.008850 mm) audited under the 6-gate Q4(4-pt)/T3(1-pt) contract."
            ),
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "PLANNED",
        },
    }

    urls: set[str] = set()
    collect_urls(payload, urls)
    print(f"Verifying {len(urls)} GitHub URLs at commit {commit[:12]}...")
    for u in sorted(urls):
        req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": "agy-bridge-preflight"})
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                code = resp.status
        except Exception:
            req_g = urllib.request.Request(u, method="GET", headers={"User-Agent": "agy-bridge-preflight"})
            with urllib.request.urlopen(req_g, timeout=20) as resp:
                code = resp.status
        if code != 200:
            raise RuntimeError(f"URL check failed ({code}): {u}")
    print(f"ALL_{len(urls)}_GITHUB_URLS_HTTP_200=True")

    text = (
        f"[BRIDGE_HANDOFF_ID={HND_ID}]\n"
        "INDEPENDENT_STRUCTURED_REVIEW_V1\n"
        + json.dumps(payload, indent=2)
        + "\n\nReturn exactly ONE `json fenced JSON object matching the canonical schema and no surrounding prose.\n"
    )
    DRAFT_PATH.write_text(text, encoding="utf-8")
    print(f"WROTE {DRAFT_PATH.relative_to(REPO_ROOT)} ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
