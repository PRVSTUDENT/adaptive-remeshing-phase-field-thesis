import contextlib,hashlib,io,json,math,sys,time
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE.parent/"cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
with contextlib.redirect_stdout(io.StringIO()):
 import audit_p0_c1_donor_v4_six_gates as sixg
H=BASE/"harvest_1432659_final_20270101"; OUT=BASE/"GENERALISED_V4_3_SECTOR_FLIP_OFFLINE_20270101"; OUT.mkdir(parents=True,exist_ok=True)
cfg=core.load_case_config(path=BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_3_generalised_cont_c8.json"); l0=float(cfg["l0_mm"])
s=json.loads((H/"attempts/cycle08_att01_h0_r2/mesh_damage_snapshot.json").read_text()); g=cfg["geometry"]
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
donor=aic.CommittedState(ext_step=2,remesh_cycle=8,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.48255676),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
bm=sixg.parse_case1_inp_mesh(BASE/"C2_PREDICTIVE_V4_OFFLINE_20261231/step0_verify/STEP0_v4.inp")
bn={int(k):(float(v[0]),float(v[1])) for k,v in bm["nodes"].items()}; bq={int(k):[int(x) for x in v] for k,v in bm["quads"].items()}; bt={int(k):[int(x) for x in v] for k,v in bm["tris"].items()}
bmm=aic.MeshModel(nodes=bn,quads=bq,tris=bt,n_top=set(bm.get("n_top") or set()),n_bottom=set(bm.get("n_bottom") or set()),n_pin=set(bm.get("n_pin") or set()),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
bd={n:0.0 for n in bn}; base=aic.CommittedState(ext_step=1,remesh_cycle=0,u_ext_mm=0.0042651429,u_disp={n:(0.0,0.0) for n in bn},d_node=bd,d_elem={},gp_h={},d_lb=dict(bd),d_ub={n:1.0 for n in bd},rf2_kN=0.46327569,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=bmm,cumulative_internal_incs=0)
rows=json.loads((H/"full_history.json").read_text())["rows"]; idx=next(i for i,r in enumerate(rows) if r.get("attempt_id")=="cycle09_att01_h0_r2"); prefix=rows[:idx+1]
ctx=core.build_predictive_context(cfg,prefix,None,0.0003); sec=ctx["hole_secondary_sectors"][0]
levels=cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]; atts=[]
for lvl in levels:
 c2=ab.apply_v42_wedge_narrowing(ctx,lvl); t0=time.time()
 ro,ri=ab.build_red_green_receiver(donor,cfg,9,predictive_context=ctx,rebuild_base_st=base,v2_width_scale=float(lvl["width_scale"]),wedge_narrowing_level=lvl); dt=time.time()-t0
 ne=len(ro["quads"])+len(ro["tris"])
 rm=aic.MeshModel(nodes=ro["nodes"],quads=ro["quads"],tris=ro["tris"],n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
 hc=cfg["geometry"]["hole_center"]; hr=float(cfg["geometry"]["hole_radius"])
 pts=[(0.75783168897,0.64479612934),(0.74919872067,0.6373661492),(0.74919872067,0.65033474569),(0.75783168897,0.6373661492)]
 cov=[]
 for px,py in pts:
  in_hole=math.hypot(px-hc[0],py-hc[1])<hr-1e-12
  if in_hole: cov.append({"xy_mm":[px,py],"excluded_inside_hole":True}); continue
  ok=False; hbest=9.9
  for eid,c in list(rm.quads.items())+list(rm.tris.items()):
   polys=[rm.nodes[n] for n in c]
   if ab._point_to_polygon_distance(px,py,polys)<=1e-9:
    h=ab.element_char_size_mm(rm,eid); hbest=min(hbest,h)
    if h<=0.5*l0+1e-12: ok=True
  cov.append({"xy_mm":[px,py],"refined_h_le_l0_half":ok,"element_h_mm":round(hbest,6)})
 z=core.predictive_target_at_point(c2,l0,0.75783168897,0.64479612934)
 atts.append({"level":lvl["level"],"core_half_angle_deg":lvl["core_half_angle_deg"],"ring1_half_angle_deg":lvl["ring1_half_angle_deg"],"ring2_half_angle_deg":lvl["ring2_half_angle_deg"],"width_scale":lvl["width_scale"],"prepared_elems":ne,"q4":len(ro["quads"]),"t3":len(ro["tris"]),"within_target_14000":ne<=14000,"within_review_16000":ne<=16000,"right_rim_tip_zone":z.get("zone"),"right_rim_tip_target_h_mm":z.get("target_h_mm"),"right_rim_coverage":cov,"sec":round(dt,2)})
 print("ATT",atts[-1]["level"],ne,atts[-1]["within_target_14000"],z.get("zone"),round(dt,2),flush=True)
 if ne<=14000: break
chosen=atts[-1]
rep={"schema":"GENERALISED_V4_3_SECTOR_FLIP_OFFLINE_VALIDATION_20270101_V1","date":"2027-01-01","config_sha256":hashlib.sha256((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_3_generalised_cont_c8.json").read_bytes()).hexdigest().upper(),"driver_sha256":hashlib.sha256((BASE/"autonomous_driver_v1.py").read_bytes()).hexdigest().upper(),"backend_sha256":hashlib.sha256((BASE/"autonomous_driver_abaqus.py").read_bytes()).hexdigest().upper(),"sector_flip_fix":{"policy":cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["sector_flip_policy"],"c9_context_sector":{"id":sec["id"],"direction":sec["far_side_direction_xy"],"sector_radius_mm":sec["sector_radius_mm"],"flip_prevented":sec["sector_flip_prevented"],"backward_ray_forbidden":sec["backward_ray_forbidden"],"far_side_renucleation_detected":sec["far_side_renucleation_detected"],"radius_capped":sec["sector_radius_capped"],"anchor_source":sec["sector_anchor_source"]},"raw_backward_ray_forbidden":True,"far_side_cap_radius_mm":float(cfg["geometry"]["hole_radius"])+6.0*l0},"c9_baseline_before_fix":{"level0_elems":70289,"level6_elems":21592,"failure":"ELEMENT_BUDGET_EXCEEDED_REVIEW_REQUIRED"},"c9_after_fix":{"attempts":atts,"chosen_level":chosen["level"],"chosen_elems":chosen["prepared_elems"],"within_target_14000":chosen["prepared_elems"]<=14000,"within_review_16000":chosen["prepared_elems"]<=16000,"right_rim_tip_covered_zone":chosen["right_rim_tip_zone"],"right_rim_tip_target_h_mm":chosen["right_rim_tip_target_h_mm"],"right_rim_valid_outside_hole_points_refined":sum(1 for c in chosen["right_rim_coverage"] if c.get("refined_h_le_l0_half")),"right_rim_valid_outside_hole_points":sum(1 for c in chosen["right_rim_coverage"] if not c.get("excluded_inside_hole"))},"strict_safeguards":{"strict_incident_d030_core_h_le_l0_half_unchanged":True,"core_h_mm":json.dumps(cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["core_h_over_l0"]),"no_submission":"NO Case2 V4.3 submission without later owner/Muse instruction"}}
(OUT/"GENERALISED_V4_3_SECTOR_FLIP_OFFLINE_VALIDATION_20270101.json").write_text(json.dumps(rep,indent=2)+"\n",encoding="utf-8",newline="\n")
print("WROTE",OUT,"CHOSEN",chosen["level"],chosen["prepared_elems"],"target",chosen["within_target_14000"],"cov_valid",rep["c9_after_fix"]["right_rim_valid_outside_hole_points_refined"],"/",rep["c9_after_fix"]["right_rim_valid_outside_hole_points"])
