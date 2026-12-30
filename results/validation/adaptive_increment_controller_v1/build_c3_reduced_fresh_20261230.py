import copy,hashlib,json,math,sys
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; OUT=HERE/"C3_REDUCED_FRESH_STEP0_PREVIEW_20261230"; OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(ROOT/"results/validation/cross_benchmark_resolution_v2")); import autonomous_driver_v1 as core, fresh_start_step0 as fs0, build_autodrv_stageb_packages as stageb, audit_p0_c1_donor_v4_six_gates as sixg
VERSION="CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030_PB_LOCAL_PATCH_COMPLETE_REDUCED"; TPL=CFG/"CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V2_D030_PB_LOCAL_PATCH_COMPLETE.json"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
src=json.loads((CFG/"case3_consolidated_v2_d030_fresh_r1.json").read_text(encoding="utf-8")); cfg=copy.deepcopy(src); geom=cfg["geometry"]; l0=float(cfg["l0_mm"])
cfg["title"]="CASE3 V2 d>=0.30 REDUCED-REFINEMENT fresh-start Step-0 validation R1 (strict incident audit + boundary band + tip-boundary exemption; adaptive advance disabled)"; cfg["status"]="CONFIGURED_V2_D030_PB_LPC_REDUCED_FRESH_START_R1"; cfg["variant"]="CASE3_V2_D030_PB_LPC_REDUCED_FRESH_R1"; cfg["framework_version"]=VERSION; cfg["framework_template"]=str(TPL.relative_to(ROOT)).replace("\\","/")
cfg["coverage_guard"]["damage_threshold"]=0.30; cfg["coverage_guard"]["band_include_damage_threshold"]=0.30; cfg["coverage_guard"]["hotspot_damage_threshold"]=0.30; cfg["coverage_guard"]["refined_h_over_l0"]=0.5; cfg["coverage_guard"]["tip_margin_l0"]=2.0; cfg["coverage_guard"]["max_coarse_ahead_enlargements"]=8
cfg["coverage_guard"]["local_patch"]={"enabled":True,"max_local_patches":4,"radius_l0_mult":1.0,"directional_ahead_l0_mult":4.0}
cfg["coverage_guard"]["tip_boundary_exemption_enabled"]=True; cfg["coverage_guard"]["tip_boundary_exemption_tol_mm"]=1e-5
cfg["coverage_guard"]["notes"]=(cfg["coverage_guard"].get("notes") or "")+" | REDUCED generic framework: exact local patch radius1*l0 merge/no truncation/pending0; strict incident audit at all d>=0.30 core/boundary nodes h<=l0/2; boundary-aware narrow final band within8*l0; verified tip-boundary path-ahead exemption only (damage strict); adaptive advance disabled initially per HND067/068."
cfg["path_ahead_guard"]={"enabled":True,"max_ahead_mm":36.0*l0,"max_tip_jump_mm":24.0*l0,"max_tip_regression_mm":2.0*l0,"tip_definition":"primary_component_containing_donor_tip_max_x_d_ge_0p5"}
rb=cfg["cycle"]["rollback"]; rb["resume_from_accepted_cycle"]=None; rb["restart_last_accepted_on_resume"]=False; rb["resume_after_terminal_snap"]=True; cfg["cycle"]["retained_peak_rf2_kN"]=None; cfg["cycle"]["iteration_cap"]=100; cfg["cycle"]["max_cycles"]=80
cfg["cycle"]["adaptive_advance"]={"enabled":False,"rapid_tip_growth_l0_mult":4.0,"rapid_hotspot_growth_nodes":100,"advance_factor":0.5,"min_advance_mm":0.00625,"reason":"Disabled initially per HND067/HND068 to isolate strict incident audit + boundary band + tip-boundary exemption during fresh reduced Case3 validation."}
step0=cfg["coarse_donor"]["fresh_start_step0"]; step0["enabled"]=True; step0["disc_enabled"]=True; step0["annulus_holes"]=[{"x":float(v["x"]),"y":float(v["y"]),"r":float(v["r"])} for v in geom["voids"]]; step0["annulus_width_l0_mult"]=0.5; step0["h_over_l0_limit"]=0.5; step0["policy"]="Framework-generated Step-0 only: R=6*l0 notch disc + thin r+0.5*l0 annulus around every hole (3 holes); h<=l0/2; no hand-built donor/predefined crack path/broad-band."
cfg["coarse_donor"]["job_base"]="AUTOC3_REDUCED_FRESH_V2D030_STEP0"
cfg["cycle"]["refinement"].setdefault("red_green",{})["corridor"].update({"corridor_bounds_mode":"full_plate","corridor_x_min_mm":float(geom["plate_bounds"][0]),"corridor_x_max_mm":float(geom["plate_bounds"][1]),"corridor_y_min_mm":float(geom["plate_bounds"][2]),"corridor_y_max_mm":float(geom["plate_bounds"][3])})
cfg["cycle"]["refinement"]["multi_hotspot"]={"enabled":False,"notes":"Separate hotspots handled by reduced_refinement local zones; no connecting broad band."}
cfg["cycle"]["refinement"]["final_stage_band"]={"enabled":False,"notes":"Replaced by generic boundary-aware narrow final band when hotspot/tip within8*l0 of any plate boundary; no hard-coded rectangle/path."}
cfg["cycle"]["refinement"]["reduced_refinement"]={
  "enabled":True,"policy":"direction_graded_narrow_wake_thin_annulus_separate_hotspots",
  "directional":{"ahead_l0_mult":4.0,"lateral_l0_mult":2.0,"behind_l0_mult":1.0,"core_h_over_l0":0.5,"core_damage_threshold":0.30},
  "graded":{"ring1_h_over_l0":1.0,"ring2_h_over_l0":2.0,"ring1_width_l0_mult":1.0,"ring2_width_l0_mult":2.0},
  "narrow_wake":{"mature_damage_threshold":0.50,"fine_margin_l0_mult":1.5,"wake_coarsening":{"enabled":False,"reason":"Offline saved Case2 snapshot geometry test could not certify solver-coupled no-healing/force/path invariance; disabled per rule; narrow-wake fine retention and graded rings retained."}},
  "thin_hole_annulus":{"width_l0_mult":0.5,"ring1_width_l0_mult":0.5,"ring2_width_l0_mult":1.0,"core_h_over_l0":0.5},
  "separate_hotspots":{"enabled":True,"connect_only_if_damage_bridges":True},
  "local_patch":{"margin_l0_mult":1.0,"merge_overlapping":True},
  "boundary_band":{"enabled":True,"trigger_l0_mult":8.0,"core_width_l0_mult":4.0,"core_h_over_l0":0.5,"ring1_width_l0_mult":2.0,"ring2_width_l0_mult":4.0,"behind_l0_mult":1.0},
  "strict_incident_audit":{"enabled":True,"damage_threshold":0.30,"require_all_incident_elems_h_over_l0":0.5,"boundary_nodes_included":True},
  "accuracy_safeguards":{"d_coverage_core":0.30,"path_ahead_guard":True,"h_core_l0_half":0.5,"no_healing":True,"force_hold_documented_snap":True,"severance_terminal_rf_fraction":0.05,"no_hardcoded_path":True,"step0_r6_disc_thin_hole_annuli":True}
}
cfg["solver"]["notes"]="Fresh Case3 reduced refinement single rank serial 64GB/168h; initial coarse deck with framework-generated R=6*l0 notch disc + thin r+0.5*l0 annulus around all 3 holes; strict incident audit + boundary-aware narrow band + verified tip-boundary path-ahead exemption; adaptive advance disabled; no hand-built donor/path."
dst=CFG/"case3_consolidated_v2_d030_reduced_fresh_r1.json"; dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n"); loaded=core.load_case_config(path=dst); core.validate_case_config(loaded); assert loaded["coarse_donor"]["fresh_start_step0"]["enabled"] is True and loaded["cycle"]["rollback"]["resume_from_accepted_cycle"] is None
base_rel=loaded["coarse_donor"]["fresh_start_step0"]["initial_coarse_deck_rel"]; tmpdeck=OUT/"_c3_reduced_step0_preview.inp"; audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/base_rel,tmpdeck,"AUTOC3_REDUCED_FRESH_V2D030_STEP0"); parsed=sixg.parse_case1_inp_mesh(tmpdeck); assert len(parsed["nodes"])==len(nodes) and len(parsed["quads"])==len(quads) and len(parsed["tris"])==len(tris)
# zone classification
l0=float(loaded["l0_mm"]); hlim=0.5*l0; anns=loaded["coarse_donor"]["fresh_start_step0"]["annulus_holes"]; disc_c=audit["disc_center_xy_mm"]; R=audit["disc_radius_mm"]
def em(c):
 pts=[nodes[n] for n in c]; m=len(pts); a=abs(sum(pts[i][0]*pts[(i+1)%m][1]-pts[(i+1)%m][0]*pts[i][1] for i in range(m)))/2; return math.sqrt(a),sum(p[0] for p in pts)/m,sum(p[1] for p in pts)/m
