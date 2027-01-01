import copy,json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv
CFG=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_generalised_r1.json").read_text())
l0=float(CFG["l0_mm"]); nom=float(CFG["cycle"]["u2_advance_mm"])
def row(c,rf,tipx=0.9,tipy=0.9,sec=0,nodes=100,accepted=True):
 return {"kind":"CYCLE_ATTEMPT","cycle":c,"attempt_id":f"c{c}","accepted":accepted,"rf2_end_kN":rf,"primary_tip_x_mm":tipx,"primary_tip_y_mm":tipy,"secondary_damage_component_count":sec,"nodes_d_ge_0p5":nodes}
def hist(*rows): return [{"kind":"COARSE_DONOR","cycle":0,"rf2_end_kN":0.46,"primary_tip_x_mm":0.5,"primary_tip_y_mm":0.5,"nodes_d_ge_0p5":50}]+list(rows)
class TestGeneralisedV4Stepping(unittest.TestCase):
 def test_initiation_fine(self):
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54)))
  self.assertEqual(st["phase"],"fine"); self.assertIn("PEAK_INITIATION_NOT_PASSED",st["reasons"]); self.assertAlmostEqual(st["advance_mm"],0.5*nom,places=12); self.assertEqual(st["step2_num_increments"],80); self.assertAlmostEqual(st["step2_max_u2_increment_mm"],1e-5)
 def test_coarse_stable_after_peak_passed(self):
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.45)))
  self.assertEqual(st["phase"],"coarse"); self.assertTrue(st["peak_passed"]); self.assertAlmostEqual(st["advance_mm"],1.25*nom,places=12); self.assertEqual(st["step2_num_increments"],40); self.assertAlmostEqual(st["step2_max_u2_increment_mm"],2e-5)
 def test_rf_rising_after_fall_reenters_fine(self):
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.49)))
  self.assertEqual(st["phase"],"fine"); self.assertTrue(st["rf_rising_after_fall"]); self.assertIn("RF_RISING_AFTER_FALL",st["reasons"])
 def test_new_hotspot_forces_fine(self):
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47,sec=0),row(3,0.45,sec=1)))
  self.assertEqual(st["phase"],"fine"); self.assertTrue(st["new_hotspot"]); self.assertIn("NEW_DISCONNECTED_HOTSPOT",st["reasons"])
 def test_obstacle_and_boundary_force_fine(self):
  hc=CFG["geometry"]["hole_center"]; r=CFG["geometry"]["hole_radius"]
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.45,tipx=hc[0]+r+0.001,tipy=hc[1])))
  self.assertEqual(st["phase"],"fine"); self.assertTrue(st["near_obstacle_or_boundary"]); self.assertIn("TIP_WITHIN_6L0_OF_OBSTACLE",st["reasons"])
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.45,tipx=0.999,tipy=0.9)))
  self.assertEqual(st["phase"],"fine"); self.assertIn("TIP_WITHIN_6L0_OF_BOUNDARY",st["reasons"])
 def test_rapid_damage_growth_forces_fine(self):
  st=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54,nodes=100),row(2,0.47,nodes=100),row(3,0.45,nodes=200)))
  self.assertEqual(st["phase"],"fine"); self.assertIn("RAPID_DAMAGE_GROWTH",st["reasons"])
 def test_coarse_to_fine_to_coarse_reentry(self):
  a=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.45))); b=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.49))); c=drv.evaluate_accuracy_controlled_stepping(CFG,hist(row(1,0.54),row(2,0.47),row(3,0.49),row(4,0.47),row(5,0.45)))
  self.assertEqual([a["phase"],b["phase"],c["phase"]],["coarse","fine","coarse"])
 def test_adaptive_rollback_preserved(self):
  h=hist(row(1,0.54),row(2,0.47),row(3,0.45)); sel=drv.adaptive_advance_selection(CFG,h,0.5*nom)
  self.assertTrue(sel["rollback_preserved"]); self.assertAlmostEqual(sel["advance_mm"],0.5*nom,places=12)
 def test_budget_gate(self):
  self.assertEqual(drv.v2_element_budget_status(CFG,14000)["status"]!="review_required",True); self.assertTrue(drv.v2_element_budget_status(CFG,16000+1).get("review_cap_exceeded") or drv.v2_element_budget_status(CFG,16001)["status"]!="within_target")
 def test_v4_sector_nonempty_build_predictive_context_regression(self):
  rows=json.loads((BASE/"harvest_1432575_20261231/full_history.json").read_text())["rows"]
  prefix=[r for r in rows if r.get("kind")=="COARSE_DONOR" or (r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)<=3 and r.get("accepted"))]
  ctx=drv.build_predictive_context(CFG,prefix,None,float(CFG["cycle"]["u2_advance_mm"]))
  self.assertTrue(ctx.get("enabled")); self.assertGreaterEqual(len(ctx.get("hole_secondary_sectors") or []),1)
if __name__=="__main__": unittest.main()
