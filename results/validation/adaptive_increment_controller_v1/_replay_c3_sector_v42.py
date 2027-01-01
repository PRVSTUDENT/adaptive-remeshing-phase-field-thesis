import copy,json,math,sys,time
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE)); sys.path.insert(0,str(BASE.parent/"cross_benchmark_resolution_v2"))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
import audit_p0_c1_donor_v4_six_gates as sixg
C3=core.load_case_config(path=BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json")
inp=BASE/"C2_PREDICTIVE_V4_CASE3_OFFLINE_20261231/step0_verify/STEP0_base.inp"
bm=sixg.parse_case1_inp_mesh(inp); g=C3["geometry"]; l0=float(C3["l0_mm"])
nodes={int(k):(float(v[0]),float(v[1])) for k,v in bm["nodes"].items()}; quads={int(k):[int(x) for x in v] for k,v in bm["quads"].items()}; tris={int(k):[int(x) for x in v] for k,v in bm["tris"].items()}
print("BASE_C3",len(nodes),len(quads),len(tris),"l0",l0,"holes",g.get("voids"))
mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(bm.get("n_top") or set()),n_bottom=set(bm.get("n_bottom") or set()),n_pin=set(bm.get("n_pin") or set()),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
bd={n:0.0 for n in nodes}; base=aic.CommittedState(ext_step=1,remesh_cycle=0,u_ext_mm=0.0,u_disp={n:(0.0,0.0) for n in nodes},d_node=bd,d_elem={},gp_h={},d_lb=dict(bd),d_ub={n:1.0 for n in bd},rf2_kN=0.0,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
# Synthetic primary donor crack approaching central hole from left rim; generic estimate only.
hc=next(v for v in g["voids"] if v["name"]=="central_hole"); hx,hy,hr=float(hc["x"]),float(hc["y"]),float(hc["r"])
# choose tip just outside left rim at rim-0.02 mm (leading tip to hole rim ~0.02 <= 6*l0)
tipx=hx-hr-0.02; tipy=hy
dn={}
for n,(x,y) in nodes.items():
 dist=math.hypot(x-tipx,y-tipy)
 # short horizontal primary damage capsule behind tip ending at tip, width l0
 if x<=tipx+1e-9 and x>=tipx-8*l0 and abs(y-tipy)<=0.75*l0: dn[n]=0.65
 elif dist<=0.6*l0: dn[n]=0.55
de={}
for eid,c in quads.items(): de[eid]=sum(dn.get(n,0.0) for n in c)/len(c)
for eid,c in tris.items(): de[eid]=sum(dn.get(n,0.0) for n in c)/len(c)
donor=aic.CommittedState(ext_step=2,remesh_cycle=8,u_ext_mm=0.0,u_disp={n:(0.0,0.0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(bd),d_ub={n:1.0 for n in bd},rf2_kN=0.0,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
tips=[{"role":"primary","tip_xy_mm":[tipx,tipy]}]
secs=core.build_hole_secondary_protection_sectors(C3,tips)
print("SECTORS",[(s["id"],s["nearest_boundary_side"],s["sector_radius_mm"],s["ligament_extent_from_hole_rim_mm"],s["wedge_core_half_angle_deg"]) for s in secs])
if not secs:
 raise SystemExit("no sector")
s=secs[0]; cap={"id":s["id"],"component_id":"hole_secondary","role":"secondary_hole_sector","kind":"disc","origin_xy_mm":s["hole_center_xy_mm"],"direction_xy":s["far_side_direction_xy"],"ahead_length_mm":s["sector_radius_mm"],"lateral_half_width_mm":s["sector_radius_mm"],"behind_length_mm":s["sector_radius_mm"],"core_h_mm":s["core_h_mm"],"ring1_width_mm":s["ring1_width_mm"],"ring2_width_mm":s["ring2_width_mm"],"ring1_h_mm":l0,"ring2_h_mm":2*l0,"wedge_enabled":True,"wedge_core_half_angle_deg":s["wedge_core_half_angle_deg"],"wedge_ring1_half_angle_deg":s["wedge_ring1_half_angle_deg"],"wedge_ring2_half_angle_deg":s["wedge_ring2_half_angle_deg"],"wedge_core_cosine_min":s["wedge_core_cosine_min"],"wedge_ring1_cosine_min":s["wedge_ring1_cosine_min"],"wedge_ring2_cosine_min":s["wedge_ring2_cosine_min"],"far_side_only":True,"predicted_extension_mm":0.0,"direction_uncertain":True,"active":True}
ctx={"enabled":True,"capsules":[cap],"hole_secondary_sectors":secs}
print("QUERY_SAMPLES",{k:core.predictive_target_at_point(ctx,l0,*xy) for k,xy in {"core":(hx+14*l0*math.cos(math.radians(15)),hy+14*l0*math.sin(math.radians(15))),"ring1":(hx+14*l0*math.cos(math.radians(45)),hy+14*l0*math.sin(math.radians(45))),"ring2":(hx+14*l0*math.cos(math.radians(70)),hy+14*l0*math.sin(math.radians(70))),"outside":(hx+14*l0*math.cos(math.radians(80)),hy+14*l0*math.sin(math.radians(80)))}.items()})
levels=C3["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]
att=[]
for lvl in levels[6:]:
 t0=time.time(); ro,ri=ab.build_red_green_receiver(donor,C3,9,predictive_context=ctx,rebuild_base_st=base,v2_width_scale=float(lvl["width_scale"]),wedge_narrowing_level=lvl)
 ne=len(ro["quads"])+len(ro["tris"]); att.append({"narrowing_level":lvl["level"],"core_half_angle_deg":lvl["core_half_angle_deg"],"ring1_half_angle_deg":lvl["ring1_half_angle_deg"],"ring2_half_angle_deg":lvl["ring2_half_angle_deg"],"width_scale":lvl["width_scale"],"elems":ne,"q4":len(ro["quads"]),"t3":len(ro["tris"]),"time":round(time.time()-t0,2)})
 print("ATT_C3",att[-1],flush=True)
 if ne<=40000: break
print("RESULT_C3",json.dumps({"attempts":att,"within_target_40000":att[-1]["elems"]<=40000,"within_review_50000":att[-1]["elems"]<=50000,"note":"synthetic central-hole approach estimate only; not a live Case3 solve"}))
