import hashlib,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OFF=BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231"; OUT=OFF/"replay_images"; OUT.mkdir(parents=True,exist_ok=True)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
cfg=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json").read_text()); geom=cfg["geometry"]; pb=geom.get("plate_bounds",[0,1,0,1]); holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in geom.get("voids") or []] or ([(float(geom["hole_center"][0]),float(geom["hole_center"][1]),float(geom["hole_radius"]))] if geom.get("hole_center") else [])
rep=json.loads((OFF/"PREDICTIVE_V2_OFFLINE_REPLAY_20261231.json").read_text()); by={t["label"]:t for t in rep["transitions"]}
cases=[{"label":"predictive_case2_early_c2","title":"EARLY — Cycle 2 → target c2 accepted","cycle":2,"attempt":"cycle02_att02_h0"},{"label":"predictive_case2_middle_c4","title":"MIDDLE — Cycle 4 → target c4 accepted","cycle":4,"attempt":"cycle04_att01_h0"},{"label":"predictive_case2_final_c9","title":"FINAL — Cycle 9 accepted (completed severance state)","cycle":9,"attempt":"cycle09_att03_h1"}]
man={"schema":"PREDICTIVE_V2_OFFLINE_REPLAY_IMAGES_MANIFEST_V1","date":"20261231","scale":{"damage_colormap":"inferno","min":0.0,"max":1.0},"note":"Offline reconstructed V2 meshes rebuilt from frozen Step-0 base; damage is donor-state nearest projection for visualization only, not a solved V2 field.","images":[]}
for c in cases:
 tr=by[c["label"]]; s=json.loads((OFF/f"replay_snapshot_{c['label']}.json").read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; de={int(e[0]):max(0.,min(1.,float(e[1]))) for e in s["d_elem"]}; edges=set()
 for cc in list(quads.values())+list(tris.values()):
  m=len(cc)
  for k in range(m): a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
 polys=[[nodes[n] for n in cc] for cc in list(quads.values())+list(tris.values())]; dvals=np.asarray([de.get(eid,0.) for eid in list(quads)+list(tris)],float); elems=len(quads)+len(tris); z=tr["zone_elem_counts"]; caps=tr["capsules"]; p=tr["capsule_kind"]
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(14.6,12.6),dpi=130,facecolor="white"); canvas=FigureCanvasAgg(fig)
  l1=f"Predictive V2 OFFLINE REPLAY — {c['title']} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY (donor projection)'}"
  l2=f"Rebuilt from Step-0 base (6,371 elems) · {elems:,} elems · core {z.get('core',0):,} · wake {z.get('wake',0):,} · annulus {z.get('annulus',0):,} · ring1 {z.get('ring1',0):,} · ring2 {z.get('ring2',0):,} · transition {z.get('transition',0):,} · coarse {z.get('outside_target_coarse',0):,}"
  l3=f"Predicted ext {float(tr['predicted_extension_mm'] or 0):.4f} mm vs actual {float(tr['actual_extension_mm'] or 0):.4f} mm · capsule {p} ×{len(caps)} · d≥0.30 core coverage {tr['coverage_d030']['covered_core_fraction']*100:.1f}% · guard {'PASS' if tr['h_guard_passed'] else 'FAIL'} · NOT A SOLVED RESULT"
  fig.text(0.5,.972,l1,ha='center',va='center',fontsize=13.2,fontweight='bold'); fig.text(0.5,.942,l2,ha='center',va='center',fontsize=8.9); fig.text(0.5,.915,l3,ha='center',va='center',fontsize=8.9,color='#b30000',fontweight='bold')
  ax=fig.add_axes([0.14,0.09,0.66,0.79]); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect('equal',adjustable='box'); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_title('MESH ONLY' if kind=='mesh_only' else 'DONOR DAMAGE PROJECTION (visualization)',fontsize=12)
  if kind=='mesh_only':
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors='#202020',linewidths=.10,antialiased=False)); [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor='#1f77b4',linewidth=1.2,ls='--')) for hx,hy,hr in holes]
  else:
   pc=PolyCollection(polys,array=dvals,cmap='inferno',norm=Normalize(0.,1.),edgecolors='none',linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((hx,hy),hr,facecolor='white',edgecolor='none')) for hx,hy,hr in holes]; cax=fig.add_axes([0.82,0.09,0.017,0.79]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1.]); cb.set_label('projected damage d (inferno 0–1)')
  outp=OUT/f"V2_REPLAY_C2_CYCLE{c['cycle']:02d}_{kind}.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
  man["images"].append({"case":"case2_predictive_v2_offline_replay","cycle":c["cycle"],"attempt_id":c["attempt"],"label":c["label"],"kind":kind,"accepted_replay_mesh":True,"solved_result":False,"file_path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"rebuilt_elems":elems,"zone_elem_counts":z,"predicted_extension_mm":tr["predicted_extension_mm"],"actual_extension_mm":tr["actual_extension_mm"],"capsule_kind":p,"coverage_d030":tr["coverage_d030"],"caption":l1+" | "+l2+" | "+l3})
  print("WROTE",outp.name,outp.stat().st_size)
(OUT/"PREDICTIVE_V2_OFFLINE_REPLAY_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8"); print("MANIFEST",len(man["images"]))
