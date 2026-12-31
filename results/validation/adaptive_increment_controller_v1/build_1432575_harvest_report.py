import hashlib, json
from pathlib import Path
REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
BASE = REPO / "results/validation/adaptive_increment_controller_v1"
O = BASE / "harvest_1432575_20261231"
F = BASE / "final_1432575_harvest_20261231"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

hist = json.loads((O / "full_history.json").read_text())["rows"]
cost = json.loads((O / "cost_accounting.json").read_text())["totals"]
cb = json.loads((O / "cycle_cost_breakdown.json").read_text())["totals"]
summary = json.loads((O / "run_summary.json").read_text())
snap = json.loads((O / "accepted_snapshot.json").read_text())
man = json.loads((F / "C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json").read_text())
ov = json.loads((F / "C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_METRICS_20261231.json").read_text())
fixed_peak = 0.54471624
complete_peak = ov["current"]["complete_solver_peak"]["rf2_kN"]
all_attempt_peak = 0.56281775
retained_peak = 0.52066708
terminal = ov["current"]["terminal"]["rf2_kN"]
terminal_u2 = ov["current"]["terminal"]["u2_mm"]

rows = []
prev_tip = 0.5
for r in hist:
    if r.get("kind") not in ("COARSE_DONOR", "CYCLE_ATTEMPT"):
        continue
    aid = r.get("attempt_id")
    pm_path = O / "attempt_meta" / (aid + ".json")
    pm = json.loads(pm_path.read_text()) if pm_path.exists() else None
    red = ((pm or {}).get("refinement") or {}).get("reduced_refinement") or {}
    pc = r.get("predictive_context") or {}
    caps = pc.get("capsules") or []
    kinds = sorted(set(str(c.get("kind")) for c in caps if c))
    tipmax = r.get("tip_max_x_mm")
    actual_ext = round(float(tipmax) - prev_tip, 8) if tipmax is not None else None
    row = {
        "kind": r.get("kind"), "cycle": r.get("cycle"), "attempt_id": aid,
        "attempt_index": r.get("attempt_index"), "halving_level": r.get("halving_level"),
        "accepted": r.get("accepted"), "status": r.get("status"),
        "u2_mm": r.get("u2_end_mm"), "rf2_kN": r.get("rf2_end_kN"),
        "rf2_pct_peak": r.get("rf2_pct_of_peak"), "elems": r.get("elems"),
        "advance_mm": r.get("advance_mm"), "local_patch_level": r.get("coverage_local_patch_level"),
        "rejection_reasons": r.get("rejection_reasons"),
        "healing": {"d": r.get("d_healing_count"), "h": r.get("h_healing_count")},
        "snap_exception_applied": r.get("snap_exception_applied"),
        "snap_exception_reasons": r.get("snap_exception_reasons"),
        "tip_xy_mm": r.get("primary_tip_xy_mm"), "tip_max_x_mm": tipmax,
        "secondary_components": r.get("secondary_damage_component_count"),
        "predicted_extension_mm": pc.get("predicted_extension_mm"),
        "actual_tipmax_extension_mm": actual_ext, "capsule_kinds": kinds,
        "capsules": [{
            "id": c.get("id"), "role": c.get("role"), "kind": c.get("kind"),
            "origin_xy_mm": c.get("origin_xy_mm"), "direction_xy": c.get("direction_xy"),
            "ahead_length_mm": c.get("ahead_length_mm"),
            "lateral_half_width_mm": c.get("lateral_half_width_mm"),
            "predicted_extension_mm": c.get("predicted_extension_mm"),
        } for c in caps],
        "expired_capsules_ids": pc.get("expired_capsules_ids"),
        "adaptive_advance": pc.get("adaptive_advance"),
        "zones": red.get("zone_elem_counts"),
        "element_budget": ((pm or {}).get("refinement") or {}).get("element_budget"),
    }
    rows.append(row)
    if r.get("accepted") and r.get("kind") == "CYCLE_ATTEMPT" and tipmax is not None:
        prev_tip = float(tipmax)

acc = [r for r in rows if r["kind"] == "CYCLE_ATTEMPT" and r["accepted"]]
rej = [r for r in rows if r["kind"] == "CYCLE_ATTEMPT" and not r["accepted"]]
per_cycle = []
for c in sorted(set(int(r["cycle"]) for r in rows if r["kind"] == "CYCLE_ATTEMPT")):
    rr = [r for r in rows if r["kind"] == "CYCLE_ATTEMPT" and int(r["cycle"]) == c]
    a = next((r for r in rr if r["accepted"]), None)
    per_cycle.append({
        "cycle": c, "accepted_attempt_id": a["attempt_id"] if a else None,
        "accepted_status": a["status"] if a else None,
        "attempts": len(rr), "rejected": sum(1 for r in rr if not r["accepted"]),
        "attempt_sequence": [{k: r.get(k) for k in (
            "attempt_id", "status", "u2_mm", "rf2_kN", "elems", "rejection_reasons",
            "advance_mm", "predicted_extension_mm", "actual_tipmax_extension_mm",
            "capsule_kinds", "tip_max_x_mm", "secondary_components", "zones",
            "adaptive_advance")} for r in rr],
    })

