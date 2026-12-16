#!/usr/bin/env python3
"""Update 38-test R4 regression/hash manifests and prepare commit-pinned R4 bridge review draft."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import unittest
import urllib.request
from pathlib import Path

REPO_ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT_DIR = REPO_ROOT / "results" / "validation" / "adaptive_increment_controller_v1"
DRAFT_PATH = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\HND-C22R-ADAPTINC-R4-20261216-001.request-draft.txt"
)
RULES_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_rules.txt"
POLICY_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_research_policy.json"

HND_ID = "HND-C22R-ADAPTINC-R4-20261216-001"
TASK_ID = "METHOD_C_ADAPTIVE_INCREMENT_CONTROLLER_EXPERIMENT_V1_R4"
GOAL_ID = "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1"
BRANCH = "exp/method-c-adaptive-increment-controller-v1-r3"
MODEL_USED = "Gemini 4 Neon (High)"
GITHUB_BLOB_PREFIX = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob"

R4_FILES = [
    "results/validation/adaptive_increment_controller_v1/offline_solver_harness.py",
    "results/validation/adaptive_increment_controller_v1/native_abaqus_driver.py",
    "results/validation/adaptive_increment_controller_v1/build_case2_and_canon_case4_exp5r1.py",
    "results/validation/adaptive_increment_controller_v1/run_r4_snapshot_attribution_replay.py",
    "results/validation/adaptive_increment_controller_v1/R4_CASE1_SNAPSHOT_ATTRIBUTION_REPLAY.json",
    "results/validation/adaptive_increment_controller_v1/build_lane_b_stage1_controller_candidate.py",
    "results/validation/adaptive_increment_controller_v1/controller_lane_b_stage1_dc_candidate/CANDIDATE_SUMMARY.json",
    "results/validation/adaptive_increment_controller_v1/controller_lane_b_stage1_dc_candidate/exp_v5_g0_patch_trust_root.py",
    "results/validation/adaptive_increment_controller_v1/controller_lane_b_stage1_dc_candidate/exp_v5_g0_patch_trust_root.py.patch",
    "results/validation/adaptive_increment_controller_v1/controller_lane_b_stage1_dc_candidate/preflight_package49_authorization.py",
    "results/validation/adaptive_increment_controller_v1/controller_lane_b_stage1_dc_candidate/preflight_package49_authorization.py.patch",
    "results/validation/adaptive_increment_controller_v1/tests/test_native_lane_b_and_benchmarks.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r4_closure.py",
    "results/validation/adaptive_increment_controller_v1/WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json",
    "results/validation/adaptive_increment_controller_v1/REGRESSION_TEST_REPORT.json",
    "results/validation/adaptive_increment_controller_v1/ARTIFACT_HASHES_SHA256.json",
    "results/validation/adaptive_increment_controller_v1/HND-C22R-ADAPTINC-R3-20261216-001.validated-review.json",
    "results/validation/adaptive_increment_controller_v1/publish_adaptive_inc_r4_review.py",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/RESTART_PARITY_PACKAGE_SUMMARY.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/submit_PK_EXP5R1_PATCH_RESTART_V1_DC.pbs",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST.json",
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


def update_reports() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover(str(OUT_DIR / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    res = runner.run(suite)
    if not res.wasSuccessful():
        raise RuntimeError(f"Regression suite failed: failures={len(res.failures)}, errors={len(res.errors)}")

    reg_rep = {
        "schema": "METHOD_C_ADAPTIVE_INC_REGRESSION_REPORT_V1_R4",
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "passed": True,
    }
    (OUT_DIR / "REGRESSION_TEST_REPORT.json").write_text(json.dumps(reg_rep, indent=2) + "\n", encoding="utf-8")

    hash_path = OUT_DIR / "ARTIFACT_HASHES_SHA256.json"
    existing = json.loads(hash_path.read_text(encoding="utf-8")).get("files", {}) if hash_path.is_file() else {}
    for rel in R4_FILES:
        p = REPO_ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(f"Missing governed file: {p}")
        existing[rel] = {"bytes": p.stat().st_size, "sha256": sha256_upper(p)}
    hash_path.write_text(
        json.dumps({"schema": "METHOD_C_ADAPTIVE_INC_HASHES_V1_R4", "files": dict(sorted(existing.items()))}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"regression_report": reg_rep, "hashed_files": len(existing)}, indent=2))
    return 0


def prepare_draft(job_1429337_status: str) -> int:
    commit = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
    reg = json.loads((OUT_DIR / "REGRESSION_TEST_REPORT.json").read_text(encoding="utf-8"))
    r4_replay = json.loads((OUT_DIR / "R4_CASE1_SNAPSHOT_ATTRIBUTION_REPLAY.json").read_text(encoding="utf-8"))
    cand = json.loads((OUT_DIR / "controller_lane_b_stage1_dc_candidate/CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
    ws3 = json.loads((OUT_DIR / "WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json").read_text(encoding="utf-8"))
    g0_rst = json.loads(
        (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/RESTART_PARITY_PACKAGE_SUMMARY.json").read_text(encoding="utf-8")
    )

    file_hashes = {
        rel: {
            "bytes": (REPO_ROOT / rel).stat().st_size,
            "sha256": sha256_upper(REPO_ROOT / rel),
            "url": f"{GITHUB_BLOB_PREFIX}/{commit}/{rel}",
        }
        for rel in R4_FILES
    }
    n_tests = int(reg["tests_run"])

    payload = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HND_ID,
        "task_id": TASK_ID,
        "goal_id": GOAL_ID,
        "model_used": MODEL_USED,
        "title": "Method C Lane B R4 Closure (R4-01..R4-06 / R3-CRITICAL-01..08) & Isolated 2-File V11 Stage-1 DATACHECK Controller Candidate",
        "canonical_rules_sha256": sha256_upper(RULES_PATH),
        "canonical_policy_sha256": sha256_upper(POLICY_PATH),
        "reviewed_branch": BRANCH,
        "reviewed_commit": commit,
        "supersedes_review": "HND-C22R-ADAPTINC-R3-20261216-001",
        "explicit_owner_authorization_2026_12_16": {
            "timestamp_local": "2026-12-16T19:54:19+01:00",
            "authorized_scope": "Post-2026-12-15 R4 offline development overnight, Lane B only on exp/method-c-adaptive-increment-controller-v1-r3: close R4-01..R4-06 / R3-CRITICAL-01..08, monitor 1429337.mmaster02 (run G_CKPT_01..06 if completed), and submit Stage-1 DATACHECK deployment package for independent review.",
            "hard_execution_limit": "0 new PBS submissions tonight regardless of review outcome; actual DATACHECK/SOLVE deployment and submission await explicit owner morning decision.",
            "preserved_assets": [
                "Lane A code & live scripts/hpc/ UNTOUCHED",
                "Frozen UEL CE8D5EDC & EXP_V5_R1 (40D3803C) UNTOUCHED",
                "FIX-13, F1852, H15, HOLD_AT_V3 & tolerances UNCHANGED",
                "Protected jobs 1424916, 1429182, 1429183, 1429277, 1429337 PRESERVED",
            ],
        },
        "job_1429337_monitoring_status": job_1429337_status,
        "r4_closures": {
            "R4-01_R3-CRITICAL-01": {
                "fix": "Fixed parent_map filter in diagnose_fix13_receiver_history_and_stiffness to match Q4_CHILD/SPLIT_Q4/T3_CHILD and replayed existing R3_CASE1_STATE_SNAPSHOTS.json with 0 new donor ramps and 0 new receiver transactions.",
                "measured_result": {
                    "all_3_snapshot_fingerprints_reconstructed_match": all(v["match"] for v in r4_replay["fingerprint_reconstruction"].values()),
                    "subdivided_parents_count": r4_replay["r4_01_stiffness_attribution"]["subdivided_parents_count"],
                    "subdivided_children_count": r4_replay["r4_01_stiffness_attribution"]["subdivided_children_count"],
                    "top_parent_shift": r4_replay["r4_01_stiffness_attribution"]["top_5_parent_child_stiffness_shifts"][0],
                },
            },
            "R4-02_R3-CRITICAL-08": {
                "fix": "Explicitly separated inherited donor scalar energies from evaluated transferred-state energies and reported reeq continuity against both.",
                "measured_result": r4_replay["r4_02_transferred_scalar_separation"],
            },
            "R4-03_R3-CRITICAL-02_03": {
                "fix": "Hardened parse_native_evidence_dir_to_trial fail-closed: requires ANALYSIS COMPLETE (.dat), THE ANALYSIS HAS COMPLETED SUCCESSFULLY (.sta), rc=0 exec_record, IMIX8 verified + receipt digest match, exact job name/topology/STA-ODB-MSG 1:1 parity, chronological pre-trial d_lb ratcheting from explicit obstacle/prev_state, optional endpoint step/inc/u2 match, and coupled residual gates. Verified by 10 adversarial tamper assertions in test_r4_03.",
            },
            "R4-04_R3-CRITICAL-04": {
                "fix": "Added load_model_physics_spec_from_inp parsing exact EXP_V5_R1 PROPS(1..5)=(l0,Gc,E,nu,k) and N_TOP U1 BC flag; parameterized _VectorizedMeshPhysics & RealStaggeredCase1Backend. Verified G0 (l0=0.05) passes coupled gates natively on 1429277 while Case 1/2 l0=0.0075 fails closed.",
            },
            "R4-05_R3-CRITICAL-05_06_07": {
                "fix": "Added signed GP detJ (>0), signed T3 area, aspect ratio, slit-crossing (=0), domain-area conservation, and exact hanging-edge-filtered void loop checks (Case 2: 1 interior void coarse & refined; canonical Case 4: 7 interior voids coarse & refined; 0 void bridging), classified explicitly as SYNTHETIC_GEOMETRY_AND_SIGNED_JACOBIAN_PROLONGATION_TEST_NOT_PHYSICAL_DONOR. Added isolated 2-file V11 scripts/hpc candidate (0 live edits) registering ONLY the 3 Stage-1 DATACHECK manifests via Invoke-Mode1Execution.ps1 (0 Stage-2 SOLVE profiles, direct_qsub_prohibited=True) and hash-binding all 7 predecessor 1429277 cluster files in PK_EXP5R1_PATCH_RESTART_V1_DC.",
                "case2_geom": ws3["case2_exp5_r1"]["fix13_offline_adapter_verification"],
                "case4_7hole_geom": ws3["case4_seven_hole_exp5_r1"]["fix13_sevenhole_multifront_verification"],
                "predecessor_1429277_file_sha256": g0_rst["predecessor_abaqus_file_sha256"],
                "v11_controller_candidate": cand,
            },
            "R4-06": {
                "fix": "Quantified 3-stage mechanism isolation on existing R3 snapshots without modifying committed state: Stage 1 raw prolongation shortfall (286 GPs, all in subdivided children, max +0.027667), Stage 2 parent-child centroid degradation heterogeneity (43 parents / 172 children, max 29.66% shift at parent 281), Stage 3 fixed-d strain redistribution (max |du|=4.265e-4 mm, 3,521 positive shortfall GPs, max POS_M - H = +0.343073).",
                "measured_result": {
                    "stage1": r4_replay["r4_06_mechanism_isolation"]["stage1_history_sampling_and_interpolation_shortfall"],
                    "stage2": r4_replay["r4_06_mechanism_isolation"]["stage2_parent_child_centroid_stiffness_heterogeneity"],
                    "stage3_summary": {
                        k: v for k, v in r4_replay["r4_06_mechanism_isolation"]["stage3_fixed_d_strain_redistribution"].items()
                        if k != "top_5_fixed_d_shortfall_gps"
                    },
                },
            },
        },
        "deliverables_and_sha256": file_hashes,
        "regression_test_summary": reg,
        "request": (
            f"Model used: {MODEL_USED}. Under explicit current owner authorization (2026-12-16 19:54 CET) overriding the 2026-12-15 freeze for overnight Lane B offline R4 closure only (0 PBS submissions tonight regardless of review outcome), please review commit {commit} on {BRANCH}: "
            f"(1) R4-01..R4-06 closure of R3-CRITICAL-01..08 with {n_tests}/{n_tests} passing tests and exact replay of R3_CASE1_STATE_SNAPSHOTS.json (43 subdivided parents / 172 Q4 children, max 29.66% degradation shift, 3-stage mechanism isolation, inherited vs evaluated transferred energy separation); "
            "(2) Fail-closed native parser + model-specific physics spec (test_r4_03 & test_r4_04); "
            "(3) Signed-Jacobian & exact 1/7 interior void-loop geometry audits for Case 2 & canonical 7-hole Case 4 (explicitly synthetic geometry tests); and "
            "(4) Isolated 2-file V11 controller candidate (controller_lane_b_stage1_dc_candidate/, 0 live edits) registering ONLY the 3 Stage-1 DATACHECK profiles via Invoke-Mode1Execution.ps1 (PK_EXP5R1_PATCH_RESTART_V1_DC with all 7 predecessor 1429277 SHA-256 checks, PK_C2_C00_EXP5R1_DONOR_DC, PK_C4_EXP5R1_SEVENHOLE_DONOR_DC). "
            "No live deployment or PBS submission will occur tonight; owner will decide in the morning."
        ),
        "research_contract": {
            "goal_id": GOAL_ID,
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                "R4-01/R4-06 snapshot replay confirms all 286 raw prolongation shortfalls occur inside the 172 subdivided Q4 children (43 parents, up to 29.66% parent-child centroid degradation shift) and fixed-d mechanical equilibration redistributes tip strain to raise max(POS_M - H) to +0.343073 across 3,521 GPs. Native EXP_V5_R1 *RESTART parity, physical Case 2/7-hole Case 4 donors, and EXP-01..EXP-04 remain UNQUALIFIED; 0 new PBS submitted tonight."
            ),
            "expected_numerical_result": (
                f"Independent verification of R4-01..R4-06 closure ({n_tests}/{n_tests} PASS, 0 PBS) and technical readiness review of the isolated 2-file V11 Stage-1 DATACHECK deployment candidate pending owner morning go-ahead."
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update-reports", action="store_true")
    ap.add_argument("--prepare-draft", action="store_true")
    ap.add_argument("--job-1429337-status", default="QUEUED (job_state=Q in normal_imfdfkmq; G_CKPT_01..06 pending completion)")
    args = ap.parse_args()
    if args.update_reports:
        update_reports()
    if args.prepare_draft or not args.update_reports:
        prepare_draft(args.job_1429337_status)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
