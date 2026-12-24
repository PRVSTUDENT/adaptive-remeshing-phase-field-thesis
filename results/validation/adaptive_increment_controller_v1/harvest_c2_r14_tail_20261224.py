import base64
import csv
import io
import json
import os
import pathlib
import tarfile

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "autonomous_driver_v1_evidence" / "case2_real_v21disc4l0_r14_tail"
HARVEST_JSON = HERE / "C2_V21DISC4L0_R14_TAIL_HARVEST_20261224.json"

b64_path = pathlib.Path(os.environ["TEMP"]) / "c2_tail_b64.txt"
raw = b64_path.read_text(encoding="utf-16", errors="ignore")
if "H4sI" not in raw:
    raw = b64_path.read_text(encoding="utf-8", errors="ignore")
idx = raw.find("H4sI")
assert idx >= 0, "No gzip base64 marker found"
b64 = "".join(raw[idx:].split())
data = base64.b64decode(b64)

OUT_DIR.mkdir(parents=True, exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tf:
    members = tf.getnames()
    tf.extractall(OUT_DIR)

summary = json.loads((OUT_DIR / "run_summary.json").read_text(encoding="utf-8"))
checkpoint = json.loads((OUT_DIR / "checkpoint.json").read_text(encoding="utf-8"))
events = [
    json.loads(line)
    for line in (OUT_DIR / "driver.log.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]

# Extract cycle 24 attempts
c24_attempts = []
by_att = {}
for ev in events:
    aid = ev.get("attempt_id", "")
    if aid.startswith("cycle24_"):
        by_att.setdefault(aid, []).append(ev)

for aid in sorted(by_att.keys()):
    evs = by_att[aid]
    rec = {"attempt_id": aid}
    for ev in evs:
        kind = ev.get("event")
        if kind == "cycle_attempt_start":
            rec["halving_level"] = ev.get("halving_level")
            rec["advance_mm"] = ev.get("advance_mm")
            rec["target_u2_mm"] = ev.get("target_u2_mm")
        elif kind == "cycle_attempt_solver_done":
            rec["solver_status"] = ev.get("solver_status")
            rec["exit_status"] = ev.get("exit_status")
            rec["solver_wall_sec"] = round(float(ev.get("solver_wall_sec", 0.0)), 2)
        elif kind == "cycle_attempt_metrics":
            rec["elems"] = ev.get("elems")
            rec["holes_untouched"] = ev.get("holes_untouched")
            rec["d_healing_count"] = ev.get("d_healing_count")
            rec["h_healing_count"] = ev.get("h_healing_count")
            rec["rf2_end_kN"] = ev.get("rf2_end_kN")
            rec["rf2_hold_end_jump_pct"] = ev.get("rf2_hold_end_jump_pct")
            rec["e_el_hold_end_jump_pct"] = ev.get("e_el_hold_end_jump_pct")
            rec["e_fr_hold_end_jump_pct"] = ev.get("e_fr_hold_end_jump_pct")
            rec["max_d_end"] = ev.get("max_d_end")
            rec["nodes_d_ge_0p5"] = ev.get("nodes_d_ge_0p5")
        elif kind == "snap_exception_evaluated":
            rec["snap_eligible"] = ev.get("eligible")
            rec["snap_reasons"] = ev.get("reasons")
            crit = ev.get("criteria", {})
            rec["hold_end_rf2_kN"] = crit.get("hold_end_rf2_kN")
            rec["rf2_hold_end_pct_peak"] = crit.get("rf2_hold_end_pct_peak")
            rec["rf2_end_pct_peak"] = crit.get("rf2_end_pct_peak")
            rec["rf2_falling"] = crit.get("rf2_falling")
        elif kind == "gate_decision":
            rec["accepted"] = ev.get("accepted")
            rec["gate_status"] = ev.get("status")
            rec["gate_reasons"] = ev.get("reasons")
    c24_attempts.append(rec)

# Cost breakdown
cost_rows = list(csv.DictReader((OUT_DIR / "cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sum_col(rows, col):
    total = 0.0
    for r in rows:
        try:
            total += float(r.get(col) or 0.0)
        except ValueError:
            pass
    return round(total, 2)

c24_rows = [r for r in cost_rows if str(r.get("attempt_id", "")).startswith("cycle24_")]
cols = cost_rows[0].keys() if cost_rows else []
total_col = next((c for c in cols if "total" in c and "sec" in c), None)
aba_col = next((c for c in cols if "abaqus" in c and "sec" in c), None)
prep_col = next((c for c in cols if "prep" in c and "sec" in c), None)
post_col = next((c for c in cols if "post" in c and "sec" in c), None)

harvest = {
    "schema": "AUTODRV_C2_R14_TAIL_HARVEST_V1",
    "case_id": "case2",
    "job_id": "1431430.mmaster02",
    "job_name": "PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC4L0_R14_TAIL",
    "queue": "mediumq",
    "exec_host": "mnode012/9",
    "pbs_state": "F",
    "exit_status": 0,
    "walltime": "00:58:04",
    "walltime_sec": 3484,
    "cput": "00:57:02",
    "mem_kb": 9484404,
    "run_summary": summary,
    "preserved_terminal_r14": {
        "attempt_id": summary.get("donor_attempt_id"),
        "accepted_cycles": summary.get("accepted_cycles"),
        "u2_mm": summary.get("donor_u2_mm"),
        "rf2_kN": summary.get("final_rf2_kN"),
        "rf2_pct_of_peak": summary.get("final_rf2_pct_of_peak"),
        "peak_rf2_kN": summary.get("peak_rf2_kN"),
        "canonical_severance_already_reached": summary.get("canonical_severance_already_reached"),
        "note": "R14 severance (0.0843% peak) preserved as accepted Case 2 terminal per Muse HND 011."
    },
    "tail_extension_disclosed": {
        "target_pct_of_peak": summary.get("rf_tail_extension_target_pct_of_peak"),
        "threshold_kN": summary.get("rf_tail_extension_threshold_kN"),
        "accepted_tail_cycles": 0,
        "floor_evidence_status": "SOLVED_BUT_REJECTED_RELOADING_FLOOR_NOT_ACCEPTED_TERMINAL",
        "explanation": (
            "All 4 cycle24 halving attempts (advance_mm 1.5e-4, 7.5e-5, 3.75e-5, 1.875e-5 mm) "
            "solved cleanly with 0 d/h healing, |e_fr_hold_end_jump_pct|=0.4819%, holes_untouched=true, "
            "reaching hold_end_rf2=2.8044422e-5 kN (0.005173% peak). Because the specimen is at the "
            "pure elastic residual stiffness floor (k_res=1e-7), subsequent displacement reloading "
            "increases RF2 linearly (dRF2/du2 ~ 3.566e-3 kN/mm), so rf2_end > hold_end_rf2 and the "
            "snap exception rejects all 4 attempts with RF2_NOT_FALLING after RF2_HOLD_JUMP_-93.8617PCT."
        ),
        "cycle24_rejected_attempts": c24_attempts,
    },
    "cost_breakdown": {
        "csv_columns": list(cols),
        "all_rows_count": len(cost_rows),
        "all_rows_total_sec": sum_col(cost_rows, total_col) if total_col else None,
        "all_rows_abaqus_sec": sum_col(cost_rows, aba_col) if aba_col else None,
        "all_rows_prep_sec": sum_col(cost_rows, prep_col) if prep_col else None,
        "all_rows_post_sec": sum_col(cost_rows, post_col) if post_col else None,
        "tail_c24_rows_count": len(c24_rows),
        "tail_c24_total_sec": sum_col(c24_rows, total_col) if total_col else None,
        "tail_c24_abaqus_sec": sum_col(c24_rows, aba_col) if aba_col else None,
        "tail_c24_prep_sec": sum_col(c24_rows, prep_col) if prep_col else None,
        "tail_c24_post_sec": sum_col(c24_rows, post_col) if post_col else None,
    },
    "muse_disposition": "HND-AUTODRV-C4TAIL-DONE-MUSE-20261224-011 APPROVE: C2 R14 0.0843% sufficient; disclose 0.00527% as reloading floor evidence only; no further C2 job."
}

HARVEST_JSON.write_text(json.dumps(harvest, indent=2) + "\n", encoding="utf-8")
print("Extracted members:", len(members))
print("Wrote:", HARVEST_JSON)
print("Cycle 24 attempts:", len(c24_attempts))
print("Cost summary:", json.dumps(harvest["cost_breakdown"]))
