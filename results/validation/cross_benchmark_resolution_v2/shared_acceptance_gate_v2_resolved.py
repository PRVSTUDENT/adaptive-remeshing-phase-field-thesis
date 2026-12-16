# -*- coding: utf-8 -*-
"""
shared_acceptance_gate_v2_resolved.py
=====================================
Resolved Method C Shared Acceptance Gate integrating D1 authentication +
all remaining ORCH61 D1-F01..F10 fixes and Section 6 R01..R12 criteria.

Registered thresholds (UNCHANGED):
  - DAMAGE_TOLERANCE         = 1.0e-7 (bounds and pointwise/continuum healing)
  - FORCE_CONTINUITY_MAX_PCT = 5.0
  - ENERGY_CONTINUITY_MAX_PCT= 5.0
  - ENERGY_BALANCE_TOLERANCE = 1.0e-7 kN*mm
"""
from __future__ import division, print_function

import hashlib
import json
import math
import os
import re

DAMAGE_TOLERANCE = 1.0e-7
FORCE_CONTINUITY_MAX_PCT = 5.0
ENERGY_CONTINUITY_MAX_PCT = 5.0
ENERGY_BALANCE_TOLERANCE = 1.0e-7
DONOR_RF2_FLOOR_KN = 1.0e-6
HOLD_U2_ERR_MAX_MM = 1.0e-6
PHASE_STATIONARITY_MAX = 1.0e-6
MECH_RESIDUAL_MAX = 1.0e-7
MPC_KINEMATIC_MAX = 1.0e-12
HISTORY_DELTA_TOL = -1.0e-12

GATE_SPEC_ID = "METHOD_C_SHARED_ACCEPTANCE_GATE_V2_RESOLVED"
ALLOWED_SCHEMAS = (
    "METHOD_C_ACCEPTANCE_EVIDENCE_V2_AUTH",
    "METHOD_C_ACCEPTANCE_EVIDENCE_V2_RESOLVED",
)
REQUIRED_SECTIONS = (
    "identity",
    "damage_field",
    "continuum_certification",
    "history_provenance",
    "force",
    "energy",
)
SECTION6_SECTIONS = (
    "history_transfer",
    "equilibrium",
    "restart_and_rollback",
    "causal_refinement",
    "fracture_connectivity",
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


def _is_strict_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _valid_hash(v):
    if not isinstance(v, str) or not _HEX64.match(v):
        return False
    return len(set(v.upper())) > 1


def compute_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(65536)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest().upper()


def _issue(issues, category, message, section=None):
    item = {"category": category, "message": message}
    if section is not None:
        item["section"] = section
    issues.append(item)


def _authenticate_hash(issues, claimed, artifact_path, label, section):
    if not _valid_hash(claimed):
        _issue(issues, "MISSING_EVIDENCE",
               "%s missing, malformed or placeholder" % label, section)
        return None
    if not artifact_path or not isinstance(artifact_path, str):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s has no referenced artifact_path for hash verification" % label,
               section)
        return None
    if not os.path.isfile(artifact_path):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s artifact does not exist: %s" % (label, artifact_path), section)
        return None
    actual = compute_sha256(artifact_path)
    if actual != claimed.upper():
        _issue(issues, "EVIDENCE_HASH_MISMATCH",
               "%s sha256 mismatch: claimed=%s actual=%s"
               % (label, claimed.upper(), actual), section)
        return None
    return artifact_path


def _load_json_payload_if_json(issues, path, section, label):
    if not path or not str(path).lower().endswith(".json"):
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        if not isinstance(obj, dict):
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s JSON artifact is not a JSON object" % label, section)
            return None
        return obj
    except Exception as exc:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s JSON artifact unreadable: %r" % (label, exc), section)
        return None


