import json,math,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json").read_text()); C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json").read_text())
class TestV42SteppingCost(unittest.TestCase):
 def test_case3_cycle1_3847_explained_and_linear_hold_fix(self):
  old=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json").read_text())
  u0,u1=0.042878874,0.055378874
  oldres=abq.plan_step2_subdivision(old["cycle"],u0,u1,80,1e-5)
  self.assertEqual(oldres["step2_num_increments"],3847); self.assertAlmostEqual(oldres["step2_max_amplitude_slope_per_time"],0.6944948,places=6); self.assertAlmostEqual(oldres["step2_max_amplitude_slope_per_time"]/0.2257,3.076,places=2)
  newres=abq.plan_step2_subdivision(C3["cycle"],u0,u1,80,1e-5)
  self.assertEqual(newres["step2_num_increments"],1250); self.assertLessEqual(newres["step2_max_u2_increment_mm_bound"],1e-5+1e-14)
  h1=abq.plan_step2_subdivision(C3["cycle"],u0,0.049128874,80,1e-5); self.assertEqual(h1["step2_num_increments"],625)
  coarse=abq.plan_step2_subdivision(C3["cycle"],u0,0.049128874,40,2e-5); self.assertEqual(coarse["step2_num_increments"],313)
  inc=abq.plan_step2_inc_limit(C3["cycle"],u0,u1,80,1e-5); self.assertEqual(inc["step2_inc_limit_required"],1250); self.assertGreaterEqual(inc["step2_inc_limit"],1250+100)
 def test_coarse_activates_when_triggers_clear_and_auto_reentry(self):
  cfg=C2
  def row(c,rf,tx=0.3,ty=0.3,sec=0,n=100): return {"kind":"CYCLE_ATTEMPT","cycle":c,"attempt_id":f"c{c}","accepted":True,"rf2_end_kN":rf,"primary_tip_x_mm":tx,"primary_tip_y_mm":ty,"secondary_damage_component_count":sec,"nodes_d_ge_0p5":n}
  donor={"kind":"COARSE_DONOR","rf2_kN":0.46,"primary_tip_x_mm":0.5,"primary_tip_y_mm":0.5,"nodes_d_ge_0p5":50}
  h=[donor,row(1,0.54),row(2,0.47),row(3,0.45)]
  st=drv.evaluate_accuracy_controlled_stepping(cfg,h); self.assertEqual(st["phase"],"coarse"); self.assertEqual(st["adaptive_weight"],1.0); self.assertEqual(st["reasons"],[]); self.assertAlmostEqual(st["advance_factor"],1.25); self.assertAlmostEqual(st["step2_max_u2_increment_mm"],2e-5)
  h2=h+[row(4,0.47,sec=1)]; st2=drv.evaluate_accuracy_controlled_stepping(cfg,h2); self.assertEqual(st2["phase"],"fine"); self.assertIn("NEW_DISCONNECTED_HOTSPOT",st2["reasons"])
  h3=h+[row(4,0.47,n=300)]; st3=drv.evaluate_accuracy_controlled_stepping(cfg,h3); self.assertEqual(st3["phase"],"fine"); self.assertIn("RAPID_DAMAGE_GROWTH",st3["reasons"])
  h4=h+[row(4,0.49)]; st4=drv.evaluate_accuracy_controlled_stepping(cfg,h4); self.assertEqual(st4["phase"],"fine"); self.assertTrue(st4["rf_rising_after_fall"]); self.assertIn("RF_RISING_AFTER_FALL",st4["reasons"])
  h5=h+[row(4,0.45)]; st5=drv.evaluate_accuracy_controlled_stepping(cfg,h5); self.assertEqual(st5["phase"],"coarse")
 def test_slope_noise_deadband_and_missing_tip_fallback(self):
  cfg=C2; donor={"kind":"COARSE_DONOR","rf2_kN":0.46,"nodes_d_ge_0p5":50}
  r1={"kind":"CYCLE_ATTEMPT","cycle":1,"attempt_id":"c1","accepted":True,"rf2_end_kN":0.54,"tip_x_mm":0.3,"tip_y_mm":0.3,"nodes_d_ge_0p5":100}
  r2=dict(r1,cycle=2,attempt_id="c2",rf2_end_kN=0.47); r3=dict(r1,cycle=3,attempt_id="c3",rf2_end_kN=0.4702); r4=dict(r1,cycle=4,attempt_id="c4",rf2_end_kN=0.4699)
  st=drv.evaluate_accuracy_controlled_stepping(cfg,[donor,r1,r2,r3,r4]); self.assertEqual(st["phase"],"coarse"); self.assertFalse(st["slope_sign_change"])
  st_missing=drv.evaluate_accuracy_controlled_stepping(cfg,[donor,{"kind":"CYCLE_ATTEMPT","cycle":1,"attempt_id":"c1","accepted":True,"rf2_end_kN":0.54,"nodes_d_ge_0p5":100}])
  self.assertNotIn("TIP_WITHIN_6L0_OF_BOUNDARY",st_missing["reasons"])
 def test_config_linear_hold_policy_and_plain_ramp_retained_in_v41(self):
  for c in (C2,C3):
   self.assertEqual(c["cycle"]["step2_ramp"],"linear_hold"); stp=c["cycle"]["predictive_refinement"]["v4"]["stepping"]; self.assertEqual(stp["solver_increment_policy"],"damage_growth_adaptive_linear_hold_ramp"); self.assertAlmostEqual(stp["triggers"]["rf_slope_deadband_fraction_of_peak"],0.005)
  old=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json").read_text()); self.assertEqual(old["cycle"]["step2_ramp"],"cosine")
if __name__=="__main__": unittest.main()