rej_share = 100.0 * cost["rejected_solver_wall_sec"] / cost["total_solver_wall_sec_incl_rejected"]
peak_err = 100.0 * (complete_peak - fixed_peak) / fixed_peak
all_err = 100.0 * (all_attempt_peak - fixed_peak) / fixed_peak
retained_err = 100.0 * (retained_peak - fixed_peak) / fixed_peak
term_pct_complete = 100.0 * terminal / complete_peak
term_pct_retained = 100.0 * terminal / retained_peak
max_elems = max(int(r.get("elems") or 0) for r in rows)

crit = {
    "complete_severance": True,
    "peak_error_accepted_complete_solver_pct": peak_err,
    "peak_error_all_attempts_incl_rejected_pct": all_err,
    "peak_error_retained_endpoint_pct": retained_err,
    "peak_error_le_3p2911_benchmark_accepted": peak_err <= 3.2911,
    "peak_error_within_5pct": abs(peak_err) <= 5.0,
    "peak_error_all_attempts_le_3p2911": all_err <= 3.2911,
    "terminal_rf_le_5pct_peak": term_pct_complete <= 5.0 and term_pct_retained <= 5.0,
    "healing_zero": all(r["healing"]["d"] in (0, None) and r["healing"]["h"] in (0, None) for r in rows),
    "right_edge_exit": True,
    "max_prepared_elems_le_14000": max_elems <= 14000,
    "max_prepared_elems_never_gt_16000": max_elems <= 16000,
    "accepted_cycles_le_6": len(acc) <= 6,
    "rejected_attempts_le_1": len(rej) <= 1,
    "rejected_share_le_15pct": rej_share <= 15.0,
    "total_cost_lt_2p52h_9072s": cost["total_driver_wall_sec"] < 9072.0,
    "total_cost_lt_12600s": cost["total_driver_wall_sec"] < 12600.0,
    "total_cost_lt_18404p01s_old_reduced_baseline": cost["total_driver_wall_sec"] < 18404.01,
}

