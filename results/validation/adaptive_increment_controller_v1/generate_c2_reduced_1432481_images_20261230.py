import hashlib,json,math
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle,Rectangle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"c2_reduced_1432481_images_20261230"; EV=OUT/"evidence"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
cfg=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text()); geom=cfg["geometry"]; x0,x1,y0,y1=[float(v) for v in geom["plate_bounds"]]; l0=float(cfg["l0_mm"]); hole=geom.get("hole_center") or [0.65,0.65]; hr=float(geom.get("hole_radius",0.1)); peak=0.52066708
cases=[
 {"key":"cycle05_accepted","snapshot":"cycle05_att01_h0_snapshot.json","prepare":"cycle05_att01_h0_prepare_meta.json","attempt_id":"cycle05_att01_h0","cycle":5,"attempt_index":1,"accepted":True,"phase_label":"ACCEPTED (post-solve)","prepared_not_accepted":False,"u2_mm":0.00726514,"rf2_kN":0.48280849,"elems":7186,"q4":5034,"t3":2152,"nodes":6383,"max_d":1.0,"target_u2_mm":None,"prefix":"C2_REDUCED_1432481_CYCLE05_ACCEPTED"},
 {"key":"cycle06_att03_prepared_not_accepted","snapshot":"cycle06_att03_h0_snapshot.json","prepare":"cycle06_att03_h0_prepare_meta.json","attempt_id":"cycle06_att03_h0","cycle":6,"attempt_index":3,"accepted":False,"phase_label":"PREPARED / NOT ACCEPTED (pre-solve)","prepared_not_accepted":True,"u2_mm":0.00726514,"rf2_kN":0.482808,"elems":10721,"q4":7925,"t3":2796,"nodes":9596,"max_d":1.0,"target_u2_mm":0.0078651429,"prefix":"C2_REDUCED_1432481_CYCLE06_ATT03_PREPARED_NOT_ACCEPTED"}]
