"""Offline qualification for the PAD-native persistent research loop.

Covers: complete-artifact transport extension (positive + negatives),
B7-shaped fixtures, missing DOM/sidecar, and master-loop decision/state
semantics at the Python level. PowerShell state/decision modules are
exercised by test_master_loop_state.ps1. No HPC, no production dispatch:
all attestations use an ephemeral Ed25519 key in a temp dir.
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding, NoEncryption, PrivateFormat, PublicFormat,
)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/controller"))
import attest_review  # noqa: E402
import review_dispatcher as rd  # noqa: E402

DOM_URL = "https://chatgpt.com/c/masterloop-test-1"
MSG_ID = "msg-masterloop-1"


def make_key(tmp_path):
    key = Ed25519PrivateKey.generate()
    priv = key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    pub = key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    (tmp_path / "priv.pem").write_bytes(priv)
    (tmp_path / "pub.pem").write_bytes(pub)
    return tmp_path / "priv.pem", tmp_path / "pub.pem"


def make_request(corr="HND-masterloop-test-001", n_hashes=5):
    hashes = {f"src/file{i}.py": hashlib.sha256(f"payload{i}".encode()).hexdigest().upper()
              for i in range(n_hashes)}
    body = dict(schema=1, operation_id="op053_budget600_semi_stagec",
                definition={"operation_id": "op053_budget600_semi_stagec", "author": "command-code"},
                manifest={}, hashes=hashes, evidence_mode="HASH_MANIFEST_POINTER_V2",
                evidence_references=[], evidence={},
                required_decisions=["APPROVE", "REJECT", "INSUFFICIENT_EVIDENCE"],
                correlation_id=corr)
    body["fingerprint"] = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest().upper()
    return body


def base_decision(request, decision="REJECT"):
    return {
        "reviewer": "ChatGPT-independent-review", "author": "command-code",
        "operation_id": request["operation_id"], "correlation_id": request["correlation_id"],
        "fingerprint": request["fingerprint"], "decision": decision, "action": "WAIT",
        "rationale": "offline fixture rationale (sufficient length)",
        "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
        "task_id": "METHOD_C_CASE3_ACCELERATED_HPC_CAMPAIGN_V1",
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "master_goal_status": "OPEN",
    }


def write_archive(tmp_path, request, inner, with_dom=True, name="response_fixture.json"):
    outer = {"bridge_handoff_id": request["correlation_id"], "status": "OK",
             "copied_at": "2026-12-13T00:00:00Z", "response": json.dumps(inner),
             "response_chars": len(json.dumps(inner))}
    if with_dom:
        outer["conversation_url"] = DOM_URL
        outer["assistant_message_id"] = MSG_ID
    p = tmp_path / name
    p.write_text(json.dumps(outer), encoding="utf-8")
    return p


def write_request(tmp_path, request):
    p = tmp_path / "request.json"
    p.write_text(json.dumps(request), encoding="utf-8")
    return p


def attest(tmp_path, request, inner, *, archive_dom=True, complete=None, sidecar=None):
    priv, pub = make_key(tmp_path)
    req = write_request(tmp_path, request)
    arch = write_archive(tmp_path, request, inner, with_dom=archive_dom)
    resp = tmp_path / "response.json"
    receipt = attest_review.attest(str(req), str(resp), "", key_path=str(priv),
                                   bridge_archive=str(arch),
                                   complete_artifact=str(complete) if complete else None,
                                   dom_provenance=str(sidecar) if sidecar else None)
    return receipt, pub


def pointer_for(artifact_bytes, hashes):
    return {"path": "sandbox:/mnt/data/fixture-review.json",
            "sha256": hashlib.sha256(artifact_bytes).hexdigest().upper(),
            "size_bytes": len(artifact_bytes),
            "reviewed_hashes_count": len(hashes),
            "hash_dictionary_equality": "PROGRAMMATICALLY_VERIFIED"}


def test_pointer_positive_attests_and_verifies(tmp_path):
    request = make_request()
    artifact_decision = base_decision(request)
    artifact_decision["reviewed_hashes"] = request["hashes"]
    raw = json.dumps(artifact_decision).encode()
    inline = base_decision(request)
    inline["complete_review_artifact"] = pointer_for(raw, request["hashes"])
    art = tmp_path / "complete.json"
    art.write_bytes(raw)
    receipt, pub = attest(tmp_path, request, inline, complete=art)
    assert receipt["decision"]["reviewed_hashes"] == request["hashes"]
    assert receipt["decision"]["complete_review_artifact"]["verified_sha256"] == \
        hashlib.sha256(raw).hexdigest().upper()
    # Dispatcher verifies the merged signed decision with zero changes.
    assert rd.verify_receipt(receipt, request, str(pub))["decision"] == "REJECT"


def test_pointer_without_file_fails_closed(tmp_path):
    request = make_request()
    inline = base_decision(request)
    inline["complete_review_artifact"] = {"path": "sandbox:/mnt/data/x.json",
                                           "sha256": "A" * 64, "size_bytes": 10,
                                           "reviewed_hashes_count": 5}
    with pytest.raises(ValueError, match="COMPLETE_REVIEW_ARTIFACT_MISSING"):
        attest(tmp_path, request, inline)


def test_pointer_sha_mismatch_fails(tmp_path):
    request = make_request()
    art_decision = base_decision(request)
    art_decision["reviewed_hashes"] = request["hashes"]
    raw = json.dumps(art_decision).encode()
    inline = base_decision(request)
    ptr = pointer_for(raw, request["hashes"])
    ptr["sha256"] = "0" * 64
    inline["complete_review_artifact"] = ptr
    art = tmp_path / "complete.json"
    art.write_bytes(raw)
    with pytest.raises(ValueError, match="SHA_MISMATCH"):
        attest(tmp_path, request, inline, complete=art)


def test_pointer_flipped_hash_fails(tmp_path):
    request = make_request()
    art_decision = base_decision(request)
    bad = dict(request["hashes"])
    k = next(iter(bad)); bad[k] = "0" * 64
    art_decision["reviewed_hashes"] = bad
    raw = json.dumps(art_decision).encode()
    inline = base_decision(request)
    inline["complete_review_artifact"] = pointer_for(raw, bad)
    art = tmp_path / "complete.json"
    art.write_bytes(raw)
    with pytest.raises(ValueError, match="HASH_MISMATCH"):
        attest(tmp_path, request, inline, complete=art)


def test_pointer_count_mismatch_fails(tmp_path):
    request = make_request()
    art_decision = base_decision(request)
    art_decision["reviewed_hashes"] = request["hashes"]
    raw = json.dumps(art_decision).encode()
    inline = base_decision(request)
    ptr = pointer_for(raw, request["hashes"])
    ptr["reviewed_hashes_count"] = 999
    inline["complete_review_artifact"] = ptr
    art = tmp_path / "complete.json"
    art.write_bytes(raw)
    with pytest.raises(ValueError, match="COUNT_MISMATCH"):
        attest(tmp_path, request, inline, complete=art)


def test_dom_sidecar_recovers_pre_v16_archive(tmp_path):
    request = make_request()
    inline = base_decision(request)
    inline["reviewed_hashes"] = request["hashes"]
    sidecar = tmp_path / "dom.json"
    sidecar.write_text(json.dumps({
        "bridge_handoff_id": request["correlation_id"],
        "conversation_url": DOM_URL, "assistant_message_id": MSG_ID}), encoding="utf-8")
    receipt, pub = attest(tmp_path, request, inline, archive_dom=False, sidecar=sidecar)
    assert receipt["decision"]["conversation_url"] == DOM_URL
    assert rd.verify_receipt(receipt, request, str(pub))["decision"] == "REJECT"


def test_missing_dom_without_sidecar_fails(tmp_path):
    request = make_request()
    inline = base_decision(request)
    inline["reviewed_hashes"] = request["hashes"]
    with pytest.raises(ValueError, match="MISSING_BRIDGE_DOM_PROVENANCE"):
        attest(tmp_path, request, inline, archive_dom=False)


def test_b7_shaped_370hash_pointer_positive(tmp_path):
    request = make_request(corr="HND-b6ab8030c9be4003821f02e278009984", n_hashes=370)
    art_decision = base_decision(request)
    art_decision["reviewed_hashes"] = request["hashes"]
    raw = json.dumps(art_decision).encode()
    inline = base_decision(request)
    inline["complete_review_artifact"] = pointer_for(raw, request["hashes"])
    art = tmp_path / "HND-b6ab8030_complete.json"
    art.write_bytes(raw)
    receipt, pub = attest(tmp_path, request, inline, complete=art)
    assert len(receipt["decision"]["reviewed_hashes"]) == 370
    assert rd.verify_receipt(receipt, request, str(pub))["decision"] == "REJECT"


def test_inline_hashes_still_work_without_pointer(tmp_path):
    request = make_request()
    inline = base_decision(request, decision="APPROVE")
    inline["action"] = "CONTINUE"
    inline["reviewed_hashes"] = request["hashes"]
    receipt, pub = attest(tmp_path, request, inline)
    assert rd.verify_receipt(receipt, request, str(pub))["decision"] == "APPROVE"


def test_missing_key_writes_unauthenticated_and_fails(tmp_path):
    request = make_request()
    inline = base_decision(request)
    inline["reviewed_hashes"] = request["hashes"]
    req = write_request(tmp_path, request)
    arch = write_archive(tmp_path, request, inline)
    resp = tmp_path / "response.json"
    with pytest.raises(ValueError, match="KEY_NOT_CONFIGURED"):
        attest_review.attest(str(req), str(resp), "", key_path=str(tmp_path / "nope.pem"),
                             bridge_archive=str(arch))
    assert (tmp_path / "response.unauthenticated.json").is_file()
    assert not resp.is_file()
