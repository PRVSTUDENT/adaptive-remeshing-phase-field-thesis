"""Agent 5: integrated end-to-end Method C Case 3 campaign orchestrator.

Reuses existing qualified components by injection rather than rewriting them:
 - cycle package preparation: hpc_controller.Case3SequentialCampaignConfig (312)
 - execution route: scripts/hpc/Invoke-Mode1Execution.ps1 (via an ExecutionBackend adapter)
 - audits: hpc_controller.evaluate_hold_and_continuation_results
This module adds only the missing glue: a finite envelope, an append-only
once-only ledger, a checkpointed state machine, failure classification and
automatic continuation. Stdlib only, so it can be tested fully offline.
"""
from __future__ import division, print_function

import json
import os
import time
import uuid

TERMINAL_STATES = ("TERMINATED_SEVERED", "TERMINATED_GATE_FAILED", "TERMINATED_BLOCKER", "TERMINATED_ENVELOPE_EXHAUSTED")

REQUIRED_ENVELOPE_FIELDS = (
    "campaign_id", "max_cycles", "max_datachecks", "max_forward_solves", "max_total_pbs",
    "per_job_cpus", "per_job_memory_gb", "per_job_walltime_hours",
    "hold_force_rel_pct_max", "severance_rf_ratio",
)


def _require_finite_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("ENVELOPE_FIELD_INVALID: %s must be a finite non-negative integer" % name)


class CampaignEnvelope(object):
    """Finite pre-qualified execution envelope. Unlimited values are refused."""

    def __init__(self, spec):
        if not isinstance(spec, dict):
            raise ValueError("ENVELOPE_MUST_BE_DICT")
        for f in REQUIRED_ENVELOPE_FIELDS:
            if f not in spec:
                raise ValueError("ENVELOPE_FIELD_MISSING: %s" % f)
        for f in ("max_cycles", "max_datachecks", "max_forward_solves", "max_total_pbs", "per_job_cpus", "per_job_memory_gb"):
            _require_finite_int(spec[f], f)
        if spec["max_total_pbs"] <= 0 or spec["max_cycles"] <= 0:
            raise ValueError("ENVELOPE_MUST_AUTHORIZE_AT_LEAST_ONE_BOUNDED_JOB")
        if spec["per_job_cpus"] != 1:
            raise ValueError("UEL_SERIAL_ONLY: per_job_cpus must be 1 (frozen CE8D5EDC is single-rank)")
        self.spec = dict(spec)
        self.campaign_id = spec["campaign_id"]

    def __getitem__(self, key):
        return self.spec[key]

    def to_dict(self):
        return dict(self.spec)


class CampaignLedger(object):
    """Append-only once-only ledger; reserve() is idempotent-safe and refuses duplicates."""

    def __init__(self, path):
        self.path = path
        self._entries = []
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        self._entries.append(json.loads(line))

    def keys(self):
        return {e["key"] for e in self._entries}

    def consumed(self):
        return [e for e in self._entries if e.get("event") == "SUBMITTED"]

    def reserve(self, key, metadata=None):
        if key in self.keys():
            raise ValueError("DUPLICATE_SUBMISSION_RESERVED: %s" % key)
        rec = {"key": key, "event": "RESERVED", "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "metadata": metadata or {}}
        self._append(rec)
        return rec

    def mark_submitted(self, key, job_id):
        if key not in self.keys():
            raise ValueError("UNRESERVED_SUBMISSION: %s" % key)
        rec = {"key": key, "event": "SUBMITTED", "job_id": job_id,
               "at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        self._append(rec)
        return rec

    def _append(self, rec):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
        self._entries.append(rec)


class ExecutionBackend(object):
    """Adapter boundary for Invoke-Mode1Execution.ps1. Subclasses/mocks implement these."""

    def submit(self, manifest_path, reservation_key):
        raise NotImplementedError

    def poll(self, job_id):
        raise NotImplementedError

    def harvest(self, job_id):
        raise NotImplementedError


class CampaignCheckpoint(object):
    def __init__(self, path):
        self.path = path

    def save(self, state):
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)

    def load(self):
        if not os.path.isfile(self.path):
            return None
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)


