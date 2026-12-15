"""Agent 5 v7: explicit Case 3 staged phase state machine and receipt/identity checks.

Operations:
  * A5_CASE3_STAGED_BACKEND_INTEGRATION_V6 (P1), offline, 0 PBS
  * A5_CASE3_RC03_V3_STAGED_CONTRACT_INTEGRATION_V7 (bounded offline
    integration authorized by HND-C22R-ORCH51-20261215-001, ORCH51-A5-01)

Scope (ORCH47-A5-04 + ORCH47 next_instruction_to_antigravity + ORCH51-A5-01):

    HOLD_DATACHECK -> HOLD_SOLVE -> TERMINAL_HOLD_GATE (accepted hold receipt)
        -> FORWARD_RESTART_DATACHECK -> FORWARD_RESTART_SOLVE

  * The hold phases run under the frozen production UEL (CE8D5EDC) in the
    separated configuration, or under the RC-03 hardened experimental identity
    in the isolated ALT-A1 configuration.
  * Every experimental route stage uses the CURRENT RC-03 hardened experimental
    UEL identity 735722C8 (Agent 6
    ``restart_variant_rc03/f42_mixed_uel_restart_aware_rc03_v3.for``).  The
    superseded C1364CE1 identity is byte-preserved history and MUST NOT RUN:
    any reference to it fails closed.  The frozen production identity CE8D5EDC
    is never admissible on the experimental restart route.
  * Every RC-03 stage requires the explicit authenticated mode descriptor
    ``cb_exec_mode_v2.txt`` (magic ``A6EXECMODE v2``, positional ASCII).  A
    missing / malformed / contradictory descriptor fails closed.
  * The accepted-terminal-state snapshot contract is v2:
    ``cb_committed_state_v2.bin`` (magic ``A6CBSTATE_v2`` / trailer
    ``A6CBSTATE_v2END``) published under the token
    ``cb_hold_receipt_v2.manifest`` (``ENDOFRECEIPT``-terminated).  The
    controller binds BOTH external sha256 values.
  * physical_release_authorized is False everywhere (never claimed).
  * A forward stage may NEVER be prepared, authorized or submitted without an
    authenticated, fresh, PASSING hold-acceptance receipt bound to the exact
    hold job identity and to the exact forward input hash (ORCH47-A5-04).
  * Stale / mismatched / replayed / superseded / failed / synthetic /
    incomplete predecessor evidence is rejected.
  * An authentic-state requirement is never silently downgraded to a
    TRIAL_PROXY (ORCH47-A5-04).

This module is pure logic plus file-level snapshot verification. It never
imports the backend, never touches the scheduler and never writes outside an
explicit caller-supplied path. Stdlib only.
"""
from __future__ import division, print_function

import calendar
import hashlib
import json
import math
import os
import re
import struct
import time

import campaign_engine as ce

# ---------------------------------------------------------------------------
# Registered UEL identities (Agent 6 / ORCH47 pins; never inferred)
# ---------------------------------------------------------------------------
FROZEN_UEL_SHA256 = ce.FROZEN_UEL_SHA256  # CE8D5EDC... production, frozen

#: Agent 6 RC-03 experimental freeze V3 (record sha 9043A8F3...):
#: NEW experimental UEL identity (supersedes C1364CE1).
EXPERIMENTAL_RESTART_UEL_SHA256 = (
    "735722C8238E6904D14685A68C498A4C37AC5279734D9536DC92D161E84B03B1"
)
EXPERIMENTAL_RESTART_UEL_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant_rc03/"
    "f42_mixed_uel_restart_aware_rc03_v3.for"
)
EXPERIMENTAL_RESTART_UEL_BYTES = 84019
EXPERIMENTAL_RESTART_UEL_LINES = 2385
#: Version tag of the experimental identity contract (explicit supersession).
EXPERIMENTAL_IDENTITY_VERSION = "RC03_V3"

#: Superseded experimental identity C1364CE1 (v1): byte-preserved history only.
SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256 = (
    "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
)
SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant/"
    "f42_mixed_uel_restart_aware_v1.for"
)
SUPERSEDED_EXPERIMENTAL_RESTART_UEL_BYTES = 52329

#: Agent 6 V3 verdict: experimental candidate, offline tested, NOT qualified.
EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS = (
    "EXPERIMENTAL_CANDIDATE__OFFLINE_TESTED__NOT_QUALIFIED_FOR_EXECUTION"
)
PRODUCTION_UEL_REPLACEMENT_AUTHORIZED = False
#: This backend never authorizes physical release in any record it emits.
PHYSICAL_RELEASE_AUTHORIZED = False

#: Explicit versioned supersession registry: a changed source is NEVER silently
#: accepted -- it requires an explicit versioned supersession record here.
EXPERIMENTAL_IDENTITY_REGISTRY = {
    EXPERIMENTAL_RESTART_UEL_SHA256: {
        "identity_version": EXPERIMENTAL_IDENTITY_VERSION,
        "path": EXPERIMENTAL_RESTART_UEL_REL,
        "bytes": EXPERIMENTAL_RESTART_UEL_BYTES,
        "lines": EXPERIMENTAL_RESTART_UEL_LINES,
        "status": EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS,
        "supersedes": SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
        "snapshot_contract": 2,
        "mode_descriptor_contract": 2,
        "source_diff_sha256": (
            "BB0295815E9AF2297F8093945DB6B5B7451DE3B49B598BBFCE30287499F16CC3"
        ),
    },
    SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256: {
        "identity_version": "RC_V1_SUPERSEDED",
        "path": SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL,
        "bytes": SUPERSEDED_EXPERIMENTAL_RESTART_UEL_BYTES,
        "status": "SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN",
        "superseded_by": EXPERIMENTAL_RESTART_UEL_SHA256,
        "snapshot_contract": 1,
        "mode_descriptor_contract": None,
    },
}
SUPERSEDED_EXPERIMENTAL_IDENTITIES = {
    SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256:
        EXPERIMENTAL_IDENTITY_REGISTRY[SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256],
}

#: Agent 6 RC-03 v3 complete source diff (frozen CE8D5EDC -> RC-03 v3).
RC03_SOURCE_DIFF_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_UELL_SOURCE_DIFF_CE8D5EDC_TO_RC03_V3_V1.diff"
)
RC03_SOURCE_DIFF_SHA256 = (
    "BB0295815E9AF2297F8093945DB6B5B7451DE3B49B598BBFCE30287499F16CC3"
)
#: Agent 6 RC-03 experimental freeze record V3 (self-hash rule: exact bytes).
RC03_FREEZE_RECORD_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_C07_ALT_A1_RC03_EXPERIMENTAL_FREEZE_V3.json"
)
RC03_FREEZE_RECORD_SHA256 = (
    "9043A8F32B4FEAC09337D00ED411F8D108036EF3A174792D4573A55A2117F79B"
)
#: Agent 1 C07 source deck identity registered in state_abi (must not drift).
RC03_REGISTERED_C07_DECK_REL = (
    "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/"
    "PK_METHOD_C_CASE3_CYCLE7.inp"
)
RC03_REGISTERED_C07_DECK_SHA256 = (
    "684895229605EB17337F9329D958A01E7E627509B47A8E8D67FD2E978191C366"
)

# --- stage registry names (used by the pin registry below) -----------------
STAGE_HOLD_DC = "HOLD_DATACHECK"
STAGE_HOLD_SOLVE = "HOLD_SOLVE"
STAGE_HOLD_GATE = "TERMINAL_HOLD_GATE"
STAGE_FORWARD_DC = "FORWARD_RESTART_DATACHECK"
STAGE_FORWARD_SOLVE = "FORWARD_RESTART_SOLVE"

# --- RC-03 v3 stage manifest package pins (A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1)
RC03_STAGE_MANIFESTS_REL_DIR = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/"
    "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1"
)
RC03_STAGE_MANIFEST_INDEX_REL = RC03_STAGE_MANIFESTS_REL_DIR + "/ALT_A1_V3_MANIFEST_INDEX.json"
RC03_STAGE_MANIFEST_INDEX_SHA256 = (
    "7FE3A0B689B2B1B19D1B07FEFC788F64459103D7418B3C4BDCFF76B3021407C5"
)
RC03_STAGE_MANIFEST_INDEX_BYTES = 5527
RC03_STAGE2_HOLD_JOB_NAME = "c3_c07q_a1_s2_hold_solve"
#: The four V3 ALT-A1 stage manifests, pinned byte-exactly.
RC03_STAGE_MANIFEST_PINS = (
    {
        "agent6_stage": 1, "stage": STAGE_HOLD_DC, "stage_kind": "HOLD_DATACHECK",
        "job_name": "c3_c07q_a1_s1_hold_dc", "mode": "FRESH", "pred": "NONE",
        "pred_dir": "NONE", "walltime": "00:30:00",
        "file": "STAGE1_HOLD_DATACHECK_MANIFEST.json",
        "sha256": "FB4E9AF4F6C6BEDE28DBD3EDE9F7F8A39F13C680449C389D389154C2BBD68647",
        "bytes": 13901,
        "required_descriptor_lines": [
            "A6EXECMODE v2", "mode=FRESH", "job=c3_c07q_a1_s1_hold_dc",
            "pred=NONE", "nphys=16335", "pred_dir=NONE",
        ],
    },
    {
        "agent6_stage": 2, "stage": STAGE_HOLD_SOLVE, "stage_kind": "HOLD_SOLVE",
        "job_name": "c3_c07q_a1_s2_hold_solve", "mode": "FRESH", "pred": "NONE",
        "pred_dir": "NONE", "walltime": "04:00:00",
        "file": "STAGE2_HOLD_SOLVE_MANIFEST.json",
        "sha256": "C022C8CFC27F491F73DB9CF1B5A9BED7D5D5A7DCF488C0AAFAA3BBFA0BECE0B8",
        "bytes": 16205,
        "required_descriptor_lines": [
            "A6EXECMODE v2", "mode=FRESH", "job=c3_c07q_a1_s2_hold_solve",
            "pred=NONE", "nphys=16335", "pred_dir=NONE",
        ],
    },
    {
        "agent6_stage": 3, "stage": STAGE_FORWARD_DC,
        "stage_kind": "FORWARD_RESTART_DATACHECK",
        "job_name": "c3_c07q_a1_s3_fwd_dc", "mode": "RESTART",
        "pred": RC03_STAGE2_HOLD_JOB_NAME,
        "pred_dir": "SAME | <absolute predecessor directory>",
        "walltime": "00:30:00",
        "file": "STAGE3_FORWARD_RESTART_DATACHECK_MANIFEST.json",
        "sha256": "3DE3FBC44DF1189083FE3812DC2231CC01546834760539261371CE7C0ABC2E29",
        "bytes": 18115,
        "required_descriptor_lines": [
            "A6EXECMODE v2", "mode=RESTART", "job=c3_c07q_a1_s3_fwd_dc",
            "pred=c3_c07q_a1_s2_hold_solve", "nphys=16335",
            "pred_dir=SAME | <absolute predecessor directory>",
        ],
    },
    {
        "agent6_stage": 4, "stage": STAGE_FORWARD_SOLVE,
        "stage_kind": "FORWARD_RESTART_SOLVE",
        "job_name": "c3_c07q_a1_s4_fwd_solve", "mode": "RESTART",
        "pred": RC03_STAGE2_HOLD_JOB_NAME,
        "pred_dir": "SAME | <absolute predecessor directory>",
        "walltime": "06:00:00",
        "file": "STAGE4_FORWARD_RESTART_SOLVE_MANIFEST.json",
        "sha256": "565C003E68DE5C4577F1BFB85B64801CDDB5843021CBA2D1D50F1E163C7BFFE0",
        "bytes": 19686,
        "required_descriptor_lines": [
            "A6EXECMODE v2", "mode=RESTART", "job=c3_c07q_a1_s4_fwd_solve",
            "pred=c3_c07q_a1_s2_hold_solve", "nphys=16335",
            "pred_dir=SAME | <absolute predecessor directory>",
        ],
    },
)
#: Rejected packages preserved byte-for-byte; MUST NOT RUN.
SUPERSEDED_STAGE_MANIFEST_PACKAGES = (
    {
        "label": "A6_QUAL_V1_STAGE_MANIFESTS_V2_ALT_A1",
        "index_sha256": "7A10C6E0BFD7C6F8E73CC2DAB3DBA3A15F84DE594F0CFAAB6AE7B0BC3DF41EEB",
        "status": "REJECTED_MIXED_IDENTITY_PACKAGE__BYTE_PRESERVED__MUST_NOT_RUN",
    },
    {
        "label": "A6_QUAL_V1_STAGE_MANIFESTS_V2",
        "index_sha256": None,
        "status": "REJECTED_MIXED_IDENTITY_PACKAGE__BYTE_PRESERVED__MUST_NOT_RUN",
    },
)

#: Agent 6 A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL / restart variant source:
#: only the RC-03 hardened experimental identity contains IWRITE_SNAPSHOT, so
#: only it can produce the committed-state snapshot the restore path reads.
SNAPSHOT_CAPABLE_UFEL_IDENTITIES = (EXPERIMENTAL_RESTART_UEL_SHA256,)

# --- snapshot v2 (RC-03) contract ------------------------------------------
SNAPSHOT_FILENAME = "cb_committed_state_v2.bin"
SNAPSHOT_MAGIC = "A6CBSTATE_v2"
SNAPSHOT_VERSION = 2
SNAPSHOT_TRAILER_MAGIC = "A6CBSTATE_v2END"
SNAPSHOT_RECORD_COUNT = 11
SNAPSHOT_HEADER_PAYLOAD_BYTES = 124
SNAPSHOT_TRAILER_PAYLOAD_BYTES = 32
#: Superseded v1 snapshot contract (C1364CE1 identity only; never accepted).
SNAPSHOT_V1_FILENAME = "cb_committed_state_v1.bin"
SNAPSHOT_V1_MAGIC = "A6CBSTATE_v1"
SNAPSHOT_V1_VERSION = 1
SNAPSHOT_V1_RECORD_COUNT = 10

HOLD_RECEIPT_V2_FILENAME = "cb_hold_receipt_v2.manifest"
HOLD_RECEIPT_V2_MAGIC = "A6HOLD_RECEIPT v2"
HOLD_RECEIPT_V2_END = "ENDOFRECEIPT"
HOLD_RECEIPT_V2_LINE_COUNT = 17

# --- execution mode descriptor v2 (RC-03) contract -------------------------
MODE_DESCRIPTOR_FILENAME = "cb_exec_mode_v2.txt"
MODE_DESCRIPTOR_MAGIC = "A6EXECMODE v2"
EXEC_MODE_FRESH = "FRESH"
EXEC_MODE_RESTART = "RESTART"
EXEC_MODES = (EXEC_MODE_FRESH, EXEC_MODE_RESTART)
MODE_DESCRIPTOR_NONE = "NONE"
MODE_DESCRIPTOR_PRED_DIR_SAME = "SAME"

#: C07 physical element count (15938 PHASE_QUAD + 397 PHASE_TRI), pinned by the
#: C07 *INITIAL CONDITIONS block and Agent 6's V3 stage manifests (nphys=16335).
REGISTERED_PHYSICAL_ELEMENT_COUNT = 16335
REGISTERED_COMMITTED_RECORD_COUNT = REGISTERED_PHYSICAL_ELEMENT_COUNT

# ---------------------------------------------------------------------------
# Staged configurations
# ---------------------------------------------------------------------------
#: Agent 6 / ORCH47 proposed four-launch package: frozen hold + experimental
#: restart. Creates an explicit compatibility boundary (ORCH47-A6-05) that must
#: be ESTABLISHED by evidence, never inferred.
CONFIG_FROZEN_HOLD = "STAGED_FROZEN_HOLD_PLUS_EXPERIMENTAL_RESTART_V1"
#: Isolated alternative (ORCH47-A6-05 "prepare an isolated alternative for
#: review"): the same experimental identity runs the hold step, so it is itself
#: the snapshot producer and the cross-identity boundary disappears.
CONFIG_EXPERIMENTAL_HOLD = "STAGED_EXPERIMENTAL_HOLD_AND_RESTART_V1"
STAGED_CONFIGURATIONS = (CONFIG_FROZEN_HOLD, CONFIG_EXPERIMENTAL_HOLD)

# ---------------------------------------------------------------------------
# Fail-closed categories (each maps to an ORCH47-A5-02/04 requirement)
# ---------------------------------------------------------------------------
CAT_MISSING_COMMITTED_HISTORY = "MISSING_COMMITTED_HISTORY"
CAT_CORRUPTED_SNAPSHOT = "CORRUPTED_SNAPSHOT"
CAT_STALE_HOLD_RECEIPT = "STALE_HOLD_RECEIPT"
CAT_FAILED_HOLD_RECEIPT = "FAILED_HOLD_RECEIPT"
CAT_MISMATCHED_EXPERIMENTAL_UEL = "MISMATCHED_EXPERIMENTAL_UEL"
CAT_INCORRECT_OLDJOB = "INCORRECT_OLDJOB"
CAT_INVALID_RESTART_INCREMENT = "INVALID_RESTART_INCREMENT"
CAT_AMBIGUOUS_SUBMISSION_RECEIPT = "AMBIGUOUS_SUBMISSION_RECEIPT"
CAT_DUPLICATE_EXECUTION_ATTEMPT = "DUPLICATE_EXECUTION_ATTEMPT"
CAT_FORWARD_WITHOUT_HOLD_RECEIPT = "FORWARD_WITHOUT_ACCEPTED_HOLD_RECEIPT"
CAT_RESTART_COMPATIBILITY_UNESTABLISHED = "RESTART_COMPATIBILITY_UNESTABLISHED"
CAT_COMBINED_NOT_GOVERNING = "COMBINED_IN_PROCESS_GATE_NOT_GOVERNING"
CAT_UNREGISTERED_STAGE = "UNREGISTERED_STAGE_TRANSITION"
#: ORCH51-A5-01: RC-03 v3 contract categories (all fail closed).
CAT_MODE_DESCRIPTOR_MISSING = "MODE_DESCRIPTOR_MISSING"
CAT_MODE_DESCRIPTOR_MALFORMED = "MODE_DESCRIPTOR_MALFORMED"
CAT_MODE_DESCRIPTOR_CONTRADICTORY = "MODE_DESCRIPTOR_CONTRADICTORY"
CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY = "SUPERSEDED_EXPERIMENTAL_IDENTITY_MUST_NOT_RUN"
CAT_UNSUPERSEDED_IDENTITY_CHANGE = (
    "UNSUPERSEDED_IDENTITY_CHANGE_REQUIRES_VERSIONED_SUPERSESSION"
)
CAT_MANIFEST_PIN_MISMATCH = "REGISTERED_MANIFEST_PIN_MISMATCH"
CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST = "INVALID_SNAPSHOT_RECEIPT_MANIFEST"

