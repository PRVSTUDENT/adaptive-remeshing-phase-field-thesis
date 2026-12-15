"""Persistent async multi-agent scheduler (CASE3_ASYNC_MULTI_AGENT_PAD_RESEARCH_LOOP_V1).

Restart-safe, event-driven coordination for AGENT_01..AGENT_06. It stores state
atomically, queues completed assignments for independent review immediately, and
enforces exactly one inflight bridge transaction. It does NOT publish to the bridge
itself: the master coordinator owns that, via the existing guarded publisher.

Stdlib only, so it runs offline and can be tested with mocks.
"""
import hashlib
import json
import os
import time

AGENTS = ["AGENT_01", "AGENT_02", "AGENT_03", "AGENT_04", "AGENT_05", "AGENT_06"]
STATES = ["READY", "RUNNING", "RESULT_READY", "QUEUED_FOR_REVIEW", "REVIEW_IN_PROGRESS",
          "NEXT_OPERATION_READY", "WAITING_DEPENDENCY", "BLOCKED", "COMPLETE"]
REGISTRY_REQUIRED = ["agent_id", "assignment_id", "assignment_sequence", "actual_model", "native_run_id",
                     "status", "started_at_utc", "completed_at_utc", "evidence_commit",
                     "evidence_manifest_sha256", "active_hpc_job_ids", "remaining_execution_authorization",
                     "review_correlation_id", "review_status", "next_operation", "dependency_blockers"]
