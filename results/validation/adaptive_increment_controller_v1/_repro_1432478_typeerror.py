import json,sys,traceback
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(BASE))
import autonomous_driver_abaqus as ab, adaptive_increment_controller as aic, autonomous_driver_v1 as core
# Minimal synthetic donor state with all d in [0.30,0.50] and no mature >=0.50 node (same condition as fresh Step0 donor max_d 0.30025)
l0=0.0075
nodes={1:(0.0,0.0),2:(1.0,0.0),3:(1.0,1.0),4:(0.0,1.0)}
quads={1:[1,2,3,4]}; dn={1:0.0,2:0.0,3:0.30025,4:0.0}; de={1:0.075}
g=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text())["geometry"]
mm=aic.MeshModel(nodes=nodes,quads=quads,tris={},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
st=aic.CommittedState(ext_step=2,remesh_cycle=0,u_ext_mm=0.0042651429,u_disp={1:(0,0),2:(0,0),3:(0,0),4:(0,0)},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={1:1.0,2:1.0,3:1.0,4:1.0},rf2_kN=0.46327569,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.000987889,e_fracture_kNmm=2.066239e-05,mesh=mm,cumulative_internal_incs=0)
cfg=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text())
try:
 m=ab.build_reduced_refinement_model(st,cfg,1); print("OK",m.get("tip_x_mm"),m.get("tip_y_mm"))
except Exception as e:
 print("REPRO_EXCEPTION",type(e).__name__,str(e)); traceback.print_exc()