STAGED_BLOCKING_CATEGORIES = (
    CAT_MISSING_COMMITTED_HISTORY, CAT_CORRUPTED_SNAPSHOT, CAT_STALE_HOLD_RECEIPT,
    CAT_FAILED_HOLD_RECEIPT, CAT_MISMATCHED_EXPERIMENTAL_UEL, CAT_INCORRECT_OLDJOB,
    CAT_INVALID_RESTART_INCREMENT, CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
    CAT_DUPLICATE_EXECUTION_ATTEMPT, CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
    CAT_RESTART_COMPATIBILITY_UNESTABLISHED, CAT_COMBINED_NOT_GOVERNING,
    CAT_UNREGISTERED_STAGE,
    CAT_MODE_DESCRIPTOR_MISSING, CAT_MODE_DESCRIPTOR_MALFORMED,
    CAT_MODE_DESCRIPTOR_CONTRADICTORY, CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
    CAT_UNSUPERSEDED_IDENTITY_CHANGE, CAT_MANIFEST_PIN_MISMATCH,
    CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
)

# ---------------------------------------------------------------------------
# Stage registry
# ---------------------------------------------------------------------------
STAGE_ORDER = (STAGE_HOLD_DC, STAGE_HOLD_SOLVE, STAGE_HOLD_GATE,
               STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE)
PBS_STAGES = (STAGE_HOLD_DC, STAGE_HOLD_SOLVE, STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE)
#: slot -> staged stage (used to bind the RC-03 mode descriptor per stage).
STAGE_FOR_SLOT = {
    ce.SLOT_HOLD_DC: STAGE_HOLD_DC,
    ce.SLOT_HOLD_SOLVE: STAGE_HOLD_SOLVE,
    ce.SLOT_FORWARD_DC: STAGE_FORWARD_DC,
    ce.SLOT_FORWARD_SOLVE: STAGE_FORWARD_SOLVE,
}

STAGE_SPEC = {
    STAGE_HOLD_DC: {
        "job_kind": "DATACHECK", "phase": ce.PHASE_HOLD,
        "launch": True, "requires_hold_acceptance": False,
        "restart_linkage_required": False, "slot": ce.SLOT_HOLD_DC,
    },
    STAGE_HOLD_SOLVE: {
        "job_kind": "SOLVE", "phase": ce.PHASE_HOLD,
        "launch": True, "requires_hold_acceptance": False,
        "restart_linkage_required": False, "slot": ce.SLOT_HOLD_SOLVE,
    },
    STAGE_HOLD_GATE: {
        "job_kind": None, "phase": ce.PHASE_HOLD,
        "launch": False, "requires_hold_acceptance": False,
        "restart_linkage_required": False, "slot": None,
    },
    STAGE_FORWARD_DC: {
        "job_kind": "DATACHECK", "phase": ce.PHASE_FORWARD,
        "launch": True, "requires_hold_acceptance": True,
        "restart_linkage_required": True, "slot": ce.SLOT_FORWARD_DC,
    },
    STAGE_FORWARD_SOLVE: {
        "job_kind": "SOLVE", "phase": ce.PHASE_FORWARD,
        "launch": True, "requires_hold_acceptance": True,
        "restart_linkage_required": True, "slot": ce.SLOT_FORWARD_SOLVE,
    },
}

#: RC-03 REQ: FRESH stages = S1/S2 (hold); RESTART stages = S3/S4 with
#: pred=c3_c07q_a1_s2_hold_solve.  The non-launch HOLD_GATE has no descriptor.
STAGE_EXEC_MODE = {
    STAGE_HOLD_DC: EXEC_MODE_FRESH,
    STAGE_HOLD_SOLVE: EXEC_MODE_FRESH,
    STAGE_FORWARD_DC: EXEC_MODE_RESTART,
    STAGE_FORWARD_SOLVE: EXEC_MODE_RESTART,
}

STAGE_STATE_NOT_STARTED = "NOT_STARTED"
STAGE_STATE_PREPARED = "PREPARED"
STAGE_STATE_SUBMITTED = "SUBMITTED"
STAGE_STATE_COMPLETED = "COMPLETED"
STAGE_STATE_ACCEPTED = "ACCEPTED"
STAGE_STATE_REFUSED = "REFUSED"

ALLOWED_STAGE_TRANSITIONS = (
    (STAGE_STATE_NOT_STARTED, STAGE_STATE_PREPARED),
    (STAGE_STATE_PREPARED, STAGE_STATE_SUBMITTED),
    (STAGE_STATE_SUBMITTED, STAGE_STATE_COMPLETED),
    (STAGE_STATE_COMPLETED, STAGE_STATE_ACCEPTED),
    # the non-launch TERMINAL_HOLD_GATE stage is accepted directly from a
    # self-hashed receipt, and only after every predecessor stage is ACCEPTED
    (STAGE_STATE_NOT_STARTED, STAGE_STATE_ACCEPTED),
    (STAGE_STATE_NOT_STARTED, STAGE_STATE_REFUSED),
    (STAGE_STATE_PREPARED, STAGE_STATE_REFUSED),
    (STAGE_STATE_SUBMITTED, STAGE_STATE_REFUSED),
    (STAGE_STATE_COMPLETED, STAGE_STATE_REFUSED),
)

#: receipt record identities
RECORD_HOLD_ACCEPTANCE = "A5_HOLD_ACCEPTANCE_RECEIPT_V1"
RECORD_STAGE_RECEIPT = "A5_STAGED_STAGE_RECEIPT_V1"
RECORD_FORWARD_AUTHORIZATION = "A5_FORWARD_STAGE_AUTHORIZATION_V1"
RECORD_STAGED_CYCLE = "A5_STAGED_CYCLE_RECORD_V1"

#: evidence classes. Anything that is not the registered production class is
#: only accepted when the caller explicitly allows an offline bounded fixture.
EVIDENCE_CLASS_PRODUCTION = "AUTHENTIC_PRODUCTION_HPC_EVIDENCE"
EVIDENCE_CLASS_OFFLINE_FIXTURE = "OFFLINE_BOUNDED_FIXTURE_NOT_HPC_EVIDENCE"

DEFAULT_HOLD_RECEIPT_MAX_AGE_S = 24 * 3600
_TS_FMT = "%Y-%m-%dT%H:%M:%SZ"


class StagedPhaseError(ValueError):
    """Fail-closed staged-workflow violation (category + detail)."""

    def __init__(self, category, detail):
        ValueError.__init__(self, "%s: %s" % (category, detail))
        self.category = category
        self.detail = detail


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def utc_now():
    return time.strftime(_TS_FMT, time.gmtime())


def parse_utc(ts):
    if not isinstance(ts, str) or not ts.strip():
        raise ValueError("TIMESTAMP_MISSING")
    return calendar.timegm(time.strptime(ts.strip(), _TS_FMT))


def valid_sha(value):
    if not isinstance(value, str) or len(value) != 64:
        return False
    if not all(c in "0123456789abcdefABCDEF" for c in value):
        return False
    return len(set(value.upper())) > 1


def _sha_or_none(value):
    return str(value).upper() if valid_sha(value) else None


def canonical_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def self_hash(obj, key="receipt_sha256"):
    """sha256 over the canonical JSON of the record without its own hash key."""
    body = {k: v for k, v in obj.items() if k != key}
    return hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest().upper()


def finalize(record, key="receipt_sha256"):
    out = dict(record)
    out[key] = self_hash(out, key)
    return out


def verify_self_hash(record, key="receipt_sha256"):
    if not isinstance(record, dict):
        return False
    declared = record.get(key)
    if not valid_sha(declared):
        return False
    return self_hash(record, key) == str(declared).upper()


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _issues(issues):
    cats = []
    for i in issues:
        if i["category"] not in cats:
            cats.append(i["category"])
    return cats


# ---------------------------------------------------------------------------
# Stage identity (<-> UEL identity class) resolution
# ---------------------------------------------------------------------------
def uel_identity_for_stage(stage, configuration=CONFIG_FROZEN_HOLD):
    """Return (sha256, identity_class) required for a stage, or (None, None).

    Stages 1-2 are frozen CE8D5EDC in the separated configuration and the
    superceded C1364CE1 is NOT used anywhere; stages 3-4 always require the
    CURRENT RC-03 experimental identity 735722C8.  The isolated alternative
    configuration runs the RC-03 experimental identity for the hold stages too.
    """
    if stage not in STAGE_SPEC:
        raise StagedPhaseError(CAT_UNREGISTERED_STAGE, "unknown stage %r" % (stage,))
    if configuration not in STAGED_CONFIGURATIONS:
        raise StagedPhaseError(CAT_UNREGISTERED_STAGE,
                               "unknown staged configuration %r" % (configuration,))
    if stage == STAGE_HOLD_GATE:
        return None, None
    forward = stage in (STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE)
    if forward:
        return EXPERIMENTAL_RESTART_UEL_SHA256, "EXPERIMENTAL_NOT_PRODUCTION"
    if configuration == CONFIG_EXPERIMENTAL_HOLD:
        return EXPERIMENTAL_RESTART_UEL_SHA256, "EXPERIMENTAL_NOT_PRODUCTION"
    return FROZEN_UEL_SHA256, "FROZEN_PRODUCTION"


def stage_is_snapshot_capable(stage, configuration=CONFIG_FROZEN_HOLD):
    sha, _cls = uel_identity_for_stage(stage, configuration)
    return sha in SNAPSHOT_CAPABLE_UFEL_IDENTITIES


# ---------------------------------------------------------------------------
# Explicit staged state machine
# ---------------------------------------------------------------------------
class StagedCycleMachine(object):
    """Fail-closed staged phase state machine for ONE adaptive cycle.

    Legal order: HOLD_DATACHECK -> HOLD_SOLVE -> TERMINAL_HOLD_GATE ->
    FORWARD_RESTART_DATACHECK -> FORWARD_RESTART_SOLVE.

    Guarantees enforced here (and re-checked by the backend):
      * no stage leaves NOT_STARTED until every earlier stage is ACCEPTED;
      * a PBS stage can be submitted at most once (duplicate execution
        attempts are refused, never reconciled by resubmission);
      * the two forward stages require an accepted, authenticated hold receipt;
      * COMBINED architecture and COMBINED phase jobs are refused outright:
        the in-process hold gate is not the governing mechanism (Agent 6 /
        ORCH47-A6-01).
    """

    def __init__(self, campaign_id, cycle, configuration=CONFIG_FROZEN_HOLD,
                 stages=STAGE_ORDER):
        if configuration not in STAGED_CONFIGURATIONS:
            raise StagedPhaseError(CAT_UNREGISTERED_STAGE,
                                   "unknown staged configuration %r" % (configuration,))
        for s in stages:
            if s not in STAGE_SPEC:
                raise StagedPhaseError(CAT_UNREGISTERED_STAGE, "unknown stage %r" % (s,))
        self.campaign_id = str(campaign_id)
        self.cycle = int(cycle)
        self.configuration = configuration
        self.stages = tuple(stages)
        self.state = {s: STAGE_STATE_NOT_STARTED for s in self.stages}
        self.attempts = {s: 0 for s in PBS_STAGES}
        self.stage_receipts = {}
        self.hold_acceptance_receipt = None
        self.hold_acceptance_receipt_sha256 = None
        self.pbs_job_ids = {}
        self.history = []
        self._current = self.stages[0]

    # -- introspection -----------------------------------------------------
    def current_stage(self):
        return self._current

    def _predecessors(self, stage):
        return self.stages[:self.stages.index(stage)]

    def predecessors_accepted(self, stage):
        return all(self.state[s] == STAGE_STATE_ACCEPTED for s in self._predecessors(stage))

    def forward_authorized_state(self):
        return (self.hold_acceptance_receipt is not None
                and self.state[STAGE_HOLD_GATE] == STAGE_STATE_ACCEPTED)

    def next_stage(self):
        for s in self.stages:
            if self.state[s] != STAGE_STATE_ACCEPTED:
                return s
        return None

    def to_dict(self):
        return {
            "record": "A5_STAGED_PHASE_STATE_V1",
            "campaign_id": self.campaign_id,
            "cycle": self.cycle,
            "configuration": self.configuration,
            "stages": list(self.stages),
            "state": dict(self.state),
            "attempts": dict(self.attempts),
            "pbs_job_ids": dict(self.pbs_job_ids),
            "stage_receipts": dict(self.stage_receipts),
            "hold_acceptance_receipt_sha256": self.hold_acceptance_receipt_sha256,
            "current_stage": self._current,
            "history": list(self.history),
        }

    # -- transitions -------------------------------------------------------
    def transition(self, stage, new_state, detail=None):
        if stage not in self.state:
            raise StagedPhaseError(CAT_UNREGISTERED_STAGE, "unknown stage %r" % (stage,))
        cur = self.state[stage]
        if (cur, new_state) not in ALLOWED_STAGE_TRANSITIONS:
            raise StagedPhaseError(
                CAT_DUPLICATE_EXECUTION_ATTEMPT,
                "illegal stage transition %s %s -> %s" % (stage, cur, new_state))
        if new_state == STAGE_STATE_PREPARED:
            # preparation is not authorization: a stage may be *prepared* once every
            # predecessor exists as a prepared artifact, but it may never be
            # submitted or accepted before every predecessor is ACCEPTED.
            blocked = [s for s in self._predecessors(stage)
                       if self.state[s] == STAGE_STATE_NOT_STARTED]
            if blocked:
                raise StagedPhaseError(
                    CAT_UNREGISTERED_STAGE,
                    "stage %s cannot leave %s: predecessor stages not prepared %s"
                    % (stage, cur, blocked))
        elif new_state in (STAGE_STATE_SUBMITTED, STAGE_STATE_ACCEPTED):
            if not self.predecessors_accepted(stage):
                missing = [s for s in self._predecessors(stage)
                           if self.state[s] != STAGE_STATE_ACCEPTED]
                raise StagedPhaseError(
                    CAT_UNREGISTERED_STAGE,
                    "stage %s cannot leave %s: predecessors not accepted %s"
                    % (stage, cur, missing))
        if new_state == STAGE_STATE_PREPARED and STAGE_SPEC[stage]["requires_hold_acceptance"]:
            if not self.forward_authorized_state():
                raise StagedPhaseError(
                    CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                    "stage %s requires an ACCEPTED terminal hold receipt" % stage)
        self.state[stage] = new_state
        self.history.append({"stage": stage, "from": cur, "to": new_state,
                             "detail": detail, "at_utc": utc_now()})
        if new_state == STAGE_STATE_ACCEPTED:
            nxt = self.next_stage()
            self._current = nxt if nxt is not None else "CYCLE_COMPLETE"
        return self.state[stage]

    def record_attempt(self, stage):
        """Register a submission attempt; a second attempt is refused outright."""
        if stage not in self.attempts:
            raise StagedPhaseError(CAT_UNREGISTERED_STAGE, "stage %r is not a PBS stage" % (stage,))
        if self.attempts[stage] >= 1:
            raise StagedPhaseError(
                CAT_DUPLICATE_EXECUTION_ATTEMPT,
                "duplicate execution attempt refused for %s (attempts=%d)"
                % (stage, self.attempts[stage]))
        self.attempts[stage] += 1
        return self.attempts[stage]

    def accept_hold_receipt(self, receipt):
        """Bind the authenticated hold-acceptance receipt and accept the gate."""
        if self.state[STAGE_HOLD_GATE] == STAGE_STATE_ACCEPTED:
            raise StagedPhaseError(CAT_DUPLICATE_EXECUTION_ATTEMPT,
                                   "hold acceptance receipt already bound for this cycle")
        if not verify_self_hash(receipt):
            raise StagedPhaseError(CAT_FAILED_HOLD_RECEIPT,
                                   "hold acceptance receipt self-hash invalid")
        self.hold_acceptance_receipt = receipt
        self.hold_acceptance_receipt_sha256 = receipt["receipt_sha256"]
        self.transition(STAGE_HOLD_GATE, STAGE_STATE_ACCEPTED,
                        {"receipt_sha256": receipt["receipt_sha256"]})
        return self.hold_acceptance_receipt_sha256

    def check_receipt_replay(self, receipt_sha256, used_receipt_sha256s=()):
        """A hold receipt is bound to exactly one forward launch (no replay)."""
        used = {str(x).upper() for x in (used_receipt_sha256s or ())}
        if str(receipt_sha256).upper() in used:
            raise StagedPhaseError(CAT_STALE_HOLD_RECEIPT,
                                   "hold acceptance receipt %s was already consumed "
                                   "by a previous forward launch" % receipt_sha256)
        return True


def refuse_combined_architecture(architecture):
    """ORCH47: the combined in-process gate is NOT the governing mechanism."""
    if architecture == ce.HOLD_ARCH_COMBINED:
        raise StagedPhaseError(
            CAT_COMBINED_NOT_GOVERNING,
            "COMBINED_DECK_SINGLE_SOLVE is not the governing staged route: the "
            "UEXTERNALDB interface cannot observe the registered force-continuity "
            "and residual criteria (Agent 6 A6_HOLD_GATE_OBSERVABLE_AVAILABILITY_V1, "
            "ORCH47-A6-01)")
    return True


# ---------------------------------------------------------------------------
# Committed-state snapshot model (IWRITE_SNAPSHOT / IRESTORE_STATE)
# ---------------------------------------------------------------------------
_MASK64 = (1 << 64) - 1


def _to_signed64(v):
    v &= _MASK64
    return v - (1 << 64) if v >= (1 << 63) else v


