"""Agent 5 v6: explicit Case 3 staged phase state machine and receipt/identity checks.

Operation: A5_CASE3_STAGED_BACKEND_INTEGRATION_V6 (P1), offline, 0 PBS.

Scope (ORCH47-A5-04 + ORCH47 next_instruction_to_antigravity):

    HOLD_DATACHECK -> HOLD_SOLVE -> TERMINAL_HOLD_GATE (accepted hold receipt)
        -> FORWARD_RESTART_DATACHECK -> FORWARD_RESTART_SOLVE

  * The hold phases run under the frozen production UEL (CE8D5EDC).
  * The forward phases require the experimental restart-aware UEL identity
    (C1364CE1, Agent 6 ``restart_variant/f42_mixed_uel_restart_aware_v1.for``).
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
EXPERIMENTAL_RESTART_UEL_SHA256 = (
    "C1364CE13774221C85C4C002BA00B335E35045FD8515F157EA4E46A8EC03B39D"
)
EXPERIMENTAL_RESTART_UEL_REL = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/restart_variant/"
    "f42_mixed_uel_restart_aware_v1.for"
)
#: ORCH47-A6-02: accepted as a *candidate experimental* identity only.
EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS = (
    "CONDITIONAL_EXPERIMENTAL_IDENTITY_ACCEPTANCE_PENDING_INDEPENDENT_SOURCE_QUALIFICATION"
)
PRODUCTION_UEL_REPLACEMENT_AUTHORIZED = False

#: Agent 6 A6_HOLD_FORWARD_DECOMPOSITION_PROPOSAL / restart variant source:
#: only the restart-aware variant contains IWRITE_SNAPSHOT, so only it can
#: produce the committed-state snapshot the restart restore path reads.
SNAPSHOT_CAPABLE_UFEL_IDENTITIES = (EXPERIMENTAL_RESTART_UEL_SHA256,)

SNAPSHOT_FILENAME = "cb_committed_state_v1.bin"
SNAPSHOT_MAGIC = "A6CBSTATE_v1"
SNAPSHOT_VERSION = 1
#: C07 physical element count (15938 PHASE_QUAD + 397 PHASE_TRI), pinned by the
#: C07 *INITIAL CONDITIONS block and Agent 6's stage-3/4 expectations.
REGISTERED_COMMITTED_RECORD_COUNT = 16335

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

STAGED_BLOCKING_CATEGORIES = (
    CAT_MISSING_COMMITTED_HISTORY, CAT_CORRUPTED_SNAPSHOT, CAT_STALE_HOLD_RECEIPT,
    CAT_FAILED_HOLD_RECEIPT, CAT_MISMATCHED_EXPERIMENTAL_UEL, CAT_INCORRECT_OLDJOB,
    CAT_INVALID_RESTART_INCREMENT, CAT_AMBIGUOUS_SUBMISSION_RECEIPT,
    CAT_DUPLICATE_EXECUTION_ATTEMPT, CAT_FORWARD_WITHOUT_HOLD_RECEIPT,
    CAT_RESTART_COMPATIBILITY_UNESTABLISHED, CAT_COMBINED_NOT_GOVERNING,
    CAT_UNREGISTERED_STAGE,
)

# ---------------------------------------------------------------------------
# Stage registry
# ---------------------------------------------------------------------------
STAGE_HOLD_DC = "HOLD_DATACHECK"
STAGE_HOLD_SOLVE = "HOLD_SOLVE"
STAGE_HOLD_GATE = "TERMINAL_HOLD_GATE"
STAGE_FORWARD_DC = "FORWARD_RESTART_DATACHECK"
STAGE_FORWARD_SOLVE = "FORWARD_RESTART_SOLVE"

STAGE_ORDER = (STAGE_HOLD_DC, STAGE_HOLD_SOLVE, STAGE_HOLD_GATE,
               STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE)
PBS_STAGES = (STAGE_HOLD_DC, STAGE_HOLD_SOLVE, STAGE_FORWARD_DC, STAGE_FORWARD_SOLVE)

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

    ORCH47 qualification proposal stages 1-2 are frozen CE8D5EDC, stages 3-4 are
    the candidate experimental identity C1364CE1.  The isolated alternative
    configuration runs the experimental identity for the hold stages too.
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


def snapshot_digest_model(records_h, d_values, e_frac, e_elas, psi_f, psi_e, etype,
                          cdig, step, increment, nrec):
    """Recompute the accepted-state digest in the exact order of IWRITE_SNAPSHOT.

    Order (variant lines 1241-1270 / 1390-1417):
      12345, MAXI, WSTEP, WINC, H(KPT-major), d, then per-element
      (E_FRAC, E_ELAS, PSI_F, PSI_E), then per-element (ETYPE, CDIG).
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


