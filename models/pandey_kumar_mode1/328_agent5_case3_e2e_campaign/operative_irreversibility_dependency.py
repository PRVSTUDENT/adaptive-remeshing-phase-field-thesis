"""Agent 5: consumption of the shared operative-irreversibility interface.

Operation: METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_CLOSURE_V1
Review   : HND-C22R-ORCH57-20261215-001
Owner    : AGENT_05 (shared campaign engine consumer)

This module is a DEPENDENCY GATE only.  It does NOT implement, copy or
modify the numerical operative-obstacle operator (that is Agent 6's single
shared experimental identity RC03_OPERATIVE_DAMAGE_OBSTACLE_EXP_V1).  It
authenticates the shared interface contract and source identity and refuses
physical campaign preparation/submission whenever any required interface
qualification remains unqualified.

Required gates (all must be explicitly QUALIFIED by authenticated native
evidence before physical release):
  * operative_damage_obstacle
  * committed_history_provenance
  * enforceable_hold_interface

Offline/IRR synthetic evidence never satisfies a gate: the qualification
record must declare evidence_class == "NATIVE_ABACUS" and bind an existing
evidence file by SHA-256.
"""
from __future__ import division, print_function

import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))

SHARED_CONTRACT_REL = (
    "results/validation/case3_orchestration/agent1_irr_v1/"
    "SHARED_CONTRACT_FINAL_METHOD_C_OPERATIVE_IRREVERSIBILITY_V1.json"
)
SHARED_CONTRACT_SHA256 = (
    "13D2B998DD396F05EF553548EEBF8F4D566D2CF22EE48B2364D389B052114449"
)
CONTRACT_ID = "METHOD_C_OPERATIVE_IRREVERSIBILITY_V1"

EXPECTED_SOURCE_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_IRR_EXP_OBSTACLE_V1/restart_variant_rc03_v4_exp_obstacle_v1/"
    "f42_mixed_uel_operative_damage_obstacle_exp_v1.for"
)
EXPECTED_SOURCE_PATH = EXPECTED_SOURCE_REL
EXPECTED_SOURCE_SHA256 = (
    "AB5267E10D46B7BB35705BF78BA1D6149C68EEBB69D465E79B75C52D4D523832"
)
EXPECTED_SOURCE_ANCHOR = (
    "9A9188B3E0DE9363BB0C07FB4E23A4850D28B200AFDCBAA31EE8255CED16A345"
)

REQUIRED_GATES = (
    ("operative_damage_obstacle", "OPERATIVE_DAMAGE_OBSTACLE_NOT_QUALIFIED"),
    ("committed_history_provenance",
     "COMMITTED_HISTORY_PROVENANCE_NOT_QUALIFIED"),
    ("enforceable_hold_interface", "ENFORCEABLE_HOLD_INTERFACE_NOT_QUALIFIED"),
)
QUALIFICATION_RECORD_TYPE = "METHOD_C_OPERATIVE_IRREVERSIBILITY_QUALIFICATION_V1"
NATIVE_EVIDENCE_CLASS = "NATIVE_ABACUS"
HEX64 = re.compile(r"^[0-9A-Fa-f]{64}$")


class OperativeIrreversibilityDependencyError(RuntimeError):
    """Fail-closed refusal: shared operative interface is not qualified."""

    def __init__(self, issues):
        self.issues = list(issues)
        cats = sorted({i.get("category", "UNKNOWN") for i in self.issues})
        super(OperativeIrreversibilityDependencyError, self).__init__(
            "OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED: %s"
            % ", ".join(cats))


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def file_sha256(path):
    with open(path, "rb") as fh:
        return _sha256_bytes(fh.read())


