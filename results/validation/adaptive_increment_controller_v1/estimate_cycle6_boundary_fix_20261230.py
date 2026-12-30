import copy,json,math,sys
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE/"tests"))
import autonomous_driver_abaqus as ab, adaptive_increment_controller as aic, autonomous_driver_v1 as core
from test_reduced_case6_boundary_fixes_v1 import _cfg
cfgfix=_cfg(); cfgold=copy.deepcopy(cfgfix); cfgold["cycle"]["refinement"]["reduced_refinement"]["boundary_band"]["enabled"]=False
l0=float(cfgfix["l0_mm"]); hlim=0.5*l0; EV=BASE/"c2_cycle6_failure_audit_20261230/evidence"; EV2=BASE/"c2_reduced_1432481_images_20261230/evidence"
def state(snapshot_path):
 s=json.loads(snapshot_path.read_text()); g=cfgfix["geometry"]; nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}; dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
 mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 st=aic.CommittedState(ext_step=2,remesh_cycle=6,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0,0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0),rf2_top_kN=0,rf2_bot_kN=0,e_elastic_kNmm=.002,e_fracture_kNmm=.0007,mesh=mm,cumulative_internal_incs=0)
 return s,st,mm,dn
def leaves(h,t): return 1.0 if (t is None or h<=t+1e-12) else 4.0**int(math.ceil(math.log2(h/t)))
out={"schema":"CYCLE6_BOUNDARY_FIX_OFFLINE_ESTIMATE_V1","date":"2026-12-30","l0_mm":l0,"h_fine_mm":hlim,"cases":{}}
for name,path in [("accepted_cycle5",EV2/"cycle05_att01_h0_snapshot.json"),("rejected_att01",EV/"cycle06_att01_h0_snapshot.json"),("rejected_att02",EV/"cycle06_att02_h0_snapshot.json"),("rejected_att03",EV/"cycle06_att03_h0_snapshot.json")]:
 s,st,mm,dn=state(path); mo=ab.build_reduced_refinement_model(st,cfgold,6); mn=ab.build_reduced_refinement_model(st,cfgfix,6)
 old_est=new_est=0.0; changed=0; boundary_cores=0; boundary_r1=0; boundary_r2=0; free_new=0
 for eid in list(mm.quads)+list(mm.tris):
  cx,cy=ab._elem_centroid(mm,eid); h=ab.element_char_size_mm(mm,eid); qo=ab.reduced_refinement_query(mo,cx,cy); qn=ab.reduced_refinement_query(mn,cx,cy); to=qo.get("target_h_mm"); tn=qn.get("target_h_mm")
  old_est+=leaves(h,to); new_est+=leaves(h,tn)
  if (to is None and tn is not None) or (to is not None and tn is not None and tn<to-1e-12): changed+=1
  z=str(qn.get("zone") or "");
  if z=="boundary_core": boundary_cores+=1
  elif z=="boundary_ring1": boundary_r1+=1
  elif z=="boundary_ring2": boundary_r2+=1
  if to is None and tn is not None: free_new+=1
 ia=ab.audit_core_node_incident_h(mm,dn,hlim,damage_threshold=.30,plate_bounds=cfgfix["geometry"]["plate_bounds"])
 # estimate incident-audit extra leaves for coarse incident unique elements
 coarse_eids=set()
 for v in ia["violations"]:
  for eid in v.get("coarse_eids",[]): coarse_eids.add(int(eid))
 inc_add=0.0
 for eid in coarse_eids:
  if eid in mm.quads or eid in mm.tris:
   h=ab.element_char_size_mm(mm,eid); inc_add+=leaves(h,hlim)-1.0
 out["cases"][name]={"elements":len(mm.quads)+len(mm.tris),"boundary_band_target_elem_counts":{"boundary_core":boundary_cores,"boundary_ring1":boundary_r1,"boundary_ring2":boundary_r2},"elements_target_tightened":changed,"elements_newly_targeted_from_none":free_new,"old_estimated_leaves":old_est,"new_estimated_leaves":new_est,"delta_leaves_from_boundary_band":new_est-old_est,"delta_pct":100.0*(new_est-old_est)/max(1.0,old_est),"core_incident_audit_before_fix":{"passed":ia["passed"],"coarse_incident_nodes":ia["coarse_incident_nodes"],"boundary_coarse_incident_nodes":ia["boundary_coarse_incident_nodes"],"coarse_incident_elems":ia["coarse_incident_elems"],"max_incident_h_mm":ia["max_incident_h_mm"]},"estimated_added_leaves_if_incident_coarse_elements_refined":inc_add}
 print(name,out["cases"][name])
# cost rows att1-3
cost=json.loads((BASE/"live_verify_1432481_gate_20261230/cycle_cost_breakdown.json").read_text())
att=[r for r in cost["rows"] if r.get("cycle")==6 and not r.get("accepted")]
out["cycle6_rejected_cost"]= {"attempts":[{"attempt_id":r.get("attempt_id"),"elems":r.get("elems"),"solve_sec":r.get("abaqus_solve_sec"),"pre_sec":r.get("preprocessing_sec"),"total_cycle_sec":r.get("total_cycle_sec")} for r in att],"rejected_solve_sec_sum":sum(r.get("abaqus_solve_sec") or 0 for r in att),"rejected_total_cycle_sec_sum":sum(r.get("total_cycle_sec") or 0 for r in att)}
print("COST",out["cycle6_rejected_cost"])
# adaptive advance offline design saved growth
out["adaptive_advance_quantification"]={"c5_to_c6_att1_trigger":core.adaptive_load_advance_mm(cfgfix,0.0006,prev_tip_x_mm=0.60920176919,current_tip_x_mm=0.8738395572,prev_hotspot_nodes=0,current_hotspot_nodes=1011),"quantified_cost_benefit":"If rapid-growth reduction 0.0006->0.0003 had been active after c6 att1, the next step would halve the load advance; illustrative avoided rejected solve is one cycle6 attempt solve 1438.54-2083.85 s (measured), compared with boundary/incident refinement added leaves estimated above. No live cost claim; offline design only."}
(BASE/"CYCLE6_BOUNDARY_FIX_OFFLINE_ESTIMATE_20261230.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
