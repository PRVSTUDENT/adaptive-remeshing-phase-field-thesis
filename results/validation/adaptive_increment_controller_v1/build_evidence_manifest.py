#!/usr/bin/env python3
"""Build EVIDENCE_MANIFEST_20261217.json with commit-pinned GitHub blob URLs and SHA-256 hashes."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
THIS = ROOT / "results/validation/adaptive_increment_controller_v1"
COMMIT = "3da178c21ccedfbdd779ca403fe2b29ab7fd5c1a"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"

ARTIFACTS = [
    ("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_sequence.png",
     "sequence figure: tip-to-rim distance, RF2_end, element count, hold-end RF2 continuity for C00-C07"),
    ("results/validation/adaptive_increment_controller_v1/figures/fig_c2_r125_nols_crack_meshes.png",
     "authentic element-damage contours + conforming Q4+T3 mesh at C03/C04/C05C/C06 terminals (zoom near tip+hole)"),
    ("results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_AND_C4V6_CONTINUATION_REPORT_20261217.md",
     "consolidated continuation report (Case 2 sequence, Case 4 V6 audit, Priority 5 A/B, test retirement)"),
    ("results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json",
     "per-cycle metrics C01-C07 (u2, max_d, elems, RF2/E_el/E_fr continuity, healing, tip, rim distance)"),
    ("results/validation/adaptive_increment_controller_v1/G_CKPT_AUDIT_1429890_C4_V6_COSINE_HOLD.json",
     "Case 4 V6 cosine six-gate G_CKPT audit (job 1429890 Exit 0)"),
    ("results/validation/adaptive_increment_controller_v1/PRIORITY5_CASE2_FLAG_AB_REPORT_20261217.json",
     "Priority 5 energy-consistent H projection flag A/B on Case 2"),
    ("results/validation/adaptive_increment_controller_v1/LEGACY_TEST_RETIREMENT_20261217.json",
     "explicit retirement manifest for 18 superseded legacy candidate tests"),
    ("results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_UPDATED.csv",
     "updated thesis comparison table (CSV)"),
    ("results/validation/adaptive_increment_controller_v1/THESIS_COMPARISON_TABLE_20261217_UPDATED.md",
     "updated thesis comparison table (MD)"),
]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def main() -> int:
    arts = []
    for rel, desc in ARTIFACTS:
        p = ROOT / rel
        assert p.is_file(), rel
        arts.append({"repository_relpath": rel, "sha256": sha(p), "commit_sha": COMMIT,
                     "github_blob_url": url(rel), "description": desc})
    images = [a for a in arts if a["repository_relpath"].endswith(".png")]
    img_manifest = []
    for a, state in zip(images, [
        "C00 baseline (1429595 Inc190) -> C01..C07 conforming R125 NOLS sequence terminals (tip-to-hole-rim 0.1128 -> 0.0000 mm)",
        "C03 (1429901, u2=0.006100) / C04 (1429906, 0.006400) / C05C (1429912, 0.006700) / C06 (1429954, 0.007000 hole-rim breach) terminal element damage on conforming Q4+T3 meshes",
    ]):
        img_manifest.append({
            "state_and_load": state,
            "repository_relpath": a["repository_relpath"],
            "verified_commit_pinned_github_url": a["github_blob_url"],
            "sha256": a["sha256"],
            "commit_sha": COMMIT,
            "field_provenance": "element max GP SDV1 (authentic Abaqus ODB, dummy-offset removed) on original connectivity; hole boundary overlaid; tip = node d>=0.5 nearest hole centre",
        })
    out = {
        "schema": "METHOD_C_EVIDENCE_MANIFEST_V1",
        "date": "2026-12-17",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "unit": "cases 2 (off-axis hole), 4/5 V6",
        "commit_sha": COMMIT,
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "artifacts": arts,
        "image_manifest": img_manifest,
        "receipts": {
            "c04_dc_receipt": "project_coordination/p1_c2_c04_r125_nols_stage1_terminal_receipt.json",
            "c05_dc_receipt": "project_coordination/p1_c2_c05_r125_nols_stage1_terminal_receipt.json",
            "c05b_dc_receipt": "project_coordination/p1_c2_c05b_r125_nols_stage1_terminal_receipt.json",
            "c05c_dc_receipt": "project_coordination/p1_c2_c05c_r125_nols_stage1_terminal_receipt.json",
            "c06_dc_receipt": "project_coordination/p1_c2_c06_r125_nols_stage1_terminal_receipt.json",
            "c07_dc_receipt": "project_coordination/p1_c2_c07_r125_nols_stage1_terminal_receipt.json",
            "c4_v6_dc_receipt": "project_coordination/p2_c4_v6_cosine_stage1_terminal_receipt.json",
        },
    }
    (THIS / "EVIDENCE_MANIFEST_20261217.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("WROTE EVIDENCE_MANIFEST_20261217.json; artifacts", len(arts), "images", len(img_manifest))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
