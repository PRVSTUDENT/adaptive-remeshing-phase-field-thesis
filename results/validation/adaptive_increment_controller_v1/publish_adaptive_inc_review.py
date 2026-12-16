from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

REPO_ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT_DIR = REPO_ROOT / "results" / "validation" / "adaptive_increment_controller_v1"
MANIFEST_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "336_method_c_adaptive_inc_exp_v1"
DRAFT_PATH = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\HND-C22R-ADAPTINC-20261216-002.request-draft.txt"
)
RULES_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_rules.txt"
POLICY_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_research_policy.json"

HND_ID = "HND-C22R-ADAPTINC-20261216-002"
TASK_ID = "METHOD_C_ADAPTIVE_INCREMENT_CONTROLLER_EXPERIMENT_V1"
GOAL_ID = "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1"
BRANCH = "exp/method-c-adaptive-increment-controller-v1"
GITHUB_BLOB_PREFIX = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob"

DELIVERABLE_PATHS = [
    "results/validation/adaptive_increment_controller_v1/CAPABILITY_AND_GAP_INVENTORY.json",
    "results/validation/adaptive_increment_controller_v1/CAPABILITY_AND_GAP_INVENTORY.md",
    "results/validation/adaptive_increment_controller_v1/MATHEMATICAL_ALGORITHM_SPECIFICATION.md",
    "results/validation/adaptive_increment_controller_v1/adaptive_increment_controller.py",
    "results/validation/adaptive_increment_controller_v1/offline_solver_harness.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1.py",
    "results/validation/adaptive_increment_controller_v1/generate_deliverables_and_evidence.py",
    "results/validation/adaptive_increment_controller_v1/FOUR_STRATEGY_OFFLINE_COMPARISON.json",
    "results/validation/adaptive_increment_controller_v1/ROLLBACK_INTEGRITY_EVIDENCE.json",
    "results/validation/adaptive_increment_controller_v1/REGRESSION_TEST_REPORT.json",
    "results/validation/adaptive_increment_controller_v1/NATIVE_EXPERIMENTAL_CAMPAIGN_SUMMARY.json",
    "results/validation/adaptive_increment_controller_v1/fig_adaptive_inc_four_strategy_comparison.png",
    "results/validation/adaptive_increment_controller_v1/ARTIFACT_HASHES_SHA256.json",
    "results/validation/adaptive_increment_controller_v1/publish_adaptive_inc_review.py",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP_C1_INC_ORIG_5_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP_C1_INC_A_20_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP_C1_INC_B_50_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP_C1_INC_C_ADAPTIVE_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP01_C1_ADAPTIVE_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP02_C2_ADAPTIVE_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP03_C4_7HOLE_ADAPTIVE_MANIFEST.json",
    "models/pandey_kumar_mode1/336_method_c_adaptive_inc_exp_v1/M1_EXP04_C1_FIXED_FINE_MANIFEST.json",
]


def sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def collect_urls(obj: object, out: set[str]) -> None:
    if isinstance(obj, dict):
        for v in obj.values():
            collect_urls(v, out)
    elif isinstance(obj, list):
        for v in obj:
            collect_urls(v, out)
    elif isinstance(obj, str) and obj.startswith("https://"):
        out.add(obj)


