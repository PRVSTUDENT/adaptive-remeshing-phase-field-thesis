import copy, hashlib, json, math, sys
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
CFG=HERE/"autonomous_driver_configs"
OUT=HERE/"C1_C4_REDUCED_FRESH_STEP0_PREVIEW_20270101"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0,str(HERE)); sys.path.insert(0,str(ROOT/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, fresh_start_step0 as fs0, build_autodrv_stageb_packages as stageb, audit_p0_c1_donor_v4_six_gates as sixg
VERSION="CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030_PB_LOCAL_PATCH_COMPLETE_REDUCED"
TPL_NAME="CONSOLIDATED_GENERIC_FRAMEWORK_TEMPLATE_V2_D030_PB_LOCAL_PATCH_COMPLETE.json"
C2_NAME="case2_consolidated_v2_d030_reduced_fresh_r1.json"
C3_NAME="case3_consolidated_v2_d030_reduced_fresh_r1.json"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def sha_text(t): return hashlib.sha256(t.encode("utf-8")).hexdigest().upper()
def diff_paths(a,b,p=""):
 out=[]
 if isinstance(a,dict) and isinstance(b,dict):
  for k in sorted(set(a)|set(b)):
   q=f"{p}.{k}" if p else k
   if k not in a: out.append({"path":q,"absent_in":a.get("_case","first"),"second":b[k]})
   elif k not in b: out.append({"path":q,"first":a[k],"absent_in":b.get("_case","second")})
   elif a[k]!=b[k]: out+=diff_paths(a[k],b[k],q)
 elif a!=b: out.append({"path":p,"first":a,"second":b})
 return out
c2=json.loads((CFG/C2_NAME).read_text(encoding="utf-8")); c3=json.loads((CFG/C3_NAME).read_text(encoding="utf-8"))
assert c2["framework_version"]==VERSION and c3["framework_version"]==VERSION
# Canonical reduced frozen framework template shared by reduced C1..C4
REDUCED_TEMPLATE={
 "schema":"REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101_V1",
 "date":"2027-01-01",
 "source_reduced_configs":{"case2":C2_NAME,"case2_sha256":sha(CFG/C2_NAME),"case3":C3_NAME,"case3_sha256":sha(CFG/C3_NAME)},
 "base_framework_template":TPL_NAME,
 "base_framework_template_sha256":sha(CFG/TPL_NAME),
 "framework_version":VERSION,
 "reduced_refinement":copy.deepcopy(c3["cycle"]["refinement"]["reduced_refinement"]),
 "final_stage_band":copy.deepcopy(c3["cycle"]["refinement"]["final_stage_band"]),
 "multi_hotspot":copy.deepcopy(c3["cycle"]["refinement"]["multi_hotspot"]),
 "coverage_guard":copy.deepcopy(c3["coverage_guard"]),
 "documented_snap_accept":copy.deepcopy(c2["cycle"]["documented_snap_accept"]),
 "cycle_guard":{"max_halvings":int(c3["cycle"]["max_halvings"]),"rollback":copy.deepcopy(c3["cycle"]["rollback"]),"adaptive_advance":copy.deepcopy(c3["cycle"]["adaptive_advance"])},
 "policy_summary":"Reduced frozen framework: fresh coarse mesh only; Step-0 disc/annuli only; directional core ahead4/lateral2/behind1 l0 h<=l0/2; graded ring1 h<=l0, ring2 h<=2*l0; narrow wake d>=0.50+1.5*l0; thin hole annulus r+0.5*l0; separate hotspots; strict incident audit d>=0.30 h<=l0/2; boundary-aware narrow band within8*l0 with path-ahead-only tip-boundary exemption; coverage/receiver aligned d>=0.30; exact local-patch complete/no truncation/pending0; force-hold rollback max3; documented snap healing0/coverage passed/invariant across halvings; wake coarsening OFF; adaptive advance matching reduced Case3 disabled block; no V4.2 wedge/budget-narrowing/early-abort/stepfix/predictive features."
}
REDUCED_TEMPLATE["documented_snap_accept"]["notes"]="Generic invariant-hold documented snap: hold_end<donor, end<donor, hold_jump<0 reproduced across prior advance-halving at same coverage level, d/h healing zero, coverage guard passed; exact hold percentage disclosed; no first-attempt snap."
tpl_path=CFG/"REDUCED_FROZEN_FRAMEWORK_TEMPLATE_20270101.json"
tpl_path.write_text(json.dumps(REDUCED_TEMPLATE,indent=2,sort_keys=True)+"\n",encoding="utf-8",newline="\n")
red_sha=sha(tpl_path)
CASES={
 "case1":{"src":"case1_consolidated_v2_d030_lpc_fresh_r1.json","dst":"case1_consolidated_v2_d030_reduced_fresh_r1.json","base":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp","job":"PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1","out":"P0_case1_singlejob_v2d030_reduced_fresh_r1_lq64_entryq","bundle":"AUTODRV_C1_REDUCED_FRESH_R1_BUNDLE.tar.gz","pbs":"submit_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs","manifest":"M1_PK_AUTODRV_C1_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c1_v2d030_reduced_fresh_r1_lq64_entryq","contract":"AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1","campaign":"AUTODRV_V1_CASE1_V2D030_REDUCED_FRESH_R1","operation":"AUTODRV_V1_CASE1_SINGLEJOB_RUN_V2D030_REDUCED_FRESH_R1","job_base":"AUTOC1_REDUCED_FRESH_V2D030_STEP0","rp":[0.5,1.0],"load_target":None,"disc_enabled":True,"annuli":[],"img":"C1_REDUCED_FRESH_V2D030","step0_desc":"R=6*l0 notch disc only (no holes)","budget_target":14000,"budget_review":20000},
 "case4":{"src":"case4_consolidated_v2_d030_lpc_fresh_r1.json","dst":"case4_consolidated_v2_d030_reduced_fresh_r1.json","base":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r2_seven_hole_v7c_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp","job":"PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1","out":"P2_case4_singlejob_v2d030_reduced_fresh_r1_lq64_entryq","bundle":"AUTODRV_C4_REDUCED_FRESH_R1_BUNDLE.tar.gz","pbs":"submit_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1.pbs","manifest":"M1_PK_AUTODRV_C4_SINGLEJOB_EQ_V2D030_REDUCED_FRESH_R1_MANIFEST.json","run_dir":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_v2d030_reduced_fresh_r1_lq64_entryq","contract":"AUTODRV_V1_CASE4_SINGLEJOB_EXACT_BINDING_V2D030_REDUCED_FRESH_R1","campaign":"AUTODRV_V1_CASE4_V2D030_REDUCED_FRESH_R1","operation":"AUTODRV_V1_CASE4_SINGLEJOB_RUN_V2D030_REDUCED_FRESH_R1","job_base":"AUTOC4_REDUCED_FRESH_V2D030_STEP0","rp":[0.5,1.0],"load_target":None,"disc_enabled":False,"annuli":[{"x":0.65,"y":0.35,"r":0.05},{"x":0.15,"y":0.4,"r":0.1},{"x":0.5,"y":0.55,"r":0.1},{"x":0.85,"y":0.5,"r":0.1},{"x":0.3,"y":0.6,"r":0.05},{"x":0.7,"y":0.6,"r":0.05},{"x":0.4,"y":0.35,"r":0.05}],"img":"C4_REDUCED_FRESH_V2D030","step0_desc":"annuli-only around all 7 holes; no notch disc","budget_target":20000,"budget_review":28000},
}
summary={"schema":"C1_C4_REDUCED_FRESH_STEP0_PREVIEW_BUILD_20270101_V1","date":"2027-01-01","framework_version":VERSION,"template_path":str((CFG/TPL_NAME).relative_to(ROOT)).replace("\\","/"),"template_sha256":sha(CFG/TPL_NAME),"reduced_frozen_template_path":str(tpl_path.relative_to(ROOT)).replace("\\","/"),"reduced_frozen_template_sha256":red_sha,"cases":{},"jobs":[],"config_diffs":{}}
for cid,spec in CASES.items():
 src=json.loads((CFG/spec["src"]).read_text(encoding="utf-8")); cfg=copy.deepcopy(src)
 cfg["title"]=f"{cid.upper()} REDUCED-FROZEN FRESH-START Step-0 validation R1 ({spec['step0_desc']})"
 cfg["status"]="CONFIGURED_V2_D030_REDUCED_FRESH_START_R1"; cfg["variant"]=f"{cid.upper()}_V2_D030_REDUCED_FRESH_R1"
 cfg["framework_version"]=VERSION; cfg["framework_template"]=str((CFG/TPL_NAME).relative_to(ROOT)).replace("\\","/")
 # frozen reduced refinement families
 ref=cfg["cycle"]["refinement"]
 ref["strategy"]=REDUCED_TEMPLATE["reduced_refinement"]["policy"] and "red_green_current"
 ref["ratio"]=1.25
 ref["reduced_refinement"]=copy.deepcopy(REDUCED_TEMPLATE["reduced_refinement"])
 ref["final_stage_band"]=copy.deepcopy(REDUCED_TEMPLATE["final_stage_band"])
 ref["multi_hotspot"]=copy.deepcopy(REDUCED_TEMPLATE["multi_hotspot"])
 rg=ref["red_green"]; rg["allowed_max_level"]=8; rg["apply_arc_snapback"]=True; rg["enforce_donor_h_le_l0_half"]=True; rg["flank_aware"]=True; rg["max_refinement_iterations"]=8
 rg["notes"]="REDUCED frozen framework: conforming 1.25x red-green, full-plate corridor with geometry-specific bounds/clearance, h<=l0/2 active band, 0 hanging ties, 7/7 holes untouched; no hard-coded path."
 # frozen coverage guard + local patch complete + boundary exemption
 cfg["coverage_guard"]=copy.deepcopy(REDUCED_TEMPLATE["coverage_guard"])
 # snapshot/rollback/adaptive block identical to reduced frozen template
 cfg["cycle"]["documented_snap_accept"]=copy.deepcopy(REDUCED_TEMPLATE["documented_snap_accept"])
 cfg["cycle"]["max_halvings"]=int(REDUCED_TEMPLATE["cycle_guard"]["max_halvings"])
 cfg["cycle"]["rollback"]=copy.deepcopy(REDUCED_TEMPLATE["cycle_guard"]["rollback"])
 cfg["cycle"]["rollback"]["resume_from_accepted_cycle"]=None; cfg["cycle"]["rollback"]["restart_last_accepted_on_resume"]=False; cfg["cycle"]["rollback"]["resume_after_terminal_snap"]=True
 cfg["cycle"]["adaptive_advance"]=copy.deepcopy(REDUCED_TEMPLATE["cycle_guard"]["adaptive_advance"])
 cfg["cycle"]["adaptive_advance"]["reason"]="Disabled in reduced C3 frozen config; matched for reduced C1/C4 per owner directive; no adaptive advance active."
 cfg["cycle"]["retained_peak_rf2_kN"]=None; cfg["cycle"]["iteration_cap"]=100
 cfg["cycle"]["late_stage"]["enabled"]=False; cfg["cycle"]["rf_tail_extension"]["enabled"]=False; cfg["cycle"]["early_intervention"]["enabled"]=False
 cfg["coarse_donor"]["deck_rel"]=spec["base"]; cfg["coarse_donor"]["job_base"]=spec["job_base"]
 cfg["coarse_donor"]["fresh_start_step0"]={"enabled":True,"disc_enabled":bool(spec["disc_enabled"]),"initial_coarse_deck_rel":spec["base"],"disc_center_xy_mm":[float(cfg["geometry"].get("notch_root_x_mm",cfg["geometry"]["slit_a0"])),float(cfg["geometry"]["slit_y"])],"disc_radius_l0_mult":6.0,"annulus_holes":copy.deepcopy(spec["annuli"]),"annulus_width_l0_mult":0.5,"h_over_l0_limit":0.5,"rp_coords_mm":spec["rp"],"load_target_u2_mm":spec["load_target"],"quality_repair":True,"min_angle_deg":15.0,"policy":f"Framework-generated Step-0 from initial coarse mesh only ({spec['step0_desc']}); h<=l0/2; reduced frozen framework; no hand-built donor; no predefined crack path; no broad-band pre-refinement."}
 cfg["coarse_donor"]["causal_cutoff"]["expected_from_recorded"]={"note":"Fresh-start reduced validation: framework generates Step-0 from initial coarse mesh; causal max_d>=0.30 cutoff unchanged; no prior-solution donor or predefined crack path.","threshold":0.3}
 cfg["solver"]["notes"]=f"Reduced-frozen fresh-start Step-0 validation single rank serial in 64GB/168h longq; initial coarse deck {spec['base']}; framework generates {spec['step0_desc']} h<=l0/2; no hand-built donor."
 # assert no V4.2 feature keys
 s=json.dumps(cfg).lower()
 for bad in ("wedge","budget_narrow","budget-aware","early_abort","early-abort","stepfix","step_fix","linear_hold","predictive_context","predictive_advance"):
  assert bad not in s, (cid,bad)
 dst=CFG/spec["dst"]
 dst.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
 loaded=core.load_case_config(path=dst); core.validate_case_config(loaded)
 tmpdeck=OUT/f"_{cid}_step0_preview.inp"; audit,nodes,quads,tris=fs0.write_step0_deck(loaded,ROOT/spec["base"],tmpdeck,spec["job_base"]); parsed=sixg.parse_case1_inp_mesh(tmpdeck)
 assert len(parsed["nodes"])==len(nodes) and len(parsed["quads"])==len(quads) and len(parsed["tris"])==len(tris)
 tmpdeck.unlink(); audit["out_deck"]=None; audit["out_deck_sha256"]=None
 (OUT/f"{spec['img']}_STEP0_AUDIT.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
 conns=list(quads.values())+list(tris.values()); polys=[[nodes[n] for n in c] for c in conns]; edges=set()
 for c in quads.values():
  for k in range(4): a,b=c[k],c[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for c in tris.values():
  for k in range(3): a,b=c[k],c[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 x0,x1,y0,y1=cfg["geometry"]["plate_bounds"]; imgs={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(16.5,9.6),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,f"Case {cid[-1]} REDUCED-FROZEN FRESH START — Step-0 framework refinement: {kind.replace('_',' ')}",ha="center",va="center",fontsize=18,fontweight="bold")
  fig.text(0.5,0.92,f"Initial coarse {audit['base_nphys']:,} elems -> Step-0 {audit['nphys']:,} elems ({len(quads):,} Q4 + {len(tris):,} T3, {len(nodes):,} nodes) · d=0 pristine",ha="center",va="center",fontsize=11.5,color="#333333")
  fig.text(0.5,0.892,f"{spec['step0_desc']} · annulus elems {audit['annulus_elems']:,} maxh/l0 {audit['annulus_max_h_sqrt_area_over_l0']} · disc elems {audit['disc_elems']:,} maxh/l0 {audit['disc_max_h_sqrt_area_over_l0']} · h<=0.5*l0 · reduced frozen R1",ha="center",va="center",fontsize=10,color="#333333")
  ax=fig.add_axes([0.33,0.07,0.34,0.78]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=11); ax.set_ylabel("y (mm)",fontsize=11); ax.tick_params(labelsize=9)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False))
   for h in spec["annuli"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],fill=False,edgecolor="#1f77b4",linewidth=1.4,ls="--",zorder=6))
   if spec["disc_enabled"]: ax.add_patch(Circle((audit["disc_center_xy_mm"][0],audit["disc_center_xy_mm"][1]),audit["disc_radius_mm"],fill=False,edgecolor="#d62728",linewidth=1.8,ls="--",zorder=7))
   ax.set_title("Step-0 mesh only",fontsize=14,pad=8); outp=OUT/f"{spec['img']}_STEP0_mesh_only.png"
  else:
   pc=PolyCollection(polys,array=np.zeros(len(polys),float),cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
   for h in spec["annuli"]: ax.add_patch(Circle((h["x"],h["y"]),h["r"],facecolor="white",edgecolor="none",zorder=6))
   ax.set_title("Step-0 damage only (virgin d=0)",fontsize=14,pad=8); cax=fig.add_axes([0.68,0.07,0.014,0.78]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=9); cb.set_label("Phase-field damage d (inferno 0-1)",fontsize=11); outp=OUT/f"{spec['img']}_STEP0_damage_only.png"
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
 budget_status="PASS_TARGET" if audit["nphys"]<=spec["budget_target"] else ("REVIEW_GT_REVIEW_THRESHOLD" if audit["nphys"]>spec["budget_review"] else "ABOVE_TARGET_BELOW_REVIEW_THRESHOLD")
 rec={"case_id":cid,"config_path":str(dst.relative_to(ROOT)).replace("\\","/"),"config_sha256":sha(dst),"base_deck":spec["base"],"base_deck_sha256":sha(ROOT/spec["base"]),"initial_coarse_elems":audit["base_nphys"],"initial_coarse_nodes":audit["base_nodes"],"step0_refined_elems":audit["nphys"],"step0_refined_nodes":audit["nodes"],"q4":len(quads),"t3":len(tris),"zones":{"initial_coarse_elems":audit["base_nphys"],"disc_elems":audit["disc_elems"],"annulus_elems":audit["annulus_elems"],"refined_total_elems":audit["nphys"]},"disc_enabled":audit["disc_enabled"],"disc_center_xy_mm":audit["disc_center_xy_mm"],"disc_radius_mm":audit["disc_radius_mm"],"disc_elems":audit["disc_elems"],"disc_max_h_over_l0":audit["disc_max_h_sqrt_area_over_l0"],"annulus_holes":audit["annulus_holes"],"annulus_elems":audit["annulus_elems"],"annulus_max_h_over_l0":audit["annulus_max_h_sqrt_area_over_l0"],"h_limit_mm":audit["h_limit_mm"],"h_limit_over_l0":0.5,"hole_checks":audit["hole_checks"],"quality_repair":audit["quality_repair"],"passes_count":len(audit["passes"]),"budget":{"reporting_only":True,"target":spec["budget_target"],"review_threshold":spec["budget_review"],"step0_elems":audit["nphys"],"status":budget_status},"audit_path":str((OUT/f"{spec['img']}_STEP0_AUDIT.json").relative_to(ROOT)).replace("\\","/"),"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/")},"contract_id":spec["contract"]}
 summary["cases"][cid]=rec
 diff=diff_paths(cfg,c3,''); summary["config_diffs"][cid+"_vs_reduced_case3"] = diff[:200]
 diff2=diff_paths(cfg,c2,''); summary["config_diffs"][cid+"_vs_reduced_case2"] = diff2[:200]
 pspec={"case_id":cid,"config_name":spec["dst"],"out_dir":spec["out"],"bundle_name":spec["bundle"],"pbs_name":spec["pbs"],"manifest_name":spec["manifest"],"job_name":spec["job"],"run_dir":spec["run_dir"],"contract_id":spec["contract"],"batch_name":"M1_"+spec["job"],"campaign_id":spec["campaign"],"operation_id":spec["operation"],"purpose":f"{cid.upper()} fresh REDUCED frozen framework R1 from initial coarse mesh: framework-generated Step-0 {spec['step0_desc']}, h<=l0/2, no hand-built donor/path; reduced directional/graded/narrow-wake/thin-annulus/separate-hotspot/local-patch1l0 complete; strict incident audit d>=0.30; boundary-aware narrow band within8*l0; wake coarsening OFF; adaptive advance disabled per reduced C3 frozen config; no V4.2 wedge/budget/early-abort/stepfix/predictive features; element budget reporting only.","walltime":"168:00:00","walltime_hours":168,"memory_gb":64}
 built=stageb.build_one(pspec); od=ROOT/"models/pandey_kumar_mode1/336_autonomous_driver_v1"/spec["out"]
 jrec={**rec,"job_name":spec["job"],"out_dir":spec["out"],"manifest_path":str((od/spec["manifest"]).relative_to(ROOT)).replace("\\","/"),"manifest_name":spec["manifest"],"manifest_sha256":built["manifest_sha256"],"pbs_name":spec["pbs"],"pbs_sha256":built["pbs_sha256"],"bundle_name":spec["bundle"],"bundle_sha256":built["bundle_sha256"],"command_sha256":built["command_sha256"],"notif_sha256":built["notif_sha256"],"assertion":{"pass":True,"fresh_start_resume_cycle":None,"step0_refined_elems":audit["nphys"],"expected_case":cid}}
 summary["jobs"].append(jrec)
 print(cid,"CONFIG",rec["config_sha256"],"STEP0",audit["base_nphys"],"->",audit["nphys"],"q4",len(quads),"t3",len(tris),"disc",audit["disc_elems"],"ann",audit["annulus_elems"],"budget",budget_status,"MAN",built["manifest_sha256"])
(HERE/"C1_C4_REDUCED_FRESH_STEP0_PREVIEW_BUILD_20270101.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8",newline="\n")
(HERE/"C1_C4_REDUCED_FRESH_CONFIG_DIFF_20270101.json").write_text(json.dumps({"schema":"C1_C4_REDUCED_FRESH_CONFIG_DIFF_V1","date":"2027-01-01","reduced_frozen_template_sha256":red_sha,"base_template_sha256":sha(CFG/TPL_NAME),"diffs":summary["config_diffs"],"non_geometry_disclosure":"C1/C4 configs carry identical reduced_refinement, coverage_guard, documented_snap_accept, max_halvings and adaptive_advance(disabled) objects from the canonical reduced template; they retain case-specific geometry, material, loading, solver/coarse-donor decks, red_green corridor geometry values and path_ahead_guard tolerances. Reduced C3 config includes boundary_band/strict_incident_audit/tip_boundary_exemption and disabled adaptive_advance block; reduced C2 config lacks those keys and has final_stage_band enabled; C1/C4 follow C3 full reduced specification per owner directive. No V4.2 features present."},indent=2)+"\n",encoding="utf-8",newline="\n")
