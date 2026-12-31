import json,re
from pathlib import Path
R=Path(r"D:\Master thesis\autonomous-driver-v1\project_coordination\bridge_thesis_review\HND-AUTODRV-C3C9CONT-C2V2HARVEST-V3-20261231-081.raw-response.txt")
raw=R.read_text(encoding="utf-8",errors="ignore")
print("RAW_HEAD",raw[:800].replace("\n"," | "))
try:
 o=json.loads(raw)
 print("OUTER_KEYS",list(o.keys()) if isinstance(o,dict) else type(o))
 print("OUTER_ID",o.get("bridge_handoff_id") if isinstance(o,dict) else None,"STATUS",o.get("status") if isinstance(o,dict) else None)
 inner=o.get("response") if isinstance(o,dict) else raw
 print("INNER_HEAD",str(inner)[:2500])
except Exception as e:
 print("OUTER_PARSE_ERR",e); inner=raw; print(raw[:3000])
# try extract json block from inner
if isinstance(inner,str):
 m=re.search(r"\{.*\}",inner,re.S)
 if m:
  try:
   j=json.loads(m.group(0)); print("DECISION",j.get("decision")); print("INNER_KEYS",list(j.keys())); print(json.dumps(j,indent=2)[:5000])
  except Exception as e: print("INNER_PARSE_ERR",e)
