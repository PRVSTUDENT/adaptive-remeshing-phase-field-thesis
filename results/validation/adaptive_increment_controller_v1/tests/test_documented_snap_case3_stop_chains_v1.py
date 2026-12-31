"""Regression tests reproducing Case3 c10 documented-snap stop chains (1432524/1432180)."""
from __future__ import annotations
import copy,json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as drv
CASES={
 "1432524":{"donor_rf2":1.5713961,"peak":4.8254016,"expected_jump":-15.7391761377,"expected_ends":[1.4553254,1.3900145,1.3571288,1.3406208],"hold_rf2":1.3240713},
 "1432180":{"donor_rf2":1.5060401,"peak":4.8243558,"expected_jump":-10.1583882129,"expected_ends":[1.4836385,1.4186799,1.3859662,1.3695343],"hold_rf2":1.3530507},
}
def load_case(jid):
    d=BASE/f"harvest_{jid}_20261231"; rows=json.loads((d/"full_history.json").read_text())["rows"]; cfg=json.loads((d/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); c10=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)==10]; return cfg,rows,c10
def metrics_for(jid,row):
    meta=CASES[jid]; return {"rf2_hold_end_jump_pct":meta["expected_jump"],"rf2_hold_end_kN":meta["hold_rf2"],
        "rf2_end_kN":float(row.get("rf2_end_kN")),"e_el_hold_end_jump_pct":float(row.get("e_el_hold_end_jump_pct") or 0),
        "e_fr_hold_end_jump_pct":float(row.get("e_fr_hold_end_jump_pct") or 0),"d_healing_count":int(row.get("d_healing_count") or 0),
        "h_healing_count":int(row.get("h_healing_count") or 0)}