def imix8_model(h, iv):
    """Python model of the variant's IMIX8: 64-bit xor + rotate-left 13.

    Fortran: ``IX = IEOR(H, IV); IX = IOR(ISHFT(IX,13), ISHFT(IX,-51))``.
    The Fortran standard defines ISHFT as a LOGICAL shift (vacated bits are
    filled with zeros), so the pair is an exact 64-bit rotate-left by 13 --
    which is also what the variant's own comment states ("xor + rotate-left
    13").  Reproduced on the unsigned 64-bit bit pattern.

    NOTE this is a 64-bit non-cryptographic identity/consistency digest written
    by the UEL itself; it is used here to detect corrupted or substituted
    snapshot content, not as a security primitive.
    """
    ix = (int(h) ^ int(iv)) & _MASK64
    left = (ix << 13) & _MASK64
    right = ix >> 51  # logical: ix is already an unsigned 64-bit pattern
    return _to_signed64(left | right)


def _double_bits(value):
    return struct.unpack("<q", struct.pack("<d", float(value)))[0]


def snapshot_v1_digest_model(records_h, d_values, e_frac, e_elas, psi_f, psi_e,
                             etype, cdig, step, increment, nrec):
    """LEGACY v1 digest (superseded C1364CE1 identity only; never accepted).

    Kept for historical provenance of the rejected v1 snapshot contract.
    """
    ih = 0
    ih = imix8_model(ih, 12345)
    ih = imix8_model(ih, int(nrec))
    ih = imix8_model(ih, int(step))
    ih = imix8_model(ih, int(increment))
    for kpt in range(4):
        for i in range(nrec):
            ih = imix8_model(ih, _double_bits(records_h[kpt][i]))
    for i in range(nrec):
        ih = imix8_model(ih, _double_bits(d_values[i]))
    for i in range(nrec):
        ih = imix8_model(ih, _double_bits(e_frac[i]))
        ih = imix8_model(ih, _double_bits(e_elas[i]))
        ih = imix8_model(ih, _double_bits(psi_f[i]))
        ih = imix8_model(ih, _double_bits(psi_e[i]))
    for i in range(nrec):
        ih = imix8_model(ih, int(etype[i]))
        ih = imix8_model(ih, int(cdig[i]))
    return ih


def snapshot_v2_expected_bytes(record_count, marker_bytes):
    """Exact v2 file byte accounting: ``156 + 88*NREC + 22*MRK``."""
    return 156 + 88 * int(record_count) + 22 * int(marker_bytes)


def snapshot_v2_digest_model(records_h, d_values, e_frac, e_elas, psi_f, psi_e,
                             etype, cdig, step, increment, nrec,
                             marker_bytes=4, nphys=None):
    """Recompute the RC-03 v2 accepted-committed-state digest (IWRITE_SNAPSHOT).

    Exact order (v3 source lines 1630-1661 / 2100-2130):
      12346, MAXI, WSTEP, WINC, MRK, NPHYSD,
      H(KPT-major), d, then per-element (E_FRAC, E_ELAS, PSI_F, PSI_E),
      then per-element (ETYPE, CDIG, element identity I=1..NREC).
    """
    if nphys is None:
        nphys = int(nrec)
    ih = 0
    ih = imix8_model(ih, 12346)
    ih = imix8_model(ih, int(nrec))
    ih = imix8_model(ih, int(step))
    ih = imix8_model(ih, int(increment))
    ih = imix8_model(ih, int(marker_bytes))
    ih = imix8_model(ih, int(nphys))
    for kpt in range(4):
        for i in range(nrec):
            ih = imix8_model(ih, _double_bits(records_h[kpt][i]))
    for i in range(nrec):
        ih = imix8_model(ih, _double_bits(d_values[i]))
    for i in range(nrec):
        ih = imix8_model(ih, _double_bits(e_frac[i]))
        ih = imix8_model(ih, _double_bits(e_elas[i]))
        ih = imix8_model(ih, _double_bits(psi_f[i]))
        ih = imix8_model(ih, _double_bits(psi_e[i]))
    for i in range(nrec):
        ih = imix8_model(ih, int(etype[i]))
        ih = imix8_model(ih, int(cdig[i]))
        ih = imix8_model(ih, int(i + 1))
    return ih


def _marker_struct_fmt(marker_bytes):
    if marker_bytes == 4:
        return "<i"
    if marker_bytes == 8:
        return "<q"
    raise ValueError("UNSUPPORTED_RECORD_MARKER_SIZE %r" % (marker_bytes,))


def _unformatted_records(raw, marker_bytes=4):
    """Split a Fortran sequential-unformatted stream into payload records."""
    fmt = _marker_struct_fmt(marker_bytes)
    out = []
    pos = 0
    n = len(raw)
    while pos < n:
        if pos + marker_bytes > n:
            raise ValueError("TRAILING_OR_TRUNCATED_RECORD_MARKER at byte %d" % pos)
        (length,) = struct.unpack(fmt, raw[pos:pos + marker_bytes])
        pos += marker_bytes
        if length < 0 or pos + length > n:
            raise ValueError("INVALID_RECORD_LENGTH %d at byte %d" % (length, pos))
        payload = raw[pos:pos + length]
        pos += length
        if pos + marker_bytes > n:
            raise ValueError("MISSING_TRAILING_RECORD_MARKER at byte %d" % pos)
        (length2,) = struct.unpack(fmt, raw[pos:pos + marker_bytes])
        pos += marker_bytes
        if length2 != length:
            raise ValueError("RECORD_MARKER_MISMATCH %d != %d" % (length2, length))
        out.append(payload)
    return out


def _pack_unformatted_record(payload, marker_bytes):
    fmt = _marker_struct_fmt(marker_bytes)
    return struct.pack(fmt, len(payload)) + payload + struct.pack(fmt, len(payload))


def _pad16(text):
    raw = str(text).encode("ascii", errors="replace")[:16]
    return raw.ljust(16, b" ")


def write_committed_state_snapshot_file(path, step, increment, d_values, h_gp,
                                        e_frac=None, e_elas=None, psi_f=None,
                                        psi_e=None, etype=None, cdig=None,
                                        terminal_time=0.0, step_time=0.0,
                                        hold_job="UNKNOWN", marker_bytes=4,
                                        nphys=None):
    """MODEL of the RC-03 v2 IWRITE_SNAPSHOT (OFFLINE fixtures/verification only).

    Produces the exact sequential-unformatted v2 record layout: header
    (A6CBSTATE_v2, 2, NREC, MAXIDX, STEP, INC, MRK, NPHYSD, T_STEP, T_TOTAL,
    HOLD_JOB), the 9 data records (H, d, E_frac, E_elas, psi_f, psi_e,
    element identity 1..NREC, element-type mask, mesh digest) and the trailer
    (A6CBSTATE_v2END, NREC, DIGEST, NEVAL).  No solver participates; the caller
    must label the fixture as synthetic.
    """
    if marker_bytes not in (4, 8):
        raise ValueError("UNSUPPORTED_RECORD_MARKER_SIZE: %r" % (marker_bytes,))
    nrec = len(d_values)
    if len(h_gp) != 4 or any(len(row) != nrec for row in h_gp):
        raise ValueError("H_RECORD_SHAPE_INVALID")
    if nphys is None:
        nphys = nrec
    nphys = int(nphys)
    e_frac = list([0.0] * nrec if e_frac is None else e_frac)
    e_elas = list([0.0] * nrec if e_elas is None else e_elas)
    psi_f = list([0.0] * nrec if psi_f is None else psi_f)
    psi_e = list([0.0] * nrec if psi_e is None else psi_e)
    etype = list([1] * nrec if etype is None else etype)
    # RC-03: every physical element carries a NON-ZERO mesh digest
    cdig = list([(i + 1) * 101 + 7 for i in range(nrec)] if cdig is None else cdig)
    hold_job = str(hold_job if hold_job is not None else "UNKNOWN")
    ih = snapshot_v2_digest_model(h_gp, d_values, e_frac, e_elas, psi_f, psi_e,
                                  etype, cdig, step, increment, nrec,
                                  marker_bytes=marker_bytes, nphys=nphys)
    header = (_pad16(SNAPSHOT_MAGIC)
              + struct.pack("<7i", SNAPSHOT_VERSION, nrec, nrec, int(step),
                            int(increment), int(marker_bytes), nphys)
              + struct.pack("<dd", float(step_time), float(terminal_time))
              + hold_job.encode("ascii", errors="replace")[:64].ljust(64, b" "))
    recs = [
        header,
        b"".join(struct.pack("<d", float(v)) for kpt in range(4) for v in h_gp[kpt]),
        b"".join(struct.pack("<d", float(v)) for v in d_values),
        b"".join(struct.pack("<d", float(v)) for v in e_frac),
        b"".join(struct.pack("<d", float(v)) for v in e_elas),
        b"".join(struct.pack("<d", float(v)) for v in psi_f),
        b"".join(struct.pack("<d", float(v)) for v in psi_e),
        b"".join(struct.pack("<i", i + 1) for i in range(nrec)),
        b"".join(struct.pack("<i", int(v)) for v in etype),
        b"".join(struct.pack("<q", int(v)) for v in cdig),
        (_pad16(SNAPSHOT_TRAILER_MAGIC)
         + struct.pack("<i", nrec) + struct.pack("<q", ih)
         + struct.pack("<i", nrec)),
    ]
    raw = b"".join(_pack_unformatted_record(p, marker_bytes) for p in recs)
    expected = snapshot_v2_expected_bytes(nrec, marker_bytes)
    if len(raw) != expected:
        raise ValueError("SNAPSHOT_V2_BYTE_ACCOUNTING_INTERNAL: %d != %d"
                         % (len(raw), expected))
    with open(path, "wb") as f:
        f.write(raw)
    return {
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "record_count": nrec,
        "step": int(step),
        "increment": int(increment),
        "digest_hex": "%016X" % (ih & _MASK64),
        "digest_signed": _to_signed64(ih & _MASK64),
        "marker_bytes": int(marker_bytes),
        "hold_job": hold_job,
        "nphys_decl": nphys,
        "step_time": float(step_time),
        "terminal_time": float(terminal_time),
        "snapshot_contract_version": 2,
    }


def _parse_snapshot_v2_with_marker(raw, marker_bytes, path):
    try:
        recs = _unformatted_records(raw, marker_bytes)
    except ValueError as exc:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT, "%s (%s)" % (exc, path))
    if len(recs) != SNAPSHOT_RECORD_COUNT:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot has %d records, expected %d (v2) (%s)"
            % (len(recs), SNAPSHOT_RECORD_COUNT, path))
    if len(recs[0]) != SNAPSHOT_HEADER_PAYLOAD_BYTES:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot v2 header record is %d bytes, expected %d (%s)"
            % (len(recs[0]), SNAPSHOT_HEADER_PAYLOAD_BYTES, path))
    magic = recs[0][:16].decode("ascii", errors="replace").rstrip()
    version, nrec, maxidx, step, increment, mrk, nphys = struct.unpack(
        "<7i", recs[0][16:44])
    t_step, t_total = struct.unpack("<dd", recs[0][44:60])
    hold_job = recs[0][60:124].decode("ascii", errors="replace").rstrip()
    if magic in (SNAPSHOT_V1_MAGIC,):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot magic %r is the SUPERSEDED v1 contract (C1364CE1 identity) "
            "and must not be accepted (%s)" % (magic, path))
    if magic != SNAPSHOT_MAGIC:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot magic %r != %r (%s)" % (magic, SNAPSHOT_MAGIC, path))
    if version != SNAPSHOT_VERSION:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot version %d != %d (%s)" % (version, SNAPSHOT_VERSION, path))
    if nrec < 1:
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "snapshot records no element state (NREC=%d)" % nrec)
    if nrec != maxidx:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot NREC %d != MAXIDX %d (%s)" % (nrec, maxidx, path))
    if mrk != int(marker_bytes):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot marker_bytes %d != measured record marker %d (%s)"
            % (mrk, int(marker_bytes), path))
    if nphys > 0 and nrec != nphys:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot NREC %d != declared nphys %d (%s)" % (nrec, nphys, path))
    if step < 1 or increment < 1:
        raise StagedPhaseError(
            CAT_INVALID_RESTART_INCREMENT,
            "snapshot degenerate step/increment: step=%d inc=%d (%s)"
            % (step, increment, path))
    shapes = [
        (1, 32 * nrec), (2, 8 * nrec), (3, 8 * nrec), (4, 8 * nrec),
        (5, 8 * nrec), (6, 8 * nrec), (7, 4 * nrec), (8, 4 * nrec),
        (9, 8 * nrec), (10, SNAPSHOT_TRAILER_PAYLOAD_BYTES),
    ]
    for idx, expect in shapes:
        if len(recs[idx]) != expect:
            raise StagedPhaseError(
                CAT_CORRUPTED_SNAPSHOT,
                "snapshot record %d is %d bytes, expected %d for NREC=%d (%s)"
                % (idx + 1, len(recs[idx]), expect, nrec, path))
    h_flat = struct.unpack("<%dd" % (4 * nrec), recs[1])
    h_gp = [list(h_flat[k * nrec:(k + 1) * nrec]) for k in range(4)]
    d_values = list(struct.unpack("<%dd" % nrec, recs[2]))
    e_frac = list(struct.unpack("<%dd" % nrec, recs[3]))
    e_elas = list(struct.unpack("<%dd" % nrec, recs[4]))
    psi_f = list(struct.unpack("<%dd" % nrec, recs[5]))
    psi_e = list(struct.unpack("<%dd" % nrec, recs[6]))
    identity = list(struct.unpack("<%di" % nrec, recs[7]))
    etype = list(struct.unpack("<%di" % nrec, recs[8]))
    cdig = list(struct.unpack("<%dq" % nrec, recs[9]))
    trailer_magic = recs[10][:16].decode("ascii", errors="replace").rstrip()
    (maxi2,) = struct.unpack("<i", recs[10][16:20])
    (ih_stored,) = struct.unpack("<q", recs[10][20:28])
    (neval,) = struct.unpack("<i", recs[10][28:32])
    if trailer_magic != SNAPSHOT_TRAILER_MAGIC:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot trailer sentinel %r != %r (%s)"
            % (trailer_magic, SNAPSHOT_TRAILER_MAGIC, path))
    if maxi2 != nrec:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot trailer MAXI %d != NREC %d (%s)" % (maxi2, nrec, path))
    for name, seq in (("H", h_flat), ("d", d_values), ("e_frac", e_frac),
                      ("e_elas", e_elas), ("psi_f", psi_f), ("psi_e", psi_e)):
        for v in seq:
            if math.isnan(v) or math.isinf(v):
                raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                                       "snapshot %s contains a non-finite value" % name)
    for name, seq in (("e_frac", e_frac), ("e_elas", e_elas),
                      ("psi_f", psi_f), ("psi_e", psi_e)):
        for v in seq:
            if v < 0.0 or v > 1.0e100:
                raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                                       "snapshot %s out of domain: %r" % (name, v))
    d_min, d_max = min(d_values), max(d_values)
    if d_min < -1.0e-9 or d_max > 1.0 + 1.0e-9:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot damage out of [0,1]: %r..%r" % (d_min, d_max))
    h_min = min(h_flat)
    if h_min < 0.0:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot history H < 0: %r" % h_min)
    h_max = max(h_flat)
    if h_max > 1.0e100:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot history H > 1e100: %r" % h_max)
    ih = snapshot_v2_digest_model(h_gp, d_values, e_frac, e_elas, psi_f, psi_e,
                                  etype, cdig, step, increment, nrec,
                                  marker_bytes=mrk, nphys=nphys)
    if _to_signed64(ih) != _to_signed64(ih_stored):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot digest mismatch: recomputed %016X != stored %016X"
            % (ih & _MASK64, ih_stored & _MASK64))
    if identity != list(range(1, nrec + 1)):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot element identity record is not 1..NREC (%s)" % path)
    allowed_types = (1, 2, 3, 4, 8, 12)
    bad_types = [t for t in etype if t not in allowed_types]
    if bad_types:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot element type mask out of range: %r (%s)" % (bad_types[:5], path))
    zero_dig = [i + 1 for i, v in enumerate(cdig) if int(v) == 0]
    if zero_dig:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot has unevaluated physical elements (zero mesh digest): "
            "%s (%s)" % (zero_dig[:5], path))
    if int(neval) != nrec:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot trailer NEVAL %d != NREC %d (%s)" % (int(neval), nrec, path))
    expected_bytes = snapshot_v2_expected_bytes(nrec, mrk)
    if len(raw) != expected_bytes:
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot byte accounting mismatch: %d != 156 + 88*%d + 22*%d (%s)"
            % (len(raw), nrec, mrk, path))
    return {
        "ok": True,
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "magic": magic,
        "version": version,
        "record_count": nrec,
        "nphys_decl": nphys,
        "marker_bytes": mrk,
        "hold_job": hold_job,
        "step": step,
        "increment": increment,
        "terminal_time": t_total,
        "step_time": t_step,
        "partial_time": t_step,
        "digest_hex": "%016X" % (ih_stored & _MASK64),
        "digest_signed": _to_signed64(ih_stored & _MASK64),
        "evaluated_elements": int(neval),
        "element_identity_ok": True,
        "damage_range": [d_min, d_max],
        "history_min": h_min,
        "etype_counts": {str(t): etype.count(t) for t in sorted(set(etype))},
        "snapshot_contract_version": 2,
    }


