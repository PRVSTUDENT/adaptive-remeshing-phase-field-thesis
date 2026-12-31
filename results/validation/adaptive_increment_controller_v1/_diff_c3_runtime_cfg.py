import json
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
def diff(a,b,p=""):
 out=[]
 if type(a)!=type(b): return [(p,a,b)]
 if isinstance(a,dict):
  for k in sorted(set(a)|set(b)):
   if k not in a: out.append((p+"/"+k,"<missing>",b[k]))
   elif k not in b: out.append((p+"/"+k,a[k],"<missing>"))
   else: out+=diff(a[k],b[k],p+"/"+k)
 elif isinstance(a,list):
  if len(a)!=len(b): out.append((p,a,b))
  else:
   for i,(x,y) in enumerate(zip(a,b)): out+=diff(x,y,p+f"/{i}")
 elif a!=b: out.append((p,a,b))
 return out
for j,f in [("1432524","case3_consolidated_v2_d030_reduced_fresh_r1.json"),("1432180","case3_consolidated_v2_d030_lpc_c4.json")]:
 live=json.loads((B/f"harvest_{j}_20261231/config_snapshot.json").read_text())["config"]; loc=json.loads((B/"autonomous_driver_configs"/f).read_text()); print("==",j); ds=diff(loc,live)
 for p,a,b in ds[:60]: print(p,"local=",a,"live=",b)
 print("count",len(ds))
