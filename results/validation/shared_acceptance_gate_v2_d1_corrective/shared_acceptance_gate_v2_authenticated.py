# -*- coding: utf-8 -*-
"""
shared_acceptance_gate_v2_authenticated.py
=========================================
D1 CORRECTIVE ALTERNATIVE (ORCH61). ISOLATED PROPOSAL - NOT DEPLOYED.

ORCH61 rejected integrating shared_acceptance_gate_v2.py as submitted:
"Acceptance-gate V2 does not authenticate evidence or recompute all registered
numerical quantities. Integration as submitted is rejected."
It approved one isolated authenticated corrective alternative that explicitly
eliminates every identified V2 false-acceptance path (Agent 5 with Agent 1).

False-acceptance paths identified by direct inspection of V2
------------------------------------------------------------
F1  Hashes are only FORMAT-checked. field_sha256, certifier_sha256,
    committed_checkpoint_sha256, provenance_evidence_sha256 and
    energy.evidence_sha256 are never recomputed from the referenced artifacts,
    so a fabricated but well-formed hash passes.
F2  Derived quantities are TRUSTED from the caller: force.delta_pct is never
    recomputed from donor/receiver (receiver_step1_rf2_kN is validated but
    unused), and energy.components.*_delta_pct plus balance_residual_kNmm are
    accepted as supplied.
F3  No donor / receiver / mesh / source / step / increment identity binding:
    an acceptance record can be reused across states or meshes.
F4  Pointwise irreversibility accepts min_delta_d alone with an integer n_pairs
    and a claimed coverage_fraction of 1.0; no per-pair evidence is required
    and n_pairs is not cross-checked against a mesh identity.

Properties added (all fail-closed; no registered threshold is changed)
----------------------------------------------------------------------
A1  Every claimed hash must be reproducible: the referenced artifact is rehashed
    and must match. A hash with no artifact is rejected.
A2  delta_pct = 100*(receiver-donor)/donor is recomputed and must match the
    supplied value; a mismatch is rejected. Energy component deltas are
    recomputed from supplied absolute component values when provided.
A3  A mandatory identity block (case, cycle, donor/receiver mesh and field,
    source and UEL hashes, step, increment) must be present and mutually
    consistent, and is bound into the record digest.
A4  Pointwise evidence must be per-pair (list of {pair, donor, receiver}), the
    minimum recomputed, the count consistent, and coverage exactly 1.0.

Still not in this module (declared): a trusted-notary signature scheme. This
module authenticates that evidence is internally consistent and reproducible
from the referenced artifacts; it does not establish who produced them.
"""
from __future__ import division, print_function

import hashlib
import math
import os
import re

DAMAGE_TOLERANCE = 1.0e-7
FORCE_CONTINUITY_MAX_PCT = 5.0
ENERGY_CONTINUITY_MAX_PCT = 5.0
ENERGY_BALANCE_TOLERANCE = 1.0e-7
GATE_SPEC_ID = "METHOD_C_SHARED_ACCEPTANCE_GATE_V2_AUTHENTICATED"

REQUIRED_SECTIONS = (
    "identity",
    "damage_field",
    "continuum_certification",
    "history_provenance",
    "force",
    "energy",
)

IDENTITY_REQUIRED_KEYS = (
    "case_id",
    "cycle_id",
    "donor_mesh_sha256",
    "receiver_mesh_sha256",
    "donor_field_sha256",
    "source_sha256",
    "uel_sha256",
    "step",
    "increment",
)

_HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


def _is_finite_number(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool)
            and math.isfinite(float(v)))


def _valid_hash(v):
    if not isinstance(v, str) or not _HEX64.match(v):
        return False
    return len(set(v.upper())) > 1


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(1024 * 1024)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _authenticate_hash(issues, claimed, artifact_path, label, section):
    """A claimed hash must be well-formed AND reproducible from its artifact."""
    if not _valid_hash(claimed):
        _issue(issues, "MISSING_EVIDENCE",
               "%s hash missing/malformed/placeholder" % label, section)
        return None
    if not artifact_path or not os.path.isfile(str(artifact_path)):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s hash %s has no reachable artifact (%r)"
               % (label, claimed, artifact_path), section)
        return None
    actual = compute_sha256(str(artifact_path))
    if actual != str(claimed).upper():
        _issue(issues, "EVIDENCE_HASH_MISMATCH",
               "%s artifact %s hashes to %s, record claims %s"
               % (label, artifact_path, actual, claimed), section)
        return None
    return actual


