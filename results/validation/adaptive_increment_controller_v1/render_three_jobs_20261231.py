import hashlib,json
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle,Rectangle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"three_job_status_images_20261231"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def holes_from(cfg):
 g=cfg.get("geometry") or {}; v=g.get("voids") or []
 if v: return [(float(h["x"]),float(h["y"]),float(h["r"])) for h in v]
 if g.get("hole_center") is not None: return [(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
 return []
cases=[
 {"job":"1432534","case":"case2","key":"accepted","snapshot":"1432534/accepted_snapshot.json","config":"1432534/config_snapshot.json","attempt_id":"cycle09_att03_h1","cycle":9,"attempt_index":3,"state_label":"ACCEPTED FINAL (DOCUMENTED_SNAP) — COMPLETED_SEVERANCE","accepted":True,"prepared":False,"u2":0.00781734,"rf2":0.00047064241,"peak":0.52066708,"pct":0.0904,"elems":26687,"q4":19344,"t3":7343,"nodes":23334,"note":"Final accepted: severance true · right-edge exit 23 nodes (max d .9998, y .61-.665) · secondary old-wake hotspot size 471 at x .499-.611 · healing 0/0 · documented snap -12.8766% · zone counts in manifest","prefix":"1432534_CASE2_ACCEPTED_CYCLE09_ATT03"},
 {"job":"1432524","case":"case3","key":"accepted","snapshot":"1432524/accepted_snapshot.json","config":"1432524/config_snapshot.json","attempt_id":"cycle06_att05_h1","cycle":6,"attempt_index":5,"state_label":"ACCEPTED LATEST (DOCUMENTED_SNAP)","accepted":True,"prepared":False,"u2":0.09912887,"rf2":2.8199551,"peak":4.8254016,"pct":58.4398,"elems":26468,"q4":13149,"t3":13319,"nodes":20790,"note":"Latest accepted cycle6: tip (27.432,67.517) mm · central-hole clearance 8.538 mm (not arrived) · right-edge exit 0 · no severance · healing 0/0 · snap -10.2627%","prefix":"1432524_CASE3_REDUCED_ACCEPTED_CYCLE06_ATT05"},
 {"job":"1432524","case":"case3","key":"prepared","snapshot":"1432524/prepared_snapshot.json","config":"1432524/config_snapshot.json","attempt_id":"cycle07_att06_h1","cycle":7,"attempt_index":6,"state_label":"PREPARED_NOT_ACCEPTED","accepted":False,"prepared":True,"u2":0.09912887,"rf2":2.819955,"peak":4.8254016,"pct":58.44,"elems":28046,"q4":13189,"t3":14857,"nodes":21599,"target_u2":0.105378874,"note":"PREPARED_NOT_ACCEPTED — cycle7 attempt6 h1 in-progress retry; pre-solve donor hold u2/RF2 shown, target u2 .105378874; latest accepted remains cycle6 att5; LP level4 27 centres; guard/incident pass","prefix":"1432524_CASE3_REDUCED_PREPARED_NOT_ACCEPTED_CYCLE07_ATT06"},
 {"job":"1432180","case":"case3","key":"accepted","snapshot":"1432180/accepted_snapshot.json","config":"1432180/config_snapshot.json","attempt_id":"cycle09_att02_h0_r4","cycle":9,"attempt_index":2,"state_label":"ACCEPTED LATEST (SNAP_EXCEPTION)","accepted":True,"prepared":False,"u2":0.12412887,"rf2":1.5060401,"peak":4.8243558,"pct":31.2174,"elems":73631,"q4":42111,"t3":31520,"nodes":58867,"note":"Latest accepted cycle9: tip (34.789,62.022) mm · central-hole rim touched (clearance 0.0 mm) · no right-edge exit · no severance · active component 1; secondary coverage count 2 · healing 0/0 · snap -8.0103%","prefix":"1432180_CASE3_LPC_ACCEPTED_CYCLE09_ATT02"},
 {"job":"1432180","case":"case3","key":"prepared","snapshot":"1432180/prepared_snapshot.json","config":"1432180/config_snapshot.json","attempt_id":"cycle10_att01_h0_r4","cycle":10,"attempt_index":1,"state_label":"PREPARED_NOT_ACCEPTED","accepted":False,"prepared":True,"u2":0.12412887,"rf2":1.50604,"peak":4.8243558,"pct":31.22,"elems":75393,"q4":42163,"t3":33230,"nodes":59774,"target_u2":0.13662887,"note":"PREPARED_NOT_ACCEPTED — cycle10 attempt1 in-progress solve; pre-solve donor hold u2/RF2 shown, target u2 .13662887; latest accepted remains cycle9 att2","prefix":"1432180_CASE3_LPC_PREPARED_NOT_ACCEPTED_CYCLE10_ATT01"}]
meta={"schema":"THREE_JOB_STATUS_IMAGES_MANIFEST_V1","date":"20261231","observed_utc":"2026-12-31T04:59:01Z","scale":{"damage_colormap":"inferno","damage_min":0.0,"damage_max":1.0,"field":"element phase-field damage d_elem"},"cases":[],"images":[]}
for c in cases:
 s=json.loads((OUT/c["snapshot"]).read_text()); cfg=json.loads((OUT/c["config"]).read_text()); cfg=cfg.get("config",cfg); geom=cfg["geometry"]; pb=geom.get("plate_bounds",[0,1,0,1]); holes=holes_from(cfg)
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; de={int(x[0]):max(0.0,min(1.0,float(x[1]))) for x in s["d_elem"]}
 assert len(quads)+len(tris)==c["elems"] and len(nodes)==c["nodes"],(c["prefix"],len(quads)+len(tris),len(nodes))
 conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in cc] for cc in conns]; dvals=np.asarray([de.get(eid,0.0) for eid in list(quads)+list(tris)],float); edges=set()
 for cc in list(quads.values())+list(tris.values()):
  m=len(cc)
  for k in range(m): a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
 prep=c["prepared"]
 meta["cases"].append({k:c[k] for k in c if k not in ("snapshot","config")}|{"snapshot_phase":s.get("phase"),"snapshot_status":s.get("status"),"snapshot_sha256":sha(OUT/c["snapshot"]),"snapshot_path":str((OUT/c["snapshot"]).relative_to(REPO)).replace("\\","/")})
 for kind in ("mesh_only","damage_only"):
  w,h=pb[1]-pb[0],pb[3]-pb[2]; fig=Figure(figsize=(13.2,14.8) if h/w>1.3 else (14.2,11.0),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig)
  l1=f"Job {c['job']} {c['case'].upper()} — Cycle {c['cycle']} Attempt {c['attempt_index']} — {c['state_label']} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}"
  l2=f"u2 {c['u2']:.8f} mm"+(f" (pre-solve donor hold; target {c['target_u2']:.8f} mm)" if prep else "")+f" · RF2 {c['rf2']:.8g} kN = {c['pct']:.4f}% peak ({c['peak']:.7g} kN) · {c['elems']:,} elems ({c['q4']:,} Q4 + {c['t3']:,} T3) · {c['nodes']:,} nodes"
  fig.text(0.5,0.965,l1,ha="center",va="center",fontsize=12.8,fontweight="bold",color=("#b30000" if prep else "#111111"))
  fig.text(0.5,0.935,l2,ha="center",va="center",fontsize=9.2,color="#222222")
  fig.text(0.5,0.910,c["note"],ha="center",va="center",fontsize=8.4,fontweight=("bold" if prep else "normal"),color=("#b30000" if prep else "#333333"),wrap=True)
  if prep:
   fig.patches.append(Rectangle((0.02,0.008),0.96,0.048,transform=fig.transFigure,facecolor="#fff1e6",edgecolor="#b30000",linewidth=1.6,zorder=1)); fig.text(0.5,0.032,"PREPARED_NOT_ACCEPTED — IN-PROGRESS ATTEMPT — NOT AN ACCEPTED SOLUTION",ha="center",va="center",fontsize=11.5,fontweight="bold",color="#b30000",zorder=2)
  axrect=[0.21,0.085,0.44,0.79] if h/w>1.3 else [0.16,0.10,0.58,0.76]
  if prep: axrect[1]+=0.008; axrect[3]-=0.01
  ax=fig.add_axes(axrect); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=10); ax.set_ylabel("y (mm)",fontsize=10); ax.tick_params(labelsize=8.2)
  ax.set_title(("MESH ONLY" if kind=="mesh_only" else "DAMAGE ONLY"),fontsize=12.2,pad=7,color=("#b30000" if prep else "#111111"))
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#202020",linewidths=0.09,antialiased=False)); [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.3,ls="--",zorder=5)) for hx,hy,hr in holes]
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0.0,1.0),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=6)) for hx,hy,hr in holes]
   cax=fig.add_axes([0.68 if h/w>1.3 else 0.78,axrect[1],0.015,axrect[3]]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=8.2); cb.set_label("Phase-field damage d (inferno 0–1)",fontsize=9.8)
  fig.text(0.5,0.065 if prep else 0.055,"Black = conforming Q4/T3 edges; dashed blue = holes; inferno 0–1 = element d_elem; max d = 1.000",ha="center",va="center",fontsize=8.2,color="#333333")
  outp=OUT/(c["prefix"]+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
  meta["images"].append({"job_id":c["job"],"case_id":c["case"],"state_key":c["key"],"attempt_id":c["attempt_id"],"cycle":c["cycle"],"attempt_index":c["attempt_index"],"accepted":c["accepted"],"prepared_not_accepted":prep,"kind":kind,"file_path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"caption":l1+" | "+l2+" | "+c["note"],"snapshot_sha256":sha(OUT/c["snapshot"])})
  print("WROTE",outp.name,outp.stat().st_size)
(OUT/"THREE_JOB_STATUS_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8"); print("MANIFEST",len(meta["images"]))
