#!/usr/bin/env python3
"""Build C4 V21DISC4L0 R2 terminal harvest report from downloaded evidence."""
import hashlib, json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
EV = HERE / "autonomous_driver_v1_evidence/case4_real_v21disc4l0_r2"


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


hist = json.loads((EV / "full_history.json").read_text())["rows"]
cp = json.loads((EV / "checkpoint.json").read_text())
cost = json.loads((EV / "cost_accounting.json").read_text())
rows = [r for r in hist if r.get("kind") == "CYCLE_ATTEMPT"]
accepted = [r for r in rows if r.get("accepted") is True]
last = accepted[-1]
snaps = [r for r in rows if r.get("snap_exception_applied")]
rejected = [r for r in rows if r.get("status") == "REJECTED_GATE_BREACH"]
interrupted = [r for r in rows if r.get("status") == "INTERRUPTED"]
healing = [r for r in rows if int(r.get("d_healing_count") or 0) > 0 or int(r.get("h_healing_count") or 0) > 0]
peak = float(last["peak_rf2_kN"]); rf2 = float(last["rf2_end_kN"])
normal = 0.7406; methoda = 0.725083
sev_thresh = peak * 0.05
cost_by_status = defaultdict(float)
for r in cost["rows"]:
    cost_by_status[str(r.get("status"))] += float(r.get("solver_wall_sec") or 0.0)
files = ["full_history.json", "full_history.csv", "checkpoint.json", "cost_accounting.json",
         "cycle_cost_breakdown.json", "cycle_cost_breakdown.csv", "driver.log.jsonl",
         "config_snapshot.json", "run_summary.preexisting_stale_20261223.json",
         "manifest.preexisting_stale_20261223.json"]
out = {
    "schema": "C4_V21DISC4L0_R2_TERMINAL_HARVEST_20261223_V1",
    "job_id": "1431218.mmaster02",
    "job_name": "PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R2",
    "queue": "mediumq", "submitted_queue": "entryq", "memory_gb": 64, "walltime_hours": 36,
    "pbs_state": "F", "exit_status": -20, "substate": 93,
    "pbs_comment": "Job run at Wed Dec 23 at 08:29 on (mnode002[1]:ncpus=1:mem=67108864kb)",
    "terminal_assessment": "TERMINATED_EXIT_MINUS20_DURING_CYCLE31_NO_DRIVER_TERMINAL_EVENT; LAST COMPLETE ACCEPTED CYCLE 30; NOT SEVERED",
    "checkpoint": {
        "status": cp.get("status"), "phase": cp.get("phase"),
        "accepted_cycles": cp.get("accepted_cycles"), "current_cycle": cp.get("current_cycle"),
        "attempt_index": cp.get("attempt_index"), "termination_reason": cp.get("termination_reason"),
        "in_progress": cp.get("in_progress"), "peak_rf2_kN": cp.get("peak_rf2_kN"),
        "cumulative_solver_wall_sec": cp.get("cumulative_solver_wall_sec"),
        "config_sha256": cp.get("config_sha256"),
    },
    "run_summary_note": "remote run_summary.json pre-existed R2 (timestamp 00:54, accepted_cycles=5) and was preserved as stale; not used for R2 terminal facts",
    "last_accepted": {
        "cycle": last["cycle"], "attempt_id": last["attempt_id"],
        "rf2_end_kN": rf2, "rf2_pct_of_peak": last["rf2_pct_of_peak"],
        "peak_rf2_kN": peak, "rf2_hold_end_jump_pct": last["rf2_hold_end_jump_pct"],
        "e_el_hold_end_jump_pct": last["e_el_hold_end_jump_pct"],
        "e_fr_hold_end_jump_pct": last["e_fr_hold_end_jump_pct"],
        "d_healing_count": last["d_healing_count"], "h_healing_count": last["h_healing_count"],
        "snap_exception_applied": last["snap_exception_applied"],
        "u2_end_mm": last["u2_end_mm"], "advance_mm": last["advance_mm"],
        "elems": last["elems"], "q4": last["q4"], "t3": last["t3"], "n_nodes": last["n_nodes"],
        "total_increments": last["total_increments"], "total_iterations": last["total_iterations"],
        "total_cutbacks": last["total_cutbacks"],
    },
    "severance": {
        "achieved": False,
        "threshold_kN": round(sev_thresh, 9),
        "threshold_pct_of_peak": 5.0,
        "terminal_pct_of_peak": last["rf2_pct_of_peak"],
        "margin_above_threshold_kN": round(rf2 - sev_thresh, 9),
        "margin_above_threshold_pct_peak": round(last["rf2_pct_of_peak"] - 5.0, 4),
    },
    "peak_check": {
        "peak_rf2_kN": peak,
        "Normal_kN": normal, "MethodA_kN": methoda,
        "peak_vs_normal_pct": round((peak - normal) / normal * 100.0, 3),
        "peak_vs_methodA_pct": round((peak - methoda) / methoda * 100.0, 3),
        "peak_5pct_normal_pass": abs((peak - normal) / normal * 100.0) <= 5.0,
        "peak_5pct_methodA_pass": abs((peak - methoda) / methoda * 100.0) <= 5.0,
    },
    "history": {
        "total_rows": len(hist),
        "cycle_attempt_rows": len(rows),
        "status_counts": dict(Counter(r.get("status") for r in rows)),
        "accepted_cycle_numbers": [r.get("cycle") for r in accepted],
        "accepted_cycles_count": len(accepted),
        "rejected_attempts": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                               "status": r.get("status"), "reasons": r.get("rejection_reasons"),
                               "solver_wall_sec": r.get("solver_wall_sec")} for r in rejected],
        "interrupted_attempts": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                  "status": r.get("status"), "reasons": r.get("rejection_reasons")} for r in interrupted],
        "snap_exception_events": [{"cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
                                   "status": r.get("status"), "reasons": r.get("snap_exception_reasons"),
                                   "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
                                   "rf2_pct_of_peak": r.get("rf2_pct_of_peak"),
                                   "snap_exception_applied": r.get("snap_exception_applied"),
                                   "d_healing_count": r.get("d_healing_count"),
                                   "h_healing_count": r.get("h_healing_count")} for r in snaps],
        "healing_rows_any_d_or_h": len(healing),
        "elements_start": min(r["elems"] for r in rows if r.get("elems")),
        "elements_max": max(r["elems"] for r in rows if r.get("elems")),
        "elements_final": last["elems"],
    },
    "cost": {
        "totals": cost["totals"],
        "solver_wall_sec_by_status_bucket": {k: round(v, 6) for k, v in sorted(cost_by_status.items())},
    },
    "images": {
        "mesh_only": "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_cycle30_mesh_only.png",
        "damage_only": "results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_cycle30_damage_only.png",
        "separate_images_commit": "ed3ee37dc9658f99d6768637cc6a97cf630d9f5a",
        "per_cycle_mesh_damage": "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v21disc4l0_r2/figures/cycle_mesh_damage/cycle_30_cycle30_att01_h0_r1_mesh_damage.png",
    },
    "evidence_sha256": {f: sha(EV / f) for f in files if (EV / f).is_file()},
}
outp = HERE / "C4_V21DISC4L0_R2_HARVEST_20261223.json"
outp.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(json.dumps(out, indent=2, sort_keys=True))
