# -*- coding: utf-8 -*-
"""
shared_acceptance_gate_v2_resolved.py
=====================================
Resolved Method C Shared Acceptance Gate closing D1-F01..F10, Section 6
R01..R12, and independent review findings CBV2-BLOCK-01 through CBV2-BLOCK-05.

Registered thresholds (UNCHANGED):
  - DAMAGE_TOLERANCE          = 1.0e-7 (bounds and pointwise/continuum healing)
  - FORCE_CONTINUITY_MAX_PCT  = 5.0
  - ENERGY_CONTINUITY_MAX_PCT = 5.0
  - ENERGY_BALANCE_TOLERANCE  = 1.0e-7 kN*mm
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
ALLOWED_CONNECTIVITY_METHODS = (
    "EXACT_NODAL_GRAPH_CONNECTED",
    "DAMAGE_PATH_COMPONENT_GRAPH",
    "BOUNDARY_TO_BOUNDARY_SEVERANCE_GRAPH",
    "topological_perimeter_graph",
    "ligament_graph",
)
ALLOWED_OPERATION_SCOPES = ("INTERMEDIATE_TRANSITION", "COMPLETE_FRACTURE")
ALLOWED_LIGAMENT_STATES = ("INTACT", "PARTIAL", "SEVERED")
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


def _load_required_json_artifact(issues, claimed, artifact_path, section, label):
    """Authenticate file hash AND require non-empty valid JSON object payload."""
    ap = _authenticate_hash(issues, claimed, artifact_path, "%s_sha256" % label, section)
    if ap is None:
        return None
    if not str(ap).lower().endswith(".json"):
        _issue(issues, "UNAUTHENTICATED_EVIDENCE",
               "%s requires typed .json artifact, got %s" % (label, ap), section)
        return None
    try:
        with open(ap, "r", encoding="utf-8") as fh:
            obj = json.load(fh)
        if not isinstance(obj, dict) or not obj:
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s JSON artifact is empty or not an object" % label, section)
            return None
        return obj
    except Exception as exc:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s JSON artifact unreadable: %r" % (label, exc), section)
        return None


def _require_json_field(issues, payload, key, expected_val, section, label, tol=1e-12):
    if payload is None:
        return
    if key not in payload:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s missing required JSON payload key '%s'" % (label, key), section)
        return
    pv = payload[key]
    if _is_finite_number(pv) and _is_finite_number(expected_val):
        if abs(float(pv) - float(expected_val)) > tol:
            _issue(issues, "PAYLOAD_MISMATCH",
                   "%s.%s claimed=%r != artifact payload=%r"
                   % (label, key, expected_val, pv), section)
    elif pv != expected_val:
        _issue(issues, "PAYLOAD_MISMATCH",
               "%s.%s claimed=%r != artifact payload=%r"
               % (label, key, expected_val, pv), section)


def _check_payload_provenance(issues, payload, ident, section, label):
    if payload is None or not isinstance(ident, dict):
        return
    for k in ("case_id", "step", "increment"):
        if k in payload:
            _require_json_field(issues, payload, k, ident.get(k), section, label)
    if "receiver_mesh_sha256" in payload and ident.get("receiver_mesh_sha256"):
        if str(payload["receiver_mesh_sha256"]).upper() != str(ident["receiver_mesh_sha256"]).upper():
            _issue(issues, "IDENTITY_MISMATCH",
                   "%s receiver_mesh_sha256 disagrees with identity" % label, section)


def _check_nonneg_residual(issues, eq, key, max_tol, checks_name="equilibrium"):
    val = eq.get(key)
    if not _is_finite_number(val) or float(val) < 0.0 or float(val) > max_tol:
        _issue(issues, "EQUILIBRIUM_GATE_FAIL",
               "equilibrium.%s=%r invalid (must be finite in [0, %.3e])" % (key, val, max_tol),
               checks_name)
        return False
    return True


def evaluate_shared_acceptance_gate_v2_resolved(
    record,
    require_section6=True,
    require_raw_energy=True,
    require_identity_artifacts=True,
):
    """Fail-closed evaluation across D1 authentication + CBV2-BLOCK-01..05 + Section 6."""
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

    # ---- identity binding + disk artifact rehashing ----------------------
    ident = record["identity"]
    if not isinstance(ident, dict):
        _issue(issues, "MISSING_EVIDENCE", "identity must be a dict", "identity")
        return _result(issues, checks)
    for key in IDENTITY_REQUIRED_KEYS:
        v = ident.get(key)
        if v is None or (isinstance(v, str) and not v.strip()):
            _issue(issues, "MISSING_EVIDENCE", "identity.%s missing" % key, "identity")
    for hkey, akey in (
        ("donor_mesh_sha256", "donor_mesh_artifact_path"),
        ("receiver_mesh_sha256", "receiver_mesh_artifact_path"),
        ("source_sha256", "source_artifact_path"),
        ("uel_sha256", "uel_artifact_path"),
    ):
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
    checks["identity"] = {k: ident.get(k) for k in ("case_id", "cycle_id", "step", "increment")}

    # ---- R01 & R02: damage bounds + complete material-point inventory ------
    if not isinstance(df, dict):
        _issue(issues, "MISSING_EVIDENCE", "damage_field must be a dict", "damage_field")
    else:
        df_payload = _load_required_json_artifact(
            issues, df.get("field_sha256"), df.get("field_artifact_path"),
            "damage_field", "damage_field.field"
        )
        _check_payload_provenance(issues, df_payload, ident, "damage_field", "damage_field")
        _authenticate_hash(issues, df.get("donor_field_sha256"),
                           df.get("donor_field_artifact_path"),
                           "damage_field.donor_field_sha256", "damage_field")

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
            dmin, dmax = float(bounds["d_min"]), float(bounds["d_max"])
            if dmin > dmax:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "inverted damage bounds d_min=%.12g > d_max=%.12g" % (dmin, dmax),
                       "damage_field")
            _require_json_field(issues, df_payload, "d_min", dmin, "damage_field", "damage_field")
            _require_json_field(issues, df_payload, "d_max", dmax, "damage_field", "damage_field")
            bvio = max(-dmin, dmax - 1.0)
            checks["damage_bounds"] = {"d_min": dmin, "d_max": dmax, "bound_violation": bvio, "tolerance": DAMAGE_TOLERANCE}
            if not math.isfinite(bvio) or bvio > DAMAGE_TOLERANCE:
                _issue(issues, "DAMAGE_BOUND_VIOLATION",
                       "damage bounds violated: d_min=%.12g d_max=%.12g violation=%.3e > %.3e"
                       % (dmin, dmax, bvio, DAMAGE_TOLERANCE), "damage_field")

        # CBV2-BLOCK-05: non-negative finite irreversibility budget
        budget = df.get("irreversibility_budget")
        if budget is not None:
            bkeys = ("projection", "enforcement", "serialization", "evaluation")
            if not isinstance(budget, dict) or not all(_is_finite_number(budget.get(k)) for k in bkeys):
                _issue(issues, "MISSING_EVIDENCE", "irreversibility_budget incomplete", "damage_field")
            elif any(float(budget[k]) < 0.0 for k in bkeys):
                _issue(issues, "IRREVERSIBILITY_BUDGET_INVALID",
                       "irreversibility_budget terms must be non-negative: %r" % (budget,), "damage_field")
            else:
                btot = sum(float(budget[k]) for k in bkeys)
                if btot > DAMAGE_TOLERANCE + 1e-16:
                    _issue(issues, "IRREVERSIBILITY_BUDGET_EXCEEDED",
                           "combined error budget %.3e > %.3e" % (btot, DAMAGE_TOLERANCE), "damage_field")

        # CBV2-BLOCK-03: strict complete material-point pointwise inventory
        pw = df.get("pointwise")
        if not isinstance(pw, dict):
            _issue(issues, "MISSING_EVIDENCE", "damage_field.pointwise missing", "damage_field")
        else:
            pairs = pw.get("pairs")
            cov = pw.get("coverage_fraction")
            min_dd = pw.get("min_delta_d")
            n_expected = pw.get("n_pairs")
            exp_mesh_pairs = pw.get("expected_mesh_pair_count")
            if not isinstance(pairs, list) or not pairs:
                _issue(issues, "MISSING_EVIDENCE", "pointwise per-pair evidence missing", "damage_field")
            if not _is_finite_number(cov) or float(cov) != 1.0:
                _issue(issues, "MISSING_EVIDENCE", "pointwise coverage_fraction must be 1.0", "damage_field")
            if not _is_strict_int(exp_mesh_pairs) or exp_mesh_pairs <= 0:
                _issue(issues, "MISSING_EVIDENCE",
                       "pointwise.expected_mesh_pair_count is mandatory positive int", "damage_field")
            if not _is_strict_int(n_expected) or n_expected != len(pairs or []) \
                    or (_is_strict_int(exp_mesh_pairs) and len(pairs or []) != exp_mesh_pairs):
                _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                       "pointwise pairs=%d n_pairs=%r expected_mesh_pair_count=%r mismatch"
                       % (len(pairs or []), n_expected, exp_mesh_pairs), "damage_field")

            recomputed = []
            seen_ids = set()
            if isinstance(pairs, list) and pairs:
                bad_pair = False
                for p in pairs:
                    if not isinstance(p, dict) or not _is_finite_number(p.get("donor")) \
                            or not _is_finite_number(p.get("receiver")):
                        bad_pair = True
                        break
                    pid = p.get("id") if "id" in p else p.get("gp_id")
                    if not isinstance(pid, str) or not pid.strip():
                        _issue(issues, "MISSING_EVIDENCE",
                               "pointwise pair missing explicit material-point string id", "damage_field")
                        bad_pair = True
                        break
                    if pid in seen_ids:
                        _issue(issues, "DUPLICATE_PAIR_ID",
                               "duplicate pointwise pair id=%r" % (pid,), "damage_field")
                        bad_pair = True
                        break
                    seen_ids.add(pid)
                    recomputed.append(float(p["receiver"]) - float(p["donor"]))

                exp_ids = pw.get("expected_pair_ids")
                if exp_ids is not None:
                    if not isinstance(exp_ids, list) or len(exp_ids) != len(set(exp_ids)):
                        _issue(issues, "MISSING_EVIDENCE",
                               "expected_pair_ids must be a list of unique ids", "damage_field")
                    elif not bad_pair:
                        exp_set = set(exp_ids)
                        missing_ids = exp_set - seen_ids
                        extra_ids = seen_ids - exp_set
                        if missing_ids or extra_ids:
                            _issue(issues, "POINTWISE_INVENTORY_MISMATCH",
                                   "pair inventory mismatch: missing=%d extra=%d"
                                   % (len(missing_ids), len(extra_ids)), "damage_field")

                if bad_pair:
                    if not any(i["category"] in ("MISSING_EVIDENCE", "DUPLICATE_PAIR_ID") and i.get("section") == "damage_field" for i in issues):
                        _issue(issues, "MISSING_EVIDENCE", "pointwise pair entry malformed", "damage_field")
                elif len(recomputed) == len(pairs):
                    rec_min = min(recomputed)
                    if not _is_finite_number(min_dd):
                        _issue(issues, "MISSING_EVIDENCE", "pointwise min_delta_d missing", "damage_field")
                    elif abs(float(min_dd) - rec_min) > 1e-12:
                        _issue(issues, "POINTWISE_SUMMARY_MISMATCH",
                               "claimed min_delta_d=%.12g != recomputed %.12g" % (float(min_dd), rec_min), "damage_field")
                    _require_json_field(issues, df_payload, "min_delta_d", rec_min, "damage_field", "damage_field")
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
        cc_payload = _load_required_json_artifact(
            issues, cc.get("certifier_sha256"), cc.get("certifier_artifact_path"),
            "continuum_certification", "continuum.certifier"
        )
        _check_payload_provenance(issues, cc_payload, ident, "continuum_certification", "continuum")
        status = cc.get("status")
        cert_frac = cc.get("certified_area_fraction")
        unr_area = cc.get("unresolved_area_mm2")
        fail_area = cc.get("failed_area_mm2")
        unr_pairs = cc.get("unresolved_pair_count")
        if status is None or cert_frac is None or unr_area is None \
                or fail_area is None or not _is_strict_int(unr_pairs):
            _issue(issues, "MISSING_EVIDENCE",
                   "continuum certification fields incomplete/non-int", "continuum_certification")
        else:
            _require_json_field(issues, cc_payload, "certified_area_fraction", cert_frac, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "unresolved_area_mm2", unr_area, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "failed_area_mm2", fail_area, "continuum_certification", "continuum")
            _require_json_field(issues, cc_payload, "unresolved_pair_count", unr_pairs, "continuum_certification", "continuum")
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

    # ---- R08: committed history provenance --------------------------------
    hp = record["history_provenance"]
    if not isinstance(hp, dict):
        _issue(issues, "MISSING_EVIDENCE", "history_provenance must be a dict", "history_provenance")
    else:
        _authenticate_hash(issues, hp.get("committed_checkpoint_sha256"),
                           hp.get("committed_checkpoint_artifact_path"),
                           "history_provenance.committed_checkpoint_sha256",
                           "history_provenance")
        hp_payload = _load_required_json_artifact(
            issues, hp.get("provenance_evidence_sha256"), hp.get("provenance_evidence_artifact_path"),
            "history_provenance", "history_provenance.provenance_evidence"
        )
        _check_payload_provenance(issues, hp_payload, ident, "history_provenance", "history_provenance")
        _require_json_field(issues, hp_payload, "classification", hp.get("classification"),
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

    # ---- CBV2-BLOCK-02/05: Force continuity + authenticated reaction + hold u2
    force = record["force"]
    fc_sec = record.get("fracture_connectivity")
    if not isinstance(force, dict):
        _issue(issues, "MISSING_EVIDENCE", "force must be a dict", "force")
    else:
        f_payload = _load_required_json_artifact(
            issues, force.get("reaction_history_sha256"), force.get("reaction_history_artifact_path"),
            "force", "force.reaction_history"
        )
        _check_payload_provenance(issues, f_payload, ident, "force", "force")
        donor = force.get("donor_rf2_kN")
        recv = force.get("receiver_step1_rf2_kN")
        delta = force.get("delta_pct")
        f_mode = force.get("force_mode", "HOLD_TRANSITION")
        if f_mode not in ("HOLD_TRANSITION", "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL"):
            _issue(issues, "MISSING_EVIDENCE", "force.force_mode=%r invalid" % (f_mode,), "force")

        if not _is_finite_number(donor) or not _is_finite_number(recv) or not _is_finite_number(delta):
            _issue(issues, "MISSING_EVIDENCE", "force donor/receiver/delta missing/non-finite", "force")
        else:
            donor, recv, delta = float(donor), float(recv), float(delta)
            _require_json_field(issues, f_payload, "donor_rf2_kN", donor, "force", "force")
            _require_json_field(issues, f_payload, "receiver_step1_rf2_kN", recv, "force", "force")
            if f_mode == "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL":
                if not isinstance(fc_sec, dict) or fc_sec.get("operation_scope") != "COMPLETE_FRACTURE":
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "NEAR_ZERO_COMPLETE_FRACTURE_TERMINAL requires COMPLETE_FRACTURE connectivity", "force")
                checks["force_continuity"] = {
                    "force_mode": f_mode, "donor_rf2_kN": donor, "receiver_step1_rf2_kN": recv,
                }
            elif donor < DONOR_RF2_FLOOR_KN:
                _issue(issues, "MISSING_EVIDENCE",
                       "donor_rf2_kN=%.3e below floor %.3e" % (donor, DONOR_RF2_FLOOR_KN), "force")
            else:
                recomputed = 100.0 * (recv - donor) / donor
                if abs(recomputed - delta) > 1e-9 * max(1.0, abs(recomputed)):
                    _issue(issues, "FORCE_DELTA_INCONSISTENT",
                           "claimed delta_pct=%.12g != recomputed %.12g" % (delta, recomputed), "force")
                checks["force_continuity"] = {
                    "force_mode": f_mode, "donor_rf2_kN": donor,
                    "receiver_step1_rf2_kN": recv, "recomputed_delta_pct": recomputed,
                    "max_pct": FORCE_CONTINUITY_MAX_PCT,
                }
                if abs(recomputed) > FORCE_CONTINUITY_MAX_PCT:
                    _issue(issues, "FORCE_CONTINUITY_FAIL",
                           "recomputed force discontinuity %.4f%% exceeds +/-%.1f%%"
                           % (recomputed, FORCE_CONTINUITY_MAX_PCT), "force")

        du2 = force.get("hold_u2_donor_mm")
        ru2 = force.get("hold_u2_receiver_mm")
        u2_err = force.get("hold_u2_err_mm")
        if not _is_finite_number(du2) or not _is_finite_number(ru2) or not _is_finite_number(u2_err):
            _issue(issues, "MISSING_EVIDENCE",
                   "force hold_u2_donor_mm, hold_u2_receiver_mm and hold_u2_err_mm are mandatory", "force")
        else:
            rec_u2_err = abs(float(ru2) - float(du2))
            _require_json_field(issues, f_payload, "hold_u2_donor_mm", float(du2), "force", "force")
            _require_json_field(issues, f_payload, "hold_u2_receiver_mm", float(ru2), "force", "force")
            if abs(float(u2_err) - rec_u2_err) > 1e-12:
                _issue(issues, "PAYLOAD_MISMATCH",
                       "claimed hold_u2_err_mm=%.12g != |ru2-du2|=%.12g" % (float(u2_err), rec_u2_err), "force")
            if rec_u2_err > HOLD_U2_ERR_MAX_MM:
                _issue(issues, "HOLD_DISPLACEMENT_MISMATCH",
                       "recomputed hold_u2_err=%.3e > %.3e" % (rec_u2_err, HOLD_U2_ERR_MAX_MM), "force")

    # ---- CBV2-BLOCK-02/05: Energy continuity + raw non-double-counted balance
    energy = record["energy"]
    if not isinstance(energy, dict):
        _issue(issues, "MISSING_EVIDENCE", "energy must be a dict", "energy")
    else:
        e_payload = _load_required_json_artifact(
            issues, energy.get("evidence_sha256"), energy.get("evidence_artifact_path"),
            "energy", "energy.evidence"
        )
        _check_payload_provenance(issues, e_payload, ident, "energy", "energy")
        comps = energy.get("components")
        abs_comps = energy.get("absolute_kNmm")
        if not isinstance(comps, dict):
            _issue(issues, "MISSING_EVIDENCE", "energy components missing", "energy")
        else:
            for key in ("elastic_delta_pct", "fracture_delta_pct", "total_delta_pct"):
                v = comps.get(key)
                if not _is_finite_number(v):
                    _issue(issues, "MISSING_EVIDENCE", "energy %s missing" % key, "energy")
                    continue
                vf = float(v)
                cname = key.replace("_delta_pct", "")
                if require_raw_energy or (isinstance(abs_comps, dict) and cname in abs_comps):
                    pair = abs_comps.get(cname) if isinstance(abs_comps, dict) else None
                    if not isinstance(pair, dict) or not _is_finite_number(pair.get("donor")) \
                            or not _is_finite_number(pair.get("receiver")) or float(pair["donor"]) <= 0.0 \
                            or float(pair["receiver"]) < 0.0:
                        _issue(issues, "MISSING_EVIDENCE",
                               "energy.absolute_kNmm.%s missing or non-positive donor" % cname, "energy")
                    else:
                        rec_pct = 100.0 * (float(pair["receiver"]) - float(pair["donor"])) / float(pair["donor"])
                        if abs(rec_pct - vf) > 1e-6 * max(1.0, abs(rec_pct)):
                            _issue(issues, "ENERGY_DELTA_INCONSISTENT",
                                   "claimed %s=%.12g != recomputed %.12g" % (key, vf, rec_pct), "energy")
                        _require_json_field(issues, e_payload, "%s_donor_kNmm" % cname, float(pair["donor"]), "energy", "energy")
                        _require_json_field(issues, e_payload, "%s_receiver_kNmm" % cname, float(pair["receiver"]), "energy", "energy")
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
            req_bkeys = ("elastic", "fracture", "total", "external_work")
            if not isinstance(bal_inputs, dict) or not all(_is_finite_number(bal_inputs.get(k)) for k in req_bkeys):
                _issue(issues, "MISSING_EVIDENCE",
                       "energy.balance_terms_kNmm must contain elastic, fracture, total, external_work", "energy")
            elif any(float(bal_inputs[k]) < 0.0 for k in req_bkeys):
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance terms cannot be negative: %r" % (bal_inputs,), "energy")
            else:
                el_v = float(bal_inputs["elastic"])
                fr_v = float(bal_inputs["fracture"])
                tot_v = float(bal_inputs["total"])
                ext_v = float(bal_inputs["external_work"])
                if abs(tot_v - (el_v + fr_v)) > ENERGY_BALANCE_TOLERANCE:
                    _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                           "total=%.12g disagrees with elastic+fracture=%.12g (no double-counting/omission)"
                           % (tot_v, el_v + fr_v), "energy")
                rec_bal = tot_v - ext_v
                _require_json_field(issues, e_payload, "balance_residual_kNmm", balf, "energy", "energy")
                for k in req_bkeys:
                    _require_json_field(issues, e_payload, "balance_%s_kNmm" % k, float(bal_inputs[k]), "energy", "energy")
                if abs(rec_bal - balf) > 1e-12:
                    _issue(issues, "ENERGY_BALANCE_INCONSISTENT",
                           "claimed balance=%.12g != recomputed (total-external_work)=%.12g" % (balf, rec_bal), "energy")
                balf = rec_bal
            if abs(balf) > ENERGY_BALANCE_TOLERANCE:
                _issue(issues, "ENERGY_GATE_FAILURE",
                       "energy balance residual %.3e > %.3e" % (balf, ENERGY_BALANCE_TOLERANCE), "energy")
            checks["energy_balance"] = {"balance_residual_kNmm": balf, "tolerance": ENERGY_BALANCE_TOLERANCE}

    # ---- Section 6 R05..R12 criteria --------------------------------------
    _evaluate_section6_extensions(record, ident, issues, checks, required=require_section6)
    return _result(issues, checks)


def _evaluate_section6_extensions(record, ident, issues, checks, required):
    ht = record.get("history_transfer")
    if ht is not None or required:
        if not isinstance(ht, dict):
            _issue(issues, "MISSING_EVIDENCE", "history_transfer missing/invalid", "history_transfer")
        else:
            ht_payload = _load_required_json_artifact(
                issues, ht.get("evidence_sha256"), ht.get("evidence_artifact_path"),
                "history_transfer", "history_transfer.evidence"
            )
            _check_payload_provenance(issues, ht_payload, ident, "history_transfer", "history_transfer")
            cov = ht.get("gp_coverage_fraction")
            hmin = ht.get("h_min")
            mdh = ht.get("min_delta_h")
            if not (_is_finite_number(cov) and float(cov) == 1.0
                    and _is_finite_number(hmin) and float(hmin) >= 0.0
                    and _is_finite_number(mdh) and float(mdh) >= HISTORY_DELTA_TOL
                    and ht.get("conservative_lb_pass") is True):
                _issue(issues, "HISTORY_TRANSFER_FAIL",
                       "R05 history transfer check failed: %r" % (ht,), "history_transfer")
            else:
                _require_json_field(issues, ht_payload, "h_min", float(hmin), "history_transfer", "history_transfer")
                _require_json_field(issues, ht_payload, "min_delta_h", float(mdh), "history_transfer", "history_transfer")
            checks["history_transfer"] = ht

    # CBV2-BLOCK-01: finite NON-NEGATIVE residuals + mandatory MPC for hanging nodes
    eq = record.get("equilibrium")
    if eq is not None or required:
        if not isinstance(eq, dict):
            _issue(issues, "MISSING_EVIDENCE", "equilibrium missing/invalid", "equilibrium")
        else:
            eq_payload = _load_required_json_artifact(
                issues, eq.get("evidence_sha256"), eq.get("evidence_artifact_path"),
                "equilibrium", "equilibrium.evidence"
            )
            _check_payload_provenance(issues, eq_payload, ident, "equilibrium", "equilibrium")
            ok = all([
                _check_nonneg_residual(issues, eq, "phase_stationarity_inf", PHASE_STATIONARITY_MAX),
                _check_nonneg_residual(issues, eq, "mech_free_dof_inf", MECH_RESIDUAL_MAX),
                _check_nonneg_residual(issues, eq, "dirichlet_rf_inf", MECH_RESIDUAL_MAX),
                _check_nonneg_residual(issues, eq, "rp_coupling_inf", MECH_RESIDUAL_MAX),
            ])
            has_hanging = eq.get("has_hanging_nodes", True)
            if not isinstance(has_hanging, bool):
                _issue(issues, "EQUILIBRIUM_GATE_FAIL", "equilibrium.has_hanging_nodes must be bool", "equilibrium")
                ok = False
            elif has_hanging:
                ok = _check_nonneg_residual(issues, eq, "mpc_kinematic_inf", MPC_KINEMATIC_MAX) and ok
                if _is_finite_number(eq.get("mpc_kinematic_inf")):
                    _require_json_field(issues, eq_payload, "mpc_kinematic_inf", float(eq["mpc_kinematic_inf"]), "equilibrium", "equilibrium")
            if ok and _is_finite_number(eq.get("phase_stationarity_inf")):
                _require_json_field(issues, eq_payload, "phase_stationarity_inf", float(eq["phase_stationarity_inf"]), "equilibrium", "equilibrium")
            checks["equilibrium"] = eq

    # CBV2-BLOCK-04: authenticated restart_and_rollback & causal_refinement
    rr = record.get("restart_and_rollback")
    if rr is not None or required:
        if not isinstance(rr, dict):
            _issue(issues, "RESTART_OR_ROLLBACK_FAIL", "restart_and_rollback missing/invalid", "restart_and_rollback")
        else:
            rr_payload = _load_required_json_artifact(
                issues, rr.get("evidence_sha256"), rr.get("evidence_artifact_path"),
                "restart_and_rollback", "restart_and_rollback.evidence"
            )
            _check_payload_provenance(issues, rr_payload, ident, "restart_and_rollback", "restart_and_rollback")
            if not (rr.get("restart_parity_pass") is True
                    and rr.get("rollback_verified") is True
                    and rr.get("trial_contamination_detected") is False):
                _issue(issues, "RESTART_OR_ROLLBACK_FAIL",
                       "R09/R10 restart/rollback verification failed", "restart_and_rollback")
            else:
                _require_json_field(issues, rr_payload, "restart_parity_pass", True, "restart_and_rollback", "restart_and_rollback")
                _require_json_field(issues, rr_payload, "rollback_verified", True, "restart_and_rollback", "restart_and_rollback")
            checks["restart_and_rollback"] = rr

    cr = record.get("causal_refinement")
    if cr is not None or required:
        if not isinstance(cr, dict):
            _issue(issues, "CAUSAL_REFINEMENT_FAIL", "causal_refinement missing/invalid", "causal_refinement")
        else:
            cr_payload = _load_required_json_artifact(
                issues, cr.get("evidence_sha256"), cr.get("evidence_artifact_path"),
                "causal_refinement", "causal_refinement.evidence"
            )
            _check_payload_provenance(issues, cr_payload, ident, "causal_refinement", "causal_refinement")
            if not (cr.get("donor_cutoff_only") is True
                    and cr.get("future_corridor_seeded") is False
                    and cr.get("mesh_changed_physically") is True):
                _issue(issues, "CAUSAL_REFINEMENT_FAIL",
                       "R11 causal refinement verification failed", "causal_refinement")
            else:
                _require_json_field(issues, cr_payload, "donor_cutoff_only", True, "causal_refinement", "causal_refinement")
            checks["causal_refinement"] = cr

    # CBV2-BLOCK-04: authenticated fracture_connectivity separated by operation_scope
    fc = record.get("fracture_connectivity")
    if fc is not None or required:
        if not isinstance(fc, dict) or not fc:
            _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                   "R12 fracture_connectivity missing/empty", "fracture_connectivity")
        else:
            fc_payload = _load_required_json_artifact(
                issues, fc.get("evidence_sha256"), fc.get("evidence_artifact_path"),
                "fracture_connectivity", "fracture_connectivity.evidence"
            )
            _check_payload_provenance(issues, fc_payload, ident, "fracture_connectivity", "fracture_connectivity")
            cm = fc.get("connectivity_method")
            scope = fc.get("operation_scope")
            if cm not in ALLOWED_CONNECTIVITY_METHODS or cm == "global_max_proxy":
                _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                       "R12 invalid connectivity_method=%r" % (cm,), "fracture_connectivity")
            if scope not in ALLOWED_OPERATION_SCOPES:
                _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                       "R12 operation_scope must be INTERMEDIATE_TRANSITION or COMPLETE_FRACTURE, got %r" % (scope,),
                       "fracture_connectivity")
            _require_json_field(issues, fc_payload, "connectivity_method", cm, "fracture_connectivity", "fracture_connectivity")
            _require_json_field(issues, fc_payload, "operation_scope", scope, "fracture_connectivity", "fracture_connectivity")

            cid_upper = str((ident or {}).get("case_id", "")).upper()
            if cid_upper.startswith("CASE_4") or cid_upper.startswith("CASE4"):
                ligs = fc.get("ligaments")
                req_ligs = ("h1-h2", "h2-h3", "h3-h4", "h4-h5")
                if not isinstance(ligs, dict) or not all(
                    isinstance(ligs.get(k), str) and ligs.get(k) in ALLOWED_LIGAMENT_STATES for k in req_ligs
                ):
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "Case 4 requires all 4 ligaments (h1-h2..h4-h5) with valid state in %r" % (ALLOWED_LIGAMENT_STATES,),
                           "fracture_connectivity")
                elif scope == "COMPLETE_FRACTURE" and not all(ligs[k] == "SEVERED" for k in req_ligs):
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "Case 4 COMPLETE_FRACTURE requires all 4 ligaments SEVERED: %r" % (ligs,),
                           "fracture_connectivity")
            elif scope == "COMPLETE_FRACTURE":
                if fc.get("reaches_right_boundary") is not True:
                    _issue(issues, "FRACTURE_CONNECTIVITY_FAIL",
                           "COMPLETE_FRACTURE requires reaches_right_boundary=True", "fracture_connectivity")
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
        "evidence_authentication": "disk rehash + typed JSON schema + identity binding + CBV2-BLOCK-01..05",
    }
