import json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as drv
CFG=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v3_r1.json").read_text())
HIST=json.loads((BASE/"harvest_1432575_20261231/full_history.json").read_text())["rows"]
class TestPredictiveV3(unittest.TestCase):
    def test_v3_config_retains_v2_and_sets_v3_features(self):
        self.assertEqual(drv._predictive_v3_enabled(CFG),True)
        pc=CFG["cycle"]["predictive_refinement"]; v2=pc["v2"]; v3=pc["v3"]
        self.assertTrue(v2["enabled"]); self.assertTrue(v2["rebuild_from_base_mesh"]); self.assertAlmostEqual(v2["wake_half_width_l0_mult"],1.5)
        self.assertEqual(v2["element_budget"]["target_max"],14000); self.assertEqual(v2["element_budget"]["review_max"],16000)
        self.assertTrue(v3["presolve_audit"]["enabled"]); self.assertTrue(v3["early_abort"]["enabled"]); self.assertAlmostEqual(v3["presolve_audit"]["margin_l0_mult"],4.0)
        self.assertEqual(CFG["cycle"]["step2_num_increments"],40); self.assertAlmostEqual(CFG["cycle"]["step2_max_u2_increment_mm"],2e-5)
        self.assertTrue(CFG["cycle"]["documented_snap_accept"]["enabled"]); self.assertAlmostEqual(CFG["cycle"]["hold_gate_pct"],5.0); self.assertAlmostEqual(CFG["cycle"]["severance"]["rf2_fraction_of_peak"],0.05)
    def test_presolve_audit_enlarges_before_solve(self):
        pc=CFG["cycle"]["predictive_refinement"]
        tip={"component_id":"primary","role":"primary","tip_xy_mm":[0.5,0.5],"growth_rate_mm_per_mm":100.0,"direction_xy":[1.0,0.0],"direction_uncertain":False,"direction_samples":4,"ahead_length_mm":0.075,"lateral_half_width_mm":0.0225,"predicted_extension_mm":0.06,"kind":"capsule"}
        tips=[dict(tip)]; caps=drv.build_predictive_capsules(tips,CFG)
        out=drv.audit_presolve_predictive_coverage(CFG,tips,caps,0.0006)
        self.assertTrue(out["enabled"]); self.assertEqual(out["enlarged_count"],1); d=out["decisions"][0]
        self.assertTrue(d["enlarged_before_solve"]); self.assertAlmostEqual(d["required_ahead_mm"],0.06+4*0.0075,places=9)
        self.assertAlmostEqual(caps[0]["ahead_length_mm"],d["required_ahead_mm"],places=9)
        self.assertGreaterEqual(caps[0]["lateral_half_width_mm"],0.3*caps[0]["ahead_length_mm"])
    def test_presolve_audit_no_enlarge_when_covered(self):
        tip={"component_id":"primary","role":"primary","tip_xy_mm":[0.5,0.5],"growth_rate_mm_per_mm":0.0,"direction_xy":[1.0,0.0],"direction_uncertain":False,"direction_samples":4,"ahead_length_mm":0.075,"lateral_half_width_mm":0.0225,"predicted_extension_mm":0.0,"kind":"capsule"}
        tips=[dict(tip)]; caps=drv.build_predictive_capsules(tips,CFG); p0=caps[0]["ahead_length_mm"]
        out=drv.audit_presolve_predictive_coverage(CFG,tips,caps,0.0006)
        self.assertEqual(out["enlarged_count"],0); self.assertAlmostEqual(caps[0]["ahead_length_mm"],p0)
    def test_early_abort_damage_outside_threshold(self):
        out=drv.evaluate_early_abort_monitor(CFG,[{"increment":10,"damage_outside_refined_new_nodes":2,"damage_outside_refined_new_max_d":0.31,"tip_ahead_4l0_coarse_elems":0}])
        self.assertTrue(out["abort"]); self.assertTrue(any("EARLY_ABORT_DAMAGE_OUTSIDE_REFINED_2_NODES_MAXD_0.3100" in r for r in out["reasons"])); self.assertEqual(out["remedy"],"local_patch_then_enlarge_before_resolve")
    def test_early_abort_below_threshold_and_coarse_ahead(self):
        out=drv.evaluate_early_abort_monitor(CFG,[{"increment":10,"damage_outside_refined_new_nodes":2,"damage_outside_refined_new_max_d":0.29}])
        self.assertFalse(out["abort"])
        out=drv.evaluate_early_abort_monitor(CFG,[{"increment":11,"tip_ahead_4l0_coarse_elems":1}])
        self.assertTrue(out["abort"]); self.assertIn("increment",out); self.assertEqual(out["increment"],11)
        out=drv.evaluate_early_abort_monitor(CFG,[{"increment":12,"coarse_h_incident_elems":3}])
        self.assertTrue(out["abort"]); self.assertTrue(any("COARSE_H_INCIDENT_3" in r for r in out["reasons"]))
    def test_early_abort_disabled_returns_no_abort(self):
        import copy
        c=copy.deepcopy(CFG); c["cycle"]["predictive_refinement"]["early_abort"]["enabled"]=False
        self.assertFalse(drv.evaluate_early_abort_monitor(c,[{"damage_outside_refined_new_nodes":5,"damage_outside_refined_new_max_d":1.0}])["abort"])
    def test_v3_adaptive_no_subnominal_and_bounds(self):
        sel=drv.adaptive_advance_selection(CFG,HIST,0.0006)
        self.assertEqual(sel["policy"],"predictive_adaptive_advance_v3_nominal_or_larger_no_subnominal")
        self.assertGreaterEqual(sel["advance_mm"],0.0006-1e-12); self.assertLessEqual(sel["advance_mm"],0.0006*1.25+1e-12)
        self.assertAlmostEqual(sel["bounds_mm"][0],0.0006,places=12); self.assertAlmostEqual(sel["bounds_mm"][1],0.00075,places=12); self.assertFalse(sel["allow_subnominal_reduction"]); self.assertFalse(sel["rollback_preserved"])
        self.assertGreaterEqual(sel["factor"],1.0)
        # large rapid growth must keep nominal, never reduce to 0.5x/0.25x
        for ev in sel["events"]:
            self.assertNotIn(ev.get("action"),("reduce_factor",))
    def test_v3_adaptive_preserves_actual_gate_breach_rollback(self):
        sel=drv.adaptive_advance_selection(CFG,HIST,0.0003)
        self.assertEqual(sel["policy"],"predictive_adaptive_advance_v3_gate_breach_rollback_preserved")
        self.assertAlmostEqual(sel["advance_mm"],0.0003,places=12); self.assertTrue(sel["rollback_preserved"])
    def test_early_abort_feed_converts_to_coverage_failure_guard(self):
        metrics={"coverage_guard":{"enabled":True,"damage_outside_refined_new_nodes":2,"damage_outside_refined_new_max_d":0.31,"tip_ahead_4l0_coarse_elems":0,"n_coarse_elems":0}}
        cg=drv.evaluate_coverage_guard(CFG,metrics); self.assertFalse(cg["passed"]); self.assertTrue(any("COVERAGE_DAMAGE_OUTSIDE_REFINED_2_NODES_MAXD_0.3100" in r for r in cg["reasons"]))
if __name__=="__main__": unittest.main()