def parse_committed_state_snapshot_file(
        path, expected_record_count=None, expected_marker_bytes=None,
        expected_nphys=None, expected_hold_job=None,
        expected_step=None, expected_increment=None):
    """Fail-closed verification of an RC-03 v2 committed-state snapshot file.

    Implements the IREAD_SNAPSHOT checks: header/trailer sentinels, NREC ==
    MAXIDX == declared nphys, measured record-marker fingerprint, unique
    element identities 1..NREC, element-type masks, non-zero mesh digest for
    every physical element, full-file byte accounting ``156 + 88*NREC + 22*MRK``
    and the 64-bit value digest.  A v1 snapshot (superseded C1364CE1 identity)
    is refused.  Every deviation raises StagedPhaseError with the exact
    fail-closed category.
    """
    if not os.path.isfile(path):
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "committed-state snapshot missing: %s" % path)
    with open(path, "rb") as f:
        raw = f.read()
    if not raw:
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "committed-state snapshot is empty: %s" % path)
    candidates = ((int(expected_marker_bytes),)
                  if expected_marker_bytes is not None else (4, 8))
    parsed = None
    first_err = None
    for mb in candidates:
        try:
            parsed = _parse_snapshot_v2_with_marker(raw, mb, path)
            break
        except StagedPhaseError as exc:
            if first_err is None:
                first_err = exc
    if parsed is None:
        raise first_err if first_err is not None else StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT, "snapshot could not be parsed (%s)" % path)
    if (expected_record_count is not None
            and parsed["record_count"] != int(expected_record_count)):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot record count %d != registered %d"
            % (parsed["record_count"], int(expected_record_count)))
    if expected_nphys is not None and parsed["nphys_decl"] != int(expected_nphys):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot declared nphys %d != expected %d"
            % (parsed["nphys_decl"], int(expected_nphys)))
    if expected_hold_job is not None and parsed["hold_job"] != str(expected_hold_job):
        raise StagedPhaseError(
            CAT_INCORRECT_OLDJOB,
            "snapshot hold_job %r != expected predecessor job %r"
            % (parsed["hold_job"], str(expected_hold_job)))
    if expected_step is not None and parsed["step"] != int(expected_step):
        raise StagedPhaseError(
            CAT_INVALID_RESTART_INCREMENT,
            "snapshot step %d != completed hold step %d"
            % (parsed["step"], int(expected_step)))
    if (expected_increment is not None
            and parsed["increment"] != int(expected_increment)):
        raise StagedPhaseError(
            CAT_INVALID_RESTART_INCREMENT,
            "snapshot increment %d != accepted terminal increment %d"
            % (parsed["increment"], int(expected_increment)))
    return parsed


# ---------------------------------------------------------------------------
# RC-03 hold receipt v2 manifest (publication token) and v2 pair binding
# ---------------------------------------------------------------------------
def _fortran_int_field(value, width):
    return ("%%%dd" % int(width)) % int(value)


def _fortran_es24_16(value):
    return "%24.16E" % float(value)


def _fortran_i20_i8(value):
    return "%20d" % _to_signed64(int(value) & _MASK64)


def ihash_str_model(h, text):
    """Python model of IHASH_STR: mix the significant (non-trailing-blank) chars."""
    n = len(text)
    while n > 0 and text[n - 1] == " ":
        n -= 1
    for k in range(n):
        h = imix8_model(h, ord(text[k]))
    return h


def build_hold_receipt_v2_lines(hold_job, nrec, nphys_decl, step, increment,
                                step_time, total_time, file_bytes, marker_bytes,
                                digest_int, directory, snapshot_path,
                                wrote_at_lop=6):
    """Exact ASCII lines of cb_hold_receipt_v2.manifest (IWRITE_RECEIPT)."""
    lines = [
        HOLD_RECEIPT_V2_MAGIC,
        "snapshot=%s" % SNAPSHOT_FILENAME,
        "hold_job=%s" % str(hold_job),
        "nrec=" + _fortran_int_field(nrec, 12),
        "nphys_decl=" + _fortran_int_field(nphys_decl, 12),
        "step=" + _fortran_int_field(step, 12),
        "inc=" + _fortran_int_field(increment, 12),
        "step_time=" + _fortran_es24_16(step_time),
        "total_time=" + _fortran_es24_16(total_time),
        "file_bytes=" + _fortran_int_field(file_bytes, 12),
        "marker_bytes=" + _fortran_int_field(marker_bytes, 12),
        "digest=" + _fortran_i20_i8(digest_int),
        "dir=%s" % str(directory),
        "snapshot_path=%s" % str(snapshot_path),
        "wrote_at_lop=" + _fortran_int_field(wrote_at_lop, 12),
    ]
    ih = 0
    for line in lines:
        ih = ihash_str_model(ih, line)
    lines.append("manifest_digest=" + _fortran_i20_i8(ih))
    lines.append(HOLD_RECEIPT_V2_END)
    return lines, ih


def write_hold_receipt_v2_manifest(path, snapshot_info, directory=None,
                                   snapshot_path=None, wrote_at_lop=6):
    """MODEL of the RC-03 v2 receipt manifest (OFFLINE fixtures only)."""
    snapshot_path = (os.path.abspath(snapshot_path) if snapshot_path is not None
                     else os.path.abspath(snapshot_info["path"]))
    directory = (directory if directory is not None
                 else os.path.dirname(os.path.abspath(snapshot_path)))
    digest_int = int(str(snapshot_info["digest_hex"]), 16)
    lines, ih = build_hold_receipt_v2_lines(
        hold_job=snapshot_info.get("hold_job", "UNKNOWN"),
        nrec=snapshot_info["record_count"],
        nphys_decl=snapshot_info.get("nphys_decl", snapshot_info["record_count"]),
        step=snapshot_info["step"],
        increment=snapshot_info["increment"],
        step_time=snapshot_info.get("step_time", 0.0),
        total_time=snapshot_info.get(
            "terminal_time", snapshot_info.get("total_time", 0.0)),
        file_bytes=snapshot_info["bytes"],
        marker_bytes=snapshot_info.get("marker_bytes", 4),
        digest_int=digest_int,
        directory=directory,
        snapshot_path=snapshot_path,
        wrote_at_lop=wrote_at_lop,
    )
    raw = ("\n".join(lines) + "\n").encode("ascii")
    with open(path, "wb") as f:
        f.write(raw)
    return {
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "manifest_digest_hex": "%016X" % (ih & _MASK64),
        "manifest_digest_signed": _to_signed64(ih & _MASK64),
        "hold_job": snapshot_info.get("hold_job", "UNKNOWN"),
        "nrec": int(snapshot_info["record_count"]),
        "step": int(snapshot_info["step"]),
        "increment": int(snapshot_info["increment"]),
        "wrote_at_lop": int(wrote_at_lop),
        "finalised": True,
        "lines": lines,
    }


def _receipt_v2_fail(detail, path):
    raise StagedPhaseError(
        CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
        "%s (%s)" % (detail, path))


def parse_hold_receipt_v2_manifest_file(path):
    """Fail-closed parse/authentication of cb_hold_receipt_v2.manifest.

    Mirrors IREAD_RECEIPT: exact positional lines, magic ``A6HOLD_RECEIPT v2``,
    snapshot filename, hold_job, nrec, nphys_decl, step, inc, step_time,
    total_time, file_bytes, marker_bytes, digest, dir, snapshot_path,
    wrote_at_lop, self-digested ``manifest_digest`` and the final
    ``ENDOFRECEIPT`` sentinel.  A torn or unfinalised receipt is refused.
    """
    if not os.path.isfile(path):
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "hold receipt v2 manifest missing: %s" % path)
    with open(path, "rb") as f:
        raw = f.read()
    if not raw:
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "hold receipt v2 manifest is empty: %s" % path)
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise StagedPhaseError(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
                               "receipt manifest is not ASCII: %s (%s)" % (exc, path))
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    lines = [l.rstrip("\r").rstrip(" ") for l in lines]
    if len(lines) < HOLD_RECEIPT_V2_LINE_COUNT:
        _receipt_v2_fail(
            "receipt manifest truncated (%d lines, expected %d); not finalised"
            % (len(lines), HOLD_RECEIPT_V2_LINE_COUNT), path)
    if lines[-1] != HOLD_RECEIPT_V2_END:
        _receipt_v2_fail(
            "receipt is not finalised: last line %r != %r"
            % (lines[-1], HOLD_RECEIPT_V2_END), path)
    if len(lines) != HOLD_RECEIPT_V2_LINE_COUNT:
        _receipt_v2_fail(
            "receipt manifest has %d lines, expected %d (trailing data after "
            "ENDOFRECEIPT is refused)" % (len(lines), HOLD_RECEIPT_V2_LINE_COUNT), path)
    if lines[0] != HOLD_RECEIPT_V2_MAGIC:
        _receipt_v2_fail(
            "receipt magic %r != %r" % (lines[0], HOLD_RECEIPT_V2_MAGIC), path)
    if not lines[1].startswith("snapshot="):
        _receipt_v2_fail("line 2 must start with 'snapshot='", path)
    if lines[1][9:].strip() != SNAPSHOT_FILENAME:
        _receipt_v2_fail(
            "receipt snapshot=%r != %r" % (lines[1][9:].strip(), SNAPSHOT_FILENAME), path)
    if not lines[2].startswith("hold_job="):
        _receipt_v2_fail("line 3 must start with 'hold_job='", path)
    hold_job = lines[2][9:].strip()
    if not hold_job:
        _receipt_v2_fail("receipt hold_job is empty", path)

    def int_field(idx, prefix):
        if not lines[idx].startswith(prefix):
            _receipt_v2_fail("line %d must start with %r" % (idx + 1, prefix), path)
        body = lines[idx][len(prefix):].strip()
        try:
            return int(body)
        except ValueError:
            _receipt_v2_fail(
                "receipt field %r=%r is not an integer" % (prefix, body), path)

    def float_field(idx, prefix):
        if not lines[idx].startswith(prefix):
            _receipt_v2_fail("line %d must start with %r" % (idx + 1, prefix), path)
        body = lines[idx][len(prefix):].strip()
        try:
            return float(body)
        except ValueError:
            _receipt_v2_fail(
                "receipt field %r=%r is not a number" % (prefix, body), path)

    nrec = int_field(3, "nrec=")
    nphys_decl = int_field(4, "nphys_decl=")
    step = int_field(5, "step=")
    increment = int_field(6, "inc=")
    step_time = float_field(7, "step_time=")
    total_time = float_field(8, "total_time=")
    file_bytes = int_field(9, "file_bytes=")
    marker_bytes = int_field(10, "marker_bytes=")
    digest_signed = int_field(11, "digest=")
    if not lines[12].startswith("dir="):
        _receipt_v2_fail("line 13 must start with 'dir='", path)
    directory = lines[12][4:].strip()
    if not lines[13].startswith("snapshot_path="):
        _receipt_v2_fail("line 14 must start with 'snapshot_path='", path)
    snapshot_path = lines[13][14:].strip()
    wrote_at_lop = int_field(14, "wrote_at_lop=")
    if not lines[15].startswith("manifest_digest="):
        _receipt_v2_fail("line 16 must start with 'manifest_digest='", path)
    body = lines[15][16:].strip()
    try:
        manifest_digest_signed = int(body)
    except ValueError:
        _receipt_v2_fail("receipt manifest_digest %r is not an integer" % body, path)
    ih = 0
    for line in lines[:15]:
        ih = ihash_str_model(ih, line)
    ih_signed = _to_signed64(ih & _MASK64)
    if ih_signed != manifest_digest_signed:
        _receipt_v2_fail(
            "receipt self-digest mismatch: recomputed %d != declared %d"
            % (ih_signed, manifest_digest_signed), path)
    for nm, v in (("step_time", step_time), ("total_time", total_time)):
        if math.isnan(v) or math.isinf(v):
            _receipt_v2_fail("receipt %s is not finite" % nm, path)
    return {
        "ok": True,
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "magic": lines[0],
        "snapshot_filename": SNAPSHOT_FILENAME,
        "hold_job": hold_job,
        "nrec": nrec,
        "nphys_decl": nphys_decl,
        "step": step,
        "increment": increment,
        "step_time": step_time,
        "total_time": total_time,
        "file_bytes": file_bytes,
        "marker_bytes": marker_bytes,
        "digest_hex": "%016X" % (digest_signed & _MASK64),
        "digest_signed": digest_signed,
        "dir": directory,
        "snapshot_path": snapshot_path,
        "wrote_at_lop": wrote_at_lop,
        "manifest_digest_hex": "%016X" % (manifest_digest_signed & _MASK64),
        "manifest_digest_signed": manifest_digest_signed,
        "finalised": True,
    }


def _norm_contract_path(value):
    text = str(value or "").replace("\\", "/")
    while "//" in text:
        text = text.replace("//", "/")
    return os.path.normcase(text)


def _same_contract_path(a, b):
    return _norm_contract_path(a) == _norm_contract_path(b)


def validate_snapshot_v2_pair(snapshot, receipt, expected_hold_job=None,
                              expected_dir=None, expected_snapshot_path=None):
    """Cross-check the v2 payload against the finalised receipt manifest."""
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(snapshot, dict) or not snapshot.get("ok"):
        add(CAT_MISSING_COMMITTED_HISTORY, "snapshot v2 payload not parsed")
        return issues
    if not isinstance(receipt, dict) or not receipt.get("ok"):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST, "receipt v2 manifest not parsed")
        return issues
    if not receipt.get("finalised"):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt v2 manifest is not finalised (no ENDOFRECEIPT token)")
    if receipt["hold_job"] != snapshot["hold_job"]:
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt hold_job %r != snapshot hold_job %r"
            % (receipt["hold_job"], snapshot["hold_job"]))
    if int(receipt["nrec"]) != int(snapshot["record_count"]):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt nrec %d != snapshot NREC %d"
            % (receipt["nrec"], snapshot["record_count"]))
    if int(receipt["nphys_decl"]) != int(snapshot["nphys_decl"]):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt nphys_decl %d != snapshot nphys %d"
            % (receipt["nphys_decl"], snapshot["nphys_decl"]))
    if int(receipt["nrec"]) != int(receipt["nphys_decl"]):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt nrec %d != nphys_decl %d"
            % (receipt["nrec"], receipt["nphys_decl"]))
    if int(receipt["step"]) != int(snapshot["step"]):
        add(CAT_INVALID_RESTART_INCREMENT,
            "receipt step %d != snapshot step %d" % (receipt["step"], snapshot["step"]))
    if int(receipt["step"]) != 1:
        add(CAT_INVALID_RESTART_INCREMENT,
            "receipt step %d must be the completed hold step 1" % receipt["step"])
    if int(receipt["increment"]) != int(snapshot["increment"]):
        add(CAT_INVALID_RESTART_INCREMENT,
            "receipt inc %d != snapshot inc %d"
            % (receipt["increment"], snapshot["increment"]))
    tol = 1.0e-12 * max(1.0, abs(float(snapshot["step_time"])))
    if abs(float(receipt["step_time"]) - float(snapshot["step_time"])) > tol:
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt step_time %r != snapshot step_time %r"
            % (receipt["step_time"], snapshot["step_time"]))
    tol = 1.0e-12 * max(1.0, abs(float(snapshot["terminal_time"])))
    if abs(float(receipt["total_time"]) - float(snapshot["terminal_time"])) > tol:
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt total_time %r != snapshot total_time %r"
            % (receipt["total_time"], snapshot["terminal_time"]))
    if int(receipt["file_bytes"]) != int(snapshot["bytes"]):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt file_bytes %d != on-disk snapshot size %d"
            % (receipt["file_bytes"], snapshot["bytes"]))
    if int(receipt["marker_bytes"]) != int(snapshot["marker_bytes"]):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt marker_bytes %d != snapshot marker %d"
            % (receipt["marker_bytes"], snapshot["marker_bytes"]))
    if str(receipt["digest_hex"]).upper() != str(snapshot["digest_hex"]).upper():
        add(CAT_CORRUPTED_SNAPSHOT,
            "receipt digest %s != snapshot value digest %s"
            % (receipt["digest_hex"], snapshot["digest_hex"]))
    if expected_hold_job is not None and receipt["hold_job"] != str(expected_hold_job):
        add(CAT_INCORRECT_OLDJOB,
            "receipt hold_job %r != expected predecessor job %r"
            % (receipt["hold_job"], str(expected_hold_job)))
    if expected_dir is not None and not _same_contract_path(receipt["dir"], expected_dir):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt dir %r != resolved predecessor directory %r"
            % (receipt["dir"], expected_dir))
    if (expected_snapshot_path is not None
            and not _same_contract_path(receipt["snapshot_path"], expected_snapshot_path)):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "receipt snapshot_path %r != resolved snapshot path %r"
            % (receipt["snapshot_path"], expected_snapshot_path))
    return issues


def snapshot_v2_identity_from_files(snapshot_path, receipt_manifest_path=None,
                                    expected_record_count=None,
                                    expected_nphys=None,
                                    expected_marker_bytes=None,
                                    expected_hold_job=None,
                                    expected_step=None,
                                    expected_increment=None,
                                    expected_dir=None,
                                    expected_snapshot_sha256=None,
                                    expected_hold_receipt_manifest_sha256=None):
    """Verify the v2 snapshot + receipt-manifest publication pair and bind BOTH
    external sha256 values (RC-03 publication contract, ORCH48-A6-06).

    The payload is verified (header/trailer/digest/coverage/byte accounting),
    the receipt is verified (finalised, self-digested, ENDOFRECEIPT-terminated)
    and cross-checked against the payload and the actually resolved paths.  The
    controller MUST additionally record and re-verify both external sha256
    values; passing them as ``expected_*`` binds them fail-closed here.
    """
    snap_abs = os.path.abspath(snapshot_path)
    receipt_path = receipt_manifest_path or os.path.join(
        os.path.dirname(snap_abs), HOLD_RECEIPT_V2_FILENAME)
    snapshot = parse_committed_state_snapshot_file(
        snap_abs,
        expected_record_count=expected_record_count,
        expected_marker_bytes=expected_marker_bytes,
        expected_nphys=expected_nphys,
        expected_hold_job=expected_hold_job,
        expected_step=expected_step,
        expected_increment=expected_increment)
    receipt = parse_hold_receipt_v2_manifest_file(receipt_path)
    issues = validate_snapshot_v2_pair(
        snapshot, receipt, expected_hold_job=expected_hold_job,
        expected_dir=(expected_dir if expected_dir is not None
                      else os.path.dirname(snap_abs)),
        expected_snapshot_path=snap_abs)
    if issues:
        raise StagedPhaseError(issues[0]["category"], issues[0]["detail"])
    identity = {
        "ok": True,
        "magic": snapshot["magic"],
        "version": snapshot["version"],
        "snapshot_contract_version": 2,
        "record_count": snapshot["record_count"],
        "nphys_decl": snapshot["nphys_decl"],
        "marker_bytes": snapshot["marker_bytes"],
        "hold_job": snapshot["hold_job"],
        "step": snapshot["step"],
        "increment": snapshot["increment"],
        "step_time": snapshot["step_time"],
        "terminal_time": snapshot["terminal_time"],
        "digest_hex": snapshot["digest_hex"],
        "file_sha256": snapshot["sha256"],
        "snapshot_sha256": snapshot["sha256"],
        "hold_receipt_manifest_sha256": receipt["sha256"],
        "receipt_manifest_digest_hex": receipt["manifest_digest_hex"],
        "receipt_manifest_path": os.path.abspath(receipt_path),
        "snapshot_path": snap_abs,
        "receipt_dir": receipt["dir"],
        "value_bounds": {
            "d_min": snapshot["damage_range"][0],
            "d_max": snapshot["damage_range"][1],
            "h_min": snapshot["history_min"],
        },
        "source": "parsed_from_verified_snapshot_v2_pair",
    }
    bind_issues = validate_snapshot_v2_binding(
        identity,
        expected_snapshot_sha256=expected_snapshot_sha256,
        expected_hold_receipt_manifest_sha256=expected_hold_receipt_manifest_sha256)
    if bind_issues:
        raise StagedPhaseError(bind_issues[0]["category"],
                               bind_issues[0]["detail"])
    return identity