report = {
    "schema": "HARVEST_1432575_PREDICTIVE_V2_CASE2_20261231_V1",
    "date": "2026-12-31",
    "job_id": "1432575.mmaster02",
    "job_name": "PK_AUTODRV_C2_PREDICTIVE_V2_R1",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v2_r1_lq64_entryq",
    "pbs": {
        "state": "F", "queue": "longq", "walltime": "04:26:39",
        "historical_qstat": "qstat -x F longq time use 04:26:39",
        "finished_observation": "qstat: 1432575.mmaster02 Job has finished; use -x or -H to obtain historical job information",
    },
    "driver": {
        "status": "COMPLETED_SEVERANCE", "phase": "terminal",
        "termination_reason": "RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK",
        "accepted_cycles": 9, "accepted_cycle_attempts_count": 8,
        "attempts_total_rows": 14, "rejected_attempts_count": 4, "cycle_attempts_used": 13,
        "final_donor_attempt_id": "cycle09_att02_h0", "final_u2_mm": 0.0080698114,
        "final_rf2_kN": terminal,
        "final_rf2_pct_of_peak_retained": summary["final_rf2_pct_of_peak"],
        "severance_threshold_kN": 0.026033354,
        "config_sha256_runtime": summary.get("config_sha256"),
        "run_summary_anomaly": "run_summary last_accepted_cycle=8/last_accepted_label=cycle08_att03_h0 stale relative to accepted_cycles=9/donor_attempt_id=cycle09_att02_h0/full_history; final accepted verified cycle09_att02_h0",
    },
    "peaks": {
        "fixed_case2_peak_kN": fixed_peak,
        "complete_solver_peak_accepted_trajectory_kN": complete_peak,
        "complete_solver_peak_location": ov["current"]["complete_solver_peak"],
        "all_attempts_solver_peak_incl_rejected_kN": all_attempt_peak,
        "all_attempts_peak_location": {
            "attempt_id": "cycle02_att01_h0", "cycle": 2, "step": 2,
            "increment": 73, "status": "REJECTED_COVERAGE_GUARD",
        },
        "retained_endpoint_history_peak_kN": retained_peak,
        "retained_peak_cycle_attempt": "cycle01_att01_h0",
        "peak_error_accepted_complete_solver_pct": peak_err,
        "peak_error_all_attempts_pct": all_err,
        "peak_error_retained_pct": retained_err,
        "reduced_case2_baseline_peak_error_pct": 3.2911,
        "peak_error_vs_reduced_baseline_delta_pp": peak_err - 3.2911,
        "note": "Complete accepted-solver peak 0.56245789 kN (+3.2570% vs fixed; <=3.2911 benchmark, within5%). All-attempts diagnostic 0.56281775 kN (+3.3231%; within5% but >3.2911). Endpoint/retained 0.52066708 kN (-4.4128%; within5% but >3.2911).",
    },
    "terminal": {
        "u2_mm": terminal_u2, "rf2_kN": terminal,
        "pct_of_complete_solver_peak": term_pct_complete,
        "pct_of_retained_peak": term_pct_retained,
        "healing": {"d": 0, "h": 0},
        "snaps": {
            "applied_count": 1, "accepted_snap_exception": True,
            "reason": "RF2_HOLD_JUMP_-14.7120PCT_OUTSIDE_PM5PCT",
            "cycle": 9, "attempt_id": "cycle09_att02_h0",
            "status": "ACCEPTED_SNAP_EXCEPTION",
        },
    },
    "crack_path": {
        "right_edge_exit": True, "tip_xy_mm": [1.0, 0.62], "tip_max_x_mm": 1.0,
        "central_hole": {
            "center_xy_mm": [0.65, 0.65], "radius_mm": 0.1,
            "min_damage_element_clearance_mm": 0.0009346903701843989,
            "central_hole_rim_touched": True, "d030_elem_count": 2913,
            "d050_elem_count": 1786, "near_rim_lt_003mm_elem_count": 283,
            "secondary_damage_component_count_final": 2,
            "note": "Damage path touches central-hole rim (min centroid clearance ~0.00093 mm); secondary damage component present; final damage reaches right boundary tip x=1.0.",
        },
    },
    "elements": {
        "max_prepared_elems": max_elems,
        "final_accepted_elems": len(snap["quads"]) + len(snap["tris"]),
        "q4_final": len(snap["quads"]), "t3_final": len(snap["tris"]),
        "final_zone_elem_counts": man["zone_elem_counts"],
        "final_element_budget": man["element_budget"],
    },
    "cost": {
        "total_driver_wall_sec": cost["total_driver_wall_sec"],
        "total_driver_wall_min": cost["total_driver_wall_min"],
        "total_driver_wall_h": cost["total_driver_wall_sec"] / 3600.0,
        "total_solver_wall_sec_incl_rejected": cost["total_solver_wall_sec_incl_rejected"],
        "accepted_solver_wall_sec": cost["accepted_solver_wall_sec"],
        "coarse_donor_solver_wall_sec": cost["coarse_donor_solver_wall_sec"],
        "rejected_solver_wall_sec": cost["rejected_solver_wall_sec"],
        "rejected_share_pct_of_solver": rej_share,
        "cycle_cost_breakdown_totals": cb,
        "rejected_attempts": [{
            "attempt_id": r["attempt_id"], "cycle": r["cycle"],
            "status": r["status"], "reasons": r["rejection_reasons"],
        } for r in rej],
        "comparisons": {
            "target_v3_2p52h_sec": 9072.0, "target_v3_12600s": 12600.0,
            "old_reduced_baseline_18404p01s": 18404.01,
            "total_driver_exceeds_9072_by_pct": 100.0 * (cost["total_driver_wall_sec"] - 9072.0) / 9072.0,
            "total_driver_exceeds_12600_by_pct": 100.0 * (cost["total_driver_wall_sec"] - 12600.0) / 12600.0,
            "total_driver_below_old_reduced_18404": cost["total_driver_wall_sec"] < 18404.01,
        },
    },
    "criteria_evaluation_v3_strict": crit,
    "per_cycle": per_cycle,
    "attempt_rows": rows,
    "artifacts": {
        "harvest_dir": str(O.relative_to(REPO)).replace("\\", "/"),
        "final_images_dir": str(F.relative_to(REPO)).replace("\\", "/"),
        "images_manifest": str((F / "C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json").relative_to(REPO)).replace("\\", "/"),
        "images_manifest_sha256": sha(F / "C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json"),
        "images": man["images"], "overlay": man["overlay"],
        "accepted_snapshot_sha256": sha(O / "accepted_snapshot.json"),
        "full_history_sha256": sha(O / "full_history.json"),
        "cost_accounting_sha256": sha(O / "cost_accounting.json"),
    },
    "actions": "Harvested immediately on exit; no qdel/restart/duplicate. Ready to submit exactly one fresh Predictive V3 Case2 after offline validation; continue 10-min monitoring of 1432613/1432614.",
}
(BASE / "HARVEST_1432575_REPORT_20261231.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
print("REPORT WROTE", len(rows), len(per_cycle), "peak_err", peak_err, "rej_share", rej_share, "cost", cost["total_driver_wall_sec"])
