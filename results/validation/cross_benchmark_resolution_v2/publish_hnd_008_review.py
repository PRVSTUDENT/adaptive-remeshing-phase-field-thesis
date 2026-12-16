#!/usr/bin/env python3
"""Programmatically assemble HND-C22R-G0EXP5R1-20261216-008 from disk bytes and verify all GitHub URLs return HTTP 200."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[3]
BASE_URL = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
HND_ID = "HND-C22R-G0EXP5R1-20261216-008"
DRAFT_PATH = REPO_ROOT / f"project_coordination/bridge_thesis_review/{HND_ID}.request-draft.txt"


def sha256_upper(rel: str) -> str:
    return hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest().upper()


def blob_url(commit: str, rel: str) -> str:
    return f"{BASE_URL}/blob/{commit}/{rel}"


def ref_obj(commit: str, rel: str) -> dict:
    return {"path": rel, "url": blob_url(commit, rel), "sha256": sha256_upper(rel)}


def collect_urls(obj, out: set[str]) -> None:
    if isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, str) and v.startswith("https://github.com/"):
                out.add(v)
            else:
                collect_urls(v, out)
    elif isinstance(obj, list):
        for item in obj:
            collect_urls(item, out)


def main() -> int:
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    cand_rel = "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4_r2"
    cand = json.loads((REPO_ROOT / cand_rel / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
    trace = json.loads((REPO_ROOT / cand_rel / "P0_V4_R2_LIFECYCLE_TRACE.json").read_text(encoding="utf-8"))
    diag = json.loads((REPO_ROOT / cand_rel / "P0_V4_R03_WORKSTATION_SSH_DIAGNOSTIC.json").read_text(encoding="utf-8"))

    changed_v10r4_r2 = []
    for entry in cand["changed_files"]:
        item = dict(entry)
        item["candidate_sha256_verified"] = sha256_upper(entry["candidate_path"])
        item["patch_sha256_verified"] = sha256_upper(entry["patch_path"])
        item["candidate_url"] = blob_url(commit, entry["candidate_path"])
        item["patch_url"] = blob_url(commit, entry["patch_path"])
        changed_v10r4_r2.append(item)

    payload = {
        "correlation_id": HND_ID,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "P0_C1_V10R4_PRE_RESERVATION_ORDERING_CLOSEOUT_R2",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "predecessor_review_id": "HND-C22R-G0EXP5R1-20261216-007",
        "reviewed_commit": commit,
        "branch": "agy/gap-f1640-10-r1-implementation",
        "github_commit_url": f"{BASE_URL}/commit/{commit}",
        "review_type": "V10R4_R2_CONTROLLER_CLOSEOUT_AND_SINGLE_JOB_P0_V4_SOLVE_RELEASE",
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
        "hnd007_reconciliation_and_preserved_assets": {
            "hnd007_review_archived": ref_obj(commit, "project_coordination/bridge_thesis_review/HND-C22R-G0EXP5R1-20261216-007.validated-inner.json"),
            "preserved_historical_v10r4_candidate": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/controller_p0_case1_candidate_v4/CANDIDATE_SUMMARY.json"),
            "preserved_stage1_1429325_receipt": ref_obj(commit, "project_coordination/p0_c1_v3_stage1_terminal_receipt.json"),
            "preserved_unchanged_p0_v4_solve_package": {
                "summary": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/P0_CASE1_C00_EXP5R1_V4_SUMMARY.json"),
                "manifest": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"),
                "pbs": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"),
                "deck": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/PK_C1_C00_EXP5R1_DONOR_V3.inp"),
                "uel": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/f42_mixed_uel_committed_obstacle_exp_v5_r1.for"),
                "obstacle": ref_obj(commit, "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/cb_obstacle_v1.txt"),
            },
            "preserved_consumed_v3_solve_reservation": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001 (attempts=1, untouched)",
            "additional_datachecks_executed": 0,
            "additional_pbs_submitted": 0,
        },
        "v10r4_r2_controller_closeout": {
            "candidate_summary": {
                **ref_obj(commit, f"{cand_rel}/CANDIDATE_SUMMARY.json"),
                "deployed_live": False,
                "base_live_controller_version": cand["base_live_controller_version"],
                "closes_findings": cand["closes_hnd007_findings"],
                "changed_files_count": cand["changed_files_count"],
                "unchanged_live_files_count": cand["unchanged_live_files_count"],
                "changed_files": changed_v10r4_r2,
                "unchanged_live_files": cand["unchanged_live_files"],
            },
            "p0_v4_r01_sequencing_and_staging_closure": {
                "read_only_pre_reservation_flag": "--verify-pre-reservation in exp_v5_g0_patch_trust_root.py (checks manifest, absence of active/conflicting reservation & submission receipt, and Stage-2 1429325 dependency WITHOUT creating any reservation)",
                "submit_mode1batch_chronology": "1) --verify-pre-reservation -> 2a) notify_mode1_submitted.sh -> 2b/2c) >8KB guarded -UploadFile + <=8KB batched per-file atomic os.replace (<16,384 encoded chars check) -> 2d) remote SHA-256 verification of all 6 cb_* files -> 3) REAL qsub-safety-gate.ps1 reservation -> 4) post-reservation --verify-ps-routing (requiring active exact reservation) -> 5) qsub -> 6) receipt + notify",
                "powershell_python_stdio_fix": "Invoke-G0TrustRootPy uses [Diagnostics.ProcessStartInfo] eliminating Windows PowerShell 5.1/Python 3.13 stdout OSError [Errno 22]",
                "batching_transaction_note": "Described accurately as batched per-file atomic os.replace with full remote SHA-256 verification before reservation (not a single multi-file filesystem transaction); partial failure aborts before qsub-safety-gate with zero reservation consumed",
            },
            "p0_v4_r02_lifecycle_trace_and_tests": {
                "test_suite": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/tests/test_p0_case1_v10r4_r2_lifecycle.py"),
                "suite_result": "8/8 PASSED in 51.44s via REAL Invoke-Mode1Execution.ps1 -> Invoke-Mode1Engine.ps1 -> mode1_execution_gate.py -> qsub-safety-gate.ps1 (ZERO manual gate.reserve)",
                "lifecycle_trace": {
                    **ref_obj(commit, f"{cand_rel}/P0_V4_R2_LIFECYCLE_TRACE.json"),
                    "contents": trace,
                },
                "mandatory_tests_covered": [
                    "test_01: Fresh unreserved V4 full production lifecycle via Invoke-Mode1Execution + real qsub-safety-gate -> 10-step chronological trace + 1 mock submission (1499941.mmaster02)",
                    "test_02: Large cb_obstacle_v1.txt UploadFile failure reached (2B_LARGE_UPLOAD_INVOKE), exact error verified, g0_exp5_reservations & commands & submissions unchanged",
                    "test_03: Batched small-file write failure reached (2C_SMALL_BATCH_INVOKE), exact error verified, reservations & submissions unchanged",
                    "test_04: Tampered remote cb_obstacle_v1.txt detected at 2D remote SHA-256 verify BEFORE qsub-safety-gate, reservations & submissions unchanged",
                    "test_05: Post-reservation --verify-ps-routing rejects missing and altered-hash reservations, passes exact active reservation + 1429325",
                    "test_06: Duplicate replay rejected at read-only --verify-pre-reservation before SSH and reports NO_NEW_JOB_READY via Invoke-Mode1Execution",
                    "test_07: Authenticated 1429325 receipt passes; tampered dat_sha256, foreign G0 R1 receipt, and missing predecessor fail closed",
                    "test_08: Fresh unreserved G0 R1 small-file backward compatibility via Invoke-Mode1Execution + 0 UploadFile for cb_* + exact bytes verified",
                ],
            },
            "p0_v4_r03_and_r04_workstation_diagnostic": {
                **ref_obj(commit, f"{cand_rel}/P0_V4_R03_WORKSTATION_SSH_DIAGNOSTIC.json"),
                "contents": diag,
            },
        },
        "offline_six_gate_audit_script_readiness": {
            "script": ref_obj(commit, "results/validation/cross_benchmark_resolution_v2/audit_p0_c1_donor_v4_six_gates.py"),
            "selftest_result": "PASS on canonical Case 1 mesh: 2,988 nodes, 2,818 Q4 + 88 T3 = 2,906 elements, 11,360 active physical history points vs 264 additional T3 storage slots, 5976x5976 sparse K0 symmetry 5.68e-14, KKT0 residual 0.0 <= 1e-6 kN*mm",
        },
        "requested_bounded_execution_release": {
            "operation": "P0_CASE1_C00_ADMISSIBLE_DONOR_V4_SINGLE_JOB_SOLVE_REUSING_1429325",
            "controller_deployment": "EXACT_4_FILE_V10R4_R2_UPGRADE_FROM_LIVE_V10R3",
            "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "reuses_authenticated_stage1_dc": "1429325.mmaster02 (project_coordination/p0_c1_v3_stage1_terminal_receipt.json, 6019B858)",
            "solve_job": {
                "job_id": "PK_C1_C00_EXP5R1_DONOR_V4",
                "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
                "manifest_path": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json",
                "manifest_sha256": sha256_upper("models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"),
                "pbs_sha256": sha256_upper("models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/submit_PK_C1_C00_EXP5R1_DONOR_V4.pbs"),
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 2, "execution": "single-rank serial", "queue": "entry_imfdfkmq", "mpi": False, "smp": False},
                "max_submissions": 1,
                "automatic_retry": False,
                "receipt_flag": "-G0Stage1ReceiptPath project_coordination/p0_c1_v3_stage1_terminal_receipt.json",
            },
            "total_max_new_pbs_submissions": 1,
            "stop_condition": "After terminal PK_C1_C00_EXP5R1_DONOR_V4 execution, run audit_p0_c1_donor_v4_six_gates.py (G_CKPT_01..06 with 11,360 active Q4/T3 vs 264 T3 storage slots and Step-1 ramp/hold/Step-2 energy separation) and submit independent review BEFORE any FIX-13 C00->C01 adaptive transfer.",
        },
        "request": (
            f"Please inspect commit {commit} closing HND-007 findings P0-V4-R01..R04 cleanly in isolated V10R4-R2 while preserving live V10R3, approved Stage-1 DC 1429325.mmaster02 (6019B858), and the exact unchanged P0 V4 physical solve package (3B5981F1 manifest, 5DF9EB11 PBS, FC10EA02 deck, 40D3803C UEL, 21930AC3 obstacle). "
            "All 8 mandatory real-entrypoint lifecycle tests (including Invoke-Mode1Execution -> qsub-safety-gate with ZERO manual gate.reserve, Failure-injection reachability + remote SHA256 verification before reservation, post-reservation routing protection, duplicate rejection, predecessor controls, and fresh unreserved G0 R1 backward compatibility) PASSED 8/8 in 51.44s, and non-submitting workstation guarded SSH + upload + remote sha256 + PS1 AST checks passed. "
            "Request APPROVE for exact 4-file V10R4-R2 deployment and single-job PK_C1_C00_EXP5R1_DONOR_V4 SOLVE execution (1 CPU, 16 GB, 2h, serial, max_submissions=1, automatic_retry=false)."
        ),
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                "Native Stage-1 datacheck 1429325.mmaster02 passed (Exit_status=0) and V10R4-R2 closed the controller pre-reservation ordering defect offline (8/8 real-entrypoint tests PASS); "
                "native Step-1 equilibrated Case 1 donor reaction force, newly-committed mechanical equilibrium, 11,360-pt Q4/T3 committed history parity, and zero damage healing remain unmeasured until P0 V4 SOLVE executes."
            ),
            "expected_numerical_result": (
                "Independent approval of exact 4-file V10R4-R2 deployment and single-job PK_C1_C00_EXP5R1_DONOR_V4 SOLVE reusing passed 1429325.mmaster02 "
                "to acquire the Step-1 equilibrated donor checkpoint (u2=0.008850 mm) audited under G_CKPT_01..06."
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
