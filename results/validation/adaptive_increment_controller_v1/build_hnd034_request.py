#!/usr/bin/env python3
"""Build HND-C22R-ADAPTINC-VIDEOS-20261219-034 (METHOD_C_CASE_VIDEOS_V1, 0 HPC)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
HID = "HND-C22R-ADAPTINC-VIDEOS-20261219-034"
OUT = ROOT / f"project_coordination/bridge_thesis_review/{HID}.request-draft.txt"
COMMIT = "28d15344d82596641c6aa64352ddea31da02a8e5"
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"


def url(rel: str) -> str:
    return f"https://github.com/{REPO}/blob/{COMMIT}/{rel}"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def main() -> int:
    vdir = "results/validation/adaptive_increment_controller_v1/videos"
    man = json.loads((ROOT / f"{vdir}/METHOD_C_CASE_VIDEOS_MANIFEST_20261219.json").read_text(encoding="utf-8"))
    donor_rel = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c06l_exp5_r2_long_u300000_entryq/solve/PK_C3_C06L_EXP5R2_LONG_U300000.inp"
    rels = {
        "render_script": "results/validation/adaptive_increment_controller_v1/render_method_c_case_videos.py",
        "videos_manifest": f"{vdir}/METHOD_C_CASE_VIDEOS_MANIFEST_20261219.json",
        "session_report": "project_coordination/sessions/2026-12-19_1003_gemini-antigravity_method_c_case_videos.md",
    }
    image_manifest = []
    video_manifest = []
    for k in ("1", "2", "3", "4"):
        c = man["cases"][k]
        image_manifest.append({
            "case_id": f"Case {k} poster (terminal severed frame, 1920x640)",
            "state_or_load": f"terminal u2={c['terminal_u2_mm']} mm, RF2={c['terminal_rf2_kN']} kN; {c['unique_authentic_odb_states']} ODB states",
            "path": c["poster_path"],
            "url": url(c["poster_path"]),
            "commit": COMMIT,
            "source_mesh_revision": COMMIT,
            "sha256": c["poster_sha256"],
        })
        video_manifest.append({
            "case": int(k),
            "path": c["mp4_path"],
            "url": url(c["mp4_path"]),
            "sha256": c["mp4_sha256"],
            "bytes": c["mp4_bytes"],
            "codec": c["codec"],
            "resolution": f"{c['width']}x{c['height']}",
            "fps": c["fps"],
            "duration_s": c["duration_s"],
            "total_video_frames": c["total_video_frames"],
            "unique_authentic_odb_states": c["unique_authentic_odb_states"],
            "missing_odb_cycles": c["missing_odb_cycles"],
            "caveat": c["caveat"],
        })
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": HID,
        "task_id": "METHOD_C_CASE_VIDEOS_V1",
        "title": "4 synchronized 1920x640 H.264 Method C severance videos + poster PNGs (Cases 1-4, 0 HPC)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": COMMIT,
        "model_used": "Gemini Helium (High)",
        "prior_review_reconciled": "HND-C22R-ADAPTINC-DONPREP-20261219-033 (APPROVE / WAIT)",
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                "Visualization-only deliverable using existing authentic Abaqus ODB extracts and .dat histories "
                "(0 new HPC, 0 fabricated frames, 0 missing cycles). Scientific caveats displayed directly on "
                "each video: Case 1 +30.22% peak vs Normal 1430160; Case 2 *C06 (1429954) pre-protocol -12.14% "
                "hold breach (1 frame -2.98e-8); Case 3 causal spine excludes off-spine C05 and discloses C06L "
                "+26.86% peak overshoot vs partial benchmark 4.2319 kN (C06L/C07D saved every 10/5 increments in ODB, "
                "while Col 1 curve draws every .dat increment); Case 4 V7C donor G2/G6 terminal notes (Inc733 pre-peak)."
            ),
            "expected_numerical_result": (
                "4 separate 1920x640 H.264 (yuv420p, 12 fps, faststart) MP4 videos (2.57 MB total) + 4 poster PNGs, "
                "each showing synchronized 1x3 panels (RF2-u2 progressive curve from (0,0) | conforming Q4+T3 mesh | "
                "SDV1 damage contour 0-1 colorbar) with per-frame cycle/job/step/inc/u2/RF2/elements/max_d readout. "
                "All 4 posters visually inspected with zero overlaps."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": sha256_of(donor_rel),
                "donor_step": "Visualizes authentic causal donor-to-severance spines across Cases 1-4 (0 new solves).",
                "indicator_frame_range": "C1: C00(288)->C08(120); C2: C00(190)->C08(1000); C3: C00(589)->C07D(150); C4: V7C(733)->C06(330)",
                "held_out_later_solution": "None executed (0 HPC visualization only).",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 0,
            "active_cluster_jobs_own": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "master_goal_status": "OPEN",
        },
        "image_manifest": image_manifest,
        "video_manifest": video_manifest,
        "evidence_urls": {k: url(v) for k, v in rels.items()},
        "requested_review": {
            "decision_type_A_permission": "0 new HPC executed or requested.",
            "decision_type_B_scientific_acceptance": "Inspect the 4 commit-pinned poster PNGs and MP4 manifest (codec/resolution/hashes/authentic ODB counts/missing_odb_cycles=[]/caveats).",
            "decision_type_C_overall_goal": "Master goal remains OPEN awaiting benchmark/Method A terminations (1430156/1430043/1430228/1430273) or owner go.",
            "question": "Please review the 4 synchronized 1920x640 H.264 Method C severance videos and poster PNGs at commit 28d15344d (0 HPC, 0 missing cycles, all caveats displayed on-screen). Confirm acceptance and whether to release ACTIVE_SESSION.json cleanly awaiting benchmark completions or owner go. Master OPEN; no GOAL_COMPLETE.",
            "model_used": "Gemini Helium (High)",
        },
    }
    body = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    OUT.write_text(body, encoding="utf-8")
    print("WROTE", OUT, "chars", len(body))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
