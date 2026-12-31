import hashlib,json
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def render(snap,cfg,out,prefix,title,sub1,sub2,holes_override=None):
 geom=cfg["geometry"]; pb=geom.get("plate_bounds",[0,1,0,1]); holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in geom.get("voids") or []]
 if not holes and geom.get("hole_center") is not None: holes=[(float(geom["hole_center"][0]),float(geom["hole_center"][1]),float(geom["hole_radius"]))]
 if holes_override is not None: holes=holes_override
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; de={int(e[0]):max(0.,min(1.,float(e[1]))) for e in snap["d_elem"]}; elems=len(quads)+len(tris)
 edges=set()
 for cc in list(quads.values())+list(tris.values()):
  m=len(cc)
  for k in range(m): a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
 polys=[[nodes[n] for n in cc] for cc in list(quads.values())+list(tris.values())]; dvals=np.asarray([de.get(eid,0.) for eid in list(quads)+list(tris)],float)
 imgs=[]
 for kind in ("mesh_only","damage_only"):
  w,h=pb[1]-pb[0],pb[3]-pb[2]; fig=Figure(figsize=(13.8,15.0) if h/w>1.3 else (14.4,11.6),dpi=125,facecolor="white"); canvas=FigureCanvasAgg(fig)
  l1=f"{title} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}"
  red_flag=("FINAL" in title or "STOPPED_UNSEVERED" in title or "REJECTED" in title)
  fig.text(0.5,.972,l1,ha='center',va='center',fontsize=12.8,fontweight='bold',color=("#b30000" if red_flag else "#111111")); fig.text(0.5,.943,sub1,ha='center',va='center',fontsize=9.2); fig.text(0.5,.916,sub2,ha='center',va='center',fontsize=8.8,color=("#b30000" if red_flag else "#333333"),fontweight=("bold" if red_flag else "normal"))
  axrect=[0.20,0.08,0.46,0.80] if h/w>1.3 else [0.15,0.09,0.62,0.79]
  ax=fig.add_axes(axrect); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect('equal',adjustable='box'); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_title('MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY (inferno 0–1)',fontsize=12,color=("#b30000" if red_flag else "#111111"))
  if kind=='mesh_only':
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors='#202020',linewidths=.09,antialiased=False)); [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor='#1f77b4',linewidth=1.2,ls='--')) for hx,hy,hr in holes]
  else:
   pc=PolyCollection(polys,array=dvals,cmap='inferno',norm=Normalize(0.,1.),edgecolors='none',linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((hx,hy),hr,facecolor='white',edgecolor='none')) for hx,hy,hr in holes]; cax=fig.add_axes([0.70 if h/w>1.3 else 0.82,axrect[1],0.016,axrect[3]]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1.]); cb.set_label('Phase-field damage d (inferno 0–1)')
  outp=out/(prefix+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs.append({"kind":kind,"path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"caption":l1+" | "+sub1+" | "+sub2})
  print("WROTE",outp.name,outp.stat().st_size)
 return imgs
# Case3 images
C3OUT=BASE/"harvest_case3_20261231"; C3OUT.mkdir(parents=True,exist_ok=True); c3man={"schema":"CASE3_HARVEST_IMAGES_MANIFEST_20261231","date":"20261231","images":[]}
for jid,titlename in [("1432524","Job 1432524 Reduced Case 3"),("1432180","Job 1432180 LPC Case 3")]:
 O=BASE/f"harvest_{jid}_20261231"; cfg=json.loads((O/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); snapA=json.loads((O/"accepted_snapshot.json").read_text()); snapF=json.loads((O/"final_attempt_snapshot.json").read_text())
 # determine elems/attempt ids
 idsA=snapA.get("attempt_id"); idsF=snapF.get("attempt_id"); nA=len(snapA["quads"])+len(snapA["tris"]); nF=len(snapF["quads"])+len(snapF["tris"])
 if jid=="1432524":
  tA=titlename+" — ACCEPTED LATEST Cycle 9 Attempt 2 (snap exception) — UNSEVERED FINAL STOP"; sA1=f"u2 {snapA.get('u2_mm'):.8f} mm · RF2 {snapA.get('rf2_kN'):.8g} kN = 32.5651% peak 4.8254016 kN · {nA:,} elems · healing 0/0 · snap -7.8561% · hole clearance central 0.0"; sA2="Latest accepted before terminal unsevered stop: STOPPED_PHYSICAL_SNAP_EVENT, cycle10 att4 rejected gate breach after max halvings 3; no right-edge exit/severance"
  tF=titlename+" — FINAL ATTEMPT Cycle 10 Attempt 4 h3 — REJECTED GATE BREACH / STOPPED_UNSEVERED — NOT ACCEPTED"; sF1=f"u2 {snapF.get('u2_mm'):.8f} mm · RF2 {snapF.get('rf2_kN'):.8g} kN = 27.7826% peak · {nF:,} elems · healing 0/0 · RF2_HOLD_JUMP -15.7392%"; sF2="Final rejected gate breach after 4 cycle10 attempts; terminal preserve-for-review unsevered; checkpoint saved 09:48:57Z"
 else:
  tA=titlename+" — ACCEPTED LATEST Cycle 9 Attempt 2 r4 (snap exception) — UNSEVERED FINAL STOP"; sA1=f"u2 {snapA.get('u2_mm'):.8f} mm · RF2 {snapA.get('rf2_kN'):.8g} kN = 31.2174% peak 4.8243558 kN · {nA:,} elems · healing 0/0 · snap -8.0103% · central-hole rim touched"; sA2="Latest accepted before terminal unsevered stop: STOPPED_PHYSICAL_SNAP_EVENT, cycle10 att4 rejected gate breach after max halvings 3; no right-edge exit/severance"
  tF=titlename+" — FINAL ATTEMPT Cycle 10 Attempt 4 h3 r4 — REJECTED GATE BREACH / STOPPED_UNSEVERED — NOT ACCEPTED"; sF1=f"u2 {snapF.get('u2_mm'):.8f} mm · RF2 {snapF.get('rf2_kN'):.8g} kN = 28.3879% peak · {nF:,} elems · healing 0/0 · RF2_HOLD_JUMP -10.1584%"; sF2="Final rejected gate breach after 4 cycle10 attempts; terminal preserve-for-review unsevered; checkpoint saved 09:39:36Z"
 imgsA=render(snapA,cfg,C3OUT,f"C3_{jid}_CYCLE09_ATT02_ACCEPTED_LATEST",tA,sA1,sA2); c3man["images"] += [{"job_id":jid,"state":"ACCEPTED_LATEST","cycle":9,"attempt_id":idsA,"solved_result":True,"accepted":True,"kind":x["kind"],"path":x["path"],"sha256":x["sha256"],"caption":x["caption"]} for x in imgsA]
 imgsF=render(snapF,cfg,C3OUT,f"C3_{jid}_CYCLE10_ATT04_FINAL_REJECTED_STOPPED_UNSEVERED",tF,sF1,sF2); c3man["images"] += [{"job_id":jid,"state":"FINAL_REJECTED_STOPPED_UNSEVERED","cycle":10,"attempt_id":idsF,"solved_result":True,"accepted":False,"kind":x["kind"],"path":x["path"],"sha256":x["sha256"],"caption":x["caption"]} for x in imgsF]
 c3man["images"][-4] if False else None
(C3OUT/"CASE3_HARVEST_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(c3man,indent=2)+"\n",encoding="utf-8"); print("C3 MANIFEST",len(c3man["images"]))
# 1432575 cycle7 accepted latest images
O=BASE/"harvest_1432575_20261231"; OUT=BASE/"c2_predictive_v2_1432575_images_20261231"; cfg=json.loads((O/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); snap=json.loads((O/"accepted_snapshot.json").read_text()); pm=json.loads((O/"accepted_prepare_meta.json").read_text()); red=(pm.get("refinement") or {}).get("reduced_refinement") or {}; zones=red.get("zone_elem_counts") or {}; bud=(pm.get("refinement") or {}).get("element_budget") or {}; n=len(snap["quads"])+len(snap["tris"]); assert n==7350
acc_utc=None
for line in (O/"driver.log.jsonl").read_text(encoding="utf-8").splitlines():
 try:
  e=json.loads(line)
  if e.get("event")=="attempt_accepted" and int(e.get("cycle") or 0)==7: acc_utc=e.get("utc"); break
 except Exception: pass
t="Job 1432575 Predictive V2 Case 2 — ACCEPTED LATEST Cycle 7 Attempt 1 h0"; s1=f"u2 {snap.get('u2_mm'):.8f} mm · RF2 {snap.get('rf2_kN'):.8g} kN = 93.0423% peak 0.52066708 kN · {n:,} elems · healing 0/0 · snaps 0"; s2=f"Accepted {acc_utc or 'cycle7'} · budget {bud.get('status')} ({n:,}/14,000) · zones: core {zones.get('core',0)} wake {zones.get('wake',0)} annulus {zones.get('annulus',0)} strict {zones.get('strict_core_incident',0)} ring1 {zones.get('ring1',0)} ring2 {zones.get('ring2',0)} transition {zones.get('transition',0)} coarse {zones.get('outside_target_coarse',0)}"
imgs=render(snap,cfg,OUT,"C2_PREDICTIVE_V2_1432575_CYCLE07_ATT01_ACCEPTED_LATEST",t,s1,s2); man={"schema":"C2_PREDICTIVE_V2_1432575_CYCLE07_IMAGES_MANIFEST_20261231","date":"20261231","job_id":"1432575.mmaster02","state":"ACCEPTED","cycle":7,"attempt_id":snap.get("attempt_id"),"u2_mm":snap.get("u2_mm"),"rf2_kN":snap.get("rf2_kN"),"peak_rf2_kN":0.52066708,"rf2_pct_peak":93.0423,"elems":n,"zone_elem_counts":zones,"element_budget":bud,"snapshot_sha256":sha(O/"accepted_snapshot.json"),"scale":{"damage_colormap":"inferno","min":0.0,"max":1.0,"field":"d_elem"},"images":imgs};(OUT/"C2_PREDICTIVE_V2_1432575_CYCLE07_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8"); print("C2 C7 MANIFEST",len(imgs))
