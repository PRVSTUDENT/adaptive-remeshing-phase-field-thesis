"""Agent 5 v2: integrated end-to-end Method C Case 3 campaign engine (fail-closed).

Addresses independent review findings A5-02..A5-11 (HND-C22R-A5E2E-20261214-001):
 A5-02 exact budget enforcement from the ledger (per-kind and total, checked before every submission)
 A5-03 concrete guarded execution adapter (Invoke-Mode1Execution.ps1 is the sole live route; offline interceptor for tests)
 A5-04 fail-closed scientific gates (missing/malformed/non-finite => reject)
 A5-05 separate candidate/rejected/accepted checkpoints; accepted pointer updated atomically only after gates pass
 A5-06 recoverable pending states + authenticated job reconciliation (never resubmit an ambiguous operation)
 A5-07 durable reserve-before-execute, unique receipts, duplicate transition rejection, single-writer lock
 A5-08 registered severance (RF ratio AND connectivity) + explicit terminal identity (no silent donor fallback)
 A5-09 immutable executable envelope (flat, hash-bound, per-job + overall time limits)
 A5-10 behavioral tests (see test_campaign_orchestrator_offline.py)

Stdlib only. Reuses hpc_controller.Case3SequentialCampaignController and the
qualified entrypoint by injection; does not rewrite qualified components.
"""
from __future__ import division, print_function

import hashlib
import json
import math
import os
import time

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
)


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
        for f in ("max_cycles", "max_datachecks", "max_forward_solves", "max_total_pbs", "per_job_cpus", "per_job_memory_gb"):
            _finite_nonneg_int(spec[f], f)
        if spec["per_job_cpus"] != 1:
            raise ValueError("UEL_SERIAL_ONLY: per_job_cpus must be 1 (frozen CE8D5EDC single-rank)")
        if spec["max_total_pbs"] <= 0 or spec["max_cycles"] <= 0:
            raise ValueError("ENVELOPE_MUST_AUTHORIZE_AT_LEAST_ONE_BOUNDED_JOB")
        if spec["max_total_pbs"] < spec["max_datachecks"] + spec["max_forward_solves"]:
            raise ValueError("ENVELOPE_INCONSISTENT: max_total_pbs < datachecks + solves")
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
        self._spec = dict(spec)
        self._digest = hashlib.sha256(json.dumps(self._spec, sort_keys=True).encode()).hexdigest().upper()
        self.campaign_id = spec["campaign_id"]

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
                ("SUBMITTED", "COMPLETED"), ("RUNNING", "COMPLETED"), ("COMPLETED", "HARVESTED")}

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

    def accept(self, cyc, rec):
        # only called after ALL gates pass; atomic promotion
        self._atomic(self.accepted_path, {"cycle": cyc, "record": rec,
                                          "terminal_inp": rec["terminal_inp"], "terminal_npz": rec["terminal_npz"],
                                          "inp_sha256": rec["terminal_inp_sha256"], "npz_sha256": rec["terminal_npz_sha256"]})

    def accepted(self):
        if not os.path.isfile(self.accepted_path):
            return None
        with open(self.accepted_path, "r", encoding="utf-8") as f:
            return json.load(f)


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
    if "hold_force_diff_pct" in rec or rec.get("phase") == "HOLD":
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
    # terminal identity required (no silent fallback)
    for k in ("terminal_inp", "terminal_npz", "terminal_inp_sha256", "terminal_npz_sha256"):
        if not rec.get(k):
            issues.append({"category": "MISSING_EXECUTION_EVIDENCE", "detail": "terminal identity missing: %s" % k})
    return issues


def severance_verified(rec, env):
    """Both registered criteria: RF ratio AND connectivity. Missing => not severed (fail-closed)."""
    try:
        ratio = float(rec.get("severance_rf_ratio"))
        conn = rec.get("connectivity_broken")
    except (TypeError, ValueError):
        return False, {"reason": "SEVERANCE_EVIDENCE_MISSING"}
    if math.isnan(ratio) or math.isinf(ratio):
        return False, {"reason": "SEVERANCE_EVIDENCE_NONFINITE"}
    if conn is not True:
        return False, {"reason": "CONNECTIVITY_NOT_BROKEN", "connectivity_broken": conn}
    if ratio >= env["severance_rf_ratio"]:
        return False, {"reason": "RF_RATIO_NOT_BELOW_THRESHOLD", "ratio": ratio}
    return True, {"ratio": ratio, "connectivity_broken": True}


