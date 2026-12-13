"""Trusted ChatGPT Review Attestation Worker.

Extracts independent review decisions, verifies binding to the immutable request packet,
and generates cryptographic Ed25519 receipts when the external bridge signing key is configured.
The signing private key must reside outside the repository in the user's protected profile.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

REVIEWER = 'ChatGPT-independent-review'
DEFAULT_KEY_PATH = Path.home() / '.config' / 'adaptive-remeshing' / 'review_bridge_ed25519.key'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def atomic_write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    with tmp.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def extract_decision(raw_text):
    """Extract JSON decision from raw markdown, code block, or json text."""
    if not raw_text or not raw_text.strip():
        raise ValueError('EMPTY_REVIEW_REPLY')
    text = raw_text.strip()

    # If wrapped in code block
    match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
    candidate_texts = [match.group(1).strip()] if match else []
    candidate_texts.append(text)

    # Search for { ... } object
    for candidate in candidate_texts:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                # If wrapped in { "decision": ..., "signature": ... }
                if 'decision' in parsed and isinstance(parsed['decision'], dict):
                    return parsed['decision'], parsed.get('signature')
                return parsed, None
        except json.JSONDecodeError:
            pass

    # Fallback regex search for JSON object with reviewer field
    json_match = re.search(r'(\{[\s\S]*"reviewer"[\s\S]*\})', text)
    if json_match:
        try:
            parsed = json.loads(json_match.group(1))
            if isinstance(parsed, dict):
                if 'decision' in parsed and isinstance(parsed['decision'], dict):
                    return parsed['decision'], parsed.get('signature')
                return parsed, None
        except json.JSONDecodeError:
            pass

    raise ValueError('UNPARSEABLE_DECISION_JSON')


def validate_decision(decision, request):
    """Verify all fields match the immutable request packet."""
    expected_author = request.get('definition', {}).get('author')
    valid_authors = [expected_author] if expected_author else ['', 'gemini-antigravity']

    errors = []
    if decision.get('reviewer') != REVIEWER:
        errors.append(f"Invalid reviewer: expected '{REVIEWER}', got '{decision.get('reviewer')}'")
    if decision.get('author') not in valid_authors:
        errors.append(f"Invalid author: expected one of {valid_authors}, got '{decision.get('author')}'")
    if decision.get('author') == decision.get('reviewer'):
        errors.append("Author cannot be reviewer; self-approval strictly prohibited")
    if decision.get('correlation_id') != request.get('correlation_id'):
        errors.append(f"Correlation ID mismatch: expected '{request.get('correlation_id')}', got '{decision.get('correlation_id')}'")
    if decision.get('operation_id') != request.get('operation_id'):
        errors.append(f"Operation ID mismatch: expected '{request.get('operation_id')}', got '{decision.get('operation_id')}'")
    if decision.get('fingerprint') != request.get('fingerprint'):
        errors.append(f"Fingerprint mismatch: expected '{request.get('fingerprint')}', got '{decision.get('fingerprint')}'")
    if decision.get('reviewed_hashes') != request.get('hashes'):
        errors.append("Reviewed hashes do not match request hashes")
    if decision.get('decision') not in request.get('required_decisions', ['APPROVE', 'REJECT', 'INSUFFICIENT_EVIDENCE']):
        errors.append(f"Invalid decision value: '{decision.get('decision')}'")
    if not decision.get('rationale'):
        errors.append("Missing rationale")
    if not decision.get('assistant_message_id'):
        errors.append("Missing assistant_message_id")
    conv_url = decision.get('conversation_url', '')
    if not re.fullmatch(r'https://chatgpt\.com/c/[A-Za-z0-9-]+', conv_url):
        errors.append(f"Invalid conversation_url: '{conv_url}'")

    if errors:
        raise ValueError('VALIDATION_FAILED: ' + '; '.join(errors))


def sign_decision_with_kid(decision, key_path):
    """Sign the canonical JSON of decision using Ed25519 private key and derive signing_key_id."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding,
        PublicFormat,
        load_pem_private_key,
    )

    key_bytes = Path(key_path).read_bytes()
    key = load_pem_private_key(key_bytes, password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError('NOT_AN_ED25519_PRIVATE_KEY')

    pub_pem = key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    signing_key_id = hashlib.sha256(pub_pem).hexdigest().upper()[:16]
    sig = key.sign(canonical(decision))
    return base64.b64encode(sig).decode('ascii'), signing_key_id


def sign_decision(decision, key_path):
    """Sign the canonical JSON of decision using Ed25519 private key."""
    sig_b64, _ = sign_decision_with_kid(decision, key_path)
    return sig_b64


def load_complete_artifact(decision, request, complete_artifact_path):
    """Verify and inject reviewed_hashes from a local complete-review artifact.

    Fail closed: pointer present without a verified local file is an error,
    never a silent fallback to inline/absent hashes. The model's own
    hash_dictionary_equality assertion is replaced by programmatic checks:
    SHA-256 + size vs the pointer, count, and exact dict equality with the
    immutable request packet. Injection happens before signing, so the
    dispatcher verify_receipt needs no changes.
    """
    pointer = decision.get('complete_review_artifact')
    if not isinstance(pointer, dict):
        return decision
    if not complete_artifact_path:
        raise ValueError(
            'COMPLETE_REVIEW_ARTIFACT_MISSING: decision carries a '
            'complete_review_artifact pointer but no local artifact was supplied')
    path = Path(complete_artifact_path)
    if not path.is_file():
        raise ValueError(f'COMPLETE_REVIEW_ARTIFACT_MISSING: {path}')
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest().upper()
    if pointer.get('sha256') and digest != str(pointer['sha256']).upper():
        raise ValueError(
            f"COMPLETE_REVIEW_ARTIFACT_SHA_MISMATCH: expected {pointer.get('sha256')}, got {digest}")
    if pointer.get('size_bytes') is not None and len(raw) != int(pointer['size_bytes']):
        raise ValueError(
            f"COMPLETE_REVIEW_ARTIFACT_SIZE_MISMATCH: expected {pointer.get('size_bytes')}, got {len(raw)}")
    artifact = json.loads(raw.decode('utf-8-sig'))
    art_decision = artifact.get('decision') if isinstance(artifact, dict) and isinstance(artifact.get('decision'), dict) else artifact
    if not isinstance(art_decision, dict):
        raise ValueError('COMPLETE_REVIEW_ARTIFACT_INVALID: artifact is not a decision object')
    for field in ('correlation_id', 'fingerprint', 'operation_id'):
        if art_decision.get(field) and decision.get(field) and art_decision[field] != decision[field]:
            raise ValueError(f'COMPLETE_REVIEW_ARTIFACT_IDENTITY_CONFLICT: {field}')
    hashes = art_decision.get('reviewed_hashes')
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError('COMPLETE_REVIEW_ARTIFACT_INVALID: no reviewed_hashes dictionary in artifact')
    if pointer.get('reviewed_hashes_count') is not None and len(hashes) != int(pointer['reviewed_hashes_count']):
        raise ValueError(
            f"COMPLETE_REVIEW_ARTIFACT_COUNT_MISMATCH: expected {pointer.get('reviewed_hashes_count')}, got {len(hashes)}")
    if hashes != request.get('hashes'):
        raise ValueError('COMPLETE_REVIEW_ARTIFACT_HASH_MISMATCH: reviewed_hashes != request hashes')
    decision = dict(decision)
    decision['reviewed_hashes'] = hashes
    decision['complete_review_artifact'] = dict(pointer, verified_sha256=digest, verified_size_bytes=len(raw))
    return decision


def attest(request_path, response_path, raw_reply, key_path=None, bridge_archive=None,
           complete_artifact=None, dom_provenance=None):
    request = read_json(request_path)
    dom_conv_url = None
    dom_msg_id = None
    if bridge_archive:
        arch_data = read_json(bridge_archive)
        if arch_data.get('bridge_handoff_id') != request.get('correlation_id'):
            raise ValueError(f"BRIDGE_HANDOFF_ID_MISMATCH: expected {request.get('correlation_id')}, got {arch_data.get('bridge_handoff_id')}")
        if arch_data.get('status') != 'OK':
            raise ValueError(f"BRIDGE_STATUS_NOT_OK: {arch_data.get('status')}")
        if not arch_data.get('response'):
            raise ValueError("EMPTY_BRIDGE_RESPONSE_IN_ARCHIVE")
        dom_conv_url = (arch_data.get('conversation_url') or '').strip()
        dom_msg_id = (arch_data.get('assistant_message_id') or '').strip()
        if (not dom_msg_id or not re.fullmatch(r'https://chatgpt\.com/c/[A-Za-z0-9-]+', dom_conv_url)) and dom_provenance:
            # Pre-v1.6.0 archives lack DOM fields. An authentic sidecar from
            # the live conversation may supply them without rewriting the
            # preserved original archive bytes; same identity/regex checks.
            sidecar = read_json(dom_provenance)
            if sidecar.get('bridge_handoff_id') != request.get('correlation_id'):
                raise ValueError(
                    f"DOM_SIDECAR_HANDOFF_MISMATCH: expected {request.get('correlation_id')}, got {sidecar.get('bridge_handoff_id')}")
            dom_conv_url = (sidecar.get('conversation_url') or '').strip()
            dom_msg_id = (sidecar.get('assistant_message_id') or '').strip()
        if not dom_msg_id or not re.fullmatch(r'https://chatgpt\.com/c/[A-Za-z0-9-]+', dom_conv_url):
            raise ValueError(
                "MISSING_BRIDGE_DOM_PROVENANCE: Tampermonkey v1.6.0 outer archive must supply "
                "authentic conversation_url (https://chatgpt.com/c/<id>) and assistant_message_id"
            )
        raw_reply = arch_data['response']

    decision, existing_sig = extract_decision(raw_reply)
    decision = load_complete_artifact(decision, request, complete_artifact)
    if bridge_archive:
        if decision.get('conversation_url') and decision['conversation_url'] != dom_conv_url:
            raise ValueError('MODEL_PROVENANCE_CONFLICT: conversation_url disagrees with bridge DOM capture')
        if decision.get('assistant_message_id') and decision['assistant_message_id'] != dom_msg_id:
            raise ValueError('MODEL_PROVENANCE_CONFLICT: assistant_message_id disagrees with bridge DOM capture')
        decision['conversation_url'] = dom_conv_url
        decision['assistant_message_id'] = dom_msg_id
        decision['provenance_source'] = 'tampermonkey_v1.6.0_dom_capture'
    if not decision.get('rationale') and decision.get('review_summary'):
        decision['rationale'] = decision['review_summary']
    validate_decision(decision, request)

    if existing_sig:
        receipt = dict(decision=decision, signature=existing_sig)
    else:
        key_file = Path(key_path) if key_path else DEFAULT_KEY_PATH
        if not key_file.is_file():
            # Save raw decision for audit/recovery
            raw_path = Path(response_path).with_suffix('.unauthenticated.json')
            atomic_write_json(raw_path, dict(decision=decision))
            raise ValueError(
                f"REVIEW_BRIDGE_KEY_NOT_CONFIGURED: Missing Ed25519 private key at {key_file}. "
                "Configure key outside repo using Initialize-ReviewBridgeKeys.ps1."
            )
        signature, signing_key_id = sign_decision_with_kid(decision, key_file)
        receipt = dict(decision=decision, signature=signature, signing_key_id=signing_key_id)

    atomic_write_json(response_path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description='Attest and sign ChatGPT review decision')
    parser.add_argument('--request-path', required=True, help='Path to request JSON')
    parser.add_argument('--response-path', required=True, help='Path to output receipt JSON')
    parser.add_argument('--bridge-archive', help='Path to authentic bridge archive JSON (response_*_<correlation_id>.json)')
    parser.add_argument('--complete-artifact', help='Local complete review JSON referenced by complete_review_artifact pointer')
    parser.add_argument('--dom-provenance', help='DOM provenance sidecar JSON for pre-v1.6.0 archives lacking inline DOM fields')
    parser.add_argument('--reply-text', help='Raw reply text from ChatGPT')
    parser.add_argument('--reply-file', help='Path to raw reply file')
    parser.add_argument('--key-path', default=str(DEFAULT_KEY_PATH), help='Path to Ed25519 private key')
    args = parser.parse_args()

    raw_text = ''
    if args.bridge_archive:
        pass  # Handled inside attest() via bridge_archive parameter
    elif args.reply_file:
        raw_text = Path(args.reply_file).read_text(encoding='utf-8')
    elif args.reply_text:
        raw_text = args.reply_text
    else:
        raw_text = sys.stdin.read()

    try:
        attest(args.request_path, args.response_path, raw_text, args.key_path, bridge_archive=args.bridge_archive,
               complete_artifact=args.complete_artifact, dom_provenance=args.dom_provenance)
        print('ATTESTED_RECEIPT_PRODUCED')
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()