def validate_snapshot_v2_binding(identity, expected_snapshot_sha256=None,
                                 expected_hold_receipt_manifest_sha256=None,
                                 expected_hold_job=None):
    """Controller binding of BOTH external sha256 values (ORCH48-A6-06).

    The publication contract is token-based (no rename primitive in F77), so
    the controller must record and re-verify the external sha256 of
    ``cb_committed_state_v2.bin`` AND of ``cb_hold_receipt_v2.manifest``.
    """
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(identity, dict) or not identity:
        add(CAT_MISSING_COMMITTED_HISTORY, "snapshot v2 identity missing")
        return issues
    snap_sha = identity.get("file_sha256") or identity.get("snapshot_sha256")
    rcpt_sha = identity.get("hold_receipt_manifest_sha256")
    if not valid_sha(snap_sha):
        add(CAT_CORRUPTED_SNAPSHOT, "snapshot external sha256 missing or malformed")
    if not valid_sha(rcpt_sha):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "hold receipt manifest external sha256 missing or malformed")
    if (valid_sha(snap_sha) and valid_sha(identity.get("snapshot_sha256"))
            and str(identity.get("snapshot_sha256")).upper() != str(snap_sha).upper()):
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot_sha256 and file_sha256 disagree")
    if (expected_snapshot_sha256 is not None and valid_sha(snap_sha)
            and str(snap_sha).upper() != str(expected_snapshot_sha256).upper()):
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot external sha256 %s != controller-pinned %s"
            % (snap_sha, expected_snapshot_sha256))
    if (expected_hold_receipt_manifest_sha256 is not None and valid_sha(rcpt_sha)
            and str(rcpt_sha).upper()
            != str(expected_hold_receipt_manifest_sha256).upper()):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "hold receipt manifest external sha256 %s != controller-pinned %s"
            % (rcpt_sha, expected_hold_receipt_manifest_sha256))
    if (expected_hold_job is not None
            and str(identity.get("hold_job", "")) != str(expected_hold_job)):
        add(CAT_INCORRECT_OLDJOB,
            "snapshot hold_job %r != expected predecessor job %r"
            % (identity.get("hold_job"), str(expected_hold_job)))
    return issues


# ---------------------------------------------------------------------------
# RC-03 execution mode descriptor (cb_exec_mode_v2.txt) contract
# ---------------------------------------------------------------------------
def stage_exec_mode(stage):
    """Required RC-03 mode for a stage: FRESH (S1/S2), RESTART (S3/S4)."""
    if stage not in STAGE_SPEC:
        raise StagedPhaseError(CAT_UNREGISTERED_STAGE, "unknown stage %r" % (stage,))
    return STAGE_EXEC_MODE.get(stage)


def _plausible_abs_path(value):
    s = str(value or "")
    if not s:
        return False
    if s.startswith("/") or s.startswith("\\\\") or s.startswith("\\"):
        return True
    return bool(re.match(r"^[A-Za-z]:[\\/]", s))


def parse_exec_mode_descriptor_text(text, source="<cb_exec_mode_v2.txt>"):
    """Parse and authenticate the positional ASCII mode descriptor (IAUTH_MODE).

    Positional lines (exact order):
      1  A6EXECMODE v2
      2  mode=FRESH | RESTART
      3  job=<job name>
      4  pred=<predecessor job name> | NONE
      5  nphys=<physical element count>
      6  pred_dir=SAME | NONE | <absolute predecessor directory>
    Any missing, malformed or contradictory descriptor raises StagedPhaseError
    (CAT_MODE_DESCRIPTOR_MALFORMED / CAT_MODE_DESCRIPTOR_CONTRADICTORY).
    """
    if not isinstance(text, str):
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_MALFORMED,
                               "mode descriptor is not text (%s)" % source)
    raw_lines = text.split("\n")
    if raw_lines and raw_lines[-1] == "":
        raw_lines = raw_lines[:-1]
    lines = [l.rstrip("\r") for l in raw_lines]
    if not lines:
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_MALFORMED,
                               "mode descriptor is empty (%s)" % source)
    if len(lines) > 6 and any(l.strip() for l in lines[6:]):
        raise StagedPhaseError(
            CAT_MODE_DESCRIPTOR_MALFORMED,
            "mode descriptor has unexpected trailing content after line 6 (%s)" % source)
    lines = lines[:6]
    if len(lines) < 6:
        raise StagedPhaseError(
            CAT_MODE_DESCRIPTOR_MALFORMED,
            "mode descriptor has %d line(s), expected 6 positional lines (%s)"
            % (len(lines), source))

    def malformed(detail):
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_MALFORMED,
                               "%s (%s)" % (detail, source))

    if lines[0].rstrip() != MODE_DESCRIPTOR_MAGIC:
        malformed("line 1 %r != %r" % (lines[0], MODE_DESCRIPTOR_MAGIC))
    if not lines[1].startswith("mode="):
        malformed("line 2 must start with 'mode='")
    mode = lines[1][5:].strip()
    if mode not in EXEC_MODES:
        malformed("mode %r is not FRESH|RESTART" % (mode,))
    if not lines[2].startswith("job="):
        malformed("line 3 must start with 'job='")
    job = lines[2][4:].strip()
    if not job:
        malformed("job= is empty")
    if not lines[3].startswith("pred="):
        malformed("line 4 must start with 'pred='")
    pred = lines[3][5:].strip()
    if not lines[4].startswith("nphys="):
        malformed("line 5 must start with 'nphys='")
    try:
        nphys = int(lines[4][6:].strip())
    except (TypeError, ValueError):
        malformed("nphys= %r is not an integer" % (lines[4][6:].strip(),))
    if nphys < 1:
        malformed("nphys=%d must be >= 1" % nphys)
    if not lines[5].startswith("pred_dir="):
        malformed("line 6 must start with 'pred_dir='")
    pred_dir = lines[5][9:].strip()
    # IAUTH_MODE mutual-exclusion invariants (RC03-A):
    if mode == EXEC_MODE_FRESH:
        if pred != MODE_DESCRIPTOR_NONE:
            raise StagedPhaseError(
                CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "mode=FRESH requires pred=NONE, got %r (%s)" % (pred, source))
        if pred_dir != MODE_DESCRIPTOR_NONE:
            raise StagedPhaseError(
                CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "mode=FRESH requires pred_dir=NONE, got %r (%s)" % (pred_dir, source))
    else:
        if pred in ("", MODE_DESCRIPTOR_NONE):
            raise StagedPhaseError(
                CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "mode=RESTART requires pred=<stage-2 hold job name>, got %r (%s)"
                % (pred, source))
        if not pred_dir or pred_dir == MODE_DESCRIPTOR_NONE:
            raise StagedPhaseError(
                CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "mode=RESTART requires pred_dir=SAME or an absolute path, got %r (%s)"
                % (pred_dir, source))
        if (pred_dir != MODE_DESCRIPTOR_PRED_DIR_SAME
                and not _plausible_abs_path(pred_dir)):
            raise StagedPhaseError(
                CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "mode=RESTART pred_dir=%r must be SAME or an absolute path (%s)"
                % (pred_dir, source))
    return {
        "magic": MODE_DESCRIPTOR_MAGIC,
        "mode": mode,
        "job": job,
        "pred": pred,
        "nphys": nphys,
        "pred_dir": pred_dir,
        "source": source,
    }


def read_exec_mode_descriptor_file(path):
    """Read and authenticate cb_exec_mode_v2.txt; missing => fail closed."""
    if not path or not os.path.isfile(path):
        raise StagedPhaseError(
            CAT_MODE_DESCRIPTOR_MISSING,
            "%s missing at %r: the lifecycle is unauthenticated and no UEL "
            "evaluation may occur" % (MODE_DESCRIPTOR_FILENAME, path))
    with open(path, "rb") as f:
        raw = f.read()
    if not raw:
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_MALFORMED,
                               "mode descriptor is empty: %s" % path)
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as exc:
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_MALFORMED,
                               "mode descriptor is not ASCII: %s (%s)" % (exc, path))
    parsed = parse_exec_mode_descriptor_text(text, source=path)
    parsed["path"] = os.path.abspath(path)
    parsed["sha256"] = hashlib.sha256(raw).hexdigest().upper()
    parsed["bytes"] = len(raw)
    return parsed


def build_exec_mode_descriptor_text(mode, job_name, pred=MODE_DESCRIPTOR_NONE,
                                    nphys=REGISTERED_PHYSICAL_ELEMENT_COUNT,
                                    pred_dir=MODE_DESCRIPTOR_NONE):
    """Exact positional ASCII descriptor content written by the controller."""
    if mode not in EXEC_MODES:
        raise StagedPhaseError(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                               "mode %r is not FRESH|RESTART" % (mode,))
    lines = [
        MODE_DESCRIPTOR_MAGIC,
        "mode=%s" % mode,
        "job=%s" % str(job_name),
        "pred=%s" % str(pred),
        "nphys=%d" % int(nphys),
        "pred_dir=%s" % str(pred_dir),
    ]
    text = "\n".join(lines) + "\n"
    parse_exec_mode_descriptor_text(text, source="<generated>")
    return text


def write_exec_mode_descriptor_file(path, mode, job_name,
                                    pred=MODE_DESCRIPTOR_NONE,
                                    nphys=REGISTERED_PHYSICAL_ELEMENT_COUNT,
                                    pred_dir=MODE_DESCRIPTOR_NONE):
    """Write a mode descriptor (controller staging model; offline only)."""
    text = build_exec_mode_descriptor_text(
        mode=mode, job_name=job_name, pred=pred, nphys=nphys, pred_dir=pred_dir)
    raw = text.encode("ascii")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
    info = parse_exec_mode_descriptor_text(text, source=path)
    info.update({
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "text": text,
    })
    return info


def validate_exec_mode_descriptor_text(text, stage=None, expected_job=None,
                                       expected_pred=None, expected_pred_dir=None,
                                       expected_nphys=None, expected_mode=None):
    """Fail-closed validation of a descriptor against a stage contract.

    Returns a list of {category, detail}; never raises for descriptor content.
    """
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    try:
        parsed = parse_exec_mode_descriptor_text(text)
    except StagedPhaseError as exc:
        return [{"category": exc.category, "detail": exc.detail}]
    return _validate_descriptor_fields(parsed, issues, add, stage, expected_job,
                                       expected_pred, expected_pred_dir,
                                       expected_nphys, expected_mode)


def validate_exec_mode_descriptor_file(path, stage=None, expected_job=None,
                                       expected_pred=None, expected_pred_dir=None,
                                       expected_nphys=None, expected_mode=None):
    """Fail-closed validation of cb_exec_mode_v2.txt on disk."""
    try:
        parsed = read_exec_mode_descriptor_file(path)
    except StagedPhaseError as exc:
        return [{"category": exc.category, "detail": exc.detail}]
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    return _validate_descriptor_fields(parsed, issues, add, stage, expected_job,
                                       expected_pred, expected_pred_dir,
                                       expected_nphys, expected_mode)


def _validate_descriptor_fields(parsed, issues, add, stage, expected_job,
                                expected_pred, expected_pred_dir,
                                expected_nphys, expected_mode):
    if stage is not None:
        if stage not in STAGE_SPEC:
            add(CAT_UNREGISTERED_STAGE, "unknown stage %r" % (stage,))
        else:
            want_mode = stage_exec_mode(stage)
            if want_mode is not None and parsed["mode"] != want_mode:
                add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                    "stage %s requires mode=%s but the descriptor declares mode=%s"
                    % (stage, want_mode, parsed["mode"]))
    if expected_mode is not None and parsed["mode"] != expected_mode:
        add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
            "descriptor mode=%s != required mode=%s"
            % (parsed["mode"], expected_mode))
    if expected_job is not None and parsed["job"] != str(expected_job):
        add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
            "descriptor job=%r != registered job %r"
            % (parsed["job"], str(expected_job)))
    if expected_pred is not None and parsed["pred"] != str(expected_pred):
        add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
            "descriptor pred=%r != expected predecessor %r"
            % (parsed["pred"], str(expected_pred)))
    if expected_pred_dir is not None and parsed["pred_dir"] != str(expected_pred_dir):
        add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
            "descriptor pred_dir=%r != expected %r"
            % (parsed["pred_dir"], str(expected_pred_dir)))
    if expected_nphys is not None and int(parsed["nphys"]) != int(expected_nphys):
        add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
            "descriptor nphys=%d != registered physical element count %d"
            % (int(parsed["nphys"]), int(expected_nphys)))
    return issues


# ---------------------------------------------------------------------------
# Experimental identity classification / explicit versioned supersession
# ---------------------------------------------------------------------------
def classify_experimental_identity(sha256):
    """Classify an experimental UEL identity sha256 (never infer)."""
    s = str(sha256 or "").strip().upper()
    if not valid_sha(s):
        return "MALFORMED_IDENTITY"
    if s == EXPERIMENTAL_RESTART_UEL_SHA256:
        return "CURRENT_EXPERIMENTAL_RC03_V3"
    if s in SUPERSEDED_EXPERIMENTAL_IDENTITIES:
        return "SUPERSEDED_HISTORY_MUST_NOT_RUN"
    if s == FROZEN_UEL_SHA256:
        return "FROZEN_PRODUCTION_NOT_ADMISSIBLE_EXPERIMENTAL_ROUTE"
    return "UNREGISTERED_CHANGED_IDENTITY_REQUIRES_VERSIONED_SUPERSESSION"


def require_current_experimental_identity(sha256, source_path=None):
    """Fail closed unless ``sha256`` is the CURRENT RC-03 experimental identity.

    * superseded C1364CE1 => CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY (must-not-run)
    * frozen CE8D5EDC     => CAT_MISMATCHED_EXPERIMENTAL_UEL (wrong route)
    * changed/unknown     => CAT_UNSUPERSEDED_IDENTITY_CHANGE (an explicit
      versioned supersession record is required; changed bytes are never
      silently accepted)
    """
    cls = classify_experimental_identity(sha256)
    where = (" at %s" % source_path) if source_path else ""
    if cls == "CURRENT_EXPERIMENTAL_RC03_V3":
        return True
    if cls == "SUPERSEDED_HISTORY_MUST_NOT_RUN":
        raise StagedPhaseError(
            CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
            "experimental UEL identity %s%s is the SUPERSEDED C1364CE1 source "
            "(must-not-run); it is superseded by the RC-03 identity %s -- "
            "explicit versioned supersession required"
            % (sha256, where, EXPERIMENTAL_RESTART_UEL_SHA256))
    if cls == "FROZEN_PRODUCTION_NOT_ADMISSIBLE_EXPERIMENTAL_ROUTE":
        raise StagedPhaseError(
            CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "frozen production UEL %s%s is not admissible on the experimental "
            "restart route" % (sha256, where))
    if cls == "MALFORMED_IDENTITY":
        raise StagedPhaseError(CAT_MISMATCHED_EXPERIMENTAL_UEL,
                               "experimental UEL identity %r is malformed%s"
                               % (sha256, where))
    raise StagedPhaseError(
        CAT_UNSUPERSEDED_IDENTITY_CHANGE,
        "experimental UEL identity %s%s is not the registered RC-03 identity %s: "
        "changed source bytes require an EXPLICIT VERSIONED SUPERSESSION record "
        "(never silently accepted)" % (sha256, where, EXPERIMENTAL_RESTART_UEL_SHA256))


# ---------------------------------------------------------------------------
# RC-03 v3 stage manifest package verification (pinned shas; no silent drift)
# ---------------------------------------------------------------------------
def _file_sha_and_size(path):
    with open(path, "rb") as f:
        raw = f.read()
    return hashlib.sha256(raw).hexdigest().upper(), len(raw)


