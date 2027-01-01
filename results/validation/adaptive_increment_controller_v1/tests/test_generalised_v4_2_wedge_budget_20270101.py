import copy,json,math,sys,time,unittest
from pathlib import Path
from types import SimpleNamespace
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_cont_c4.json").read_text()); C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_cont_c1.json").read_text())
class TestV42WedgeBudget(unittest.TestCase):
 def _cap(self,cfg,tip):
  s=drv.build_hole_secondary_protection_sectors(cfg,[{"role":"primary","tip_xy_mm":tip}])[0]; l0=float(cfg["l0_mm"])
  return {**s,"kind":"disc","origin_xy_mm":s["hole_center_xy_mm"],"direction_xy":s["far_side_direction_xy"],"ahead_length_mm":s["sector_radius_mm"],"lateral_half_width_mm":s["sector_radius_mm"],"behind_length_mm":s["sector_radius_mm"],"ring1_h_mm":l0,"ring2_h_mm":2*l0},s
 def test_config_no_cosine0_and_budget_levels(self):
  for c in (C2,C3):
   hs=c["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]; self.assertNotIn("far_side_cosine_min",hs); self.assertTrue(hs["wedge_enabled"]); self.assertEqual(hs["wedge_core_half_angle_deg"],30.0); self.assertEqual(hs["wedge_ring2_half_angle_deg"],75.0)
   lv=hs["budget_narrowing"]["levels"]; self.assertGreaterEqual(len(lv),6); self.assertEqual([x["level"] for x in lv],list(range(len(lv)))); self.assertTrue(any(x["core_half_angle_deg"]<lv[0]["core_half_angle_deg"] for x in lv[1:])); self.assertTrue(any(x["width_scale"]<lv[0]["width_scale"] for x in lv[1:]))
   self.assertEqual(c["cycle"]["rollback"]["allow_config_change_on_resume"],True)
 def test_wedge_zone_semantics_and_no_half_disc(self):
  l0=float(C2["l0_mm"]); hc=C2["geometry"]["hole_center"]; tip=[0.58528308572,0.52396745978]; cap,s=self._cap(C2,tip); ctx={"enabled":True,"capsules":[cap],"hole_secondary_sectors":[s]} if False else {"enabled":True,"capsules":[cap],"hole_secondary_sectors":[s]}
  ux,uy=s["far_side_direction_xy"]; r=10*l0
  def q(deg,rad=r):
   a=math.radians(deg); return drv.predictive_target_at_point(ctx,l0,hc[0]+rad*(math.cos(a)*ux-math.sin(a)*uy),hc[1]+rad*(math.sin(a)*ux+math.cos(a)*uy))
  self.assertEqual(q(15)["zone"],"hole_secondary_sector_core"); self.assertAlmostEqual(q(15)["target_h_mm"],0.5*l0,places=12)
  self.assertEqual(q(45)["zone"],"hole_secondary_sector_ring1"); self.assertAlmostEqual(q(45)["target_h_mm"],1.0*l0,places=12)
  self.assertEqual(q(70)["zone"],"hole_secondary_sector_ring2"); self.assertAlmostEqual(q(70)["target_h_mm"],2.0*l0,places=12)
  self.assertIsNone(q(80)["target_h_mm"])  # half-disc cosine_min=0 removed
  self.assertIsNone(q(120)["target_h_mm"]) # back side untouched
  self.assertEqual(q(15,rad=s["sector_radius_mm"]+0.5*l0)["zone"],"hole_secondary_sector_ring1")
  self.assertEqual(q(15,rad=s["sector_radius_mm"]+2.0*l0)["zone"],"hole_secondary_sector_ring2")
 def test_v3_c6_jump_coverage_all_narrowing_levels(self):
  h=json.loads((BASE/"harvest_1432622_final_20261231/full_history.json").read_text())["rows"]
  for aid,expected in [("cycle06_att01_h0",3),("cycle06_att02_h0",56)]:
   row=next(x for x in h if x.get("attempt_id")==aid); pts=row["coverage_guard"]["damage_outside_refined_new_node_xy_mm"];
   for lvl in C2["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]:
    cfg=copy.deepcopy(C2); hs=cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]; hs["wedge_core_half_angle_deg"]=lvl["core_half_angle_deg"]; hs["wedge_ring1_half_angle_deg"]=lvl["ring1_half_angle_deg"]; hs["wedge_ring2_half_angle_deg"]=lvl["ring2_half_angle_deg"]
    cap,s=self._cap(cfg,[row["primary_tip_x_mm"],row["primary_tip_y_mm"]]); ctx={"enabled":True,"capsules":[cap],"hole_secondary_sectors":[s]}
    covered=0
    for x,y in pts:
     q=drv.predictive_target_at_point(ctx,C2["l0_mm"],x,y)
     if q.get("zone") in ("hole_secondary_sector_core","hole_secondary_sector_ring1","hole_secondary_sector_ring2"): covered+=1
    self.assertEqual(len(pts),expected); self.assertEqual(covered,expected,lvl)
 def test_next_obstacle_axis_radius(self):
  # Synthetic two-hole geometry: ray from tip left through hole0 hits hole1 before boundary.
  cfg=copy.deepcopy(C2); cfg["geometry"]["voids"]=[{"name":"h0","x":0.4,"y":0.5,"r":0.1},{"name":"h1","x":0.8,"y":0.5,"r":0.1}]
  secs=drv.build_hole_secondary_protection_sectors(cfg,[{"role":"primary","tip_xy_mm":[0.26,0.5]}])
  s=next(x for x in secs if x["hole_center_xy_mm"]==[0.4,0.5]); self.assertAlmostEqual(s["sector_radius_mm"],0.3,places=9); self.assertEqual(s["nearest_boundary_side"],"obstacle_1")
 def test_budget_narrowing_helper_preserves_core_and_strict_audit(self):
  cap,s=self._cap(C2,[0.58528308572,0.52396745978]); ctx={"enabled":True,"capsules":[cap],"hole_secondary_sectors":[s],"strict_incident_audit_marker":{"unchanged":True}}
  for lvl in C2["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]:
   out=abq.apply_v42_wedge_narrowing(ctx,lvl); c2=out["capsules"][0]
   self.assertEqual(out["strict_incident_audit_marker"],{"unchanged":True}); self.assertEqual(c2["core_h_mm"],s["core_h_mm"]); self.assertEqual(c2["ring1_h_mm"],float(C2["l0_mm"])); self.assertEqual(c2["ring2_h_mm"],2*float(C2["l0_mm"])); self.assertAlmostEqual(c2["wedge_core_cosine_min"],math.cos(math.radians(lvl["core_half_angle_deg"])),places=12); self.assertEqual(c2["wedge_narrowing_level"],lvl["level"])
 def test_resume_provenance_and_budgets(self):
  self.assertEqual(C2["cycle"]["rollback"]["resume_from_accepted_cycle"],4); self.assertEqual(C2["cycle"]["retained_peak_rf2_kN"],0.54724945); self.assertEqual(C3["cycle"]["rollback"]["resume_from_accepted_cycle"],1); self.assertEqual(C2["lineage_provenance"]["source_job_id"],"1432641"); self.assertEqual(C3["lineage_provenance"]["source_job_id"],"1432640"); self.assertEqual(abq.core.v2_element_budget_status(C2,14000)["status"],"within_target"); self.assertTrue(abq.core.v2_element_budget_status(C2,16001)["review_cap_exceeded"]); self.assertEqual(abq.core.v2_element_budget_status(C3,40000)["status"],"within_target"); self.assertTrue(abq.core.v2_element_budget_status(C3,50001)["review_cap_exceeded"])
if __name__=="__main__": unittest.main()
