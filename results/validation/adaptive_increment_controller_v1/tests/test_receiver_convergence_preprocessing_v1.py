#!/usr/bin/env python3
"""Saved-evidence regression tests for Case3 PB 1431901 receiver h-guard cap exhaustion and nonfatal preprocessing failure."""
from __future__ import annotations
import json,sys,tempfile,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core, autonomous_driver_abaqus as ab
EV=BASE/"c3_pb_r2_1431901_harvest_20261229/evidence"

class TestReceiverConvergence(unittest.TestCase):
    def test_01_case3_pb_enlarge5_receiver_iteration_headroom(self):
        cfg=json.loads((EV/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
        log=(EV/"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2.log").read_text(encoding="utf-8")
        self.assertIn("DONOR_H_GUARD_UNSATISFIED",log)
        self.assertIn("iterations_used=13",log)
        self.assertIn("0.146325",log)
        eff,meta=ab.coverage_guard_enlarged_cfg(cfg,5)
        rg=eff["cycle"]["refinement"]["red_green"]
        # Failure occurred at cap 13 with h ratio needing one extra local pass; PB convergence
        # gives two extra passes per enlarge level (base 8 + 2*5 = 18 cap).
        self.assertGreaterEqual(int(rg["max_refinement_iterations"]),18)
        self.assertGreaterEqual(int(rg["allowed_max_level"]),18)
        self.assertGreaterEqual(int(meta["max_refinement_iterations_after"]),18)

    def test_02_preprocessing_receiver_failure_is_nonfatal(self):
        class Dummy(ab.AbaqusBackend):
            def __init__(self): pass
            def prepare_cycle_attempt(self,cfg,run_dir,request):
                raise RuntimeError("DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.146325 > allowed 0.1425")
        cfg=json.loads((EV/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
        with tempfile.TemporaryDirectory() as td:
            res=Dummy().run_cycle_attempt(cfg,Path(td),{"attempt_id":"cycle05_att06_h0_r1","cycle":5})
        self.assertEqual(res.get("solver_status"),"SOLVER_FAILED")
        self.assertEqual(res.get("metrics",{}).get("failure_phase"),"PREPROCESSING")
        self.assertIn("DONOR_H_GUARD_UNSATISFIED",str(res.get("metrics",{}).get("failure_reason")))
        self.assertIsNone(res.get("state"))

if __name__=="__main__": unittest.main()