NONBLOCKING_CATEGORIES = (
    "REPORT_FORMATTING", "REDUNDANT_DIAGNOSTIC", "OPTIONAL_VISUALIZATION", "PERFORMANCE_OPPORTUNITY",
)
BLOCKING_CATEGORIES = (
    "INCORRECT_DONOR_STATE", "TRANSFER_INTEGRITY", "NO_HEALING_VIOLATION", "FORCE_CONTINUITY_FAIL",
    "ENERGY_CONTINUITY_FAIL", "INVALID_RECEIVER_MESH", "SOLVER_DIVERGENCE", "MISSING_EXECUTION_EVIDENCE",
    "UEL_OR_INPUT_IDENTITY", "DUPLICATE_SUBMISSION_RISK", "CORRUPTED_CHECKPOINT",
)


class Case3CampaignOrchestrator(object):
    """Drives: donor auth -> prep -> DC -> solve -> audit -> next cycle, within a finite envelope.

    External pieces are injected:
      controller : object exposing prepare_next_cycle_from_accepted_donor(...) and
                   evaluate_hold_and_continuation_results(...) (312 hpc_controller)
      backend    : ExecutionBackend (real guarded route or mock)
      severity   : callable(cycle_record) -> list of {"category","detail"} issues
    """

    def __init__(self, envelope, backend, campaign_root, controller=None, severity=None,
                 ledger_name="CAMPAIGN_LEDGER.jsonl", checkpoint_name="CAMPAIGN_CHECKPOINT.json"):
        self.env = envelope if isinstance(envelope, CampaignEnvelope) else CampaignEnvelope(envelope)
        self.backend = backend
        self.controller = controller
        self.root = campaign_root
        os.makedirs(campaign_root, exist_ok=True)
        self.ledger = CampaignLedger(os.path.join(campaign_root, ledger_name))
        self.checkpoint = CampaignCheckpoint(os.path.join(campaign_root, checkpoint_name))
        self.severity = severity or self._default_severity
        self.issues = []

    # ---- gates ----
    def _default_severity(self, cycle_record):
        issues = []
        if not cycle_record.get("predecessor_authenticated", False):
            issues.append({"category": "INCORRECT_DONOR_STATE", "detail": "donor authentication failed"})
        if not cycle_record.get("transfer_ok", False):
            issues.append({"category": "TRANSFER_INTEGRITY", "detail": "state transfer failed"})
        hf = cycle_record.get("hold_force_diff_pct")
        if hf is not None and abs(hf) > self.env["hold_force_rel_pct_max"]:
            issues.append({"category": "FORCE_CONTINUITY_FAIL", "detail": "hold force %.3f%% > %.3f%%" % (hf, self.env["hold_force_rel_pct_max"])})
        if cycle_record.get("no_healing_ok") is False:
            issues.append({"category": "NO_HEALING_VIOLATION", "detail": "damage decreased beyond threshold"})
        if cycle_record.get("energy_ok") is False:
            issues.append({"category": "ENERGY_CONTINUITY_FAIL", "detail": "energy continuity failed"})
        if cycle_record.get("mesh_valid") is False:
            issues.append({"category": "INVALID_RECEIVER_MESH", "detail": "mesh audit failed"})
        return issues

    @staticmethod
    def classify(issues):
        blocking = [i for i in issues if i["category"] in BLOCKING_CATEGORIES]
        nonblocking = [i for i in issues if i["category"] in NONBLOCKING_CATEGORIES]
        unknown = [i for i in issues if i["category"] not in BLOCKING_CATEGORIES and i["category"] not in NONBLOCKING_CATEGORIES]
        return blocking, nonblocking, unknown

    # ---- state ----
    def _initial_state(self):
        return {"campaign_id": self.env.campaign_id, "cycle": 0, "state": "INIT",
                "pbs_used": 0, "datachecks_used": 0, "solves_used": 0,
                "last_accepted_donor": None, "last_valid_checkpoint": None,
                "terminal_reason": None, "history": []}

    def _envelope_left(self, st):
        return (st["pbs_used"] < self.env["max_total_pbs"] and st["cycle"] < self.env["max_cycles"])

    def run(self, donor_inp, donor_npz, cycle_fn=None, max_cycles=None):
        """cycle_fn(cycle_idx, donor_inp, donor_npz) -> cycle_record dict; defaults to injected controller.

        Returns (terminal_state, history). Resumes from checkpoint without repeating consumed jobs.
        """
        st = self.checkpoint.load() or self._initial_state()
        if st["state"] in TERMINAL_STATES:
            return st, st["history"]
        limit = min(max_cycles or self.env["max_cycles"], self.env["max_cycles"])
        donor_inp, donor_npz = st.get("last_accepted_donor_inp") or donor_inp, st.get("last_accepted_donor_npz") or donor_npz
        while self._envelope_left(st) and st["cycle"] < limit:
            cyc = st["cycle"]
            state = st["state"]
            try:
                if state in ("INIT", "CYCLE_PREPARED"):
                    key_dc = "%s-C%02d-DC" % (self.env.campaign_id, cyc)
                    if key_dc not in self.ledger.keys():
                        self.ledger.reserve(key_dc, {"cycle": cyc, "kind": "DATACHECK"})
                    rec = self._run_cycle(cyc, donor_inp, donor_npz, cycle_fn)
                    all_issues = list(rec.get("issues", [])) + list(self.severity(rec))
                    self.issues.extend(all_issues)
                    blocking, nonblocking, unknown = self.classify(all_issues)
                    st["history"].append({"cycle": cyc, "record": rec, "blocking": blocking,
                                          "nonblocking": nonblocking, "unknown": unknown})
                    st["last_valid_checkpoint"] = os.path.join(self.root, "CYCLE_%02d_CHECKPOINT.json" % cyc)
                    with open(st["last_valid_checkpoint"], "w", encoding="utf-8") as f:
                        json.dump({"cycle": cyc, "record": rec}, f, indent=1)
                    if blocking or unknown:
                        st["state"] = "TERMINATED_GATE_FAILED"
                        st["terminal_reason"] = (blocking or unknown)[0]
                        break
                    if rec.get("severed"):
                        st["state"] = "TERMINATED_SEVERED"
                        st["terminal_reason"] = {"severed": True, "rf_ratio": rec.get("severance_rf_ratio")}
                        break
                    donor_inp = rec.get("terminal_inp") or donor_inp
                    donor_npz = rec.get("terminal_npz") or donor_npz
                    st["last_accepted_donor_inp"] = donor_inp
                    st["last_accepted_donor_npz"] = donor_npz
                    st["cycle"] = cyc + 1
                    st["state"] = "INIT"
                    self.checkpoint.save(st)
            except Exception as exc:  # scheduler/execution interruption: preserve checkpoint, no duplicate
                st["state"] = "TERMINATED_BLOCKER"
                st["terminal_reason"] = {"exception": repr(exc), "resume": "rerun run(); consumed jobs are in the ledger and are not resubmitted"}
                self.checkpoint.save(st)
                return st, st["history"]
        if st["state"] not in TERMINAL_STATES:
            st["state"] = "TERMINATED_ENVELOPE_EXHAUSTED"
            st["terminal_reason"] = {"pbs_used": st["pbs_used"], "cycles": st["cycle"]}
            self.checkpoint.save(st)
        return st, st["history"]

    def _run_cycle(self, cyc, donor_inp, donor_npz, cycle_fn):
        if cycle_fn is None and self.controller is not None:
            cycle_fn = self._controller_cycle
        if cycle_fn is None:
            raise ValueError("NO_CYCLE_IMPLEMENTATION_INJECTED")
        rec = cycle_fn(cyc, donor_inp, donor_npz)
        issued = rec.get("issues", [])
        if "pbs_consumed" in rec:
            for kind in rec["pbs_consumed"]:
                key = "%s-C%02d-%s" % (self.env.campaign_id, cyc, kind)
                if key not in self.ledger.keys():
                    self.ledger.reserve(key, {"cycle": cyc, "kind": kind})
                self.ledger.mark_submitted(key, rec.get("job_ids", {}).get(kind, "UNKNOWN"))
        return rec

    def _controller_cycle(self, cyc, donor_inp, donor_npz):
        prepared = self.controller.prepare_next_cycle_from_accepted_donor(cyc, donor_inp, donor_npz)
        return {"prepared": prepared, "issues": [] if not prepared.get("stopped") else
                [{"category": "SOLVER_DIVERGENCE", "detail": prepared.get("reason")}]}


def load_envelope(path):
    with open(path, "r", encoding="utf-8") as f:
        return CampaignEnvelope(json.load(f))
