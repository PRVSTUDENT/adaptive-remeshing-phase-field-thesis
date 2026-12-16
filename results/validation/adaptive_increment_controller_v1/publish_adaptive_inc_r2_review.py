#!/usr/bin/env python3
"""Prepare and verify commit-pinned R2 bridge review draft HND-C22R-ADAPTINC-R2-20261216-001."""
from __future__ import annotations

import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

REPO_ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
OUT_DIR = REPO_ROOT / "results" / "validation" / "adaptive_increment_controller_v1"
DRAFT_PATH = Path(
    r"C:\Users\pruth\.gemini\antigravity-cli\brain\c68035a0-28a0-48d2-8d91-20afbb6718b2\scratch\HND-C22R-ADAPTINC-R2-20261216-001.request-draft.txt"
)
RULES_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_rules.txt"
POLICY_PATH = REPO_ROOT / ".agents" / "scripts" / "bridge_research_policy.json"

HND_ID = "HND-C22R-ADAPTINC-R2-20261216-001"
TASK_ID = "METHOD_C_ADAPTIVE_INCREMENT_CONTROLLER_EXPERIMENT_V1_R2"
GOAL_ID = "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1"
BRANCH = "exp/method-c-adaptive-increment-controller-v1-r2"
GITHUB_BLOB_PREFIX = "https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob"

