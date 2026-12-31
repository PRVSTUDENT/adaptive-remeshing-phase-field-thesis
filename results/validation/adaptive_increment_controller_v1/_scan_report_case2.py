import json
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
print("CFG_CASE2")
for p in sorted((B/"autonomous_driver_configs").glob("*case2*")): print(p.name)
print("SCAN")
hits=[]
for p in B.rglob("*.json"):
 try: txt=p.read_text(encoding="utf-8",errors="ignore")
 except: continue
 if not any(s in txt.lower() for s in ["total_driver_wall_sec","total_cycle_sec","walltime_sec","peak_error"]): continue
 if any(s in txt for s in ["9071","9072","9073","9068","9069","9070","2.52"]):
  hits.append(str(p.relative_to(B)))
print("HITS",hits[:60])
for p in sorted(B.glob("autonomous_driver_configs/*case2*.json")):
 c=json.loads(p.read_text()); print(p.name,"adv",c.get("cycle",{}).get("u2_advance_mm"),"inc",c.get("cycle",{}).get("step2_num_increments"),"pred",(c.get("cycle",{}).get("predictive_refinement") or {}).get("enabled"),"adaptive",(c.get("cycle",{}).get("adaptive_advance") or {}).get("enabled"),"reduced",((c.get("cycle",{}).get("refinement") or {}).get("reduced_refinement") or {}).get("enabled"),"variant",c.get("variant"))
