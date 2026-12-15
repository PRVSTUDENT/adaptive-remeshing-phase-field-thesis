"""Isolated shared Method C acceptance gate V2 (specification reference only).

This module is a NEW offline specification/reference implementation for the
shared acceptance-gate defect identified by the cross-benchmark audit
(results/validation/cross_benchmark_audit_v1/CROSS_BENCHMARK_AUDIT_MATRIX.md).

It does NOT modify or deploy any protected production orchestrator.
The production Case 1/Case 2 orchestrators still contain the historical
global-maximum `terminal_d_max >= donor_d_max - 1e-4` check and their
historical results are preserved unchanged.

Design rules
------------
* Registered damage irreversibility tolerance: 1e-7.
* Missing, malformed or non-finite evidence NEVER produces PASS.
* Global maximum damage is a diagnostic only; pointwise / parent-extrema
  damage comparison is mandatory.
* Damage bounds are checked on the solved/committed raw field (no clipping).
* Continuum cross-mesh certification must be complete (100% certified, zero
  unresolved/failed area and pairs).
* Committed history must be explicitly authenticated (AUTHENTIC_COMMITTED,
  native restart verified), not TRIAL_PROXY.
* Energy continuity uses the registered 5% component gate plus a 1e-7
  thermodynamic balance residual.
"""
from __future__ import division, print_function

import math
import re

DAMAGE_TOLERANCE = 1.0e-7
FORCE_CONTINUITY_MAX_PCT = 5.0
ENERGY_CONTINUITY_MAX_PCT = 5.0
ENERGY_BALANCE_TOLERANCE = 1.0e-7
GATE_SPEC_ID = "METHOD_C_SHARED_ACCEPTANCE_GATE_V2"
REQUIRED_SECTIONS = (
    "damage_field",
    "continuum_certification",
    "history_provenance",
    "force",
    "energy",
)
_HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


def _is_finite_number(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(float(v)))


def _valid_hash(v):
    if not isinstance(v, str) or not _HEX64.match(v):
        return False
    return len(set(v.upper())) > 1


def _issue(issues, category, detail, section=None):
    item = {"category": category, "detail": detail}
    if section is not None:
        item["section"] = section
    issues.append(item)