def _unformatted_records(raw):
    """Split a Fortran sequential-unformatted stream into payload records."""
    out = []
    pos = 0
    n = len(raw)
    while pos < n:
        if pos + 4 > n:
            raise ValueError("TRAILING_OR_TRUNCATED_RECORD_MARKER at byte %d" % pos)
        (length,) = struct.unpack("<i", raw[pos:pos + 4])
        pos += 4
        if length < 0 or pos + length > n:
            raise ValueError("INVALID_RECORD_LENGTH %d at byte %d" % (length, pos))
        payload = raw[pos:pos + length]
        pos += length
        if pos + 4 > n:
            raise ValueError("MISSING_TRAILING_RECORD_MARKER at byte %d" % pos)
        (length2,) = struct.unpack("<i", raw[pos:pos + 4])
        pos += 4
        if length2 != length:
            raise ValueError("RECORD_MARKER_MISMATCH %d != %d" % (length2, length))
        out.append(payload)
    return out


def write_committed_state_snapshot_file(path, step, increment, d_values, h_gp,
                                        e_frac=None, e_elas=None, psi_f=None,
                                        psi_e=None, etype=None, cdig=None,
                                        terminal_time=0.0):
    """MODEL of IWRITE_SNAPSHOT, used for OFFLINE fixtures/verification only.

    Produces the exact sequential-unformatted record layout the experimental
    variant writes/reads (4-byte record markers, KPT-major H record).  No solver
    participates; the caller must label the fixture as synthetic.
    """
    nrec = len(d_values)
    if len(h_gp) != 4 or any(len(row) != nrec for row in h_gp):
        raise ValueError("H_RECORD_SHAPE_INVALID")
    e_frac = list(e_frac or [0.0] * nrec)
    e_elas = list(e_elas or [0.0] * nrec)
    psi_f = list(psi_f or [0.0] * nrec)
    psi_e = list(psi_e or [0.0] * nrec)
    etype = list(etype or [1] * nrec)
    cdig = list(cdig or [0] * nrec)
    ih = snapshot_digest_model(h_gp, d_values, e_frac, e_elas, psi_f, psi_e,
                               etype, cdig, step, increment, nrec)
    recs = []
    recs.append(SNAPSHOT_MAGIC.encode("ascii").ljust(16, b" ")
                + struct.pack("<iiii", SNAPSHOT_VERSION, nrec, int(step),
                              int(increment))
                + struct.pack("<dd", 0.0, float(terminal_time)))
    recs.append(b"".join(struct.pack("<d", float(v)) for kpt in range(4)
                         for v in h_gp[kpt]))
    recs.append(b"".join(struct.pack("<d", float(v)) for v in d_values))
    recs.append(b"".join(struct.pack("<d", float(v)) for v in e_frac))
    recs.append(b"".join(struct.pack("<d", float(v)) for v in e_elas))
    recs.append(b"".join(struct.pack("<d", float(v)) for v in psi_f))
    recs.append(b"".join(struct.pack("<d", float(v)) for v in psi_e))
    recs.append(b"".join(struct.pack("<i", int(v)) for v in etype))
    recs.append(b"".join(struct.pack("<q", int(v)) for v in cdig))
    recs.append(struct.pack("<q", ih))
    with open(path, "wb") as f:
        for payload in recs:
            f.write(struct.pack("<i", len(payload)))
            f.write(payload)
            f.write(struct.pack("<i", len(payload)))
    return {
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest().upper(),
        "bytes": os.path.getsize(path),
        "record_count": nrec,
        "step": int(step),
        "increment": int(increment),
        "digest_hex": "%016X" % (ih & _MASK64),
    }