meta={"schema":"C2_REDUCED_1432481_IMAGES_MANIFEST_V1","date":"2026-12-30","job_id":"1432481.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R2","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq","scale":{"damage_colormap":"inferno","damage_min":0.0,"damage_max":1.0,"field":"element phase-field damage d_elem"},"peak_rf2_kN":peak,"fixed_reference_peak_kN":0.54471624,"read_only_job_untouched":True,"model_used":"Command Code coordinator for read-only guarded-SSH snapshot fetch and image generation; free model stealth/glyph-cluster:free used prior live status/qstat/checkpoint/history/prepare inspection.","images":[],"cases":[]}
for c in cases:
 s=json.loads((EV/c["snapshot"]).read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; de={int(x[0]):max(0.0,min(1.0,float(x[1]))) for x in s["d_elem"]}
 assert len(quads)+len(tris)==c["elems"] and len(nodes)==c["nodes"],(c["key"],len(quads)+len(tris),len(nodes))
 conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in cc] for cc in conns]; dvals=np.asarray([de.get(eid,0.0) for eid in list(quads)+list(tris)],float)
 edges=set()
 for cc in list(quads.values())+list(tris.values()):
  m=len(cc)
  for k in range(m):
   a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
 pct=100.0*c["rf2_kN"]/peak
 prep=c["prepared_not_accepted"]
 meta["cases"].append({k:c[k] for k in ["key","attempt_id","cycle","attempt_index","accepted","phase_label","prepared_not_accepted","u2_mm","rf2_kN","elems","q4","t3","nodes","max_d","target_u2_mm"]}|{"rf2_pct_peak":pct,"rf2_pct_fixed":100.0*c["rf2_kN"]/0.54471624,"snapshot_path":str((EV/c["snapshot"]).relative_to(REPO)).replace("\\","/"),"snapshot_sha256":sha(EV/c["snapshot"]),"prepare_meta_path":str((EV/c["prepare"]).relative_to(REPO)).replace("\\","/"),"prepare_meta_sha256":sha(EV/c["prepare"])})
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(16.8,9.9),dpi=120,facecolor="white"); canvas=FigureCanvasAgg(fig)
  line1=(f"Case 2 REDUCED R2 (1432481) — Cycle {c['cycle']} Attempt {c['attempt_index']} — {c['phase_label']} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}")
  line2=(f"u2 {c['u2_mm']:.8f} mm"+(f" (pre-solve donor hold; target {c['target_u2_mm']:.8f} mm)" if prep else "")+f" · RF2 {c['rf2_kN']:.6f} kN = {pct:.2f}% peak ({peak:.8f} kN)"+f" · {c['elems']:,} elems ({c['q4']:,} Q4 + {c['t3']:,} T3) · {c['nodes']:,} nodes")
  line3=("⚠ PREPARED / NOT ACCEPTED — pre-solve mesh; u2/RF2 are transferred donor hold state, not an accepted cycle solution" if prep else f"ACCEPTED post-solve snapshot · attempt {c['attempt_id']} · max d {c['max_d']:.3f}")
  fig.text(0.5,0.962,line1,ha="center",va="center",fontsize=16.5,fontweight="bold",color=("#b30000" if prep else "#111111"))
  fig.text(0.5,0.927,line2,ha="center",va="center",fontsize=10.7,color="#222222")
  fig.text(0.5,0.897,line3,ha="center",va="center",fontsize=11.0,fontweight=("bold" if prep else "normal"),color=("#b30000" if prep else "#222222"))
  if prep:
   box=Rectangle((0.02,0.005),0.96,0.055,transform=fig.transFigure,facecolor="#fff1e6",edgecolor="#b30000",linewidth=1.6,zorder=1); fig.patches.append(box)
   fig.text(0.5,0.032,"PREPARED / NOT ACCEPTED — CYCLE 6 ATTEMPT 3 — DO NOT INTERPRET AS ACCEPTED",ha="center",va="center",fontsize=13,fontweight="bold",color="#b30000",zorder=2)
   axrect=[0.33,0.08,0.34,0.78]
  else: axrect=[0.33,0.07,0.34,0.80]
  ax=fig.add_axes(axrect); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=11); ax.set_ylabel("y (mm)",fontsize=11); ax.tick_params(labelsize=9); ax.set_title(("Prepared pre-solve mesh" if prep else "Accepted cycle 5 mesh") if kind=="mesh_only" else ("Prepared pre-solve damage field" if prep else "Accepted cycle 5 damage field"),fontsize=13.5,pad=8,color=("#b30000" if prep else "#111111"))
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#1f1f1f",linewidths=0.16,antialiased=False))
   ax.add_patch(Circle((float(hole[0]),float(hole[1])),hr,fill=False,edgecolor="#1f77b4",linewidth=1.5,ls="--",zorder=6))
   fig.text(0.5,0.055 if not prep else 0.073,"Black = conforming Q4/T3 element edges; dashed blue = untouched circular hole (r = 0.100 mm); l0 = 0.0075 mm",ha="center",va="center",fontsize=9.2,color="#333333")
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0.0,1.0),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
   ax.add_patch(Circle((float(hole[0]),float(hole[1])),hr,facecolor="white",edgecolor="none",zorder=6))
   cax=fig.add_axes([0.70,axrect[1],0.016,axrect[3]]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0.0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=9); cb.set_label("Phase-field damage d (inferno 0–1)",fontsize=11)
   fig.text(0.5,0.055 if not prep else 0.073,f"Element d_elem, inferno scale 0–1; max d = {c['max_d']:.3f}; white hole untouched; snapshot {c['attempt_id']}",ha="center",va="center",fontsize=9.2,color="#333333")
  outp=OUT/(c["prefix"]+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp,optimize=False)
  meta["images"].append({"case_key":c["key"],"attempt_id":c["attempt_id"],"cycle":c["cycle"],"attempt_index":c["attempt_index"],"accepted":c["accepted"],"prepared_not_accepted":prep,"kind":kind,"file_path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"width":168*120//10,"height":99*120//10,"caption":line1+" | "+line2+" | "+line3,"damage_scale":"inferno d=0-1","snapshot_sha256":sha(EV/c["snapshot"])})
  print("WROTE",outp.name,outp.stat().st_size)
(OUT/"C2_REDUCED_1432481_IMAGES_MANIFEST_20261230.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8"); print("MANIFEST_OK",len(meta["images"]))
