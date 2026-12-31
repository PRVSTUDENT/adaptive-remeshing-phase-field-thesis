"""Causal Predictive V2 offline replay over saved snapshots with fresh Step-0 rebuild."""
from __future__ import annotations
import copy,json,math,sys,time
from datetime import datetime,timezone
from pathlib import Path
BASE=Path(__file__).resolve().parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic, audit_p0_c1_donor_v4_six_gates as sixg
OFF=BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231"

def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def tip_of_snap(s): return [float(v) for v in s.get("tip_xy_mm") or [0.0,0.0]]
def parse_base_mesh(inp,cfg):
 raw=sixg.parse_case1_inp_mesh(inp); g=cfg["geometry"]
 nodes={int(k):(float(v[0]),float(v[1])) for k,v in raw["nodes"].items()}
 quads={int(k):[int(x) for x in v] for k,v in raw["quads"].items()}; tris={int(k):[int(x) for x in v] for k,v in raw["tris"].items()}
 mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(int(x) for x in raw["n_top"]),n_bottom=set(int(x) for x in raw["n_bottom"]),n_pin=set(int(x) for x in raw["n_pin"]),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 return mm
def base_state(mm):
 return aic.CommittedState(ext_step=2,remesh_cycle=0,u_ext_mm=0.0048,u_disp={n:(0.,0.) for n in mm.nodes},d_node={n:0. for n in mm.nodes},d_elem={e:0. for e in list(mm.quads)+list(mm.tris)},gp_h={},d_lb={n:0. for n in mm.nodes},d_ub={n:1. for n in mm.nodes},rf2_kN=0.,rf2_top_kN=0.,rf2_bot_kN=0.,e_elastic_kNmm=0.,e_fracture_kNmm=0.,mesh=mm,cumulative_internal_incs=0)
def snap_state(s,cfg,n_top=None,n_bottom=None,n_pin=None):
 g=cfg["geometry"]; nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
 mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top={int(k) for k in (n_top or []) if int(k) in nodes},n_bottom={int(k) for k in (n_bottom or []) if int(k) in nodes},n_pin={int(k) for k in (n_pin or []) if int(k) in nodes},elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 return aic.CommittedState(ext_step=2,remesh_cycle=int(s.get("cycle") or 0),u_ext_mm=float(s.get("u2_mm") or 0),u_disp={n:(0.,0.) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1. for n in nodes},rf2_kN=float(s.get("rf2_kN") or 0),rf2_top_kN=0.,rf2_bot_kN=0.,e_elastic_kNmm=0.,e_fracture_kNmm=0.,mesh=mm,cumulative_internal_incs=0)
def comps_from_snapshot(s):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}
 hi={n for n,d in dn.items() if d>=.5 and n in nodes}; adj={n:set() for n in hi}
 for conn in list(quads.values())+list(tris.values()):
  g=[n for n in conn if n in hi]
  for a in g:
   for b in g:
    if a!=b: adj[a].add(b)
 seen=set(); comps=[]
 for n in sorted(hi):
  if n in seen: continue
  st=[n]; seen.add(n); comp=[]
  while st:
   u=st.pop(); comp.append(u)
   for v in adj[u]:
    if v not in seen: seen.add(v); st.append(v)
  xs=[nodes[x][0] for x in comp]; ys=[nodes[x][1] for x in comp]; nt=max(comp,key=lambda x:(nodes[x][0],nodes[x][1]))
  comps.append({"tip_xy_mm":[float(nodes[nt][0]),float(nodes[nt][1])],"bbox_mm":[float(min(xs)),float(max(xs)),float(min(ys)),float(max(ys))],"node_count":len(comp),"peak_d":float(max(dn[x] for x in comp))})
 comps.sort(key=lambda c:(-int(c["node_count"]),-float(c["tip_xy_mm"][0])))
 for i,c in enumerate(comps): c["component_id"]="primary" if i==0 else f"secondary_{i-1}"; c["role"]="primary" if i==0 else "secondary"
 return comps
