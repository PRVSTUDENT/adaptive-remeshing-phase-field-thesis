"""Agent 5 v2/v3: integrated end-to-end Method C Case 3 campaign engine (fail-closed).

Addresses independent review findings A5-02..A5-11 (HND-C22R-A5E2E-20261214-001)
and ORCH42-09 (HND-C22R-C07RECON-20261215-001):
 A5-02 exact budget enforcement from the ledger (per-kind and total, checked before every submission)
 A5-03 concrete guarded execution adapter (Invoke-Mode1Execution.ps1 is the sole live route; offline interceptor for tests)
 A5-04 fail-closed scientific gates (missing/malformed/non-finite => reject)
 A5-05 separate candidate/rejected/accepted checkpoints; accepted pointer updated atomically only after gates pass
 A5-06 recoverable pending states + authenticated job reconciliation (never resubmit an ambiguous operation)
 A5-07 durable reserve-before-execute, unique receipts, duplicate transition rejection, single-writer lock
 A5-08 registered severance (RF ratio AND connectivity) + explicit terminal identity (no silent donor fallback)
 A5-09 immutable executable envelope (flat, hash-bound, per-job + overall time limits)
 A5-10 behavioral tests (see test_campaign_orchestrator_offline.py)
 ORCH42-09 explicit PHASE-BASED job accounting per adaptive cycle:
   - separate hold-only + authenticated-restart-forward route is the admissible default
     (at least 2 numerical SOLVE launches per cycle + any explicitly required datachecks);
   - combined-deck single-solve is admissible ONLY with an explicit qualified
     hold-before-Step-2 enforcement predicate;
   - every SOLVE launch carries fail-closed preconditions: exact Decision A identity,
     authenticated external-predecessor binding and (for forward/combined phases)
     hold acceptance evidence;
   - the fixed "2 submissions per cycle" assumption is removed: envelope caps are
     validated against the derived required-jobs plan.

Stdlib only. Reuses hpc_controller.Case3SequentialCampaignController and the
qualified entrypoint by injection; does not rewrite qualified components.
"""
from __future__ import division, print_function

import calendar
import hashlib
import json
import math
import os
import re
import sys
import time

_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_REPO_ROOT = os.path.abspath(os.path.join(_ENGINE_DIR, "..", "..", ".."))


def _operative_dependency_module():
    try:
        import operative_irreversibility_dependency as oid
        return oid
    except ImportError:
        if _ENGINE_DIR not in sys.path:
            sys.path.insert(0, _ENGINE_DIR)
        import operative_irreversibility_dependency as oid
        return oid


def operative_dependency_for_env(env, repo_root=None):
    """ORCH57 Agent-5 dependency gate (IRR-T12).

    Explicit offline synthetic fixtures declare ``offline_synthetic: True``
    and are exempt from the physical-release qualification gate; any real
    campaign envelope must otherwise present authenticated NATIVE evidence
    for operative obstacle, committed history and enforceable hold interface.
    """
    if env.get("offline_synthetic") is True:
        return {"qualified": True, "issues": [],
                "skipped": "EXPLICIT_OFFLINE_SYNTHETIC_FIXTURE"}
    oid = _operative_dependency_module()
    return oid.evaluate_operative_irreversibility_dependency(
        repo_root=repo_root or env.get("repository_root") or DEFAULT_REPO_ROOT,
        qualifications=env.get("operative_irreversibility_qualifications"))

# ---- states ----
PENDING_STATES = ("INIT", "DC_PENDING", "SOLVE_PENDING", "HARVEST_PENDING", "HOLD_PENDING")
ACCEPTED_STATES = ("CYCLE_ACCEPTED",)
TERMINAL_STATES = ("TERMINATED_SEVERED", "TERMINATED_GATE_FAILED", "TERMINATED_BLOCKER", "TERMINATED_ENVELOPE_EXHAUSTED", "TERMINATED_DEADLINE")

REQUIRED_ENVELOPE_FIELDS = (
    "campaign_id", "authorization_sha256", "max_cycles", "max_datachecks", "max_forward_solves",
    "max_total_pbs", "per_job_cpus", "per_job_memory_gb", "per_job_walltime_hours",
    "overall_campaign_walltime_hours", "hold_force_rel_pct_max", "severance_rf_ratio",
    "residual_mech_kN", "residual_stationarity_kNmm", "residual_projection_kNmm",
    "mpc_kinematic_error_mm", "damage_feasibility_tol", "no_healing_max",
    "hold_architecture", "hold_datacheck_required", "forward_restart_datacheck_required",
    "max_hold_solves", "frozen_uel_sha256",
)

# ---- ORCH42-09 phase-based job accounting model ----
HOLD_ARCH_SEPARATE = "SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1"
HOLD_ARCH_COMBINED = "COMBINED_DECK_SINGLE_SOLVE"
HOLD_ARCHITECTURES = (HOLD_ARCH_SEPARATE, HOLD_ARCH_COMBINED)

PHASE_HOLD = "HOLD"
PHASE_FORWARD = "FORWARD"
PHASE_COMBINED = "COMBINED"
SOLVE_PHASES = (PHASE_HOLD, PHASE_FORWARD, PHASE_COMBINED)

QUALIFIED_STANDALONE_SOLVE_ADAPTER = "mode1-qualified-batch-v2"
FROZEN_UEL_SHA256 = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"

# ORCH44-A5-15 / Agent 6 BLK-A6-01: architecture feasibility is a gate IN ADDITION to
# job accounting. Accounting (derive_cycle_job_plan) never asserts admissibility.
AGENT6_RESTART_FEASIBILITY_EVIDENCE = (
    "models/pandey_kumar_mode1/329_agent6_c00_pipeline/A6_C07_RESTART_FEASIBILITY_EVIDENCE.json"
)
ARCHITECTURE_FEASIBILITY_BLOCKER = "BLK-A6-01"
ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL = "ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL"

# Slot names inside one adaptive cycle. Each slot is exactly one PBS job.
SLOT_HOLD_DC = "HOLD_DC"
SLOT_HOLD_SOLVE = "HOLD_SOLVE"
SLOT_FORWARD_DC = "FORWARD_DC"
SLOT_FORWARD_SOLVE = "FORWARD_SOLVE"
SLOT_COMBINED_DC = "COMBINED_DC"
SLOT_COMBINED_SOLVE = "COMBINED_SOLVE"

_SHA_RE = re.compile(r"^[0-9A-F]{64}$")


def _validated_sha(value, name):
    """Authenticated hash evidence: exactly 64 hex digits and not a placeholder."""
    if not isinstance(value, str) or not _SHA_RE.match(value.upper()):
        raise ValueError("HASH_MALFORMED_OR_MISSING: %s=%r" % (name, value))
    if len(set(value.upper())) <= 1:
        raise ValueError("HASH_PLACEHOLDER: %s" % name)
    return value.upper()


def _require_bool(v, name):
    if not isinstance(v, bool):
        raise ValueError("BOOLEAN_REQUIREMENT_UNSPECIFIED: %s must be a JSON boolean" % name)
    return v


def combined_hold_enforcement_qualified(predicate):
    """ORCH42-09 / clarification 2: a combined deck is admissible ONLY with an explicit,
    already-qualified mechanism that ENFORCES hold acceptance before Step-2 begins.

    A retrospective post-run audit is not sufficient, so the predicate must name the
    enforcement mechanism, the qualification authority and an authenticated evidence hash.
    Returns (ok, reason).
    """
    if not isinstance(predicate, dict):
        return False, "missing combined_hold_enforcement predicate"
    if predicate.get("qualified") is not True:
        return False, "combined_hold_enforcement.qualified is not True"
    if predicate.get("enforces_hold_acceptance_before_step2") is not True:
        return False, "predicate does not assert enforcement before Step-2 advancement"
    for key in ("mechanism_id", "qualified_by"):
        v = predicate.get(key)
        if not isinstance(v, str) or not v.strip():
            return False, "predicate missing %s" % key
    try:
        _validated_sha(predicate.get("evidence_sha256"), "evidence_sha256")
    except ValueError as exc:
        return False, str(exc)
    return True, "ok"