def verify_rc03_stage_manifest_package(repo_root):
    """Verify the four A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1 manifests + index.

    Every stage manifest sha256/bytes, the index sha256, the freeze-record
    sha256, the source-diff sha256 and (when present) the registered Agent 1
    C07 deck sha256 are pinned.  Any byte change raises
    StagedPhaseError(CAT_MANIFEST_PIN_MISMATCH) and requires an explicit
    versioned supersession record; changed bytes are never silently accepted.
    """
    root = os.path.abspath(repo_root)

    def mismatch(detail):
        raise StagedPhaseError(
            CAT_MANIFEST_PIN_MISMATCH,
            "%s: an explicit versioned supersession record is required; changed "
            "bytes are never silently accepted" % detail)

    def pinned_file(rel, expected_sha, expected_bytes=None, label=None):
        path = os.path.join(root, rel.replace("/", os.sep))
        if not os.path.isfile(path):
            mismatch("%s missing at %s" % (label or rel, path))
        sha, size = _file_sha_and_size(path)
        if sha != str(expected_sha).upper():
            mismatch("%s sha256 %s != pinned %s" % (label or rel, sha, expected_sha))
        if expected_bytes is not None and size != int(expected_bytes):
            mismatch("%s size %d != pinned %d" % (label or rel, size, int(expected_bytes)))
        return path, sha, size

    pinned_file(RC03_FREEZE_RECORD_REL, RC03_FREEZE_RECORD_SHA256,
                label="Agent 6 RC-03 freeze record V3")
    pinned_file(RC03_SOURCE_DIFF_REL, RC03_SOURCE_DIFF_SHA256,
                label="Agent 6 RC-03 v3 source diff")
    deck_path = os.path.join(root, RC03_REGISTERED_C07_DECK_REL.replace("/", os.sep))
    deck_sha = None
    if os.path.isfile(deck_path):
        deck_sha, _size = _file_sha_and_size(deck_path)
        if deck_sha != RC03_REGISTERED_C07_DECK_SHA256:
            mismatch(
                "Agent 1 C07 source deck sha256 %s != registered %s"
                % (deck_sha, RC03_REGISTERED_C07_DECK_SHA256))
    index_path, index_sha, _index_size = pinned_file(
        RC03_STAGE_MANIFEST_INDEX_REL, RC03_STAGE_MANIFEST_INDEX_SHA256,
        RC03_STAGE_MANIFEST_INDEX_BYTES, label="V3 stage manifest index")
    try:
        with open(index_path, "r", encoding="utf-8") as f:
            index = json.load(f)
    except Exception as exc:
        mismatch("V3 manifest index is not readable JSON: %s" % exc)
    if index.get("package_id") != "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1":
        mismatch("V3 manifest index package_id %r" % (index.get("package_id"),))
    exp = index.get("experimental_identity") or {}
    if str(exp.get("sha256", "")).upper() != EXPERIMENTAL_RESTART_UEL_SHA256:
        mismatch("V3 manifest index experimental identity %s != %s"
                 % (exp.get("sha256"), EXPERIMENTAL_RESTART_UEL_SHA256))
    sup = index.get("superseded_experimental_identity") or {}
    if str(sup.get("sha256", "")).upper() != SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256:
        mismatch("V3 manifest index superseded identity %s != %s"
                 % (sup.get("sha256"), SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256))
    idx_by_stage = {}
    for entry in index.get("manifests") or []:
        try:
            idx_by_stage[int(entry["stage"])] = entry
        except Exception:
            mismatch("V3 manifest index has a malformed manifests entry")
    verified_stages = []
    for pin in RC03_STAGE_MANIFEST_PINS:
        rel = RC03_STAGE_MANIFESTS_REL_DIR + "/" + pin["file"]
        mpath, msha, msize = pinned_file(rel, pin["sha256"], pin["bytes"],
                                         label="stage %d manifest" % pin["agent6_stage"])
        try:
            with open(mpath, "r", encoding="utf-8") as f:
                manifest = json.load(f)
        except Exception as exc:
            mismatch("stage %d manifest is not readable JSON: %s"
                     % (pin["agent6_stage"], exc))
        if manifest.get("stage") != pin["agent6_stage"]:
            mismatch("stage manifest declares stage %r != pinned %d"
                     % (manifest.get("stage"), pin["agent6_stage"]))
        if manifest.get("stage_kind") != pin["stage_kind"]:
            mismatch("stage %d kind %r != pinned %r"
                     % (pin["agent6_stage"], manifest.get("stage_kind"),
                        pin["stage_kind"]))
        if manifest.get("job_name") != pin["job_name"]:
            mismatch("stage %d job_name %r != pinned %r"
                     % (pin["agent6_stage"], manifest.get("job_name"), pin["job_name"]))
        mi = manifest.get("experimental_identity") or {}
        if str(mi.get("sha256", "")).upper() != EXPERIMENTAL_RESTART_UEL_SHA256:
            mismatch("stage %d manifest experimental identity %s != %s"
                     % (pin["agent6_stage"], mi.get("sha256"),
                        EXPERIMENTAL_RESTART_UEL_SHA256))
        auth = manifest.get("authorization") or {}
        if auth.get("production_uel_replacement_authorized") is not False:
            mismatch("stage %d manifest must not authorize production UEL replacement"
                     % pin["agent6_stage"])
        if auth.get("new_pbs_launches_authorized") != 0:
            mismatch("stage %d manifest authorizes PBS launches" % pin["agent6_stage"])
        zr = manifest.get("zero_retries") or {}
        if zr.get("automatic_retries") != 0:
            mismatch("stage %d manifest automatic_retries != 0" % pin["agent6_stage"])
        res = manifest.get("resources") or {}
        if res.get("ncpus") != 1 or res.get("memory_gb_max") != 16:
            mismatch("stage %d manifest resources != 1 CPU / 16 GB" % pin["agent6_stage"])
        if res.get("walltime") != pin["walltime"]:
            mismatch("stage %d manifest walltime %r != pinned %r"
                     % (pin["agent6_stage"], res.get("walltime"), pin["walltime"]))
        emc = manifest.get("execution_mode_contract") or {}
        if "cb_exec_mode_v2.txt" not in str(emc.get("descriptor_file", "")):
            mismatch("stage %d manifest does not declare cb_exec_mode_v2.txt"
                     % pin["agent6_stage"])
        if list(emc.get("required_content") or []) != list(pin["required_descriptor_lines"]):
            mismatch("stage %d manifest required mode-descriptor content %r != pinned %r"
                     % (pin["agent6_stage"], emc.get("required_content"),
                        pin["required_descriptor_lines"]))
        if pin["agent6_stage"] == 2:
            inv = json.dumps(manifest.get("restart_file_inventory") or {})
            for needle in (SNAPSHOT_FILENAME, HOLD_RECEIPT_V2_FILENAME):
                if needle not in inv:
                    mismatch("stage 2 manifest restart_file_inventory does not name %s"
                             % needle)
        entry = idx_by_stage.get(pin["agent6_stage"])
        if not entry:
            mismatch("V3 manifest index does not list stage %d" % pin["agent6_stage"])
        if (entry.get("file") != pin["file"]
                or str(entry.get("sha256", "")).upper() != pin["sha256"]
                or int(entry.get("bytes", -1)) != int(pin["bytes"])
                or str(entry.get("uel_sha256", "")).upper()
                != EXPERIMENTAL_RESTART_UEL_SHA256):
            mismatch("V3 manifest index entry for stage %d disagrees with the "
                     "pinned manifest" % pin["agent6_stage"])
        verified_stages.append({
            "agent6_stage": pin["agent6_stage"],
            "stage": pin["stage"],
            "file": pin["file"],
            "sha256": msha,
            "bytes": msize,
            "job_name": pin["job_name"],
            "mode": pin["mode"],
            "pred": pin["pred"],
            "walltime": pin["walltime"],
            "uel_sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
        })
    return {
        "record": "A5_RC03_V3_MANIFEST_PACKAGE_VERIFICATION_V1",
        "verified": True,
        "package_id": "A6_QUAL_V1_STAGE_MANIFESTS_V3_ALT_A1",
        "index_sha256": index_sha,
        "index_bytes": RC03_STAGE_MANIFEST_INDEX_BYTES,
        "freeze_record_sha256": RC03_FREEZE_RECORD_SHA256,
        "source_diff_sha256": RC03_SOURCE_DIFF_SHA256,
        "c07_deck_sha256": deck_sha,
        "registered_c07_deck_sha256": RC03_REGISTERED_C07_DECK_SHA256,
        "experimental_uel_sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
        "superseded_experimental_uel_sha256":
            SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
        "frozen_production_uel_sha256": FROZEN_UEL_SHA256,
        "stages": verified_stages,
        "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
        "production_uel_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
        "superseded_packages": [dict(x) for x in SUPERSEDED_STAGE_MANIFEST_PACKAGES],
    }


# ---------------------------------------------------------------------------
# Restart link / increment checks
# ---------------------------------------------------------------------------
MANDATORY_RESTART_FILES = ("res", "mdl", "stt", "prt")


def validate_restart_linkage(linkage, hold_solve_pbs_job_id=None,
                             hold_datacheck_pbs_job_id=None,
                             hold_acceptance_receipt_sha256=None,
                             expected_oldjob=None,
                             expected_oldjob_job_name=None):
    """Fail-closed oldjob / restart-linkage validation (ORCH47-A6-06)."""
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(linkage, dict) or not linkage:
        add(CAT_INCORRECT_OLDJOB, "restart linkage missing")
        return issues
    oldjob = linkage.get("oldjob_pbs_job_id")
    if not isinstance(oldjob, str) or not oldjob.strip() or oldjob.strip().upper() == "UNKNOWN":
        add(CAT_INCORRECT_OLDJOB, "oldjob_pbs_job_id missing or UNKNOWN")
        oldjob = None
    expected = expected_oldjob or hold_solve_pbs_job_id
    if oldjob is not None:
        if not expected:
            add(CAT_INCORRECT_OLDJOB,
                "no authenticated hold SOLVE job identity to bind oldjob against")
        elif str(oldjob) != str(expected):
            add(CAT_INCORRECT_OLDJOB,
                "oldjob %s != accepted hold SOLVE job %s" % (oldjob, expected))
        if hold_datacheck_pbs_job_id and str(oldjob) == str(hold_datacheck_pbs_job_id):
            add(CAT_INCORRECT_OLDJOB,
                "oldjob points at the hold DATACHECK job, which writes no restart files")
    for key in ("predecessor_receipt_sha256", "hold_acceptance_receipt_sha256"):
        if not valid_sha(linkage.get(key)):
            add(CAT_INCORRECT_OLDJOB, "restart linkage %s missing or malformed" % key)
    if (hold_acceptance_receipt_sha256 and valid_sha(linkage.get("hold_acceptance_receipt_sha256"))
            and str(linkage["hold_acceptance_receipt_sha256"]).upper()
            != str(hold_acceptance_receipt_sha256).upper()):
        add(CAT_INCORRECT_OLDJOB,
            "restart linkage hold_acceptance_receipt_sha256 does not match the "
            "accepted hold receipt")
    files = linkage.get("restart_files")
    if not isinstance(files, dict) or not files:
        add(CAT_MISSING_COMMITTED_HISTORY,
            "restart file set (res/mdl/stt/prt) not authenticated in the linkage")
    else:
        for ext in MANDATORY_RESTART_FILES:
            entry = files.get(ext)
            sha = entry.get("sha256") if isinstance(entry, dict) else entry
            if not valid_sha(sha):
                add(CAT_MISSING_COMMITTED_HISTORY,
                    "restart file .%s hash missing or malformed" % ext)
    # Agent 6 A6-C07-RC-04: the committed-state snapshot is NOT part of the
    # Abaqus restart file set, so its identity must be pinned in the linkage
    # (same working directory or byte-identical staged copy).
    snap_sha = linkage.get("snapshot_file_sha256")
    if snap_sha is None:
        add(CAT_MISSING_COMMITTED_HISTORY,
            "committed-state snapshot sha256 is not pinned in the restart linkage "
            "(A6-C07-RC-04)")
    elif not valid_sha(snap_sha):
        add(CAT_CORRUPTED_SNAPSHOT, "restart linkage snapshot_file_sha256 malformed")
    # RC-03 v2: the publication-token manifest external sha256 must also be bound.
    if "hold_receipt_manifest_sha256" in linkage:
        if not valid_sha(linkage.get("hold_receipt_manifest_sha256")):
            add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
                "restart linkage hold_receipt_manifest_sha256 malformed")
    if "mode_descriptor_sha256" in linkage:
        if not valid_sha(linkage.get("mode_descriptor_sha256")):
            add(CAT_MODE_DESCRIPTOR_MALFORMED,
                "restart linkage mode_descriptor_sha256 malformed")
    # RC-03-H: the descriptor supplies the expected oldjob NAME (pred=).
    if expected_oldjob_job_name is not None:
        got_name = linkage.get("oldjob_job_name")
        if not isinstance(got_name, str) or not got_name.strip():
            add(CAT_INCORRECT_OLDJOB,
                "restart linkage oldjob_job_name missing (descriptor pred= binding)")
        elif str(got_name) != str(expected_oldjob_job_name):
            add(CAT_INCORRECT_OLDJOB,
                "linkage oldjob_job_name %r != descriptor pred= %r"
                % (got_name, str(expected_oldjob_job_name)))
    return issues


def validate_restart_increment(hold_terminal_step, hold_terminal_increment,
                               restart_read_step, forward_step_inc_max=None,
                               snapshot_step=None, snapshot_increment=None,
                               observed_first_forward_increment=None):
    """Fail-closed restart increment / step identity validation (ORCH47-A6-03/06)."""
    issues = []

    def add(detail):
        issues.append({"category": CAT_INVALID_RESTART_INCREMENT, "detail": detail})

    for name, v in (("hold_terminal_step", hold_terminal_step),
                    ("hold_terminal_increment", hold_terminal_increment),
                    ("restart_read_step", restart_read_step)):
        if not _is_int(v):
            add("%s must be an integer, got %r" % (name, v))
    if issues:
        return issues
    if hold_terminal_step < 1:
        add("hold terminal step must be >= 1, got %d" % hold_terminal_step)
    if hold_terminal_increment < 1:
        add("hold terminal increment must be >= 1, got %d" % hold_terminal_increment)
    if restart_read_step < 1:
        add("*RESTART, READ, STEP=%d is invalid (must be >= 1)" % restart_read_step)
    elif restart_read_step != hold_terminal_step:
        add("*RESTART, READ, STEP=%d does not select the completed hold step %d"
            % (restart_read_step, hold_terminal_step))
    if snapshot_step is not None and snapshot_step != hold_terminal_step:
        add("snapshot step %r != hold terminal step %d"
            % (snapshot_step, hold_terminal_step))
    if snapshot_increment is not None and snapshot_increment != hold_terminal_increment:
        add("snapshot increment %r != hold terminal increment %d"
            % (snapshot_increment, hold_terminal_increment))
    if forward_step_inc_max is not None:
        if not _is_int(forward_step_inc_max):
            add("forward step INC=%r is not an integer" % (forward_step_inc_max,))
        elif forward_step_inc_max < hold_terminal_increment + 1:
            add("forward step INC=%d cannot reach the first new increment %d"
                % (forward_step_inc_max, hold_terminal_increment + 1))
    if observed_first_forward_increment is not None:
        if not _is_int(observed_first_forward_increment):
            add("observed first forward increment %r is not an integer"
                % (observed_first_forward_increment,))
        elif observed_first_forward_increment != hold_terminal_increment + 1:
            add("first forward increment %d != hold terminal increment + 1 (%d)"
                % (observed_first_forward_increment, hold_terminal_increment + 1))
    return issues


# ---------------------------------------------------------------------------
# Committed-state snapshot identity validation (receipt-level)
# ---------------------------------------------------------------------------
_SNAPSHOT_REQUIRED_FIELDS = ("magic", "version", "record_count", "step",
                             "increment", "digest_hex", "producer_uel_sha256",
                             "file_sha256", "terminal_time",
                             # RC-03 v2 publication contract: BOTH external sha256
                             # values and the publication-token binding fields.
                             "hold_receipt_manifest_sha256", "marker_bytes",
                             "hold_job")


