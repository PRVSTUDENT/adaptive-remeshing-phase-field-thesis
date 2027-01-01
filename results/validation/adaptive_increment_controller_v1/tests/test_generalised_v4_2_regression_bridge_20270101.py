import json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq, autonomous_driver_abaqus as _ab
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json").read_text()); C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json").read_text())
# Validate the Repository-safe producer and all required V4.2 invariants remain covered by combined suites.
class TestV42RegressionBridge(unittest.TestCase):
 def test_v42_producer_repository_helper_and_python2_syntax(self):
  import ast
  src=(BASE/"live_odb_metrics_producer.py").read_text(encoding="utf-8"); self.assertIn("_lookup_repository_item",src); self.assertNotIn("fieldOutputs.get",src); tree=ast.parse(src)
  self.assertFalse(any(isinstance(n,(ast.Import,ast.ImportFrom)) and (getattr(n,"module","")=="__future__" or any(getattr(a,"name","")=="pathlib" for a in getattr(n,"names",[]))) for n in ast.walk(tree)))
  self.assertFalse(any(isinstance(n,(ast.JoinedStr,ast.AnnAssign)) for n in ast.walk(tree)))
  self.assertFalse(any(isinstance(n,ast.Attribute) and n.attr=="replace" and isinstance(n.value,ast.Name) and n.value.id=="os" for n in ast.walk(tree)))
 def test_v42_wedge_no_cosine_min_zero_and_radius_policy(self):
  for c in (C2,C3):
   hs=c["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]; self.assertTrue(hs["wedge_enabled"]); self.assertNotIn("far_side_cosine_min",hs); self.assertEqual(hs["wedge_axis_policy"],"tip_through_obstacle_center_to_nearest_far_side_boundary_or_next_obstacle")
 def test_v42_budget_levels_record_and_monotonic(self):
  for c in (C2,C3):
   lv=c["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]["budget_narrowing"]["levels"]
   self.assertEqual([x["level"] for x in lv],list(range(7))); self.assertEqual(lv[-1]["elems_hint_target"] if "elems_hint_target" in lv[-1] else None,None)
   for a,b in zip(lv,lv[1:]): self.assertLessEqual(b["core_half_angle_deg"],a["core_half_angle_deg"]); self.assertLessEqual(b["width_scale"],a["width_scale"])
if __name__=="__main__": unittest.main()
