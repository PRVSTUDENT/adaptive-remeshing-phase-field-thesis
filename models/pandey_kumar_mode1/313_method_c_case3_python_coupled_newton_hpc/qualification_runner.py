"""Durable qualification accounting runner (independent review R06).

Reserves and durably records each test-suite invocation BEFORE launching its
process, captures unmasked process termination evidence (monotonic elapsed time,
raw child exit code, timeout / signal / interruption classification, complete
stdout and stderr artifacts with SHA-256) and enforces the fresh additive
allowance registered for operation METHOD-C-CASE3-CONSOLIDATED-QUALIFICATION-20261211-003:

  * maximum_sequential_suite_invocations = 6
  * maximum_cumulative_test_process_wall_seconds = 600
  * maximum_single_suite_process_wall_seconds = 180
  * maximum_total_operation_elapsed_seconds = 5400

Counting rule: an invocation is reserved and durably recorded before the process
starts; a launched invocation always consumes allowance. An invocation may only be
excluded when trustworthy evidence establishes the process never started; an
ambiguous or unaccounted invocation blocks further launches (fail closed).

This module performs accounting and process supervision only. It is not a solver,
does not import any Method C orchestrator lineage, and never performs physical
Case 3 assemblies, Abaqus invocations or PBS submissions.
"""
from __future__ import division, print_function

import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

DEFAULT_OPERATION_ID = "METHOD-C-CASE3-CONSOLIDATED-QUALIFICATION-20261211-003"
DEFAULT_REVIEW_ID = "HND-METHODC-CASE3-ALLOWANCE-RECONCILIATION-20261211-003"
MAX_SUITE_INVOCATIONS = 6
MAX_CUMULATIVE_TEST_PROCESS_SECONDS = 600.0
MAX_SINGLE_SUITE_PROCESS_SECONDS = 180.0
MAX_TOTAL_OPERATION_SECONDS = 5400.0


class RunnerError(Exception):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def utcnow_iso():
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path, value):
    path = str(path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + "." + uuid.uuid4().hex + ".tmp"
    with open(tmp, "w", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, ValueError) as exc:
        raise RunnerError("Cannot authenticate accounting ledger: %s" % exc)


def classify_termination(returncode, timed_out, interrupted, signum):
    if timed_out:
        return "TIMEOUT"
    if interrupted:
        return "INTERRUPTED"
    if signum is not None and signum != 0 and returncode is not None and returncode < 0:
        return "TERMINATED_BY_SIGNAL"
    if returncode == 0:
        return "COMPLETED"
    return "FAILED"


def parse_pytest_summary(stdout_text):
    """Best-effort pytest summary parser; returns dict or None."""
    import re
    m = re.search(
        r"(\d+)\s+passed,\s+(\d+)\s+skipped(?:,\s+(\d+)\s+failed)?(?:,\s+(\d+)\s+errors)?",
        stdout_text or "",
    )
    if not m:
        return None
    return {
        "passed": int(m.group(1)),
        "skipped": int(m.group(2)),
        "failed": int(m.group(3) or 0),
        "errors": int(m.group(4) or 0),
    }


def git_head_commit(cwd):
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, timeout=30)
        if out.returncode == 0:
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def interpreter_identity():
    try:
        version = subprocess.run([sys.executable, "--version"], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, text=True, timeout=30)
        version_str = (version.stdout or version.stderr).strip()
    except (OSError, subprocess.SubprocessError):
        version_str = None
    return {"executable": sys.executable, "version": version_str}


def dependency_versions():
    versions = {}
    for module in ("numpy", "scipy", "matplotlib", "pytest"):
        try:
            mod = __import__(module)
            versions[module] = getattr(mod, "__version__", "unknown")
        except Exception:
            versions[module] = None
    return versions