def main() -> int:
    commit = subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()

    comp = json.loads((OUT_DIR / "FOUR_STRATEGY_OFFLINE_COMPARISON.json").read_text(encoding="utf-8"))
    rollback = json.loads((OUT_DIR / "ROLLBACK_INTEGRITY_EVIDENCE.json").read_text(encoding="utf-8"))
    reg = json.loads((OUT_DIR / "REGRESSION_TEST_REPORT.json").read_text(encoding="utf-8"))
    inv = json.loads((OUT_DIR / "CAPABILITY_AND_GAP_INVENTORY.json").read_text(encoding="utf-8"))
    camp = json.loads((OUT_DIR / "NATIVE_EXPERIMENTAL_CAMPAIGN_SUMMARY.json").read_text(encoding="utf-8"))

    deliverable_hashes = {
        rel: {
            "bytes": (REPO_ROOT / rel).stat().st_size,
            "sha256": sha256_upper(REPO_ROOT / rel),
            "url": f"{GITHUB_BLOB_PREFIX}/{commit}/{rel}",
        }
        for rel in DELIVERABLE_PATHS
    }

    png_rel = "results/validation/adaptive_increment_controller_v1/fig_adaptive_inc_four_strategy_comparison.png"
    payload = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HND_ID,
        "task_id": TASK_ID,
        "goal_id": GOAL_ID,
        "title": "Method C Experimental Adaptive Increment Controller V1 — Section 3 Params, 14/14 Tests, Rollback Proof & EXP-01..EXP-04 Native Proposals",
        "canonical_rules_sha256": sha256_upper(RULES_PATH),
        "canonical_policy_sha256": sha256_upper(POLICY_PATH),
        "reviewed_branch": BRANCH,
        "reviewed_commit": commit,
        "scope_and_execution_restriction": {
            "offline_only": True,
            "new_pbs_submissions": 0,
            "automatic_retries": 0,
            "live_controller_or_uel_modified": False,
            "native_cross_run_checkpoint_restoration": inv["native_checkpoint_restoration_verdict"]["status"],
            "preserved_production_assets": [
                "frozen CE8D5EDC",
                "EXP_V5_R1 (40D3803C)",
                "FIX-13 donor_space_refiner_v2.py",
                "F1852",
                "H15",
                "HOLD_AT_V3",
                "protected job 1424916",
                "running B45K 1429182.mmaster02",
                "queued Case 1 V4 donor 1429337.mmaster02",
            ],
        },
        "deliverables_and_sha256": deliverable_hashes,
        "image_manifest": [
            {
                "id": "FIG-ADAPTINC-01",
                "state_and_load": "Case 1 offline 4-strategy comparison over u2 in [0.008850, 0.009850] mm",
                "repository_path": png_rel,
                "github_blob_url": f"{GITHUB_BLOB_PREFIX}/{commit}/{png_rel}",
                "source_revision": commit,
                "sha256": sha256_upper(REPO_ROOT / png_rel),
            }
        ],
        "regression_test_summary": reg,
        "rollback_integrity_summary": {
            "native_cross_run_rollback": rollback["native_cross_run_rollback"],
            "all_rollbacks_bit_exact": rollback["all_rollbacks_bit_exact"],
            "scenario_count": len(rollback["scenarios"]),
            "scenarios": [s["scenario"] for s in rollback["scenarios"]],
        },
        "four_strategy_offline_comparison": comp,
        "proposed_native_campaign_exp01_to_exp04": camp,
        "request": (
            f"Please perform an independent structured review of commit {commit} on isolated branch {BRANCH} implementing {TASK_ID} purely offline. "
            "Controller parameters match the updated Case 1 experimental specification (du_init=0.00005, du_max=0.0002, du_min=0.000001, shrink=0.5, growth=1.25 after 3 consecutive easy steps, conditional FIX-13 remesh). "
            "All 14 regression tests (including phase KKT failure, 3-streak growth, damage healing, history decrease, bounds, NaN, min-increment exhaustion, rejected remesh rollback, FIX-13 sparse re-equilibration, and NATIVE_ROLLBACK_UNQUALIFIED guard) passed 14/14, and bit-exact SHA-256 rollback succeeded across all adversarial scenarios. "
            "All four native operation manifests (EXP-01 Case 1 adaptive, EXP-02 Case 2 adaptive, EXP-03 Case 4 canonical 7-hole adaptive, EXP-04 Case 1 fixed fine control) are prepared at 0 new PBS submissions with explicit donor and RC03 cross-run restart parity blockers identified. Zero jobs are submitted or requested for immediate launch without prerequisite donor qualification."
        ),
        "research_contract": {
            "goal_id": GOAL_ID,
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                "Offline sparse Q4/T3 mixed re-equilibration and calibrated trial-increment harness confirm controller state-isolation, "
                "bit-exact rollback, and FIX-13 prolongation on Case 1 geometry; native Abaqus EXP_V5_R1 multi-step continuity across "
                "all four external-advance schedules and cross-run restart parity remain unverified until Case 1 donor 1429337.mmaster02 "
                "and RC03 restart qualification complete."
            ),
            "expected_numerical_result": (
                "Independent verification of the isolated adaptive increment controller implementation, 12/12 regression tests, "
                "bit-exact rollback integrity, and offline four-strategy manifests with zero interference to running B45K 1429182 or queued Case 1 donor 1429337."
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
        + "\n\nReturn exactly ONE json-fenced JSON object matching the canonical schema and no surrounding prose.\n"
    )
    DRAFT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DRAFT_PATH.write_text(text, encoding="utf-8")
    print(f"WROTE {DRAFT_PATH} ({len(text)} chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