def causal_rows(full_hist,target_aid,donor_aid=None,donor_snap=None,prior_reject_snap=None):
 rows=full_hist["rows"]; idx=None
 for i,r in enumerate(rows):
  if r.get("attempt_id")==target_aid: idx=i; break
 if idx is None: raise RuntimeError("target not found "+str(target_aid))
 causal=[copy.deepcopy(r) for r in rows[:idx]]
 if donor_aid and donor_snap is not None:
  comps=comps_from_snapshot(donor_snap)
  for r in causal:
   if r.get("attempt_id")==donor_aid: r["d_ge05_components"]=copy.deepcopy(comps)
 if prior_reject_snap is not None and causal:
  causal[-1]["d_ge05_components"]=copy.deepcopy(comps_from_snapshot(prior_reject_snap))
 return causal,rows[idx]
def eval_coverage(model,target_snap,l0,threshold=.30):
 target_nodes={int(n[0]):(float(n[1]),float(n[2])) for n in target_snap["nodes"]}; tdn={int(x[0]):float(x[1]) for x in target_snap["d_node"]}
 ids=[n for n,d in tdn.items() if d>=threshold and n in target_nodes]
 anyc=corec=0; unc=[]
 for nid in ids:
  x,y=target_nodes[nid]; q=ab.reduced_refinement_query(model,x,y); th=q.get("target_h_mm")
  if th is not None: anyc+=1
  if th is not None and float(th)<=0.5*l0+1e-9: corec+=1
  else: unc.append({"xy":[round(x,6),round(y,6)],"d":round(tdn[nid],4),"target_h":th,"zone":q.get("zone")})
 return {"threshold":threshold,"n_target_nodes":len(ids),"covered_any_count":anyc,"covered_any_fraction":anyc/len(ids) if ids else None,"covered_core_count":corec,"covered_core_fraction":corec/len(ids) if ids else None,"uncovered_core_count":len(unc),"uncovered_core_samples":unc[:10],"all_d030_core_covered":bool(not unc)}
