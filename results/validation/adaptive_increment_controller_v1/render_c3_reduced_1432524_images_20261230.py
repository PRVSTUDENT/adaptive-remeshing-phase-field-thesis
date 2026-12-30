import hashlib,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle,Rectangle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"c3_reduced_1432524_status_images_20261230"; EV=OUT/"evidence"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
cfg=json.loads((EV/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); geom=cfg["geometry"]; l0=float(cfg["l0_mm"]); pb=cfg["geometry"]["plate_bounds"]; peak=4.8254016
cases=[
 {"key":"cycle02_att03_ACCEPTED","snapshot":"cycle02_att03_h0_snapshot.json","attempt_id":"cycle02_att03_h0","cycle":2,"attempt_index":3,"accepted":True,"phase_label":"ACCEPTED","u2_mm":0.06787887,"rf2_kN":4.8254016,"elems":19069,"q4":9610,"t3":9459,"nodes":15321,"max_d":1.0,"pct":100.0,"prefix":"C3_REDUCED_1432524_CYCLE02_ATT03_ACCEPTED","prepared_not_accepted":False},
 {"key":"cycle03_att02_PREPARED_NOT_ACCEPTED","snapshot":"cycle03_att02_h0_snapshot.json","attempt_id":"cycle03_att02_h0","cycle":3,"attempt_index":2,"accepted":False,"phase_label":"PREPARED_NOT_ACCEPTED","u2_mm":0.08037887,"rf2_kN":4.6743691,"elems":20029,"q4":9964,"t3":10065,"nodes":15978,"max_d":1.0,"pct":96.8701,"prefix":"C3_REDUCED_1432524_CYCLE03_ATT02_PREPARED_NOT_ACCEPTED","prepared_not_accepted":True}]
meta={"schema":"C3_REDUCED_1432524_IMAGES_MANIFEST_V1","date":"2026-12-30","job_id":"1432524.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq","peak_rf2_kN":peak,"scale":{"damage_colormap":"inferno","damage_min":0.0,"damage_max":1.0,"field":"element phase-field damage d_elem"},"images":[],"cases":[]}
for c in cases:
 s=json.loads((EV/c["snapshot"]).read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; de={int(x[0]):max(0.0,min(1.0,float(x[1]))) for x in s["d_elem"]}
 assert len(quads)+len(tris)==c["elems"] and len(nodes)==c["nodes"]
 conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in cc] for cc in conns]; dvals=np.asarray([de.get(eid,0.0) for eid in list(quads)+list(tris)],float)
 edges=set()
 for cc in list(quads.values())+list(tris.values()):
  m=len(cc)
  for k in range(m): a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
 prep=c["prepared_not_accepted"]
 meta["cases"].append({k:c[k] for k in ["key","attempt_id","cycle","attempt_index","accepted","phase_label","prepared_not_accepted","u2_mm","rf2_kN","elems","q4","t3","nodes","max_d","pct"]}|{"snapshot_phase":s.get("phase"),"snapshot_status":s.get("status"),"snapshot_path":str((EV/c["snapshot"]).relative_to(REPO)).replace("\\","/"),"snapshot_sha256":sha(EV/c["snapshot"])})
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(13.5,15.2),dpi=120,facecolor="white"); canvas=FigureCanvasAgg(fig)
  line1=f"Case 3 Fresh Reduced (1432524) — Cycle {c['cycle']} Attempt {c['attempt_index']} — {c['phase_label']} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}"
  line2=f"u2 {c['u2_mm']:.8f} mm · RF2 {c['rf2_kN']:.7f} kN = {c['pct']:.2f}% peak ({peak:.7f} kN) · {c['elems']:,} elems ({c['q4']:,} Q4 + {c['t3']:,} T3) · {c['nodes']:,} nodes"
  line3=("⚠ PREPARED_NOT_ACCEPTED — Cycle 3 Attempt 2 was REJECTED_COVERAGE_GUARD (not an accepted solution); latest ACCEPTED remains Cycle 2 Attempt 3" if prep else f"ACCEPTED post-solve snapshot · attempt {c['attempt_id']} · max d {c['max_d']:.3f} · tip_max_x 12.503 mm · central-hole clearance 20.49 mm · right-edge exit 0 · secondary/re-nucleation 0")
  fig.text(0.5,0.968,line1,ha="center",va="center",fontsize=13.6,fontweight="bold",color=("#b30000" if prep else "#111111"))
  fig.text(0.5,0.938,line2,ha="center",va="center",fontsize=9.6,color="#222222")
  fig.text(0.5,0.912,line3,ha="center",va="center",fontsize=9.0,fontweight=("bold" if prep else "normal"),color=("#b30000" if prep else "#222222"),wrap=True)
  if prep:
   fig.patches.append(Rectangle((0.02,0.012),0.96,0.052,transform=fig.transFigure,facecolor="#fff1e6",edgecolor="#b30000",linewidth=1.6,zorder=1)); fig.text(0.5,0.038,"PREPARED_NOT_ACCEPTED — CYCLE 3 ATTEMPT 2 — NOT ACCEPTED (REJECTED_COVERAGE_GUARD)",ha="center",va="center",fontsize=12,fontweight="bold",color="#b30000",zorder=2)
  axrect=[0.21,0.085,0.43,0.79] if not prep else [0.21,0.095,0.43,0.78]
  ax=fig.add_axes(axrect); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=10.5); ax.set_ylabel("y (mm)",fontsize=10.5); ax.tick_params(labelsize=8.5)
  ax.set_title("Accepted cycle 2 mesh only" if (not prep and kind=="mesh_only") else ("Prepared not-accepted cycle 3 mesh only" if prep and kind=="mesh_only" else ("Accepted cycle 2 damage only" if not prep else "Prepared not-accepted cycle 3 damage only")),fontsize=12.5,pad=7,color=("#b30000" if prep else "#111111"))
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#202020",linewidths=0.11,antialiased=False))
   for h in geom["voids"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],fill=False,edgecolor="#1f77b4",linewidth=1.4,ls="--",zorder=6))
   ax.plot([10.0,10.0],[70.0-0.2,70.0+0.2],color="#d62728",lw=2.0,zorder=8)
   fig.text(0.5,0.067 if prep else 0.058,"Black = conforming Q4/T3 edges; dashed blue = three untouched holes; red tick = notch root (10,70); l0 = 0.285 mm",ha="center",va="center",fontsize=8.8,color="#333333")
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0.0,1.0),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
   for h in geom["voids"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],facecolor="white",edgecolor="none",zorder=6))
   cax=fig.add_axes([0.67,axrect[1],0.016,axrect[3]]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=8.5); cb.set_label("Phase-field damage d (inferno 0–1)",fontsize=10.5)
   fig.text(0.5,0.067 if prep else 0.058,f"Element d_elem, inferno scale 0–1; max d {c['max_d']:.3f}; white holes untouched; snapshot {c['attempt_id']} ({s.get('phase')}/{s.get('status')})",ha="center",va="center",fontsize=8.4,color="#333333")
  outp=OUT/(c["prefix"]+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
  meta["images"].append({"case_key":c["key"],"attempt_id":c["attempt_id"],"cycle":c["cycle"],"attempt_index":c["attempt_index"],"accepted":c["accepted"],"prepared_not_accepted":prep,"kind":kind,"file_path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"caption":line1+" | "+line2+" | "+line3,"damage_scale":"inferno d=0-1","snapshot_sha256":sha(EV/c["snapshot"])})
  print("WROTE",outp.name,outp.stat().st_size)
(OUT/"C3_REDUCED_1432524_IMAGES_MANIFEST_20261230.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8"); print("MANIFEST_OK",len(meta["images"]))
