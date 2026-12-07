#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offline dry-run validation suite for GAP-F1640-10 Option R1 implementation
(HND-METHODC-GAP10-R1-20261207-001, proposal §4).

100% OFFLINE — ZERO Abaqus solves, ZERO datachecks, ZERO PBS submissions,
ZERO mutations of real packages 294/295, frozen UEL, or live bridge state.

Validates:
1. Compact HASH_MANIFEST_POINTER_V2 packet size (<65,536 B) and local SHA-256
   verification for both F1640 (27 sources, 21,560 B) and F1642 (24 sources,
   20,817 B, pinned_commit_sha populated), plus 1-byte mutation -> STALE_EVIDENCE.
2. Isolated tmp_path end-to-end attest_review.py + review_dispatcher.py --check-review
   for BOTH F1640 and F1642 using committed manifests and committed validated Muse
   reviews (979BD99D... and 472DB9B6...) wrapped in synthetic Tampermonkey v1.6.0
   outer envelopes with an ephemeral Ed25519 test keypair -> ATTESTED_RECEIPT_PRODUCED,
   signing_key_id verified, and AUTHENTICATED_INDEPENDENT_REVIEW (Exit 0) for BOTH.
3. All negative fail-closed cases:
   - v1.5.0 archive missing conversation_url / assistant_message_id -> MISSING_BRIDGE_DOM_PROVENANCE
   - malformed conversation_url -> MISSING_BRIDGE_DOM_PROVENANCE
   - inner model JSON disagreeing with DOM provenance -> MODEL_PROVENANCE_CONFLICT
   - altered reviewed_hashes -> INVALID_INDEPENDENT_REVIEW
   - altered Ed25519 signature -> rejected
   - unsigned legacy response -> rejected
   - out-of-range PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES -> INVALID_BRIDGE_TIMEOUT_MINUTES
4. Tampermonkey v1.6.0 userscript static verification (schema 1.6.0, standalone
   HND trigger regex, DOM conversation_url + data-message-id capture, fail-closed
   PROVENANCE_UNAVAILABLE).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.controller.attest_review import attest
from scripts.controller.review_dispatcher import (
    DEFAULT_BRIDGE_TIMEOUT_MINUTES,
    INLINE_EVIDENCE_MAX_TOTAL_BYTES,
    LiveHooks,
    REVIEWER,
    canonical,
    packet,
    verify_receipt,
)

OP_F1640 = "method_c_c5_c6_f1640_hpc_datacheck_and_single_job"
OP_F1642 = "method_c_c5_c6_f1642_hpc_datacheck_and_single_job"
REV_F1640_PATH = REPO_ROOT / "project_coordination/bridge_thesis_review/HND-METHODC-F1640-GAPS-20261207-001.validated-response.json"
REV_F1642_PATH = REPO_ROOT / "project_coordination/bridge_thesis_review/HND-METHODC-F1642-PKG-20261207-001.validated-response.json"
USERSCRIPT_V160 = REPO_ROOT / "scripts/controller/tampermonkey_chatgpt_bridge_v1.6.0.user.js"


def _make_ephemeral_ed25519(tmp_path: Path):
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    pub_pem = priv.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    priv_path = tmp_path / "ephemeral_ed25519.key"
    pub_path = tmp_path / "ephemeral_ed25519_pub.pem"
    priv_path.write_bytes(priv_pem)
    pub_path.write_bytes(pub_pem)
    expected_kid = hashlib.sha256(pub_pem).hexdigest().upper()[:16]
    return priv_path, pub_path, expected_kid


def _stage_isolated_workspace(tmp_path: Path, op_id: str) -> Path:
    """Copy ONLY the files referenced by op_id into an isolated tmp_path workspace."""
    ws = tmp_path / f"ws_{op_id}"
    ws.mkdir(parents=True, exist_ok=True)
    pkt = packet(REPO_ROOT, op_id)
    for rel in pkt["hashes"]:
        src = REPO_ROOT / rel
        dst = ws / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    return ws


