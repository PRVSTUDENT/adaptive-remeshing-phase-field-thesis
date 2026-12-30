#!/usr/bin/env python3
"""Guard-remedy invariants and saved Case2 PB 1431902 local-patch regression tests."""
from __future__ import annotations
import copy,json,math,sys,tempfile,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
EV=BASE/"c2_pb_c7_r2_1431902_harvest_20261229/evidence"

def _cfg():
    cfg=copy.deepcopy(json.loads((EV/"config_snapshot.json").read_text(encoding="utf-8"))["config"])
    cfg["coverage_guard"]["local_patch"]={"enabled":True,"max_local_patches":4,"radius_l0_mult":4.0,"directional_ahead_l0_mult":4.0}
    cfg["coverage_guard"]["max_coarse_ahead_enlargements"]=8
    return cfg

def _state(cfg,s,cycle=7):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; g=cfg["geometry"]
    mm=aic.MeshModel(nodes=nodes,quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]},tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]},n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    return aic.CommittedState(ext_step=2,remesh_cycle=cycle,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in mm.nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0),mm

class TestGuardRemedyInvariants(unittest.TestCase):
    def test_01_spatial_damage_never_halving_only_and_local_patch_changes_mesh(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"])
        cfg["coverage_guard"]["local_patch"]["enabled"]=True
        # saved fresh Case2 1431902 att11 spatial failure
        s11=json.loads((EV/"attempts/cycle08_att11_h10_r1/mesh_damage_snapshot.json").read_text())
        s7=json.loads((EV/"attempts/cycle07_att05_h1/mesh_damage_snapshot.json").read_text())
        reason=["COVERAGE_DAMAGE_OUTSIDE_REFINED_3_NODES_MAXD_0.4725","COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY_0.010000MM_1.333L0"]
        pol=core.coverage_rollback_policy_for_reasons(cfg,reason,coverage_enlarge_level=0,coverage_local_patch_level=0)
        self.assertEqual(pol,"local_patch_retry",pol)
        self.assertNotEqual(pol,core.COVERAGE_ROLLBACK_HALVE)
        raw={"damage_outside_refined_new_nodes":3,"damage_outside_refined_new_max_d":0.4725,
             "damage_outside_refined_new_node_xy_mm":[[1.0,0.68],[0.600714,0.543757],[0.765351,0.637912]],
             "secondary_hotspot_outside_refined_count":0,"secondary_hotspot_outside_refined_baseline_count":0,
             "tip_ahead_4l0_coarse_elems":0,"tip_xy_mm":[1.0,0.66],
             "tip_to_coarse_refined_boundary_mm":0.010,"tip_to_coarse_refined_boundary_l0":1.3333,
             "tip_nearest_coarse_elem_centroid_xy_mm":[1.0,0.65]}
        spec=core.build_coverage_local_patch_spec(cfg,raw)
        self.assertIsNotNone(spec); self.assertGreaterEqual(len(spec["centers_mm"]),2)
        raw_pts=[[1.0,0.68],[0.600714,0.543757],[0.765351,0.637912],[1.0,0.66],[1.0,0.65]]
        rad=float(spec["radius_mm"]); hole=cfg["geometry"]["hole_center"]; hr=float(cfg["geometry"]["hole_radius"]); hcl=float(cfg["cycle"]["refinement"]["red_green"]["corridor"]["hole_clearance_mm"])
        for x,y in raw_pts:
            if math.hypot(x-hole[0],y-hole[1])-hr < hcl-1e-12: continue
            self.assertTrue(any(math.hypot(x-cx,y-cy)<=rad+1e-9 for cx,cy in spec["centers_mm"]),(x,y))
        # receiver local patch must change mesh around exact offending coordinates
        st,donor=_state(cfg,s7,7)
        ref,info=ab.build_red_green_receiver(st,cfg,8,coverage_enlarge_level=0,local_patch=spec)
        self.assertGreater(len(ref["quads"])+len(ref["tris"]),len(donor.quads)+len(donor.tris))
        rm=aic.MeshModel(nodes=ref["nodes"],quads=ref["quads"],tris=ref["tris"],n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=-1.0,slit_a0=0.5)
        def refined_cover(pt):
            px,py=pt
            for eid,c in list(rm.quads.items())+list(rm.tris.items()):
                if ab.element_char_size_mm(rm,eid)>0.5*l0+1e-12: continue
                pts=[rm.nodes[n] for n in c]
                if ab._point_to_polygon_distance(px,py,pts)<=1e-9: return True
            return False
        self.assertTrue(any(refined_cover(c) for c in spec["centers_mm"]))
        self.assertTrue(info.get("local_patch",{}).get("enabled"))

    def test_02_secondary_hotspot_policy_and_patch_centers(self):
        cfg=_cfg(); raw={"damage_outside_refined_new_nodes":0,"secondary_hotspot_outside_refined_count":1,"secondary_hotspot_outside_refined_baseline_count":0,
             "secondary_hotspot_outside_refined_components":[{"centroid_xy_mm":[0.45,0.52],"outside_node_xy_mm":[[0.44,0.51],[0.45,0.52]],"node_count":8}],
             "tip_ahead_4l0_coarse_elems":0,"tip_to_coarse_refined_boundary_mm":0.2}
        pol=core.coverage_rollback_policy_for_reasons(cfg,["COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED_1_COMPONENTS"],coverage_enlarge_level=0,coverage_local_patch_level=0)
        self.assertEqual(pol,"local_patch_retry")
        spec=core.build_coverage_local_patch_spec(cfg,raw); self.assertIsNotNone(spec); self.assertTrue(any(abs(x-.45)<1e-6 and abs(y-.52)<1e-6 for x,y in spec["centers_mm"]))

    def test_03_tip_within_2l0_policy_and_directional_centers(self):
        cfg=_cfg(); raw={"damage_outside_refined_new_nodes":0,"secondary_hotspot_outside_refined_count":0,"tip_ahead_4l0_coarse_elems":0,
             "tip_xy_mm":[0.80,0.50],"tip_to_coarse_refined_boundary_mm":0.004,"tip_to_coarse_refined_boundary_l0":0.53,
             "tip_nearest_coarse_elem_centroid_xy_mm":[0.85,0.50]}
        pol=core.coverage_rollback_policy_for_reasons(cfg,["COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY_0.004000MM_0.533L0"],coverage_enlarge_level=0,coverage_local_patch_level=0)
        self.assertEqual(pol,"local_patch_retry")
        spec=core.build_coverage_local_patch_spec(cfg,raw); self.assertIsNotNone(spec); xs=[x for x,y in spec["centers_mm"]]
        self.assertTrue(any(x>0.80 for x in xs),spec["centers_mm"])

    def test_04_coarse_ahead_policy_local_or_enlarge_not_halve(self):
        cfg=_cfg(); raw={"damage_outside_refined_new_nodes":0,"secondary_hotspot_outside_refined_count":0,
             "tip_ahead_4l0_coarse_elems":2,"tip_ahead_4l0_coarse_all_sample":[{"eid":1,"cx":0.95,"cy":0.65,"h_mm":0.012},{"eid":2,"cx":0.96,"cy":0.66,"h_mm":0.011}],
             "tip_to_coarse_refined_boundary_mm":0.2,"tip_xy_mm":[0.9,0.65]}
        pol=core.coverage_rollback_policy_for_reasons(cfg,["COVERAGE_COARSE_ELEMENT_AHEAD_4L0_2_ELEMS_MAXH_0.012000MM"],coverage_enlarge_level=0,coverage_local_patch_level=0)
        self.assertEqual(pol,"local_patch_retry")
        spec=core.build_coverage_local_patch_spec(cfg,raw); self.assertIsNotNone(spec); self.assertTrue(any(abs(x-.95)<1e-6 for x,y in spec["centers_mm"]))

    def test_05_force_hold_jump_Healing_and_caps_remain_fail_closed(self):
        cfg=_cfg()
        self.assertEqual(core.coverage_rollback_policy_for_reasons(cfg,["RF2_HOLD_JUMP_-6.3PCT_OUTSIDE_PM5PCT"],coverage_enlarge_level=0,coverage_local_patch_level=0),core.COVERAGE_ROLLBACK_HALVE)
        self.assertIsNone(core.build_coverage_local_patch_spec(cfg,{"damage_outside_refined_new_nodes":0,"secondary_hotspot_outside_refined_count":0,"tip_ahead_4l0_coarse_elems":0,"tip_to_coarse_refined_boundary_mm":0.2}))
        metrics={"solver_status":"SOLVED","exit_status":0,"sta_completed_successfully":True,"rf2_hold_end_jump_pct":0.0,"d_healing_count":1,"h_healing_count":0,"u2_step2_monotonic":True,"holes_detected":1,"holes_untouched":True}
        gate=core.evaluate_gate(cfg,metrics,{"u2_mm":0.0}); self.assertFalse(gate["accepted"]); self.assertTrue(any("DAMAGE_HEALING_COUNT" in x for x in gate["reasons"]))
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises((RuntimeError,ValueError)): core.assert_resume_checkpoint(td,cfg)

    def test_06_hole_and_boundary_clearance_classification_identical(self):
        cfg=_cfg(); gc=cfg["geometry"]; hx,hy=gc["hole_center"]; hr=float(gc["hole_radius"])
        hole_clear=float(cfg["cycle"]["refinement"]["red_green"]["corridor"]["hole_clearance_mm"])
        self.assertGreater(hole_clear,0.0)
        raw={"damage_outside_refined_new_nodes":2,"secondary_hotspot_outside_refined_count":0,"tip_ahead_4l0_coarse_elems":0,
             "damage_outside_refined_new_node_xy_mm":[[hx+hr+hole_clear*0.5,hy],[0.30,0.40]],"tip_to_coarse_refined_boundary_mm":0.2}
        spec=core.build_coverage_local_patch_spec(cfg,raw)
        self.assertIsNotNone(spec); self.assertGreaterEqual(int(spec.get("skipped_hole_clearance_exempt_centers") or 0),1)
        self.assertTrue(any(abs(x-.30)<1e-6 and abs(y-.40)<1e-6 for x,y in spec["centers_mm"]))
        self.assertTrue(all(math.hypot(x-hx,y-hy)>=hr+hole_clear-1e-8 for x,y in spec["centers_mm"]))
        # boundary low-damage nodes remain excluded by guard metrics, so no local patch center comes from them
        cgm={"damage_outside_refined_new_nodes":0,"damage_outside_refined_new_all_nodes":0,"damage_outside_refined_new_max_d":0.0,"damage_outside_refined_all_max_d":0.0,
             "secondary_hotspot_outside_refined_count":0,"secondary_hotspot_outside_refined_baseline_count":0,"tip_ahead_4l0_coarse_elems":0,"n_coarse_elems":0,
             "damage_plate_boundary_low_d_excluded_nodes":1,"damage_plate_boundary_low_d_excluded_max_d":0.18}
        self.assertTrue(core.evaluate_coverage_guard(cfg,{"coverage_guard":cgm})["passed"])

    def test_07_local_patch_cap_stops_not_halves_for_spatial_violation(self):
        cfg=_cfg()
        pol=core.coverage_rollback_policy_for_reasons(cfg,["COVERAGE_DAMAGE_OUTSIDE_REFINED_3_NODES_MAXD_0.4725"],coverage_enlarge_level=0,coverage_local_patch_level=4)
        self.assertEqual(pol,"coverage_guard_stop_unresolved")
        self.assertNotEqual(pol,core.COVERAGE_ROLLBACK_HALVE)
        eff,meta=ab.coverage_guard_enlarged_cfg(cfg,5); rg=eff["cycle"]["refinement"]["red_green"]
        self.assertGreaterEqual(int(rg["max_refinement_iterations"]),18)
        self.assertGreaterEqual(int(rg["allowed_max_level"]),18)

if __name__=="__main__": unittest.main()