def derive_cycle_job_plan(architecture, hold_datacheck_required, forward_restart_datacheck_required,
                          combined_hold_enforcement=None):
    """Derive the explicit ordered PBS job slots for ONE adaptive cycle (ORCH42-09).

    No fixed "2 jobs per cycle" assumption: the plan is a pure function of the
    admissible architecture and the explicitly declared datacheck requirements.

    Separate hold + authenticated restart (preferred route C07_SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1):
      HOLD_DC? -> HOLD_SOLVE -> FORWARD_DC? -> FORWARD_SOLVE
      At least TWO numerical SOLVE launches are required in every cycle.

    Combined-deck:
      COMBINED_DC? -> COMBINED_SOLVE
      Permitted only when an explicit qualified pre-Step-2 hold-enforcement predicate
      is supplied (otherwise fail-closed).
    """
    if architecture not in HOLD_ARCHITECTURES:
        raise ValueError("HOLD_ARCHITECTURE_UNREGISTERED: %r" % (architecture,))
    _require_bool(hold_datacheck_required, "hold_datacheck_required")
    _require_bool(forward_restart_datacheck_required, "forward_restart_datacheck_required")

    jobs = []
    if architecture == HOLD_ARCH_SEPARATE:
        if hold_datacheck_required:
            jobs.append({"slot": SLOT_HOLD_DC, "kind": "DATACHECK", "phase": PHASE_HOLD,
                         "predecessor_slot": None, "requires_hold_acceptance": False})
        jobs.append({"slot": SLOT_HOLD_SOLVE, "kind": "SOLVE", "phase": PHASE_HOLD,
                     "predecessor_slot": SLOT_HOLD_DC if hold_datacheck_required else None,
                     "requires_hold_acceptance": False})
        if forward_restart_datacheck_required:
            jobs.append({"slot": SLOT_FORWARD_DC, "kind": "DATACHECK", "phase": PHASE_FORWARD,
                         "predecessor_slot": SLOT_HOLD_SOLVE, "requires_hold_acceptance": True})
        jobs.append({"slot": SLOT_FORWARD_SOLVE, "kind": "SOLVE", "phase": PHASE_FORWARD,
                     "predecessor_slot": SLOT_FORWARD_DC if forward_restart_datacheck_required else SLOT_HOLD_SOLVE,
                     "requires_hold_acceptance": True})
    else:
        ok, why = combined_hold_enforcement_qualified(combined_hold_enforcement)
        if not ok:
            raise ValueError("COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED: %s" % why)
        if hold_datacheck_required:
            jobs.append({"slot": SLOT_COMBINED_DC, "kind": "DATACHECK", "phase": PHASE_COMBINED,
                         "predecessor_slot": None, "requires_hold_acceptance": False})
        jobs.append({"slot": SLOT_COMBINED_SOLVE, "kind": "SOLVE", "phase": PHASE_COMBINED,
                     "predecessor_slot": SLOT_COMBINED_DC if hold_datacheck_required else None,
                     "requires_hold_acceptance": False, "requires_combined_enforcement": True})

    solve_jobs = [j for j in jobs if j["kind"] == "SOLVE"]
    dc_jobs = [j for j in jobs if j["kind"] == "DATACHECK"]
    return {
        "architecture": architecture,
        "jobs": jobs,
        "required_solve_launches": len(solve_jobs),
        "required_hold_solves": len([j for j in solve_jobs if j["phase"] == PHASE_HOLD]),
        "required_forward_solves": len([j for j in solve_jobs if j["phase"] in (PHASE_FORWARD, PHASE_COMBINED)]),
        "required_datachecks": len(dc_jobs),
        "required_total_jobs": len(jobs),
        "minimum_solve_launches": 2 if architecture == HOLD_ARCH_SEPARATE else 1,
    }


def evaluate_architecture_feasibility(env, feasibility_evidence=None):
    """ORCH44-A5-15 explicit architecture feasibility gate (in addition to job accounting).

    Accounting answers "what would this route cost"; it does NOT answer "is this route
    admissible with the frozen UEL". Under frozen CE8D5EDC:
      * SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1 is NOT admissible. Agent 6
        A6_C07_RESTART_FEASIBILITY_EVIDENCE (A6R-01..A6R-04, BLK-A6-01) shows
        UEXTERNALDB(LOP=0) zeroes COMMON /CB_STATE_TRANS/, LRESTART is never used and the
        only SVARS->H reload is gated KSTEP==1 & KINC<=1, which is false in a Step-2
        *RESTART, READ continuation: the committed history H is lost (healing is permitted
        at the hold->forward boundary). The hold-only phase (A6R-05) is feasible, but
        hold-only alone does not make the separate route an admissible campaign.
      * COMBINED_DECK_SINGLE_SOLVE requires an explicit qualified pre-Step-2 hold
        enforcement predicate that does not exist (not established).
      * No other architecture is registered.
    A caller-supplied feasibility_evidence cannot override the frozen CE8D5EDC finding: any
    experimental UEL identity requires its own qualification and owner-approved release.

    Returns a list of blocking issues; empty only if the architecture is admissible.
    """
    if isinstance(env, CampaignEnvelope):
        arch = env["hold_architecture"]
        uel = str(env["frozen_uel_sha256"]).upper()
        combined_pred = env.get("combined_hold_enforcement")
    elif isinstance(env, dict):
        arch = env.get("hold_architecture")
        uel = str(env.get("frozen_uel_sha256", "")).upper()
        combined_pred = env.get("combined_hold_enforcement")
    else:
        return [{"category": ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL,
                 "detail": "no envelope supplied to the architecture feasibility gate"}]
    issues = []
    if arch == HOLD_ARCH_SEPARATE:
        if uel == FROZEN_UEL_SHA256:
            detail = (
                "SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1 is NOT admissible under frozen "
                "CE8D5EDC: %s (Agent 6 %s, findings A6R-01..A6R-04). UEXTERNALDB(LOP=0) "
                "zeroes COMMON /CB_STATE_TRANS/ and the only SVARS reload is gated "
                "KSTEP==1 & KINC<=1, so a Step-2 *RESTART, READ forward continuation "
                "loses the committed history field H. The hold-only phase is feasible "
                "(A6R-05) but the forward phase is blocked; do not treat the derived "
                "phase plan for this architecture as an executable campaign."
                % (ARCHITECTURE_FEASIBILITY_BLOCKER, AGENT6_RESTART_FEASIBILITY_EVIDENCE))
        else:
            detail = (
                "SEPARATE_HOLD_AND_AUTHENTICATED_RESTART_V1 is NOT admissible for an "
                "unregistered UEL identity %s; any future experimental UEL identity "
                "requires separate qualification and owner-approved scoped release "
                "(ORCH44-A5-15)." % uel)
        issues.append({"category": ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL,
                       "detail": detail})
    elif arch == HOLD_ARCH_COMBINED:
        ok, why = combined_hold_enforcement_qualified(combined_pred)
        if not ok:
            issues.append({"category": "COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED",
                           "detail": "COMBINED_DECK_SINGLE_SOLVE is not admissible: %s" % why})
    else:
        issues.append({"category": ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL,
                       "detail": "unregistered hold architecture %r" % (arch,)})
    if feasibility_evidence is not None and arch == HOLD_ARCH_SEPARATE:
        issues.append({"category": ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL,
                       "detail": "caller-supplied feasibility_evidence does not override "
                                 "the frozen CE8D5EDC source-level finding (BLK-A6-01)"})
    return issues


def derive_campaign_accounting(max_cycles, architecture, hold_datacheck_required,
                               forward_restart_datacheck_required, combined_hold_enforcement=None,
                               initial_jobs=None):
    """Derived finite campaign job accounting. THIS NEVER AUTHORIZES ANY PBS."""
    _finite_nonneg_int(max_cycles, "max_cycles")
    if max_cycles <= 0:
        raise ValueError("ACCOUNTING_REQUIRES_AT_LEAST_ONE_CYCLE")
    plan = derive_cycle_job_plan(architecture, hold_datacheck_required,
                                 forward_restart_datacheck_required, combined_hold_enforcement)
    init = {"datachecks": 0, "hold_solves": 0, "forward_solves": 0}
    if initial_jobs is not None:
        if not isinstance(initial_jobs, dict):
            raise ValueError("INITIAL_JOBS_MUST_BE_DICT")
        for k in init:
            v = initial_jobs.get(k, 0)
            _finite_nonneg_int(v, "initial_jobs.%s" % k)
            init[k] = v
    dcs = plan["required_datachecks"] * max_cycles + init["datachecks"]
    holds = plan["required_hold_solves"] * max_cycles + init["hold_solves"]
    fwds = plan["required_forward_solves"] * max_cycles + init["forward_solves"]
    return {
        "architecture": architecture,
        "cycles": max_cycles,
        "per_cycle": plan,
        "initial_jobs": dict(init),
        "derived_required_jobs": {
            "datachecks": dcs,
            "hold_solves": holds,
            "forward_solves": fwds,
            "total_pbs": dcs + holds + fwds,
        },
        "authorization": "NOT_AN_AUTHORIZATION: accounting derivation only; consumes 0 PBS",
        "authorized_pbs": 0,
    }


def _finite_nonneg_int(v, name):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0:
        raise ValueError("ENVELOPE_FIELD_INVALID: %s must be a finite non-negative integer" % name)


def _finite_pos(v, name):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError("ENVELOPE_FIELD_INVALID: %s must be finite" % name)
    if math.isnan(f) or math.isinf(f) or f <= 0:
        raise ValueError("ENVELOPE_FIELD_INVALID: %s must be finite and > 0" % name)
    return f


