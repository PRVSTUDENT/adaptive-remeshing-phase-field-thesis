"""Build exact PAD review request packet HND-C22R-B45KV6-20261216-001 at commit 811094309..."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIDGE_DIR = REPO_ROOT / "project_coordination" / "bridge_thesis_review"
BRANCH = "agy/gap-f1640-10-r1-implementation"
REPO_URL = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def sha256_upper(rel: str) -> str:
    return hashlib.sha256((REPO_ROOT / rel).read_bytes()).hexdigest().upper()


def read_json(rel: str) -> dict:
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8-sig"))


def head_commit() -> str:
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()


def blob_url(commit: str, rel: str) -> str:
    return f"{REPO_URL}/blob/{commit}/{rel}"


def main() -> None:
    commit = head_commit()
    closure = read_json("results/validation/cross_benchmark_regression_v1/controller_closure_candidate/COORDINATED_BINDING_CLOSURE_SUMMARY.json")
    b6 = closure["b45k_v6"]
    ctrl = closure["controller_files"]

    handoff_id = "HND-C22R-B45KV6-20261216-001"
    payload = {
        "correlation_id": handoff_id,
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "iteration": 64,
        "operation_id": "independent_review",
        "reviewed_commit": commit,
        "branch": BRANCH,
        "github_commit_url": f"{REPO_URL}/commit/{commit}",
        "review_type": "B45K_V6_CONTROLLER_BLOCK01_03_CLOSURE_AND_SINGLE_JOB_SOLVE_RELEASE",
        "evidence": {
            "predecessor_reject_reconciled": {
                "correlation_id": "HND-C22R-B45KV5-20261216-001",
                "archived_response": "project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.user-pasted-response.json",
                "archived_response_sha256": sha256_upper("project_coordination/bridge_thesis_review/HND-C22R-B45KV5-20261216-001.user-pasted-response.json"),
                "pending_request_reconciled_to_archive": True,
                "zero_pbs_submissions_consumed": True,
            },
            "closed_gaps": {
                "B45KV5-BLOCK-01": "Replaced optional if approved_pbs / if approved_ver guards and approved_manifest_sha256 alias with mandatory _require_hex64_exact checks on manifest_sha256, pbs_sha256, and verifier_sha256, plus exact integer type checks on max_new_pbs_submissions==1 and automatic_retries==0.",
                "B45KV5-BLOCK-02": "Replaced optional outer status check with mandatory canonical .validated-response.json outer envelope verification (status=='OK', bridge_handoff_id match, tz-aware ISO copied_at >= 2026-12-16, non-empty response) and inner protocol/task_id/goal_id/master_goal_status/no-synthetic-fixture checks (bare inner JSON rejected).",
                "B45KV5-BLOCK-03": "Updated validate_manifest line 840 to pass manifest_path=path to verify_decision_a_record -> _verify_b45k_v4_decision_a_record, requiring non-None manifest_path, exact path & byte equality against canonical_manifest_relpath (C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json) and batch dict equality.",
                "B45KV5-GAP-04": "Expanded test_b45k_v4_binding_closure.py with explicit negative subtests for missing/empty/wrong/short pbs/verifier/manifest hashes, alias-only manifest key, bool max_submissions, nonzero retries, missing/ERROR status, wrong handoff_id, missing/stale/naive copied_at, bare inner JSON, synthetic_test flag, alternate manifest path substitution, direct call without manifest_path, and duplicate allowance consumption.",
                "B45KV5-GAP-05": "Issued versioned B45K_V6_STANDALONE_SOLVE_SCIENTIFIC_REVIEW.json clarifying field_level_source_trace for V6 manifest SHA and separating historical datacheck verification HND-C22R-B45KOUT-20261215-001 from fresh release HND-C22R-B45KV6-20261216-001 while preserving V3/V4/V5 untouched.",
                "B45KV5-GAP-06": "Reconciled pending HND-C22R-B45KV5-20261216-001 bridge_request.ready into archive after user relay; zero live scripts/hpc edits.",
            },
            "job_id": b6["job_id"],
            "variant_id": b6["variant_id"],
            "contract_key": b6["contract_key"],
            "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
            "allowance_id": b6["allowance_id"],
            "predecessor_verification_correlation_id": b6["predecessor_verification_correlation_id"],
            "preserved_artifacts": {
                "frozen_uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
                "physical_deck": "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9",
                "accepted_datacheck": "1428728.mmaster02 (receipt 4D204188...)",
                "historical_v5_manifest": "BAFB7A2504692AF1452932FFC407767334F249274264878D4F912ACA8D98E660 (untouched)",
                "historical_v5_pbs": "94E303067A44E1BA0A311F100BD781725D8405107B87E79CB7F2370F97FA3B3D (untouched)",
                "historical_v3_verifier": "D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0 (untouched)",
            },
            "new_v6_artifacts": {
                "manifest_path": b6["manifest_path"],
                "manifest_sha256": b6["manifest_sha256"],
                "manifest_url": blob_url(commit, b6["manifest_path"]),
                "pbs_path": b6["pbs_path"],
                "pbs_sha256": b6["pbs_sha256"],
                "pbs_url": blob_url(commit, b6["pbs_path"]),
                "verifier_path": b6["verifier_path"],
                "verifier_sha256": b6["verifier_sha256"],
                "verifier_url": blob_url(commit, b6["verifier_path"]),
                "scientific_review_path": b6["scientific_review_path"],
                "scientific_review_sha256": b6["scientific_review_sha256"],
                "scientific_review_url": blob_url(commit, b6["scientific_review_path"]),
            },
            "controller_closure_candidates": {
                k: {
                    "live_path": v.get("live_path"),
                    "candidate_url": blob_url(commit, v["candidate_path"]),
                    "patch_url": blob_url(commit, v["patch_path"]) if "patch_path" in v else None,
                    "before_sha256": v.get("before_sha256") or v.get("base_sha256"),
                    "before_bytes": v.get("before_bytes"),
                    "after_sha256": v["after_sha256"],
                    "after_bytes": v.get("after_bytes"),
                }
                for k, v in ctrl.items()
            },
            "test_suite_url": blob_url(commit, "results/validation/cross_benchmark_regression_v1/test_b45k_v4_binding_closure.py"),
            "verification_results": "Ran 15 tests in 5.490s OK (UNITTEST_EXIT=0) across test_b45k_v4_binding_closure.py and test_rc03_r3_binding_closure.py; PowerShell AST PS1_PARSE_ERRORS=0.",
            "resources": "1 CPU, 16 GB, 8 h, queue entry_imfdfkmq, single-rank serial, max_submissions=1, automatic_retry=false",
            "required_execution_authorization_fields": {
                "operation_id": "B45K_FIXED_REFERENCE_FORWARD_RIKS_SOLVE_V4_WATCHDOG_RECOVERY",
                "manifest_sha256": b6["manifest_sha256"],
                "pbs_sha256": b6["pbs_sha256"],
                "verifier_sha256": b6["verifier_sha256"],
                "max_new_pbs_submissions": 1,
                "automatic_retries": 0,
            },
        },
        "request": (
            "Review closure of B45KV5-BLOCK-01 through BLOCK-03 and GAP-04/05 at commit "
            f"{commit}. If verified, APPROVE exact deployment of the coordinated controller candidates from "
            "results/validation/cross_benchmark_regression_v1/controller_closure_candidate/ to scripts/hpc/ AND exact 1-job "
            "SOLVE release for C3_B45K_RIKS_SOLVE_V4 via C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json / submit_C3_B45K_RIKS_SOLVE_V6.pbs / "
            "case3_standalone_solve_binding_v5.py (1 CPU, 16 GB, 8 h, max_submissions=1, automatic_retries=0) via "
            "scripts/hpc/Invoke-Mode1Execution.ps1 (RC03 R3 remains separately reviewed). CRITICAL: In execution_authorization, "
            "include exact mandatory keys operation_id, manifest_sha256, pbs_sha256, verifier_sha256, max_new_pbs_submissions=1, and automatic_retries=0."
        ),
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": "Fixes B45KV5-BLOCK-01..03 controller authorization checks cleanly in V6 so C3_B45K_RIKS_SOLVE_V4 can complete the fixed-mesh RIKS reference forward solve under frozen CE8D5EDC.",
            "expected_numerical_result": "APPROVE authorizing controller closure deployment and exact single-job B45K V6 execution via Invoke-Mode1Execution.ps1.",
            "indicator_type": "DAMAGE_ENVELOPE",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "PLANNED",
        },
    }

    text = (
        f"[BRIDGE_HANDOFF_ID={handoff_id}]\n"
        "INDEPENDENT_STRUCTURED_REVIEW_V1\n"
        + json.dumps(payload, indent=2)
        + "\n\nReturn exactly ONE ```json fenced JSON object matching the canonical schema and no surrounding prose."
    )
    out = BRIDGE_DIR / f"{handoff_id}.request-draft.txt"
    out.write_text(text, encoding="utf-8")
    print(json.dumps({"handoff_id": handoff_id, "commit": commit, "draft_path": str(out), "chars": len(text)}, indent=2))


if __name__ == "__main__":
    main()
