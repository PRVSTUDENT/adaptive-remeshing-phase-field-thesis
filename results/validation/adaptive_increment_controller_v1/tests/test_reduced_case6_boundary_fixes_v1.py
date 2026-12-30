#!/usr/bin/env python3
"""Fail-before/pass-after tests for reduced Case2 cycle6 boundary/patch fixes using saved snapshots."""
from __future__ import annotations
import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic
EV=BASE/"c2_cycle6_failure_audit_20261230/evidence"

def _cfg():
    c=copy.deepcopy(json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_reduced_fresh_r1.json").read_text(encoding="utf-8")))
    c["cycle"]["refinement"]["reduced_refinement"]["boundary_band"]={
        "enabled":True,"trigger_l0_mult":8.0,"core_width_l0_mult":4.0,"core_h_over_l0":0.5,
        "ring1_width_l0_mult":2.0,"ring2_width_l0_mult":4.0,"behind_l0_mult":1.0}
    c["coverage_guard"]["tip_boundary_exemption_enabled"]=True
    c["coverage_guard"]["tip_boundary_exemption_tol_mm"]=1e-5
    c["cycle"]["adaptive_advance"]={"enabled":True,"rapid_tip_growth_l0_mult":4.0,"rapid_hotspot_growth_nodes":100,"advance_factor":0.5,"min_advance_mm":0.0003}
    return c

def _snap_state(cfg,name):
    s=json.loads((EV/(name+"_snapshot.json")).read_text(encoding="utf-8")); g=cfg["geometry"]
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in s["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in s["tris"]}
    dn={int(x[0]):float(x[1]) for x in s["d_node"]}; de={int(x[0]):float(x[1]) for x in s["d_elem"]}
    mm=aic.MeshModel(nodes=nodes,quads=quads,tris=tris,n_top=set(),n_bottom=set(),n_pin=set(),elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    st=aic.CommittedState(ext_step=2,remesh_cycle=6,u_ext_mm=float(s.get("u2_mm") or 0.0),u_disp={n:(0.0,0.0) for n in nodes},d_node=dn,d_elem=de,gp_h={},d_lb=dict(dn),d_ub={n:1.0 for n in dn},rf2_kN=float(s.get("rf2_kN") or 0.0),rf2_top_kN=0.0,rf2_bot_kN=0.0,e_elastic_kNmm=0.002,e_fracture_kNmm=0.0007,mesh=mm,cumulative_internal_incs=0)
    return s,st,mm,dn

class TestCycle6BoundaryFixes(unittest.TestCase):
    def test_01_core_incident_audit_catches_old_patch_blind_spot(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"]); hlim=0.5*l0; self.assertTrue(hasattr(ab,"audit_core_node_incident_h"))
        s2,st2,mm2,dn2=_snap_state(cfg,"cycle06_att02_h0"); a2=ab.audit_core_node_incident_h(mm2,dn2,hlim,damage_threshold=0.30)
        self.assertFalse(a2["passed"]); self.assertGreater(a2["coarse_incident_elems"],0)
        s3,st3,mm3,dn3=_snap_state(cfg,"cycle06_att03_h0"); a3=ab.audit_core_node_incident_h(mm3,dn3,hlim,damage_threshold=0.30,plate_bounds=cfg["geometry"]["plate_bounds"])
        self.assertFalse(a3["passed"]); self.assertGreater(a3["boundary_coarse_incident_nodes"],0)
        # old prepare_meta min-h audit passed even though outside newly damaged nodes had only coarse incident elements
        pm=json.loads((EV/"cycle06_att03_h0_prepare_meta.json").read_text())["refinement"]["local_patch"]
        self.assertTrue(pm["refined_h_ok"]); self.assertLessEqual(pm["max_min_h_at_centers_mm"],hlim)

    def test_02_boundary_aware_narrow_band_on_saved_att2_snapshot(self):
        cfg=_cfg(); l0=float(cfg["l0_mm"]); s,st,mm,dn=_snap_state(cfg,"cycle06_att02_h0"); model=ab.build_reduced_refinement_model(st,cfg,6)
        self.assertTrue(model.get("enabled"))
        # point ahead of old 4*l0 directional core at tip_max_x=.935785 but inside boundary-aware core toward x=1
        q=ab.reduced_refinement_query(model,0.995,0.642)
        self.assertIsNotNone(q.get("target_h_mm")); self.assertAlmostEqual(q["target_h_mm"],0.5*l0,places=9)
        self.assertIn("boundary",str(q.get("zone")))
        # lateral graded ring outside boundary core still uses graded h target
        qr=ab.reduced_refinement_query(model,0.995,0.642+3.0*l0)
        self.assertIsNotNone(qr.get("target_h_mm")); self.assertGreater(qr["target_h_mm"],0.5*l0)
        self.assertLessEqual(qr["target_h_mm"],1.0*l0+1e-9)

    def test_03_tip_boundary_exemption_keeps_damage_strict(self):
        cfg=_cfg(); hist=json.loads((BASE/"live_verify_1432481_gate_20261230/full_history.json").read_text())["rows"]
        r3=[r for r in hist if r.get("attempt_id")=="cycle06_att03_h0"][0]
        g3=core.evaluate_coverage_guard(cfg,{"coverage_guard":r3["coverage_guard"]})
        self.assertFalse(g3["passed"])
        self.assertFalse(any("TIP_WITHIN" in x for x in g3["reasons"]),g3["reasons"])
        self.assertTrue(any("DAMAGE_OUTSIDE_REFINED" in x for x in g3["reasons"]),g3["reasons"])
        self.assertTrue(g3.get("tip_boundary_exemption",{}).get("exempted"))
        r2=[r for r in hist if r.get("attempt_id")=="cycle06_att02_h0"][0]
        g2=core.evaluate_coverage_guard(cfg,{"coverage_guard":r2["coverage_guard"]})
        self.assertTrue(any("TIP_WITHIN" in x for x in g2["reasons"]),g2["reasons"])

    def test_04_adaptive_advance_design_saved_cycle6_growth(self):
        cfg=_cfg(); self.assertTrue(hasattr(core,"adaptive_load_advance_mm")); l0=float(cfg["l0_mm"])
        a=core.adaptive_load_advance_mm(cfg,0.0006,prev_tip_x_mm=0.60920176919,current_tip_x_mm=0.8738395572,prev_hotspot_nodes=0,current_hotspot_nodes=1011)
        self.assertAlmostEqual(a["advance_mm"],0.0003,places=12); self.assertTrue(a["triggered"]); self.assertEqual(a["policy"],"rapid_growth_reduce_advance")
        b=core.adaptive_load_advance_mm(cfg,0.0006,prev_tip_x_mm=0.6092,current_tip_x_mm=0.6150,prev_hotspot_nodes=700,current_hotspot_nodes=710)
        self.assertAlmostEqual(b["advance_mm"],0.0006,places=12); self.assertFalse(b["triggered"])

if __name__=="__main__": unittest.main()
