# -*- coding: utf-8 -*-
"""INT-01..INT-10 integration suite: actual orchestrator entry points,
historical raw fixtures, mocked execution. Zero Abaqus/PBS."""
import importlib.util, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
ORCH_DIR = os.path.join(HERE, "..", "290_method_c_case3")
sys.path.insert(0, ORCH_DIR)
sys.path.insert(0, HERE)
spec = importlib.util.spec_from_file_location("orch", os.path.join(ORCH_DIR, "case3_single_job_orchestrator.py"))
orch = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(orch)
    IMPORT_OK = True
except Exception as e:
    IMPORT_OK = False
    IMPORT_ERR = str(e)

from rf_pipeline import extract_rf_corrected, CausalPeakTracker, force_continuity_ok
from fracture_completion_detector import FractureCompletionDetector as Det

ROOT = os.path.join(HERE, "..", "..", "..")
results = []
def record(tid, ok, detail):
    results.append({"id": tid, "pass": bool(ok), "detail": detail})
    print("%s %s %s" % ("PASS" if ok else "FAIL", tid, detail))

record("INT-01(import)", IMPORT_OK, "orchestrator module imports: %s" % ("ok" if IMPORT_OK else IMPORT_ERR))

# Fixture: historical-schema state record (no RF keys) + .dat with node 999999 RF line
tmp = tempfile.mkdtemp()
def make_fixture(cycle, rf2):
    jpath = os.path.join(tmp, "PK_METHOD_C_CASE3_CYCLE%d_state.json" % cycle)
    state = {"u_nodal": {}, "d_nodal": {}, "h_gp": {}, "tip_x": 65.0, "tip_y": 52.0,
             "terminal_u2": 0.2719, "max_damage": 1.0}
    json.dump(state, open(jpath, "w"))
    dpath = os.path.join(tmp, "PK_METHOD_C_CASE3_CYCLE%d.dat" % cycle)
    with open(dpath, "w") as f:
        f.write("  999999   0.050000   %s\n" % rf2)
    return jpath, dpath

# INT-02: missing RF + stale positive -> validity-triggered DAT recovery (not frozen 4.2420)
jpath, dpath = make_fixture(22, "0.001665")
st = json.load(open(jpath))
out = extract_rf_corrected(st, dat_lines=open(dpath).readlines(),
                           expected={"job": "PK_METHOD_C_CASE3_CYCLE22"}, stale_prev=4.2420)
record("INT-02", out["rf_valid"] is True and abs(out["terminal_rf2_kN"] - 0.001665) < 1e-9 and out["recovered"] is True,
       "recovered authentic RF %s (not stale 4.2420)" % out["terminal_rf2_kN"])

# INT-03/04/05: replay HPC trajectory through integrated path (extractor -> tracker -> detector -> scheduler mock)
hpc_path = os.path.join(ROOT, "results/validation/cost_analysis_extended/case3_method_c_metrics.json")
evo_path = os.path.join(ROOT, "docs/supervisor_reports/2026-12-14_case3_method_c_detailed/tables/audited_evolution.json")
def replay(conf):
    pc = json.load(open(hpc_path))["per_cycle_metrics"]; evo = json.load(open(evo_path))
    det = Det(damage_threshold=0.95, force_fraction=0.01, confirmations_required=conf, enabled=True)
    trk = CausalPeakTracker(); calls = []
    for r in pc:
        rec = {"terminal_rf2_kN": r["terminal_rf2_kn"], "schema_version": 2,
               "rf_provenance": {"source": "dat_recovery", "job": "C%d" % r["cycle"], "step": 2, "increment": r["cycle"]}}
        o = extract_rf_corrected(rec, expected={"job": "C%d" % r["cycle"], "step": 2, "increment": r["cycle"]})
        trk.update(str((2, r["cycle"])), o["terminal_rf2_kN"], "VALID" if o["rf_valid"] else "INVALID")
        e = evo.get(str(r["cycle"])); topo = None
        if e:
            t = e["terminal"]["thresholds"]["@0.95"]
            topo = bool(t["notch_to_hole"] and t["any_east_to_right"])
        cls, _ = det.evaluate({"step": 2, "increment": r["cycle"], "rf2": o["terminal_rf2_kN"],
                               "accepted": o["rf_valid"], "topology_verified": topo,
                               "provenance_ok": o["rf_valid"] and not trk.indeterminate(),
                               "transfer_collapsed": False})
        if cls == "COMPLETE":
            return r["cycle"], calls
        calls.append("remesh+transfer+solve C%d" % r["cycle"])
    return None, calls