def parse_committed_state_snapshot_file(path, expected_record_count=None):
    """Fail-closed verification of an accepted committed-state snapshot file.

    Returns a dict with ``ok`` plus the authenticated identity a receipt may
    carry.  Every structural deviation raises StagedPhaseError with the exact
    fail-closed category (MISSING_COMMITTED_HISTORY / CORRUPTED_SNAPSHOT).
    """
    if not os.path.isfile(path):
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "committed-state snapshot missing: %s" % path)
    with open(path, "rb") as f:
        raw = f.read()
    if not raw:
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "committed-state snapshot is empty: %s" % path)
    try:
        recs = _unformatted_records(raw)
    except ValueError as exc:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT, "%s (%s)" % (exc, path))
    if len(recs) != 10:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot has %d records, expected 10 (%s)"
                               % (len(recs), path))
    if len(recs[0]) != 48:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot header record is %d bytes, expected 48"
                               % len(recs[0]))
    magic = recs[0][:16].decode("ascii", errors="replace").rstrip()
    version, nrec, step, increment = struct.unpack("<iiii", recs[0][16:32])
    t1, t2 = struct.unpack("<dd", recs[0][32:48])
    if magic != SNAPSHOT_MAGIC:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot magic %r != %r" % (magic, SNAPSHOT_MAGIC))
    if version != SNAPSHOT_VERSION:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot version %d != %d" % (version, SNAPSHOT_VERSION))
    if nrec < 1:
        raise StagedPhaseError(CAT_MISSING_COMMITTED_HISTORY,
                               "snapshot records no element state (NREC=%d)" % nrec)
    if expected_record_count is not None and nrec != int(expected_record_count):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot record count %d != registered %d" % (nrec, int(expected_record_count)))
    shapes = [(1, 4 * nrec * 8), (2, nrec * 8), (3, nrec * 8), (4, nrec * 8),
              (5, nrec * 8), (6, nrec * 8), (7, nrec * 4), (8, nrec * 8), (9, 8)]
    for idx, expect in shapes:
        if len(recs[idx]) != expect:
            raise StagedPhaseError(
                CAT_CORRUPTED_SNAPSHOT,
                "snapshot record %d is %d bytes, expected %d for NREC=%d"
                % (idx + 1, len(recs[idx]), expect, nrec))
    h_flat = struct.unpack("<%dd" % (4 * nrec), recs[1])
    h_gp = [list(h_flat[k * nrec:(k + 1) * nrec]) for k in range(4)]
    d_values = list(struct.unpack("<%dd" % nrec, recs[2]))
    e_frac = list(struct.unpack("<%dd" % nrec, recs[3]))
    e_elas = list(struct.unpack("<%dd" % nrec, recs[4]))
    psi_f = list(struct.unpack("<%dd" % nrec, recs[5]))
    psi_e = list(struct.unpack("<%dd" % nrec, recs[6]))
    etype = list(struct.unpack("<%di" % nrec, recs[7]))
    cdig = list(struct.unpack("<%dq" % nrec, recs[8]))
    (ih_stored,) = struct.unpack("<q", recs[9])
    for name, seq in (("H", h_flat), ("d", d_values), ("e_frac", e_frac),
                      ("e_elas", e_elas), ("psi_f", psi_f), ("psi_e", psi_e)):
        for v in seq:
            if math.isnan(v) or math.isinf(v):
                raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                                       "snapshot %s contains a non-finite value" % name)
    d_min, d_max = min(d_values), max(d_values)
    if d_min < -1.0e-9 or d_max > 1.0 + 1.0e-9:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot damage out of [0,1]: %r..%r" % (d_min, d_max))
    h_min = min(h_flat)
    if h_min < 0.0:
        raise StagedPhaseError(CAT_CORRUPTED_SNAPSHOT,
                               "snapshot history H < 0: %r" % h_min)
    ih = snapshot_digest_model(h_gp, d_values, e_frac, e_elas, psi_f, psi_e,
                               etype, cdig, step, increment, nrec)
    if _to_signed64(ih) != _to_signed64(ih_stored):
        raise StagedPhaseError(
            CAT_CORRUPTED_SNAPSHOT,
            "snapshot digest mismatch: recomputed %016X != stored %016X"
            % (ih & _MASK64, ih_stored & _MASK64))
    return {
        "ok": True,
        "path": os.path.abspath(path),
        "sha256": hashlib.sha256(raw).hexdigest().upper(),
        "bytes": len(raw),
        "magic": magic,
        "version": version,
        "record_count": nrec,
        "step": step,
        "increment": increment,
        "terminal_time": t2,
        "partial_time": t1,
        "digest_hex": "%016X" % (ih_stored & _MASK64),
        "damage_range": [d_min, d_max],
        "history_min": h_min,
        "etype_counts": {str(t): etype.count(t) for t in sorted(set(etype))},
    }


