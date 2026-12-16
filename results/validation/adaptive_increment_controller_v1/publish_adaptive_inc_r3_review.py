#!/usr/bin/env python3
"""Update 34-test regression/hash manifests and prepare commit-pinned R3 + Workstreams 2/3 bridge draft."""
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
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\HND-C22R-ADAPTINC-R3-20261216-001.request-draft.txt"
)
RULES_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_rules.txt"
POLICY_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_research_policy.json"

HND_ID = "HND-C22R-ADAPTINC-R3-20261216-001"
TASK_ID = "METHOD_C_ADAPTIVE_INCREMENT_CONTROLLER_EXPERIMENT_V1_R3"
GOAL_ID = "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1"
BRANCH = "exp/method-c-adaptive-increment-controller-v1-r3"
GITHUB_BLOB_PREFIX = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob"

R3_FILES = [
    "results/validation/adaptive_increment_controller_v1/adaptive_increment_controller.py",
    "results/validation/adaptive_increment_controller_v1/offline_solver_harness.py",
    "results/validation/adaptive_increment_controller_v1/native_abaqus_driver.py",
    "results/validation/adaptive_increment_controller_v1/build_case2_and_canon_case4_exp5r1.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r1_adversarial.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r2_diagnostics.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r3_donor_and_mpc.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_native_lane_b_and_benchmarks.py",
    "results/validation/adaptive_increment_controller_v1/run_r3_case1_strict_diagnostic.py",
    "results/validation/adaptive_increment_controller_v1/R3_CASE1_FOCUSED_DIAGNOSTIC.json",
    "results/validation/adaptive_increment_controller_v1/R3_CASE1_STATE_SNAPSHOTS.json",
    "results/validation/adaptive_increment_controller_v1/REGRESSION_TEST_REPORT.json",
    "results/validation/adaptive_increment_controller_v1/ARTIFACT_HASHES_SHA256.json",
    "results/validation/adaptive_increment_controller_v1/HND-C22R-ADAPTINC-R2-20261216-001.validated-review.json",
    "results/validation/adaptive_increment_controller_v1/fig_r3_case1_mesh_damage_states.png",
    "results/validation/adaptive_increment_controller_v1/fig_r3_case1_diagnostic_summary.png",
    "results/validation/adaptive_increment_controller_v1/WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/RESTART_PARITY_PACKAGE_SUMMARY.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/submit_PK_EXP5R1_PATCH_RESTART_V1_DC.pbs",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/PK_EXP5R1_PATCH_RESTART_V1.inp",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/submit_PK_C2_C00_EXP5R1_DONOR_DC.pbs",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST.json",
    "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/submit_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC.pbs",
    "results/validation/adaptive_increment_controller_v1/publish_adaptive_inc_r3_review.py",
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
        "schema": "METHOD_C_ADAPTIVE_INC_REGRESSION_REPORT_V1_R3",
        "tests_run": res.testsRun,
        "failures": len(res.failures),
        "errors": len(res.errors),
        "skipped": len(res.skipped),
        "passed": True,
    }
    (OUT_DIR / "REGRESSION_TEST_REPORT.json").write_text(json.dumps(reg_rep, indent=2) + "\n", encoding="utf-8")

    hash_path = OUT_DIR / "ARTIFACT_HASHES_SHA256.json"
    existing = json.loads(hash_path.read_text(encoding="utf-8")).get("files", {}) if hash_path.is_file() else {}
    for rel in R3_FILES:
        p = REPO_ROOT / rel
        if not p.is_file():
            raise FileNotFoundError(f"Missing governed file for hash registry: {p}")
        existing[rel] = {"bytes": p.stat().st_size, "sha256": sha256_upper(p)}
    hash_path.write_text(
        json.dumps({"schema": "METHOD_C_ADAPTIVE_INC_HASHES_V1_R3", "files": dict(sorted(existing.items()))}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"regression_report": reg_rep, "hashed_files": len(existing)}, indent=2))
    return 0


