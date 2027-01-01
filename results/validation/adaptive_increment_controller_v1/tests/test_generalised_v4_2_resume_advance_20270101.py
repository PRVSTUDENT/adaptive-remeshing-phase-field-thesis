import json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv
C2=json.loads((BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_stepfix_cont_c4.json").read_text()); C3=json.loads((BASE/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_stepfix_cont_c1.json").read_text())
class TestV42ResumeAdvance(unittest.TestCase):
 def _hist_c3(self):
  h=json.loads((BASE/"preserve_1432640_c1_20270101/full_history.json").read_text())["rows"]
  out=[]; seen_acc=False
  for r in h:
   if r.get("kind")=="COARSE_DONOR": out.append(r)
   elif r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True and int(r.get("cycle") or 0)==1: out.append(r); break
   elif r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted") and int(r.get("cycle") or 0)==1: out.append(r)
  return out
 def _hist_c2(self):
  h=json.loads((BASE/"harvest_1432649_final_20270101/full_history.json").read_text())["rows"]
  out=[]; last=0
  for r in h:
   if r.get("kind")=="COARSE_DONOR": out.append(r); continue
   if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)<=4: out.append(r)
  return out
 def test_case3_explicit_resume_applies_fine_advance_not_nominal(self):
  h=self._hist_c3(); nom=float(C3["cycle"]["u2_advance_mm"]); self.assertAlmostEqual(nom,0.0125)
  ad=drv.resolve_attempt_adaptive_advance(C3,h,nom,halving_level=0); self.assertAlmostEqual(ad,0.00625,places=12); self.assertNotAlmostEqual(ad,nom)
  sel=drv.adaptive_advance_selection(C3,h); self.assertAlmostEqual(sel["advance_mm"],0.00625,places=12); self.assertEqual(sel["phase"],"fine")
 def test_case2_explicit_resume_applies_fine_advance_not_nominal(self):
  h=self._hist_c2(); nom=float(C2["cycle"]["u2_advance_mm"]); self.assertAlmostEqual(nom,0.0006)
  ad=drv.resolve_attempt_adaptive_advance(C2,h,nom,halving_level=0); self.assertAlmostEqual(ad,0.0003,places=12); self.assertNotAlmostEqual(ad,nom)
  sel=drv.adaptive_advance_selection(C2,h); self.assertAlmostEqual(sel["advance_mm"],0.0003,places=12); self.assertEqual(sel["phase"],"fine")
 def test_gate_rollback_preserved_and_accepted_transition_unchanged(self):
  h3=self._hist_c3(); n3=float(C3["cycle"]["u2_advance_mm"]); half=0.00625
  self.assertAlmostEqual(drv.resolve_attempt_adaptive_advance(C3,h3,half,halving_level=1),half,places=12)
  sel3=drv.adaptive_advance_selection(C3,h3); self.assertAlmostEqual(sel3["advance_mm"],drv.resolve_attempt_adaptive_advance(C3,h3,sel3["advance_mm"],halving_level=0),places=12)
  h2=self._hist_c2(); sel2=drv.adaptive_advance_selection(C2,h2); self.assertAlmostEqual(sel2["advance_mm"],drv.resolve_attempt_adaptive_advance(C2,h2,sel2["advance_mm"],halving_level=0),places=12)
  self.assertAlmostEqual(drv.resolve_attempt_adaptive_advance(C3,h3,0.015625,halving_level=1),0.00625,places=12)
 def test_explicit_resume_and_request_paths_call_resolver_before_request(self):
  src=(BASE/"autonomous_driver_v1.py").read_text(); self.assertIn("new_adv = resolve_attempt_adaptive_advance(",src); self.assertIn("adv_resolved = resolve_attempt_adaptive_advance(",src); self.assertLess(src.find("adv_resolved = resolve_attempt_adaptive_advance("),src.find('"advance_mm": adv, "target_u2_mm": target'))
if __name__=="__main__": unittest.main()