def compute_source_anchor(source_text):
    """Recompute the Agent 6 content anchor (declared 64 hex digits -> 0)."""
    m = re.search(r"OUT = '([0-9A-F]{32})'//\n     1      '([0-9A-F]{32})'",
                  source_text)
    if not m:
        return None, None
    declared = m.group(1) + m.group(2)
    pat = m.group(1) + "'//\n     1      '" + m.group(2)
    z = "0" * 32 + "'//\n     1      '" + "0" * 32
    if source_text.count(pat) != 1:
        return None, declared
    recomputed = _sha256_bytes(
        source_text.replace(pat, z).encode("latin-1"))
    return recomputed, declared


def validate_shared_interface(repo_root=None):
    """Authenticate the shared contract and the Agent 6 source identity."""
    root = repo_root or DEFAULT_REPO_ROOT
    issues = []
    detail = {}
    contract_path = os.path.join(root, SHARED_CONTRACT_REL)
    if not os.path.isfile(contract_path):
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "shared contract missing: %s" % SHARED_CONTRACT_REL})
        return {"ok": False, "issues": issues, "detail": detail}
    csha = file_sha256(contract_path)
    detail["contract_path"] = SHARED_CONTRACT_REL
    detail["contract_sha256"] = csha
    if csha != SHARED_CONTRACT_SHA256:
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "shared contract sha256 mismatch: got %s expected %s"
                      % (csha, SHARED_CONTRACT_SHA256)})
    try:
        with open(contract_path, "r", encoding="utf-8") as fh:
            contract = json.load(fh)
    except Exception as exc:  # noqa: BLE001
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "shared contract unreadable: %r" % (exc,)})
        return {"ok": False, "issues": issues, "detail": detail}
    if contract.get("contract_id") != CONTRACT_ID:
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "contract_id mismatch: %r" % contract.get("contract_id")})
    si = contract.get("single_shared_numerical_implementation") or {}
    src_rel = si.get("source_path") or EXPECTED_SOURCE_REL
    src_path = os.path.join(root, src_rel)
    if not os.path.isfile(src_path):
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "Agent 6 shared source missing: %s" % src_rel})
        return {"ok": False, "issues": issues, "detail": detail}
    src_bytes = open(src_path, "rb").read()
    src_sha = _sha256_bytes(src_bytes)
    anchor_recomputed, anchor_declared = compute_source_anchor(
        src_bytes.decode("latin-1"))
    detail["source_path"] = src_rel
    detail["source_sha256"] = src_sha
    detail["source_anchor_sha256"] = anchor_recomputed
    if src_sha != EXPECTED_SOURCE_SHA256:
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "Agent 6 source sha256 mismatch: got %s expected %s"
                      % (src_sha, EXPECTED_SOURCE_SHA256)})
    if (anchor_recomputed is None or
            anchor_recomputed != anchor_declared or
            anchor_recomputed != EXPECTED_SOURCE_ANCHOR):
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "Agent 6 content anchor mismatch: declared=%r "
                      "recomputed=%r contract=%r"
                      % (anchor_declared, anchor_recomputed,
                         EXPECTED_SOURCE_ANCHOR)})
    if si.get("source_sha256") != src_sha:
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "contract source_sha256 disagrees with actual bytes"})
    if si.get("source_content_anchor_sha256") != anchor_recomputed:
        issues.append({
            "category": "SHARED_OPERATIVE_INTERFACE_NOT_AUTHENTICATED",
            "detail": "contract source anchor disagrees with actual bytes"})
    return {"ok": not issues, "issues": issues, "detail": detail}