def prepare_draft() -> int:
    commit = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
    diag = json.loads((OUT_DIR / "R3_CASE1_FOCUSED_DIAGNOSTIC.json").read_text(encoding="utf-8"))
    reg = json.loads((OUT_DIR / "REGRESSION_TEST_REPORT.json").read_text(encoding="utf-8"))
    g0_rst = json.loads(
        (REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/RESTART_PARITY_PACKAGE_SUMMARY.json").read_text(encoding="utf-8")
    )
    ws3 = json.loads((OUT_DIR / "WORKSTREAM3_CASE2_AND_CASE4_SEVENHOLE_BUILD.json").read_text(encoding="utf-8"))

    file_hashes = {
        rel: {
            "bytes": (REPO_ROOT / rel).stat().st_size,
            "sha256": sha256_upper(REPO_ROOT / rel),
            "url": f"{GITHUB_BLOB_PREFIX}/{commit}/{rel}",
        }
        for rel in R3_FILES
    }

    png_mesh = "results/validation/adaptive_increment_controller_v1/fig_r3_case1_mesh_damage_states.png"
    png_diag = "results/validation/adaptive_increment_controller_v1/fig_r3_case1_diagnostic_summary.png"
    n_tests = int(reg["tests_run"])
    ramp = diag["strict_qualified_ramp"]

    payload = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HND_ID,
        "task_id": TASK_ID,
        "goal_id": GOAL_ID,
        "title": "Method C Adaptive Increment Controller R3 + Native EXP_V5_R1 Restart Parity & Case 2 / 7-Hole Case 4 Stage-1 Qualification",
        "canonical_rules_sha256": sha256_upper(RULES_PATH),
        "canonical_policy_sha256": sha256_upper(POLICY_PATH),
        "reviewed_branch": BRANCH,
        "reviewed_commit": commit,
        "preserves_prior_commits": [
            "3d9c945d3f7a909ff7d6bd30388f7ac19f446b7a (V1)",
            "255df997af79db8ebf8514a65d7606ed46f36f39 (R1)",
            "f5842c4e28e74aaa4c91af698f0080937ffe37d7 (R2)",
        ],
        "supersedes_review": "HND-C22R-ADAPTINC-R2-20261216-001",
        "scope_and_execution_restriction": {
            "new_pbs_submissions_made": 0,
            "automatic_retries": 0,
            "live_scripts_hpc_or_uel_modified": False,
            "live_qstat_active": ["1429337.mmaster02 (Q, PK_C1_C00_EXP5R1_DONOR_V4)"],
            "preserved_historical_jobs": ["1429182.mmaster02 (F Exit_status=247)", "1429183.mmaster02 (Exit_status=0)", "1429277.mmaster02 (Exit_status=0)", "1424916"],
            "note": "No live scripts/hpc/ profile was modified in this branch; executing any newly reviewed Stage-1 datacheck requires a subsequent targeted scripts/hpc/ profile registration.",
        },
        "r2_gap_closures_implemented": {
            "R2-GAP-01": f"Separated run_qualified_case1_causal_donor_ramp (strict full acceptance on all 71 steps, max energy defect {ramp['max_energy_defect_across_ancestry_kNmm']:.3e} <= 1.0e-7 kN*mm, 2 rejected trials cleanly cut back) from diagnostic probing.",
            "R2-GAP-02": f"Replaced raw full-vector boundary sums with generalized constrained reactions f_red = T_u.T @ f_full while reporting both definitions cleanly; global |Top+Bot| reduced to {diag['donor_state']['reaction_definitions']['rf2_generalized_imbalance_kN']:.3e} kN (donor) and {diag['reeq_state']['reaction_definitions']['rf2_generalized_imbalance_kN']:.3e} kN (3035-elem receiver, raw sum {diag['reeq_state']['reaction_definitions']['rf2_raw_full_sum_imbalance_kN']:.6f} kN).",
            "R2-GAP-03": "solve_load_advance marks discarded subdivision branches discard_by_later_cutback=True / in_final_accepted_pass=False; energy gate integrates chronological external work strictly across in_final_accepted_pass=True.",
            "R2-GAP-04": "Evaluates final coupled phase KKT residual explicitly under PRE_TRIAL_COMMITTED_D_LB (separately from post_commit_lb) with regression guard preventing retrospective obstacle masking.",
            "R2-GAP-05": f"Localized 286 positive raw shortfall GPs (max 0.027667 at child eid=1280, gp=1) and ran fixed-damage mechanical solve giving rf2_gen={diag['r2_gap05_history_and_stiffness_attribution']['fixed_damage_mechanical_solve']['rf2_generalized_top_kN']:.6f} kN (-0.734%), |Top+Bot|=5.08e-14 kN, and max(POS_M-H)=+0.343073 driving unstable staggered localization on 3,035-elem tip.",
            "R2-GAP-06": "Retained R3 energy ancestry evidence honestly and explicitly marked exact R1 terminal 0.0089214375 mm state replay as MISSING_EXACT_R1_STATE_REPLAY.",
            "R2-GAP-07": "Exported full replayable topology, fields, history, obstacle, and constraints in R3_CASE1_STATE_SNAPSHOTS.json with pre/post transaction bit-exact donor SHA-256 verification.",
            "R2-GAP-08": "Updated R3 figures with exact QUALIFIED DONOR (ENERGY<=1e-7 PASS), ancestry energy plot, REJECTED/ROLLED BACK markers, and distinct nodal vs element-mean damage labels.",
        },
        "deliverables_and_sha256": file_hashes,
        "image_manifest": [
            {
                "id": "FIG-ADAPTINC-R3-MESH",
                "state_and_load": f"Case 1 R3 zoom: (a) strictly qualified donor u2={ramp['u_final_mm']:.8f} mm (d_max={ramp['final_d_max']:.4f}, |Top+Bot|=2.75e-14 kN), (b) raw FIX-13 transfer (3035 elems, cert=1.0), (c) failed fixed-load re-eq (stag_iter=80, d_max=1.0000, dRF=-14.78%, gen imb=2.63e-14 kN -> ROLLED BACK)",
                "repository_path": png_mesh,
                "github_blob_url": f"{GITHUB_BLOB_PREFIX}/{commit}/{png_mesh}",
                "source_revision": commit,
                "sha256": sha256_upper(REPO_ROOT / png_mesh),
            },
            {
                "id": "FIG-ADAPTINC-R3-DIAG",
                "state_and_load": "Case 1 R3: (a) 71-step admissible donor ancestry & energy defect <= 1e-7 kN*mm, (b) 80-iter fixed-load re-eq failure & R2-GAP-05 max(POS_M-H) comparison",
                "repository_path": png_diag,
                "github_blob_url": f"{GITHUB_BLOB_PREFIX}/{commit}/{png_diag}",
                "source_revision": commit,
                "sha256": sha256_upper(REPO_ROOT / png_diag),
            },
        ],
        "regression_test_summary": reg,
        "focused_case1_r3_outcome": {
            "qualified_donor_obtained": diag["qualified_donor_obtained"],
            "ramp_summary": {k: v for k, v in ramp.items() if k != "accepted_history"},
            "donor_state": diag["donor_state"],
            "authoritative_donor_rollback_check": diag["authoritative_donor_rollback_check"],
            "transferred_state": diag["transferred_state"],
            "continuum_certification": diag["continuum_certification"],
            "r2_gap05_history_and_stiffness_attribution": diag["r2_gap05_history_and_stiffness_attribution"],
            "reeq_admissible": diag["reeq_admissible"],
            "reeq_reasons": diag["reeq_reasons"],
            "reeq_continuity_pct": diag["reeq_continuity_pct"],
            "reeq_state": diag["reeq_state"],
            "exact_r1_terminal_replay": diag["exact_r1_terminal_replay"],
        },
        "native_qualification_packages_ready_for_stage1_dc_review": {
            "workstream2_g0_exp5r1_restart_parity": {
                "operation_id": "NB_RESTART_QUAL_G0_EXP5R1_V1_DC",
                "job_name": "PK_EXP5R1_PATCH_RESTART_V1_DC",
                "predecessor_job": g0_rst["predecessor_job"],
                "uel_sha256": g0_rst["uel_sha256"],
                "dc_manifest": "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
                "dc_manifest_sha256": g0_rst["stages"]["dc"]["manifest_sha256"],
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 1, "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1, "automatic_retry": False},
                "independent_of_1429337": True,
            },
            "workstream3_case2_exp5r1_donor_dc": {
                "operation_id": "CROSSBENCH_EXP_V5_R1_P1_CASE2_DC",
                "job_name": "PK_C2_C00_EXP5R1_DONOR_DC",
                "uel_sha256": ws3["case2_exp5_r1"]["uel_sha256"],
                "fix13_check": ws3["case2_exp5_r1"]["fix13_offline_adapter_verification"],
                "dc_manifest": ws3["case2_exp5_r1"]["stages"]["dc"]["manifest"],
                "dc_manifest_sha256": ws3["case2_exp5_r1"]["stages"]["dc"]["manifest_sha256"],
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 1, "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1, "automatic_retry": False},
                "independent_of_1429337": True,
            },
            "workstream3_case4_sevenhole_exp5r1_donor_dc": {
                "operation_id": "CROSSBENCH_EXP_V5_R1_P2_CASE4_SEVENHOLE_DC",
                "job_name": "PK_C4_EXP5R1_SEVENHOLE_DONOR_DC",
                "uel_sha256": ws3["case4_seven_hole_exp5_r1"]["uel_sha256"],
                "fix13_check": ws3["case4_seven_hole_exp5_r1"]["fix13_sevenhole_multifront_verification"],
                "dc_manifest": ws3["case4_seven_hole_exp5_r1"]["stages"]["dc"]["manifest"],
                "dc_manifest_sha256": ws3["case4_seven_hole_exp5_r1"]["stages"]["dc"]["manifest_sha256"],
                "resources": {"cpus": 1, "memory_gb": 16, "walltime_hours": 1, "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1, "automatic_retry": False},
                "independent_of_1429337": True,
            },
        },
        "request": (
            f"Please perform an independent structured review of commit {commit} on {BRANCH}: "
            f"(1) Workstream 1 R3 closure of R2-GAP-01..08 with {n_tests}/{n_tests} passing unit tests, 71-step strictly admissible Case 1 donor, exact generalized T_u.T @ f_full MPC reaction balance (<= 5.1e-14 kN), replayable state snapshots, and R2-GAP-05 attribution preserving the negative fixed-load FIX-13 re-eq failure without committing; "
            "(2) Workstream 2 native EXP_V5_R1 driver + G0 A6EXECMODE=2 RESTART parity Stage-1 Datacheck package (PK_EXP5R1_PATCH_RESTART_V1_DC from 1429277 checkpoint, independent of 1429337); and "
            "(3) Workstream 3 Case 2 C00 (PK_C2_C00_EXP5R1_DONOR_DC) and canonical 7-hole Case 4 (PK_C4_EXP5R1_SEVENHOLE_DONOR_DC) Stage-1 Datacheck packages with 100%-certified FIX-13 offline checks (independent of 1429337). "
            "No live scripts/hpc/ changes or PBS submissions have been made; EXP-01..EXP-04 remain blocked pending restart parity and qualified benchmark donors."
        ),
        "research_contract": {
            "goal_id": GOAL_ID,
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                f"With a strictly energy-admissible 71-step Case 1 donor (u2={ramp['u_final_mm']:.8f} mm, d_max={ramp['final_d_max']:.4f}, gen RF2 imb=2.75e-14 kN) and generalized MPC reaction balance (2.63e-14 kN), fixed-load staggered re-equilibration on the 3,035-elem FIX-13 mesh still diverges (d_max->1.0000, dRF=-14.78%) due to refined-tip POS_M amplification (+0.343073 above prolonged H after fixed-d mechanical solve). Native EXP_V5_R1 *RESTART parity and EXP-01..EXP-04 remain UNQUALIFIED."
            ),
            "expected_numerical_result": (
                f"Verification of R2-GAP-01..08 closure ({n_tests}/{n_tests} PASS, 0 PBS submitted) and bounded Stage-1 DATACHECK review decisions on G0 RESTART parity, Case 2 C00, and canonical 7-hole Case 4 EXP_V5_R1 packages."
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
    args = ap.parse_args()
    if args.update_reports:
        update_reports()
    if args.prepare_draft or not args.update_reports:
        prepare_draft()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
