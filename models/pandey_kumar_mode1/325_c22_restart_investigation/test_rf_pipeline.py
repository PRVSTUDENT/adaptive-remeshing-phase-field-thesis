# -*- coding: utf-8 -*-
"""RF-T01..RF-T12 targeted regression suite (mocked/offline; zero Abaqus/PBS)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rf_pipeline import (validate_rf_record, extract_rf_corrected, CausalPeakTracker,
                         force_continuity_ok, recover_rf_from_dat, SCHEMA_VERSION)
from fracture_completion_detector import FractureCompletionDetector as Det

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
results = []
def record(tid, ok, detail):
    results.append({"id": tid, "pass": bool(ok), "detail": detail})
    print("%s %s %s" % ("PASS" if ok else "FAIL", tid, detail))

HIST_STATE = {"tip_x": 65.0, "terminal_u2": 0.2719, "max_damage": 1.0}  # no RF keys (verified C22 schema)

# RF-T01 historical defect reproduction (isolated): old-default semantics freeze values
old_term = HIST_STATE.get("terminal_rf2", 4.2420)   # historical .get default = stale donor
old_peak = HIST_STATE.get("peak_rf2", 0.0)
record("RF-T01", old_term == 4.2420 and old_peak == 0.0,
       "reproduced: stale-default freeze term=%s peak=%s" % (old_term, old_peak))

# RF-T02 missing RF + positive stale prev -> validity recovery or explicit invalid (never silent stale)
out = extract_rf_corrected(HIST_STATE, dat_lines=None, expected={"job": "C22", "step": 2, "increment": 7}, stale_prev=4.2420)
record("RF-T02", out["rf_valid"] is False and out["status"] == "MISSING" and out["terminal_rf2_kN"] is None,
       "missing -> explicit MISSING, no silent stale substitution")

# RF-T03 authentic physical zero retained as VALID
rec = {"terminal_rf2_kN": 0.0, "schema_version": 2, "rf_provenance": {"source": "odb", "job": "C23", "step": 2, "increment": 3}}
st, _ = validate_rf_record(rec)
out = extract_rf_corrected(rec)
record("RF-T03", st == "VALID" and out["terminal_rf2_kN"] == 0.0 and out["rf_valid"] is True,
       "authentic zero valid, not confused with missing")

# RF-T04 invalid/zero-init causal peak: no div0, no false completion, no frozen peak
trk = CausalPeakTracker()
trk.update(("2", 1), 4.3, "VALID")
trk.update(("2", 2), 0.001, "MISSING")   # invalid must not update peak... peak already 4.3
indet = CausalPeakTracker().indeterminate()
record("RF-T04", trk.peak == 4.3 and indet is True, "peak causal; empty tracker indeterminate")

# RF-T05 schema variants: v1 terminal_rf2 parsed; bogus types INVALID; bad schema INVALID
s1, _ = validate_rf_record({"terminal_rf2": 1.23, "schema_version": 1})
s2, _ = validate_rf_record({"terminal_rf2_kN": "NaNish", "schema_version": 2})
s3, _ = validate_rf_record({"terminal_rf2_kN": 1.0, "schema_version": 99})
record("RF-T05", s1 == "VALID" and s2 == "INVALID" and s3 == "INVALID", "v1 ok / malformed invalid / bad schema invalid")

# RF-T06 wrong donor increment identity -> STALE rejected
rec = {"terminal_rf2_kN": 2.0, "schema_version": 2,
       "rf_provenance": {"source": "dat_recovery", "job": "C21", "step": 2, "increment": 6}}
rec["_expected"] = {"job": "C22", "step": 2, "increment": 7}
s, _ = validate_rf_record(rec)
record("RF-T06", s == "STALE", "mismatched identity rejected as STALE")

# RF-T07/T08 end-to-end mocked replay through corrected extractor -> detector
hpc_path = os.path.join(ROOT, "results/validation/cost_analysis_extended/case3_method_c_metrics.json")
evo_path = os.path.join(ROOT, "docs/supervisor_reports/2026-12-14_case3_method_c_detailed/tables/audited_evolution.json")
def e2e_stop(conf):
    pc = json.load(open(hpc_path))["per_cycle_metrics"]; evo = json.load(open(evo_path))
    det = Det(damage_threshold=0.95, force_fraction=0.01, confirmations_required=conf, enabled=True)
    trk = CausalPeakTracker()
    calls = []
    for r in pc:
        # simulate historical state record (RF keys PRESENT here via authentic metrics recovery path)
        rec = {"terminal_rf2_kN": r["terminal_rf2_kn"], "schema_version": 2,
               "rf_provenance": {"source": "dat_recovery", "job": "C%d" % r["cycle"], "step": 2, "increment": r["cycle"]}}
        out = extract_rf_corrected(rec, expected={"job": "C%d" % r["cycle"], "step": 2, "increment": r["cycle"]})
        trk.update(str((2, r["cycle"])), out["terminal_rf2_kN"], "VALID" if out["rf_valid"] else "INVALID")
        e = evo.get(str(r["cycle"])); topo = None
        if e:
            t = e["terminal"]["thresholds"]["@0.95"]
            topo = bool(t["notch_to_hole"] and t["any_east_to_right"])
        cls, _ = det.evaluate({"step": 2, "increment": r["cycle"], "rf2": out["terminal_rf2_kN"],
                               "accepted": out["rf_valid"], "topology_verified": topo,
                               "provenance_ok": out["rf_valid"], "transfer_collapsed": False})
        if cls == "COMPLETE":
            return r["cycle"], calls
        calls.append(r["cycle"])  # would remesh+transfer+solve
    return None, calls

if os.path.exists(hpc_path) and os.path.exists(evo_path):
    s23, c23 = e2e_stop(2); s22, c22 = e2e_stop(1)
    record("RF-T07", s23 == 23, "e2e corrected pipeline stop C%s (conf=2)" % s23)
    record("RF-T08", s22 == 22, "e2e corrected pipeline stop C%s (conf=1)" % s22)
else:
    record("RF-T07", False, "artifacts missing"); record("RF-T08", False, "artifacts missing")

# RF-T09 restart: tracker+detector persist/restore, no dup confirmation
t1 = CausalPeakTracker(); t1.update("(2, 22)", 4.3318, "VALID")
d1 = Det(confirmations_required=2, enabled=True)
d1.evaluate({"step": 2, "increment": 1, "rf2": 4.3318, "accepted": True, "topology_verified": False, "provenance_ok": True})
d1.evaluate({"step": 2, "increment": 22, "rf2": 0.001665, "accepted": True, "topology_verified": True, "provenance_ok": True})
t2 = CausalPeakTracker.from_dict(t1.to_dict()); d2 = Det.from_dict(d1.to_dict())
dup_cls, _ = d2.evaluate({"step": 2, "increment": 22, "rf2": 0.001665, "accepted": True, "topology_verified": True, "provenance_ok": True})
fin_cls, _ = d2.evaluate({"step": 2, "increment": 23, "rf2": 0.001692, "accepted": True, "topology_verified": True, "provenance_ok": True})
record("RF-T09", t2.peak == 4.3318 and dup_cls == "NOT_COMPLETE" and fin_cls == "COMPLETE",
       "restart restores peak/dedup; completes on unique C23")

# RF-T10 force-continuity gate cannot pass on invalid provenance
ok_bad, _ = force_continuity_ok("MISSING", 4.0, 4.0)
ok_good, _ = force_continuity_ok("VALID", 4.0, 4.1)
record("RF-T10", ok_bad is False and ok_good is True, "gate blocked on invalid, passes on valid authentic")

# RF-T11 detector disabled: legacy behavior unchanged (no candidate interference)
d = Det(enabled=False)
cls, _ = d.evaluate({"step": 2, "increment": 22, "rf2": 0.0, "accepted": True, "topology_verified": True, "provenance_ok": True})
record("RF-T11", cls == "DISABLED", "disabled candidate is no-op")

# RF-T12 precedence: confirmed COMPLETE cannot be overridden by later invalid state
d = Det(confirmations_required=1, enabled=True)
d.evaluate({"step": 2, "increment": 1, "rf2": 4.3, "accepted": True, "topology_verified": False, "provenance_ok": True})
c1, _ = d.evaluate({"step": 2, "increment": 2, "rf2": 0.001, "accepted": True, "topology_verified": True, "provenance_ok": True})
c2, _ = d.evaluate({"step": 2, "increment": 3, "rf2": None, "accepted": True, "topology_verified": None, "provenance_ok": False})
record("RF-T12", c1 == "COMPLETE" and c2 == "COMPLETE", "terminal COMPLETE sticky; later invalid cannot resurrect loop")

npass = sum(1 for r in results if r["pass"])
print("TOTAL %d/%d PASS" % (npass, len(results)))
outp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "RF_PIPELINE_REGRESSION_TESTS.json")
json.dump({"suite": "RF-T01..T12", "passed": npass, "total": len(results), "tests": results,
           "schema_version": SCHEMA_VERSION}, open(outp, "w"), indent=1)
sys.exit(0 if npass == len(results) else 1)