class CampaignEnvelope(object):
    """Immutable flat executable envelope, bound to one authorization hash."""

    def __init__(self, spec):
        if not isinstance(spec, dict):
            raise ValueError("ENVELOPE_MUST_BE_FLAT_DICT")
        for f in REQUIRED_ENVELOPE_FIELDS:
            if f not in spec:
                raise ValueError("ENVELOPE_FIELD_MISSING: %s" % f)
        for f in ("max_cycles", "max_datachecks", "max_forward_solves", "max_hold_solves",
                  "max_total_pbs", "per_job_cpus", "per_job_memory_gb"):
            _finite_nonneg_int(spec[f], f)
        if spec["per_job_cpus"] != 1:
            raise ValueError("UEL_SERIAL_ONLY: per_job_cpus must be 1 (frozen CE8D5EDC single-rank)")
        if spec["max_total_pbs"] <= 0 or spec["max_cycles"] <= 0:
            raise ValueError("ENVELOPE_MUST_AUTHORIZE_AT_LEAST_ONE_BOUNDED_JOB")
        if spec["hold_architecture"] not in HOLD_ARCHITECTURES:
            raise ValueError("ENVELOPE_HOLD_ARCHITECTURE_UNREGISTERED: %r" % (spec["hold_architecture"],))
        _require_bool(spec["hold_datacheck_required"], "hold_datacheck_required")
        _require_bool(spec["forward_restart_datacheck_required"], "forward_restart_datacheck_required")
        try:
            frozen_uel = _validated_sha(spec["frozen_uel_sha256"], "frozen_uel_sha256")
        except ValueError as exc:
            raise ValueError("ENVELOPE_FROZEN_UEL_IDENTITY_INVALID: %s" % exc)
        if frozen_uel != FROZEN_UEL_SHA256:
            raise ValueError("ENVELOPE_FROZEN_UEL_IDENTITY_MISMATCH: only CE8D5EDC is qualified")
        if spec["hold_architecture"] == HOLD_ARCH_COMBINED:
            ok, why = combined_hold_enforcement_qualified(spec.get("combined_hold_enforcement"))
            if not ok:
                raise ValueError("ENVELOPE_COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED: %s" % why)
            if spec["max_hold_solves"] != 0:
                raise ValueError("ENVELOPE_COMBINED_MUST_NOT_ALLOCATE_HOLD_ONLY_SOLVES")
        # ORCH42-09: replace the fixed "datachecks + forward solves" check with the
        # derived required-jobs plan for the declared hold/forward architecture.
        plan = derive_cycle_job_plan(
            spec["hold_architecture"], spec["hold_datacheck_required"],
            spec["forward_restart_datacheck_required"], spec.get("combined_hold_enforcement"))
        cycles = spec["max_cycles"]
        min_dc = plan["required_datachecks"] * cycles
        min_hold = plan["required_hold_solves"] * cycles
        min_fwd = plan["required_forward_solves"] * cycles
        if spec["max_datachecks"] < min_dc:
            raise ValueError("ENVELOPE_INSUFFICIENT_DATACHECKS_FOR_DERIVED_JOBS: %d < %d" % (spec["max_datachecks"], min_dc))
        if spec["max_hold_solves"] < min_hold:
            raise ValueError("ENVELOPE_INSUFFICIENT_HOLD_SOLVES_FOR_DERIVED_JOBS: %d < %d" % (spec["max_hold_solves"], min_hold))
        if spec["max_forward_solves"] < min_fwd:
            raise ValueError("ENVELOPE_INSUFFICIENT_FORWARD_SOLVES_FOR_DERIVED_JOBS: %d < %d" % (spec["max_forward_solves"], min_fwd))
        if spec["max_total_pbs"] < min_dc + min_hold + min_fwd:
            raise ValueError("ENVELOPE_INSUFFICIENT_TOTAL_FOR_DERIVED_JOBS: %d < %d" % (
                spec["max_total_pbs"], min_dc + min_hold + min_fwd))
        for f in ("per_job_walltime_hours", "overall_campaign_walltime_hours", "hold_force_rel_pct_max",
                  "severance_rf_ratio", "residual_mech_kN", "residual_stationarity_kNmm",
                  "residual_projection_kNmm", "mpc_kinematic_error_mm", "damage_feasibility_tol"):
            _finite_pos(spec[f], f)
        # signed healing bound: must be finite and strictly negative (a tolerance, not a magnitude)
        nh = _finite_pos(-float(spec["no_healing_max"]), "no_healing_max")
        if float(spec["no_healing_max"]) >= 0:
            raise ValueError("ENVELOPE_FIELD_INVALID: no_healing_max must be negative")
        if not isinstance(spec["authorization_sha256"], str) or len(spec["authorization_sha256"]) != 64:
            raise ValueError("ENVELOPE_AUTHORIZATION_BINDING_REQUIRED")
        if not re.match(r"^[0-9a-fA-F]{64}$", spec["authorization_sha256"]):
            raise ValueError("ENVELOPE_AUTHORIZATION_BINDING_MALFORMED")
        self._spec = dict(spec)
        self._digest = hashlib.sha256(json.dumps(self._spec, sort_keys=True).encode()).hexdigest().upper()
        self.campaign_id = spec["campaign_id"]

    def require_live_authorization(self):
        """A5-V2-12: a placeholder (all-zero / single repeated nibble) authorization is never live-usable."""
        a = str(self._spec["authorization_sha256"]).upper()
        if len(set(a)) <= 1:
            raise ValueError("ENVELOPE_AUTHORIZATION_PLACEHOLDER: offline proposal is not an authorization")
        return a

    def cycle_job_plan(self):
        """ORCH42-09 derived per-cycle job plan for this envelope's declared architecture."""
        return derive_cycle_job_plan(
            self._spec["hold_architecture"], self._spec["hold_datacheck_required"],
            self._spec["forward_restart_datacheck_required"], self._spec.get("combined_hold_enforcement"))

    def required_jobs(self, initial_jobs=None):
        """Derived finite required-jobs accounting for max_cycles (never an authorization)."""
        return derive_campaign_accounting(
            self._spec["max_cycles"], self._spec["hold_architecture"],
            self._spec["hold_datacheck_required"], self._spec["forward_restart_datacheck_required"],
            self._spec.get("combined_hold_enforcement"), initial_jobs=initial_jobs)

    def get(self, k, default=None):
        return self._spec.get(k, default)

    def __getitem__(self, k):
        return self._spec[k]

    def __setitem__(self, k, v):
        raise TypeError("ENVELOPE_IMMUTABLE")

    def sha256(self):
        return self._digest

    def to_dict(self):
        return dict(self._spec)


def load_envelope(path):
    with open(path, "r", encoding="utf-8") as f:
        return CampaignEnvelope(json.load(f))


