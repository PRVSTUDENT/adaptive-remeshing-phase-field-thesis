import json,math
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\harvest_1432575_20261231")
s=json.loads((B/"accepted_snapshot.json").read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; de={int(e[0]):float(e[1]) for e in s["d_elem"]}; elems={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; elems.update({int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}); hc=(0.65,0.65); r=0.1
best=(9,None); n05=0; n03=0; near=[]; edge=[]
for eid,ns in elems.items():
 d=de.get(eid,0); c=(sum(nodes[n][0] for n in ns)/len(ns),sum(nodes[n][1] for n in ns)/len(ns)); dist=math.hypot(c[0]-hc[0],c[1]-hc[1])
 if d>=0.3: n03+=1; edge.append(c)
 if d>=0.5:
  n05+=1; distc=max(0,dist-r)
  if distc<best[0]: best=(distc,c,d,dist)
  if distc<0.03: near.append((round(distc,4),[round(x,4) for x in c],round(d,3)))
print("ELEMS_D03",n03,"D05",n05,"MIN_CLEARANCE_TO_HOLE",best,"NEAR<0.03",len(near),"NEAR_SAMPLE",near[:8]); print("EDGE_XMAX",max((c[0] for c in edge),default=None),"EDGE_X>=0.999",sum(1 for c in edge if c[0]>=0.999))