def test_01_compact_packet_sizes_and_1byte_stale_evidence_f1640_and_f1642(tmp_path: Path):
    assert INLINE_EVIDENCE_MAX_TOTAL_BYTES == 65_536
    assert DEFAULT_BRIDGE_TIMEOUT_MINUTES == 25

    for op_id, expected_count, expected_bytes, expected_commit in (
        (OP_F1640, 27, 21560, None),
        (OP_F1642, 24, 20817, "305428180b222903c517edd15fb80d228c9360a3"),
    ):
        pkt = packet(REPO_ROOT, op_id)
        assert pkt["evidence_mode"] == "HASH_MANIFEST_POINTER_V2"
        assert pkt["evidence"] == {}
        assert len(pkt["hashes"]) == expected_count
        assert len(pkt["evidence_references"]) == expected_count
        assert len(canonical(pkt)) == expected_bytes
        assert len(canonical(pkt)) < INLINE_EVIDENCE_MAX_TOTAL_BYTES
        assert pkt.get("pinned_commit_sha") == expected_commit

        # Copy to isolated workspace and flip 1 byte in one source -> MUST fail closed STALE_EVIDENCE
        ws = _stage_isolated_workspace(tmp_path, op_id)
        assert packet(ws, op_id)["fingerprint"] == pkt["fingerprint"]
        target_rel = next(p for p in sorted(pkt["hashes"]) if p.endswith("smoke_import.py"))
        target_file = ws / target_rel
        raw = bytearray(target_file.read_bytes())
        raw[-1] ^= 0x01
        target_file.write_bytes(bytes(raw))
        with pytest.raises(ValueError, match="STALE_EVIDENCE"):
            packet(ws, op_id)