def validate_restart_snapshot(snapshot, hold_uel_sha256=None,
                              expected_record_count=REGISTERED_COMMITTED_RECORD_COUNT,
                              expected_step=1, expected_increment=None,
                              restart_compatibility=None,
                              allow_offline_fixture=False,
                              expected_snapshot_sha256=None,
                              expected_hold_receipt_manifest_sha256=None):
    """Validate the committed-state snapshot identity carried by a hold receipt.

    RC-03 v2 publication contract: only the CURRENT RC-03 hardened experimental
    identity writes ``cb_committed_state_v2.bin`` + ``cb_hold_receipt_v2.manifest``
    (IWRITE_SNAPSHOT / IWRITE_RECEIPT).  A v1 snapshot belongs to the SUPERSEDED
    C1364CE1 identity and is refused; the frozen production UEL has no snapshot
    writer, so a receipt claiming a frozen-UEL snapshot is rejected
    (ORCH47-A6-05) rather than repaired from trial proxies.  Both external
    sha256 values are required and may be pinned by the controller.
    """
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(snapshot, dict) or not snapshot:
        add(CAT_MISSING_COMMITTED_HISTORY,
            "no accepted committed-state snapshot identity in the hold receipt")
        return issues
    missing = [k for k in _SNAPSHOT_REQUIRED_FIELDS if snapshot.get(k) in (None, "")]
    if missing:
        add(CAT_MISSING_COMMITTED_HISTORY,
            "snapshot identity incomplete, missing fields: %s" % sorted(missing))
        return issues
    if snapshot["magic"] == SNAPSHOT_V1_MAGIC or snapshot["version"] == SNAPSHOT_V1_VERSION:
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot v1 (magic %r version %r) belongs to the SUPERSEDED C1364CE1 "
            "identity and must not be accepted; RC-03 requires the v2 contract"
            % (snapshot.get("magic"), snapshot.get("version")))
    if snapshot["magic"] != SNAPSHOT_MAGIC:
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot magic %r != %r" % (snapshot["magic"], SNAPSHOT_MAGIC))
    if snapshot["version"] != SNAPSHOT_VERSION:
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot version %r != %d" % (snapshot["version"], SNAPSHOT_VERSION))
    # --- RC-03 v2 publication contract: both external sha256 values bound ---
    if not valid_sha(snapshot.get("hold_receipt_manifest_sha256")):
        add(CAT_INVALID_SNAPSHOT_RECEIPT_MANIFEST,
            "snapshot hold_receipt_manifest_sha256 missing or malformed: the "
            "controller must bind the sha256 of cb_hold_receipt_v2.manifest")
    if not isinstance(snapshot.get("marker_bytes"), int) or isinstance(
            snapshot.get("marker_bytes"), bool) or snapshot["marker_bytes"] not in (4, 8):
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot marker_bytes %r is not a measured 4/8-byte record marker"
            % (snapshot.get("marker_bytes"),))
    if not isinstance(snapshot.get("hold_job"), str) or not snapshot["hold_job"].strip():
        add(CAT_INCORRECT_OLDJOB,
            "snapshot hold_job missing: the receipt oldjob binding is not "
            "authenticated")
    if snapshot.get("nphys_decl") is not None:
        if not _is_int(snapshot["nphys_decl"]) or snapshot["nphys_decl"] < 1:
            add(CAT_CORRUPTED_SNAPSHOT,
                "snapshot nphys_decl %r is not a positive integer"
                % (snapshot["nphys_decl"],))
        elif _is_int(snapshot.get("record_count")) and int(
                snapshot["nphys_decl"]) != int(snapshot["record_count"]):
            add(CAT_CORRUPTED_SNAPSHOT,
                "snapshot declared nphys %r != record_count %r"
                % (snapshot["nphys_decl"], snapshot["record_count"]))
    bind_issues = validate_snapshot_v2_binding(
        snapshot,
        expected_snapshot_sha256=expected_snapshot_sha256,
        expected_hold_receipt_manifest_sha256=expected_hold_receipt_manifest_sha256,
        expected_hold_job=snapshot.get("expected_hold_job"))
    for bi in bind_issues:
        if bi["detail"] not in [i["detail"] for i in issues]:
            issues.append(bi)
    rc = snapshot["record_count"]
    if not _is_int(rc):
        add(CAT_CORRUPTED_SNAPSHOT, "snapshot record_count is not an integer")
    elif rc < 1:
        add(CAT_MISSING_COMMITTED_HISTORY,
            "snapshot records no element state (record_count=%d)" % rc)
    elif expected_record_count is not None and rc != int(expected_record_count):
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot record count %d != registered %d" % (rc, int(expected_record_count)))
    if not re.match(r"^[0-9A-Fa-f]{16}$", str(snapshot["digest_hex"])):
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot digest_hex %r is not a 16-hex-digit INTEGER*8 digest"
            % (snapshot["digest_hex"],))
    if not valid_sha(snapshot["file_sha256"]):
        add(CAT_CORRUPTED_SNAPSHOT, "snapshot file_sha256 malformed")
    step = snapshot["step"]
    inc = snapshot["increment"]
    if expected_step is not None and step != expected_step:
        add(CAT_INVALID_RESTART_INCREMENT,
            "snapshot step %r != completed hold step %r" % (step, expected_step))
    if expected_increment is not None and inc != expected_increment:
        add(CAT_INVALID_RESTART_INCREMENT,
            "snapshot increment %r != accepted terminal increment %r"
            % (inc, expected_increment))
    if not _is_int(inc) or inc < 1:
        add(CAT_INVALID_RESTART_INCREMENT,
            "snapshot increment %r is not a positive integer" % (inc,))
    producer = _sha_or_none(snapshot["producer_uel_sha256"])
    if producer is None:
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL, "snapshot producer UEL hash is malformed")
    elif producer in SUPERSEDED_EXPERIMENTAL_IDENTITIES:
        add(CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
            "snapshot producer %s is the SUPERSEDED C1364CE1 identity; its v1 "
            "snapshot contract must not be accepted (current RC-03 identity is %s)"
            % (producer, EXPERIMENTAL_RESTART_UEL_SHA256))
    elif producer not in SNAPSHOT_CAPABLE_UFEL_IDENTITIES:
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "snapshot producer %s is not a registered snapshot-capable identity "
            "(only %s: IWRITE_SNAPSHOT exists solely in the RC-03 experimental "
            "identity, frozen CE8D5EDC has no snapshot writer)"
            % (producer, EXPERIMENTAL_RESTART_UEL_SHA256))
    elif hold_uel_sha256 and producer != str(hold_uel_sha256).upper():
        ok, why = _compatibility_established(
            restart_compatibility, producer, str(hold_uel_sha256).upper(),
            allow_offline_fixture=allow_offline_fixture)
        if not ok:
            add(CAT_RESTART_COMPATIBILITY_UNESTABLISHED,
                "explicit compatibility boundary: hold UEL %s vs snapshot producer "
                "%s; %s" % (hold_uel_sha256, producer, why))
    bounds = snapshot.get("value_bounds")
    if isinstance(bounds, dict):
        for k, lo, hi in (("d_min", 0.0, 1.0), ("d_max", 0.0, 1.0)):
            if k in bounds:
                v = bounds[k]
                if not isinstance(v, (int, float)) or math.isnan(v) or math.isinf(v):
                    add(CAT_CORRUPTED_SNAPSHOT, "snapshot %s is not finite" % k)
                elif v < lo - 1e-9 or v > hi + 1e-9:
                    add(CAT_CORRUPTED_SNAPSHOT,
                        "snapshot %s=%r outside [%g,%g]" % (k, v, lo, hi))
        if "h_min" in bounds:
            v = bounds["h_min"]
            if not isinstance(v, (int, float)) or math.isnan(v) or math.isinf(v) or v < 0:
                add(CAT_CORRUPTED_SNAPSHOT, "snapshot history minimum %r invalid" % (v,))
    return issues


def _compatibility_established(record, producer_sha, hold_sha, allow_offline_fixture=False):
    """ORCH47-A6-05: compatibility must be ESTABLISHED by evidence, not inferred."""
    if not isinstance(record, dict) or not record:
        return False, ("no restart-compatibility record; the frozen-UEL hold cannot "
                       "produce the snapshot the RC-03 experimental identity requires "
                       "(BLOCKING per ORCH47-A6-05)")
    if record.get("status") != "ESTABLISHED":
        return False, ("restart compatibility status is %r, not ESTABLISHED"
                       % (record.get("status"),))
    if str(record.get("hold_uel_sha256", "")).upper() != hold_sha:
        return False, "compatibility record names a different hold UEL identity"
    if str(record.get("snapshot_producer_uel_sha256", "")).upper() != producer_sha:
        return False, "compatibility record names a different snapshot producer"
    if not valid_sha(record.get("evidence_sha256")):
        return False, "compatibility record carries no authenticated evidence hash"
    if record.get("inferred_from_unchanged_constitutive_equations") is True:
        return False, "compatibility may not be inferred from unchanged constitutive equations"
    ev = record.get("evidence_class", EVIDENCE_CLASS_OFFLINE_FIXTURE)
    if ev != EVIDENCE_CLASS_PRODUCTION and not allow_offline_fixture:
        return False, "compatibility evidence class %r is not production evidence" % (ev,)
    return True, "established"


# ---------------------------------------------------------------------------
# Hold acceptance receipt
# ---------------------------------------------------------------------------
HOLD_RECEIPT_REQUIRED_FIELDS = (
    "record", "campaign_id", "cycle", "hold_stage", "hold_pbs_job_id",
    "hold_manifest_sha256", "hold_input_sha256", "hold_uel_sha256",
    "hold_evidence_sha256", "hold_donor_state_sha256", "hold_receiver_state_sha256",
    "hold_terminal_step", "hold_terminal_increment", "gate_status", "forward_input_sha256",
    "issued_at_utc", "evidence_class", "restart_snapshot", "receipt_sha256",
)


def build_hold_acceptance_receipt(campaign_id, cycle, hold_stage, hold_pbs_job_id,
                                  hold_manifest_sha256, hold_input_sha256,
                                  hold_uel_sha256, hold_evidence_sha256,
                                  hold_donor_state_sha256, hold_receiver_state_sha256,
                                  hold_terminal_step, hold_terminal_increment,
                                  forward_input_sha256, gate_status, gate_issues,
                                  restart_snapshot, evidence_class, boundary_labels,
                                  restart_compatibility=None, issued_at_utc=None,
                                  hold_terminal_time=None, extra=None):
    """Build a self-hashed hold-acceptance receipt (never written by callers)."""
    rec = {
        "record": RECORD_HOLD_ACCEPTANCE,
        "campaign_id": str(campaign_id),
        "cycle": int(cycle),
        "hold_stage": hold_stage,
        "hold_pbs_job_id": str(hold_pbs_job_id),
        "hold_manifest_sha256": str(hold_manifest_sha256).upper(),
        "hold_input_sha256": str(hold_input_sha256).upper(),
        "hold_uel_sha256": str(hold_uel_sha256).upper(),
        "hold_evidence_sha256": str(hold_evidence_sha256).upper(),
        "hold_donor_state_sha256": str(hold_donor_state_sha256).upper(),
        "hold_receiver_state_sha256": str(hold_receiver_state_sha256).upper(),
        "hold_terminal_step": hold_terminal_step,
        "hold_terminal_increment": hold_terminal_increment,
        "hold_terminal_time": hold_terminal_time,
        "forward_input_sha256": str(forward_input_sha256).upper(),
        "gate_status": gate_status,
        "gate_issues": list(gate_issues or []),
        "restart_snapshot": restart_snapshot,
        "restart_compatibility": restart_compatibility,
        "evidence_class": evidence_class,
        "boundary_labels": dict(boundary_labels or {}),
        "synthetic_predecessor": False,
        "issued_at_utc": issued_at_utc or utc_now(),
        "production_uel_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
        "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
        "snapshot_contract_version": SNAPSHOT_VERSION,
    }
    if extra:
        rec.update(extra)
    return finalize(rec)


def validate_hold_acceptance_receipt(receipt, campaign_id=None, cycle=None,
                                     hold_pbs_job_id=None,
                                     forward_input_sha256=None,
                                     max_age_s=DEFAULT_HOLD_RECEIPT_MAX_AGE_S,
                                     now_utc=None,
                                     superseded_receipt_sha256s=(),
                                     expected_record_count=REGISTERED_COMMITTED_RECORD_COUNT,
                                     allow_offline_fixture=False,
                                     require_snapshot=True,
                                     expected_hold_uel_sha256=FROZEN_UEL_SHA256,
                                     expected_snapshot_sha256=None,
                                     expected_hold_receipt_manifest_sha256=None):
    """Fail-closed validation of the hold-acceptance predecessor evidence.

    Rejects (ORCH47-A5-04): malformed, failed, synthetic, incomplete, stale,
    mismatched, replayed and superseded receipts; and any receipt whose
    committed-state snapshot identity is missing, corrupted or produced by a
    non-snapshot-capable UEL identity.
    """
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(receipt, dict) or not receipt:
        add(CAT_FAILED_HOLD_RECEIPT, "hold acceptance receipt missing or malformed")
        return issues
    if receipt.get("record") != RECORD_HOLD_ACCEPTANCE:
        add(CAT_FAILED_HOLD_RECEIPT,
            "receipt record identity %r != %r" % (receipt.get("record"), RECORD_HOLD_ACCEPTANCE))
    if not verify_self_hash(receipt):
        add(CAT_FAILED_HOLD_RECEIPT, "hold acceptance receipt self-hash invalid (tampered)")
    missing = [k for k in HOLD_RECEIPT_REQUIRED_FIELDS if k not in receipt]
    if missing:
        add(CAT_FAILED_HOLD_RECEIPT, "receipt incomplete, missing fields: %s" % sorted(missing))
        return issues
    # --- synthetic / evidence class --------------------------------------
    if receipt.get("synthetic_predecessor") is True:
        add(CAT_FAILED_HOLD_RECEIPT,
            "synthetic predecessor evidence is rejected (ORCH47-A5-04)")
    ev = receipt.get("evidence_class")
    if ev != EVIDENCE_CLASS_PRODUCTION:
        if not allow_offline_fixture:
            add(CAT_FAILED_HOLD_RECEIPT,
                "receipt evidence_class %r is not production evidence "
                "(offline bounded fixtures are never authoritative)" % (ev,))
    # --- gate outcome ----------------------------------------------------
    if receipt.get("gate_status") != "PASS":
        add(CAT_FAILED_HOLD_RECEIPT,
            "hold gate status is %r, not PASS" % (receipt.get("gate_status"),))
    if receipt.get("gate_issues"):
        n = len(receipt.get("gate_issues") or [])
        add(CAT_FAILED_HOLD_RECEIPT, "hold gate reports %d unresolved issue(s)" % n)
    if receipt.get("hold_accepted") is False:
        add(CAT_FAILED_HOLD_RECEIPT, "hold_accepted is false")
    if receipt.get("physical_release_authorized") is not False:
        add(CAT_FAILED_HOLD_RECEIPT,
            "hold receipt must keep physical_release_authorized=false")
    if receipt.get("production_uel_replacement_authorized") is not False:
        add(CAT_FAILED_HOLD_RECEIPT,
            "hold receipt must keep production_uel_replacement_authorized=false")
    # --- identity bindings ------------------------------------------------
    if campaign_id is not None and str(receipt.get("campaign_id")) != str(campaign_id):
        add(CAT_STALE_HOLD_RECEIPT,
            "receipt campaign_id %r != %r" % (receipt.get("campaign_id"), campaign_id))
    if cycle is not None and receipt.get("cycle") != int(cycle):
        add(CAT_STALE_HOLD_RECEIPT,
            "receipt cycle %r != current cycle %r (receipt from another cycle)"
            % (receipt.get("cycle"), cycle))
    if hold_pbs_job_id is not None and str(receipt.get("hold_pbs_job_id")) != str(hold_pbs_job_id):
        add(CAT_STALE_HOLD_RECEIPT,
            "receipt hold job %r != hold SOLVE job %r"
            % (receipt.get("hold_pbs_job_id"), hold_pbs_job_id))
    for key in ("hold_manifest_sha256", "hold_input_sha256", "hold_uel_sha256",
                "hold_evidence_sha256", "hold_donor_state_sha256",
                "hold_receiver_state_sha256", "forward_input_sha256"):
        if not valid_sha(receipt.get(key)):
            add(CAT_FAILED_HOLD_RECEIPT, "receipt %s missing or malformed" % key)
    expected_hold_uel = str(expected_hold_uel_sha256).upper()
    if str(receipt.get("hold_uel_sha256", "")).upper() != expected_hold_uel:
        add(CAT_FAILED_HOLD_RECEIPT,
            "hold receipt UEL identity %s is not the %s identity required for the "
            "hold stage" % (receipt.get("hold_uel_sha256"), expected_hold_uel))
    if str(receipt.get("hold_uel_sha256", "")).upper() == FROZEN_UEL_SHA256 and \
            expected_hold_uel != FROZEN_UEL_SHA256:
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "frozen CE8D5EDC hold receipt under an experimental-hold configuration")
    if str(receipt.get("hold_uel_sha256", "")).upper() in SUPERSEDED_EXPERIMENTAL_IDENTITIES:
        add(CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
            "hold receipt names the SUPERSEDED C1364CE1 identity (%s); it must "
            "not run" % receipt.get("hold_uel_sha256"))
    if (valid_sha(receipt.get("hold_donor_state_sha256"))
            and valid_sha(receipt.get("hold_receiver_state_sha256"))
            and str(receipt["hold_donor_state_sha256"]).upper()
            == str(receipt["hold_receiver_state_sha256"]).upper()):
        add(CAT_FAILED_HOLD_RECEIPT, "hold donor and receiver state identities must differ")
    if (forward_input_sha256 is not None and valid_sha(receipt.get("forward_input_sha256"))
            and str(receipt["forward_input_sha256"]).upper() != str(forward_input_sha256).upper()):
        add(CAT_STALE_HOLD_RECEIPT,
            "receipt is bound to forward input %s, not %s"
            % (receipt["forward_input_sha256"], forward_input_sha256))
    # --- staleness --------------------------------------------------------
    try:
        issued = parse_utc(receipt.get("issued_at_utc"))
    except ValueError as exc:
        add(CAT_STALE_HOLD_RECEIPT, "receipt issued_at_utc unusable: %s" % exc)
    else:
        now = parse_utc(now_utc) if now_utc else None
        now = now if now is not None else calendar.timegm(time.gmtime())
        age = now - issued
        if max_age_s is not None and age > float(max_age_s):
            add(CAT_STALE_HOLD_RECEIPT,
                "receipt is stale: age %ds > max %ds" % (age, int(max_age_s)))
        if age < -300:
            add(CAT_STALE_HOLD_RECEIPT,
                "receipt is issued in the future (age %ds)" % age)
    if valid_sha(receipt.get("receipt_sha256")):
        used = {str(x).upper() for x in (superseded_receipt_sha256s or ())}
        if str(receipt["receipt_sha256"]).upper() in used:
            add(CAT_STALE_HOLD_RECEIPT,
                "receipt %s was superseded or already consumed (replay rejected)"
                % receipt["receipt_sha256"])
    # --- terminal increment identity --------------------------------------
    for key in ("hold_terminal_step", "hold_terminal_increment"):
        if not _is_int(receipt.get(key)):
            add(CAT_INVALID_RESTART_INCREMENT,
                "receipt %s must be an integer, got %r" % (key, receipt.get(key)))
    if _is_int(receipt.get("hold_terminal_step")) and receipt["hold_terminal_step"] < 1:
        add(CAT_INVALID_RESTART_INCREMENT,
            "receipt hold_terminal_step %r < 1" % (receipt["hold_terminal_step"],))
    if _is_int(receipt.get("hold_terminal_increment")) and receipt["hold_terminal_increment"] < 1:
        add(CAT_INVALID_RESTART_INCREMENT,
            "receipt hold_terminal_increment %r < 1" % (receipt["hold_terminal_increment"],))
    # --- committed-state snapshot identity --------------------------------
    if require_snapshot:
        snap = receipt.get("restart_snapshot")
        expected_job = receipt.get("hold_expected_job_name")
        if isinstance(snap, dict) and expected_job:
            snap = dict(snap)
            snap.setdefault("expected_hold_job", expected_job)
        issues.extend(validate_restart_snapshot(
            snap,
            hold_uel_sha256=receipt.get("hold_uel_sha256"),
            expected_record_count=expected_record_count,
            expected_step=receipt.get("hold_terminal_step"),
            expected_increment=receipt.get("hold_terminal_increment"),
            restart_compatibility=receipt.get("restart_compatibility"),
            allow_offline_fixture=allow_offline_fixture,
            expected_snapshot_sha256=expected_snapshot_sha256,
            expected_hold_receipt_manifest_sha256=expected_hold_receipt_manifest_sha256))
    return issues