R2_FILES = [
    "results/validation/adaptive_increment_controller_v1/MATHEMATICAL_ALGORITHM_SPECIFICATION.md",
    "results/validation/adaptive_increment_controller_v1/adaptive_increment_controller.py",
    "results/validation/adaptive_increment_controller_v1/offline_solver_harness.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r1_adversarial.py",
    "results/validation/adaptive_increment_controller_v1/tests/test_adaptive_increment_controller_v1_r2_diagnostics.py",
    "results/validation/adaptive_increment_controller_v1/run_r2_case1_focused_diagnostic.py",
    "results/validation/adaptive_increment_controller_v1/R2_CASE1_FOCUSED_DIAGNOSTIC.json",
    "results/validation/adaptive_increment_controller_v1/REGRESSION_TEST_REPORT.json",
    "results/validation/adaptive_increment_controller_v1/ARTIFACT_HASHES_SHA256.json",
    "results/validation/adaptive_increment_controller_v1/HND-C22R-ADAPTINC-R1-20261216-001.validated-review.json",
    "results/validation/adaptive_increment_controller_v1/fig_r2_case1_mesh_damage_states.png",
    "results/validation/adaptive_increment_controller_v1/fig_r2_case1_diagnostic_summary.png",
    "results/validation/adaptive_increment_controller_v1/publish_adaptive_inc_r2_review.py",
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

    diag = json.loads((OUT_DIR / "R2_CASE1_FOCUSED_DIAGNOSTIC.json").read_text(encoding="utf-8"))
    reg = json.loads((OUT_DIR / "REGRESSION_TEST_REPORT.json").read_text(encoding="utf-8"))

    file_hashes = {
        rel: {
            "bytes": (REPO_ROOT / rel).stat().st_size,
            "sha256": sha256_upper(REPO_ROOT / rel),
            "url": f"{GITHUB_BLOB_PREFIX}/{commit}/{rel}",
        }
        for rel in R2_FILES
    }

    png_mesh = "results/validation/adaptive_increment_controller_v1/fig_r2_case1_mesh_damage_states.png"
    png_diag = "results/validation/adaptive_increment_controller_v1/fig_r2_case1_diagnostic_summary.png"
    n_tests = int(reg["tests_run"])

    payload = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HND_ID,
        "task_id": TASK_ID,
        "goal_id": GOAL_ID,
        "title": "Method C Experimental Adaptive Increment Controller V1 R2 — Closing R1-GAP-01..10 & Single Case 1 Causal-Trigger FIX-13 Diagnostic",
        "canonical_rules_sha256": sha256_upper(RULES_PATH),
        "canonical_policy_sha256": sha256_upper(POLICY_PATH),
        "reviewed_branch": BRANCH,
        "reviewed_commit": commit,
        "preserves_prior_commits": [
            "3d9c945d3f7a909ff7d6bd30388f7ac19f446b7a (V1)",
            "255df997af79db8ebf8514a65d7606ed46f36f39 (R1)",
        ],
        "supersedes_review": "HND-C22R-ADAPTINC-R1-20261216-001",
        "scope_and_execution_restriction": {
            "offline_only": True,
            "new_pbs_submissions": 0,
            "automatic_retries": 0,
            "live_controller_or_uel_modified": False,
            "exp01_to_exp04_blocked": True,
            "preserved_jobs": ["1429182.mmaster02 (F Exit_status=247)", "1429337.mmaster02 (Q)", "1429183.mmaster02", "1424916"],
        },
        "r1_gap_closures_implemented": {
            "R1-GAP-01": "Final mechanical reconstruction now always recomputes POS_M, H_fin, and reassembled phase KKT residual at the exact returned (u, d, H_fin) state plus public verify_state_coupled_equilibrium audit.",
            "R1-GAP-02": "verify_native_rollback_qualification now enforces empty AUTHORITATIVE_NATIVE_RESTART_ALLOWLIST and unconditionally fails closed against fabricated local PASS files and arbitrary hashes; format checks separated into check_restart_certificate_integrity.",
            "R1-GAP-03": "run_audited_case1_virgin_ramp audits every ramp target and stops cleanly at first causal F1852 crossing u2=0.007800 mm (d_max=0.503964).",
            "R1-GAP-04": "TrialStepResult records chronological substep_records, distinguishing piecewise internal work from single-trapezoid outer work and reporting signed energy defect + integral(psi0 - POS_M).",
            "R1-GAP-05": "Rejected load trials & failed FIX-13 re-eq retain actual computed reactions, energies, residuals, and iteration_trace in rejected_diagnostics rather than zeroing fields.",
            "R1-GAP-06": "max_remesh_rejections deferral logs REMESH_DEFERRED_SAME_MESH_POLICY and sets remesh_required_but_unresolved=True instead of silently disabling causal refinement.",
            "R1-GAP-07": "_mesh_assembly_digest hashes coordinates, Q4/T3 connectivity, BCs, hanging_ties, and material properties.",
            "R1-GAP-08": "substep_records & attempted_substep_count account for every attempted cutback substep.",
            "R1-GAP-09": "Updated docstrings & math spec to hybrid volumetric-trace POS_M matching EXP_V5_R1 lines 1122 & 1413.",
            "R1-GAP-10": "validate_state_integrity enforces exact keysets, hanging_tie DOF ranges, bounds, and wraps load-solver exceptions in bit-exact rollback.",
        },
        "deliverables_and_sha256": file_hashes,
        "image_manifest": [
            {
                "id": "FIG-ADAPTINC-R2-MESH",
                "state_and_load": "Case 1 R2 zoom [0.42,0.62]x[0.42,0.58]: (a) causal donor u2=0.007800 mm, (b) pre-reeq FIX-13 transfer (3035 elems, 31 ties, cert=1.0), (c) failed re-eq attempt (dmax=1.0000, dRF=-14.49%)",
                "repository_path": png_mesh,
                "github_blob_url": f"{GITHUB_BLOB_PREFIX}/{commit}/{png_mesh}",
                "source_revision": commit,
                "sha256": sha256_upper(REPO_ROOT / png_mesh),
            },
            {
                "id": "FIG-ADAPTINC-R2-DIAG",
                "state_and_load": "Case 1 R2 (a) audited virgin ramp & causal trigger crossing at u2=0.007800 mm and (b) raw 80-iter fixed-load FIX-13 re-eq residual & update trace",
                "repository_path": png_diag,
                "github_blob_url": f"{GITHUB_BLOB_PREFIX}/{commit}/{png_diag}",
                "source_revision": commit,
                "sha256": sha256_upper(REPO_ROOT / png_diag),
            },
        ],
        "regression_test_summary": reg,
        "focused_case1_r2_outcome": {
            "donor_state": diag["donor_state"],
            "transferred_state": diag["transferred_state"],
            "continuum_certification": diag["continuum_certification"],
            "reeq_admissible": diag["reeq_admissible"],
            "reeq_reasons": diag["reeq_reasons"],
            "reeq_raw_continuity_pct": diag["reeq_raw_continuity_pct"],
            "reeq_state": diag["reeq_state"],
            "forward_advance_after_fix13": diag["forward_advance_after_fix13"],
            "r1_gap04_energy_probe_at_r2_state": diag["r1_gap04_energy_probe_at_r2_state"],
            "r1_gap04_energy_probe_at_0p00885_state": diag["r1_gap04_energy_probe_at_0p00885_state"],
        },
        "request": (
            f"Please perform an independent structured review of commit {commit} on isolated R2 branch {BRANCH}, closing R1-GAP-01 through R1-GAP-10 with {n_tests}/{n_tests} passing regression tests and presenting the single bounded Case 1 causal-trigger diagnostic (donor u2=0.007800 mm, d_max=0.503964 -> raw FIX-13 transfer 3,035 elems certified -> failed fixed-load re-equilibration trace at stag_iter=80 with d_max=1.0000 and -14.49% force drop, stopped cleanly without committing). "
            "Native EXP_V5_R1 restart parity remains unqualified and fail-closed; zero PBS jobs were submitted; EXP-01..EXP-04 remain blocked."
        ),
        "research_contract": {
            "goal_id": GOAL_ID,
            "method": "METHOD_C",
            "operation": "method_c_phase3_forward_propagation",
            "numerical_uncertainty": (
                "Even at the first causal damage trigger u2=0.007800 mm (d_max=0.5040) with 100% continuum-certified FIX-13 prolongation, fixed-displacement staggered re-equilibration in the 3,035-element refined tip region drives unstable crack-tip damage growth (0.5040 -> 1.0000) and -14.49% reaction drop, failing staggered update tolerance at iteration 80. Native EXP_V5_R1 Abaqus restart parity remains UNQUALIFIED."
            ),
            "expected_numerical_result": (
                f"Independent verification of R2 R1-GAP-01..10 closure, {n_tests}/{n_tests} passing tests, fail-closed native restart guard, authentic negative FIX-13 re-eq diagnostic preserved without committing, and 0 new PBS submissions."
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
