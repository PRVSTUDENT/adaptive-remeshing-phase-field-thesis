import copy,json,sys,time
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE.parent/"cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
import audit_p0_c1_donor_v4_six_gates as sixg
H=BASE/"harvest_1432641_final_20270101"
cfg=core.load_case_config(path=BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json")
s=json.loads((H/"attempts/cycle04_att02_h0/mesh_damage_snapshot.json").read_text()); g=cfg["geometry"]
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}
mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
donor=aic.CommittedState(ext_step=2,remesh_cycle=4,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.47378868),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
bm=sixg.parse_case1_inp_mesh(BASE/"C2_PREDICTIVE_V4_OFFLINE_20261231/step0_verify/STEP0_v4.inp")
bn={int(k):(float(v[0]),float(v[1])) for k,v in bm["nodes"].items()}; bq={int(k):[int(x) for x in v] for k,v in bm["quads"].items()}; bt={int(k):[int(x) for x in v] for k,v in bm["tris"].items()}
bmm=aic.MeshModel(nodes=bn,quads=bq,tris=bt,n_top=set(bm.get("n_top") or set()),n_bottom=set(bm.get("n_bottom") or set()),n_pin=set(bm.get("n_pin") or set()),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
bd={n:0.0 for n in bn}; base=aic.CommittedState(ext_step=1,remesh_cycle=0,u_ext_mm=0.0042651429,u_disp={n:(0.0,0.0) for n in bn},d_node=bd,d_elem={},gp_h={},d_lb=dict(bd),d_ub={n:1.0 for n in bd},rf2_kN=0.46327569,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=bmm,cumulative_internal_incs=0)
rows=json.loads((H/"full_history.json").read_text())["rows"]; prefix=[r for r in rows if r.get("kind")=="COARSE_DONOR" or (r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)<=4)]
ctx=core.build_predictive_context(cfg,prefix,None,0.0003)
print("CTX",[(x.get("id"),x.get("ahead_length_mm"),x.get("wedge_core_half_angle_deg"),x.get("far_side_cosine_min")) for x in ctx.get("hole_secondary_sectors") or []])
levels=cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]
att=[]; t_all=time.time()
for lvl in levels:
 t0=time.time(); ro,ri=ab.build_red_green_receiver(donor,cfg,5,predictive_context=ctx,rebuild_base_st=base,v2_width_scale=float(lvl["width_scale"]),wedge_narrowing_level=lvl); dt=time.time()-t0
 ne=len(ro["quads"])+len(ro["tris"]); att.append({"narrowing_level":lvl["level"],"core_half_angle_deg":lvl["core_half_angle_deg"],"ring1_half_angle_deg":lvl["ring1_half_angle_deg"],"ring2_half_angle_deg":lvl["ring2_half_angle_deg"],"width_scale":lvl["width_scale"],"elems":ne,"q4":len(ro["quads"]),"t3":len(ro["tris"]),"time":round(dt,2)})
 print("ATT",att[-1],flush=True)
 if ne<=14000: break
print("RESULT",json.dumps({"attempts":att,"reached_target":att[-1]["elems"]<=14000,"within_review":att[-1]["elems"]<=16000,"total_sec":round(time.time()-t_all,2)},indent=2))