PRIORITY = {"AGENT_01": 0, "AGENT_04": 0, "AGENT_03": 0, "AGENT_05": 0, "AGENT_06": 0, "AGENT_02": 1}


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _atomic(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class AsyncCoordinator(object):
    def __init__(self, root):
        self.root = root
        self.registry_path = os.path.join(root, "AGENT_REGISTRY.json")
        self.scheduler_path = os.path.join(root, "MASTER_SCHEDULER_STATE.json")
        self.queues = {k: os.path.join(root, "queues", k) for k in ("pending", "inflight", "completed", "quarantined")}
        self.events_path = os.path.join(root, "events", "EVENTS.jsonl")
        for d in list(self.queues.values()) + [os.path.join(root, "agent_results", a) for a in AGENTS]:
            os.makedirs(d, exist_ok=True)
        if not os.path.isfile(self.registry_path):
            _atomic(self.registry_path, {a: self._blank(a) for a in AGENTS})
        if not os.path.isfile(self.scheduler_path):
            _atomic(self.scheduler_path, {"master_goal_status": "OPEN", "inflight": None, "tick": 0})

    @staticmethod
    def _blank(agent_id):
        rec = {k: None for k in REGISTRY_REQUIRED}
        rec.update({"agent_id": agent_id, "assignment_sequence": 0, "status": "READY",
                    "actual_model": "muse-ember-1.1", "active_hpc_job_ids": [], "dependency_blockers": []})
        return rec

    # ---- persistence ----
    def registry(self):
        with open(self.registry_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def scheduler(self):
        with open(self.scheduler_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _event(self, kind, payload):
        os.makedirs(os.path.dirname(self.events_path), exist_ok=True)
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at_utc": _utc(), "kind": kind, "payload": payload}, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())

    # ---- agent lifecycle ----
    def dispatch(self, agent_id, assignment_id, native_run_id=None):
        reg = self.registry()
        rec = reg[agent_id]
        if rec["status"] == "RUNNING":
            raise ValueError("AGENT_ALREADY_RUNNING: %s" % agent_id)
        rec.update({"assignment_id": assignment_id, "assignment_sequence": rec["assignment_sequence"] + 1,
                    "native_run_id": native_run_id, "status": "RUNNING",
                    "started_at_utc": _utc(), "completed_at_utc": None})
        _atomic(self.registry_path, reg)
        self._event("DISPATCHED", {"agent": agent_id, "assignment": assignment_id, "seq": rec["assignment_sequence"]})
        return rec

    def complete(self, agent_id, evidence):
        """Mark a finished assignment RESULT_READY immediately and queue it for review.

        evidence must contain manifest sha256, evidence commit, numerical findings, accounting,
        blockers, proposed next operation and requested Decision A/B scope.
        """
        required = ("evidence_commit", "evidence_manifest_sha256", "findings", "accounting",
                    "blockers", "proposed_next_operation", "requested_scope")
        for k in required:
            if k not in evidence:
                raise ValueError("EVIDENCE_PACKAGE_INCOMPLETE: %s" % k)
        reg = self.registry()
        rec = reg[agent_id]
        if rec["status"] != "RUNNING":
            raise ValueError("AGENT_NOT_RUNNING: %s" % agent_id)
        key = self._review_key(agent_id, rec["assignment_id"], evidence)
        # dedupe by immutable identity + evidence hash
        for q in ("pending", "inflight", "completed", "quarantined"):
            if os.path.isfile(os.path.join(self.queues[q], key + ".json")):
                raise ValueError("DUPLICATE_REVIEW_RESULT: %s" % key)
        pkg = {"agent_id": agent_id, "assignment_id": rec["assignment_id"],
               "assignment_sequence": rec["assignment_sequence"], "review_correlation_id": evidence.get("review_correlation_id"),
               "priority": PRIORITY.get(agent_id, 1), "queued_at_utc": _utc(),
               "evidence": evidence, "dedupe_key": key}
        _atomic(os.path.join(self.queues["pending"], key + ".json"), pkg)
        rec.update({"status": "QUEUED_FOR_REVIEW", "completed_at_utc": _utc(),
                    "evidence_commit": evidence["evidence_commit"],
                    "evidence_manifest_sha256": evidence["evidence_manifest_sha256"],
                    "review_correlation_id": evidence.get("review_correlation_id"),
                    "review_status": "QUEUED", "next_operation": evidence["proposed_next_operation"]})
        _atomic(self.registry_path, reg)
        self._event("RESULT_QUEUED", {"agent": agent_id, "key": key})
        return pkg

    @staticmethod
    def _review_key(agent_id, assignment_id, evidence):
        raw = "%s|%s|%s|%s" % (agent_id, assignment_id, evidence.get("evidence_commit"), evidence.get("evidence_manifest_sha256"))
        return hashlib.sha256(raw.encode()).hexdigest()[:16]

    # ---- review queue ----
    def next_review(self):
        sched = self.scheduler()
        if sched.get("inflight"):
            return None  # exactly one inflight transaction
        pend = []
        for name in os.listdir(self.queues["pending"]):
            if name.endswith(".json"):
                with open(os.path.join(self.queues["pending"], name), "r", encoding="utf-8") as f:
                    p = json.load(f)
                pend.append((p["priority"], p["queued_at_utc"], name, p))
        if not pend:
            return None
        pend.sort(key=lambda x: (x[0], x[1]))
        _, _, name, pkg = pend[0]
        src = os.path.join(self.queues["pending"], name)
        dst = os.path.join(self.queues["inflight"], name)
        if os.path.exists(dst):
            raise ValueError("INFLIGHT_OVERWRITE_FORBIDDEN")
        os.replace(src, dst)
        sched["inflight"] = {"key": name[:-5], "agent_id": pkg["agent_id"], "since_utc": _utc(),
                             "correlation_id": pkg.get("review_correlation_id")}
        _atomic(self.scheduler_path, sched)
        self._event("REVIEW_PUBLISH_READY", {"key": name[:-5], "agent": pkg["agent_id"]})
        return pkg

    def resolve_review(self, response):
        """Validate a bridge response by correlation id and route it. Never replays."""
        sched = self.scheduler()
        inflight = sched.get("inflight")
        if not inflight:
            raise ValueError("NO_INFLIGHT_TRANSACTION")
        name = inflight["key"] + ".json"
        src = os.path.join(self.queues["inflight"], name)
        with open(src, "r", encoding="utf-8") as f:
            pkg = json.load(f)
        expected = pkg.get("review_correlation_id")
        actual = response.get("correlation_id")
        if expected is None or actual is None or str(expected) != str(actual):
            dst = os.path.join(self.queues["quarantined"], name)
            os.replace(src, dst)
            sched["inflight"] = None
            _atomic(self.scheduler_path, sched)
            self._event("RESPONSE_QUARANTINED", {"expected": expected, "actual": actual})
            raise ValueError("CORRELATION_MISMATCH_QUARANTINED")
        pkg["response"] = response
        os.replace(src, os.path.join(self.queues["completed"], name))
        reg = self.registry()
        rec = reg[pkg["agent_id"]]
        decision = response.get("decision")
        if decision == "APPROVE" or response.get("decision_A") in ("GRANT", "APPROVED"):
            rec["status"] = "NEXT_OPERATION_READY"
        elif decision in ("REJECT",) or response.get("decision_A") in ("DENY", "REJECTED"):
            rec["status"] = "BLOCKED"
        else:
            rec["status"] = "WAITING_DEPENDENCY"
        rec["review_status"] = decision
        _atomic(self.registry_path, reg)
        sched["inflight"] = None
        _atomic(self.scheduler_path, sched)
        self._event("REVIEW_RESOLVED", {"agent": pkg["agent_id"], "decision": decision})
        return {"agent_id": pkg["agent_id"], "status": rec["status"]}

    def ready_to_dispatch(self):
        """Work-conserving: independent agents eligible now (no dependency blockers)."""
        reg = self.registry()
        out = []
        for a in AGENTS:
            r = reg[a]
            if r["status"] in ("READY", "NEXT_OPERATION_READY") and not r["dependency_blockers"]:
                out.append(a)
        return sorted(out, key=lambda a: PRIORITY.get(a, 1))

    def recover_after_restart(self, live_runs):
        """Reconcile registry against genuinely running native runs; never resubmit consumed work."""
        reg = self.registry()
        for a in AGENTS:
            r = reg[a]
            if r["status"] == "RUNNING" and r["native_run_id"] not in live_runs:
                # process gone: mark RESULT_READY only if evidence exists, else READY for re-dispatch
                r["status"] = "RESULT_READY" if r["evidence_manifest_sha256"] else "READY"
        _atomic(self.registry_path, reg)
        return reg
