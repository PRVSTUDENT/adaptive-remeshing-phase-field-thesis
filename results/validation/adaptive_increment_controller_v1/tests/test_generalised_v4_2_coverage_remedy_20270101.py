import copy,json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq, live_odb_metrics_producer as prod
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_stepfix_cont_c4.json").read_text()); C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_stepfix_cont_c1.json").read_text())
NODES=[[0.5936076045036316,0.5479309558868408],[0.5951970815658569,0.5558510422706604],[0.5985247492790222,0.5509226322174072]]
class TestV42CoverageRemedy(unittest.TestCase):
 def test_producer_outputs_exact_outside_node_coordinates(self):
  nodes={3190:(0.5936076045036316,0.5479309558868408),3192:(0.5951970815658569,0.5558510422706604),3689:(0.5985247492790222,0.5509226322174072)}
  elems={39061:[3190,3192,3689]}
  obs=prod.compute_live_observation(nodes,elems,{39061:0.31227973103523254},0.0075,0.30,28)
  self.assertEqual(obs["damage_outside_refined_new_nodes"],3); self.assertEqual(obs["coarse_h_incident_elems"],1); self.assertEqual(len(obs["damage_outside_refined_new_node_xy_mm"]),3); self.assertEqual(len(obs["coarse_h_incident_node_xy_mm"]),3); self.assertEqual(obs["damage_outside_refined_new_node_ids"],[3190,3192,3689])
 def test_exact_coordinates_become_local_patch_centres_covering_3_of_3(self):
  raw={"damage_outside_refined_new_nodes":3,"damage_outside_refined_new_node_xy_mm":NODES,"damage_outside_refined_new_max_d":1.0,"coarse_h_incident_node_xy_mm":NODES,"tip_ahead_4l0_coarse_elems":0,"n_coarse_elems":0,"tip_to_coarse_refined_boundary_mm":0.0}
  spec=drv.build_coverage_local_patch_spec(C2,raw,patch_level=1)
  self.assertIsNotNone(spec); self.assertTrue(spec["enabled"]); self.assertAlmostEqual(spec["radius_mm"],float(C2["l0_mm"])); self.assertEqual(spec["policy"],drv.COVERAGE_ROLLBACK_LOCAL_PATCH); self.assertEqual(spec["sources"].get("damage_outside_refined"),3); self.assertGreaterEqual(len(spec["centers_mm"]),1)
  centers=spec["centers_mm"]; self.assertTrue(all(any(math.hypot(x-c[0],y-c[1])<=spec["radius_mm"]+1e-12 for c in centers) for x,y in NODES))
  self.assertEqual(drv.build_coverage_local_patch_spec(C2,{"damage_outside_refined_new_nodes":3},patch_level=1),None)
 def test_conservative_c5_mesh_budget_with_exact_patch(self):
  s=json.loads((BASE/"harvest_1432649_final_20270101/snapshot_c5.json").read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; els=list(s["quads"])+list(s["tris"]); centers=[[NODES[0][0],NODES[0][1]],[NODES[1][0],NODES[1][1]]]; l0=float(C2["l0_mm"]); touched=0
  for e in els:
   pts=[nodes[int(x)] for x in e[1:]]
   if any(min(math.hypot(x-c[0],y-c[1]) for c in centers)<=l0+1e-12 for x,y in pts): touched+=1
  self.assertEqual(len(els),13413); self.assertEqual(touched,61); conservative_added=4*touched; self.assertLessEqual(len(els)+conservative_added,14000); self.assertEqual(len(els)+conservative_added,13657)
 def test_wedge_widen_remedy_levels_and_strict_core_unchanged(self):
  for c in (C2,C3):
   wr=c["coverage_guard"]["wedge_widen_remedy"]; self.assertTrue(wr["enabled"]); lv=wr["levels"]; self.assertEqual([x["remedy_level"] for x in lv],[1,2,3]); self.assertEqual([x["budget_narrowing_level"] for x in lv],[4,3,2]); self.assertGreater(lv[0]["width_scale"],lv[1]["width_scale"]); self.assertGreater(lv[1]["width_scale"],lv[2]["width_scale"]); self.assertEqual(c["coverage_guard"]["local_patch"]["max_local_patches"],4)
  l0=float(C2["l0_mm"]); tip=[0.58528308572,0.52396745978]; hs=C2["cycle"]["predictive_refinement"]["v4"]["secondary_hole_protection"]; secs=drv.build_hole_secondary_protection_sectors(C2,[{"role":"primary","tip_xy_mm":tip}]); s=secs[0]; cap={**s,"kind":"disc","origin_xy_mm":s["hole_center_xy_mm"],"direction_xy":s["far_side_direction_xy"],"ahead_length_mm":s["sector_radius_mm"],"lateral_half_width_mm":s["sector_radius_mm"],"behind_length_mm":s["sector_radius_mm"],"ring1_h_mm":l0,"ring2_h_mm":2*l0}; ctx={"enabled":True,"capsules":[cap],"hole_secondary_sectors":[s],"strict_incident_audit_marker":{"unchanged":True}}; base_levels={int(x["level"]):x for x in hs["budget_narrowing"]["levels"]}
  for rem in C2["coverage_guard"]["wedge_widen_remedy"]["levels"]:
   lv=copy.deepcopy(base_levels[int(rem["budget_narrowing_level"])]); out=abq.apply_v42_wedge_narrowing(ctx,lv); cap2=out["capsules"][0]; self.assertEqual(out["strict_incident_audit_marker"],{"unchanged":True}); self.assertEqual(cap2["core_h_mm"],s["core_h_mm"]); self.assertEqual(cap2["ring1_h_mm"],l0); self.assertEqual(cap2["ring2_h_mm"],2*l0); self.assertAlmostEqual(cap2["wedge_core_cosine_min"],math.cos(math.radians(lv["core_half_angle_deg"])),places=12)
 def test_backend_early_abort_metrics_preserve_coordinates_and_no_terminal_without_exhaustion(self):
  src=(BASE/"autonomous_driver_abaqus.py").read_text(encoding="utf-8"); self.assertIn('"damage_outside_refined_new_node_xy_mm": list(obs.get("damage_outside_refined_new_node_xy_mm") or [])',src); self.assertIn("remedy_req = request.get(\"coverage_wedge_remedy\")",src)
  dsrc=(BASE/"autonomous_driver_v1.py").read_text(encoding="utf-8"); self.assertIn("coverage_guard_wedge_widen_remedy_retry",dsrc); self.assertIn("remedies_exhausted=True",dsrc); self.assertIn('"coverage_wedge_remedy_level": int(self.coverage_wedge_remedy_level)',dsrc)
if __name__=="__main__": unittest.main()