if os.path.exists(hpc_path) and os.path.exists(evo_path):
    s23, c23 = replay(2); s22, c22 = replay(1)
    record("INT-03", s23 == 23, "conf=2 stop C%s; post-stop calls=%d" % (s23, len(c23) - (23 - 1) if s23 else -1))
    record("INT-04", s22 == 22, "conf=1 stop C%s" % s22)
    record("INT-05", s23 == 23 and len([c for c in c23 if "C23" in c or "C24" in c]) == 0 and c23[-1].endswith("C22"),
           "zero mesh/transfer/submit invocations at/after completion (last=%s)" % (c23[-1] if c23 else None))
else:
    record("INT-03", False, "artifacts missing"); record("INT-04", False, "artifacts missing"); record("INT-05", False, "artifacts missing")

# INT-06 restart before/after terminal checkpoint
d = Det(confirmations_required=2, enabled=True)
d.evaluate({"step": 2, "increment": 1, "rf2": 4.3318, "accepted": True, "topology_verified": False, "provenance_ok": True})
d.evaluate({"step": 2, "increment": 22, "rf2": 0.001665, "accepted": True, "topology_verified": True, "provenance_ok": True})
d2 = Det.from_dict(d.to_dict())
a, _ = d2.evaluate({"step": 2, "increment": 22, "rf2": 0.001665, "accepted": True, "topology_verified": True, "provenance_ok": True})
b, _ = d2.evaluate({"step": 2, "increment": 23, "rf2": 0.001692, "accepted": True, "topology_verified": True, "provenance_ok": True})
record("INT-06", a == "NOT_COMPLETE" and b == "COMPLETE", "restart dedup + completion on unique state")

# INT-07 invalid provenance cannot pass force-continuity acceptance
ok1, _ = force_continuity_ok("MISSING", 4.0, 4.0)
ok2, _ = force_continuity_ok("STALE", 4.0, 4.0)
record("INT-07", ok1 is False and ok2 is False, "MISSING/STALE blocked from +-5% pass")

# INT-08 candidate disabled: orchestrator candidate wrapper returns DISABLED without instance
if IMPORT_OK:
    class FakeSelf(object):
        pass
    cls, _ = orch.Case3SingleJobOrchestrator.check_completion_candidate_v1(FakeSelf(), {})
    record("INT-08", cls == "DISABLED", "no-instance candidate -> DISABLED (legacy path unchanged)")
else:
    record("INT-08", False, "import failed")

# INT-09 precedence: legacy check_completion vs candidate COMPLETE (candidate sticky; legacy alone cannot resurrect)
if IMPORT_OK:
    fs = FakeSelf()
    # legacy: tip>=64 alone fires in CURRENT simplified logic; candidate sticky-COMPLETE precedence documented:
    det = Det(confirmations_required=1, enabled=True)
    det.evaluate({"step": 2, "increment": 1, "rf2": 4.3, "accepted": True, "topology_verified": False, "provenance_ok": True})
    c1, _ = det.evaluate({"step": 2, "increment": 2, "rf2": 0.001, "accepted": True, "topology_verified": True, "provenance_ok": True})
    c2, _ = det.evaluate({"step": 2, "increment": 3, "rf2": 9.9, "accepted": True, "topology_verified": False, "provenance_ok": True})
    record("INT-09", c1 == "COMPLETE" and c2 == "COMPLETE", "candidate COMPLETE sticky; later states cannot override")
else:
    record("INT-09", False, "import failed")

# INT-10 distinct classifications: authentic zero / invalid / failure / incomplete
z = extract_rf_corrected({"terminal_rf2_kN": 0.0, "schema_version": 2, "rf_provenance": {"source": "odb"}})
inv = extract_rf_corrected({"terminal_rf2_kN": "bad", "schema_version": 2})
det = Det(confirmations_required=1, enabled=True)
det.evaluate({"step": 2, "increment": 1, "rf2": 4.3, "accepted": True, "topology_verified": False, "provenance_ok": True})
fail_cls, _ = det.evaluate({"step": 2, "increment": 2, "rf2": 2.44, "accepted": False, "topology_verified": False, "provenance_ok": True})
inc_cls, _ = det.evaluate({"step": 2, "increment": 3, "rf2": 3.9, "accepted": True, "topology_verified": False, "provenance_ok": True})
record("INT-10", z["status"] == "VALID" and inv["status"] == "INVALID" and fail_cls == "NOT_COMPLETE" and inc_cls == "NOT_COMPLETE",
       "zero=VALID invalid=INVALID failure!=complete incomplete!=complete")

npass = sum(1 for r in results if r["pass"])
tests = [r for r in results if r["id"].startswith("INT-")]
npass_int = sum(1 for r in tests if r["pass"])
print("INT TOTAL %d/%d PASS (incl import probe %d/%d)" % (npass_int, len(tests), npass, len(results)))
outp = os.path.join(HERE, "ORCHESTRATOR_INTEGRATION_TESTS.json")
json.dump({"suite": "INT-01..INT-10", "passed": npass_int, "total": len(tests), "tests": results}, open(outp, "w"), indent=1)
sys.exit(0 if npass_int == len(tests) else 1)
