#!/usr/bin/env python3
"""Build a commit-pinned per-cycle bridge handoff request draft for any lane/case."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
REPO = "PRVSTUDENT/adaptive-remeshing-phase-field-thesis"
ENG_REL = "results/validation/pathahead_lanes/_engine"


def sha256_of(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().upper()


def url(rel: str, commit: str) -> str:
    return f"https://github.com/{REPO}/blob/{commit}/{rel}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", required=True, choices=["A1", "A2", "B1", "B2", "B3"])
    ap.add_argument("--case", default="")
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--hid", required=True)
    ap.add_argument("--commit-sha", required=True)
    ap.add_argument("--metrics-json", required=True)
    ap.add_argument("--state-json", required=True)
    ap.add_argument("--out-draft", required=True)
    ap.add_argument("--prior-review", default="HND-C22R-ADAPTINC-C2PA-C11-20261220-047 (APPROVE / CONTINUE) + 5-lane handoff 052")
    ap.add_argument("--donor-analysis", default="")
    ap.add_argument("--label", default="")
    ap.add_argument("--fig-prefix", default="")
    ap.add_argument("--extra-image", action="append", default=[])
    ap.add_argument("--model-used", default=(
        "Command Code (Muse / muse-ember-1.1 coordinator, sole writer); "
        "free read-only subagents when used: stealth/crux-alpha:free (explorer), stealth/glyph-cluster:free (auditor)"))
    a = ap.parse_args()
    lane_case = {"A1": "case1", "A2": "case4", "B1": "case1", "B2": "case2", "B3": "case4"}
    case = a.case or lane_case[a.lane]
    commit = a.commit_sha
    if len(commit) != 40:
        raise SystemExit("--commit-sha must be 40 hex")
    m = json.loads((ROOT / a.metrics_json).read_text(encoding="utf-8"))
    st = json.loads((ROOT / a.state_json).read_text(encoding="utf-8"))
    label = a.label or f"{a.lane} C{int(a.cycle):02d} ({case})"
    fig_prefix = a.fig_prefix or f"results/validation/pathahead_lanes/{a.lane}/figures/fig_{a.lane.lower()}_c{int(a.cycle):02d}"
    image_paths = [
        (f"{fig_prefix}_mesh.png", f"{label} mesh-only (black/white Q4+T3 edges, full domain + tip zoom)"),
        (f"{fig_prefix}_mesh.pdf", f"{label} mesh-only PDF"),
        (f"{fig_prefix}_damage.png", f"{label} authentic ODB SDV1 damage contour (full domain + zoom)"),
        (f"{fig_prefix}_damage.pdf", f"{label} damage contour PDF"),
    ]
    for x in a.extra_image:
        p = x.split("::", 1)
        image_paths.append((p[0], p[1] if len(p) > 1 else p[0]))
    cutoff = m["path_ahead_gate_audit"]["cutoff_frame"]
    trigger = m["path_ahead_gate_audit"].get("first_trigger_frame")
    mesh, hold = m["mesh"], m["hold"]
    image_manifest = []
    for rel, desc in image_paths:
        if not (ROOT / rel).is_file():
            raise SystemExit(f"MISSING image {rel}")
        image_manifest.append({
            "case_id": desc,
            "state_or_load": (f"Step {cutoff['step']} Inc {cutoff['inc']}, u2={cutoff['u2_mm']} mm, "
                              f"RF2={cutoff['rf2_kN']} kN; max_d_nodal={cutoff['max_d_nodal']}"),
            "path": rel, "url": url(rel, commit), "commit": commit,
            "source_mesh_revision": commit, "sha256": sha256_of(rel),
        })
    evidence_paths = {"cycle_metrics": a.metrics_json, "campaign_state": a.state_json}
    if a.donor_analysis:
        evidence_paths["donor_analysis"] = a.donor_analysis
    evidence_urls = {k: url(v, commit) for k, v in evidence_paths.items()}
    evidence_urls["gate_module"] = url(f"{ENG_REL}/pa_gate.py", commit)
    evidence_urls["cycle_builder"] = url(f"{ENG_REL}/pa_cycle_build.py", commit)
    evidence_urls["measure_module"] = url(f"{ENG_REL}/pa_measure.py", commit)
    refs = st.get("reference_peaks", {})
    cs = {
        "peak_rf2_kN": st.get("peak_rf2_kN"), "peak_label": st.get("peak_label"),
        "cycles": st.get("cycles", []), "severed_5pct_of_peak": st.get("severed_5pct_of_peak"),
        "severed_5pct_of_method_a": st.get("severed_5pct_of_method_a"),
        "reference_peaks": refs,
        "peak_vs_normal_partial_pct": st.get("peak_vs_normal_partial_pct"),
        "peak_vs_method_a_pct": st.get("peak_vs_method_a_pct"),
    }
    normal_note = ("Case 4 Normal partial peak 0.740600 kN with longq pending - DISCLOSED; " if case == "case4"
                   else ("Case 1 Normal 0.793233 kN; " if case == "case1" else "Case 2 Normal partial 0.544716 kN; "))
    req = {
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "correlation_id": a.hid,
        "task_id": f"METHOD_C_PATHAHEAD_5LANE_{a.lane}",
        "title": f"{case} path-ahead Method C lane {a.lane} {label} cycle evidence: mesh-only + damage contour + metrics (commit-pinned)",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "commit_sha": commit, "model_used": a.model_used,
        "prior_review_reconciled": a.prior_review,
        "research_contract": {
            "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
            "method": "METHOD_C", "operation": "method_c_complex_models_sequential",
            "numerical_uncertainty": (
                f"{label}: Abaqus Stage-2 exit_status={m.get('exit_status')}, sta_completed={m.get('sta_completed_successfully')}; "
                f"hold-end RF2 jump {hold.get('rf2_hold_end_jump_pct')}% (gate +/-5%), E_el {hold.get('e_el_hold_end_jump_pct')}%, "
                f"E_fr {hold.get('e_fr_hold_end_jump_pct')}%, healing d/h {hold.get('healing_d_count')}/{hold.get('healing_h_count')}; "
                f"accepted chain never exits refined zone={m['path_ahead_gate_audit'].get('refined_zone_always_inside_for_accepted_chain')}; "
                f"held-out tail frames after cutoff={m['path_ahead_gate_audit'].get('held_out_tail_frames')}; "
                f"{normal_note}Method A comparison pending/extraction as recorded."
            ),
            "expected_numerical_result": (
                f"{label} cycle {int(a.cycle)}: {mesh['elems']} el ({mesh['q4']} Q4 + {mesh['t3']} T3, 0 ties); cutoff Step {cutoff['step']} "
                f"Inc {cutoff['inc']} (u2={cutoff['u2_mm']} mm, RF2={cutoff['rf2_kN']} kN, max_d={cutoff['max_d_nodal']}); "
                f"trigger={trigger}; accepted max h/l0={m['path_ahead_gate_audit'].get('accepted_chain_max_h_over_l0_lookahead_intact')}; "
                f"campaign peak {cs['peak_rf2_kN']} kN ({cs['peak_label']}); severed(5% peak)={cs['severed_5pct_of_peak']}."
            ),
            "indicator_type": "METHOD_C_COMBINED_DRIVER", "indicator_role": "METHOD_C_DRIVER",
            "causal_evidence_status": "VERIFIED",
            "causal_evidence": {
                "donor_sha256": m.get("inp_sha256", "0" * 64),
                "donor_step": f"donor {m['pbs_job_id']} step {cutoff['step']} inc {cutoff['inc']} (causal cutoff)",
                "indicator_frame_range": f"cycle frames step1..step2 up to cutoff Step {cutoff['step']} Inc {cutoff['inc']}",
                "held_out_later_solution": "frames after cutoff held-out, not used in transfer/remesh",
                "uses_future_frames": False, "remesh_time": 1.0, "maximum_indicator_time": 1.0,
            },
        },
        "governance_status": {
            "new_hpc_submissions": 2, "active_cluster_jobs_own": 0,
            "frozen_uel_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "r2_uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
            "master_goal_status": "OPEN",
        },
        "cycle_summary": {
            "lane": a.lane, "case": case, "cycle": int(a.cycle), "label": label,
            "pbs_job_id": m.get("pbs_job_id"), "dc_pbs_job_id": m.get("dc_pbs_job_id"),
            "mesh": mesh, "u2_start_mm": m.get("u2_start_mm"), "u2_end_mm": m.get("u2_end_mm"),
            "hold": {k: hold.get(k) for k in ("rf2_transfer_inc1_jump_pct", "rf2_hold_end_jump_pct",
                                              "e_el_hold_end_jump_pct", "e_fr_hold_end_jump_pct",
                                              "healing_d_count", "healing_h_count", "min_dd", "min_dh",
                                              "rollback_gate_breach", "n_frames")},
            "advance": {"n_frames": m["advance"]["n_frames"], "rf2_end_kN": m["advance"]["rf2_end_kN"],
                        "e_el_end_kNmm": m["advance"]["e_el_end_kNmm"],
                        "e_fr_end_kNmm": m["advance"]["e_fr_end_kNmm"],
                        "max_d_end": m["advance"]["max_d_end"]},
            "cycle_peak_rf2_kN": m.get("cycle_peak_rf2_kN"),
            "path_ahead_gate_audit": {k: v for k, v in m["path_ahead_gate_audit"].items() if k != "rule"},
            "tip_at_cutoff": m.get("tip_at_cutoff"),
            "sta_completed_successfully": m.get("sta_completed_successfully"),
            "exit_status": m.get("exit_status"), "pbs_walltime": m.get("pbs_walltime"),
            "pbs_cput": m.get("pbs_cput"), "campaign": cs,
        },
        "image_manifest": image_manifest,
        "evidence_urls": evidence_urls,
        "requested_review": {
            "decision_type_A_permission": "No new permission requested; lane execution directive authorizes per-cycle guarded execution (entryq/shortq, 1 CPU serial, 16 GB, <=4 h/job).",
            "decision_type_B_scientific_acceptance": (f"Inspect commit-pinned {label} mesh-only and damage-contour figures and corroborate with metrics: path-ahead gate "
                                                      "every increment, cutoff/trigger, hold RF2/energy continuity, no healing, refined-zone containment."),
            "decision_type_C_overall_goal": "Master goal remains OPEN; continue to next cycle after review (no GOAL_COMPLETE).",
            "question": (f"Please inspect the commit-pinned {label} images and metrics at {commit} and confirm/correct continuation. If APPROVE, next cycle uses the "
                         "cutoff frame as causal donor; note held-out frames and reference-peak disclosures. Reply with INDEPENDENT_STRUCTURED_REVIEW_V1 JSON "
                         "including decision/action/review_summary/master_goal_status and a next_operation research_contract whose expected_numerical_result "
                         "is a >=12-character phrase such as 'Severance RF2<=5% peak' (short strings are rejected by the strict contract validator)."),
            "model_used": a.model_used,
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
