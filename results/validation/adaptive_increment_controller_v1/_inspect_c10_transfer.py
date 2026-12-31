import json
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
for j in ["1432524","1432180"]:
 rows=json.loads((B/f"harvest_{j}_20261231/full_history.json").read_text())["rows"]; c10=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)==10]
 print("===",j)
 for r in c10:
  print(r.get("attempt_id"),{k:r.get(k) for k in ["rf2_transfer_inc1_jump_pct","rf2_hold_end_jump_pct","e_el_hold_end_jump_pct","e_fr_hold_end_jump_pct","rf2_end_kN","d_healing_count","h_healing_count","coverage_guard_passed","snap_exception_applied"]})
 print("LOG_C10_LINES")
 for line in (B/f"harvest_{j}_20261231/driver.log.jsonl").read_text().splitlines():
  if "cycle10" in line: print(line[:500])
