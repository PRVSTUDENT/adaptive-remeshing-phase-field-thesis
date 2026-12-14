# -*- coding: utf-8 -*-
"""Corrected reaction-force extraction/validation pipeline (freeze candidate V2).

Root defect (verified, job 1425070): per-cycle state JSONs omitted RF keys;
extractor defaults silently substituted stale donor RF (terminal) and 0.0
(peak); DAT recovery gated on RF<=0 never fired; completion logic starved.

Corrected semantics (RF-01..RF-10):
- Canonical schema v2 fields: terminal_rf2_kN, peak_rf2_kN, step1_rf2_kN,
  rf_provenance {source, step, increment, job}, rf_valid (bool), schema_version.
- MISSING / INVALID / STALE are distinct from authentic physical ZERO.
  Missing never silently becomes previous-cycle value (RF-02).
- Recovery triggered by VALIDITY, not sign/magnitude (RF-03); recovered value
  must match expected (job, step, increment) identity (RF-04).
- Causal peak updated/persisted from valid accepted states only; absent/invalid
  peak -> explicit indeterminate (RF-05). Authentic zero retained (RF-06).
- Force-continuity gate cannot pass on invalid RF (RF-08).
"""
import math

SCHEMA_VERSION = 2
RF_FIELDS = ("terminal_rf2_kN", "peak_rf2_kN", "step1_rf2_kN")


def _finite(x):
    try:
        return math.isfinite(float(x))
    except (TypeError, ValueError):
        return False


def validate_rf_record(rec):
    """Returns (status, detail). status in VALID/MISSING/INVALID/STALE.
    STALE = record predates current checkpoint identity (caller supplies
    expected identity via rec['_expected'] optionally)."""
    if rec is None or not isinstance(rec, dict):
        return ("MISSING", "no record")
    if rec.get("schema_version") not in (1, 2, None):
        return ("INVALID", "unsupported schema_version %r" % (rec.get("schema_version"),))
    prov = rec.get("rf_provenance") or {}
    # v1 historical records: terminal_rf2 (no _kN suffix), usually absent entirely
    def get(*names):
        for n in names:
            if n in rec:
                return rec[n], True
        return None, False
    term, has_term = get("terminal_rf2_kN", "terminal_rf2")
    if not has_term:
        return ("MISSING", "terminal RF absent (historical defect signature)" if rec.get("schema_version") in (None, 1) else "terminal RF absent")
    if not _finite(term):
        return ("INVALID", "terminal RF nonfinite/malformed: %r" % (term,))
    exp = rec.get("_expected") or {}
    if exp:
        if prov.get("job") not in (None, exp.get("job")) or \
           (exp.get("step") is not None and prov.get("step") not in (None, exp.get("step"))) or \
           (exp.get("increment") is not None and prov.get("increment") not in (None, exp.get("increment"))):
            return ("STALE", "provenance identity mismatch vs expected checkpoint")
    return ("VALID", "ok (provenance=%s)" % (prov.get("source", "unspecified"),))


def recover_rf_from_dat(dat_lines, expected_job, expected_step, expected_increment):
    """Validity-triggered recovery: parse node-999999 RF2 from .dat lines.
    Returns (value_kN or None, provenance dict). Identity is bound by caller
    via expected_* (the .dat belongs to exactly one job attempt)."""
    best = None
    for line in dat_lines or []:
        parts = line.strip().split()
        if len(parts) >= 3 and parts[0] == "999999":
            try:
                best = float(parts[2])  # RF2 column (historical parser convention)
            except ValueError:
                continue
    if best is None or not _finite(best):
        return (None, {"source": "dat_recovery", "found": False})
    return (best, {"source": "dat_recovery", "job": expected_job,
                   "step": expected_step, "increment": expected_increment, "found": True})


class CausalPeakTracker(object):
    """Persistable causal peak from valid accepted states only (RF-05/RF-07)."""
    def __init__(self):
        self.peak = 0.0
        self.valid = False       # becomes True after first VALID accepted state
        self.seen = set()

    def update(self, key, rf_value, status):
        key = str(key)
        if status != "VALID":
            return False
        if key in self.seen:
            return False
        self.seen.add(key)
        self.peak = max(self.peak, abs(float(rf_value)))
        self.valid = True
        return True

    def indeterminate(self):
        return not self.valid

    def to_dict(self):
        return {"peak": self.peak, "valid": self.valid, "seen": sorted(self.seen)}

    @classmethod
    def from_dict(cls, d):
        o = cls()
        o.peak = float(d.get("peak", 0.0)); o.valid = bool(d.get("valid", False))
        o.seen = set(d.get("seen", []))
        return o


def force_continuity_ok(status, donor_rf, receiver_rf, tol_frac=0.05):
    """RF-08: gate CANNOT pass on invalid provenance. Returns (ok, reason)."""
    if status != "VALID":
        return (False, "invalid provenance (%s): gate cannot pass" % status)
    if not (_finite(donor_rf) and _finite(receiver_rf)):
        return (False, "nonfinite RF")
    if abs(donor_rf) <= 0.0:
        return (False, "zero donor RF: continuity undefined")
    dev = abs(receiver_rf - donor_rf) / abs(donor_rf)
    return (dev <= tol_frac, "dev=%.4g tol=%.4g" % (dev, tol_frac))


def extract_rf_corrected(state_rec, dat_lines=None, expected=None, stale_prev=None):
    """End-to-end corrected extraction (the live-path entry point).

    state_rec: raw per-cycle state dict (historical schema may lack RF keys).
    Returns canonical dict: {terminal_rf2_kN, rf_valid, status, provenance,
    recovered(bool)}. NEVER substitutes stale_prev silently (kept only for
    explicit reporting as status STALE when identity mismatches)."""
    rec = dict(state_rec or {})
    if expected:
        rec["_expected"] = expected
    status, detail = validate_rf_record(rec)
    if status == "VALID":
        term, _ = (rec.get("terminal_rf2_kN", rec.get("terminal_rf2")), True)
        return {"terminal_rf2_kN": float(term), "rf_valid": True, "status": "VALID",
                "provenance": rec.get("rf_provenance") or {"source": "state_schema"},
                "recovered": False, "schema_version": SCHEMA_VERSION}
    # Validity-triggered recovery (RF-03): attempt DAT recovery on MISSING/INVALID/STALE
    if dat_lines is not None and expected:
        val, prov = recover_rf_from_dat(dat_lines, expected.get("job"), expected.get("step"), expected.get("increment"))
        if val is not None:
            return {"terminal_rf2_kN": float(val), "rf_valid": True, "status": "VALID",
                    "provenance": prov, "recovered": True, "schema_version": SCHEMA_VERSION}
    return {"terminal_rf2_kN": None, "rf_valid": False, "status": status,
            "provenance": {"source": "failed", "detail": detail},
            "recovered": False, "schema_version": SCHEMA_VERSION}