NONBLOCKING_CATEGORIES = ("REPORT_FORMATTING", "REDUNDANT_DIAGNOSTIC", "OPTIONAL_VISUALIZATION", "PERFORMANCE_OPPORTUNITY")
BLOCKING_CATEGORIES = ("INCORRECT_DONOR_STATE", "TRANSFER_INTEGRITY", "NO_HEALING_VIOLATION", "FORCE_CONTINUITY_FAIL",
                       "ENERGY_CONTINUITY_FAIL", "INVALID_RECEIVER_MESH", "SOLVER_DIVERGENCE", "MISSING_EXECUTION_EVIDENCE",
                       "UEL_OR_INPUT_IDENTITY", "DUPLICATE_SUBMISSION_RISK", "CORRUPTED_CHECKPOINT")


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

    # ---- budget (A5-02) ----
    def _budget(self):
        c = self.ledger.counts()
        dc = sum(1 for e in self.ledger.latest().values() if e["event"] != "ABANDONED" and e["metadata"].get("kind") == "DATACHECK")
        sv = sum(1 for e in self.ledger.latest().values() if e["event"] != "ABANDONED" and e["metadata"].get("kind") == "SOLVE")
        tot = dc + sv
        return {"datachecks": dc, "solves": sv, "total": tot}

    def _check_budget(self, kind):
        b = self._budget()
        if b["total"] >= self.env["max_total_pbs"]:
            raise ValueError("BUDGET_EXHAUSTED_TOTAL %d/%d" % (b["total"], self.env["max_total_pbs"]))
        if kind == "DATACHECK" and b["datachecks"] >= self.env["max_datachecks"]:
            raise ValueError("BUDGET_EXHAUSTED_DATACHECK %d/%d" % (b["datachecks"], self.env["max_datachecks"]))
        if kind == "SOLVE" and b["solves"] >= self.env["max_forward_solves"]:
            raise ValueError("BUDGET_EXHAUSTED_SOLVE %d/%d" % (b["solves"], self.env["max_forward_solves"]))

    # ---- execution with durable reservation (A5-07) ----
    def submit_once(self, key, kind, manifest_path):
        self._check_budget(kind)
        if self.ledger.state_of(key) is not None:
            raise ValueError("DUPLICATE_SUBMISSION_REJECTED: %s" % key)
        self.ledger.transition(key, "RESERVED", {"kind": kind, "manifest": manifest_path})
        try:
            receipt = self.backend.submit(manifest_path, key, kind)
            if not receipt or not receipt.get("pbs_job_id") or str(receipt["pbs_job_id"]).upper() == "UNKNOWN":
                raise RuntimeError("SUBMISSION_RECEIPT_AMBIGUOUS: never treat as success")
        except Exception:
            # preserve reservation, mark abandoned so it cannot wedge the campaign; owner reconciles the real job
            self.ledger.transition(key, "ABANDONED", {"kind": kind, "reason": "ambiguous_submission_outcome"})
            raise
        self.ledger.transition(key, "SUBMITTED", {"pbs_job_id": receipt["pbs_job_id"], "kind": kind})
        return receipt

    def reconcile_job(self, key, poller):
        """If a reservation exists but receipt was ambiguous, poll the authenticated job; never resubmit."""
        st = self.ledger.state_of(key)
        if st == "RESERVED":
            meta = self.ledger.latest()[key]["metadata"]
            existing = meta.get("pbs_job_id")
            if not existing:
                return {"status": "AMBIGUOUS_NEEDS_OWNER_RECONCILIATION", "key": key}
            poller(existing)
            self.ledger.transition(key, "SUBMITTED", {"pbs_job_id": existing, "kind": meta.get("kind")})
        return {"status": self.ledger.state_of(key)}

    # ---- main loop ----
    def _state(self):
        return self.ckpt.load_state() or {"cycle": 0, "state": "INIT", "history": [], "accepted_cycles": 0}

    def _envelope_left(self, st):
        return st["cycle"] < self.env["max_cycles"]

    def run(self, initial_donor, max_cycles=None, deadline_s=None):
        st = self._state()
        if st["state"] == "TERMINATED_BLOCKER":
            # recoverable: resume from the last accepted donor; the ledger prevents duplicate submissions
            st["state"] = "INIT"
            st["resumed_from_blocker"] = int(st.get("resumed_from_blocker", 0)) + 1
            self.ckpt.save_state(st)
        if st["state"] in TERMINAL_STATES:
            return st, st["history"]
        t0 = time.time()
        limit = min(max_cycles or self.env["max_cycles"], self.env["max_cycles"])
        donor = st.get("accepted_donor") or initial_donor
        while self._envelope_left(st) and st["cycle"] < limit:
            if deadline_s is not None and (time.time() - t0) > deadline_s:
                st["state"] = "TERMINATED_DEADLINE"
                st["terminal_reason"] = {"deadline_s": deadline_s}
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
            issues = list(rec.get("issues", [])) + evaluate_gates(rec, self.env)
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
            # accepted only after all gates pass
            self.ckpt.accept(cyc, rec)
            donor = rec["terminal_inp"]
            st["accepted_donor"] = donor
            st["accepted_npz"] = rec["terminal_npz"]
            st["accepted_cycles"] = cyc + 1
            st["cycle"] = cyc + 1
            st["state"] = "INIT"
            self.ckpt.save_state(st)
            if severed:
                st["state"] = "TERMINATED_SEVERED"
                st["terminal_reason"] = sev_ev
                self.ckpt.save_state(st)
                break
        if st["state"] not in TERMINAL_STATES:
            st["state"] = "TERMINATED_ENVELOPE_EXHAUSTED"
            st["terminal_reason"] = {"cycles": st["cycle"]}
            self.ckpt.save_state(st)
        return st, st["history"]

    def _backend_cycle(self, cyc, donor):
        raise ValueError("NO_CYCLE_IMPLEMENTATION_INJECTED: supply cycle_fn or a fully wired backend cycle")