class CampaignLedger(object):
    """Append-only, fsync'd, single-writer ledger. Enforces unique transitions."""

    _ALLOWED = {("RESERVED", "SUBMITTED"), ("RESERVED", "ABANDONED"), ("SUBMITTED", "RUNNING"),
                ("SUBMITTED", "COMPLETED"), ("RUNNING", "COMPLETED"), ("COMPLETED", "HARVESTED"),
                # A5-V2-08: an ambiguous (ABANDONED) reservation may only be reconciled forward to
                # the authenticated existing job; it is never released back to a fresh submission.
                ("ABANDONED", "SUBMITTED")}

    def __init__(self, path):
        self.path = path
        self.lock_path = path + ".lock"
        self._entries = []
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        self._entries.append(json.loads(line))

    def _acquire(self):
        try:
            fd = os.open(self.lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise ValueError("LEDGER_SINGLE_WRITER_LOCK_HELD: %s" % self.lock_path)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)

    def _release(self):
        try:
            os.remove(self.lock_path)
        except OSError:
            pass

    def latest(self):
        latest = {}
        for e in self._entries:
            latest[e["key"]] = e
        return latest

    def state_of(self, key):
        e = self.latest().get(key)
        return e["event"] if e else None

    def counts(self):
        st = self.latest()
        c = {"RESERVED": 0, "SUBMITTED": 0, "RUNNING": 0, "COMPLETED": 0, "HARVESTED": 0, "ABANDONED": 0}
        for e in st.values():
            c[e["event"]] = c.get(e["event"], 0) + 1
        return c

    def consumed(self):
        """Authoritative consumed count = any key that reached SUBMITTED or beyond (reserved counts too)."""
        st = self.latest()
        return [e for e in st.values() if e["event"] in ("SUBMITTED", "RUNNING", "COMPLETED", "HARVESTED")]

    def reserved_or_consumed(self):
        st = self.latest()
        return [e for e in st.values() if e["event"] != "ABANDONED"]

    def transition(self, key, event, metadata=None):
        cur = self.state_of(key)
        if cur is None:
            if event != "RESERVED":
                raise ValueError("UNRESERVED_TRANSITION: %s -> %s" % (key, event))
        elif (cur, event) not in self._ALLOWED:
            raise ValueError("DUPLICATE_OR_INVALID_TRANSITION: %s %s -> %s" % (key, cur, event))
        rec = {"key": key, "event": event, "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "metadata": metadata or {}}
        self._acquire()
        try:
            # re-check under lock to prevent races
            if os.path.isfile(self.path):
                with open(self.path, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip():
                            e = json.loads(line)
                            if e["key"] == key:
                                cur = e["event"]
            if cur is not None and (cur, event) not in self._ALLOWED:
                raise ValueError("DUPLICATE_OR_INVALID_TRANSITION_UNDER_LOCK: %s %s -> %s" % (key, cur, event))
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")
                f.flush()
                os.fsync(f.fileno())
        finally:
            self._release()
        self._entries.append(rec)
        return rec


class ExecutionBackend(object):
    """Adapter boundary. The live adapter is the guarded entrypoint; tests use an interceptor."""

    def submit(self, manifest_path, reservation_key, job_kind):
        raise NotImplementedError

    def poll(self, job_id):
        raise NotImplementedError

    def harvest(self, job_id):
        raise NotImplementedError


class GuardedMode1Backend(ExecutionBackend):
    """Concrete adapter: Invoke-Mode1Execution.ps1 is the SOLE live route (never direct qsub).

    runner(cmd)      : executes the PowerShell entrypoint (injected; real subprocess in production)
    poller(job_id)   : returns scheduler dict {job_state, Exit_status} via guarded ssh (injected)
    harvester(job_id): returns harvested artifact paths/dict (injected)
    """

    def __init__(self, repo_root, runner, poller, harvester):
        self.repo = repo_root
        self.runner = runner
        self.poller = poller
        self.harvester = harvester

    def build_command(self, manifest_path):
        return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                os.path.join(self.repo, "scripts", "hpc", "Invoke-Mode1Execution.ps1"),
                "-ManifestPath", manifest_path]

    def submit(self, manifest_path, reservation_key, job_kind):
        cmd = self.build_command(manifest_path)
        out = self.runner(cmd)  # must parse real PBS id
        job_id = out.get("pbs_job_id") if isinstance(out, dict) else None
        if not job_id or str(job_id).upper() == "UNKNOWN":
            raise RuntimeError("SUBMISSION_RECEIPT_AMBIGUOUS: no authentic PBS id (never treat as success)")
        return {"pbs_job_id": job_id, "command": cmd}

    def poll(self, job_id):
        return self.poller(job_id)

    def harvest(self, job_id):
        return self.harvester(job_id)


class CampaignCheckpoint(object):
    """Atomic checkpoint store with SEPARATE candidate / rejected / accepted records (A5-05)."""

    def __init__(self, root):
        self.root = root
        self.state_path = os.path.join(root, "CAMPAIGN_STATE.json")
        self.accepted_path = os.path.join(root, "ACCEPTED_DONOR.json")
        self.promote_path = os.path.join(root, "PROMOTED_CYCLE.json")

    @staticmethod
    def _atomic(path, obj):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)

    def save_state(self, st):
        self._atomic(self.state_path, st)

    def load_state(self):
        if not os.path.isfile(self.state_path):
            return None
        with open(self.state_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def save_candidate(self, cyc, rec):
        self._atomic(os.path.join(self.root, "CYCLE_%02d_CANDIDATE.json" % cyc), rec)

    def reject(self, cyc, rec, reason):
        self._atomic(os.path.join(self.root, "CYCLE_%02d_REJECTED.json" % cyc),
                     {"cycle": cyc, "record": rec, "reason": reason})

    def accept(self, cyc, rec, state=None):
        # only called after ALL gates pass; single atomic record containing BOTH the accepted
        # donor bundle and the campaign state (A5-V2-10: no window where one is ahead of the other)
        obj = {"cycle": cyc,
               "donor": {"inp": rec["terminal_inp"], "npz": rec["terminal_npz"],
                         "inp_sha256": rec["terminal_inp_sha256"], "npz_sha256": rec["terminal_npz_sha256"]},
               "record": rec}
        if state is not None:
            obj["campaign_state"] = state
        self._atomic(self.accepted_path, obj)

    def promote(self, cyc, rec, state):
        """A5-V2-10: ONE atomic write carrying accepted donor + campaign state, then a promoting
        marker so a torn promotion is detectable and reconcilable on restart.

        The marker names the exact cycle being promoted; it is cleared only after the atomic
        promotion. A marker still present at startup means the previous invocation died inside
        the promotion window and reconcile_promotion() decides deterministically.
        """
        marker = {"cycle": int(cyc), "state_cycle": int(state.get("cycle", -1)),
                  "donor_inp_sha256": rec.get("terminal_inp_sha256"),
                  "donor_npz_sha256": rec.get("terminal_npz_sha256")}
        self._atomic(self.promote_path, marker)
        self.accept(cyc, rec, state=state)
        self._atomic(self.state_path, state)
        try:
            os.remove(self.promote_path)
        except OSError:
            pass

    def accepted(self):
        if not os.path.isfile(self.accepted_path):
            return None
        with open(self.accepted_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def reconcile_promotion(self):
        """Deterministic recovery after a torn promotion (A5-V2-10).

        Returns (state, action). If the promotion marker survives, the accepted pointer is the
        authority: it is either already the promoted cycle (finish by adopting the embedded
        campaign state) or not (the promotion never landed; drop the marker and keep the old
        state). No cycle is ever re-executed and no accepted pointer is ever rolled back.
        """
        st = self.load_state()
        if not os.path.isfile(self.promote_path):
            return st, "NO_PENDING_PROMOTION"
        with open(self.promote_path, "r", encoding="utf-8") as f:
            marker = json.load(f)
        acc = self.accepted()
        if acc is not None and int(acc.get("cycle", -1)) == int(marker.get("cycle", -2)):
            embedded = acc.get("campaign_state")
            if embedded is not None and st is not None and int(st.get("cycle", -1)) < int(embedded.get("cycle", -1)):
                self._atomic(self.state_path, embedded)
                st = embedded
            try:
                os.remove(self.promote_path)
            except OSError:
                pass
            return st, "PROMOTION_COMPLETED_FROM_ACCEPTED"
        try:
            os.remove(self.promote_path)
        except OSError:
            pass
        return st, "PROMOTION_NEVER_LANDED"


# ---- fail-closed scientific gates (A5-04, A5-08) ----
def _num(rec, key):
    if key not in rec or rec[key] is None:
        raise ValueError("GATE_EVIDENCE_MISSING: %s" % key)
    try:
        v = float(rec[key])
    except (TypeError, ValueError):
        raise ValueError("GATE_EVIDENCE_MALFORMED: %s" % key)
    if math.isnan(v) or math.isinf(v):
        raise ValueError("GATE_EVIDENCE_NONFINITE: %s" % key)
    return v


def _bool_true(rec, key):
    v = rec.get(key)
    if v is not True:
        raise ValueError("GATE_EVIDENCE_UNVERIFIED_OR_FALSE: %s=%r" % (key, v))
    return True


def _authenticated_sha(rec, key):
    """A5-V2-05: a hash is evidence only if it is 64 hex digits and not a placeholder."""
    v = rec.get(key)
    if not isinstance(v, str) or not _SHA_RE.match(v.upper()):
        raise ValueError("TERMINAL_HASH_MALFORMED_OR_MISSING: %s=%r" % (key, v))
    if len(set(v.upper())) <= 1:
        raise ValueError("TERMINAL_HASH_PLACEHOLDER: %s" % key)
    return v.upper()


# A5-V2-04 / ORCH42-09: gates mandatory for every record of the registered controller phase.
# HOLD now requires the full registered hold-acceptance evidence set; FORWARD requires
# authenticated prior hold acceptance; COMBINED requires the qualified enforcement predicate.
PHASE_GATES = {
    "DC": ("datacheck_passed",),
    "HOLD": ("hold_converged", "hold_load_matched", "hold_displacement_matches_registered",
             "hold_history_admissible", "hold_bounds_mapping_ok"),
    "FORWARD": ("forward_advanced", "terminal_frame_current", "hold_accepted"),
    "COMBINED": ("forward_advanced", "terminal_frame_current",
                 "combined_hold_enforcement_verified"),
}

HOLD_STATE_HASH_FIELDS = ("hold_donor_state_sha256", "hold_receiver_state_sha256", "hold_evidence_sha256")
EXTERNAL_PREDECESSOR_STR_FIELDS = ("adapter", "pbs_job_id", "reservation", "executed_manifest",
                                   "compliance_classification")


def _check_external_predecessor(ep, env, issues):
    """Fail-closed validation of the authenticated external-predecessor contract (clarification 1)."""
    def add(detail):
        issues.append({"category": "EXTERNAL_PREDECESSOR_BINDING_MISSING", "detail": detail})
    if not isinstance(ep, dict):
        add("external_predecessor binding missing")
        return
    for k in EXTERNAL_PREDECESSOR_STR_FIELDS:
        v = ep.get(k)
        if not isinstance(v, str) or not v.strip() or v.strip().upper() == "UNKNOWN":
            add("external_predecessor.%s missing or UNKNOWN" % k)
    if ep.get("adapter") != QUALIFIED_STANDALONE_SOLVE_ADAPTER:
        add("external_predecessor.adapter must be %s" % QUALIFIED_STANDALONE_SOLVE_ADAPTER)
    if ep.get("job_count") != 1:
        add("external_predecessor.job_count must be 1 (standalone SOLVE)")
    if ep.get("job_kind") != "SOLVE":
        add("external_predecessor.job_kind must be SOLVE")
    if ep.get("depends_on") != []:
        add("external_predecessor.depends_on must be [] (external predecessor, not a dummy bootstrap)")
    if ep.get("external_predecessor_required") is not True:
        add("external_predecessor.external_predecessor_required must be true")
    for key in ("receipt_sha256", "input_sha256", "uel_sha256"):
        try:
            _validated_sha(ep.get(key), key)
        except ValueError as exc:
            add("external_predecessor.%s" % exc)
    try:
        if str(ep.get("uel_sha256", "")).upper() != str(env["frozen_uel_sha256"]).upper():
            add("external_predecessor.uel_sha256 does not match frozen CE8D5EDC identity")
    except Exception:
        add("envelope frozen_uel_sha256 unavailable for predecessor binding")
    if type(ep.get("max_submissions")) is not int or ep.get("max_submissions") != 1:
        add("external_predecessor.max_submissions must be integer 1")
    if ep.get("retry") is not False:
        add("external_predecessor.retry must be false (no automatic retries)")


def evaluate_solve_preconditions(preconditions, env, phase):
    """ORCH42-09 fail-closed preconditions for ANY numerical SOLVE launch.

    Every SOLVE requires:
      * exact Decision A identity matching the envelope authorization_sha256 (live, non-placeholder);
      * an authenticated standalone external-predecessor binding (clarification 1 contract);
      * for FORWARD: authenticated hold acceptance evidence from an accepted HOLD result;
      * for COMBINED: a qualified pre-Step-2 hold-enforcement predicate in the envelope.
    """
    issues = []
    if phase not in SOLVE_PHASES:
        issues.append({"category": "SOLVE_PRECONDITION_MISSING",
                       "detail": "unregistered SOLVE phase: %r" % (phase,)})
        return issues
    if not isinstance(preconditions, dict):
        issues.append({"category": "SOLVE_PRECONDITION_MISSING",
                       "detail": "solve precondition context missing"})
        return issues

    # Decision A exact identity must be present and match the envelope binding.
    env_auth = None
    try:
        env_auth = env.require_live_authorization()
    except ValueError as exc:
        issues.append({"category": "DECISION_A_IDENTITY_MISSING", "detail": str(exc)})
    try:
        provided = _authenticated_sha(preconditions, "decision_a_sha256")
        if env_auth is not None and provided != env_auth:
            issues.append({"category": "DECISION_A_IDENTITY_MISSING",
                           "detail": "decision_a_sha256 does not match envelope authorization identity"})
    except ValueError as exc:
        issues.append({"category": "DECISION_A_IDENTITY_MISSING", "detail": str(exc)})

    _check_external_predecessor(preconditions.get("external_predecessor"), env, issues)

    if phase == PHASE_FORWARD:
        ha = preconditions.get("hold_acceptance")
        if not isinstance(ha, dict):
            issues.append({"category": "HOLD_ACCEPTANCE_FAILED",
                           "detail": "hold acceptance evidence missing before forward SOLVE"})
        else:
            try:
                _bool_true(ha, "hold_accepted")
            except ValueError as exc:
                issues.append({"category": "HOLD_ACCEPTANCE_FAILED", "detail": str(exc)})
            for key in HOLD_STATE_HASH_FIELDS:
                try:
                    _authenticated_sha(ha, key)
                except ValueError as exc:
                    issues.append({"category": "HOLD_ACCEPTANCE_FAILED", "detail": str(exc)})
            if (ha.get("hold_donor_state_sha256") and ha.get("hold_receiver_state_sha256")
                    and str(ha.get("hold_donor_state_sha256")).upper() == str(ha.get("hold_receiver_state_sha256")).upper()):
                issues.append({"category": "HOLD_ACCEPTANCE_FAILED",
                               "detail": "hold donor and receiver state identities must differ"})
    elif phase == PHASE_COMBINED:
        ok, why = combined_hold_enforcement_qualified(env.get("combined_hold_enforcement"))
        if not ok:
            issues.append({"category": "COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED", "detail": why})
    return issues


def evaluate_hold_acceptance(hold_rec, env):
    """ORCH42-09 mandatory hold acceptance gate (failing hold blocks forward advancement).

    Evaluates the actual terminal hold-stage record against the registered numerical gates
    and requires authenticated donor/receiver hold-state identities. Returns blocking issues;
    an empty list is the only admissible result before any forward materialization.
    """
    issues = []
    if not isinstance(hold_rec, dict):
        return [{"category": "HOLD_ACCEPTANCE_FAILED", "detail": "hold record missing"}]
    if hold_rec.get("phase") != PHASE_HOLD:
        issues.append({"category": "HOLD_ACCEPTANCE_FAILED",
                       "detail": "hold stage record phase must be HOLD, got %r" % (hold_rec.get("phase"),)})
    issues.extend(evaluate_gates(hold_rec, env))
    for key in HOLD_STATE_HASH_FIELDS:
        try:
            _authenticated_sha(hold_rec, key)
        except ValueError as exc:
            issues.append({"category": "HOLD_ACCEPTANCE_FAILED", "detail": str(exc)})
    if (hold_rec.get("hold_donor_state_sha256") and hold_rec.get("hold_receiver_state_sha256")
            and str(hold_rec.get("hold_donor_state_sha256")).upper() == str(hold_rec.get("hold_receiver_state_sha256")).upper()):
        issues.append({"category": "HOLD_ACCEPTANCE_FAILED",
                       "detail": "hold donor and receiver state identities must differ"})
    return issues


def evaluate_gates(rec, env):
    """Returns list of blocking issues. Any missing/malformed/non-finite evidence is blocking."""
    issues = []
    def check(fn, category):
        try:
            fn()
        except ValueError as exc:
            issues.append({"category": category, "detail": str(exc)})
    check(lambda: _bool_true(rec, "predecessor_authenticated"), "INCORRECT_DONOR_STATE")
    check(lambda: _bool_true(rec, "transfer_ok"), "TRANSFER_INTEGRITY")
    # A5-V2-04: force continuity is MANDATORY for every cycle (missing field is blocking)
    def hf():
        v = abs(_num(rec, "hold_force_diff_pct"))
        if v > env["hold_force_rel_pct_max"]:
            raise ValueError("FORCE_CONTINUITY_FAIL %.4f%% > %.4f%%" % (v, env["hold_force_rel_pct_max"]))
    check(hf, "FORCE_CONTINUITY_FAIL")
    check(lambda: _bool_true(rec, "energy_ok"), "ENERGY_CONTINUITY_FAIL")
    check(lambda: _bool_true(rec, "mesh_valid"), "INVALID_RECEIVER_MESH")
    check(lambda: _bool_true(rec, "no_healing_ok"), "NO_HEALING_VIOLATION")
    def nh():
        v = _num(rec, "min_delta_d")
        if v < env["no_healing_max"]:
            raise ValueError("NO_HEALING_VIOLATION min_delta_d=%.3e" % v)
    check(nh, "NO_HEALING_VIOLATION")
    def res(k, name, cat):
        def inner():
            v = abs(_num(rec, k))
            if v > env[name]:
                raise ValueError("RESIDUAL_FAIL %s=%.3e > %.3e" % (k, v, env[name]))
        check(inner, cat)
    res("mech_residual_kN", "residual_mech_kN", "SOLVER_DIVERGENCE")
    res("stationarity_residual_kNmm", "residual_stationarity_kNmm", "SOLVER_DIVERGENCE")
    res("projection_residual_kNmm", "residual_projection_kNmm", "SOLVER_DIVERGENCE")
    res("mpc_kinematic_error_mm", "mpc_kinematic_error_mm", "SOLVER_DIVERGENCE")
    res("feasibility", "damage_feasibility_tol", "SOLVER_DIVERGENCE")
    # A5-V2-04: phase-specific mandatory evidence. The phase must be one of the registered
    # controller phases; an unknown/absent phase is blocking (never "no gates apply").
    phase = rec.get("phase")
    if phase not in PHASE_GATES:
        issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                       "detail": "unregistered or missing controller phase: %r" % (phase,)})
    else:
        for key in PHASE_GATES[phase]:
            check(lambda k=key: _bool_true(rec, k), "MISSING_EXECUTION_EVIDENCE")
    # ORCH42-09: phase-specific authenticated evidence beyond booleans.
    if phase == PHASE_HOLD:
        for key in HOLD_STATE_HASH_FIELDS:
            check(lambda k=key: _authenticated_sha(rec, k), "HOLD_ACCEPTANCE_FAILED")
        if (rec.get("hold_donor_state_sha256") and rec.get("hold_receiver_state_sha256")
                and str(rec.get("hold_donor_state_sha256")).upper() == str(rec.get("hold_receiver_state_sha256")).upper()):
            issues.append({"category": "HOLD_ACCEPTANCE_FAILED",
                           "detail": "hold donor and receiver state identities must differ"})
    elif phase == PHASE_FORWARD:
        check(lambda: _authenticated_sha(rec, "hold_evidence_sha256"), "HOLD_ACCEPTANCE_FAILED")
    elif phase == PHASE_COMBINED:
        ok, why = combined_hold_enforcement_qualified(env.get("combined_hold_enforcement"))
        if not ok:
            issues.append({"category": "COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED", "detail": why})
    # terminal identity required (no silent fallback) and hash-authenticated (A5-V2-05)
    for k in ("terminal_inp", "terminal_npz", "terminal_inp_sha256", "terminal_npz_sha256",
              "terminal_step", "terminal_increment"):
        if rec.get(k) in (None, ""):
            issues.append({"category": "MISSING_EXECUTION_EVIDENCE", "detail": "terminal identity missing: %s" % k})
    for sha_key in ("terminal_inp_sha256", "terminal_npz_sha256"):
        check(lambda k=sha_key: _authenticated_sha(rec, k), "UEL_OR_INPUT_IDENTITY")
    for path_key, sha_key in (("terminal_inp", "terminal_inp_sha256"), ("terminal_npz", "terminal_npz_sha256")):
        p = rec.get(path_key)
        if p and os.path.isfile(p):
            actual = file_sha256(p)
            if actual != str(rec.get(sha_key, "")).upper():
                issues.append({"category": "UEL_OR_INPUT_IDENTITY",
                               "detail": "terminal hash mismatch %s: %s != %s" % (path_key, actual, rec.get(sha_key))})
        elif p and not str(p).startswith("synthetic://"):
            # offline synthetic identities are opaque names; anything else must be a real artifact
            issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                           "detail": "terminal artifact not retrievable: %s" % p})
    # A5-V2-05: donor binding - the record must carry the donor it was derived from and it must
    # equal the accepted predecessor identity (no future-frame leakage, no silent donor fallback).
    donor = rec.get("donor_bundle")
    if not isinstance(donor, dict):
        issues.append({"category": "INCORRECT_DONOR_STATE", "detail": "donor_bundle missing"})
    else:
        for k in ("inp", "npz", "inp_sha256", "npz_sha256"):
            if donor.get(k) in (None, ""):
                issues.append({"category": "INCORRECT_DONOR_STATE", "detail": "donor_bundle.%s missing" % k})
        if str(donor.get("inp_sha256", "")).upper() == str(rec.get("terminal_inp_sha256", "")).upper() and donor.get("inp_sha256"):
            issues.append({"category": "INCORRECT_DONOR_STATE",
                           "detail": "future-frame leakage: donor inp == terminal inp"})
    try:
        step = int(rec.get("terminal_step"))
        inc = int(rec.get("terminal_increment"))
        if step < 0 or inc < 0:
            raise ValueError("negative")
    except (TypeError, ValueError):
        issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                       "detail": "terminal_step/terminal_increment must be non-negative integers"})
    return issues


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest().upper()


