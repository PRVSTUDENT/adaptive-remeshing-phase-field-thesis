#!/usr/bin/env python3
"""Fail-before/pass-after tests for generic reduced-refinement framework."""
from __future__ import annotations
import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

def _cfg():
    cfg=copy.deepcopy(json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_lpc_c6.json").read_text(encoding="utf-8")))
    cfg["coverage_guard"]["local_patch"]={"enabled":True,"max_local_patches":4,"radius_l0_mult":1.0,"directional_ahead_l0_mult":4.0}
    cfg["cycle"]["refinement"]["reduced_refinement"]={
      "enabled":True,"policy":"direction_graded_narrow_wake_thin_annulus_separate_hotspots",
      "directional":{"ahead_l0_mult":4.0,"lateral_l0_mult":2.0,"behind_l0_mult":1.0,"core_h_over_l0":0.5,"core_damage_threshold":0.30},
      "graded":{"ring1_h_over_l0":1.0,"ring2_h_over_l0":2.0,"ring1_width_l0_mult":1.0,"ring2_width_l0_mult":2.0},
      "narrow_wake":{"mature_damage_threshold":0.50,"fine_margin_l0_mult":1.5,"wake_coarsening":{"enabled":False}},
      "thin_hole_annulus":{"width_l0_mult":0.5,"ring1_width_l0_mult":0.5,"ring2_width_l0_mult":1.0,"core_h_over_l0":0.5},
      "separate_hotspots":{"enabled":True},
      "local_patch":{"margin_l0_mult":1.0,"merge_overlapping":True}}
    return cfg

def _donor_state(cfg):
    l0=float(cfg["l0_mm"]); n=50; step=1.0/n
    nodes={}; idx={}
    k=1
    for j in range(n+1):
        for i in range(n+1):
            idx[(i,j)]=k; nodes[k]=(i*step,j*step); k+=1
    quads={}; eid=1
    for j in range(n):
        for i in range(n):
            quads[eid]=[idx[(i,j)],idx[(i+1,j)],idx[(i+1,j+1)],idx[(i,j+1)]]; eid+=1
    def nid(x,y): return idx[(round(x*n),round(y*n))]
    d={node:0.0 for node in nodes}
    # connected primary mature damage x 0.30..0.55 at y=0.50
    for i in range(15,28): d[nid(i*step,0.50)]=0.85
    # isolated old low-d wake point behind tip
    d[nid(0.18,0.50)]=0.40
    # distant secondary hotspot at x=0.85,y=0.20
    d[nid(0.85,0.20)]=0.80
    de={e:sum(d[x] for x in c)/4.0 for e,c in quads.items()}
    g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads=quads,tris={},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    st=aic.CommittedState(ext_step=2,remesh_cycle=7,u_ext_mm=0.008,u_disp={node:(0.0,0.0) for node in nodes},d_node=d,d_elem=de,gp_h={},d_lb=dict(d),d_ub={node:1.0 for node in nodes},rf2_kN=0.1,rf2_top_kN=0.05,rf2_bot_kN=0.05,e_elastic_kNmm=0.001,e_fracture_kNmm=0.0005,mesh=mm,cumulative_internal_incs=0)
    return st

class TestReducedRefinement(unittest.TestCase):
    def test_01_directional_graded_narrow_wake_thin_annulus_separate_hotspots(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"]); st=_donor_state(cfg); model=ab.build_reduced_refinement_model(st,cfg,7)
        self.assertTrue(model.get("enabled"))
        def h(x,y):
            q=ab.reduced_refinement_query(model,x,y); return (q.get("target_h_mm"),q.get("zone"))
        # primary front point at x=0.55,y=0.50
        px,py=0.54,0.50
        self.assertAlmostEqual(h(px+3*l0,py)[0],0.5*l0,places=9)      # ahead within 4*l0 -> fine core
        self.assertAlmostEqual(h(px+5*l0,py)[0],1.0*l0,places=9)      # beyond core -> ring1 h<=l0
        self.assertAlmostEqual(h(px+6*l0,py)[0],2.0*l0,places=9)      # beyond ring1 -> ring2 h<=2l0
        self.assertIsNone(h(px+8*l0,py)[0])                          # beyond rings -> coarse
        self.assertAlmostEqual(h(px,py+1.5*l0)[0],0.5*l0,places=9)   # lateral <=2*l0 -> core
        self.assertAlmostEqual(h(px,py+3*l0)[0],1.0*l0,places=9)     # lateral beyond core -> ring1
        self.assertAlmostEqual(h(px,py+4*l0)[0],2.0*l0,places=9)     # lateral -> ring2
        # narrow wake: old low-d point far behind tip/mature core is not fine core
        old_h,old_zone=h(0.18,0.50); self.assertNotEqual(old_h,0.5*l0); self.assertIn(old_zone,("ring1","ring2","coarse",None))
        # fine core retained near mature damage behind tip (within mature margin)
        self.assertAlmostEqual(h(px,py-1.4*l0)[0],0.5*l0,places=9)
        # thin hole annulus at hole center (0.65,0.65) r=0.10: l0=0.0075
        hx,hy,hr=0.65,0.65,0.10
        self.assertAlmostEqual(h(hx+hr+0.25*l0,hy)[0],0.5*l0,places=9) # r+0.25*l0 fine annulus
        self.assertAlmostEqual(h(hx+hr+0.75*l0,hy)[0],1.0*l0,places=9) # rapid grade ring1
        self.assertAlmostEqual(h(hx+hr+1.25*l0,hy)[0],2.0*l0,places=9) # ring2
        self.assertIsNone(h(hx+hr+2.5*l0,hy)[0])                       # outside rings coarse
        # separate hotspots: distant secondary has its own fine core; midpoint stays coarse/not fine core
        sx,sy=0.85,0.20
        self.assertAlmostEqual(h(sx-0.005,sy)[0],0.5*l0,places=9)
        mid_h,mid_zone=h(0.70,0.35)
        self.assertNotEqual(mid_h,0.5*l0)
        self.assertTrue(mid_h is None or mid_h>=1.0*l0)

    def test_03_no_mature_but_core_damage_tip_fallback_returns_node_id(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"])
        # fresh Step0 donor pattern: max_d ~0.30025 (>=core .30, <mature .50): no mature nodes
        nodes={1:(0.0,0.0),2:(1.0,0.0),3:(1.0,1.0),4:(0.0,1.0)}; quads={1:[1,2,3,4]}; dn={1:0.0,2:0.0,3:0.30025168,4:0.0}; de={1:0.07525168}
        g=cfg["geometry"]; mm=aic.MeshModel(nodes=nodes,quads=quads,tris={},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
        st=aic.CommittedState(ext_step=2,remesh_cycle=0,u_ext_mm=0.0042651429,u_disp={n:(0.0,0.0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in nodes},rf2_kN=0.46327569,rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.000987889,e_fracture_kNmm=2.066239e-05,mesh=mm,cumulative_internal_incs=0)
        model=ab.build_reduced_refinement_model(st,cfg,1)
        self.assertTrue(model.get("enabled")); self.assertFalse(model.get("empty"))
        self.assertIsInstance(model.get("tip_x_mm"),float); self.assertIsInstance(model.get("tip_y_mm"),float)
        q=ab.reduced_refinement_query(model,0.99,0.99); self.assertIsNotNone(q.get("target_h_mm"))
    def test_04_preprocessing_failure_is_structured_preserve_not_halving(self):
        self.assertTrue(hasattr(core,"STATUS_FAILED_PREPROCESSING"))
        self.assertTrue(hasattr(core,"is_deterministic_preprocessing_failure"))
        hist=json.loads((BASE/"c2_reduced_1432478_failure_harvest_20261230/evidence/full_history.json").read_text())["rows"]
        row=next(r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted"))
        self.assertEqual(row.get("solver_status"),"SOLVER_FAILED"); self.assertEqual(row.get("failure_phase"),"PREPROCESSING")
        self.assertTrue(core.is_deterministic_preprocessing_failure(row))
        self.assertFalse(core.is_deterministic_preprocessing_failure({"solver_status":"SOLVED","failure_phase":None}))
    def test_02_exact_local_patch_1l0_margin_merge_and_guard_remedy(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"]); rad=l0
        pts=[[0.10,0.10],[0.10+0.75*l0,0.10],[0.40,0.45],[0.40,0.45+0.75*l0],[0.70,0.30]]
        raw={"damage_outside_refined_new_nodes":len(pts),"damage_outside_refined_new_max_d":0.8,"damage_outside_refined_new_node_xy_mm":pts,"secondary_hotspot_outside_refined_count":0,"tip_ahead_4l0_coarse_elems":0,"tip_to_coarse_refined_boundary_mm":0.2}
        spec=core.build_coverage_local_patch_spec(cfg,raw)
        self.assertIsNotNone(spec); self.assertAlmostEqual(float(spec["radius_mm"]),rad,places=9)
        # every exact offending coordinate covered; overlapping pair merged by radius-cover, no silent truncation
        for x,y in pts:
            self.assertTrue(any(math.hypot(x-cx,y-cy)<=rad+1e-9 for cx,cy in spec["centers_mm"]),(x,y))
        self.assertEqual(len(spec["centers_mm"]),3)  # 0.10 pair merged, 0.40 pair merged, 0.70 kept
        merged=core.merge_coverage_local_patch_specs(spec,core.build_coverage_local_patch_spec(cfg,raw),patch_level=2)
        for x,y in pts: self.assertTrue(any(math.hypot(x-cx,y-cy)<=rad+1e-9 for cx,cy in merged["centers_mm"]))
        # every spatial coverage rejection maps to local patch (never halve alone)
        for reason in ["COVERAGE_DAMAGE_OUTSIDE_REFINED_3_NODES_MAXD_0.47","COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED_1_COMPONENTS","COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY_0.0MM","COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.02MM"]:
            self.assertEqual(core.coverage_rollback_policy_for_reasons(cfg,[reason],coverage_enlarge_level=0,coverage_local_patch_level=0),"local_patch_retry",reason)

if __name__=="__main__": unittest.main()