def _check_json_scalar(issues, payload, key, claimed_val, section, label, tol=1e-12):
    if payload is None or key not in payload:
        return
    pv = payload[key]
    if _is_finite_number(pv) and _is_finite_number(claimed_val):
        if abs(float(pv) - float(claimed_val)) > tol:
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s.%s claimed=%r != artifact payload=%r"
                   % (label, key, claimed_val, pv), section)
    elif pv != claimed_val:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s.%s claimed=%r != artifact payload=%r"
               % (label, key, claimed_val, pv), section)


def evaluate_shared_acceptance_gate_v2_resolved(
    record,
    require_section6=True,
    require_raw_energy=True,
    require_identity_artifacts=True,
):
    """Fail-closed evaluation across D1 authentication + ORCH61 + Section 6 R01..R12."""
    issues = []
    checks = {}
    if not isinstance(record, dict):
        _issue(issues, "MISSING_EVIDENCE", "acceptance record must be a dict")
        return _result(issues, checks)

    schema = record.get("schema")
    if schema not in ALLOWED_SCHEMAS:
        _issue(issues, "MISSING_EVIDENCE",
               "schema %r not in allowed %r" % (schema, ALLOWED_SCHEMAS))

    for section in REQUIRED_SECTIONS:
        if section not in record or record[section] is None:
            _issue(issues, "MISSING_EVIDENCE",
                   "required section missing: %s" % section, section)
    if require_section6:
        for section in SECTION6_SECTIONS:
            if section not in record or record[section] is None:
                _issue(issues, "MISSING_EVIDENCE",
                       "required Section 6 section missing: %s" % section, section)
    if issues:
        return _result(issues, checks)

    # ---- identity binding + optional/strict artifact rehashing ------------
    ident = record["identity"]
    if not isinstance(ident, dict):
        _issue(issues, "MISSING_EVIDENCE", "identity must be a dict", "identity")
    else:
        for key in IDENTITY_REQUIRED_KEYS:
            v = ident.get(key)
            if v is None or (isinstance(v, str) and not v.strip()):
                _issue(issues, "MISSING_EVIDENCE",
                       "identity.%s missing" % key, "identity")
        hash_to_art = (
            ("donor_mesh_sha256", "donor_mesh_artifact_path"),
            ("receiver_mesh_sha256", "receiver_mesh_artifact_path"),
            ("source_sha256", "source_artifact_path"),
            ("uel_sha256", "uel_artifact_path"),
        )
        for hkey, akey in hash_to_art:
            if require_identity_artifacts or ident.get(akey) is not None:
                _authenticate_hash(issues, ident.get(hkey), ident.get(akey),
                                   "identity.%s" % hkey, "identity")
            elif not _valid_hash(ident.get(hkey)):
                _issue(issues, "MISSING_EVIDENCE",
                       "identity.%s malformed/placeholder" % hkey, "identity")
        if not _valid_hash(ident.get("donor_field_sha256")):
            _issue(issues, "MISSING_EVIDENCE",
                   "identity.donor_field_sha256 malformed/placeholder", "identity")
        df = record.get("damage_field")
        if isinstance(df, dict) and ident.get("donor_field_sha256") and df.get("donor_field_sha256"):
            if str(ident["donor_field_sha256"]).upper() != str(df["donor_field_sha256"]).upper():
                _issue(issues, "IDENTITY_MISMATCH",
                       "identity.donor_field_sha256 disagrees with damage_field.donor_field_sha256",
                       "identity")
        checks["identity"] = {
            "case_id": ident.get("case_id"),
            "cycle_id": ident.get("cycle_id"),
            "step": ident.get("step"),
            "increment": ident.get("increment"),
        }

    # ---- R01 & R02: damage bounds (no inversion!) + pointwise irreversibility
    df = record["damage_field"]
    if not isinstance(df, dict):
        _issue(issues, "MISSING_EVIDENCE", "damage_field must be a dict", "damage_field")
    else:
        f_art = _authenticate_hash(issues, df.get("field_sha256"),
                                   df.get("field_artifact_path"),
                                   "damage_field.field_sha256", "damage_field")
        _authenticate_hash(issues, df.get("donor_field_sha256"),
                           df.get("donor_field_artifact_path"),
                           "damage_field.donor_field_sha256", "damage_field")
        df_payload = _load_json_payload_if_json(issues, f_art, "damage_field", "damage_field")

        gm = df.get("global_max")
        if gm is not None and not isinstance(gm, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.global_max must be a dict when supplied", "damage_field")

        bounds = df.get("bounds")
        if not isinstance(bounds, dict) or not _is_finite_number(bounds.get("d_min")) \
                or not _is_finite_number(bounds.get("d_max")):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.bounds d_min/d_max missing or non-finite", "damage_field")
        else:
            dmin = float(bounds["d_min"])
            dmax = float(bounds["d_max"])
            if dmin > dmax:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "inverted damage bounds d_min=%.12g > d_max=%.12g" % (dmin, dmax),
                       "damage_field")
            _check_json_scalar(issues, df_payload, "d_min", dmin, "damage_field", "damage_field")
            _check_json_scalar(issues, df_payload, "d_max", dmax, "damage_field", "damage_field")
            bound_violation = max(-dmin, dmax - 1.0)
            checks["damage_bounds"] = {
                "d_min": dmin, "d_max": dmax,
                "bound_violation": bound_violation, "tolerance": DAMAGE_TOLERANCE,
            }
            if not math.isfinite(bound_violation) or bound_violation > DAMAGE_TOLERANCE:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "damage bounds violated: d_min=%.12g d_max=%.12g violation=%.3e > %.3e"
                       % (dmin, dmax, bound_violation, DAMAGE_TOLERANCE), "damage_field")

        # Combined irreversibility error budget check (D1-F04)
        budget = df.get("irreversibility_budget")
        if budget is not None:
            if not isinstance(budget, dict) or not all(
                _is_finite_number(budget.get(k))
                for k in ("projection", "enforcement", "serialization", "evaluation")
            ):
                _issue(issues, "MISSING_EVIDENCE",
                       "irreversibility_budget incomplete", "damage_field")
            else:
                btot = sum(float(budget[k]) for k in ("projection", "enforcement", "serialization", "evaluation"))
                if btot > DAMAGE_TOLERANCE + 1e-16:
                    _issue(issues, "IRREVERSIBILITY_BUDGET_EXCEEDED",
                           "combined error budget %.3e > %.3e" % (btot, DAMAGE_TOLERANCE),
                           "damage_field")

        pw = df.get("pointwise")
        if not isinstance(pw, dict):
            _issue(issues, "MISSING_EVIDENCE",
                   "damage_field.pointwise evidence missing", "damage_field")
        else:
            pairs = pw.get("pairs")
            cov = pw.get("coverage_fraction")
            min_dd = pw.get("min_delta_d")
            n_expected = pw.get("n_pairs")
            if not isinstance(pairs, list) or not pairs:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise per-pair evidence missing", "damage_field")
            if not _is_finite_number(cov) or float(cov) != 1.0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise coverage_fraction must be 1.0", "damage_field")
            if n_expected is None or not _is_strict_int(n_expected) or n_expected != len(pairs or []):
                _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                       "pointwise.n_pairs=%r must equal len(pairs)=%d"
                       % (n_expected, len(pairs or [])), "damage_field")
            exp_mesh_pairs = pw.get("expected_mesh_pair_count")
            if exp_mesh_pairs is not None:
                if not _is_strict_int(exp_mesh_pairs) or len(pairs or []) != exp_mesh_pairs:
                    _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                           "pairs=%d != expected_mesh_pair_count=%r"
                           % (len(pairs or []), exp_mesh_pairs), "damage_field")

            recomputed = []
            seen_ids = set()
            if isinstance(pairs, list) and pairs:
                bad_pair = False
                for idx_p, p in enumerate(pairs):
                    if not isinstance(p, dict) or not _is_finite_number(p.get("donor")) \
                            or not _is_finite_number(p.get("receiver")):
                        bad_pair = True
                        break
                    pid = p.get("id", p.get("gp_id", idx_p))
                    if pid in seen_ids:
                        _issue(issues, "DUPLICATE_PAIR_ID",
                               "duplicate pointwise pair id=%r" % (pid,), "damage_field")
                        break
                    seen_ids.add(pid)
                    recomputed.append(float(p["receiver"]) - float(p["donor"]))
                if bad_pair:
                    _issue(issues, "MISSING_EVIDENCE",
                           "pointwise pair entry malformed", "damage_field")
                elif len(recomputed) == len(pairs):
                    rec_min = min(recomputed)
                    if not _is_finite_number(min_dd):
                        _issue(issues, "MISSING_EVIDENCE",
                               "pointwise min_delta_d missing/non-finite", "damage_field")
                    elif abs(float(min_dd) - rec_min) > 1e-12:
                        _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                               "claimed min_delta_d=%.12g != recomputed %.12g"
                               % (float(min_dd), rec_min), "damage_field")
                    _check_json_scalar(issues, df_payload, "min_delta_d", rec_min, "damage_field", "damage_field")
                    checks["pointwise_irreversibility"] = {
                        "min_delta_d": rec_min, "tolerance": DAMAGE_TOLERANCE, "n_pairs": len(pairs),
                    }
                    if rec_min < -DAMAGE_TOLERANCE:
                        _issue(issues, "LOCAL_HEALING_DETECTED",
                               "pointwise local healing detected: min_delta_d=%.12g < -%.3e"
                               % (rec_min, DAMAGE_TOLERANCE), "damage_field")

    # ---- R03: continuum cross-mesh certification --------------------------
    cc = record["continuum_certification"]
    if not isinstance(cc, dict):
        _issue(issues, "MISSING_EVIDENCE", "continuum_certification must be a dict", "continuum_certification")
    else:
        c_art = _authenticate_hash(issues, cc.get("certifier_sha256"),
                                   cc.get("certifier_artifact_path"),
                                   "continuum.certifier_sha256", "continuum_certification")
        cc_payload = _load_json_payload_if_json(issues, c_art, "continuum_certification", "continuum_certification")
        status = cc.get("status")
        cert_frac = cc.get("certified_area_fraction")
        unr_area = cc.get("unresolved_area_mm2")
        fail_area = cc.get("failed_area_mm2")
        unr_pairs = cc.get("unresolved_pair_count")
        if status is None or cert_frac is None or unr_area is None or \
                fail_area is None or not _is_strict_int(unr_pairs):
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certification fields incomplete/non-int", "continuum_certification")
        else:
            _check_json_scalar(issues, cc_payload, "certified_area_fraction", cert_frac, "continuum_certification", "continuum")
            _check_json_scalar(issues, cc_payload, "unresolved_area_mm2", unr_area, "continuum_certification", "continuum")
            _check_json_scalar(issues, cc_payload, "failed_area_mm2", fail_area, "continuum_certification", "continuum")
            _check_json_scalar(issues, cc_payload, "unresolved_pair_count", unr_pairs, "continuum_certification", "continuum")
            bad = (status != "CERTIFIED"
                   or not _is_finite_number(cert_frac) or float(cert_frac) != 1.0
                   or not _is_finite_number(unr_area) or float(unr_area) != 0.0
                   or not _is_finite_number(fail_area) or float(fail_area) != 0.0
                   or unr_pairs != 0)
            checks["continuum_certification"] = {
                "status": status, "certified_area_fraction": cert_frac,
                "unresolved_area_mm2": unr_area, "failed_area_mm2": fail_area,
                "unresolved_pair_count": unr_pairs,
            }
            if bad:
                _issue(issues, "UNRESOLVED_CONTINUUM_CERTIFICATION",
                       "continuum certification incomplete: status=%r cert=%r unr=%r fail=%r unr_pairs=%r"
                       % (status, cert_frac, unr_area, fail_area, unr_pairs), "continuum_certification")

    # ---- R08: committed history provenance (NOW hash-authenticated on disk!) ----
    hp = record["history_provenance"]
    if not isinstance(hp, dict):
        _issue(issues, "MISSING_EVIDENCE", "history_provenance must be a dict", "history_provenance")
    else:
        _authenticate_hash(issues, hp.get("committed_checkpoint_sha256"),
                           hp.get("committed_checkpoint_artifact_path"),
                           "history_provenance.committed_checkpoint_sha256",
                           "history_provenance")
        p_art = _authenticate_hash(issues, hp.get("provenance_evidence_sha256"),
                                   hp.get("provenance_evidence_artifact_path"),
                                   "history_provenance.provenance_evidence_sha256",
                                   "history_provenance")
        hp_payload = _load_json_payload_if_json(issues, p_art, "history_provenance", "history_provenance")
        _check_json_scalar(issues, hp_payload, "classification", hp.get("classification"),
                           "history_provenance", "history_provenance")
        ok = (hp.get("classification") == "AUTHENTIC_COMMITTED"
              and hp.get("trial_proxy") is False
              and hp.get("native_restart_verified") is True)
        checks["history_provenance"] = {
            "classification": hp.get("classification"),
            "trial_proxy": hp.get("trial_proxy"),
            "native_restart_verified": hp.get("native_restart_verified"),
        }
        if not ok:
            _issue(issues, "UNAUTHENTICATED_COMMITTED_HISTORY",
                   "committed history provenance not authenticated", "history_provenance")

    # ---- Force continuity (recomputed + positive floor + hold u2 check) -
    force = record["force"]
    if not isinstance(force, dict):
        _issue(issues, "MISSING_EVIDENCE", "force must be a dict", "force")
    else:
        donor = force.get("donor_rf2_kN")
        recv = force.get("receiver_step1_rf2_kN")
        delta = force.get("delta_pct")
        if not _is_finite_number(donor) or not _is_finite_number(recv) or not _is_finite_number(delta):
            _issue(issues, "MISSING_EVIDENCE", "force donor/receiver/delta missing/non-finite", "force")
        else:
            donor, recv, delta = float(donor), float(recv), float(delta)
            if donor < DONOR_RF2_FLOOR_KN:
                _issue(issues, "MISSING_EVIDENCE",
                       "donor_rf2_kN=%.3e below floor %.3e" % (donor, DONOR_RF2_FLOOR_KN), "force")
            else:
                recomputed = 100.0 * (recv - donor) / donor
                if abs(recomputed - delta) > 1e-9 * max(1.0, abs(recomputed)):
                    _issue(issues, "FORCE_DELTA_INCONSISTENT",
                           "claimed delta_pct=%.12g != recomputed %.12g" % (delta, recomputed), "force")
                checks["force_continuity"] = {
                    "donor_rf2_kN": donor, "receiver_step1_rf2_kN": recv,
                    "recomputed_delta_pct": recomputed, "max_pct": FORCE_CONTINUITY_MAX_PCT,
                }
                if abs(recomputed) > FORCE_CONTINUITY_MAX_PCT:
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "recomputed force discontinuity %.4f%% exceeds +/-%.1f%%"
                           % (recomputed, FORCE_CONTINUITY_MAX_PCT), "force")
        u2_err = force.get("hold_u2_err_mm")
        if u2_err is not None:
            if not _is_finite_number(u2_err) or abs(float(u2_err)) > HOLD_U2_ERR_MAX_MM:
                _issue(issues, "HOLD_DISPLACEMENT_MISMATCH",
                       "hold_u2_err_mm=%r exceeds %.3e" % (u2_err, HOLD_U2_ERR_MAX_MM), "force")

    # ---- Energy continuity + raw balance recomputation -------------------
    energy = record["energy"]
    if not isinstance(energy, dict):
        _issue(issues, "MISSING_EVIDENCE", "energy must be a dict", "energy")
    else:
        e_art = _authenticate_hash(issues, energy.get("evidence_sha256"),
                                   energy.get("evidence_artifact_path"),
                                   "energy.evidence_sha256", "energy")
        e_payload = _load_json_payload_if_json(issues, e_art, "energy", "energy")
        comps = energy.get("components")
        abs_comps = energy.get("absolute_kNmm")
        if not isinstance(comps, dict):
            _issue(issues, "MISSING_EVIDENCE", "energy components missing", "energy")
        else:
            for key in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct"):
                v = comps.get(key)
                if not _is_finite_number(v):
                    _issue(issues, "MISSING_EVIDENCE", "energy %s missing" % key, "energy")
                else:
                    vf = float(v)
                    if require_raw_energy or (isinstance(abs_comps, dict) and key.replace("_delta_pct", "") in abs_comps):
                        cname = key.replace("_delta_pct", "")
                        pair = abs_comps.get(cname) if isinstance(abs_comps, dict) else None
                        if not isinstance(pair, dict) or not _is_finite_number(pair.get("donor")) \
                                or not _is_finite_number(pair.get("receiver")) or float(pair["donor"]) <= 0.0:
                            _issue(issues, "MISSING_EVIDENCE",
                                   "energy.absolute_kNmm.%s missing or non-positive donor" % cname, "energy")
                        else:
                            rec_pct = 100.0 * (float(pair["receiver"]) - float(pair["donor"])) / float(pair["donor"])
                            if abs(rec_pct - vf) > 1e-6 * max(1.0, abs(rec_pct)):
                                _issue(issues, "ENERGY_DELTA_INCONSISTENT",
                                       "claimed %s=%.12g != recomputed %.12g" % (key, vf, rec_pct), "energy")
                            vf = rec_pct
                    if abs(vf) > ENERGY_CONTINUITY_MAX_PCT:
                        _issue(issues, "ENERGY_GATE_FAILURE",
                               "%s=%.4f%% exceeds %.1f%%" % (key, vf, ENERGY_CONTINUITY_MAX_PCT), "energy")
            checks["energy_continuity"] = {"components": comps, "max_pct": ENERGY_CONTINUITY_MAX_PCT}

        bal = energy.get("balance_residual_kNmm")
        bal_inputs = energy.get("balance_terms_kNmm")
        if not _is_finite_number(bal):
            _issue(issues, "MISSING_EVIDENCE", "balance_residual_kNmm missing/non-finite", "energy")
        else:
            balf = float(bal)
            if require_raw_energy or bal_inputs is not None:
                if not isinstance(bal_inputs, dict) or not all(
                    _is_finite_number(bal_inputs.get(k)) for k in ("internal", "external_work", "fracture")
                ):
                    _issue(issues, "MISSING_EVIDENCE", "energy.balance_terms_kNmm missing/incomplete", "energy")
                else:
                    rec_bal = float(bal_inputs["internal"]) + float(bal_inputs["fracture"]) - float(bal_inputs["external_work"])
                    _check_json_scalar(issues, e_payload, "balance_residual_kNmm", balf, "energy", "energy")
                    if abs(rec_bal - balf) > 1e-12:
                        _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                               "claimed balance=%.12g != recomputed %.12g" % (balf, rec_bal), "energy")
                    balf = rec_bal
            if abs(balf) > ENERGY_BALANCE_TOLERANCE:
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance residual %.3e > %.3e" % (balf, ENERGY_BALANCE_TOLERANCE), "energy")
            checks["energy_balance"] = {"balance_residual_kNmm": balf, "tolerance": ENERGY_BALANCE_TOLERANCE}

    # ---- Section 6 R05..R12 criteria --------------------------------------
    _evaluate_section6_extensions(record, issues, checks, required=require_section6)
    return _result(issues, checks)