def _native_evidence_ok(root, gate, q):
    """A gate is qualified ONLY by an existing, hash-bound NATIVE record."""
    if not isinstance(q, dict):
        return False, "missing qualification record"
    if q.get("status") != "QUALIFIED":
        return False, "status=%r" % (q.get("status"),)
    if q.get("evidence_class") != NATIVE_EVIDENCE_CLASS:
        return False, ("evidence_class=%r is not %s (offline synthetic "
                       "tests cannot qualify a physical gate)"
                       % (q.get("evidence_class"), NATIVE_EVIDENCE_CLASS))
    rel = q.get("native_qualification_path")
    sha = q.get("native_qualification_sha256")
    if not rel or not isinstance(sha, str) or not HEX64.match(sha):
        return False, "native qualification path/sha256 missing or malformed"
    path = rel if os.path.isabs(rel) else os.path.join(root, rel)
    if not os.path.isfile(path):
        return False, "native qualification evidence missing: %s" % rel
    actual = file_sha256(path)
    if actual != sha.upper():
        return False, ("native qualification evidence sha256 mismatch: "
                       "got %s expected %s" % (actual, sha.upper()))
    return True, "ok"


def evaluate_operative_irreversibility_dependency(repo_root=None,
                                                  qualifications=None):
    """Evaluate the shared operative-irreversibility dependency.

    Returns dict with:
      qualified: bool
      issues: list of blocking issue dicts (empty iff qualified)
      gates: per-gate status
      interface: shared contract/source authentication detail
    """
    root = repo_root or DEFAULT_REPO_ROOT
    iface = validate_shared_interface(root)
    issues = list(iface["issues"])
    gates = {}
    qual_record_ok = False
    qual_reason = "no authenticated qualification record supplied"
    if isinstance(qualifications, dict):
        qrec = qualifications
        rec_ok = True
        errs = []
        if qrec.get("record") != QUALIFICATION_RECORD_TYPE:
            rec_ok = False
            errs.append("record type mismatch")
        if qrec.get("contract_id") != CONTRACT_ID:
            rec_ok = False
            errs.append("contract_id mismatch")
        if str(qrec.get("source_sha256", "")).upper() != EXPECTED_SOURCE_SHA256:
            rec_ok = False
            errs.append("source_sha256 mismatch")
        if (str(qrec.get("source_content_anchor_sha256", "")).upper() !=
                EXPECTED_SOURCE_ANCHOR):
            rec_ok = False
            errs.append("source_content_anchor_sha256 mismatch")
        qual_record_ok = rec_ok
        if not rec_ok:
            qual_reason = "; ".join(errs)
        else:
            qual_reason = "record-level identity ok"
            for gate, category in REQUIRED_GATES:
                ok, why = _native_evidence_ok(
                    root, gate, qrec.get(gate))
                if not ok:
                    issues.append({
                        "category": category,
                        "detail": "%s: %s" % (gate, why)})
    else:
        for gate, category in REQUIRED_GATES:
            issues.append({
                "category": category,
                "detail": ("%s: %s; contract status: %s"
                           % (gate, qual_reason,
                              "UNQUALIFIED_OFFLINE_ONLY"))})

    # Per-gate status for diagnostics (independent of record-level errors).
    for gate, category in REQUIRED_GATES:
        if not isinstance(qualifications, dict):
            gates[gate] = {
                "qualified": False,
                "blocking_category": category,
                "reason": qual_reason}
        else:
            q = qualifications.get(gate)
            ok, why = _native_evidence_ok(root, gate, q) if (
                qual_record_ok) else (False, qual_reason)
            gates[gate] = {
                "qualified": bool(ok),
                "blocking_category": category,
                "reason": why}

    return {
        "record": "A5_OPERATIVE_IRREVERSIBILITY_DEPENDENCY_V1",
        "operation_id": (
            "METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_EXPERIMENTAL_"
            "CLOSURE_V1"),
        "contract_id": CONTRACT_ID,
        "interface": iface,
        "qualifications_supplied": isinstance(qualifications, dict),
        "qualified": not issues,
        "issues": issues,
        "gates": gates,
    }


def require_operative_irreversibility_dependency(repo_root=None,
                                                 qualifications=None):
    res = evaluate_operative_irreversibility_dependency(
        repo_root=repo_root, qualifications=qualifications)
    if not res["qualified"]:
        raise OperativeIrreversibilityDependencyError(res["issues"])
    return res
