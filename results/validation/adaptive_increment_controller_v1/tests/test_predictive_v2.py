"""Unit tests for generic Predictive V2 helpers and target-field rebuild semantics."""
from __future__ import annotations
import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab, adaptive_increment_controller as aic

CONFIG="autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v2_r1.json"

def _cfg():
    return copy.deepcopy(json.loads((BASE/CONFIG).read_text(encoding="utf-8")))

def _row(cycle,u,tips,accepted=True,status=None,node_counts=None,pc=None):
    if status is None: status="ACCEPTED" if accepted else "REJECTED_COVERAGE_GUARD"
    comps=[]
    for i,(x,y) in enumerate(tips):
        comps.append({"tip_xy_mm":[float(x),float(y)],"bbox_mm":[float(x)-.001,float(x)+.001,float(y)-.001,float(y)+.001],
                      "node_count": int((node_counts or [10]*len(tips))[i])})
    r={"kind":"CYCLE_ATTEMPT","cycle":cycle,"attempt_id":f"c{cycle}","accepted":bool(accepted),
       "status":status,"u2_end_mm":float(u),"damage_components":comps}
    if pc is not None: r["predictive_context"]=pc
    return r

def _donor_state(cfg, mature_pts=(), core_pts=(), hole=(0.65,0.65,0.10)):
    l0=float(cfg["l0_mm"]); n=50; step=1.0/n; nodes={}; idx={}; k=1
    for j in range(n+1):
        for i in range(n+1): idx[(i,j)]=k; nodes[k]=(i*step,j*step); k+=1
    quads={}; eid=1
    for j in range(n):
        for i in range(n): quads[eid]=[idx[(i,j)],idx[(i+1,j)],idx[(i+1,j+1)],idx[(i,j+1)]]; eid+=1
    d={node:0.0 for node in nodes}
    def nearest(x,y):
        return idx[(int(round(x*n)),int(round(y*n)))]
    for x,y in core_pts: d[nearest(x,y)]=max(d[nearest(x,y)],0.35)
    for x,y in mature_pts: d[nearest(x,y)]=0.85
    de={e:sum(d[x] for x in c)/4.0 for e,c in quads.items()}
    g=cfg["geometry"]; mm=aic.MeshModel(nodes=nodes,quads=quads,tris={},n_top=set(),n_bottom=set(),n_pin=set(),
        elem_levels={},parent_map={},hanging_ties=[],slit_y=float(g["slit_y"]),slit_a0=float(g["slit_a0"]))
    return aic.CommittedState(ext_step=2,remesh_cycle=7,u_ext_mm=0.008,u_disp={n:(0.,0.) for n in nodes},
        d_node=d,d_elem=de,gp_h={},d_lb=dict(d),d_ub={n:1.0 for n in nodes},rf2_kN=0.1,rf2_top_kN=.05,
        rf2_bot_kN=.05,e_elastic_kNmm=.001,e_fracture_kNmm=.0005,mesh=mm,cumulative_internal_incs=0)

