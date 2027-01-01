import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq
C2V43=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_3_generalised_cont_c8.json").read_text())
class TestV43SectorFlip(unittest.TestCase):
 def test_01_c9_context_anchors_persisted_incoming_and_caps_backward_flip(self):
  cfg=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_cont_c4.json").read_text())
  rows=json.loads((BASE/"harvest_1432659_final_20270101/full_history.json").read_text())["rows"]
  idx=next(i for i,r in enumerate(rows) if r.get("attempt_id")=="cycle09_att01_h0_r2"); ctx=drv.build_predictive_context(cfg,rows[:idx+1],None,0.0003)
  s=ctx["hole_secondary_sectors"][0]; l0=float(cfg["l0_mm"]); hc=cfg["geometry"]["hole_center"]; hr=float(cfg["geometry"]["hole_radius"])
  self.assertTrue(s["sector_flip_prevented"]); self.assertTrue(s["backward_ray_forbidden"]); self.assertTrue(s["far_side_renucleation_detected"]); self.assertTrue(s["sector_radius_capped"])
  self.assertEqual(s["sector_anchor_source"],"persisted_prior_attempt_sector_direction")
  self.assertAlmostEqual(s["sector_radius_mm"],hr+6*l0,places=12)
  raw=(-0.9988375550432494,0.0482030977762191); d=s["far_side_direction_xy"]
  self.assertLess(raw[0]*d[0]+raw[1]*d[1],0.0)
  self.assertGreater(d[0]*0.39435571295323957+d[1]*0.918957872625912,0.999)
  for k in ("id","far_side_direction_xy","sector_radius_mm","core_h_mm","ring1_width_mm","ring2_width_mm","wedge_enabled","wedge_ring2_half_angle_deg"): self.assertIn(k,s)
 def test_02_normal_approach_not_capped_and_still_faces_through_hole(self):
  cfg=copy.deepcopy(C2V43); tip={"role":"primary","tip_xy_mm":[0.54,0.63]}
  s=drv.build_hole_secondary_protection_sectors(cfg,[tip],incoming_primary_tip_xy_mm=[0.50,0.60])[0]
  self.assertFalse(s["sector_flip_prevented"]); self.assertFalse(s["sector_radius_capped"]); self.assertFalse(s["far_side_renucleation_detected"])
  self.assertGreater(s["far_side_direction_xy"][0],0.5)
 def test_03_v43_config_steep_levels_core_strict_and_resume_c8(self):
  self.assertEqual(C2V43["cycle"]["rollback"]["resume_from_accepted_cycle"],8)
  self.assertEqual(C2V43["lineage_provenance"]["source_job_id"],"1432659")
  self.assertEqual(C2V43["lineage_provenance"]["accepted_attempt_id"],"cycle08_att01_h0_r2")
  hs=C2V43["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]; lv=hs["budget_narrowing"]["levels"]
  self.assertEqual([x["level"] for x in lv],list(range(7)))
  self.assertEqual([x["ring2_half_angle_deg"] for x in lv],[75.0,45.0,30.0,15.0,5.0,5.0,5.0])
  for x in lv: self.assertTrue(0.0<x["core_half_angle_deg"]<=x["ring1_half_angle_deg"]<=x["ring2_half_angle_deg"]<90.0)
  self.assertTrue(any(x["core_half_angle_deg"]<lv[0]["core_half_angle_deg"] for x in lv[1:])); self.assertTrue(any(x["width_scale"]<lv[0]["width_scale"] for x in lv[1:]))
  self.assertEqual(hs["core_h_over_l0"],0.5); self.assertEqual(hs["element_budget"],{"fail_closed_review":True,"review_max":16000,"target_max":14000})
 def test_04_narrowing_preserves_strict_core_and_requires_right_rim_capsule_core(self):
  cfg=C2V43; rows=json.loads((BASE/"harvest_1432659_final_20270101/full_history.json").read_text())["rows"]
  idx=next(i for i,r in enumerate(rows) if r.get("attempt_id")=="cycle09_att01_h0_r2"); ctx=drv.build_predictive_context(cfg,rows[:idx+1],None,0.0003)
  lv=cfg["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"][1]
  ctx2=abq.apply_v42_wedge_narrowing(ctx,lv); c2=next(c for c in ctx2["capsules"] if c["role"]=="secondary_hole_sector")
  self.assertEqual(c2["wedge_ring2_half_angle_deg"],45.0); self.assertAlmostEqual(c2["wedge_ring2_cosine_min"],math.cos(math.radians(45.0)),places=12)
  self.assertEqual(c2["core_h_mm"],0.5*float(cfg["l0_mm"])); self.assertEqual(c2["ring1_h_mm"],float(cfg["l0_mm"])); self.assertEqual(c2["ring2_h_mm"],2*float(cfg["l0_mm"]))
  q=drv.predictive_target_at_point(ctx2,float(cfg["l0_mm"]),0.75783168897,0.64479612934)
  self.assertEqual(q["zone"],"predictive_capsule_core"); self.assertAlmostEqual(q["target_h_mm"],0.5*float(cfg["l0_mm"]),places=12)
if __name__=="__main__": unittest.main()