# ---------------------------------------------------------------------------
# Restart link / increment checks
# ---------------------------------------------------------------------------
MANDATORY_RESTART_FILES = ("res", "mdl", "stt", "prt")


def validate_restart_linkage(linkage, hold_solve_pbs_job_id=None,
                             hold_datacheck_pbs_job_id=None,
                             hold_acceptance_receipt_sha256=None,
                             expected_oldjob=None):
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
                             "file_sha256", "terminal_time")


def validate_restart_snapshot(snapshot, hold_uel_sha256=None,
                              expected_record_count=REGISTERED_COMMITTED_RECORD_COUNT,
                              expected_step=1, expected_increment=None,
                              restart_compatibility=None,
                              allow_offline_fixture=False):
    """Validate the committed-state snapshot identity carried by a hold receipt.

    Snapshot-capable identity registry: only the experimental restart-aware
    variant writes ``cb_committed_state_v1.bin`` (IWRITE_SNAPSHOT).  The frozen
    production UEL has no snapshot writer, so a receipt claiming a frozen-UEL
    snapshot is rejected (ORCH47-A6-05) rather than repaired from trial proxies.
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
    if snapshot["magic"] != SNAPSHOT_MAGIC:
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot magic %r != %r" % (snapshot["magic"], SNAPSHOT_MAGIC))
    if snapshot["version"] != SNAPSHOT_VERSION:
        add(CAT_CORRUPTED_SNAPSHOT,
            "snapshot version %r != %d" % (snapshot["version"], SNAPSHOT_VERSION))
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
    elif producer not in SNAPSHOT_CAPABLE_UFEL_IDENTITIES:
        add(CAT_MISMATCHED_EXPERIMENTAL_UEL,
            "snapshot producer %s is not a registered snapshot-capable identity "
            "(only %s: IWRITE_SNAPSHOT exists solely in the restart-aware variant, "
            "frozen CE8D5EDC has no snapshot writer)"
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
                       "produce the snapshot C1364CE1 requires (BLOCKING per "
                       "ORCH47-A6-05)")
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
                                     expected_hold_uel_sha256=FROZEN_UEL_SHA256):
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
        issues.extend(validate_restart_snapshot(
            receipt.get("restart_snapshot"),
            hold_uel_sha256=receipt.get("hold_uel_sha256"),
            expected_record_count=expected_record_count,
            expected_step=receipt.get("hold_terminal_step"),
            expected_increment=receipt.get("hold_terminal_increment"),
            restart_compatibility=receipt.get("restart_compatibility"),
            allow_offline_fixture=allow_offline_fixture))
    return issues


# ---------------------------------------------------------------------------
# Forward stage authorization
# ---------------------------------------------------------------------------
def build_forward_authorization(receipt, forward_stage, forward_input_sha256,
                                forward_step_inc_max, restart_read_step,
                                evidence_class, boundary_labels, issued_at_utc=None,
                                extra=None):
    """Self-hashed authorization binding the hold receipt to ONE forward stage."""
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
        "forward_uel_identity_class": "EXPERIMENTAL_NOT_PRODUCTION",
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
        "physical_release_authorized": False,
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
                                   expected_hold_uel_sha256=FROZEN_UEL_SHA256):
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
        allow_offline_fixture=allow_offline_fixture))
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
# Experimental restart-aware variant source verification (ORCH47-A6-02/03)
# ---------------------------------------------------------------------------
_RESTART_VARIANT_PATTERNS = [
    ("SNAPSHOT_FILENAME_CONTRACT", "cb_committed_state_v1.bin",
     "the accepted-state snapshot file name the restore path reads"),
    ("SNAPSHOT_MAGIC_CONTRACT", "MAGIC = 'A6CBSTATE_v1'",
     "snapshot magic written and validated"),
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
    ("FATAL_ABORT_MESSAGE", "A6-FATAL: state restoration failed, code=",
     "fail-closed UEL-side abort when restoration is incomplete"),
    ("IMIX8_MIXING_STEP", "IX = IOR(ISHFT(IX, 13), ISHFT(IX, -51))",
     "digest mixing step modelled in Python for file verification"),
    ("LRESTART_NOT_A_RESTART_INDICATOR",
     "LRESTART is NOT used as a restart indicator",
     "restart detection is by LOP=4, not LRESTART"),
]


def verify_restart_variant_source(path):
    """Scan the actual bytes of the experimental restart-aware variant."""
    if not os.path.isfile(path):
        return {"verified": False, "path": path,
                "failed_checks": ["RESTART_VARIANT_MISSING"], "checks": []}
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", errors="replace").upper()
    lines = text.splitlines()
    sha = hashlib.sha256(raw).hexdigest().upper()
    checks = [{
        "id": "EXPERIMENTAL_UEL_HASH_IDENTITY",
        "ok": sha == EXPERIMENTAL_RESTART_UEL_SHA256,
        "detail": "sha256 %s (expected C1364CE1...)" % sha,
    }]
    for cid, needle, detail in _RESTART_VARIANT_PATTERNS:
        hits = [i + 1 for i, l in enumerate(lines) if needle.upper() in l]
        checks.append({"id": cid, "ok": bool(hits), "first_line": hits[0] if hits else None,
                       "detail": detail})
    # the snapshot writer must exist only in the variant, not in the frozen UEL
    failed = [c["id"] for c in checks if not c["ok"]]
    return {
        "record": "A5_EXPERIMENTAL_RESTART_UEL_SOURCE_VERIFICATION_V1",
        "path": os.path.abspath(path),
        "sha256": sha,
        "bytes": len(raw),
        "lines": len(lines),
        "verified": not failed,
        "failed_checks": failed,
        "checks": checks,
        "qualification_status": EXPERIMENTAL_IDENTITY_QUALIFICATION_STATUS,
        "production_replacement_authorized": PRODUCTION_UEL_REPLACEMENT_AUTHORIZED,
    }


def frozen_uel_has_snapshot_writer(path):
    """Return (bool, detail): the frozen UEL must NOT contain a snapshot writer."""
    if not os.path.isfile(path):
        return False, "frozen UEL not present at %s" % path
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8", errors="replace").upper()
    found = []
    for needle in ("IWRITE_SNAPSHOT", "IRESTORE_STATE", "CB_COMMITTED_STATE_V1.BIN",
                   "A6CBSTATE_V1"):
        if needle in text:
            found.append(needle)
    return (not found), ("frozen UEL contains no snapshot writer (verified)" if not found
                         else "frozen UEL unexpectedly contains %s" % found)