def evaluate_shared_acceptance_gate_v2(record):
    """Evaluate one candidate acceptance record fail-closed.

    Returns dict:
      verdict: "PASS" | "REJECT"
      passed: bool
      issues: list of blocking issue dicts (empty iff PASS)
      checks: per-criterion booleans/details
      tolerance: 1e-7
      global_max_is_diagnostic_only: True
    """
    issues = []
    checks = {}
    if not isinstance(record, dict):
        _issue(issues, "MISSING_EVIDENCE", "acceptance record must be a dict")
        return _result(issues, checks)

    for section in REQUIRED_SECTIONS:
        if section not in record or record[section] is None:
            _issue(issues, "MISSING_EVIDENCE",
                   "required section missing: %s" % section, section)
    if issues:
        return _result(issues, checks)

    # ---- damage field: bounds + pointwise irreversibility -----------------
    df = record.get("damage_field")
    if not isinstance(df, dict):
        _issue(issues, "MISSING_EVIDENCE", "damage_field must be a dict",
               "damage_field")
    else:
        if not _valid_hash(df.get("field_sha256")):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.field_sha256 missing/malformed/placeholder",
                   "damage_field")
        bounds = df.get("bounds")
        if not isinstance(bounds, dict) or not _is_finite_number(
                bounds.get("d_min")) or not _is_finite_number(
                bounds.get("d_max")):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.bounds d_min/d_max missing or non-finite",
                   "damage_field")
        else:
            dmin = float(bounds["d_min"])
            dmax = float(bounds["d_max"])
            bound_violation = max(-dmin, dmax - 1.0)
            checks["damage_bounds"] = {
                "d_min": dmin, "d_max": dmax,
                "bound_violation": bound_violation,
                "tolerance": DAMAGE_TOLERANCE}
            if not math.isfinite(bound_violation) or \
                    bound_violation > DAMAGE_TOLERANCE:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "damage bounds violated: d_min=%.12g d_max=%.12g "
                       "violation=%.3e > %.3e"
                       % (dmin, dmax, bound_violation, DAMAGE_TOLERANCE),
                       "damage_field")
        pw = df.get("pointwise")
        if not isinstance(pw, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.pointwise evidence missing (global max is "
                   "diagnostic only)", "damage_field")
        else:
            n_pairs = pw.get("n_pairs")
            cov = pw.get("coverage_fraction")
            min_dd = pw.get("min_delta_d")
            if not isinstance(n_pairs, int) or isinstance(n_pairs, bool) \
                    or n_pairs <= 0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise n_pairs missing/non-positive",
                       "damage_field")
            if not _is_finite_number(cov) or float(cov) != 1.0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise coverage_fraction must be 1.0, got %r"
                       % (cov,), "damage_field")
            if not _is_finite_number(min_dd):
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise min_delta_d missing/non-finite",
                       "damage_field")
            else:
                checks["pointwise_irreversibility"] = {
                    "min_delta_d": float(min_dd),
                    "tolerance": DAMAGE_TOLERANCE,
                    "n_pairs": n_pairs}
                if float(min_dd) < -DAMAGE_TOLERANCE:
                    _issue(issues, "LOCAL_HEALING_DETECTED",
                           "pointwise local healing detected: min_delta_d="
                           "%.12g < -%.3e (global_max terminal=%r donor=%r "
                           "is diagnostic only)"
                           % (float(min_dd), DAMAGE_TOLERANCE,
                              (df.get("global_max") or {}).get("terminal"),
                              (df.get("global_max") or {}).get("donor")),
                           "damage_field")

    # ---- continuum certification -----------------------------------------
    cc = record.get("continuum_certification")
    if not isinstance(cc, dict):
        _issue(issues, "MISSING_EVIDENCE",
               "continuum_certification must be a dict",
               "continuum_certification")
    else:
        status = cc.get("status")
        cert_frac = cc.get("certified_area_fraction")
        unr_area = cc.get("unresolved_area_mm2")
        fail_area = cc.get("failed_area_mm2")
        unr_pairs = cc.get("unresolved_pair_count")
        if not _valid_hash(cc.get("certifier_sha256")):
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certifier_sha256 missing/placeholder",
                   "continuum_certification")
        if status is None or cert_frac is None or unr_area is None or \
                fail_area is None or unr_pairs is None:
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certification fields incomplete",
                   "continuum_certification")
        else:
            bad = (status != "CERTIFIED"
                   or not _is_finite_number(cert_frac)
                   or float(cert_frac) != 1.0
                   or not _is_finite_number(unr_area)
                   or float(unr_area) != 0.0
                   or not _is_finite_number(fail_area)
                   or float(fail_area) != 0.0
                   or not isinstance(unr_pairs, int) or unr_pairs != 0)
            checks["continuum_certification"] = {
                "status": status, "certified_area_fraction": cert_frac,
                "unresolved_area_mm2": unr_area,
                "failed_area_mm2": fail_area,
                "unresolved_pair_count": unr_pairs}
            if bad:
                _issue(issues, "UNRESOLVED_CONTINUUM_CERTIFICATION",
                       "continuum certification incomplete: status=%r "
                       "certified_fraction=%r unresolved_area=%r "
                       "failed_area=%r unresolved_pairs=%r"
                       % (status, cert_frac, unr_area, fail_area, unr_pairs),
                       "continuum_certification")

    # ---- committed history provenance ------------------------------------
    hp = record.get("history_provenance")
    if not isinstance(hp, dict):
        _issue(issues, "MISSING_EVIDENCE",
               "history_provenance must be a dict", "history_provenance")
    else:
        ok = (hp.get("classification") == "AUTHENTIC_COMMITTED"
              and hp.get("trial_proxy") is False
              and hp.get("native_restart_verified") is True
              and _valid_hash(hp.get("committed_checkpoint_sha256"))
              and _valid_hash(hp.get("provenance_evidence_sha256")))
        checks["history_provenance"] = {
            "classification": hp.get("classification"),
            "trial_proxy": hp.get("trial_proxy"),
            "native_restart_verified": hp.get("native_restart_verified")}
        if not ok:
            _issue(issues, "UNAUTHENTICATED_COMMITTED_HISTORY",
                   "committed history provenance not authenticated: "
                   "classification=%r trial_proxy=%r native_restart_verified=%r"
                   % (hp.get("classification"), hp.get("trial_proxy"),
                      hp.get("native_restart_verified")),
                   "history_provenance")

    # ---- force continuity (registered +/-5%) -----------------------------
    force = record.get("force")
    if not isinstance(force, dict):
        _issue(issues, "MISSING_EVIDENCE", "force must be a dict", "force")
    else:
        donor = force.get("donor_rf2_kN")
        recv = force.get("receiver_step1_rf2_kN")
        delta = force.get("delta_pct")
        if not _is_finite_number(donor) or not _is_finite_number(recv) or \
                not _is_finite_number(delta):
            _issue(issues, "MISSING_EVIDENCE",
                   "force donor/receiver/delta missing or non-finite",
                   "force")
        else:
            donor = float(donor)
            delta = float(delta)
            if donor <= 0.0 or delta <= -1000.0:
                _issue(issues, "MISSING_EVIDENCE",
                       "force reference invalid (donor_rf2_kN must be > 0)",
                       "force")
            elif abs(delta) > FORCE_CONTINUITY_MAX_PCT:
                _issue(issues, "FORCE_CONTINUITY_FAIL",
                       "force continuity %.4f%% exceeds %.1f%%"
                       % (delta, FORCE_CONTINUITY_MAX_PCT), "force")
            checks["force_continuity"] = {
                "delta_pct": delta,
                "max_pct": FORCE_CONTINUITY_MAX_PCT}

    # ---- energy continuity + balance -------------------------------------
    energy = record.get("energy")
    if not isinstance(energy, dict):
        _issue(issues, "MISSING_EVIDENCE", "energy must be a dict", "energy")
    else:
        if not _valid_hash(energy.get("evidence_sha256")):
            _issue(issues, "MISSING_EVIDENCE",
                   "energy evidence_sha256 missing/placeholder", "energy")
        if energy.get("definition") != \
                "REGISTERED_METHOD_C_ENERGY_CONTINUITY_V1":
            _issue(issues, "MISSING_EVIDENCE",
                   "energy gate definition missing/unregistered: %r"
                   % (energy.get("definition"),), "energy")
        comps = energy.get("components")
        if not isinstance(comps, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "energy components missing", "energy")
        else:
            for key in ("elastic_delta_pct", "fracture_delta_pct",
                        "total_delta_pct"):
                v = comps.get(key)
                if not _is_finite_number(v):
                    _issue(issues, "MISSING_EVIDENCE",
                           "energy component %s missing/non-finite" % key,
                           "energy")
                elif abs(float(v)) > ENERGY_CONTINUITY_MAX_PCT:
                    _issue(issues, "ENERGY_GATE_FAILURE",
                           "%s=%.4f%% exceeds %.1f%%"
                           % (key, float(v), ENERGY_CONTINUITY_MAX_PCT),
                           "energy")
            checks["energy_continuity"] = {
                "components": comps,
                "max_pct": ENERGY_CONTINUITY_MAX_PCT}
        bal = energy.get("balance_residual_kNmm")
        if not _is_finite_number(bal):
            _issue(issues, "MISSING_EVIDENCE",
                   "energy balance_residual_kNmm missing/non-finite",
                   "energy")
        elif abs(float(bal)) > ENERGY_BALANCE_TOLERANCE:
            _issue(issues, "ENERGY_GATE_FAILURE",
                   "energy balance residual %.3e exceeds %.3e"
                   % (float(bal), ENERGY_BALANCE_TOLERANCE), "energy")
        else:
            checks["energy_balance"] = {
                "balance_residual_kNmm": float(bal),
                "tolerance": ENERGY_BALANCE_TOLERANCE}
    return _result(issues, checks)


def _result(issues, checks):
    return {
        "spec_id": GATE_SPEC_ID,
        "verdict": "PASS" if not issues else "REJECT",
        "passed": not issues,
        "issues": issues,
        "checks": checks,
        "tolerance": DAMAGE_TOLERANCE,
        "global_max_is_diagnostic_only": True,
    }
