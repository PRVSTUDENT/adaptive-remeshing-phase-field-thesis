"""Regression fixtures for the isolated shared Method C acceptance gate V2."""
from __future__ import division, print_function

import copy
import hashlib


def h(tag):
    return hashlib.sha256(("GATEV2-%s" % tag).encode("ascii")).hexdigest().upper()


def baseline_record():
    return {
        "schema": "METHOD_C_ACCEPTANCE_EVIDENCE_V2",
        "case_id": "CASE_1_TEST_FIXTURE",
        "cycle_id": 1,
        "damage_field": {
            "field_sha256": h("damage-field"),
            "method": "parent_extrema_gp_audit",
            "bounds": {"d_min": 0.0, "d_max": 1.0},
            "pointwise": {
                "n_pairs": 1200,
                "coverage_fraction": 1.0,
                "min_delta_d": 0.0,
                "comparison": "receiver_minus_donor_all_parent_gps",
            },
            # global max is diagnostic only and must never rescue a failure
            "global_max": {"donor": 0.99, "terminal": 1.0},
        },
        "continuum_certification": {
            "status": "CERTIFIED",
            "certified_area_fraction": 1.0,
            "unresolved_area_mm2": 0.0,
            "failed_area_mm2": 0.0,
            "unresolved_pair_count": 0,
            "certifier_sha256": h("certifier"),
        },
        "history_provenance": {
            "classification": "AUTHENTIC_COMMITTED",
            "trial_proxy": False,
            "native_restart_verified": True,
            "committed_checkpoint_sha256": h("checkpoint"),
            "provenance_evidence_sha256": h("provenance-evidence"),
        },
        "force": {
            "donor_rf2_kN": 3.036792,
            "receiver_step1_rf2_kN": 3.0187,
            "delta_pct": -0.5941,
        },
        "energy": {
            "definition": "REGISTERED_METHOD_C_ENERGY_CONTINUITY_V1",
            "evidence_sha256": h("energy-evidence"),
            "components": {
                "elastic_delta_pct": -2.18,
                "fracture_delta_pct": 1.05,
                "total_delta_pct": -0.45,
            },
            "balance_residual_kNmm": 0.0,
        },
    }


def build_fixtures():
    fx = {}
    fx["valid_control"] = baseline_record()

    r = baseline_record()
    # global maximum INCREASES (0.99 -> 1.00) while local wake heals by 2e-7
    r["damage_field"]["global_max"] = {"donor": 0.99, "terminal": 1.0}
    r["damage_field"]["pointwise"]["min_delta_d"] = -2.0e-7
    fx["local_healing_hidden_by_global_max"] = r

    r = baseline_record()
    r["damage_field"]["bounds"]["d_min"] = -1.1e-7
    fx["damage_lower_bound_violation"] = r

    r = baseline_record()
    r["damage_field"]["bounds"]["d_max"] = 1.0 + 2.0e-7
    fx["damage_upper_bound_violation"] = r

    r = baseline_record()
    r["damage_field"]["bounds"] = {"d_min": -5.0e-8,
                                   "d_max": 1.0 + 5.0e-8}
    r["damage_field"]["pointwise"]["min_delta_d"] = -1.0e-7
    fx["within_tolerance_control"] = r

    r = baseline_record()
    r["continuum_certification"]["status"] = "UNRESOLVED"
    r["continuum_certification"]["certified_area_fraction"] = 0.90
    r["continuum_certification"]["unresolved_area_mm2"] = 12.5
    fx["unresolved_continuum"] = r

    r = baseline_record()
    r["continuum_certification"]["unresolved_pair_count"] = 3
    fx["unresolved_pairs_only"] = r

    r = baseline_record()
    r["history_provenance"]["classification"] = "TRIAL_PROXY"
    r["history_provenance"]["trial_proxy"] = True
    fx["history_trial_proxy"] = r

    r = baseline_record()
    r["history_provenance"]["native_restart_verified"] = False
    fx["history_native_restart_unverified"] = r

    r = baseline_record()
    del r["history_provenance"]["committed_checkpoint_sha256"]
    fx["history_missing_hash"] = r

    r = baseline_record()
    r["energy"]["components"]["fracture_delta_pct"] = 5.5
    fx["energy_violation"] = r

    r = baseline_record()
    r["energy"]["balance_residual_kNmm"] = 2.0e-7
    fx["energy_balance_violation"] = r

    r = baseline_record()
    del r["energy"]
    fx["missing_energy_section"] = r

    r = baseline_record()
    del r["damage_field"]["pointwise"]
    fx["missing_pointwise_global_max_only"] = r

    r = baseline_record()
    r["force"]["delta_pct"] = float("nan")
    fx["nonfinite_force"] = r

    r = baseline_record()
    r["force"]["delta_pct"] = 5.1
    fx["force_violation"] = r

    r = baseline_record()
    r["damage_field"]["field_sha256"] = "0" * 64
    fx["placeholder_hash"] = r

    fx["empty_record"] = {}
    return fx


FIXTURE_EXPECTATIONS = {
    "valid_control": ("PASS", []),
    "local_healing_hidden_by_global_max": (
        "REJECT", ["LOCAL_HEALING_DETECTED"]),
    "damage_lower_bound_violation": (
        "REJECT", ["DAMAGE_BOUND_VIOLATION"]),
    "damage_upper_bound_violation": (
        "REJECT", ["DAMAGE_BOUND_VIOLATION"]),
    "within_tolerance_control": ("PASS", []),
    "unresolved_continuum": (
        "REJECT", ["UNRESOLVED_CONTINUUM_CERTIFICATION"]),
    "unresolved_pairs_only": (
        "REJECT", ["UNRESOLVED_CONTINUUM_CERTIFICATION"]),
    "history_trial_proxy": (
        "REJECT", ["UNAUTHENTICATED_COMMITTED_HISTORY"]),
    "history_native_restart_unverified": (
        "REJECT", ["UNAUTHENTICATED_COMMITTED_HISTORY"]),
    "history_missing_hash": (
        "REJECT", ["UNAUTHENTICATED_COMMITTED_HISTORY"]),
    "energy_violation": ("REJECT", ["ENERGY_GATE_FAILURE"]),
    "energy_balance_violation": ("REJECT", ["ENERGY_GATE_FAILURE"]),
    "missing_energy_section": ("REJECT", ["MISSING_EVIDENCE"]),
    "missing_pointwise_global_max_only": ("REJECT", ["MISSING_EVIDENCE"]),
    "nonfinite_force": ("REJECT", ["MISSING_EVIDENCE"]),
    "force_violation": ("REJECT", ["FORCE_CONTINUITY_FAIL"]),
    "placeholder_hash": ("REJECT", ["MISSING_EVIDENCE"]),
    "empty_record": ("REJECT", ["MISSING_EVIDENCE"]),
}