def _evaluate_section6_extensions(record, issues, checks, required):
    ht = record.get("history_transfer")
    if ht is not None or required:
        if not isinstance(ht, dict):
            _issue(issues, "MISSING_EVIDENCE", "history_transfer missing/invalid", "history_transfer")
        else:
            cov = ht.get("gp_coverage_fraction")
            hmin = ht.get("h_min")
            mdh = ht.get("min_delta_h")
            if not (_is_finite_number(cov) and float(cov) == 1.0 and
                    _is_finite_number(hmin) and float(hmin) >= 0.0 and
                    _is_finite_number(mdh) and float(mdh) >= HISTORY_DELTA_TOL and
                    ht.get("conservative_lb_pass") is True):
                _issue(issues, "HISTORY_TRANSFER_FAIL",
                       "R05 history transfer check failed: %r" % (ht,), "history_transfer")
            checks["history_transfer"] = ht

    eq = record.get("equilibrium")
    if eq is not None or required:
        if not isinstance(eq, dict):
            _issue(issues, "MISSING_EVIDENCE", "equilibrium missing/invalid", "equilibrium")
        else:
            ps = eq.get("phase_stationarity_inf")
            mf = eq.get("mech_free_dof_inf")
            dr = eq.get("dirichlet_rf_inf")
            rp = eq.get("rp_coupling_inf")
            mk = eq.get("mpc_kinematic_inf", 0.0)
            ok = (
                _is_finite_number(ps) and float(ps) <= PHASE_STATIONARITY_MAX
                and _is_finite_number(mf) and float(mf) <= MECH_RESIDUAL_MAX
                and _is_finite_number(dr) and float(dr) <= MECH_RESIDUAL_MAX
                and _is_finite_number(rp) and float(rp) <= MECH_RESIDUAL_MAX
                and _is_finite_number(mk) and float(mk) <= MPC_KINEMATIC_MAX
            )
            if not ok:
                _issue(issues, "EQUILIBRIUM_GATE_FAIL",
                       "R06/R07 equilibrium residuals exceeded or incomplete: %r" % (eq,), "equilibrium")
            checks["equilibrium"] = eq

    rr = record.get("restart_and_rollback")
    if rr is not None or required:
        if not isinstance(rr, dict) or not (
            rr.get("restart_parity_pass") is True
            and rr.get("rollback_verified") is True
            and rr.get("trial_contamination_detected") is False
        ):
            _issue(issues, "RESTART_OR_ROLLBACK_FAIL",
                   "R09/R10 restart/rollback verification failed: %r" % (rr,), "restart_and_rollback")
        checks["restart_and_rollback"] = rr

    cr = record.get("causal_refinement")
    if cr is not None or required:
        if not isinstance(cr, dict) or not (
            cr.get("donor_cutoff_only") is True
            and cr.get("future_corridor_seeded") is False
            and cr.get("mesh_changed_physically") is True
        ):
            _issue(issues, "CAUSAL_REFINEMENT_FAIL",
                   "R11 causal refinement verification failed: %r" % (cr,), "causal_refinement")
        checks["causal_refinement"] = cr

    fc = record.get("fracture_connectivity")
    if fc is not None or required:
        if not isinstance(fc, dict) or fc.get("connectivity_method") == "global_max_proxy":
            _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                   "R12 authentic fracture connectivity evidence missing/proxy", "fracture_connectivity")
        elif str((record.get("identity") or {}).get("case_id", "")).upper().startswith("CASE_4"):
            ligs = fc.get("ligaments")
            if not isinstance(ligs, dict) or not all(
                k in ligs for k in ("h1-h2", "h2-h3", "h3-h4", "h4-h5")
            ):
                _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                       "Case 4 requires all 4 ligament records (h1-h2..h4-h5)", "fracture_connectivity")
        checks["fracture_connectivity"] = fc


def _result(issues, checks):
    return {
        "spec_id": GATE_SPEC_ID,
        "verdict": "PASS" if not issues else "REJECT",
        "passed": not issues,
        "issues": issues,
        "checks": checks,
        "tolerance": DAMAGE_TOLERANCE,
        "global_max_is_diagnostic_only": True,
        "evidence_authentication": "disk rehash + JSON payload cross-check + derived recomputation + Section 6 R01-R12",
    }