class TestPredictiveV2(unittest.TestCase):
    def setUp(self): self.cfg=_cfg(); self.l0=float(self.cfg["l0_mm"])
    def test_capsule_expiry_and_active_only(self):
        rows=[_row(1,0.0,[(0.10,0.50)]),
              _row(2,0.0006,[(0.13,0.50),(0.05,0.50)],node_counts=[20,400]),
              _row(3,0.0012,[(0.16,0.50),(0.05,0.50)],node_counts=[20,400],
                   pc={"capsules":[{"component_id":"secondary_0","id":"old","origin_xy_mm":[0.05,0.50],"ahead_length_mm":0.06}]})]
        ctx=core.build_predictive_context(self.cfg,rows,None,0.0006)
        self.assertEqual(len(ctx["capsules"]),1)
        self.assertEqual(ctx["capsules"][0]["role"],"primary")
        self.assertEqual(ctx["inactive_component_count"],1)
        self.assertIn("secondary_0",ctx["expired_capsules_ids"])
        # target field excludes expired capsule and old core behind wake/rings
        st=_donor_state(self.cfg,mature_pts=[(0.15+0.0,0.50),(0.13,0.50),(0.11,0.50),(0.09,0.50)])
        model=ab.build_reduced_refinement_model(st,self.cfg,4,predictive_context=ctx)
        q=ab.reduced_refinement_query(model,0.05+0.08,0.50+4.0*self.l0)
        self.assertNotEqual(q["zone"],"predictive_capsule_core")
    def test_wake_downgrade_narrow_1p5l0(self):
        st=_donor_state(self.cfg,mature_pts=[(0.30,0.50),(0.34,0.50),(0.38,0.50),(0.42,0.50)])
        model=ab.build_reduced_refinement_model(st,self.cfg,4)
        x=0.42; y=0.50
        q_in=ab.reduced_refinement_query(model,x,y+1.0*self.l0)
        self.assertEqual(q_in["zone"],"wake_core"); self.assertTrue(q_in["core"]); self.assertAlmostEqual(q_in["target_h_mm"],0.5*self.l0,places=9)
        q_out=ab.reduced_refinement_query(model,x,y+2.0*self.l0)
        self.assertNotEqual(q_out["zone"],"wake_core"); self.assertNotAlmostEqual(q_out["target_h_mm"] or 0.0,0.5*self.l0,places=4)
        self.assertGreaterEqual(q_out["target_h_mm"] if q_out["target_h_mm"] is not None else 2.0*self.l0,1.0*self.l0-1e-12)
        q_far=ab.reduced_refinement_query(model,0.05,0.05)
        self.assertIsNone(q_far["target_h_mm"])
    def test_hole_annulus_downgrade(self):
        hx,hy,hr=0.65,0.65,0.10
        st0=_donor_state(self.cfg,mature_pts=[(0.10,0.10)])
        m0=ab.build_reduced_refinement_model(st0,self.cfg,4)
        self.assertTrue(m0["pockets"][0]["active"])
        q0=ab.reduced_refinement_query(m0,hx+hr+0.25*self.l0,hy)
        self.assertEqual(q0["zone"],"hole_annulus"); self.assertAlmostEqual(q0["target_h_mm"],0.5*self.l0,places=9)
        st1=_donor_state(self.cfg,mature_pts=[(hx+hr,hy)])
        m1=ab.build_reduced_refinement_model(st1,self.cfg,4)
        self.assertFalse(m1["pockets"][0]["active"])
        q1=ab.reduced_refinement_query(m1,hx-hr-0.25*self.l0,hy)
        self.assertNotEqual(q1["zone"],"hole_annulus")
        self.assertTrue(q1["target_h_mm"] is None or abs(q1["target_h_mm"]-0.5*self.l0)>1e-9)
    def test_secondary_hotspot_active_separate(self):
        rows=[_row(1,0.0,[(0.10,0.50),(0.10,0.20)]),
              _row(2,0.0006,[(0.13,0.50),(0.13,0.20)]),
              _row(3,0.0012,[(0.16,0.50),(0.16,0.20)])]
        ctx=core.build_predictive_context(self.cfg,rows,None,0.0006)
        self.assertEqual(len(ctx["capsules"]),2)
        ids={c["component_id"] for c in ctx["capsules"]}
        self.assertIn("primary",ids); self.assertTrue(any(i.startswith("secondary_") for i in ids))
    def test_turning_crack_disc_and_bounds(self):
        rows=[_row(1,0.0,[(0.10,0.50)]),_row(2,0.0006,[(0.13,0.50)]),_row(3,0.0012,[(0.13,0.53)])]
        ctx=core.build_predictive_context(self.cfg,rows,None,0.0006)
        t=ctx["tips"][0]; self.assertTrue(t["direction_uncertain"]); self.assertEqual(t["kind"],"disc")
        self.assertLessEqual(t["ahead_length_mm"],10.0*self.l0+1e-12)
        self.assertAlmostEqual(t["lateral_half_width_mm"],max(2.5*self.l0,0.30*t["ahead_length_mm"]),places=9)
        self.assertEqual(ctx["capsules"][0]["kind"],"disc")
    def test_element_budget_gate(self):
        c=self.cfg
        self.assertEqual(core.v2_element_budget_status(c,14000)["status"],"within_target")
        self.assertEqual(core.v2_element_budget_status(c,14500)["status"],"above_target_within_review_cap")
        self.assertEqual(core.v2_element_budget_status(c,16001)["status"],"review_required_above_cap")
        self.assertFalse(core.v2_element_budget_status(c,14500)["review_cap_exceeded"])
        core.assert_v2_element_budget_solvable(c,16000)
        with self.assertRaisesRegex(RuntimeError,"ELEMENT_BUDGET_EXCEEDED_REVIEW_REQUIRED"):
            core.assert_v2_element_budget_solvable(c,16001)
        self.assertEqual(core.v2_element_budget_status(c,14000)["shrink_scales"],[1.0,0.75,0.5,0.25,0.1])
    def test_adaptive_advance_v2_bounds_and_restore(self):
        rapid=[_row(1,0.0,[(0.0,0.50)]),_row(2,0.0006,[(0.10,0.50)]),_row(3,0.0012,[(0.20,0.50)])]
        r=core.adaptive_advance_selection(self.cfg,rapid,0.0006)
        self.assertTrue(r["enabled"]); self.assertGreaterEqual(r["factor"],0.5-1e-12); self.assertLess(r["factor"],1.0)
        self.assertGreaterEqual(r["advance_mm"],0.5*0.0006-1e-12)
        self.assertLessEqual(r["advance_mm"],1.0*0.0006+1e-12)
        rows=[_row(1,0.0,[(0.0,0.50)]),_row(2,0.0006,[(0.10,0.50)]),
              _row(3,0.0012,[(0.101,0.50)]),_row(4,0.0018,[(0.102,0.50)])]
        r2=core.adaptive_advance_selection(self.cfg,rows,0.0006)
        self.assertGreaterEqual(r2["factor"],0.5-1e-12)
        rs=[_row(1,0.0,[(0.0,0.50)]),_row(2,0.0006,[(0.10,0.50)],accepted=False,status="REJECTED_GATE_BREACH")]
        r3=core.adaptive_advance_selection(self.cfg,rs,0.0006)
        self.assertGreaterEqual(r3["factor"],0.5-1e-12)
    def test_checkpoint_resume_deterministic(self):
        rows=[_row(1,0.0,[(0.10,0.50)]),_row(2,0.0006,[(0.13,0.50)]),_row(3,0.0012,[(0.16,0.50)])]
        c1=core.build_predictive_context(self.cfg,rows,None,0.0006)
        c2=core.build_predictive_context(self.cfg,json.loads(json.dumps(rows)),None,0.0006)
        self.assertEqual(c1,c2)
        self.assertEqual(c1["version"],"v2")

if __name__=="__main__": unittest.main()
