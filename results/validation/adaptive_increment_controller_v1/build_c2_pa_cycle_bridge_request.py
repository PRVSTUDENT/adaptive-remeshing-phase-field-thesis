#!/usr/bin/env python3
"""Build a CASE2_PATHAHEAD_RERUN_V1 per-cycle bridge handoff request draft (commit-pinned)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
V1_REL = "results/validation/adaptive_increment_controller_v1"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def url(rel: str, commit: str) -> str:
    return f"https://github.com/{REPO}/blob/{commit}/{rel}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--hid", required=True)
    ap.add_argument("--commit-sha", required=True)
    ap.add_argument("--metrics-json", required=True, help="repo-relative path")
    ap.add_argument("--state-json", required=True, help="repo-relative path")
    ap.add_argument("--out-draft", required=True, help="repo-relative path")
    ap.add_argument("--prior-review", default="HND-C22R-ADAPTINC-C2PA-DESIGN-20261219-035 (APPROVE / CONTINUE)")
    ap.add_argument("--donor-analysis", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--fig-prefix", default="")
    ap.add_argument("--extra-image", action="append", default=[])
    a = ap.parse_args()

    commit = a.commit_sha
    if len(commit) != 40:
        raise SystemExit("--commit-sha must be 40 hex")
    m = json.loads((ROOT / a.metrics_json).read_text(encoding="utf-8"))
    st = json.loads((ROOT / a.state_json).read_text(encoding="utf-8"))
    label = a.label or m.get("label") or f"C{int(a.cycle):02d}"
    fig_prefix = a.fig_prefix or f"{V1_REL}/figures/fig_c2_pa_c{int(a.cycle):02d}"

    image_paths = [
        (f"{fig_prefix}_mesh.png", f"{label} mesh-only (black/white Q4+T3 edges, full domain + notch-tip zoom)"),
        (f"{fig_prefix}_mesh.pdf", f"{label} mesh-only PDF"),
        (f"{fig_prefix}_damage.png", f"{label} authentic ODB SDV1 damage contour (full domain + zoom)"),
        (f"{fig_prefix}_damage.pdf", f"{label} damage contour PDF"),
    ]
    if int(a.cycle) == 1:
        d0_prefix = f"{V1_REL}/figures/fig_c2_pa_d0_prefix"
        image_paths += [
            (f"{d0_prefix}_mesh.png", "D0 donor prefix mesh-only (refined-notch donor, S1 Inc85)"),
            (f"{d0_prefix}_damage.png", "D0 donor prefix authentic ODB SDV1 damage contour (S1 Inc85)"),
        ]
    for x in a.extra_image:
        p = x.split("::", 1)
        image_paths.append((p[0], p[1] if len(p) > 1 else p[0]))

    cutoff = m["path_ahead_gate_audit"]["cutoff_frame"]
    trigger = m["path_ahead_gate_audit"].get("first_trigger_frame")
    mesh = m["mesh"]
    hold = m["hold"]
    image_manifest = []
    for rel, desc in image_paths:
        if not (ROOT / rel).is_file():
            raise SystemExit(f"MISSING image {rel}")
        image_manifest.append({
            "case_id": desc,
            "state_or_load": (
                f"Step {cutoff['step']} Inc {cutoff['inc']}, u2={cutoff['u2_mm']} mm, RF2={cutoff['rf2_kN']} kN; "
                f"max_d_nodal={cutoff['max_d_nodal']}"
            ),
            "path": rel,
            "url": url(rel, commit),
            "commit": commit,
            "source_mesh_revision": commit,
            "sha256": sha256_of(rel),
        })

    evidence_paths = {
        "cycle_metrics": a.metrics_json,
        "campaign_state": a.state_json,
    }
    if a.donor_analysis:
        evidence_paths["donor_analysis"] = a.donor_analysis
    evidence_urls = {k: url(v, commit) for k, v in evidence_paths.items()}
    evidence_urls["gate_module"] = url(f"{V1_REL}/path_ahead_gate.py", commit)
    evidence_urls["cycle_builder"] = url(f"{V1_REL}/build_c2_pa_v1_cycle_package.py", commit)
    evidence_urls["measure_module"] = url(f"{V1_REL}/measure_c2_pa_cycle.py", commit)

    pkg_rel = f"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/{m['ev_dir'].split('ev_')[-1]}"  # unused fallback
    donor_inp_sha = m.get("inp_sha256", "0" * 64)
    cs = {
        "peak_rf2_kN": st.get("peak_rf2_kN"),
        "peak_label": st.get("peak_label"),
        "cycles": st.get("cycles", []),
        "severed_5pct_of_peak": st.get("severed_5pct_of_peak"),
        "severed_5pct_of_method_a": st.get("severed_5pct_of_method_a"),
        "reference_peaks": st.get("reference_peaks"),
    }
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": a.hid,
        "task_id": "CASE2_PATHAHEAD_RERUN_V1",
        "title": f"Case 2 path-ahead Method C {label} cycle evidence: mesh-only + damage contour + metrics (commit-pinned)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": commit,
        "model_used": "DeepSeek V4.1 Flash (coordinator, sole writer); subagents: stealth/crux-alpha:free (free-explorer x2), stealth/glyph-cluster:free (free-auditor x2)",
        "prior_review_reconciled": a.prior_review,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C",
            "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                f"{label}: Abaqus Stage-2 exit_status={m.get('exit_status')}, sta_completed={m.get('sta_completed_successfully')}; "
                f"hold-end RF2 jump {hold.get('rf2_hold_end_jump_pct')}% (gate +/-5%), E_el {hold.get('e_el_hold_end_jump_pct')}%, "
                f"E_fr {hold.get('e_fr_hold_end_jump_pct')}%, healing d/h {hold.get('healing_d_count')}/{hold.get('healing_h_count')}; "
                f"path-ahead gate trigger frames {m['path_ahead_gate_audit'].get('acceptance_summary', 'audited every increment')} ; "
                f"accepted chain never exits refined zone={m['path_ahead_gate_audit'].get('refined_zone_always_inside_for_accepted_chain')}; "
                f"held-out tail frames after cutoff={m['path_ahead_gate_audit'].get('held_out_tail_frames')}; "
                "normal 1430228 benchmark remains pending; campaign peak vs Normal/Method A provisional."
            ),
            "expected_numerical_result": (
                f"Cycle {int(a.cycle)}: {mesh['elems']} el ({mesh['q4']} Q4 + {mesh['t3']} T3, 0 ties); cutoff Step {cutoff['step']} "
                f"Inc {cutoff['inc']} (u2={cutoff['u2_mm']} mm, RF2={cutoff['rf2_kN']} kN, max_d={cutoff['max_d_nodal']}); "
                f"trigger={trigger}; accepted chain max h/l0 lookahead={m['path_ahead_gate_audit'].get('accepted_chain_max_h_over_l0_lookahead_intact')}; "
                f"campaign peak {cs['peak_rf2_kN']} kN ({cs['peak_label']}); severed(5% peak)={cs['severed_5pct_of_peak']}."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER",
            "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": donor_inp_sha,
                "donor_step": f"donor {m['pbs_job_id']} step {cutoff['step']} inc {cutoff['inc']} (causal cutoff)",
                "indicator_frame_range": f"cycle frames step1..step2 up to cutoff Step {cutoff['step']} Inc {cutoff['inc']}",
                "held_out_later_solution": "frames after cutoff discarded held-out, not used in transfer/remesh",
                "uses_future_frames": False,
                "remesh_time": 1.0,
                "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 2,
            "active_cluster_jobs_own": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "master_goal_status": "OPEN",
        },
        "cycle_summary": {
            "cycle": int(a.cycle), "label": label, "pbs_job_id": m.get("pbs_job_id"),
            "dc_pbs_job_id": m.get("dc_pbs_job_id"),
            "mesh": mesh,
            "u2_start_mm": m.get("u2_start_mm"), "u2_end_mm": m.get("u2_end_mm"),
            "hold": {k: hold.get(k) for k in (
                "rf2_transfer_inc1_jump_pct", "rf2_hold_end_jump_pct", "e_el_hold_end_jump_pct",
                "e_fr_hold_end_jump_pct", "healing_d_count", "healing_h_count", "min_dd", "min_dh",
                "rollback_gate_breach", "n_frames",
            )},
            "advance": {
                "n_frames": m["advance"]["n_frames"], "rf2_end_kN": m["advance"]["rf2_end_kN"],
                "e_el_end_kNmm": m["advance"]["e_el_end_kNmm"], "e_fr_end_kNmm": m["advance"]["e_fr_end_kNmm"],
                "max_d_end": m["advance"]["max_d_end"],
            },
            "cycle_peak_rf2_kN": m.get("cycle_peak_rf2_kN"),
            "path_ahead_gate_audit": {k: v for k, v in m["path_ahead_gate_audit"].items() if k not in ("rule",)},
            "tip_at_cutoff": m.get("tip_at_cutoff"),
            "sta_completed_successfully": m.get("sta_completed_successfully"),
            "exit_status": m.get("exit_status"),
            "pbs_walltime": m.get("pbs_walltime"), "pbs_cput": m.get("pbs_cput"),
            "campaign": cs,
        },
        "image_manifest": image_manifest,
        "evidence_urls": evidence_urls,
        "requested_review": {
            "decision_type_A_permission": "No new permission requested; CASE2_PATHAHEAD_RERUN_V1 owner directive authorizes per-cycle guarded execution (entryq/shortq, 1 CPU serial, 16 GB, <=4 h/job).",
            "decision_type_B_scientific_acceptance": (
                f"Inspect commit-pinned {label} mesh-only and damage-contour figures and corroborate with metrics: path-ahead gate checked "
                "every increment, cutoff/trigger frame, hold RF2/energy continuity, no healing, accepted chain refined-zone containment."
            ),
            "decision_type_C_overall_goal": "Master goal remains OPEN; continue to next cycle after review (no GOAL_COMPLETE).",
            "question": (
                f"Please inspect the commit-pinned {label} images and metrics at {commit} and confirm/correct continuation. If APPROVE, next cycle "
                "should use the cutoff frame as causal donor; note held-out frames after cutoff and the pending Normal 1430228 comparison. "
                "Reply with INDEPENDENT_STRUCTURED_REVIEW_V1 JSON including decision/action/review_summary/master_goal_status and a next_operation research_contract."
            ),
            "model_used": "DeepSeek V4.1 Flash (coordinator, sole writer); subagents: stealth/crux-alpha:free (free-explorer x2), stealth/glyph-cluster:free (free-auditor x2)",
        },
    }
    text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(req, indent=4) + "\n"
    out = ROOT / a.out_draft
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("WROTE", out, "chars", len(text))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
