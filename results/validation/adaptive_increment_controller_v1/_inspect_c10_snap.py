import json
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
for j in ["1432524","1432180"]:
 h=json.loads((B/f"harvest_{j}_20261231/full_history.json").read_text())["rows"]
 c10=[r for r in h if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)==10]
 print("====",j)
 for r in c10:
  print("ATT",r.get("attempt_id"),"keys",[k for k in r.keys() if any(s in k for s in ["rf2","snap","documented","healing","coverage"])])
  print({k:r.get(k) for k in ["u2_end_mm","harving_level","halving_level","rf2_kN","rf2_end_kN","rf2_hold_end_kN","rf2_hold_end_jump_pct","rf2_end_jump_pct","snap_exception_applied","snap_exception_reasons","snap_exception_criteria","snap_exception_evaluated","documented_snap_accept_applied","documented_snap_accept_evaluated","documented_snap_accept_reasons","documented_snap_accept_criteria","d_healing_count","h_healing_count","coverage_guard_passed","rejection_reasons"] if k in r})
  print("snap keys",{k:v for k,v in r.items() if "snap" in k.lower()})
