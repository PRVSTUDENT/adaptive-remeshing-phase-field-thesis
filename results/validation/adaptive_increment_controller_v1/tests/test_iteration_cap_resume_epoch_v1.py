#!/usr/bin/env python3
"""Saved Case3 R10 1431899 history regression: iteration cap budget must count current resume epoch only."""
from __future__ import annotations
import json,sys,unittest
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path: sys.path.insert(0,str(BASE))
import autonomous_driver_v1 as core
EV=BASE/"c3_r10_1431899_harvest_20261229/evidence"

class TestIterationCapResumeEpoch(unittest.TestCase):
    def test_01_budget_is_per_resume_epoch_on_saved_r10_history(self):
        rows=json.loads((EV/"full_history.json").read_text(encoding="utf-8"))["rows"]
        cp=json.loads((EV/"checkpoint.json").read_text(encoding="utf-8"))
        d=object.__new__(core.AutonomousDriver); d.history=rows; d.resume_epoch=int(cp["resume_epoch"])
        all_attempts=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("status")!="INTERRUPTED_BEFORE_COMMIT_FOUND_AT_RESUME"]
        epoch_attempts=[r for r in all_attempts if int(r.get("resume_epoch") or 0)==d.resume_epoch]
        self.assertEqual(len(all_attempts),100)
        self.assertEqual(len(epoch_attempts),6)
        self.assertEqual(d._cycle_attempts_used(),6)

    def test_02_epoch_zero_counts_current_fresh_attempts(self):
        rows=[{"kind":"CYCLE_ATTEMPT","status":"ACCEPTED","resume_epoch":0},{"kind":"CYCLE_ATTEMPT","status":"REJECTED_COVERAGE_GUARD","resume_epoch":0},{"kind":"CYCLE_ATTEMPT","status":"ACCEPTED","resume_epoch":1}]
        d=object.__new__(core.AutonomousDriver); d.history=rows; d.resume_epoch=0
        self.assertEqual(d._cycle_attempts_used(),2)

if __name__=="__main__": unittest.main()
