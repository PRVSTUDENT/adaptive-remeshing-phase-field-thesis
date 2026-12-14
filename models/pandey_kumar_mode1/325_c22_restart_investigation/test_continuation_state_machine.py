# -*- coding: utf-8 -*-
"""Offline regression suite for the corrected continuation state machine.
Fixtures mirror authentic DET-1/2/3 + historical local outcomes. Zero execution."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from continuation_state_machine import classify_cycle, may_remesh_at_same_state

results = []
def record(tid, ok, detail):
    results.append({"id": tid, "pass": bool(ok), "detail": detail})
    print("%s %s %s" % ("PASS" if ok else "FAIL", tid, detail))

# T1 DET-1 partial: NOT COMPLETED, accepted exist (12 in Step-2 path incl donor-side) -> PARTIAL, no advance
s, adv, _ = classify_cycle("NOT_COMPLETED", 11, 0.0, 0.0000214, True, True)
record("T1-DET1-partial", s == "PARTIAL_WITH_ACCEPTED_CHECKPOINT" and adv is False, s)

# T2 freeze-creep: repeated PARTIAL states -> remesh guard blocks
seq = ["PARTIAL_WITH_ACCEPTED_CHECKPOINT"] * 5
record("T2-freeze-creep", may_remesh_at_same_state(seq) is False, "5 partials -> no remesh permission")

# T3 DET-2 completion: COMPLETED + progressed -> advance (LPF=1 NOT fracture)
s, adv, _ = classify_cycle("COMPLETED", 483, 1.0, 0.0099, True, True)
record("T3-DET2-complete", s == "COMPLETED_WITH_QUALIFIED_ADVANCEMENT" and adv is True, s)

# T4 DET-3 completion (with cutbacks recovered): advance subject to gates
s, adv, _ = classify_cycle("COMPLETED", 519, 1.0, 0.0099, True, True)
record("T4-DET3-complete", s == "COMPLETED_WITH_QUALIFIED_ADVANCEMENT" and adv is True, s)

# T5 Exit0 trap: verdict comes from solver records; NOT_COMPLETED + rc0 must NOT complete
s, adv, _ = classify_cycle("NOT_COMPLETED", 0, 0.0, 0.0, True, True)
record("T5-exit0-trap", s == "FAILED_WITHOUT_ACCEPTED_CHECKPOINT" and adv is False, s)

# T6 rejected trial after accepted: only accepted count passed in -> partial preserved, no advance on NOT_COMPLETED
s, adv, _ = classify_cycle("NOT_COMPLETED", 3, 0.001, 0.0, True, True)
record("T6-rejected-trial", s == "PARTIAL_WITH_ACCEPTED_CHECKPOINT" and adv is False, s)

# T7 legitimate RIKS snap-back: u decreases but arc progresses -> advance allowed
s, adv, _ = classify_cycle("COMPLETED", 40, 0.05, -0.002, True, True)
record("T7-snapback", s == "COMPLETED_WITH_QUALIFIED_ADVANCEMENT" and adv is True, s + " (snap-back not rejected)")

# T8 failed transfer continuity -> rejected even if solver completed+progressed
s, adv, _ = classify_cycle("COMPLETED", 100, 0.5, 0.005, False, True)
record("T8-transfer-fail", s == "TRANSFER_REEQUILIBRATION_REJECTED" and adv is False, s)

# T9 missing authentic history/RF provenance -> gate rejected (blocked, explicit)
s, adv, _ = classify_cycle("COMPLETED", 100, 0.5, 0.005, True, False)
record("T9-missing-provenance", s == "TRANSFER_REEQUILIBRATION_REJECTED" and adv is False, s)

# T10 crack at hole w/o separation: completion_candidate=False -> normal classification (no fracture claim)
s, adv, _ = classify_cycle("COMPLETED", 200, 0.4, 0.01, True, True, completion_candidate=False)
record("T10-hole-arrival", s == "COMPLETED_WITH_QUALIFIED_ADVANCEMENT" and adv is True, s + " (no fracture inference)")

# T11 post-severance observation-only: candidate recorded, advancement still governed by solver/gates, no auto-terminate semantics
s, adv, _ = classify_cycle("COMPLETED", 300, 0.6, 0.01, True, True, completion_candidate=True)
record("T11-observation-only", s == "FRACTURE_COMPLETION_CANDIDATE" and adv is False, s + " (observation only)")

# T12 duplicate/ambiguous identity handled upstream; completed-without-progress cannot loop
s, adv, _ = classify_cycle("COMPLETED", 0, 0.0, 0.0, True, True)
record("T12-no-progress-complete", s == "COMPLETED_WITHOUT_QUALIFIED_ADVANCEMENT" and adv is False, s)

# T13 resource limited dominates
s, adv, _ = classify_cycle("COMPLETED", 100, 0.5, 0.005, True, True, resource_limited=True)
record("T13-resource", s == "RESOURCE_LIMITED" and adv is False, s)

npass = sum(1 for r in results if r["pass"])
print("TOTAL %d/%d PASS" % (npass, len(results)))
import json
outp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CONTINUATION_SM_REGRESSION_TESTS.json")
json.dump({"suite": "corrected-continuation-state-machine", "passed": npass, "total": len(results), "tests": results}, open(outp, "w"), indent=1)
sys.exit(0 if npass == len(results) else 1)