disc_set=set(); ann_set=set()
for e,c in list(quads.items())+list(tris.items()):
 h,cx,cy=em(c); in_d=any(math.hypot(nodes[n][0]-disc_c[0],nodes[n][1]-disc_c[1])<=R+1e-12 for n in c)
 in_a=False
 for p in anns:
  if any(abs(math.hypot(nodes[n][0]-p["x"],nodes[n][1]-p["y"])-p["r"])<=2e-4 for n in c) or math.hypot(cx-p["x"],cy-p["y"])<=p["r"]+hlim: in_a=True
 if in_d: disc_set.add(e)
 if in_a: ann_set.add(e)
node_to_e={}
for e,c in list(quads.items())+list(tris.items()):
 for n in c: node_to_e.setdefault(n,set()).add(e)
union=disc_set|ann_set; trans=set()
for e in union:
 c=quads.get(e) or tris.get(e)
 for n in c:
  for e2 in node_to_e.get(n,set()):
   if e2 not in union: trans.add(e2)
outside=set(quads)|set(tris); outside-=union; outside-=trans
zcounts={"disc":len(disc_set),"annulus":len(ann_set),"transition":len(trans),"outside_coarse":len(outside),"total":len(quads)+len(tris)}
assert zcounts["disc"]==audit["disc_elems"],(zcounts["disc"],audit["disc_elems"]); assert zcounts["annulus"]==audit["annulus_elems"],(zcounts["annulus"],audit["annulus_elems"])
audit["zone_elem_counts"]=zcounts; audit["out_deck"]=None; audit["out_deck_sha256"]=None; tmpdeck.unlink(); audit_path=OUT/"C3_REDUCED_FRESH_V2D030_STEP0_AUDIT.json"; audit_path.write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
# images
conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in c] for c in conns]; edges=set()
for c in list(quads.values())+list(tris.values()):
 m=len(c)
 for k in range(m): a,b=c[k],c[(k+1)%m]; edges.add((a,b) if a<b else (b,a))
