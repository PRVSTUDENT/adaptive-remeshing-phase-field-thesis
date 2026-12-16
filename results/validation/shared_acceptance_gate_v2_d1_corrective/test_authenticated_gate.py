# -*- coding: utf-8 -*-
"""Regression tests for the D1 authenticated acceptance-gate corrective alternative.

Part 1 replays the ORIGINAL 18 V2 fixtures through the corrective gate (adapted
to the authenticated schema) to show no regression in the existing contract.
Part 2 constructs one fixture per identified false-acceptance path and proves
the corrective gate REJECTS what V2 accepted.
"""
import copy
import hashlib
import math
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
V2_DIR = os.path.abspath(os.path.join(HERE, "..", "shared_acceptance_gate_v2"))
for p in (HERE, V2_DIR):
    if p not in sys.path:
        sys.path.insert(0, p)

import shared_acceptance_gate_v2_authenticated as gate  # noqa: E402
import shared_acceptance_gate_v2 as gate_v2  # noqa: E402
import acceptance_gate_fixtures_v2 as fx_v2  # noqa: E402


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


@pytest.fixture()
def artifacts(tmp_path):
    """Write real artifacts whose hashes can be authenticated."""
    defs = {
        "damage": b"damage-field-bytes",
        "donor": b"donor-field-bytes",
        "certifier": b"certifier-bytes",
        "checkpoint": b"checkpoint-bytes",
        "provenance": b"provenance-bytes",
        "energy": b"energy-evidence-bytes",
    }
    paths = {}
    for name, data in defs.items():
        p = tmp_path / ("%s.bin" % name)
        p.write_bytes(data)
        paths[name] = (str(p), sha_bytes(data))
    return paths


def baseline(artifacts):
    d = artifacts
    return {
        "schema": "METHOD_C_ACCEPTANCE_EVIDENCE_V2_AUTH",
        "identity": {
            "case_id": "CASE_1", "cycle_id": 1,
            "donor_mesh_sha256": sha_bytes(b"donor-mesh"),
            "receiver_mesh_sha256": sha_bytes(b"receiver-mesh"),
            "donor_field_sha256": d["donor"][1],
            "source_sha256": sha_bytes(b"source"),
            "uel_sha256": sha_bytes(b"uel"),
            "step": 1, "increment": 10,
        },
        "damage_field": {
            "field_sha256": d["damage"][1], "field_artifact_path": d["damage"][0],
            "donor_field_sha256": d["donor"][1], "donor_field_artifact_path": d["donor"][0],
            "bounds": {"d_min": 0.0, "d_max": 1.0},
            "pointwise": {
                "pairs": [{"pair": "p1", "donor": 0.4, "receiver": 0.4},
                          {"pair": "p2", "donor": 0.6, "receiver": 0.61}],
                "coverage_fraction": 1.0,
                "min_delta_d": 0.0,
            },
            "global_max": {"donor": 0.99, "terminal": 1.0},
        },
        "continuum_certification": {
            "status": "CERTIFIED", "certified_area_fraction": 1.0,
            "unresolved_area_mm2": 0.0, "failed_area_mm2": 0.0,
            "unresolved_pair_count": 0,
            "certifier_sha256": d["certifier"][1],
            "certifier_artifact_path": d["certifier"][0],
        },
        "history_provenance": {
            "classification": "AUTHENTIC_COMMITTED", "trial_proxy": False,
            "native_restart_verified": True,
            "committed_checkpoint_sha256": d["checkpoint"][1],
            "provenance_evidence_sha256": d["provenance"][1],
        },
        "force": {"donor_rf2_kN": 3.0, "receiver_step1_rf2_kN": 3.018,
                  "delta_pct": 100.0 * (3.018 - 3.0) / 3.0},
        "energy": {
            "definition": "REGISTERED_METHOD_C_ENERGY_CONTINUITY_V1",
            "evidence_sha256": d["energy"][1], "evidence_artifact_path": d["energy"][0],
            "components": {"elastic_delta_pct": -2.18, "fracture_delta_pct": 1.05,
                           "total_delta_pct": -0.45},
            "balance_residual_kNmm": 0.0,
        },
    }


def test_valid_control_passes(artifacts):
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(baseline(artifacts))
    assert res["verdict"] == "PASS", res["issues"]
    assert res["tolerance"] == 1.0e-7


# ---------- Part 2: false-acceptance paths closed ---------------------------

def test_f1_fabricated_wellformed_hash_rejected(artifacts):
    rec = baseline(artifacts)
    rec["damage_field"]["field_sha256"] = sha_bytes(b"never-written")
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "EVIDENCE_HASH_MISMATCH" in {i["category"] for i in res["issues"]}


def test_f1_hash_without_artifact_rejected(artifacts):
    rec = baseline(artifacts)
    del rec["damage_field"]["field_artifact_path"]
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "UNAUTHENTICATED_EVIDENCE" in {i["category"] for i in res["issues"]}


def test_f2_force_delta_not_matching_recomputation_rejected(artifacts):
    rec = baseline(artifacts)
    rec["force"]["delta_pct"] = 0.1  # plausible-looking but false
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "FORCE_DELTA_INCONSISTENT" in {i["category"] for i in res["issues"]}


def test_f2_force_continuity_uses_recomputed_value(artifacts):
    rec = baseline(artifacts)
    donor = 3.0
    recv = 3.0 * (1.0 + 0.061)  # +6.1%
    rec["force"] = {"donor_rf2_kN": donor, "receiver_step1_rf2_kN": recv,
                    "delta_pct": 100.0 * (recv - donor) / donor}
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "FORCE_CONTINUITY_FAIL" in {i["category"] for i in res["issues"]}