@pytest.mark.parametrize(
    "op_id,review_path,handoff_id,dom_url,dom_msg_id",
    [
        (
            OP_F1640,
            REV_F1640_PATH,
            "HND-DRYRUN-F1640-V160-001",
            "https://chatgpt.com/c/6935f1640-dryrun-f1640",
            "msg-dryrun-f1640-0001",
        ),
        (
            OP_F1642,
            REV_F1642_PATH,
            "HND-DRYRUN-F1642-V160-001",
            "https://chatgpt.com/c/6935f1642-dryrun-f1642",
            "msg-dryrun-f1642-0001",
        ),
    ],
)
def test_02_isolated_check_review_e2e_f1640_and_f1642(
    tmp_path: Path,
    op_id: str,
    review_path: Path,
    handoff_id: str,
    dom_url: str,
    dom_msg_id: str,
):
    ws = _stage_isolated_workspace(tmp_path, op_id)
    priv_path, pub_path, expected_kid = _make_ephemeral_ed25519(tmp_path)

    pkt = packet(ws, op_id)
    pkt["correlation_id"] = handoff_id
    dispatch_dir = ws / "project_coordination/review_dispatch"
    dispatch_dir.mkdir(parents=True, exist_ok=True)
    req_path = dispatch_dir / f"{op_id}-{pkt['fingerprint']}.request.json"
    resp_path = dispatch_dir / f"{op_id}-{pkt['fingerprint']}.response.json"
    req_path.write_text(json.dumps(pkt, indent=2), encoding="utf-8")

    # Wrap the committed validated Muse review body (carrying authentic review_summary & APPROVE)
    # inside the unified decision schema without inventing DOM provenance in the model text.
    committed_review = json.loads(review_path.read_text(encoding="utf-8"))
    assert committed_review["decision"] == "APPROVE"
    model_reply_obj = {
        "reviewer": REVIEWER,
        "author": "gemini-antigravity",
        "operation_id": op_id,
        "correlation_id": handoff_id,
        "fingerprint": pkt["fingerprint"],
        "reviewed_hashes": pkt["hashes"],
        "decision": committed_review["decision"],
        "review_summary": committed_review["review_summary"],
    }
    model_reply_text = "```json\n" + json.dumps(model_reply_obj, indent=2) + "\n```"

    # Synthetic Tampermonkey v1.6.0 outer envelope supplying authentic DOM provenance
    v160_archive = tmp_path / f"response_{handoff_id}.json"
    v160_archive.write_text(
        json.dumps(
            {
                "capture_schema_version": "1.6.0",
                "bridge_handoff_id": handoff_id,
                "status": "OK",
                "copied_at": "2026-12-07T14:30:00.000Z",
                "conversation_url": dom_url,
                "assistant_message_id": dom_msg_id,
                "response_chars": len(model_reply_text),
                "response": model_reply_text,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 1. Run attest_review.py CLI -> expect ATTESTED_RECEIPT_PRODUCED (Exit 0)
    att_proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(REPO_ROOT / "scripts/controller/attest_review.py"),
            "--request-path",
            str(req_path),
            "--response-path",
            str(resp_path),
            "--bridge-archive",
            str(v160_archive),
            "--key-path",
            str(priv_path),
        ],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert att_proc.returncode == 0, att_proc.stderr
    assert "ATTESTED_RECEIPT_PRODUCED" in att_proc.stdout
    assert resp_path.is_file()

    receipt = json.loads(resp_path.read_text(encoding="utf-8"))
    assert receipt["signing_key_id"] == expected_kid
    assert receipt["decision"]["conversation_url"] == dom_url
    assert receipt["decision"]["assistant_message_id"] == dom_msg_id
    assert receipt["decision"]["provenance_source"] == "tampermonkey_v1.6.0_dom_capture"
    assert receipt["decision"]["rationale"] == committed_review["review_summary"]

    # 2. Run review_dispatcher.py --check-review CLI -> expect AUTHENTICATED_INDEPENDENT_REVIEW (Exit 0)
    chk_proc = subprocess.run(
        [
            sys.executable,
            "-B",
            str(REPO_ROOT / "scripts/controller/review_dispatcher.py"),
            "--workspace",
            str(ws),
            "--operation-id",
            op_id,
            "--bridge-public-key",
            str(pub_path),
            "--check-review",
        ],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert chk_proc.returncode == 0, chk_proc.stderr
    assert "AUTHENTICATED_INDEPENDENT_REVIEW" in chk_proc.stdout


def test_03_negative_fail_closed_provenance_crypto_and_timeout_guards(tmp_path: Path, monkeypatch):
    ws = _stage_isolated_workspace(tmp_path, OP_F1642)
    priv_path, pub_path, _ = _make_ephemeral_ed25519(tmp_path)
    pkt = packet(ws, OP_F1642)
    handoff_id = "HND-NEG-TEST-001"
    pkt["correlation_id"] = handoff_id

    req_path = tmp_path / "req.json"
    req_path.write_text(json.dumps(pkt), encoding="utf-8")

    base_model = {
        "reviewer": REVIEWER,
        "author": "gemini-antigravity",
        "operation_id": OP_F1642,
        "correlation_id": handoff_id,
        "fingerprint": pkt["fingerprint"],
        "reviewed_hashes": pkt["hashes"],
        "decision": "APPROVE",
        "rationale": "Negative test rationale",
    }

    # (a) v1.5.0 archive missing conversation_url and assistant_message_id -> REJECT
    v150_arch = tmp_path / "arch_v150.json"
    v150_arch.write_text(
        json.dumps(
            {
                "bridge_handoff_id": handoff_id,
                "status": "OK",
                "copied_at": "2026-12-07T14:30:00.000Z",
                "response_chars": 100,
                "response": json.dumps(base_model),
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="MISSING_BRIDGE_DOM_PROVENANCE"):
        attest(req_path, tmp_path / "out_a.json", "", key_path=priv_path, bridge_archive=v150_arch)

    # (b) Malformed conversation_url -> REJECT
    bad_url_arch = tmp_path / "arch_bad_url.json"
    bad_url_arch.write_text(
        json.dumps(
            {
                "capture_schema_version": "1.6.0",
                "bridge_handoff_id": handoff_id,
                "status": "OK",
                "copied_at": "2026-12-07T14:30:00.000Z",
                "conversation_url": "https://chatgpt.com/placeholder/not-a-c-url",
                "assistant_message_id": "msg-123",
                "response_chars": 100,
                "response": json.dumps(base_model),
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="MISSING_BRIDGE_DOM_PROVENANCE"):
        attest(req_path, tmp_path / "out_b.json", "", key_path=priv_path, bridge_archive=bad_url_arch)

    # (c) Inner model JSON disagrees with DOM provenance -> MODEL_PROVENANCE_CONFLICT
    conflict_model = dict(base_model, conversation_url="https://chatgpt.com/c/spoofed-url")
    conflict_arch = tmp_path / "arch_conflict.json"
    conflict_arch.write_text(
        json.dumps(
            {
                "capture_schema_version": "1.6.0",
                "bridge_handoff_id": handoff_id,
                "status": "OK",
                "copied_at": "2026-12-07T14:30:00.000Z",
                "conversation_url": "https://chatgpt.com/c/real-dom-url",
                "assistant_message_id": "msg-real-dom",
                "response_chars": 100,
                "response": json.dumps(conflict_model),
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="MODEL_PROVENANCE_CONFLICT"):
        attest(req_path, tmp_path / "out_c.json", "", key_path=priv_path, bridge_archive=conflict_arch)

    # (d) Valid signed receipt -> mutate reviewed_hashes and signature -> REJECT both
    good_arch = tmp_path / "arch_good.json"
    good_arch.write_text(
        json.dumps(
            {
                "capture_schema_version": "1.6.0",
                "bridge_handoff_id": handoff_id,
                "status": "OK",
                "copied_at": "2026-12-07T14:30:00.000Z",
                "conversation_url": "https://chatgpt.com/c/real-dom-url",
                "assistant_message_id": "msg-real-dom",
                "response_chars": 100,
                "response": json.dumps(base_model),
            }
        ),
        encoding="utf-8",
    )
    receipt = attest(req_path, tmp_path / "out_good.json", "", key_path=priv_path, bridge_archive=good_arch)
    verify_receipt(receipt, pkt, pub_path)  # sanity pass

    bad_hash_receipt = json.loads(json.dumps(receipt))
    first_key = next(iter(bad_hash_receipt["decision"]["reviewed_hashes"]))
    bad_hash_receipt["decision"]["reviewed_hashes"][first_key] = "0" * 64
    with pytest.raises(ValueError, match="INVALID_INDEPENDENT_REVIEW"):
        verify_receipt(bad_hash_receipt, pkt, pub_path)

    bad_sig_receipt = json.loads(json.dumps(receipt))
    bad_sig_receipt["signature"] = base64.b64encode(b"0" * 64).decode("ascii")
    with pytest.raises(Exception):
        verify_receipt(bad_sig_receipt, pkt, pub_path)

    # (e) Unsigned legacy response -> REJECT
    with pytest.raises(Exception):
        verify_receipt({"decision": receipt["decision"]}, pkt, pub_path)

    # (f) Out-of-bounds PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES -> INVALID_BRIDGE_TIMEOUT_MINUTES
    monkeypatch.setenv("PRV_REVIEW_BRIDGE_TIMEOUT_MINUTES", "99")
    hooks = LiveHooks(ws, pub_path)
    with pytest.raises(ValueError, match="INVALID_BRIDGE_TIMEOUT_MINUTES"):
        hooks.review(pkt, tmp_path / "nonexistent_req.json", resume=False)


def test_04_tampermonkey_v160_userscript_ready_for_user_install():
    assert USERSCRIPT_V160.is_file()
    txt = USERSCRIPT_V160.read_text(encoding="utf-8")
    for tok in (
        "@version      1.6.0",
        "capture_schema_version: '1.6.0'",
        "captureVerifiedDomProvenance",
        "data-message-id",
        "PROVENANCE_UNAVAILABLE",
        "DOM_PROVENANCE_UNAVAILABLE",
        r"/^\s*\[BRIDGE_HANDOFF_ID=(HND-[A-Za-z0-9_-]+)\]\s*$/m",
        r"/^https:\/\/chatgpt\.com\/c\/[A-Za-z0-9-]+$/",
    ):
        assert tok in txt, f"Missing required v1.6.0 userscript token: {tok}"