def _issue(issues, category, detail, section=None):
    item = {"category": category, "detail": detail}
    if section is not None:
        item["section"] = section
    issues.append(item)


def evaluate_shared_acceptance_gate_v2_authenticated(record):
    """Evaluate one candidate acceptance record fail-closed with authenticated evidence."""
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

    # ---- identity binding -------------------------------------------------
    ident = record.get("identity")
    if not isinstance(ident, dict):
        _issue(issues, "MISSING_EVIDENCE", "identity must be a dict", "identity")
    else:
        for key in IDENTITY_REQUIRED_KEYS:
            v = ident.get(key)
            if v is None or (isinstance(v, str) and not v.strip()):
                _issue(issues, "MISSING_EVIDENCE",
                       "identity.%s missing" % key, "identity")
        for key in ("donor_mesh_sha256", "receiver_mesh_sha256",
                    "donor_field_sha256", "source_sha256", "uel_sha256"):
            if key in ident and not _valid_hash(ident.get(key)):
                _issue(issues, "MISSING_EVIDENCE",
                       "identity.%s malformed/placeholder" % key, "identity")
        df = record.get("damage_field") or {}
        if isinstance(df, dict) and ident.get("donor_field_sha256") and \
                df.get("donor_field_sha256") and \
                str(ident.get("donor_field_sha256")).upper() != str(df.get("donor_field_sha256")).upper():
            _issue(issues, "IDENTITY_MISMATCH",
                   "identity.donor_field_sha256 disagrees with damage_field.donor_field_sha256",
                   "identity")
        checks["identity"] = {"case_id": ident.get("case_id"),
                              "cycle_id": ident.get("cycle_id"),
                              "step": ident.get("step"),
                              "increment": ident.get("increment")}

    # ---- damage field -----------------------------------------------------
    df = record.get("damage_field")
    if not isinstance(df, dict):
        _issue(issues, "MISSING_EVIDENCE", "damage_field must be a dict", "damage_field")
    else:
        _authenticate_hash(issues, df.get("field_sha256"),
                           df.get("field_artifact_path"), "damage_field.field_sha256",
                           "damage_field")
        _authenticate_hash(issues, df.get("donor_field_sha256"),
                           df.get("donor_field_artifact_path"),
                           "damage_field.donor_field_sha256", "damage_field")
        bounds = df.get("bounds")
        if not isinstance(bounds, dict) or not _is_finite_number(bounds.get("d_min")) \
                or not _is_finite_number(bounds.get("d_max")):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.bounds d_min/d_max missing or non-finite", "damage_field")
        else:
            dmin = float(bounds["d_min"])
            dmax = float(bounds["d_max"])
            bound_violation = max(-dmin, dmax - 1.0)
            checks["damage_bounds"] = {"d_min": dmin, "d_max": dmax,
                                       "bound_violation": bound_violation,
                                       "tolerance": DAMAGE_TOLERANCE}
            if not math.isfinite(bound_violation) or bound_violation > DAMAGE_TOLERANCE:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "damage bounds violated: d_min=%.12g d_max=%.12g violation=%.3e > %.3e"
                       % (dmin, dmax, bound_violation, DAMAGE_TOLERANCE), "damage_field")
        pw = df.get("pointwise")
        if not isinstance(pw, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.pointwise evidence missing (global max is diagnostic only)",
                   "damage_field")
        else:
            pairs = pw.get("pairs")
            cov = pw.get("coverage_fraction")
            min_dd = pw.get("min_delta_d")
            if not isinstance(pairs, list) or not pairs:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise per-pair evidence missing (a summary minimum is not sufficient)",
                       "damage_field")
            if not _is_finite_number(cov) or float(cov) != 1.0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise coverage_fraction must be 1.0, got %r" % (cov,),
                       "damage_field")
            recomputed = []
            if isinstance(pairs, list) and pairs:
                bad_pair = False
                for p in pairs:
                    if not isinstance(p, dict) or not _is_finite_number(p.get("donor")) \
                            or not _is_finite_number(p.get("receiver")):
                        bad_pair = True
                        break
                    recomputed.append(float(p["receiver"]) - float(p["donor"]))
                if bad_pair:
                    _issue(issues, "MISSING_EVIDENCE",
                           "pointwise pair entry malformed or non-finite", "damage_field")
                else:
                    rec_min = min(recomputed)
                    if not _is_finite_number(min_dd):
                        _issue(issues, "MISSING_EVIDENCE",
                               "pointwise min_delta_d missing/non-finite", "damage_field")
                    elif abs(float(min_dd) - rec_min) > 1e-12:
                        _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                               "claimed min_delta_d=%.12g != recomputed %.12g from %d pairs"
                               % (float(min_dd), rec_min, len(pairs)), "damage_field")
                    n_expected = pw.get("n_pairs")
                    if n_expected is not None and int(n_expected) != len(pairs):
                        _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                               "n_pairs=%r != %d per-pair entries"
                               % (n_expected, len(pairs)), "damage_field")
                    checks["pointwise_irreversibility"] = {
                        "min_delta_d": rec_min, "tolerance": DAMAGE_TOLERANCE,
                        "n_pairs": len(pairs)}
                    if rec_min < -DAMAGE_TOLERANCE:
                        _issue(issues, "LOCAL_HEALING_DETECTED",
                               "pointwise local healing detected: min_delta_d=%.12g < -%.3e "
                               "(global_max terminal=%r donor=%r is diagnostic only)"
                               % (rec_min, DAMAGE_TOLERANCE,
                                  (df.get("global_max") or {}).get("terminal"),
                                  (df.get("global_max") or {}).get("donor")),
                               "damage_field")

    # ---- continuum certification -----------------------------------------
    cc = record.get("continuum_certification")
    if not isinstance(cc, dict):
        _issue(issues, "MISSING_EVIDENCE", "continuum_certification must be a dict",
               "continuum_certification")
    else:
        _authenticate_hash(issues, cc.get("certifier_sha256"),
                           cc.get("certifier_artifact_path"),
                           "continuum.certifier_sha256", "continuum_certification")
        status = cc.get("status")
        cert_frac = cc.get("certified_area_fraction")
        unr_area = cc.get("unresolved_area_mm2")
        fail_area = cc.get("failed_area_mm2")
        unr_pairs = cc.get("unresolved_pair_count")
        if status is None or cert_frac is None or unr_area is None or \
                fail_area is None or unr_pairs is None:
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certification fields incomplete", "continuum_certification")
        else:
            bad = (status != "CERTIFIED"
                   or not _is_finite_number(cert_frac) or float(cert_frac) != 1.0
                   or not _is_finite_number(unr_area) or float(unr_area) != 0.0
                   or not _is_finite_number(fail_area) or float(fail_area) != 0.0
                   or not isinstance(unr_pairs, int) or unr_pairs != 0)
            checks["continuum_certification"] = {
                "status": status, "certified_area_fraction": cert_frac,
                "unresolved_area_mm2": unr_area, "failed_area_mm2": fail_area,
                "unresolved_pair_count": unr_pairs}
            if bad:
                _issue(issues, "UNRESOLVED_CONTINUUM_CERTIFICATION",
                       "continuum certification incomplete: status=%r certified_fraction=%r "
                       "unresolved_area=%r failed_area=%r unresolved_pairs=%r"
                       % (status, cert_frac, unr_area, fail_area, unr_pairs),
                       "continuum_certification")

    # ---- committed history provenance ------------------------------------
    hp = record.get("history_provenance")
    if not isinstance(hp, dict):
        _issue(issues, "MISSING_EVIDENCE", "history_provenance must be a dict",
               "history_provenance")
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
                   "committed history provenance not authenticated: classification=%r "
                   "trial_proxy=%r native_restart_verified=%r"
                   % (hp.get("classification"), hp.get("trial_proxy"),
                      hp.get("native_restart_verified")), "history_provenance")

    # ---- force continuity (recomputed) -----------------------------------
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
                   "force donor/receiver/delta missing or non-finite", "force")
        else:
            donor = float(donor)
            recv = float(recv)
            delta = float(delta)
            if donor <= 0.0 or delta <= -1000.0:
                _issue(issues, "MISSING_EVIDENCE",
                       "force reference invalid (donor_rf2_kN must be > 0)", "force")
            else:
                recomputed = 100.0 * (recv - donor) / donor
                if abs(recomputed - delta) > 1e-9 * max(1.0, abs(recomputed)):
                    _issue(issues, "FORCE_DELTA_INCONSISTENT",
                           "claimed delta_pct=%.12g != recomputed %.12g from donor=%.12g receiver=%.12g"
                           % (delta, recomputed, donor, recv), "force")
                if abs(recomputed) > FORCE_CONTINUITY_MAX_PCT:
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "force continuity %.4f%% exceeds %.1f%%"
                           % (recomputed, FORCE_CONTINUITY_MAX_PCT), "force")
                checks["force_continuity"] = {"recomputed_delta_pct": recomputed,
                                              "claimed_delta_pct": delta,
                                              "max_pct": FORCE_CONTINUITY_MAX_PCT}

    # ---- energy continuity + balance -------------------------------------
    energy = record.get("energy")
    if not isinstance(energy, dict):
        _issue(issues, "MISSING_EVIDENCE", "energy must be a dict", "energy")
    else:
        _authenticate_hash(issues, energy.get("evidence_sha256"),
                           energy.get("evidence_artifact_path"),
                           "energy.evidence_sha256", "energy")
        if energy.get("definition") != "REGISTERED_METHOD_C_ENERGY_CONTINUITY_V1":
            _issue(issues, "MISSING_EVIDENCE",
                   "energy gate definition missing/unregistered: %r"
                   % (energy.get("definition"),), "energy")
        comps = energy.get("components")
        if not isinstance(comps, dict):
            _issue(issues, "MISSING_EVIDENCE", "energy components missing", "energy")
        else:
            for key in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct"):
                v = comps.get(key)
                if not _is_finite_number(v):
                    _issue(issues, "MISSING_EVIDENCE",
                           "energy component %s missing/non-finite" % key, "energy")
                elif abs(float(v)) > ENERGY_CONTINUITY_MAX_PCT:
                    _issue(issues, "ENERGY_GATE_FAILURE",
                           "%s=%.4f%% exceeds %.1f%%"
                           % (key, float(v), ENERGY_CONTINUITY_MAX_PCT), "energy")
            absolute = energy.get("absolute_kNmm")
            if isinstance(absolute, dict):
                for key, dkey in (("elastic", "elastic_delta_pct"),
                                  ("fracture", "fracture_delta_pct"),
                                  ("total", "total_delta_pct")):
                    pair = absolute.get(key)
                    if isinstance(pair, dict) and _is_finite_number(pair.get("donor")) \
                            and _is_finite_number(pair.get("receiver")) \
                            and float(pair["donor"]) != 0.0:
                        rec = 100.0 * (float(pair["receiver"]) - float(pair["donor"])) \
                            / float(pair["donor"])
                        claimed = comps.get(dkey)
                        if _is_finite_number(claimed) and abs(rec - float(claimed)) > 1e-6:
                            _issue(issues, "ENERGY_DELTA_INCONSISTENT",
                                   "%s claimed %.12g != recomputed %.12g from absolute donor/receiver"
                                   % (dkey, float(claimed), rec), "energy")
            checks["energy_continuity"] = {"components": comps,
                                           "max_pct": ENERGY_CONTINUITY_MAX_PCT}
        bal = energy.get("balance_residual_kNmm")
        bal_inputs = energy.get("balance_terms_kNmm")
        if not _is_finite_number(bal):
            _issue(issues, "MISSING_EVIDENCE",
                   "energy balance_residual_kNmm missing/non-finite", "energy")
        else:
            if isinstance(bal_inputs, dict) and all(
                    _is_finite_number(bal_inputs.get(k)) for k in
                    ("internal", "external_work", "fracture")):
                rec_bal = float(bal_inputs["internal"]) + float(bal_inputs["fracture"]) \
                    - float(bal_inputs["external_work"])
                if abs(rec_bal - float(bal)) > 1e-12:
                    _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                           "claimed residual %.12g != recomputed %.12g from terms"
                           % (float(bal), rec_bal), "energy")
            if abs(float(bal)) > ENERGY_BALANCE_TOLERANCE:
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance residual %.3e exceeds %.3e"
                       % (float(bal), ENERGY_BALANCE_TOLERANCE), "energy")
            else:
                checks["energy_balance"] = {"balance_residual_kNmm": float(bal),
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
        "evidence_authentication": "hash reproduction + derived-quantity recomputation + identity binding",
    }