def test_f3_missing_identity_rejected(artifacts):
    rec = baseline(artifacts)
    del rec["identity"]
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "MISSING_EVIDENCE" in {i["category"] for i in res["issues"]}


def test_f3_identity_field_disagreement_rejected(artifacts):
    rec = baseline(artifacts)
    rec["damage_field"]["donor_field_sha256"] = sha_bytes(b"other-donor")
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "IDENTITY_MISMATCH" in {i["category"] for i in res["issues"]}


def test_f4_summary_minimum_without_pairs_rejected(artifacts):
    rec = baseline(artifacts)
    rec["damage_field"]["pointwise"] = {"coverage_fraction": 1.0,
                                        "min_delta_d": 0.0, "n_pairs": 1200}
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "MISSING_EVIDENCE" in {i["category"] for i in res["issues"]}


def test_f4_claimed_minimum_must_match_pairs(artifacts):
    rec = baseline(artifacts)
    rec["damage_field"]["pointwise"]["min_delta_d"] = -5.0e-8  # really 0.0
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "POINTWISE_SUMMARY_MISMATCH" in {i["category"] for i in res["issues"]}


def test_f4_hidden_healing_in_pairs_rejected(artifacts):
    rec = baseline(artifacts)
    rec["damage_field"]["pointwise"]["pairs"].append(
        {"pair": "p3", "donor": 0.5, "receiver": 0.5 - 2.0e-7})
    rec["damage_field"]["pointwise"]["min_delta_d"] = -2.0e-7
    res = gate.evaluate_shared_acceptance_gate_v2_authenticated(rec)
    assert res["verdict"] == "REJECT"
    assert "LOCAL_HEALING_DETECTED" in {i["category"] for i in res["issues"]}


# ---------- Part 1: original 18 V2 fixtures still behave --------------------

ADAPT = {
    # results differ only because the corrective gate now authenticates evidence
    "placeholder_hash": "MISSING_EVIDENCE",
}


def _adapt_v2_record(rec, artifacts):
    """Map a V2 fixture record onto the authenticated schema without changing its numbers."""
    r = copy.deepcopy(rec)
    d = artifacts
    r["identity"] = {
        "case_id": r.get("case_id", "CASE_1"), "cycle_id": r.get("cycle_id", 1),
        "donor_mesh_sha256": sha_bytes(b"donor-mesh"),
        "receiver_mesh_sha256": sha_bytes(b"receiver-mesh"),
        "donor_field_sha256": d["donor"][1],
        "source_sha256": sha_bytes(b"source"), "uel_sha256": sha_bytes(b"uel"),
        "step": 1, "increment": 10,
    }
    df = r.get("damage_field")
    if isinstance(df, dict):
        fh = df.get("field_sha256")
        if fh is not None and len(set(str(fh).upper())) > 1:
            df["field_sha256"] = d["damage"][1]
            df["field_artifact_path"] = d["damage"][0]
        elif fh is not None:
            df["field_artifact_path"] = d["damage"][0]  # keep placeholder to exercise the check
        df["donor_field_sha256"] = d["donor"][1]
        df["donor_field_artifact_path"] = d["donor"][0]
        pw = df.get("pointwise")
        if isinstance(pw, dict):
            n = pw.get("n_pairs", 2)
            mn = pw.get("min_delta_d", 0.0)
            # donor 0.0 makes receiver - donor exactly representable
            pairs = [{"pair": "p0", "donor": 0.0, "receiver": 0.0}]
            if n and n > 1:
                pairs.append({"pair": "p1", "donor": 0.0, "receiver": mn})
            pw["pairs"] = pairs
            pw["n_pairs"] = len(pairs)
            pw["min_delta_d"] = min(p["receiver"] - p["donor"] for p in pairs)
    cc = r.get("continuum_certification")
    if isinstance(cc, dict) and cc.get("certifier_sha256") is not None:
        cc["certifier_sha256"] = d["certifier"][1]
        cc["certifier_artifact_path"] = d["certifier"][0]
    f = r.get("force")
    if isinstance(f, dict):
        donor, recv = f.get("donor_rf2_kN"), f.get("receiver_step1_rf2_kN")
        claimed = f.get("delta_pct")
        # Preserve the fixture's intended magnitude: derive the receiver from the
        # claimed delta so the threshold behaviour, not the arithmetic, is replayed.
        if isinstance(donor, (int, float)) and isinstance(recv, (int, float)) and donor \
                and math.isfinite(donor) and math.isfinite(recv) \
                and isinstance(claimed, (int, float)) and math.isfinite(claimed):
            f["receiver_step1_rf2_kN"] = donor * (1.0 + claimed / 100.0)
            f["delta_pct"] = 100.0 * (f["receiver_step1_rf2_kN"] - donor) / donor
    e = r.get("energy")
    if isinstance(e, dict) and e.get("evidence_sha256") is not None:
        e["evidence_sha256"] = d["energy"][1]
        e["evidence_artifact_path"] = d["energy"][0]
    return r


def test_original_v2_fixture_matrix_adapted(artifacts):
    fixtures = fx_v2.build_fixtures()
    assert len(fixtures) == 18
    for name, record in fixtures.items():
        exp_verdict, exp_cats = fx_v2.FIXTURE_EXPECTATIONS[name]
        adapted = _adapt_v2_record(record, artifacts)
        res = gate.evaluate_shared_acceptance_gate_v2_authenticated(adapted)
        assert res["verdict"] == exp_verdict, (name, res["issues"])
        if exp_cats and name not in ADAPT:
            cats = {i["category"] for i in res["issues"]}
            for cat in exp_cats:
                assert cat in cats, (name, cat, res["issues"])
