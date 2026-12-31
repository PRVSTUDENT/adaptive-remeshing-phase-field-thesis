import sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as drv

class TestDocumentedSnapAccept(unittest.TestCase):
    def setUp(self):
        self.cfg={"cycle":{"hold_gate_pct":5.0,"documented_snap_accept":{
            "enabled":True,"require_invariant_hold_across_halvings":True,
            "invariant_abs_tol_pct":5e-4,"require_healing_zero":True,
            "require_falling_rf2":True,"require_coverage_guard_passed":True,"disclose":True}}}
        self.metrics={"rf2_hold_end_jump_pct":-5.0098,"e_el_hold_end_jump_pct":0.0,
            "e_fr_hold_end_jump_pct":0.25,"rf2_hold_end_kN":0.405,"rf2_end_kN":0.403,
            "d_healing_count":0,"h_healing_count":0}
        self.donor={"rf2_kN":0.44558794}
        self.peak=0.77496236
        self.reasons=["RF2_HOLD_JUMP_-5.0098PCT_OUTSIDE_PM5PCT"]
        self.hist=[{"kind":"CYCLE_ATTEMPT","cycle":25,"attempt_id":"cycle25_att03_h0_r6",
            "halving_level":0,"coverage_enlarge_level":2,"rf2_hold_end_jump_pct":-5.0098}]
    def call(self,**kw):
        a=dict(history=self.hist,cycle=25,halving_level=1,coverage_enlarge_level=2,
               coverage_guard_passed=True,coverage_guard_enabled=True)
        a.update(kw)
        return drv.evaluate_documented_snap_accept(self.cfg,self.metrics,self.donor,self.peak,
                                                   self.reasons,**a)
    def test_invariant_halving_accept_records_exact_hold(self):
        out=self.call(); self.assertTrue(out["eligible"],out["reasons"])
        c=out["criteria"]
        self.assertEqual(c["rf2_hold_end_jump_pct_exact"],-5.0098)
        self.assertAlmostEqual(c["hold_jump_abs_excess_pct"],0.0098,places=8)
        self.assertTrue(c["invariant_hold_across_halvings"])
        self.assertTrue(c["rf2_falling"])
        self.assertEqual(len(c["prior_matching_attempts"]),1)
    def test_not_invariant_before_halving_retry(self):
        out=self.call(halving_level=0,history=[]); self.assertFalse(out["eligible"])
        self.assertIn("HOLD_JUMP_NOT_INVARIANT_ACROSS_HALVINGS",out["reasons"])
    def test_changed_jump_not_invariant(self):
        h=[dict(self.hist[0],rf2_hold_end_jump_pct=-5.6)]
        out=self.call(history=h); self.assertFalse(out["eligible"])
    def test_healing_nonzero_rejected(self):
        m=dict(self.metrics,d_healing_count=1)
        out=drv.evaluate_documented_snap_accept(self.cfg,m,self.donor,self.peak,self.reasons,
            history=self.hist,cycle=25,halving_level=1,coverage_enlarge_level=2,
            coverage_guard_passed=True,coverage_guard_enabled=True)
        self.assertFalse(out["eligible"]); self.assertIn("HEALING_NONZERO",out["reasons"])
    def test_rf_not_falling_rejected(self):
        m=dict(self.metrics,rf2_end_kN=0.45)
        out=drv.evaluate_documented_snap_accept(self.cfg,m,self.donor,self.peak,self.reasons,
            history=self.hist,cycle=25,halving_level=1,coverage_enlarge_level=2,
            coverage_guard_passed=True,coverage_guard_enabled=True)
        self.assertFalse(out["eligible"]); self.assertIn("RF2_NOT_FALLING",out["reasons"])
    def test_step2_recovery_above_hold_net_falling_accepted(self):
        m=dict(self.metrics,rf2_end_kN=0.41)
        out=drv.evaluate_documented_snap_accept(self.cfg,m,self.donor,self.peak,self.reasons,
            history=self.hist,cycle=25,halving_level=1,coverage_enlarge_level=2,
            coverage_guard_passed=True,coverage_guard_enabled=True)
        self.assertTrue(out["eligible"],out["reasons"])
        c=out["criteria"]
        self.assertTrue(c["rf2_falling"])
        self.assertTrue(c["rf2_hold_below_donor"])
        self.assertTrue(c["rf2_end_below_donor"])
        self.assertTrue(c["rf2_step2_recovery_above_hold_observed"])
    def test_coverage_failed_rejected(self):
        out=self.call(coverage_guard_passed=False); self.assertFalse(out["eligible"])
        self.assertIn("COVERAGE_GUARD_NOT_PASSED",out["reasons"])
    def test_non_hold_breach_rejected(self):
        out=drv.evaluate_documented_snap_accept(self.cfg,self.metrics,self.donor,self.peak,
            ["COVERAGE_DAMAGE_OUTSIDE_REFINED_1"],history=self.hist,cycle=25,halving_level=1,
            coverage_enlarge_level=2,coverage_guard_passed=True,coverage_guard_enabled=True)
        self.assertFalse(out["eligible"]); self.assertIn("BREACH_NOT_HOLD_JUMP_ONLY",out["reasons"])

if __name__=="__main__": unittest.main()
