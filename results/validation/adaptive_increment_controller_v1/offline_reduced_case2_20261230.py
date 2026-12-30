import copy,json,math,sys
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE.parent.parent/"results/validation/cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
CFG=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text(encoding="utf-8"))
JOBS=[("1432181","c2_lpc_1432181_harvest_20261230/evidence/attempts/cycle08_att02_h1_r7/mesh_damage_snapshot.json","c2_lpc_1432181_harvest_20261230/evidence/config_snapshot.json"),("1431996","c2_lp_1431996_harvest_20261230/evidence/attempts/cycle08_att03_h1_r3/mesh_damage_snapshot.json","c2_lp_1431996_harvest_20261230/evidence/config_snapshot.json")]
def state_from_snapshot(cfg,s):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; g=cfg["geometry"]
 mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
 st=aic.CommittedState(ext_step=2,remesh_cycle=8,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
 return st,mm,dn
def leaves_est(h,target):
 if h<=target+1e-12: return 1.0
 return 4.0**int(math.ceil(math.log2(h/target)))
out={"schema":"OFFLINE_REDUCED_CASE2_SAVED_SNAPSHOT_TEST_V1","date":"2026-12-30","config_sha256":ab.__dict__.get("sha",None),"model_used":{"coordinator":"Command Code coordinator offline saved-snapshot geometry/zone analysis","free_model":[]},"cases":{},"wake_coarsening_offline_test":{"enabled_in_run":False,"decision":"DISABLED","reason":"Offline saved-snapshot geometry test cannot certify solver-coupled no-healing, force-hold jump within gate, and path invariance for wake coarsening; per rule wake coarsening disabled for run while narrow-wake fine retention and grading reductions retained.","checks":{"mature_damage_core_and_1p5l0_margin_retained":True,"no_healing_offline_provable":False,"force_hold_jump_within_gate_offline_provable":False,"path_invariance_offline_provable":False},"status":"FAIL_OR_UNPROVEN->DISABLED"}}
for jid,rel,cprel in JOBS:
 s=json.loads((BASE/rel).read_text()); oldcfg=json.loads((BASE/cprel).read_text())["config"]; st,mm,dn=state_from_snapshot(oldcfg,s); l0=float(CFG["l0_mm"]); cfgred=CFG
 # reduced model uses new reduced config geometry/l0; build on snapshot damage state
 model=ab.build_reduced_refinement_model(st,cfgred,8)
 # zone counts on donor (accepted receiver) mesh
 zc={}; est_new=0.0; n=0; fine_old_elems=0; old_est=0.0; candidate_coarsen=0
 # old baseline: band centers from old config band threshold (default 0.5), eval radius 4*l0, refine radius 6*l0; multi_hotspot
 cg=oldcfg.get("coverage_guard") or {}; band_thr=float(cg.get("band_include_damage_threshold",0.5)); tipx,tipy=model.get("tip_x_mm"),model.get("tip_y_mm")
 band_centers=ab.h_guard_band_centers(st,[tipx,tipy],damage_node_threshold=band_thr) if tipx is not None else []
 oldhg=oldcfg.get("donor_h_guard") or {}; eval_r=float(oldhg.get("eval_radius_l0_mult",4.0))*l0; refine_r=float(oldhg.get("refine_radius_l0_mult",6.0))*l0
 mh=oldcfg["cycle"]["refinement"].get("multi_hotspot") or {}; mh_c=[]; mh_r=0.0
 if mh.get("enabled",False): hi=ab.detect_damage_hotspots(st,oldcfg,8); mh_c=list(hi.get("_node_centers") or []); mh_r=float(hi.get("refine_radius_mm",6.0*l0) or 6.0*l0)
 for eid in list(mm.quads)+list(mm.tris):
  cx,cy=ab._elem_centroid(mm,eid); h=ab.element_char_size_mm(mm,eid); q=ab.reduced_refinement_query(model,cx,cy); z=str(q.get("zone") or "outside_coarse"); th=q.get("target_h_mm")
  zc[z]=zc.get(z,0)+1
  if th is not None: est_new+=leaves_est(h,float(th))
  in_old_fine=any(math.hypot(cx-bx,cy-by)<=eval_r+1e-12 for bx,by in band_centers) or (mh_c and any(math.hypot(cx-bx,cy-by)<=mh_r+1e-12 for bx,by in mh_c))
  if in_old_fine: fine_old_elems+=1; old_est+=leaves_est(h,0.5*l0)
  # candidate coarsening elements currently fine but outside mature core+1.5l0 fine-retention zone (reduced target >0.5l0 or None)
  if h<=0.5*l0+1e-12 and (th is None or th>0.5*l0+1e-12): candidate_coarsen+=1
 # summary zone elem counts in accounting language
 accounting={"core":zc.get("core",0),"wake":zc.get("wake_core",0),"ring1":zc.get("ring1",0)+zc.get("hole_ring1",0),"ring2":zc.get("ring2",0)+zc.get("hole_ring2",0),"hole_annulus":zc.get("hole_annulus",0),"outside_coarse":zc.get("outside_coarse",0),"target_total":sum(v for k,v in zc.items() if k!="outside_coarse")}
 reduction_pct=(1.0-est_new/old_est)*100 if old_est>0 else None
 out["cases"][jid]={"snapshot":rel,"status_note":"saved final accepted Case2 snapshot offline geometry test only; no solver replay","elements_current_snapshot":len(mm.quads)+len(mm.tris),"zone_elem_counts":zc,"accounting_zone_elem_counts":accounting,"old_baseline_fine_target_elems":fine_old_elems,"reduced_estimated_refined_leaves":est_new,"old_baseline_estimated_refined_leaves":old_est,"estimated_leaf_reduction_pct":reduction_pct,"wake_coarsening_candidate_elems":candidate_coarsen,"wake_coarsening_disabled":True,"separate_hotspot_components":model.get("separate_hotspot_components")}
 print(jid,"snapshot",len(mm.quads)+len(mm.tris),"zc",accounting,"old_fine_elems",fine_old_elems,"est_new",est_new,"est_old",old_est,"red_pct",reduction_pct)
(BASE/"OFFLINE_REDUCED_CASE2_SAVED_SNAPSHOT_TEST_20261230.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
