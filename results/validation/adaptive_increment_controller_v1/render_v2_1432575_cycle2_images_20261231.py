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
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"c2_predictive_v2_1432575_images_20261231"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
s=json.loads((OUT/"accepted_snapshot_cycle02.json").read_text()); cfg=json.loads((OUT/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); geom=cfg["geometry"]; pb=geom.get("plate_bounds",[0,1,0,1]); holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in geom.get("voids") or []] or ([(float(geom["hole_center"][0]),float(geom["hole_center"][1]),float(geom["hole_radius"]))] if geom.get("hole_center") else []); pm=json.loads((OUT/"accepted_prepare_meta_cycle02.json").read_text()); red=(pm.get("refinement") or {}).get("reduced_refinement") or {}; zones=red.get("zone_elem_counts") or {}; bud=(pm.get("refinement") or {}).get("element_budget") or {}
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; de={int(e[0]):max(0.,min(1.,float(e[1]))) for e in s["d_elem"]}; elems=len(quads)+len(tris); assert elems==9105
edges=set()
for cc in list(quads.values())+list(tris.values()):
 m=len(cc)
 for k in range(m): a,b=cc[k],cc[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
polys=[[nodes[n] for n in cc] for cc in list(quads.values())+list(tris.values())]; dvals=np.asarray([de.get(eid,0.) for eid in list(quads)+list(tris)],float)
u2=0.00546514; rf2=0.49707388; peak=0.52066708; pct=95.4687
man={"schema":"C2_PREDICTIVE_V2_1432575_CYCLE02_IMAGES_MANIFEST_V1","date":"20261231","job_id":"1432575.mmaster02","job_name":"PK_AUTODRV_C2_PREDICTIVE_V2_R1","state":"ACCEPTED","cycle":2,"attempt_id":"cycle02_att02_h0","attempt_index":2,"halving_level":0,"status":"ACCEPTED","snapshot_status":s.get("status"),"snapshot_sha256":sha(OUT/"accepted_snapshot_cycle02.json"),"config_sha256":sha(OUT/"config_snapshot.json"),"scale":{"damage_colormap":"inferno","min":0.0,"max":1.0,"field":"d_elem"},"metrics":{"u2_mm":u2,"rf2_kN":rf2,"peak_rf2_kN":peak,"rf2_pct_of_peak":pct,"elems":elems,"q4":len(quads),"t3":len(tris),"nodes":len(nodes),"zone_elem_counts":zones,"element_budget":bud,"tip_xy_mm":s.get("tip_xy_mm"),"max_d":s.get("max_d"),"healing":{"d":0,"h":0},"snaps":0,"note":"accepted after local-patch retry; first attempt c2a1 rejected coverage guard"},"images":[]}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(14.2,11.4),dpi=130,facecolor="white"); canvas=FigureCanvasAgg(fig)
 l1=f"Job 1432575 Predictive V2 Case 2 — ACCEPTED Cycle 2 Attempt 2 (h0, local-patch retry) — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}"
 l2=f"u2 {u2:.8f} mm · RF2 {rf2:.8f} kN = {pct:.4f}% peak ({peak:.8f} kN) · {elems:,} elems ({len(quads):,} Q4 + {len(tris):,} T3) · {len(nodes):,} nodes · budget {bud.get('status','within_target')} ({elems:,}/{bud.get('target_max',14000):,})"
 l3=f"Accepted 08:16:17Z · healing 0/0 · snaps 0 · zones: core {zones.get('core',0)} wake {zones.get('wake',0)} annulus {zones.get('annulus',0)} ring1 {zones.get('ring1',0)} ring2 {zones.get('ring2',0)} transition {zones.get('transition',0)} local_patch {zones.get('local_patch',0)} coarse {zones.get('outside_target_coarse',0)}"
 fig.text(0.5,.970,l1,ha='center',va='center',fontsize=13.0,fontweight='bold'); fig.text(0.5,.940,l2,ha='center',va='center',fontsize=9.2); fig.text(0.5,.913,l3,ha='center',va='center',fontsize=8.6,color='#333333')
 ax=fig.add_axes([0.14,0.09,0.66,0.79]); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect('equal',adjustable='box'); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_title('MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY (inferno 0–1)',fontsize=12)
 if kind=='mesh_only':
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors='#202020',linewidths=.10,antialiased=False)); [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor='#1f77b4',linewidth=1.2,ls='--')) for hx,hy,hr in holes]
 else:
  pc=PolyCollection(polys,array=dvals,cmap='inferno',norm=Normalize(0.,1.),edgecolors='none',linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((hx,hy),hr,facecolor='white',edgecolor='none')) for hx,hy,hr in holes]; cax=fig.add_axes([0.82,0.09,0.017,0.79]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1.]); cb.set_label('Phase-field damage d (inferno 0–1)')
 outp=OUT/f"C2_PREDICTIVE_V2_1432575_CYCLE02_ATT02_ACCEPTED_{kind}.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
 man["images"].append({"cycle":2,"attempt_id":"cycle02_att02_h0","state":"ACCEPTED","kind":kind,"file_path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"caption":l1+" | "+l2+" | "+l3,"snapshot_sha256":sha(OUT/"accepted_snapshot_cycle02.json")})
 print("WROTE",outp.name,outp.stat().st_size)
(OUT/"C2_PREDICTIVE_V2_1432575_CYCLE02_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8"); print("MANIFEST",len(man["images"]))