# ---------------------------------------------------------------------------
# Forward stage authorization
# ---------------------------------------------------------------------------
def build_forward_authorization(receipt, forward_stage, forward_input_sha256,
                                forward_step_inc_max, restart_read_step,
                                evidence_class, boundary_labels, issued_at_utc=None,
                                extra=None, mode_descriptor_sha256=None):
    """Self-hashed authorization binding the hold receipt to ONE forward stage.

    RC-03 v3: also records the sha256 of the stage mode descriptor
    (``cb_exec_mode_v2.txt``, mode=RESTART) when supplied.  The authorization
    never authorizes physical release (``physical_release_authorized`` is
    always False).
    """
    if forward_stage not in (STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE):
        raise StagedPhaseError(CAT_UNREGISTERED_STAGE,
                               "forward authorization only defined for forward stages, got %r"
                               % (forward_stage,))
    if not isinstance(receipt, dict) or receipt.get("gate_status") != "PASS":
        raise StagedPhaseError(
            CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "no forward authorization may be issued from a receipt whose hold gate "
            "status is %r" % (receipt.get("gate_status") if isinstance(receipt, dict) else None,))
    if not verify_self_hash(receipt):
        raise StagedPhaseError(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                               "hold acceptance receipt self-hash invalid")
    snap = receipt.get("restart_snapshot") or {}
    rec = {
        "record": RECORD_FORWARD_AUTHORIZATION,
        "campaign_id": receipt["campaign_id"],
        "cycle": receipt["cycle"],
        "forward_stage": forward_stage,
        "hold_acceptance_receipt_sha256": receipt["receipt_sha256"],
        "hold_pbs_job_id": receipt["hold_pbs_job_id"],
        "oldjob_pbs_job_id": receipt["hold_pbs_job_id"],
        "hold_evidence_sha256": receipt.get("hold_evidence_sha256"),
        "hold_donor_state_sha256": receipt.get("hold_donor_state_sha256"),
        "hold_receiver_state_sha256": receipt.get("hold_receiver_state_sha256"),
        "forward_input_sha256": str(forward_input_sha256).upper(),
        "forward_uel_sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
        "forward_uel_identity_version": EXPERIMENTAL_IDENTITY_VERSION,
        "forward_uel_identity_class": "EXPERIMENTAL_NOT_PRODUCTION",
        "mode_descriptor_sha256": (str(mode_descriptor_sha256).upper()
                                   if mode_descriptor_sha256 else None),
        "exec_mode": EXEC_MODE_RESTART,
        "snapshot_contract_version": SNAPSHOT_VERSION,
        "hold_receipt_manifest_sha256": snap.get("hold_receipt_manifest_sha256"),
        "snapshot_sha256": snap.get("snapshot_sha256") or snap.get("file_sha256"),
        "restart_read_step": restart_read_step,
        "hold_terminal_step": receipt["hold_terminal_step"],
        "hold_terminal_increment": receipt["hold_terminal_increment"],
        "expected_first_forward_increment": (receipt["hold_terminal_increment"] + 1
                                             if _is_int(receipt.get("hold_terminal_increment"))
                                             else None),
        "forward_step_inc_max": forward_step_inc_max,
        "restart_snapshot": snap,
        "restart_compatibility": receipt.get("restart_compatibility"),
        "evidence_class": evidence_class,
        "boundary_labels": dict(boundary_labels or {}),
        "production_uel_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
        "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
        "open_release_preconditions": list(extra.get("open_release_preconditions", [])
                                           if extra else []),
        "issued_at_utc": issued_at_utc or utc_now(),
    }
    if extra:
        rec.update(extra)
    return finalize(rec, key="authorization_sha256")


def validate_forward_authorization(authorization, forward_stage, forward_input_sha256,
                                   forward_uel_sha256, receipt=None,
                                   restart_read_step=None, forward_step_inc_max=None,
                                   allow_offline_fixture=False,
                                   expected_record_count=REGISTERED_COMMITTED_RECORD_COUNT,
                                   expected_hold_uel_sha256=FROZEN_UEL_SHA256,
                                   expected_mode_descriptor_sha256=None,
                                   expected_snapshot_sha256=None,
                                   expected_hold_receipt_manifest_sha256=None):
    """Fail-closed verification of the authorization handed to a forward stage."""
    issues = []

    def add(cat, detail):
        issues.append({"category": cat, "detail": detail})

    if not isinstance(authorization, dict) or not authorization:
        add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "forward stage %s has no hold-acceptance authorization" % forward_stage)
        return issues
    if authorization.get("record") != RECORD_FORWARD_AUTHORIZATION:
        add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "authorization record identity %r != %r"
            % (authorization.get("record"), RECORD_FORWARD_AUTHORIZATION))
    if not verify_self_hash(authorization, key="authorization_sha256"):
        add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "forward authorization self-hash invalid (tampered)")
    if authorization.get("forward_stage") != forward_stage:
        add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "authorization is for stage %r, not %r"
            % (authorization.get("forward_stage"), forward_stage))
    if (valid_sha(authorization.get("forward_input_sha256"))
            and str(authorization["forward_input_sha256"]).upper()
            != str(forward_input_sha256).upper()):
        add(CAT_STALE_HOLD_RECEIPT,
            "authorization is bound to forward input %s, not %s"
            % (authorization["forward_input_sha256"], forward_input_sha256))
    if (valid_sha(authorization.get("forward_uel_sha256"))
            and str(authorization["forward_uel_sha256"]).upper()
            != str(forward_uel_sha256).upper()):
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "authorization pins experimental UEL %s but the manifest declares %s"
            % (authorization["forward_uel_sha256"], forward_uel_sha256))
    if (valid_sha(authorization.get("forward_uel_sha256"))
            and str(authorization["forward_uel_sha256"]).upper() == FROZEN_UEL_SHA256):
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "forward authorization pins the frozen production UEL; the forward "
            "restart requires the experimental identity")
    if (valid_sha(authorization.get("forward_uel_sha256"))
            and str(authorization["forward_uel_sha256"]).upper()
            in SUPERSEDED_EXPERIMENTAL_IDENTITIES):
        add(CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
            "forward authorization pins the SUPERSEDED C1364CE1 identity; the "
            "current RC-03 experimental identity is %s"
            % EXPERIMENTAL_RESTART_UEL_SHA256)
    if (valid_sha(forward_uel_sha256)
            and str(forward_uel_sha256).upper() in SUPERSEDED_EXPERIMENTAL_IDENTITIES):
        add(CAT_SUPERSEDED_EXPERIMENTAL_IDENTITY,
            "forward stage declares the SUPERSEDED C1364CE1 identity; it must not run")
    if expected_mode_descriptor_sha256 is not None:
        declared = authorization.get("mode_descriptor_sha256")
        if not valid_sha(declared):
            add(CAT_MODE_DESCRIPTOR_MISSING,
                "forward authorization carries no authenticated mode-descriptor "
                "sha256; RC-03 requires cb_exec_mode_v2.txt per stage")
        elif str(declared).upper() != str(expected_mode_descriptor_sha256).upper():
            add(CAT_MODE_DESCRIPTOR_CONTRADICTORY,
                "authorization mode-descriptor sha256 %s != stage descriptor %s"
                % (declared, expected_mode_descriptor_sha256))
    if authorization.get("physical_release_authorized") is not False:
        add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
            "offline authorization must not claim physical release")
    if authorization.get("production_uel_replacement_authorized") is not False:
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "forward authorization must not authorize production UEL replacement")
    if (authorization.get("evidence_class") != EVIDENCE_CLASS_PRODUCTION
            and not allow_offline_fixture):
        add(CAT_FAILED_HOLD_RECEIPT,
            "authorization evidence class %r is not production evidence"
            % (authorization.get("evidence_class"),))
    if receipt is not None:
        if str(authorization.get("hold_acceptance_receipt_sha256", "")).upper() != str(
                receipt.get("receipt_sha256", "")).upper():
            add(CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
                "authorization does not bind the supplied hold acceptance receipt")
        if str(authorization.get("oldjob_pbs_job_id", "")) != str(receipt.get("hold_pbs_job_id", "")):
            add(CAT_INCORRECT_OLDJOB,
                "authorization oldjob %r != hold SOLVE job %r"
                % (authorization.get("oldjob_pbs_job_id"), receipt.get("hold_pbs_job_id")))
    if restart_read_step is not None and authorization.get("restart_read_step") != restart_read_step:
        add(CAT_INVALID_RESTART_INCREMENT,
            "authorization restart read step %r != forward deck %r"
            % (authorization.get("restart_read_step"), restart_read_step))
    if forward_step_inc_max is not None and authorization.get("forward_step_inc_max") != forward_step_inc_max:
        add(CAT_INVALID_RESTART_INCREMENT,
            "authorization forward INC cap %r != forward deck INC %r"
            % (authorization.get("forward_step_inc_max"), forward_step_inc_max))
    issues.extend(validate_restart_snapshot(
        authorization.get("restart_snapshot"),
        hold_uel_sha256=expected_hold_uel_sha256,
        expected_record_count=expected_record_count,
        expected_step=authorization.get("hold_terminal_step"),
        expected_increment=authorization.get("hold_terminal_increment"),
        restart_compatibility=authorization.get("restart_compatibility"),
        allow_offline_fixture=allow_offline_fixture,
        expected_snapshot_sha256=expected_snapshot_sha256,
        expected_hold_receipt_manifest_sha256=expected_hold_receipt_manifest_sha256))
    return issues


# ---------------------------------------------------------------------------
# Submission receipt checks (ambiguous / duplicate)
# ---------------------------------------------------------------------------
def validate_submission_receipt(receipt, stage=None):
    """A submission receipt is authentic only with a real PBS job id."""
    if not isinstance(receipt, dict):
        raise StagedPhaseError(CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
                               "submission boundary returned %r" % (receipt,))
    job_id = receipt.get("pbs_job_id")
    if not isinstance(job_id, str) or not job_id.strip():
        raise StagedPhaseError(CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
                               "no authentic PBS job id in the submission receipt")
    if job_id.strip().upper() in ("UNKNOWN", "NONE", "NULL", "TBD"):
        raise StagedPhaseError(CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
                               "ambiguous PBS job id %r" % (job_id,))
    if stage is not None and receipt.get("stage") not in (None, stage):
        raise StagedPhaseError(CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
                               "submission receipt stage %r != %r"
                               % (receipt.get("stage"), stage))
    return job_id


# ---------------------------------------------------------------------------
# RC-03 v3 experimental UEL source contract verification
# ---------------------------------------------------------------------------
_RESTART_VARIANT_PATTERNS = [
    ("MODE_DESCRIPTOR_FILENAME_CONTRACT", "cb_exec_mode_v2.txt",
     "the authenticated execution-mode descriptor the RC-03 source reads in GETOUTDIR"),
    ("MODE_DESCRIPTOR_MAGIC_CONTRACT", "A6EXECMODE v2",
     "mode descriptor magic line written and validated"),
    ("MODE_AUTHENTICATED_MESSAGE", "A6-MODE: authenticated mode=",
     "contract evidence line that authenticates FRESH/RESTART"),
    ("MODE_DESCRIPTOR_FAIL_CLOSED_MESSAGE",
     "A6-MODE: descriptor malformed or contradictory",
     "fail-closed mode descriptor rejection message"),
    ("SNAPSHOT_FILENAME_CONTRACT", "cb_committed_state_v2.bin",
     "the accepted-state snapshot v2 file name the restore path reads"),
    ("SNAPSHOT_MAGIC_CONTRACT", "'A6CBSTATE_V2'",
     "snapshot v2 magic written and validated"),
    ("SNAPSHOT_TRAILER_CONTRACT", "'A6CBSTATE_V2END'",
     "snapshot v2 trailer sentinel written and validated"),
    ("SNAPSHOT_WRITE_AT_LOP6", "ELSE IF (LOP .EQ. 6) THEN",
     "end-of-step accepted-state serialisation"),
    ("RESTORE_AT_LOP4", "ELSE IF (LOP .EQ. 4) THEN",
     "restart-specific restore event"),
    ("RESTORE_AUTHENTICATED_MESSAGE",
     "A6-RESTORE: accepted committed snapshot authenticated",
     "contract evidence line the forward job must contain"),
    ("SNAPSHOT_WRITTEN_MESSAGE",
     "A6-SNAPSHOT: wrote accepted committed state records=",
     "contract evidence line the hold job must contain"),
    ("RECEIPT_MANIFEST_FILENAME_CONTRACT", "cb_hold_receipt_v2.manifest",
     "the finalised publication-token receipt manifest written LAST"),
    ("RECEIPT_MANIFEST_MAGIC_CONTRACT", "A6HOLD_RECEIPT v2",
     "receipt manifest magic"),
    ("RECEIPT_FINALISED_SENTINEL", "ENDOFRECEIPT",
     "the receipt manifest self-digest sentinel"),
    ("FATAL_ABORT_MESSAGE", "A6-FATAL",
     "fail-closed UEL-side abort lines when restoration is incomplete"),
    ("FAIL_CLOSED_UEL_XIT", "CALL XIT",
     "XIT is called only from the UEL, never from UEXTERNALDB"),
    ("IMIX8_MIXING_STEP", "IX = IOR(ISHFT(IX, 13), ISHFT(IX, -51))",
     "digest mixing step modelled in Python for file verification"),
    ("LRESTART_NOT_A_RESTART_INDICATOR",
     "LRESTART is NOT used as a restart indicator",
     "restart detection is by LOP=4, not LRESTART"),
]


def verify_restart_variant_source(path):
    """Scan the actual bytes of the RC-03 experimental restart-aware variant."""
    if not os.path.isfile(path):
        return {"verified": False, "path": path,
                "failed_checks": ["RESTART_VARIANT_MISSING"], "checks": []}
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", errors="replace").upper()
    lines = text.splitlines()
    sha = hashlib.sha256(raw).hexdigest().upper()
    superseded = sha in SUPERSEDED_EXPERIMENTAL_IDENTITIES
    checks = [{
        "id": "EXPERIMENTAL_UEL_HASH_IDENTITY",
        "ok": (sha == EXPERIMENTAL_RESTART_UEL_SHA256) and not superseded,
        "detail": ("sha256 %s (expected RC-03 %s%s)"
                   % (sha, EXPERIMENTAL_RESTART_UEL_SHA256,
                      "; SUPERSEDED C1364CE1 must not run" if superseded else "")),
    }]
    for cid, needle, detail in _RESTART_VARIANT_PATTERNS:
        hits = [i + 1 for i, l in enumerate(lines) if needle.upper() in l]
        checks.append({"id": cid, "ok": bool(hits), "first_line": hits[0] if hits else None,
                       "detail": detail})
    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "record": "A5_EXPERIMENTAL_RESTART_UEL_SOURCE_VERIFICATION_V1",
        "path": os.path.abspath(path),
        "sha256": sha,
        "identity_classification": classify_experimental_identity(sha),
        "identity_version": EXPERIMENTAL_IDENTITY_VERSION,
        "bytes": len(raw),
        "lines": len(lines),
        "verified": not failed,
        "failed_checks": failed,
        "checks": checks,
        "qualification_status": EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS,
        "production_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
        "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
    }


def frozen_uel_has_snapshot_writer(path):
    """Return (bool, detail): the frozen UEL must NOT contain any RC-03 writer."""
    if not os.path.isfile(path):
        return False, "frozen UEL not present at %s" % path
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", errors="replace").upper()
    found = []
    for needle in ("IWRITE_SNAPSHOT", "IRESTORE_STATE", "CB_COMMITTED_STATE_V1.BIN",
                   "CB_COMMITTED_STATE_V2.BIN", "A6CBSTATE_V1", "A6CBSTATE_V2",
                   "CB_EXEC_MODE_V2.TXT", "CB_HOLD_RECEIPT_V2.MANIFEST"):
        if needle in text:
            found.append(needle)
    return (not found), ("frozen UEL contains no snapshot writer (verified)" if not found
                         else "frozen UEL unexpectedly contains %s" % found)


# ---------------------------------------------------------------------------
# Registered RC-03 v3 experimental contract record (evidence, never authority)
# ---------------------------------------------------------------------------
RC03_EXPERIMENTAL_CONTRACT = {
    "record": "A5_RC03_V3_EXPERIMENTAL_CONTRACT_V1",
    "authorization_basis": "HND-C22R-ORCH51-20261215-001 (ORCH51-A5-01)",
    "experimental_identity": {
        "path": EXPERIMENTAL_RESTART_UEL_REL,
        "sha256": EXPERIMENTAL_RESTART_UEL_SHA256,
        "bytes": EXPERIMENTAL_RESTART_UEL_BYTES,
        "lines": EXPERIMENTAL_RESTART_UEL_LINES,
        "identity_version": EXPERIMENTAL_IDENTITY_VERSION,
        "status": EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS,
        "supersedes": {
            "path": SUPERSEDED_EXPERIMENTAL_RESTART_UEL_REL,
            "sha256": SUPERSEDED_EXPERIMENTAL_RESTART_UEL_SHA256,
            "status": "SUPERSEDED_HISTORY__BYTE_PRESERVED__MUST_NOT_RUN",
        },
    },
    "frozen_production_uel": {
        "sha256": FROZEN_UEL_SHA256,
        "modified": False,
        "admissible_on_experimental_restart_route": False,
    },
    "mode_descriptor": {
        "filename": MODE_DESCRIPTOR_FILENAME,
        "magic": MODE_DESCRIPTOR_MAGIC,
        "positional_lines": [
            "A6EXECMODE v2", "mode=FRESH|RESTART", "job=<job name>",
            "pred=<stage-2 hold job name>|NONE", "nphys=16335",
            "pred_dir=SAME|NONE|<absolute predecessor directory>",
        ],
        "fresh_stages": [STAGE_HOLD_DC, STAGE_HOLD_SOLVE],
        "restart_stages": [STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE],
        "restart_pred_job_name": RC03_STAGE2_HOLD_JOB_NAME,
        "registered_nphys": REGISTERED_PHYSICAL_ELEMENT_COUNT,
        "missing_or_invalid_action": "FAIL_CLOSED_LIFECYCLE_UNAUTHENTICATED_NO_UEL",
    },
    "snapshot_contract": {
        "version": SNAPSHOT_VERSION,
        "filename": SNAPSHOT_FILENAME,
        "magic": SNAPSHOT_MAGIC,
        "trailer_magic": SNAPSHOT_TRAILER_MAGIC,
        "record_count": SNAPSHOT_RECORD_COUNT,
        "expected_bytes_formula": "156 + 88*NREC + 22*marker_bytes",
        "publication_token": HOLD_RECEIPT_V2_FILENAME,
        "publication_token_magic": HOLD_RECEIPT_V2_MAGIC,
        "publication_token_sentinel": HOLD_RECEIPT_V2_END,
        "controller_must_bind_external_sha256": [
            SNAPSHOT_FILENAME, HOLD_RECEIPT_V2_FILENAME,
        ],
        "superseded_v1": {
            "filename": SNAPSHOT_V1_FILENAME, "magic": SNAPSHOT_V1_MAGIC,
            "status": "SUPERSEDED_C1364CE1_ONLY__MUST_NOT_RUN",
        },
    },
    "production_uel_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
    "physical_release_authorized": PHYSICAL_RELEASE_AUTHORIZED,
    "pbs_authorized": 0,
    "pbs_consumed": 0,
}