x0,x1,y0,y1=geom["plate_bounds"]; imgs={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(13.0,13.8),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig); fig.text(0.5,0.965,f"Case 3 REDUCED REFINEMENT FRESH START — Step-0 framework refinement: {kind.replace('_',' ')}",ha="center",va="center",fontsize=17,fontweight="bold")
 fig.text(0.5,0.933,f"Initial coarse {audit['base_nphys']:,} elems -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · d=0",ha="center",va="center",fontsize=10.5,color="#333333")
 fig.text(0.5,0.907,f"disc {zcounts['disc']:,} + annuli {zcounts['annulus']:,} + transition {zcounts['transition']:,} + coarse {zcounts['outside_coarse']:,} · R=6*l0 disc maxh/l0 {audit['disc_max_h_sqrt_area_over_l0']:.3f} · annuli maxh/l0 {audit['annulus_max_h_sqrt_area_over_l0']:.3f} · h<=0.5*l0",ha="center",va="center",fontsize=9.3,color="#333333")
 ax=fig.add_axes([0.22,0.075,0.45,0.80]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=11); ax.set_ylabel("y (mm)",fontsize=11); ax.tick_params(labelsize=9)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); [ax.add_patch(Circle((p["x"],p["y"]),p["r"],fill=False,edgecolor="#1f77b4",linewidth=1.4,ls="--",zorder=6)) for p in anns]; ax.add_patch(Circle((disc_c[0],disc_c[1]),R,fill=False,edgecolor="#d62728",linewidth=1.8,ls="--",zorder=7)); ax.plot([disc_c[0]],[disc_c[1]],marker="*",color="#d62728",ms=10,zorder=8); ax.set_title("Step-0 mesh only",fontsize=14,pad=8); outp=OUT/"C3_REDUCED_FRESH_V2D030_STEP0_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=np.zeros(len(polys),float),cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((p["x"],p["y"]),p["r"],facecolor="white",edgecolor="none",zorder=6)) for p in anns]; ax.set_title("Step-0 damage only (virgin d=0)",fontsize=14,pad=8); cax=fig.add_axes([0.75,0.075,0.015,0.80]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=9); cb.set_label("Phase-field damage d (inferno 0-1)",fontsize=11); outp=OUT/"C3_REDUCED_FRESH_V2D030_STEP0_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