def severance_verified(rec, env):
    """Both registered criteria (A5-V2-11): 0 <= RF ratio < threshold AND authenticated topology.

    Accepts the existing evaluator's authentic field `reaches_true_right_boundary`
    (stage_m3_orchestrator_fixed.evaluate_topological_connected_crack) as the topology
    criterion; a bare caller-supplied boolean is not sufficient without its bound
    state hash and manifold verification.
    """
    try:
        ratio = float(rec.get("severance_rf_ratio"))
    except (TypeError, ValueError):
        return False, {"reason": "SEVERANCE_EVIDENCE_MISSING"}
    if math.isnan(ratio) or math.isinf(ratio) or ratio < 0:
        return False, {"reason": "SEVERANCE_EVIDENCE_INVALID", "ratio": ratio}
    # A5-V2-11: the ratio must come from authenticated force data with a valid peak denominator
    rf2 = rec.get("rf2_rp_kN")
    peak = rec.get("peak_rf_kN")
    try:
        rf2f, peakf = float(rf2), float(peak)
        if not (math.isfinite(rf2f) and math.isfinite(peakf)) or peakf <= 0 or rf2f < 0:
            raise ValueError("invalid force data")
    except (TypeError, ValueError):
        return False, {"reason": "SEVERANCE_FORCE_DATA_UNAUTHENTICATED", "rf2_rp_kN": rf2, "peak_rf_kN": peak}
    topo = rec.get("topology") or {}
    authenticated = (topo.get("reaches_true_right_boundary") is True
                     and bool(topo.get("bound_state_sha256"))
                     and topo.get("manifold_boundary_loops_verified") is True)
    if not authenticated:
        return False, {"reason": "CONNECTIVITY_NOT_AUTHENTICATED", "topology": topo}
    if ratio >= env["severance_rf_ratio"]:
        return False, {"reason": "RF_RATIO_NOT_BELOW_THRESHOLD", "ratio": ratio}
    return True, {"ratio": ratio, "topology": topo, "rf2_rp_kN": rf2f, "peak_rf_kN": peakf}


