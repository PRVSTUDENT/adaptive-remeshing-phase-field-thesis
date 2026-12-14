# -*- coding: utf-8 -*-
"""FC-01..FC-15 regression suite for the candidate fracture-completion detector.
Mocked/offline only: zero Abaqus, zero PBS. Run: python test_fracture_completion_detector.py
Historical replays consume the audited evolution/metrics JSONs read-only.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fracture_completion_detector import FractureCompletionDetector as Det

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
results = []
def record(tid, ok, detail):
    results.append({"id": tid, "pass": bool(ok), "detail": detail})
    print("%s %s %s" % ("PASS" if ok else "FAIL", tid, detail))

def mk(**kw):
    base = dict(step=2, increment=1, rf2=0.0, accepted=True, topology_verified=True,
                provenance_ok=True, transfer_collapsed=False)
    base.update(kw); return base

def newdet(**kw):
    kw.setdefault("enabled", True)
    return Det(**kw)

# FC-15 disabled-by-default: existing behavior unchanged
d = Det()
cls, _ = d.evaluate(mk())
record("FC-15", cls == "DISABLED", "default detector disabled -> %s" % cls)

# FC-04 pre-peak low RF (causal peak still ~RF itself) -> no completion
d = newdet()
for i, rf in enumerate([0.001, 0.01, 0.05]):
    cls, _ = d.evaluate(mk(increment=i + 1, rf2=rf))
record("FC-04", cls == "NOT_COMPLETE", "pre-peak low force correctly not complete")

# FC-05 low RF with intact ligament (topology False) -> no completion even after peak
d = newdet()
d.evaluate(mk(increment=1, rf2=4.3))
for i in (2, 3):
    cls, _ = d.evaluate(mk(increment=i, rf2=0.001, topology_verified=False))
record("FC-05", cls == "NOT_COMPLETE", "intact ligament blocks completion despite force drop")

# FC-08 rejected + duplicate states never count
d = newdet(confirmations_required=2)
d.evaluate(mk(increment=1, rf2=4.3))
c1, _ = d.evaluate(mk(increment=2, rf2=0.001))
c2, _ = d.evaluate(mk(increment=2, rf2=0.001))            # duplicate frame
c3, _ = d.evaluate(mk(increment=3, rf2=0.001, accepted=False))  # rejected trial
record("FC-08", c1 == "NOT_COMPLETE" and c2 == "NOT_COMPLETE" and c3 == "NOT_COMPLETE" and d._confirmations == 1,
       "dup/rejected excluded, confirmations=%d" % d._confirmations)

# FC-07 transfer-collapse never counts
d = newdet()
d.evaluate(mk(increment=1, rf2=4.3))
for i in (2, 3):
    cls, _ = d.evaluate(mk(increment=i, rf2=0.001, transfer_collapsed=True))
record("FC-07", cls == "NOT_COMPLETE" and d._confirmations == 0, "collapse states ineligible")

# FC-09 missing provenance -> INDETERMINATE
d = newdet()
d.evaluate(mk(increment=1, rf2=4.3))
cls, _ = d.evaluate(mk(increment=2, rf2=0.001, provenance_ok=False))
record("FC-09", cls == "INDETERMINATE", "missing provenance -> INDETERMINATE")

# FC-10 RIKS snap-back: nonmonotonic displacement irrelevant (order = acceptance order)
d = newdet(confirmations_required=2)
seq = [(1, 2.0, False), (2, 4.3, False), (3, 3.0, False), (4, 0.001, True), (5, 0.002, True)]
cls = None
for inc, rf, topo in seq:
    cls, _ = d.evaluate(mk(increment=inc, rf2=rf, topology_verified=topo))
record("FC-10", cls == "COMPLETE", "snap-back sequence completes only after 2 confirmations")

# FC-11 causality: prefix decisions identical with/without future states supplied later
def run_prefix(n):
    d = newdet(confirmations_required=2)
    seq = [mk(increment=1, rf2=4.3), mk(increment=2, rf2=0.001), mk(increment=3, rf2=0.001)]
    out = []
    for s in seq[:n]:
        out.append(d.evaluate(s)[0])
    return out
record("FC-11", run_prefix(2) == ["NOT_COMPLETE", "NOT_COMPLETE"] and run_prefix(3)[-1] == "COMPLETE",
       "prefix decisions causal/stable")

# FC-06 topology (CORRECTED fixture, R3-03): 2-node "elements" share only a
# single vertex, so under edge-adjacency they must NOT connect. Use genuine
# quads sharing EDGES for the bridged case. (Original vertex-only fixture
# failed after the adjacency correction - failure preserved in session log;
# fixture updated to the documented criterion, not the test weakened.)
elems = [(0, 1, 2, 3), (3, 4, 5, 6), (2, 3, 7, 8), (7, 8, 9, 10)]
coords = {i: (float(i), 0.0) for i in range(11)}
t1 = Det.separation_topology(elems, coords, [1.0, 1.0, 0.0, 0.0], {0}, {1}, {3}, 0.95)   # vertex-only link 0-1
t2 = Det.separation_topology(elems, coords, [1.0, 0.0, 1.0, 1.0], {0}, {2}, {3}, 0.95)   # shared-edge chain 0-2-3
record("FC-06", t1 is False and t2 is True, "vertex-only=%s shared-edge=%s (R3-03 corrected fixture)" % (t1, t2))

# FC-14 solver failure w/o fracture stays NOT_COMPLETE (detector never sees accepted terminal)
d = newdet()
d.evaluate(mk(increment=1, rf2=4.3))
cls, _ = d.evaluate(mk(increment=2, rf2=2.44))  # Ref-C/V1 death neighbourhood, topology False
record("FC-14", cls == "NOT_COMPLETE", "stall state not classified fracture")

# FC-13 restart persistence: serialize/restore mid-confirmation, no dup counting
d = newdet(confirmations_required=2)
d.evaluate(mk(increment=1, rf2=4.3))
d.evaluate(mk(increment=2, rf2=0.001))
d2 = Det.from_dict(d.to_dict())
c_dup, _ = d2.evaluate(mk(increment=2, rf2=0.001))
c_fin, _ = d2.evaluate(mk(increment=3, rf2=0.001))
record("FC-13", c_dup == "NOT_COMPLETE" and c_fin == "COMPLETE", "restart-safe dedup+persistence")

# FC-12 mocked orchestration: after COMPLETE, guard blocks all further cycle work
class MockOrch(object):
    def __init__(self):
        self.calls = []
        self.det = newdet(confirmations_required=1)
    def maybe_advance(self, state):
        cls, _ = self.det.evaluate(state)
        if cls == "COMPLETE":
            return "STOP"
        self.calls.append("remesh+transfer+solve")
        return "ADVANCE"
o = MockOrch()
o.maybe_advance(mk(increment=1, rf2=4.3, topology_verified=False))
r = o.maybe_advance(mk(increment=2, rf2=0.001))
o.maybe_advance(mk(increment=3, rf2=0.001))
record("FC-12", r == "STOP" and o.calls == ["remesh+transfer+solve"],
       "post-completion invocations=%d" % len(o.calls))

# FC-01 historical HPC replay (audited connectivity @0.95, causal peak)
hpc_path = os.path.join(ROOT, "results/validation/cost_analysis_extended/case3_method_c_metrics.json")
evo_path = os.path.join(ROOT, "docs/supervisor_reports/2026-12-14_case3_method_c_detailed/tables/audited_evolution.json")
if os.path.exists(hpc_path) and os.path.exists(evo_path):
    pc = json.load(open(hpc_path))["per_cycle_metrics"]
    evo = json.load(open(evo_path))
    for conf in (1, 2):
        d = newdet(damage_threshold=0.95, force_fraction=0.01, confirmations_required=conf)
        stop = None
        for r in pc:
            e = evo.get(str(r["cycle"]))
            topo = None
            if e:
                t = e["terminal"]["thresholds"]["@0.95"]
                topo = bool(t["notch_to_hole"] and t["any_east_to_right"])
            cls, _ = d.evaluate(mk(step=2, increment=r["cycle"], rf2=r["terminal_rf2_kn"],
                                   topology_verified=topo))
            if cls == "COMPLETE":
                stop = r["cycle"]; break
        expect = 22 if conf == 1 else 23
        record("FC-01(conf=%d)" % conf, stop == expect, "HPC stop=%s expected=%s" % (stop, expect))
else:
    record("FC-01", False, "historical artifacts missing")

# FC-02 full sensitivity grid on HPC replay (18 combos: thr{0.9,0.95,0.99} x frac x conf{1,2})
if os.path.exists(hpc_path) and os.path.exists(evo_path):
    pc = json.load(open(hpc_path))["per_cycle_metrics"]; evo = json.load(open(evo_path))
    stops = {}
    for thr in (0.9, 0.95, 0.99):
        for frac in (0.005, 0.01, 0.02):
            for conf in (1, 2):
                d = newdet(damage_threshold=thr, force_fraction=frac, confirmations_required=conf)
                stop = None
                for r in pc:
                    e = evo.get(str(r["cycle"])); topo = None
                    if e:
                        t = e["terminal"]["thresholds"]["@%g" % thr]
                        topo = bool(t["notch_to_hole"] and t["any_east_to_right"])
                    cls, _ = d.evaluate(mk(step=2, increment=r["cycle"], rf2=r["terminal_rf2_kn"], topology_verified=topo))
                    if cls == "COMPLETE":
                        stop = r["cycle"]; break
                stops[(thr, frac, conf)] = stop
    uniq = sorted(set(v for v in stops.values() if v is not None))
    record("FC-02", uniq == [22, 23], "18 combos stops=%s (all C22/C23)" % uniq)
else:
    record("FC-02", False, "historical artifacts missing")

# FC-03 local proxy replay (tip_x>=64 topology PROXY, flagged)
loc_path = os.path.join(ROOT, "models/pandey_kumar_mode1/290_method_c_case3/local_windows_full_run/METHOD_C_CASE3_LOCAL_FULL_RUN_COMPLETED_SUMMARY.json")
if os.path.exists(loc_path):
    loc = json.load(open(loc_path))
    d = newdet(confirmations_required=2)
    stop = None
    for r in loc:
        cls, _ = d.evaluate(mk(step=2, increment=r["cycle_idx"], rf2=r["terminal_rf2_kN"],
                               topology_verified=(r["tip_x"] >= 64.0)))
        if cls == "COMPLETE":
            stop = r["cycle_idx"]; break
    record("FC-03", stop == 54, "local PROXY stop=%s (reconstructed-field limitation retained)" % stop)
else:
    record("FC-03", False, "local summary missing")

npass = sum(1 for r in results if r["pass"])
print("TOTAL %d/%d PASS" % (npass, len(results)))
outp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "C3_STOPPING_REGRESSION_TESTS.json")
json.dump({"suite": "FC-01..FC-15", "passed": npass, "total": len(results), "tests": results,
           "execution": "zero Abaqus/PBS (mocked/offline)"}, open(outp, "w"), indent=1)
sys.exit(0 if npass == len(results) else 1)