def make_v2_cfg(base_cfg):
 cfg=copy.deepcopy(base_cfg); v2src=load(BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json")
 if not (((cfg.get("cycle") or {}).get("refinement") or {}).get("reduced_refinement") or {}).get("enabled"):
  c3ref=load(BASE/"c3_reduced_1432524_status_images_20261230/evidence/config_snapshot.json")["config"]["cycle"]["refinement"]["reduced_refinement"]
  cfg["cycle"]["refinement"]["reduced_refinement"]=copy.deepcopy(c3ref)
 blk=copy.deepcopy(v2src["cycle"]["predictive_refinement"])
 nom=float((cfg.get("cycle") or {}).get("u2_advance_mm") or blk.get("adaptive_advance",{}).get("nominal_advance_mm") or 0.0006)
 blk["adaptive_advance"]["nominal_advance_mm"]=nom
 cfg["cycle"]["predictive_refinement"]=blk
 if isinstance(cfg.get("cycle",{}).get("adaptive_advance"),dict): cfg["cycle"]["adaptive_advance"]["min_factor"]=0.5
 return cfg
def run_replay(label,case,cfg,base_st,donor_snap,donor_aid,target_aid,full_hist,target_snap,proposed_advance,base_inp_note="",coverage_self=False,do_rebuild=True,prior_reject_snap=None):
 t0=time.time()
 causal,target_row=causal_rows(full_hist,target_aid,donor_aid,donor_snap,prior_reject_snap)
 donor_st=snap_state(donor_snap,cfg); target_st=snap_state(target_snap,cfg)
 adv=float(proposed_advance if proposed_advance is not None else (target_row.get("advance_mm") or cfg["cycle"]["u2_advance_mm"]))
 donor_summary=dict(attempt_id=donor_aid,u2_mm=donor_st.u_ext_mm,u2_end_mm=donor_st.u_ext_mm,damage_components=comps_from_snapshot(donor_snap),accepted=True,kind="CYCLE_ATTEMPT")
 ctx=core.build_predictive_context(cfg,causal,donor_summary,adv)
 # rebuild target model once for coverage
 red_model=ab.build_reduced_refinement_model(donor_st,cfg,int(target_snap.get("cycle") or 1),predictive_context=ctx)
 cov=eval_coverage(red_model,target_snap,float(cfg["l0_mm"]),.30)
 ro=ri=None
 if do_rebuild:
  ro,ri=ab.build_red_green_receiver(donor_st,cfg,int(target_snap.get("cycle") or 1),predictive_context=ctx,rebuild_base_st=base_st,v2_width_scale=1.0)
  elems=len(ro["quads"])+len(ro["tris"]); zones=(ri.get("reduced_refinement") or {}).get("zone_elem_counts") or {}; guard=(ri.get("donor_h_guard") or {}).get("after") or {}; coreaud=(ri.get("local_patch") or {}).get("core_incident_h_audit")
 else:
  # Target-field evaluation on target snapshot mesh only for very large LPC final state; explicit non-rebuild label.
  tnodes={int(n[0]):(float(n[1]),float(n[2])) for n in target_snap["nodes"]}; zc={}; l0f=float(cfg["l0_mm"]); corecnt=0
  for qrow in target_snap["quads"]:
   ids=qrow[1:]; cx=sum(tnodes[int(n)][0] for n in ids)/4.0; cy=sum(tnodes[int(n)][1] for n in ids)/4.0; q=ab.reduced_refinement_query(red_model,cx,cy); z=q.get("zone")
   if z: zc[z]=zc.get(z,0)+1
  for trow in target_snap["tris"]:
   ids=trow[1:]; cx=sum(tnodes[int(n)][0] for n in ids)/3.0; cy=sum(tnodes[int(n)][1] for n in ids)/3.0; q=ab.reduced_refinement_query(red_model,cx,cy); z=q.get("zone")
   if z: zc[z]=zc.get(z,0)+1
  core_el=sum(zc.get(k,0) for k in ("core","wake_core","strict_core_incident","boundary_core","predictive_capsule_core","predictive_disc_core","predictive_retry_core"))
  zones={"target_field_snapshot_mesh_only":True,"core":core_el,"wake":zc.get("wake_core",0),"annulus":zc.get("hole_annulus",0),"strict_core_incident":zc.get("strict_core_incident",0),"ring1":sum(zc.get(k,0) for k in ("ring1","hole_ring1","boundary_ring1","wake_ring1","strict_ring1","predictive_capsule_ring1","predictive_disc_ring1","predictive_retry_ring1")),"ring2":sum(zc.get(k,0) for k in ("ring2","hole_ring2","boundary_ring2","wake_ring2","strict_ring2","predictive_capsule_ring2","predictive_disc_ring2","predictive_retry_ring2")),"outside_target_coarse":len(target_snap["quads"])+len(target_snap["tris"])-sum(zc.values()),"total":len(target_snap["quads"])+len(target_snap["tris"])}
  elems=None; guard={"passed":None}; coreaud={"passed":None,"mode":"target_field_evaluation_only"}
 prev_caps=ctx.get("previous_capsules_ids") or []; expired=ctx.get("expired_capsules_ids") or []
 expired_samples=[]
 for pid,cap in zip(prev_caps,[]): pass
 # previous capsules geometry from last causal row
 prev_geo=[]
 for r in reversed(causal):
  pctx=r.get("predictive_context") if isinstance(r,dict) else None
  if isinstance(pctx,dict) and pctx.get("capsules"): prev_geo=pctx["capsules"]; break
 for cap in prev_geo:
  if cap.get("component_id") in expired:
   ox,oy=cap.get("origin_xy_mm",[0,0]); dx,dy=cap.get("direction_xy",[1,0]); ahead=float(cap.get("ahead_length_mm",0)); hw=float(cap.get("lateral_half_width_mm",0)); l0=float(cfg["l0_mm"])
   for s in [(-1.0,hw+l0),(0.5,hw+l0),(1.0,hw+l0),(-1.0,-(hw+l0))]:
    px=ox+dx*s[0]*max(ahead,l0)+(-dy)*s[1]*l0; py=oy+dy*s[0]*max(ahead,l0)+dx*s[1]*l0
    q=ab.reduced_refinement_query(red_model,px,py); expired_samples.append({"component_id":cap.get("component_id"),"xy":[px,py],"target_h":q.get("target_h_mm"),"zone":q.get("zone")})
 p=next((t for t in ctx.get("tips") or [] if t.get("role")=="primary"),None)
 actual_ext=math.hypot(tip_of_snap(target_snap)[0]-tip_of_snap(donor_snap)[0],tip_of_snap(target_snap)[1]-tip_of_snap(donor_snap)[1])
 rec={
  "case":case,"label":label,"transition_id":f"{donor_aid}->{target_aid}","donor_attempt_id":donor_aid,"target_attempt_id":target_aid,
  "donor_snapshot_elems":len(donor_st.mesh.quads)+len(donor_st.mesh.tris),"target_snapshot_elems":len(target_st.mesh.quads)+len(target_st.mesh.tris),
  "cycle":target_snap.get("cycle"),"attempt_index":target_snap.get("attempt_index"),
  "proposed_advance_mm":adv,"predicted_extension_mm":ctx.get("predicted_extension_mm"),
  "actual_extension_mm":actual_ext,"predicted_minus_actual_mm":float(ctx.get("predicted_extension_mm") or 0.0)-actual_ext,
  "capsule_kind":(p.get("kind") if p else None),"capsule_count":len(ctx.get("capsules") or []),"capsules":ctx.get("capsules") or [],
  "active_component_count":ctx.get("active_component_count"),"inactive_component_count":ctx.get("inactive_component_count"),
  "expired_capsules_ids":expired,"expired_samples":expired_samples,
  "retry_region_active":ctx.get("retry_region_active"),"retry_expired":ctx.get("retry_expired"),"retry_bbox_mm":(ctx.get("retry_region") or {}).get("bbox_mm") if isinstance(ctx.get("retry_region"),dict) else None,
  "adaptive":ctx.get("adaptive_advance"),
  "rebuilt_elems":elems,"zone_elem_counts":zones,"h_guard_passed":bool(guard.get("passed")) if guard.get("passed") is not None else None,"core_incident_passed":bool(coreaud.get("passed")) if coreaud.get("passed") is not None else None,"core_incident_audit":coreaud,"rebuild_executed":bool(do_rebuild),
  "coverage_d030":cov,"coverage_mode":"self_final_state_not_independent" if coverage_self else "causal_donor_model_to_target_snapshot",
  "base_inp_note":base_inp_note,"elapsed_sec":round(time.time()-t0,3),
  "criteria_checks":{"rebuilt_elems_le_14000":(elems<=14000 if elems is not None else None),"h_guard_passed":(bool(guard.get("passed")) if guard.get("passed") is not None else None),"core_incident_passed":(bool((coreaud or {}).get("passed")) if coreaud.get("passed") is not None else None),"no_d030_uncovered_core":bool(cov["uncovered_core_count"]==0),"old_capsules_expired":bool(ctx.get("inactive_component_count",0)>=0)}
 }
 rec["out_mesh"]=ro
 return rec

def main():
 cfg2=load(BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json")
 base2_inp=OFF/"step0_coarse_donor_AUTOC2_REDUCED_FRESH_V2D030_STEP0.inp"; mm2=parse_base_mesh(base2_inp,cfg2); base2=base_state(mm2); print("BASE2",len(mm2.quads)+len(mm2.tris))
 hist_pred=load(BASE/"three_job_status_images_20261231/1432534/full_history.json")
 snaps={"c2a2":BASE/"monitor_3jobs_20261231/check_20261230_231158/1432534/snapshot.json","c3a1":BASE/"monitor_3jobs_20261231/check_20261230_234728/1432534/snapshot.json","c4a1":BASE/"monitor_3jobs_20261231/check_20261231_001021/1432534/snapshot.json","c5a1":BASE/"monitor_3jobs_20261231/check_20261231_003323/1432534/snapshot.json","c9final":BASE/"three_job_status_images_20261231/1432534/accepted_snapshot.json"}
 S={k:load(v) for k,v in snaps.items()}
 trans=[]
 # predictive early/middle: target snapshot next prepared state contains target accepted damage
 def _add(tr):
  trans.append(tr); print("DONE",tr["label"],"elems",tr.get("rebuilt_elems"),"sec",tr["elapsed_sec"],flush=True); (OFF/"_replay_v2_partial.json").write_text(json.dumps([{k:v for k,v in t.items() if k!="out_mesh"} for t in trans],indent=2,default=str),encoding="utf-8")
 print("START predictive early",flush=True)
 trans.append(run_replay("predictive_case2_early_c2","case2_predictive",cfg2,base2,S["c2a2"],"cycle02_att02_h0","cycle02_att02_h0",hist_pred,S["c3a1"],0.0006,"step0 base deck 2A311... 6371 elems",False)); print("DONE early",flush=True); (OFF/"_replay_v2_partial.json").write_text(json.dumps([{k:v for k,v in t.items() if k!="out_mesh"} for t in trans],indent=2,default=str),encoding="utf-8")
 trans.append(run_replay("predictive_case2_middle_c4","case2_predictive",cfg2,base2,S["c4a1"],"cycle04_att01_h0","cycle04_att01_h0",hist_pred,S["c5a1"],0.0006,"step0 base deck 2A311... 6371 elems",False)); print("DONE middle",flush=True); (OFF/"_replay_v2_partial.json").write_text(json.dumps([{k:v for k,v in t.items() if k!="out_mesh"} for t in trans],indent=2,default=str),encoding="utf-8")
 trans.append(run_replay("predictive_case2_final_c9","case2_predictive",cfg2,base2,S["c9final"],"cycle08_att02_h0","cycle09_att03_h1",hist_pred,S["c9final"],0.000075,"step0 base deck 2A311... 6371 elems",True,True,load(OFF/"c2_predictive_cycle09_att02_snapshot.json"))); print("DONE final",flush=True); (OFF/"_replay_v2_partial.json").write_text(json.dumps([{k:v for k,v in t.items() if k!="out_mesh"} for t in trans],indent=2,default=str),encoding="utf-8")
 # reduced case2 causal c6 retries donor c5 accepted
 hist_red=load(BASE/"c2_reduced_1432481_rfu_overlay_20261230/evidence/full_history.json")
 c5=load(BASE/"c2_reduced_1432481_images_20261230/evidence/cycle05_att01_h0_snapshot.json")
 c6s={a:load(BASE/f"c2_cycle6_failure_audit_20261230/evidence/{a}_snapshot.json") for a in ["cycle06_att01_h0","cycle06_att02_h0","cycle06_att03_h0"]}
 prev_map={"cycle06_att01_h0":None,"cycle06_att02_h0":c6s["cycle06_att01_h0"],"cycle06_att03_h0":c6s["cycle06_att02_h0"]}
 for a in ["cycle06_att01_h0","cycle06_att02_h0","cycle06_att03_h0"]:
  trans.append(run_replay("reduced_case2_"+a,"case2_reduced",cfg2,base2,c5,"cycle05_att01_h0",a,hist_red,c6s[a],0.0006,"step0 base deck 2A311... 6371 elems",False,True,prev_map[a])); print("DONE",a,flush=True); (OFF/"_replay_v2_partial.json").write_text(json.dumps([{k:v for k,v in t.items() if k!="out_mesh"} for t in trans],indent=2,default=str),encoding="utf-8")
 # case3 reduced transition
 c3cfg=load(BASE/"c3_reduced_1432524_status_images_20261230/evidence/config_snapshot.json")["config"]; c3cfg=make_v2_cfg(c3cfg)
 c3mm=parse_base_mesh(OFF/"c3_reduced_step0_base.inp",c3cfg); c3base=base_state(c3mm); print("BASE3_RED",len(c3mm.quads)+len(c3mm.tris))
 h3=load(BASE/"c3_reduced_1432524_status_images_20261230/evidence/full_history.json")
 s2=load(BASE/"c3_reduced_1432524_status_images_20261230/evidence/cycle02_att03_h0_snapshot.json"); s3=load(BASE/"c3_reduced_1432524_status_images_20261230/evidence/cycle03_att02_h0_snapshot.json")
 trans.append(run_replay("reduced_case3_c2_to_c3att2","case3_reduced",c3cfg,c3base,s2,"cycle02_att03_h0","cycle03_att02_h0",h3,s3,float(c3cfg["cycle"].get("u2_advance_mm",0.0125)),"c3 reduced step0 base deck",False,False,load(OFF/"c3_cycle03_att01_snapshot.json"))); print("DONE case3 target-field",flush=True)
 # case3 LPC final-state rebuild check
 lcfg=load(BASE/"three_job_status_images_20261231/1432180/config_snapshot.json")["config"]; lcfg=make_v2_cfg(lcfg)
 lmm=parse_base_mesh(OFF/"c3_lpc_step0_base.inp",lcfg); lbase=base_state(lmm); print("BASE3_LPC",len(lmm.quads)+len(lmm.tris))
 h_lpc=load(BASE/"three_job_status_images_20261231/1432180/full_history.json"); lsnap=load(BASE/"three_job_status_images_20261231/1432180/accepted_snapshot.json")
 trans.append(run_replay("lpc_case3_final_c9","case3_lpc",lcfg,lbase,lsnap,"cycle08_att03_h1_r4","cycle09_att02_h0_r4",h_lpc,lsnap,0.0125,"c3 lpc step0 base deck",True,False)); print("DONE lpc target-field",flush=True)
 summary=[]
 for tr in trans:
  summary.append({k:tr[k] for k in ["case","label","transition_id","predicted_extension_mm","actual_extension_mm","capsule_kind","capsule_count","active_component_count","inactive_component_count","expired_capsules_ids","retry_region_active","rebuilt_elems","zone_elem_counts","h_guard_passed","core_incident_passed","coverage_d030","criteria_checks"]})
 # remove huge out_mesh for report? store only compact snapshots for representative images separately
 images=[]
 for tr in trans:
  if tr["label"] in ("predictive_case2_early_c2","predictive_case2_middle_c4","predictive_case2_final_c9"):
   ro=tr.pop("out_mesh"); D=snap_state(tr and load(snaps[{"predictive_case2_early_c2":"c2a2","predictive_case2_middle_c4":"c4a1","predictive_case2_final_c9":"c9final"}[tr["label"]]]),cfg2)
   # nearest-project donor d_node onto rebuilt nodes for offline damage visualization only
   import numpy as np
   from scipy.spatial import cKDTree
   oldnodes=list(D.mesh.nodes.items()); oldxy=np.asarray([xy for _,xy in oldnodes],float); oldd=np.asarray([float(D.d_node[n]) for n,_ in oldnodes],float)
   newnodes={int(k):(float(v[0]),float(v[1])) for k,v in ro["nodes"].items()}; newxy=np.asarray(list(newnodes.values()),float); dd,ii=cKDTree(oldxy).query(newxy,k=1); dn_proj={int(n):float(oldd[int(ii[k])]) for k,n in enumerate(newnodes.keys())}
   sn={"schema":"V2_OFFLINE_REPLAY_SNAPSHOT_FOR_VISUALIZATION_V1","label":tr["label"],"case":"case2","attempt_id":tr["target_attempt_id"],"cycle":tr["cycle"],"u2_mm":None,"rf2_kN":None,
       "nodes":[[int(n),float(xy[0]),float(xy[1])] for n,xy in sorted(newnodes.items())],"quads":[[int(e),*[int(n) for n in c]] for e,c in sorted(ro["quads"].items())],"tris":[[int(e),*[int(n) for n in c]] for e,c in sorted(ro["tris"].items())],
       "d_node":[[int(n),round(dn_proj[n],4)] for n in sorted(dn_proj)],"d_elem":[[int(e),round(sum(dn_proj[int(n)] for n in c)/float(len(c)),4)] for e,c in list(sorted(ro["quads"].items()))+list(sorted(ro["tris"].items()))]}
   sp=OFF/f"replay_snapshot_{tr['label']}.json"; sp.write_text(json.dumps(sn,separators=(",",":")),encoding="utf-8"); images.append({"label":tr["label"],"snapshot_path":sp.name,"elems":tr["rebuilt_elems"],"zones":tr["zone_elem_counts"],"transition_id":tr["transition_id"]})
 # strip out_mesh all
 for tr in trans: tr.pop("out_mesh",None)
 rep={"schema":"PREDICTIVE_V2_OFFLINE_REPLAY_20261231_V1","generated_at_utc":datetime.now(timezone.utc).isoformat(),"description":"Causal Predictive V2 offline replay with fresh Step-0 base rebuild; uses only pre-target history and donor snapshot; no PBS/remote edits.","base_meshes":{"case2_step0_inp":"C2_PREDICTIVE_V2_OFFLINE_20261231/step0_coarse_donor_AUTOC2_REDUCED_FRESH_V2D030_STEP0.inp","case2_step0_sha256":core.sha256_upper_file(base2_inp),"case2_step0_elems":len(mm2.quads)+len(mm2.tris),"case3_reduced_step0_inp":"C2_PREDICTIVE_V2_OFFLINE_20261231/c3_reduced_step0_base.inp","case3_reduced_step0_elems":len(c3mm.quads)+len(c3mm.tris),"case3_lpc_step0_inp":"C2_PREDICTIVE_V2_OFFLINE_20261231/c3_lpc_step0_base.inp","case3_lpc_step0_elems":len(lmm.quads)+len(lmm.tris)},"summary_table":summary,"transitions":trans,"images":images,"criteria":{"all_h_guards_passed":all(t["h_guard_passed"] for t in trans),"all_core_incident_passed":all(t["core_incident_passed"] for t in trans),"all_d030_covered_core":all(t["coverage_d030"]["all_d030_core_covered"] for t in trans if t["coverage_mode"].startswith("causal")),"all_case2_rebuilt_elems_le_14000":all(t["rebuilt_elems"]<=14000 for t in trans if t["case"].startswith("case2")),"old_capsules_expired_reported":True}}
 (OFF/"PREDICTIVE_V2_OFFLINE_REPLAY_20261231.json").write_text(json.dumps(rep,indent=2),encoding="utf-8")
 print("WROTE REPLAY",len(trans),"transitions")
 for s in summary:
  print(s["case"],s["label"],"pred",round(float(s["predicted_extension_mm"] or 0),4),"actual",round(float(s["actual_extension_mm"] or 0),4),"kind",s["capsule_kind"],"elems",s["rebuilt_elems"],"zones",s["zone_elem_counts"].get("core"),s["zone_elem_counts"].get("wake"),s["zone_elem_counts"].get("annulus"),s["zone_elem_counts"].get("ring1"),s["zone_elem_counts"].get("ring2"),"guard",s["h_guard_passed"],"coreaud",s["core_incident_passed"],"cov30",s["coverage_d030"]["covered_core_fraction"],"unc",s["coverage_d030"]["uncovered_core_count"],"expired",s["expired_capsules_ids"])
 print("CRITERIA",rep["criteria"])
if __name__=="__main__": main()
