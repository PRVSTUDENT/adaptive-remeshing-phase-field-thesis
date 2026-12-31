import json
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
for p in B.rglob("full_history.json"):
 try:
  s=p.stat().st_size
  if s<5000 or s>4_000_000: continue
  d=json.loads(p.read_text(encoding="utf-8",errors="ignore")); rows=d.get("rows") if isinstance(d,dict) else None
  if not rows: continue
  acc=[r for r in rows if isinstance(r,dict) and r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]
  if not acc: continue
  # case2 if geometry absent; detect elems 6371 patterns or path
  if "1432481" in str(p) or "1432534" in str(p) or "1432575" in str(p) or "1432181" in str(p) or "case2" in str(p).lower() or "c2_" in str(p):
   print(str(p.relative_to(B)),"rows",len(rows),"acc",len(acc),"cycles",[r.get("cycle") for r in acc][:12])
 except Exception: pass
