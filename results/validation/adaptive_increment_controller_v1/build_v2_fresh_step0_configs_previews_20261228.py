import copy,hashlib,json,math,sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; OUT=HERE/"V2_FRESH_STEP0_PREVIEW_20261228"; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core; import fresh_start_step0 as fs0; import audit_p0_c1_donor_v4_six_gates as sixg
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
CASES={
 "case3":{"src":"case3_consolidated_v2_d030_v24.json","dst":"case3_consolidated_v2_d030_fresh_r1.json","base":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp","job_base":"AUTOC3_FRESH_V2D030_STEP0","rp":[20.0,100.0],"load_target":None,"annuli":[{"x":36.5,"y":51.0,"r":10.0},{"x":20.0,"y":20.0,"r":5.0},{"x":20.0,"y":100.0,"r":5.0}],"image_prefix":"C3_FRESH_V2D030"},
 "case2":{"src":"case2_consolidated_v2_d030_v33.json","dst":"case2_consolidated_v2_d030_fresh_r1.json","base":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp","job_base":"AUTOC2_FRESH_V2D030_STEP0","rp":[0.5,1.0],"load_target":0.0048,"annuli":[{"x":0.65,"y":0.65,"r":0.10}],"image_prefix":"C2_FRESH_V2D030"}
}
summary={"schema":"V2_FRESH_STEP0_PREVIEW_BUILD_V1","date":"2026-12-28","framework_version":"CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030","cases":{}}
for cid,spec in CASES.items():
 base_src=json.loads((CFG/spec["src"]).read_text(encoding="utf-8")); cfg=copy.deepcopy(base_src)
 geom=cfg["geometry"]; l0=float(cfg["l0_mm"])
 cfg["title"]=f"{cid.upper()} V2 aligned d>=0.30 FRESH-START Step-0 validation R1"; cfg["status"]="CONFIGURED_V2_D030_FRESH_START_R1"; cfg["variant"]=f"{cid.upper()}_V2_D030_FRESH_R1"
 rb=cfg["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=None; rb["restart_last_accepted_on_resume"]=False; rb["resume_after_terminal_snap"]=True
 cfg["cycle"]["retained_peak_rf2_kN"]=None
 cfg["coarse_donor"]["deck_rel"]=spec["base"]; cfg["coarse_donor"]["job_base"]=spec["job_base"]
 cfg["coarse_donor"]["fresh_start_step0"]={
  "enabled":True,"initial_coarse_deck_rel":spec["base"],
  "disc_center_xy_mm":[float(geom.get("notch_root_x_mm",geom["slit_a0"])),float(geom["slit_y"])],
  "disc_radius_l0_mult":6.0,
  "annulus_holes":spec["annuli"],"annulus_width_l0_mult":0.5,"h_over_l0_limit":0.5,
  "rp_coords_mm":spec["rp"],"load_target_u2_mm":spec["load_target"],
  "quality_repair":True,"min_angle_deg":15.0,
  "policy":"Framework-generated Step-0 from initial coarse mesh only: R=6*l0 disc at geometric notch/crack tip + thin r+0.5*l0 annulus around every hole; h<=l0/2; no hand-built donor; no predefined crack path; no broad-band pre-refinement."
 }
 cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]={"note":"Fresh-start V2 validation: framework generates Step-0 from initial coarse mesh; causal max_d>=0.30 cutoff unchanged; no prior-solution donor or predefined crack path.","threshold":0.3}
 cfg["solver"]["notes"]=f"Fresh-start V2 Step-0 validation single rank serial in 64GB/168h longq; initial coarse deck {spec['base']}; framework generates R=6*l0 notch disc + thin annulus around every hole; no hand-built donor."
 dst=CFG/spec["dst"]; dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
 # framework Step-0 preview using same runtime module and initial coarse deck
 tmpdeck=OUT/f"_{cid}_step0_preview.inp"; audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/spec["base"],tmpdeck,spec["job_base"])
 parsed=sixg.parse_case1_inp_mesh(tmpdeck); assert len(parsed["nodes"])==len(nodes) and len(parsed["quads"])==len(quads) and len(parsed["tris"])==len(tris)
 tmpdeck.unlink(); audit["out_deck"]=None; audit["out_deck_sha256"]=None
 (OUT/f"{spec['image_prefix']}_STEP0_AUDIT.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
 # images: separate mesh-only and damage-only, virgin d=0
 conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in c] for c in conns]; edges=set()
 for c in quads.values():
  for k in range(4):
   a,b=c[k],c[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for c in tris.values():
  for k in range(3):
   a,b=c[k],c[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 tx,ty=audit["disc_center_xy_mm"]; R=audit["disc_radius_mm"]; x0,x1,y0,y1=spec["rp"] if False else geom["plate_bounds"]
 imgs={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(16.5,9.6),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,f"Case {cid[-1]} V2 aligned d>=0.30 FRESH START — Step-0 framework refinement: {kind.replace('_',' ')}",ha="center",va="center",fontsize=19,fontweight="bold")
  fig.text(0.5,0.92,f"Initial coarse mesh {audit['base_nphys']:,} elems → Step-0 refined {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · d=0 pristine",ha="center",va="center",fontsize=11.5,color="#333333")
  fig.text(0.5,0.892,f"R=6*l0={R:.4g} mm disc at notch tip ({tx:g},{ty:g}) · {audit['disc_elems']:,} disc elems · {len(spec['annuli'])} hole annuli r+0.5*l0 · {audit['annulus_elems']:,} annulus elems · h<=l0/2={0.5*l0:.4g} mm · no path/broad-band",ha="center",va="center",fontsize=10,color="#333333")
  ax=fig.add_axes([0.33,0.07,0.34,0.78]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=11); ax.set_ylabel("y (mm)",fontsize=11); ax.tick_params(labelsize=9)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False))
   for h in spec["annuli"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],fill=False,edgecolor="#1f77b4",linewidth=1.4,ls="--",zorder=6))
   ax.add_patch(Circle((tx,ty),R,fill=False,edgecolor="#d62728",linewidth=1.8,ls="--",zorder=7)); ax.plot([tx],[ty],marker="*",color="#d62728",ms=10,zorder=8)
   ax.set_title("Initial mesh only — framework-generated Step-0 mesh",fontsize=14,pad=8); outp=OUT/f"{spec['image_prefix']}_STEP0_mesh_only.png"
  else:
   pc=PolyCollection(polys,array=np.zeros(len(polys),float),cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
   for h in spec["annuli"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],facecolor="white",edgecolor="none",zorder=6))
   ax.set_title("Initial damage only — virgin Step-0 damage d=0",fontsize=14,pad=8); cax=fig.add_axes([0.68,0.07,0.014,0.78]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=9); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=11); outp=OUT/f"{spec['image_prefix']}_STEP0_damage_only.png"
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
 rec={"config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"base_deck":spec["base"],"base_deck_sha256":sha(ROOT/spec["base"]),"initial_coarse_elems":audit["base_nphys"],"initial_coarse_nodes":audit["base_nodes"],"step0_refined_elems":audit["nphys"],"step0_refined_nodes":audit["nodes"],"q4":len(quads),"t3":len(tris),"disc_center_xy_mm":audit["disc_center_xy_mm"],"disc_radius_l0_mult":6.0,"disc_radius_mm":R,"disc_elems":audit["disc_elems"],"disc_max_h_over_l0":audit["disc_max_h_sqrt_area_over_l0"],"annulus_holes":audit["annulus_holes"],"annulus_elems":audit["annulus_elems"],"annulus_max_h_over_l0":audit["annulus_max_h_sqrt_area_over_l0"],"h_limit_over_l0":0.5,"outside_union_refined_elems_count":audit["outside_union_refined_elems_count"],"hole_checks":audit["hole_checks"],"quality_repair":audit["quality_repair"],"passes_count":len(audit["passes"]),"audit_path":str((OUT/f"{spec['image_prefix']}_STEP0_AUDIT.json").relative_to(ROOT)).replace("\\","/"),"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/")}}
 summary["cases"][cid]=rec
 print(cid,json.dumps({k:rec[k] for k in ("config_path","config_sha256","initial_coarse_elems","step0_refined_elems","q4","t3","disc_elems","disc_max_h_over_l0","annulus_elems","annulus_max_h_over_l0","outside_union_refined_elems_count","images")},indent=1))
(OUT/"V2_FRESH_STEP0_PREVIEW_20261228.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