NONBLOCKING_CATEGORIES = ("REPORT_FORMATTING", "REDUNDANT_DIAGNOSTIC", "OPTIONAL_VISUALIZATION", "PERFORMANCE_OPPORTUNITY")
BLOCKING_CATEGORIES = ("INCORRECT_DONOR_STATE", "TRANSFER_INTEGRITY", "NO_HEALING_VIOLATION", "FORCE_CONTINUITY_FAIL",
                       "ENERGY_CONTINUITY_FAIL", "INVALID_RECEIVER_MESH", "SOLVER_DIVERGENCE", "MISSING_EXECUTION_EVIDENCE",
                       "UEL_OR_INPUT_IDENTITY", "DUPLICATE_SUBMISSION_RISK", "CORRUPTED_CHECKPOINT",
                       "HOLD_ACCEPTANCE_FAILED", "COMBINED_HOLD_ENFORCEMENT_NOT_QUALIFIED",
                       "EXTERNAL_PREDECESSOR_BINDING_MISSING", "DECISION_A_IDENTITY_MISSING",
                       "SOLVE_PRECONDITION_MISSING", "UNAUTHORIZED_JOB_SLOT",
                       "ARCHITECTURE_NOT_ADMISSIBLE_UNDER_FROZEN_UEL")


class Case3CampaignOrchestrator(object):
    def __init__(self, envelope, backend, campaign_root, cycle_fn=None):
        self.env = envelope if isinstance(envelope, CampaignEnvelope) else CampaignEnvelope(envelope)
        self.backend = backend
        self.root = campaign_root
        os.makedirs(campaign_root, exist_ok=True)
        self.ledger = CampaignLedger(os.path.join(campaign_root, "CAMPAIGN_LEDGER.jsonl"))
        self.ckpt = CampaignCheckpoint(campaign_root)
        self.cycle_fn = cycle_fn
        self.issues = []
        self.operative_dependency = operative_dependency_for_env(
            self.env, repo_root=self.env.get("repository_root"))

    def evaluate_operative_dependency(self):
        return self.operative_dependency

    # ---- budget (A5-02, ORCH42-09 phase-based) ----
    def _budget(self):
        # A5-V2-07: ABANDONED reservations still count (a scheduler job may exist); only an owner
        # reconciliation that proves no job exists may release them.
        b = {"datachecks": 0, "hold_solves": 0, "forward_solves": 0, "combined_solves": 0,
             "solves": 0, "total": 0}
        for e in self.ledger.latest().values():
            meta = e["metadata"]
            kind = meta.get("kind")
            if kind == "DATACHECK":
                b["datachecks"] += 1
            elif kind == "SOLVE":
                phase = meta.get("phase")
                if phase not in SOLVE_PHASES:
                    raise ValueError("LEDGER_SOLVE_PHASE_UNREGISTERED: %r (fail-closed accounting)" % (phase,))
                b["solves"] += 1
                if phase == PHASE_HOLD:
                    b["hold_solves"] += 1
                elif phase == PHASE_FORWARD:
                    b["forward_solves"] += 1
                else:  # COMBINED advances Step-2 and consumes the forward cap
                    b["combined_solves"] += 1
                    b["forward_solves"] += 1
            elif kind is not None:
                raise ValueError("LEDGER_JOB_KIND_UNREGISTERED: %r" % (kind,))
            b["total"] += 1
        return b

    def _check_budget(self, kind, phase=None):
        b = self._budget()
        if b["total"] >= self.env["max_total_pbs"]:
            raise ValueError("BUDGET_EXHAUSTED_TOTAL %d/%d" % (b["total"], self.env["max_total_pbs"]))
        if kind == "DATACHECK":
            if b["datachecks"] >= self.env["max_datachecks"]:
                raise ValueError("BUDGET_EXHAUSTED_DATACHECK %d/%d" % (b["datachecks"], self.env["max_datachecks"]))
        elif kind == "SOLVE":
            if phase == PHASE_HOLD:
                if b["hold_solves"] >= self.env["max_hold_solves"]:
                    raise ValueError("BUDGET_EXHAUSTED_HOLD_SOLVE %d/%d" % (b["hold_solves"], self.env["max_hold_solves"]))
            elif phase in (PHASE_FORWARD, PHASE_COMBINED):
                if b["forward_solves"] >= self.env["max_forward_solves"]:
                    raise ValueError("BUDGET_EXHAUSTED_SOLVE %d/%d" % (b["forward_solves"], self.env["max_forward_solves"]))
            else:
                raise ValueError("SOLVE_PHASE_REQUIRED")
        else:
            raise ValueError("JOB_KIND_UNREGISTERED: %r" % (kind,))

    # ---- execution with durable reservation (A5-07) ----
    def submit_once(self, key, kind, manifest_path, phase=None, preconditions=None):
        """Submit exactly once with phase accounting and fail-closed SOLVE preconditions.

        DATACHECK and SOLVE both require an explicit phase (HOLD/FORWARD/COMBINED). A SOLVE
        additionally requires evaluated preconditions: exact Decision A identity, authenticated
        external-predecessor binding and (FORWARD) accepted hold evidence. No automatic retry:
        an ambiguous submission is durably ABANDONED and consumes allowance until reconciled.
        """
        if kind not in ("DATACHECK", "SOLVE"):
            raise ValueError("JOB_KIND_UNREGISTERED: %r" % (kind,))
        if phase not in SOLVE_PHASES:
            raise ValueError("JOB_PHASE_REQUIRED: %s requires phase in %r" % (kind, SOLVE_PHASES))
        dep = self.evaluate_operative_dependency()
        if not dep.get("qualified"):
            oid = _operative_dependency_module()
            raise oid.OperativeIrreversibilityDependencyError(
                dep.get("issues", []))
        if kind == "SOLVE":
            pre_issues = evaluate_solve_preconditions(preconditions, self.env, phase)
            if pre_issues:
                raise ValueError("SOLVE_PRECONDITIONS_FAILED: %s" % pre_issues[0]["detail"])
        if self.ledger.state_of(key) is not None:
            raise ValueError("DUPLICATE_SUBMISSION_REJECTED: %s (reconcile, never resubmit)" % key)
        self._check_budget(kind, phase)
        self.ledger.transition(key, "RESERVED", {"kind": kind, "phase": phase, "manifest": manifest_path})
        try:
            receipt = self.backend.submit(manifest_path, key, kind)
            if not receipt or not receipt.get("pbs_job_id") or str(receipt["pbs_job_id"]).upper() == "UNKNOWN":
                raise RuntimeError("SUBMISSION_RECEIPT_AMBIGUOUS: never treat as success")
        except Exception as exc:
            # A5-V2-07/08: keep the reservation consuming budget; record the ambiguity so the
            # owner can reconcile the real job. Capacity is never released on a comms exception.
            self.ledger.transition(key, "ABANDONED", {"kind": kind, "phase": phase,
                                                     "reason": "ambiguous_submission_outcome",
                                                     "exception": repr(exc)})
            raise
        self.ledger.transition(key, "SUBMITTED", {"pbs_job_id": receipt["pbs_job_id"],
                                                  "kind": kind, "phase": phase})
        return receipt

    def reconcile_job(self, key, poller, observed_job_id=None):
        """A5-V2-08: resolve an ambiguous reservation by polling the authenticated existing job.

        Never resubmits. `observed_job_id` is the authentic PBS id established by the owner from
        the scheduler (an ambiguous submission carries no receipt). A job proven to exist is
        promoted to SUBMITTED with its authentic id; an unknown/absent job stays unresolved
        (budget still consumed) and is reported to the owner.
        """
        st = self.ledger.state_of(key)
        if st not in ("RESERVED", "ABANDONED"):
            return {"status": st or "NO_RESERVATION", "key": key}
        meta = self.ledger.latest()[key]["metadata"]
        existing = observed_job_id or meta.get("pbs_job_id")
        if not existing:
            return {"status": "AMBIGUOUS_NEEDS_OWNER_RECONCILIATION", "key": key}
        observed = poller(existing) or {}
        if str(observed.get("job_id", existing)) != str(existing):
            return {"status": "RECONCILIATION_IDENTITY_MISMATCH", "key": key,
                    "expected": existing, "observed": observed.get("job_id")}
        if observed.get("job_state") in (None, "UNKNOWN", "U"):
            return {"status": "AMBIGUOUS_NO_AUTHENTIC_SCHEDULER_STATE", "key": key,
                    "pbs_job_id": existing, "observed": observed}
        self.ledger.transition(key, "SUBMITTED", {"pbs_job_id": existing, "kind": meta.get("kind"),
                                                "phase": meta.get("phase"), "reconciled": True})
        return {"status": "RECONCILED_SUBMITTED", "key": key, "pbs_job_id": existing, "observed": observed}

    def reconcile_all(self, poller):
        """Reconcile every unresolved reservation; used at resume before any new submission."""
        out = []
        for key, e in sorted(self.ledger.latest().items()):
            if e["event"] in ("RESERVED", "ABANDONED"):
                out.append(self.reconcile_job(key, poller))
        return out

    # ---- A5-V2-03: submission evidence ----
    def cycle_submission_evidence(self, cyc):
        """Return {key: pbs_job_id} only for ledger entries that really reached SUBMITTED for this cycle."""
        prefix = "%s-C%02d-" % (self.env.campaign_id, cyc)
        out = {}
        for key, e in self.ledger.latest().items():
            if key.startswith(prefix) and e["event"] in ("SUBMITTED", "RUNNING", "COMPLETED", "HARVESTED"):
                out[key] = e["metadata"].get("pbs_job_id")
        return out

    def verify_cycle_submission(self, cyc, rec):
        """A5-V2-03 / ORCH42-09: a cycle record is admissible only if every derived phase slot
        was actually submitted through submit_once for this exact cycle.

        The required slots come from the envelope's derived hold/forward job plan (never the
        fixed DATACHECK+SOLVE assumption). Synthetic/offline test cycles must explicitly set
        evidence["offline_synthetic"] = True; that path is never the executable one.
        """
        ev = rec.get("evidence") or {}
        if ev.get("offline_synthetic") is True or rec.get("offline_synthetic") is True:
            return []
        plan = self.env.cycle_job_plan()
        prefix = "%s-C%02d-" % (self.env.campaign_id, cyc)
        actual = self.cycle_submission_evidence(cyc)
        slots = {}
        for key in actual:
            if key.startswith(prefix):
                slots[key[len(prefix):]] = key
        required_slots = [j["slot"] for j in plan["jobs"]]
        issues = []
        for slot in required_slots:
            if slot not in slots:
                issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                               "detail": "cycle %d has no %s submission in the ledger" % (cyc, slot)})
        for slot in slots:
            if slot not in required_slots:
                issues.append({"category": "UNAUTHORIZED_JOB_SLOT",
                               "detail": "cycle %d ledger has unauthorized slot %s" % (cyc, slot)})
        declared = rec.get("cycle_jobs")
        if not isinstance(declared, dict):
            issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                           "detail": "cycle %d declares no guarded job receipts" % cyc})
        else:
            for slot in required_slots:
                key = prefix + slot
                if key not in declared:
                    issues.append({"category": "MISSING_EXECUTION_EVIDENCE",
                                   "detail": "cycle %d job receipts do not declare required slot %s" % (cyc, slot)})
            for key, job_id in declared.items():
                if actual.get(key) != job_id:
                    issues.append({"category": "DUPLICATE_SUBMISSION_RISK",
                                   "detail": "declared job %s=%s not in ledger (%s)" % (key, job_id, actual.get(key))})
        return issues

    # ---- main loop ----
    def _state(self):
        return self.ckpt.load_state() or {"cycle": 0, "state": "INIT", "history": [], "accepted_cycles": 0}

    def _envelope_left(self, st):
        return st["cycle"] < self.env["max_cycles"]

    def _remaining_deadline_s(self, st):
        """A5-V2-09: remaining seconds of the ABSOLUTE campaign deadline (persisted start)."""
        started_utc = st.get("campaign_started_utc")
        if not started_utc:
            return None
        started = calendar.timegm(time.strptime(started_utc, "%Y-%m-%dT%H:%M:%SZ"))
        return float(self.env["overall_campaign_walltime_hours"]) * 3600.0 - (time.time() - started)

    def _deadline_check(self, st, extra_remaining_s=None):
        remaining = self._remaining_deadline_s(st)
        if remaining is None:
            return False, {"deadline_s": None, "started": None, "remaining_s": None}
        if extra_remaining_s is not None:
            remaining = min(remaining, extra_remaining_s)
        return remaining <= 0, {"deadline_s": float(self.env["overall_campaign_walltime_hours"]) * 3600.0,
                                "started": st["campaign_started_utc"], "remaining_s": remaining}

    def run(self, initial_donor, max_cycles=None, deadline_s=None):
        # A5-V2-10: reconcile a torn promotion BEFORE reading state; the accepted pointer is authority
        st, promo = self.ckpt.reconcile_promotion()
        st = st or {"cycle": 0, "state": "INIT", "history": [], "accepted_cycles": 0}
        if st["state"] == "TERMINATED_BLOCKER":
            # A5-V2-08: recovery is wired to authenticated reconciliation, never to blind replay
            st["state"] = "INIT"
            st["resumed_from_blocker"] = int(st.get("resumed_from_blocker", 0)) + 1
            if self.backend is not None and hasattr(self.backend, "poll"):
                st["reconciliation"] = self.reconcile_all(self.backend.poll)
            self.ckpt.save_state(st)
        if st["state"] in TERMINAL_STATES:
            return st, st["history"]
        # A5-V2-09: deadline persisted across restarts (not reset per invocation)
        if st.get("campaign_started_utc") is None:
            st["campaign_started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self.ckpt.save_state(st)
        run_t0 = time.time()
        dep = self.evaluate_operative_dependency()
        if not dep.get("qualified"):
            st["state"] = "TERMINATED_GATE_FAILED"
            st["terminal_reason"] = (dep.get("issues") or [
                {"category": "OPERATIVE_IRREVERSIBILITY_DEPENDENCY_UNQUALIFIED",
                 "detail": "shared operative interface unqualified"}])[0]
            st["operative_irreversibility_dependency"] = dep
            self.issues.extend(dep.get("issues", []))
            self.ckpt.save_state(st)
            return st, st["history"]
        limit = min(max_cycles or self.env["max_cycles"], self.env["max_cycles"])
        donor = st.get("accepted_donor_bundle") or initial_donor
        while self._envelope_left(st) and st["cycle"] < limit:
            extra = (float(deadline_s) - (time.time() - run_t0)) if deadline_s is not None else None
            expired, dl = self._deadline_check(st, extra_remaining_s=extra)
            if expired:
                st["state"] = "TERMINATED_DEADLINE"
                st["terminal_reason"] = dl
                self.ckpt.save_state(st)
                break
            cyc = st["cycle"]
            st["inflight_cycle"] = cyc
            self.ckpt.save_state(st)
            try:
                rec = self.cycle_fn(cyc, donor) if self.cycle_fn else self._backend_cycle(cyc, donor)
            except Exception as exc:
                st["state"] = "TERMINATED_BLOCKER"
                st["terminal_reason"] = {"exception": repr(exc),
                                         "resume": "authenticated existing job polled/harvested; no resubmission"}
                self.ckpt.save_state(st)
                return st, st["history"]
            self.ckpt.save_candidate(cyc, rec)
            # A5-V2-03: no cycle record is accepted without submit_once evidence for that cycle
            issues = (list(rec.get("issues", [])) + self.verify_cycle_submission(cyc, rec)
                      + evaluate_gates(rec, self.env))
            blocking = [i for i in issues if i["category"] in BLOCKING_CATEGORIES]
            nonblocking = [i for i in issues if i["category"] in NONBLOCKING_CATEGORIES]
            unknown = [i for i in issues if i["category"] not in BLOCKING_CATEGORIES and i["category"] not in NONBLOCKING_CATEGORIES]
            self.issues.extend(issues)
            st["history"].append({"cycle": cyc, "record": rec, "blocking": blocking,
                                  "nonblocking": nonblocking, "unknown": unknown})
            if blocking or unknown:
                self.ckpt.reject(cyc, rec, (blocking or unknown)[0])
                st["state"] = "TERMINATED_GATE_FAILED"
                st["terminal_reason"] = (blocking or unknown)[0]
                self.ckpt.save_state(st)
                break
            severed, sev_ev = severance_verified(rec, self.env)
            # A5-V2-06: propagate the COMPLETE accepted bundle (inp + npz + both hashes)
            donor = {"inp": rec["terminal_inp"], "npz": rec["terminal_npz"],
                     "inp_sha256": rec["terminal_inp_sha256"], "npz_sha256": rec["terminal_npz_sha256"]}
            st["accepted_donor_bundle"] = donor
            st["accepted_cycles"] = cyc + 1
            st["cycle"] = cyc + 1
            st["state"] = "INIT"
            if severed:
                st["state"] = "TERMINATED_SEVERED"
                st["terminal_reason"] = sev_ev
            # A5-V2-10: accepted donor + campaign state promoted in ONE transaction
            self.ckpt.promote(cyc, rec, st)
            if severed:
                break
        if st["state"] not in TERMINAL_STATES:
            st["state"] = "TERMINATED_ENVELOPE_EXHAUSTED"
            st["terminal_reason"] = {"cycles": st["cycle"]}
            self.ckpt.save_state(st)
        return st, st["history"]

    def _cycle_plan(self):
        return self.env.cycle_job_plan()

    def _backend_cycle(self, cyc, donor):
        """Concrete phase-aware cycle (A5-V2-02, ORCH42-09).

        Jobs are driven exclusively by the derived phase plan:
          SEPARATE: HOLD_DC? -> HOLD_SOLVE -> (mandatory hold acceptance gate)
                    -> FORWARD_DC? -> FORWARD_SOLVE
          COMBINED: COMBINED_DC? -> COMBINED_SOLVE (only when the envelope carries an
                    explicit qualified pre-Step-2 hold-enforcement predicate)
        A failing hold gate or a missing SOLVE precondition returns blocking issues and
        NEVER submits any later phase. Every submission is ledgered once via submit_once.
        donor: dict {inp, npz, inp_sha256, npz_sha256} or path string (authenticated by preparer).
        """
        if self.backend is None or not hasattr(self.backend, "prepare"):
            raise ValueError("BACKEND_NOT_WIRED: adapter must expose prepare/submit/poll/harvest")
        # ORCH44-A5-15: explicit architecture feasibility gate before any cycle preparation.
        # Production-equivalent backends must never prepare/advance a route that is not
        # admissible with the frozen UEL identity (Agent 6 BLK-A6-01).
        if getattr(self.backend, "PRODUCTION_EQUIVALENT_BACKEND", False):
            feas = evaluate_architecture_feasibility(self.env)
            if feas:
                return {"issues": feas}
        plan = self._cycle_plan()
        d_inp = donor["inp"] if isinstance(donor, dict) else donor
        d_npz = donor.get("npz") if isinstance(donor, dict) else None
        prepared = self.backend.prepare(cyc, d_inp, d_npz)
        if not prepared.get("ok"):
            issues = prepared.get("issues")
            if not isinstance(issues, list) or not issues:
                issues = [{"category": "INVALID_RECEIVER_MESH",
                           "detail": prepared.get("reason", "prepare failed")}]
            return {"issues": issues}
        jobs = prepared.get("jobs")
        if not isinstance(jobs, dict):
            return {"issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                "detail": "prepared job mapping missing for derived phase plan"}]}
        solve_pre = prepared.get("solve_preconditions")
        if not isinstance(solve_pre, dict):
            solve_pre = {}
        prefix = "%s-C%02d-" % (self.env.campaign_id, cyc)
        cycle_jobs = {}
        hold_acceptance_evidence = None
        final_rec = None
        for spec in plan["jobs"]:
            slot = spec["slot"]
            key = prefix + slot
            entry = jobs.get(slot)
            manifest = entry.get("manifest") if isinstance(entry, dict) else entry
            if not isinstance(manifest, str) or not manifest:
                return {"issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                    "detail": "missing manifest for derived slot %s" % slot}]}
            # A5-V2-08: never submit blindly over an unresolved reservation from a previous attempt
            if self.ledger.state_of(key) in ("RESERVED", "ABANDONED"):
                rec = self.reconcile_job(key, self.backend.poll)
                if rec["status"] != "RECONCILED_SUBMITTED":
                    return {"issues": [{"category": "DUPLICATE_SUBMISSION_RISK",
                                        "detail": "unresolved reservation %s: %s" % (key, rec["status"])}]}
            # Mandatory hold gate: no forward-phase job exists before hold acceptance.
            if spec.get("requires_hold_acceptance") and hold_acceptance_evidence is None:
                return {"issues": [{"category": "HOLD_ACCEPTANCE_FAILED",
                                    "detail": "forward slot %s blocked: hold acceptance not established" % slot}]}
            preconditions = None
            if spec["kind"] == "SOLVE":
                raw_pre = solve_pre.get(slot)
                if not isinstance(raw_pre, dict):
                    return {"issues": [{"category": "SOLVE_PRECONDITION_MISSING",
                                        "detail": "missing solve_preconditions for derived slot %s" % slot}]}
                preconditions = dict(raw_pre)
                if spec.get("requires_hold_acceptance"):
                    preconditions["hold_acceptance"] = dict(hold_acceptance_evidence)
                pre_issues = evaluate_solve_preconditions(preconditions, self.env, spec["phase"])
                if pre_issues:
                    return {"issues": pre_issues}
            if self.ledger.state_of(key) is None:
                if spec["kind"] == "DATACHECK":
                    receipt = self.submit_once(key, "DATACHECK", manifest, phase=spec["phase"])
                else:
                    receipt = self.submit_once(key, "SOLVE", manifest, phase=spec["phase"],
                                               preconditions=preconditions)
                pbs_job_id = receipt["pbs_job_id"]
            else:
                pbs_job_id = self.ledger.latest()[key]["metadata"].get("pbs_job_id")
                if not pbs_job_id:
                    return {"issues": [{"category": "DUPLICATE_SUBMISSION_RISK",
                                        "detail": "submitted slot %s has no authentic PBS id" % slot}]}
            cycle_jobs[key] = pbs_job_id
            out = self._await(pbs_job_id)
            if spec["kind"] == "DATACHECK":
                if not out.get("datacheck_passed"):
                    return {"issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                        "detail": "datacheck %s not passed: %s" % (slot, out.get("reason"))}]}
                continue
            if not out.get("solve_completed"):
                return {"issues": [{"category": "SOLVER_DIVERGENCE",
                                    "detail": "solve %s failed: %s" % (slot, out.get("reason", "solve failed"))}]}
            harvested = self.backend.harvest(pbs_job_id)
            if spec["phase"] == PHASE_HOLD:
                hold_issues = evaluate_hold_acceptance(harvested, self.env)
                if hold_issues:
                    return {"issues": hold_issues}
                hold_acceptance_evidence = {
                    "hold_accepted": True,
                    "hold_evidence_sha256": harvested.get("hold_evidence_sha256"),
                    "hold_donor_state_sha256": harvested.get("hold_donor_state_sha256"),
                    "hold_receiver_state_sha256": harvested.get("hold_receiver_state_sha256"),
                }
            else:
                final_rec = harvested
        if final_rec is None:
            return {"issues": [{"category": "MISSING_EXECUTION_EVIDENCE",
                                "detail": "derived phase plan produced no terminal forward record"}]}
        final_rec["cycle_jobs"] = cycle_jobs
        if isinstance(donor, dict):
            final_rec.setdefault("donor_bundle", donor)
        return final_rec

    def _await(self, job_id, max_polls=3):
        last = {}
        for _ in range(max_polls):
            expired, _dl = self._deadline_check(self._state())
            if expired:
                raise RuntimeError("CAMPAIGN_DEADLINE_EXCEEDED_DURING_POLL: %s" % job_id)
            last = self.backend.poll(job_id)
            if last.get("job_state") in (None, "F"):
                return last
        return last