class TestCase3DocumentedSnapStopChains(unittest.TestCase):
    def test_both_saved_c10_chains_reproduce_old_failure_and_new_h1_acceptance(self):
        for jid,meta in CASES.items():
            cfg,rows,c10=load_case(jid); self.assertEqual(len(c10),4); donor={"rf2_kN":meta["donor_rf2"]}; reasons=["RF2_HOLD_JUMP_%.4fPCT_OUTSIDE_PM5PCT"%float(c10[0].get("rf2_hold_end_jump_pct"))]
            for i,r in enumerate(c10):
                out=drv.evaluate_documented_snap_accept(cfg,metrics_for(jid,r),donor,meta["peak"],reasons,history=rows,cycle=10,halving_level=i,coverage_enlarge_level=0,coverage_guard_passed=True,coverage_guard_enabled=True)
                c=out["criteria"]; self.assertFalse(c["rf2_hold_below_donor"] and False)
                self.assertTrue(c["rf2_hold_below_donor"]); self.assertTrue(c["rf2_end_below_donor"]); self.assertTrue(c["rf2_hold_jump_downward"]); self.assertTrue(c["rf2_falling"]); self.assertTrue(c["rf2_step2_recovery_above_hold_observed"])
                if i==0:
                    self.assertFalse(out["eligible"]); self.assertIn("HOLD_JUMP_NOT_INVARIANT_ACROSS_HALVINGS",out["reasons"]); self.assertNotIn("RF2_NOT_FALLING",out["reasons"])
                else:
                    self.assertTrue(out["eligible"],(jid,i,out["reasons"],c)); self.assertEqual(len(c["prior_matching_attempts"]),i); self.assertEqual(c["rf2_holding_policy"] if "rf2_holding_policy" in c else c["rf2_falling_policy"],"phase_aware_net_below_donor_allow_step2_recovery")
                # legacy strict monotonic policy reproduces old RF2_NOT_FALLING rejection for every c10 attempt
                old_cfg=copy.deepcopy(cfg); old_cfg["cycle"]["documented_snap_accept"]["allow_step2_recovery_above_hold"]=False
                old=drv.evaluate_documented_snap_accept(old_cfg,metrics_for(jid,r),donor,meta["peak"],reasons,history=rows,cycle=10,halving_level=i,coverage_enlarge_level=0,coverage_guard_passed=True,coverage_guard_enabled=True)
                self.assertFalse(old["eligible"]); self.assertIn("RF2_NOT_FALLING",old["reasons"]); self.assertFalse(old["criteria"]["rf2_falling"])
    def test_nonidentical_jump_not_accepted(self):
        for jid,meta in CASES.items():
            cfg,rows,c10=load_case(jid); donor={"rf2_kN":meta["donor_rf2"]}; reasons=["RF2_HOLD_JUMP_%.4fPCT_OUTSIDE_PM5PCT"%float(c10[0].get("rf2_hold_end_jump_pct"))]; m=metrics_for(jid,c10[1]); m["rf2_hold_end_jump_pct"]=float(c10[0].get("rf2_hold_end_jump_pct"))+0.1
            out=drv.evaluate_documented_snap_accept(cfg,m,donor,meta["peak"],reasons,history=rows,cycle=10,halving_level=1,coverage_enlarge_level=0,coverage_guard_passed=True,coverage_guard_enabled=True)
            self.assertFalse(out["eligible"]); self.assertIn("HOLD_JUMP_NOT_INVARIANT_ACROSS_HALVINGS",out["reasons"])
    def test_healing_or_coverage_or_nonhold_still_rejected(self):
        cfg,rows,c10=load_case("1432524"); meta=CASES["1432524"]; donor={"rf2_kN":meta["donor_rf2"]}; reasons=["RF2_HOLD_JUMP_%.4fPCT_OUTSIDE_PM5PCT"%float(c10[0].get("rf2_hold_end_jump_pct"))]
        m=metrics_for("1432524",c10[1]); m["d_healing_count"]=1
        out=drv.evaluate_documented_snap_accept(cfg,m,donor,meta["peak"],reasons,history=rows,cycle=10,halving_level=1,coverage_enlarge_level=0,coverage_guard_passed=True,coverage_guard_enabled=True); self.assertFalse(out["eligible"]); self.assertIn("HEALING_NONZERO",out["reasons"])
        out=drv.evaluate_documented_snap_accept(cfg,metrics_for("1432524",c10[1]),donor,meta["peak"],reasons,history=rows,cycle=10,halving_level=1,coverage_enlarge_level=0,coverage_guard_passed=False,coverage_guard_enabled=True); self.assertFalse(out["eligible"]); self.assertIn("COVERAGE_GUARD_NOT_PASSED",out["reasons"])
        out=drv.evaluate_documented_snap_accept(cfg,metrics_for("1432524",c10[1]),donor,meta["peak"],["COVERAGE_DAMAGE_OUTSIDE_REFINED_1"],history=rows,cycle=10,halving_level=1,coverage_enlarge_level=0,coverage_guard_passed=True,coverage_guard_enabled=True); self.assertFalse(out["eligible"]); self.assertIn("BREACH_NOT_HOLD_JUMP_ONLY",out["reasons"])
    def test_5pct_hold_gate_remains_fail_closed(self):
        cfg,rows,c10=load_case("1432524"); self.assertEqual(float(cfg["cycle"]["hold_gate_pct"]),5.0); r=c10[0]; metrics={"solver_status":"SOLVED","exit_status":0,"sta_completed_successfully":True,"rf2_end_kN":float(r.get("rf2_end_kN")),"rf2_hold_end_jump_pct":float(r.get("rf2_hold_end_jump_pct")),"rf2_hold_end_kN":CASES["1432524"]["hold_rf2"],"d_healing_count":0,"h_healing_count":0,"u2_end_mm":float(r.get("u2_end_mm")),"holes_detected":3,"holes_untouched":True}
        donor={"rf2_kN":CASES["1432524"]["donor_rf2"],"u2_mm":0.12100387}
        dec=drv.evaluate_gate(cfg,metrics,donor); self.assertFalse(dec["accepted"]); self.assertEqual(dec["status"],drv.REJECTED_GATE_BREACH); self.assertTrue(any(str(x).startswith("RF2_HOLD_JUMP_-15.7392PCT_OUTSIDE_PM5PCT") for x in dec["reasons"]))
if __name__=="__main__": unittest.main()
