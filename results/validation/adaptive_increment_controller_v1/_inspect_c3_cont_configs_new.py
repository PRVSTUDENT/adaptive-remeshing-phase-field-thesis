import json,hashlib
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
for name in ["case3_consolidated_v2_d030_reduced_fresh_r1.json","case3_consolidated_v2_d030_lpc_c4.json"]:
 p=B/"autonomous_driver_configs"/name; c=json.loads(p.read_text()); print("==",name,sha(p)); print("rollback",c["cycle"].get("rollback")); print("max_cycles",c["cycle"].get("max_cycles"),"advance",c["cycle"].get("u2_advance_mm"),"variant",c.get("variant")); print("doc_snap",c["cycle"].get("documented_snap_accept")); print("snap",c["cycle"].get("snap_exception")); print("refinement keys",list(c["cycle"]["refinement"].keys()),"reduced enabled",(c["cycle"]["refinement"].get("reduced_refinement") or {}).get("enabled"))
for j in ["1432524","1432180"]:
 O=B/f"harvest_{j}_20261231"; c=json.loads((O/"config_snapshot.json").read_text()); cfg=c.get("config",c); print(j,"snap keys",list(c.keys()),"config_sha",c.get("config_sha256"),"doc_snap",(cfg.get("cycle") or {}).get("documented_snap_accept"),"rollback",(cfg.get("cycle") or {}).get("rollback")); print("last accepted",[ (r.get("cycle"),r.get("attempt_id"),r.get("u2_end_mm"),r.get("rf2_end_kN")) for r in json.loads((O/"full_history.json").read_text())["rows"] if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")][-2:])
