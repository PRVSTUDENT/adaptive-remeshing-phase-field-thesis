import json
from pathlib import Path
H=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\harvest_1432575_20261231")
hist=json.loads((H/"full_history.json").read_text()); rows=hist.get("rows",hist)
print("TOP",type(hist),list(hist.keys()) if isinstance(hist,dict) else len(hist),"NROWS",len(rows))
for r in rows:
 if r.get("kind") not in ("CYCLE_ATTEMPT","COARSE_DONOR"): continue
 keys=[k for k in r if any(s in k.lower() for s in ["predict","advance","adaptive","capsule","disc","zone","predicted","snap","reject","reason","heal","tip","sever","status","u2","rf2","elems","cycle","attempt","accepted","peak"])]
 print("===",r.get("kind"),r.get("cycle"),r.get("attempt_id"),"accepted",r.get("accepted"),"status",r.get("status"))
 print({k:r.get(k) for k in ["u2_end_mm","u2_target_mm","rf2_end_kN","rf2_pct_of_peak","elems","peak_rf2_kN","severance_reached","d_healing_count","h_healing_count","snap_exception_applied","snap_exception_reasons","rejection_reasons","coverage_guard_passed","coverage_enlarge_level","coverage_local_patch_level"] if k in r})
 for k in sorted(r):
  if any(s in k.lower() for s in ["predict","adaptive","capsule","zone","predicted","disc","advance"]):
   v=r[k]
   if isinstance(v,(dict,list)): v=str(v)[:400]
   print(" ",k,"=",v)
 print("PRIMARY", {k:r.get(k) for k in ["primary_tip_xy_mm","primary_tip_x_mm","tip_max_x_mm","secondary_damage_component_count","path_ahead_mm"] if k in r})