spec={"case_id":"case3","config_name":dst.name,"out_dir":"P1_case3_singlejob_v2d030_reduced_fresh_r1_lq64_entryq","bundle_name":"AUTODRV_C3_REDUCED_FRESH_R1_BUNDLE.tar.gz","pbs_name":"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs","manifest_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq","contract_id":"AUTODRV_V1_CASE3_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1","batch_name":"M1_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1","campaign_id":"AUTODRV_V1_CASE3_V2D030_REDUCED_FRESH_R1","operation_id":"AUTODRV_V1_CASE3_SINGLEJOB_RUN_V2D030_REDUCED_FRESH_R1","purpose":"Fresh Case3 REDUCED generic framework validation from initial coarse mesh: framework-generated Step-0 R=6*l0 notch disc + thin r+0.5*l0 annuli around all3 holes; directional4/2/1 l0 core, graded h<=l0/2l0 rings, narrow mature wake+1.5l0, thin annuli rapid grade, separate hotspots, exact local patch1*l0 merge/no truncation/pending0; strict incident-element audit at all d>=0.30 core/boundary nodes h<=l0/2; boundary-aware narrow final band when hotspot/tip within8*l0 of boundary (4*l0 core/graded rings, no hardcoded path); verified tip-boundary path-ahead exemption only after boundary arrival (damage coverage strict); adaptive advance disabled; wake coarsening disabled; all accuracy safeguards unchanged.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
built=stageb.build_one(spec); od=ROOT/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/spec["out_dir"]
rec={"schema":"C3_REDUCED_FRESH_STEP0_PACKAGE_BUILD_V1","date":"2026-12-30","framework_version":VERSION,"template_path":str(TPL.relative_to(ROOT)).replace("\\","/"),"template_sha256":sha(TPL),"config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"base_deck":base_rel,"base_deck_sha256":sha(ROOT/base_rel),"initial_coarse_elems":audit["base_nphys"],"step0_refined_elems":audit["nphys"],"q4":len(quads),"t3":len(tris),"nodes":len(nodes),"disc_elems":audit["disc_elems"],"annulus_elems":audit["annulus_elems"],"transition_elems":zcounts["transition"],"outside_coarse_elems":zcounts["outside_coarse"],"zone_elem_counts":zcounts,"disc_max_h_over_l0":audit["disc_max_h_sqrt_area_over_l0"],"annulus_max_h_over_l0":audit["annulus_max_h_sqrt_area_over_l0"],"h_limit_mm":audit["h_limit_mm"],"hole_checks":audit["hole_checks"],"audit_path":str(audit_path.relative_to(ROOT)).replace("\\","/"),"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/")},"job_name":spec["job_name"],"out_dir":spec["out_dir"],"run_dir":spec["run_dir"],"manifest_path":str((od/spec["manifest_name"]).relative_to(ROOT)).replace("\\","/"),"manifest_name":spec["manifest_name"],"manifest_sha256":built["manifest_sha256"],"pbs_name":spec["pbs_name"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle_name"],"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"contract_id":spec["contract_id"],"assertion":{"pass":True,"fresh_start_resume_cycle":None,"step0_nphys":audit["nphys"],"expected_case":"case3","expected_holes":3},"boundary_fix":{"strict_incident_audit":True,"boundary_band_enabled":True,"tip_boundary_exemption_enabled":True,"adaptive_advance_enabled":False,"wake_coarsening_enabled":False}}
(HERE/"C3_REDUCED_FRESH_STEP0_PACKAGE_BUILD_20261230.json").write_text(json.dumps(rec,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:rec[k] for k in ("config_path","config_sha256","initial_coarse_elems","step0_refined_elems","disc_elems","annulus_elems","transition_elems","outside_coarse_elems","disc_max_h_over_l0","annulus_max_h_over_l0","job_name","manifest_sha256","images")},indent=2))