class QualificationLedger(object):
    def __init__(self, ledger_path, operation_id=DEFAULT_OPERATION_ID,
                 review_id=DEFAULT_REVIEW_ID, operation_started_utc=None):
        self.path = str(ledger_path)
        self.operation_id = operation_id
        self.review_id = review_id
        base = read_json(self.path, {})
        if (base.get("operation_id") != operation_id or
                base.get("review_id") != review_id or
                not isinstance(base.get("suite_invocations"), list) or
                "test_process_wall_seconds" not in base or
                not base.get("operation_started_utc")):
            raise RunnerError("Missing or mismatched accounting ledger identity")
        base.setdefault("operation_id", operation_id)
        base.setdefault("review_id", review_id)
        base.setdefault("operation_started_utc",
                        operation_started_utc or utcnow_iso())
        base.setdefault("max_suite_invocations", MAX_SUITE_INVOCATIONS)
        base.setdefault("max_cumulative_test_process_seconds",
                        MAX_CUMULATIVE_TEST_PROCESS_SECONDS)
        base.setdefault("max_single_test_seconds", MAX_SINGLE_SUITE_PROCESS_SECONDS)
        base.setdefault("max_operation_seconds", MAX_TOTAL_OPERATION_SECONDS)
        base.setdefault("suite_invocations", [])
        base.setdefault("test_process_wall_seconds", 0.0)
        base.setdefault("status", "OPEN")
        self.data = base

    def _operation_elapsed(self):
        started = self.data.get("operation_started_utc")
        if not started:
            raise RunnerError("Missing operation start time")
        try:
            delta = datetime.now(timezone.utc) - datetime.fromisoformat(started)
            elapsed = delta.total_seconds()
            if elapsed < 0:
                raise RunnerError("Operation start time is in the future")
            return elapsed
        except (ValueError, TypeError):
            raise RunnerError("Invalid operation start time")

    def remaining(self):
        consumed = len([r for r in self.data["suite_invocations"]
                        if r.get("excluded_because_process_never_started") is not True])
        return {
            "remaining_suite_invocations": max(0, MAX_SUITE_INVOCATIONS - consumed),
            "remaining_test_wall_seconds": max(
                0.0, MAX_CUMULATIVE_TEST_PROCESS_SECONDS
                - float(self.data.get("test_process_wall_seconds", 0.0))),
            "remaining_operation_seconds": max(
                0.0, MAX_TOTAL_OPERATION_SECONDS - self._operation_elapsed()),
        }

    def save(self):
        atomic_write_json(self.path, self.data)


class QualificationRunner(object):
    def __init__(self, ledger_path, artifacts_dir, operation_id=DEFAULT_OPERATION_ID,
                 review_id=DEFAULT_REVIEW_ID, operation_started_utc=None):
        self.ledger = QualificationLedger(
            ledger_path, operation_id=operation_id, review_id=review_id,
            operation_started_utc=operation_started_utc)
        self.artifacts_dir = str(artifacts_dir)

    def _ensure_allowance(self, timeout):
        remaining = self.ledger.remaining()
        if remaining["remaining_suite_invocations"] <= 0:
            raise RunnerError("Allowance exhausted: no remaining suite invocations")
        if remaining["remaining_operation_seconds"] <= 0:
            raise RunnerError("Allowance exhausted: operation elapsed time exceeded")
        if timeout > MAX_SINGLE_SUITE_PROCESS_SECONDS:
            raise RunnerError("Single-suite timeout exceeds %s s" %
                              MAX_SINGLE_SUITE_PROCESS_SECONDS)
        if timeout > remaining["remaining_test_wall_seconds"]:
            raise RunnerError("Single-suite timeout exceeds remaining cumulative test wall")
        if timeout <= 0 or timeout > remaining["remaining_operation_seconds"]:
            raise RunnerError("Single-suite timeout exceeds remaining operation time")
        # Reject an unaccounted prior invocation: an ambiguous launched invocation
        # without termination evidence must be reconciled before another launch.
        for record in self.ledger.data["suite_invocations"]:
            if record.get("status") != "COMPLETED_ACCOUNTED":
                raise RunnerError("Unreconciled prior invocation %s blocks further launches"
                                  % record.get("sequence"))

    def reserve(self, command, cwd, timeout, source_sha256=None):
        self._ensure_allowance(timeout)
        sequence = len(self.ledger.data["suite_invocations"]) + 1
        os.makedirs(self.artifacts_dir, exist_ok=True)
        record = {
            "operation_id": self.ledger.operation_id,
            "review_id": self.ledger.review_id,
            "sequence": sequence,
            "status": "PENDING",
            "command": list(command),
            "cwd": str(cwd),
            "started_utc": None,
            "ended_utc": None,
            "elapsed_seconds": None,
            "returncode": None,
            "termination": None,
            "stdout_path": None,
            "stdout_sha256": None,
            "stderr_path": None,
            "stderr_sha256": None,
            "git_commit": git_head_commit(cwd),
            "source_sha256": source_sha256 or {},
            "interpreter": interpreter_identity(),
            "dependency_versions": dependency_versions(),
            "pytest_summary": None,
            "remaining_after": None,
        }
        self.ledger.data["suite_invocations"].append(record)
        self.ledger.save()  # durable reservation BEFORE launching the process
        return record

    def run(self, record, timeout):
        seq = record["sequence"]
        stdout_path = os.path.join(self.artifacts_dir, "invocation_%02d_stdout.txt" % seq)
        stderr_path = os.path.join(self.artifacts_dir, "invocation_%02d_stderr.txt" % seq)
        record["status"] = "RUNNING"
        record["started_utc"] = utcnow_iso()
        self.ledger.save()

        started_mono = time.monotonic()
        timed_out = False
        interrupted = False
        launch_error = None
        returncode = None
        child = None
        try:
            try:
                with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
                    child = subprocess.Popen(
                        record["command"], cwd=record["cwd"],
                        stdout=out, stderr=err, start_new_session=True)
                try:
                    returncode = child.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    _kill_group(child)
                    returncode = child.wait()
            except KeyboardInterrupt:
                interrupted = True
                if child is not None and child.poll() is None:
                    _kill_group(child)
                raise
            except OSError as exc:
                launch_error = repr(exc)
        finally:
            ended_mono = time.monotonic()
            record["ended_utc"] = utcnow_iso()
            record["elapsed_seconds"] = round(ended_mono - started_mono, 6)
            if launch_error is not None:
                record["launch_error"] = launch_error
                record["returncode"] = None
                record["termination"] = "LAUNCH_FAILED"
            elif interrupted:
                record["returncode"] = None
                record["termination"] = "INTERRUPTED"
            else:
                record["returncode"] = returncode
                record["termination"] = classify_termination(returncode, timed_out, False, None)
            if os.path.isfile(stdout_path):
                record["stdout_path"] = stdout_path
                record["stdout_sha256"] = sha256_file(stdout_path)
                with open(stdout_path, "r", encoding="utf-8", errors="replace") as stream:
                    record["pytest_summary"] = parse_pytest_summary(stream.read())
            if os.path.isfile(stderr_path):
                record["stderr_path"] = stderr_path
                record["stderr_sha256"] = sha256_file(stderr_path)
            record["status"] = ("UNRECONCILED_PROCESS" if child is not None
                                and child.poll() is None else "COMPLETED_ACCOUNTED")
            # Every launched invocation consumes cumulative test process wall,
            # including failed, timed-out and interrupted launches (fail closed).
            self.ledger.data["test_process_wall_seconds"] = \
                round(float(self.ledger.data.get("test_process_wall_seconds", 0.0))
                      + record["elapsed_seconds"], 6)
            record["remaining_after"] = self.ledger.remaining()
            self.ledger.data["status"] = "OPEN"
            self.ledger.save()
        return record


def _kill_group(child):
    if os.name == "nt":
        result = subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if result.returncode and child.poll() is None:
            raise RunnerError("Unable to terminate test process tree")
        child.wait()
        return
    try:
        os.killpg(child.pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        child.wait()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Durable qualification accounting runner")
    parser.add_argument("--ledger", required=True, help="Path to the operation accounting ledger JSON")
    parser.add_argument("--artifacts-dir", required=True, help="Directory for stdout/stderr artifacts")
    parser.add_argument("--operation-id", default=DEFAULT_OPERATION_ID)
    parser.add_argument("--review-id", default=DEFAULT_REVIEW_ID)
    parser.add_argument("--operation-started-utc", default=None)
    parser.add_argument("--timeout", type=float, default=MAX_SINGLE_SUITE_PROCESS_SECONDS)
    parser.add_argument("--cwd", default=os.getcwd())
    parser.add_argument("--source-sha256", default=None,
                        help="JSON dict mapping repo-relative path to SHA-256")
    parser.add_argument("--print-record", action="store_true",
                        help="Print the final invocation record as JSON")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    command = [c for c in args.command if c != "--"]
    if not command:
        print(json.dumps({"decision": "deny", "reason": "No command supplied"}))
        return 1
    source_sha256 = {}
    if args.source_sha256:
        try:
            source_sha256 = json.loads(args.source_sha256)
        except ValueError:
            print(json.dumps({"decision": "deny", "reason": "Invalid --source-sha256 JSON"}))
            return 1
    runner = QualificationRunner(args.ledger, args.artifacts_dir,
                                 operation_id=args.operation_id,
                                 review_id=args.review_id,
                                 operation_started_utc=args.operation_started_utc)
    try:
        record = runner.reserve(command, args.cwd, args.timeout, source_sha256)
    except RunnerError as error:
        print(json.dumps({"decision": "deny", "reason": str(error)}))
        return 1
    try:
        runner.run(record, args.timeout)
    except KeyboardInterrupt:
        # run() finalizes the record (INTERRUPTED) before re-raising.
        print(json.dumps({"decision": "deny", "reason": "INTERRUPTED",
                          "sequence": record["sequence"]}))
        return 130
    if args.print_record:
        print(json.dumps(record, indent=2, sort_keys=True))
    outcome = 0 if record.get("termination") == "COMPLETED" else 1
    print(json.dumps({"decision": "allow" if outcome == 0 else "deny",
                      "sequence": record["sequence"],
                      "termination": record.get("termination"),
                      "elapsed_seconds": record.get("elapsed_seconds")}))
    return outcome


if __name__ == "__main__":
    sys.exit(main())
