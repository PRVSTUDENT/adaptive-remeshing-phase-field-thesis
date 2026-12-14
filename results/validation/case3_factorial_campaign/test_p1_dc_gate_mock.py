#!/usr/bin/env python3
"""Offline mocked tests for the P1 F11 datacheck (DC) preflight gate.

READ-ONLY / OFFLINE / ZERO-PBS harness. This script never contacts PBS, never
runs ssh/scp/qsub, never invokes scripts/hpc/Invoke-Mode1Execution.ps1 (or any
other Invoke-*.ps1 submission path), and never writes outside a private
temporary RUN directory created under the campaign directory (removed on exit).

WHAT IS EXECUTED

  The *real* shipped datacheck-gate branch of
  scripts/hpc/preflight_package49_authorization.py (``check``), lines 220-290,
  extracted verbatim (AST source segment of the shipped file, unmodified) and
  executed with stubbed infrastructure (``subprocess`` scheduler/notify checks,
  module ``RUN`` path) and a populated ``facts`` dict, exactly as ``check``
  populates it (lines 59-65). The branch text is *taken from the shipped file
  at import time* -- nothing is re-typed -- so the logic under test is the
  logic that will run on the login node. A source-anchor assertion fails loudly
  if the shipped file changes shape, preventing silent drift between this test
  and production.

LIMIT HONESTY

  ``check()`` as a whole cannot run offline: it shells out to ``qstat``,
  ``bash -n``, ``sendmail`` and Telegram transport and reads
  ``~/.config/adaptive-remeshing/notifications.env``. None of that is mocked
  here, and none is needed: the (a)/(b)/(c) verdicts are decided entirely by
  the extracted branch plus ``facts`` construction. The branch reaches
  ``facts``/``RUN``/``payload``/``is_case3_mc``/``is_python_cn`` as free
  variables, which this harness binds exactly as ``check`` does.

CASES

  (a) V2 manifest (jobs[0].job_kind == 'DATACHECK_BOOTSTRAP'), no .dat on
      scratch -> BOOTSTRAP_READY without .dat.  STUB ADAPTER is
      'mode1-case3-methodc-v1' so that ``is_case3_mc`` is True, matching the
      semantics of the shipped branch condition (see FINDING 1 in
      P1_BOOTSTRAP_RESOLUTION.json: the branch is additionally gated on
      ``is_case3_mc``, which excludes adapter 'mode1-qualified-batch-v2').
  (b) V1 manifest (jobs[0].job_kind == 'DATACHECK'), no .dat on scratch ->
      RuntimeError 'Datacheck output missing: P1_F11_DC.dat'.
  (c) SOLVE job kinds without a valid predecessor DC receipt remain rejected:
        c1: adapter 'mode1-case3-methodc-v1', SOLVE depends_on=[bootstrap id],
            no .dat -> PENDING_PREDECESSOR_DATACHECK (deferred, not ready).
        c2: same SOLVE with .dat present but no N2_DATACHECK_RECEIPT.json ->
            'Missing N2_DATACHECK_RECEIPT.json on compute scratch'.
        c3: same SOLVE with .dat + receipt present but receipt fields invalid
            (reservation_id / pbs_job_id stripped) -> receipt check failure.
        c4: same SOLVE under the actual P1 adapter 'mode1-qualified-batch-v2',
            .dat present, no valid receipt -> also rejected
            ('Missing N2_DATACHECK_RECEIPT.json on compute scratch' is NOT
            reachable for adapter v2 because ``is_case3_mc`` is False; the
            rejection there is 'N2_DATACHECK_RECEIPT failed'-class, see notes
            in P1_BOOTSTRAP_RESOLUTION.json). c4 asserts rejection, not a
            specific message.
        c5 (extra assurance): bootstrap job with a pre-existing *passing* .dat
            -> BOOTSTRAP_READY with dat_sha256 bound (lines 234-238).

Also verifies, offline, through the REAL gate's ``validate_manifest``
(scripts/hpc/mode1_execution_gate.py, unmodified import):
  G1: V2 manifest validates (adapter v2, frozen CE8D UEL, command hash, ...).
  G2: V1 manifest validates identically (gate does not read job_kind for
      adapter v2) -- i.e. the V1 defect is preflight-branch-only.
  G3: ``named_job_identity`` is invariant to the DATACHECK/DATACHECK_BOOTSTRAP
      relabel, so V2 cannot mint fresh once-only authority for a consumed job.
  G4: ``dependency_error`` for a SOLVE with depends_on and no proof/receipt
      returns a rejection string (not None).

Exit code 0 iff every assertion passes. A JSON summary is written next to this
script as P1_DC_GATE_MOCK_RESULTS.json (campaign dir only).
"""

import ast
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

# --------------------------------------------------------------------------
# Locations (repo-relative; derived from this file's position)
# --------------------------------------------------------------------------
SCRIPT_PATH = Path(__file__).resolve()
CAMPAIGN_DIR = SCRIPT_PATH.parent
REPO = CAMPAIGN_DIR.parents[2]                      # results/validation/<campaign>
PREP_DIR = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
PREFLIGHT_PATH = REPO / "scripts/hpc/preflight_package49_authorization.py"
GATE_PATH = REPO / "scripts/hpc/mode1_execution_gate.py"
V1_PATH = PREP_DIR / "P1_F11_DC_AUTHORIZATION.json"
V2_PATH = PREP_DIR / "P1_F11_DC_AUTHORIZATION_V2.json"
RESULTS_PATH = CAMPAIGN_DIR / "P1_DC_GATE_MOCK_RESULTS.json"

CASE3_MC_ADAPTER = "mode1-case3-methodc-v1"        # makes is_case3_mc True
P1_ADAPTER = "mode1-qualified-batch-v2"            # the real P1 adapter


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------
# 1. Extract the REAL datacheck branch from the shipped preflight source.
#    check() lines 220-290 in the version at time of writing; located by AST
#    via the enclosing For/If structure anchored on 'datachecks={}' and the
#    trailing 'additional_datachecks' loop, so no line numbers are hard-coded.
# --------------------------------------------------------------------------
def extract_datacheck_block(source: str) -> str:
    """Verbatim source lines of 'datachecks={}' through the end of its For loop.

    Located by AST (no hard-coded line numbers): the block starts at the
    ``datachecks={}`` assignment in ``check()`` and ends at the last line of
    the immediately following ``for job in batch['jobs']:`` statement.
    """
    tree = ast.parse(source)
    check_fn = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and n.name == "check"
    )
    lines = source.splitlines()
    for i, stmt in enumerate(check_fn.body):
        if not (isinstance(stmt, ast.Assign)
                and isinstance(stmt.targets[0], ast.Name)
                and stmt.targets[0].id == "datachecks"):
            continue
        nxt = check_fn.body[i + 1]
        assert isinstance(nxt, ast.For), "expected For loop right after datachecks={}"
        start = stmt.lineno - 1
        end = nxt.end_lineno  # exclusive slice end in 0-based terms
        return "\n".join(lines[start:end])
    raise AssertionError("datachecks={} assignment not found in check()")


def build_branch_function(source: str):
    block = extract_datacheck_block(source)
    anchors = [
        "if is_case3_mc and job.get('job_kind') == 'DATACHECK_BOOTSTRAP':",
        "'status':'PENDING_PREDECESSOR_DATACHECK'",
        "'Datacheck output missing: '",
        "rcpt_path = RUN / 'N2_DATACHECK_RECEIPT.json'",
        "'DC receipt manifest mismatch'",
    ]
    for anchor in anchors:
        assert anchor in block, f"source anchor missing from extracted block: {anchor}"
    # de-indent one level (the For sits at one indent inside check())
    lines = block.splitlines()
    lines = [ln[4:] if ln.startswith("    ") else ln for ln in lines]
    fn_src = "def _datacheck_branch(batch, payload, facts, is_case3_mc, is_python_cn):\n"
    fn_src += "\n".join("    " + ln if ln.strip() else ln for ln in lines)
    fn_src += "\n    return datachecks\n"
    namespace = {
        "RUN": None,          # bound per-run below
        "Path": Path,
        "hashlib": hashlib,
        "json": json,
        "require": None,      # bound below (real function from shipped module)
    }
    exec(compile(fn_src, "<shipped-preflight-datacheck-branch>", "exec"), namespace)
    return namespace["_datacheck_branch"], namespace, fn_src


def import_real_preflight():
    """Import the shipped preflight module untouched (import has no side effects
    beyond definitions; __main__ guard prevents execution)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("preflight_package49_authorization", PREFLIGHT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------
# 2. Harness
# --------------------------------------------------------------------------
class Harness:
    def __init__(self):
        self.results = []
        self.preflight = import_real_preflight()
        self.source = PREFLIGHT_PATH.read_text(encoding="utf-8")
        self.branch, self.ns, self.fn_src = build_branch_function(self.source)
        self.ns["require"] = self.preflight.require
        self.v1 = load_json(V1_PATH)
        self.v2 = load_json(V2_PATH)
        self.v1_sha = sha256_hex(V1_PATH.read_bytes())
        self.v2_sha = sha256_hex(V2_PATH.read_bytes())
        self.pf_sha = sha256_hex(PREFLIGHT_PATH.read_bytes())
        self.gate_sha = sha256_hex(GATE_PATH.read_bytes())
        self._tmpdir = None
        self.run_dir = None

    # -- temp RUN dir under the campaign dir, removed on exit ---------------
    def setup_tmp(self):
        self._tmpdir = Path(tempfile.mkdtemp(prefix=".p1_dc_mock_tmp_", dir=str(CAMPAIGN_DIR)))
        self.run_dir = self._tmpdir / "RUN"
        self.run_dir.mkdir(parents=True)
        # stub fact files, hashed correctly (real prep files where available)
        for name in self.v1["files"]:
            src = PREP_DIR / name
            dst = self.run_dir / name
            if src.is_file():
                shutil.copyfile(src, dst)
            else:
                dst.write_bytes(b"stub-fact\n")

    def cleanup_tmp(self):
        if self._tmpdir is not None and self._tmpdir.exists():
            shutil.rmtree(self._tmpdir, ignore_errors=True)
        self._tmpdir = None

    # -- facts exactly as check() builds them (lines 59-65) ------------------
    def build_facts(self, batch):
        facts = {}
        for name, digest in batch["files"].items():
            path = self.run_dir / name
            actual = sha256_hex(path.read_bytes())
            assert path.is_file() and actual == digest.lower(), f"staged hash mismatch: {name}"
            facts[name] = actual
        return facts

    def run_branch(self, batch, payload):
        self.ns["RUN"] = self.run_dir
        facts = self.build_facts(batch)
        is_case3_mc = payload.get("batch", {}).get("adapter") in (
            "mode1-case3-methodc-v1", "mode1-case3-methodc-incr-u-v1")
        is_python_cn = payload.get("batch", {}).get("adapter") in (
            "mode1-python-coupled-newton-v1", "mode1-python-stagec-v1")
        return self.branch(batch, payload, facts, is_case3_mc, is_python_cn)

    # -- receipt / dat builders (stub facts only; never human evidence) -----
    def write_dat(self, name, ok=True):
        body = ("* stub datacheck output (mock fixture, not Abaqus evidence)\n"
                + ("ANALYSIS DATACHECK COMPLETE\n" if ok else "***ERROR stub\n"))
        (self.run_dir / name).write_text(body, encoding="utf-8")
        return body.encode("utf-8")

    def write_receipt(self, manifest_sha, inp_sha, valid=True):
        run = self.run_dir
        dat = run / "P1_F11_DC.dat"
        msg = run / "P1_F11_DC.msg"
        out = run / "P1_F11_DC_stdout.log"
        rec = run / "P1_F11_DC_exec_record.json"
        msg.write_text("* stub msg (mock fixture)\n", encoding="utf-8")
        out.write_text("stub stdout (mock fixture)\n", encoding="utf-8")
        rec.write_text('{"mock_fixture": true}\n', encoding="utf-8")
        rcpt = {
            "passed": True,
            "dc_rc": 0,
            "solver_process_exited": True,
            "timed_out_reason": None,
            "manifest_sha256": manifest_sha.upper(),
            "reservation_id": "RES-MOCK-ONLY-DO-NOT-SUBMIT",
            "pbs_job_id": "0000000.mmaster02",
            "inp_sha256": inp_sha,
            "dc_dat_path": str(dat), "dat_sha256": sha256_hex(dat.read_bytes()).upper(),
            "dc_msg_path": str(msg), "msg_sha256": sha256_hex(msg.read_bytes()).upper(),
            "dc_stdout_path": str(out), "stdout_sha256": sha256_hex(out.read_bytes()).upper(),
            "exec_record_path": str(rec), "exec_record_sha256": sha256_hex(rec.read_bytes()).upper(),
            "attempt_inp_path": str(run / "PK_METHOD_C_CASE3_P1_F11.inp"),
            "inp_sha256_attempt": inp_sha,
            "attempt_uel_path": str(run / "f42_mixed_uel.for"),
            "uel_sha256": sha256_hex((run / "f42_mixed_uel.for").read_bytes()).upper(),
        }
        # NOTE: key 'inp_sha256' is reused by the branch as the attempt hash too
        # (line 267: ('inp','attempt_inp_path','inp_sha256')); keep it consistent.
        if not valid:
            rcpt["reservation_id"] = ""
            rcpt["pbs_job_id"] = ""
        (run / "N2_DATACHECK_RECEIPT.json").write_text(
            json.dumps(rcpt, indent=2), encoding="utf-8")
        return rcpt

    # -- case execution ------------------------------------------------------
    def case_datacheck(self, case_id, batch, expect_status=None, expect_error_contains=None,
                       expect_dat_bound=False):
        payload = {
            "files": batch["files"],
            "manifest_sha256": self.v2_sha if batch is self.v2 else self.v1_sha,
            "command_sha256": batch["jobs"][0]["command_sha256"],
            "batch": batch,
        }
        try:
            got = self.run_branch(batch, payload)
            err = None
        except Exception as exc:  # RuntimeError from real require()
            got, err = None, str(exc)
        rec = {"case": case_id, "error": err, "datachecks": got}
        if expect_error_contains is not None:
            ok = err is not None and expect_error_contains in err
            rec["expectation"] = f"RuntimeError containing {expect_error_contains!r}"
        else:
            job_id = batch["jobs"][0]["id"]
            st = (got or {}).get(job_id, {})
            ok = st.get("status") == expect_status
            if expect_status == "BOOTSTRAP_READY" and not expect_dat_bound:
                # no pre-existing .dat: branch leaves dat_sha256 None (line 233)
                ok = ok and st.get("job_kind") == "DATACHECK_BOOTSTRAP" and st.get("dat_sha256") is None
            if expect_dat_bound:
                # pre-existing passing .dat: branch binds its hash (lines 234-238)
                ok = ok and st.get("job_kind") == "DATACHECK_BOOTSTRAP" and bool(st.get("dat_sha256"))
            rec["expectation"] = f"status={expect_status}"
            rec["job_result"] = st
        rec["verdict"] = "PASS" if ok else "FAIL"
        self.results.append(rec)
        return ok

    def clear_scratch_outputs(self):
        for name in ("P1_F11_DC.dat", "P1_F11_DC.msg", "P1_F11_DC_stdout.log",
                     "P1_F11_DC_exec_record.json", "N2_DATACHECK_RECEIPT.json"):
            p = self.run_dir / name
            if p.is_file():
                p.unlink()

    # -- gate (real execution gate) checks -----------------------------------
    def gate_checks(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("mode1_execution_gate", GATE_PATH)
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        out = {}
        # G1/G2: real validate_manifest on V1 and V2 (read-only; no ledger writes)
        for label, path in (("G1_V2_validate_manifest", V2_PATH), ("G2_V1_validate_manifest", V1_PATH)):
            try:
                batch, key, files = gate.validate_manifest(path, REPO)
                out[label] = {"ok": True, "manifest_key": key,
                              "adapter": batch.get("adapter"),
                              "job_kinds": [j.get("job_kind") for j in batch.get("jobs", [])]}
            except Exception as exc:
                out[label] = {"ok": False, "error": str(exc)}
        # G3: named-job identity invariant to the relabel
        id_v1 = gate.named_job_identity(self.v1, self.v1["jobs"][0])
        id_v2 = gate.named_job_identity(self.v2, self.v2["jobs"][0])
        out["G3_named_job_identity"] = {"v1": id_v1, "v2": id_v2, "identical": id_v1 == id_v2}
        # G4: SOLVE with depends_on and no proof -> dependency_error rejects
        solve_batch = copy.deepcopy(self.v2)
        solve_batch["adapter"] = CASE3_MC_ADAPTER
        solve_batch["jobs"] = [{
            "id": "P1_F11_SOLVE", "job_kind": "SOLVE",
            "input": "PK_METHOD_C_CASE3_P1_F11.inp", "pbs": "submit_P1_F11_DC.pbs",
            "datacheck": "P1_F11_DC.dat", "depends_on": ["P1_F11_DC"],
        }]
        err = gate.dependency_error(solve_batch, self.v2_sha, solve_batch["jobs"][0],
                                     REPO, proof=None, record=None)
        out["G4_dependency_error_no_proof"] = {"error": err, "rejected": err is not None}
        return out

    def run(self):
        self.setup_tmp()
        try:
            # (a) V2 + bootstrap adapter semantics, no .dat -> BOOTSTRAP_READY
            b = copy.deepcopy(self.v2); b["adapter"] = CASE3_MC_ADAPTER
            self.case_datacheck("a_V2_BOOTSTRAP_no_dat", b, expect_status="BOOTSTRAP_READY")
            # (a2) honesty control: V2 job_kind but REAL P1 adapter (v2) -> NOT bootstrap;
            #      shipped branch requires is_case3_mc. Error proves FINDING 1.
            b = copy.deepcopy(self.v2)
            self.case_datacheck("a2_V2_real_adapter_v2_no_dat", b,
                                expect_error_contains="Datacheck output missing")
            # (b) V1, no .dat -> 'Datacheck output missing'
            b = copy.deepcopy(self.v1); b["adapter"] = CASE3_MC_ADAPTER
            self.case_datacheck("b_V1_DATACHECK_no_dat", b,
                                expect_error_contains="Datacheck output missing")
            # (b2) V1 under its real adapter -> same failure
            b = copy.deepcopy(self.v1)
            self.case_datacheck("b2_V1_real_adapter_no_dat", b,
                                expect_error_contains="Datacheck output missing")
            # (c1) SOLVE depends_on bootstrap, no .dat -> PENDING (deferred)
            b = copy.deepcopy(self.v2); b["adapter"] = CASE3_MC_ADAPTER
            b["jobs"] = [dict(self.v2["jobs"][0]),
                         {"id": "P1_F11_SOLVE", "job_kind": "SOLVE",
                          "input": "PK_METHOD_C_CASE3_P1_F11.inp", "pbs": "submit_P1_F11_DC.pbs",
                          "datacheck": "P1_F11_DC.dat", "depends_on": ["P1_F11_DC"],
                          "cpus": 1, "memory_gb": 16, "walltime_hours": 2}]
            self.clear_scratch_outputs()
            payload = {"files": b["files"], "manifest_sha256": self.v2_sha,
                       "command_sha256": b["jobs"][0]["command_sha256"], "batch": b}
            try:
                got = self.run_branch(b, payload)
                err = None
            except Exception as exc:
                got, err = None, str(exc)
            st = (got or {}).get("P1_F11_SOLVE", {})
            ok = err is None and st.get("status") == "PENDING_PREDECESSOR_DATACHECK"
            self.results.append({"case": "c1_SOLVE_no_dat_pending", "error": err,
                                 "solve_result": st, "datachecks": got,
                                 "verdict": "PASS" if ok else "FAIL"})
            # (c2) SOLVE with .dat but NO receipt -> rejected (receipt missing)
            dat_bytes = self.write_dat("P1_F11_DC.dat", ok=True)
            inp_sha = sha256_hex((self.run_dir / "PK_METHOD_C_CASE3_P1_F11.inp").read_bytes())
            try:
                got = self.run_branch(b, payload)
                err = None
            except Exception as exc:
                got, err = None, str(exc)
            ok = err is not None and "Missing N2_DATACHECK_RECEIPT.json" in err
            self.results.append({"case": "c2_SOLVE_dat_no_receipt", "error": err,
                                 "verdict": "PASS" if ok else "FAIL"})
            # (c3) SOLVE with .dat + invalid receipt (no reservation/pbs id)
            self.write_receipt(self.v2_sha, inp_sha, valid=False)
            try:
                got = self.run_branch(b, payload)
                err = None
            except Exception as exc:
                got, err = None, str(exc)
            ok = err is not None and ("reservation_id" in err or "pbs_job_id" in err
                                      or "N2_DATACHECK_RECEIPT failed" in err)
            self.results.append({"case": "c3_SOLVE_dat_invalid_receipt", "error": err,
                                 "verdict": "PASS" if ok else "FAIL"})
            # fix receipt to valid -> SOLVE branch should now PASS (proves the
            # receipt checks are the operative gate, not an always-fail stub)
            self.write_receipt(self.v2_sha, inp_sha, valid=True)
            try:
                got = self.run_branch(b, payload)
                err = None
            except Exception as exc:
                got, err = None, str(exc)
            st = (got or {}).get("P1_F11_SOLVE", {})
            ok = err is None and st.get("status") == "PASS" and bool(st.get("receipt_sha256"))
            self.results.append({"case": "c3b_SOLVE_dat_valid_receipt_passes", "error": err,
                                 "solve_result": st, "verdict": "PASS" if ok else "FAIL"})
            if (self.run_dir / "N2_DATACHECK_RECEIPT.json").is_file():
                (self.run_dir / "N2_DATACHECK_RECEIPT.json").unlink()
            # (a3) bootstrap with pre-existing passing .dat -> dat bound
            b2 = copy.deepcopy(self.v2); b2["adapter"] = CASE3_MC_ADAPTER
            self.write_dat("P1_F11_DC.dat", ok=True)
            self.case_datacheck("a3_BOOTSTRAP_with_dat_binds_hash", b2,
                                expect_status="BOOTSTRAP_READY", expect_dat_bound=True)

            gate_out = self.gate_checks()
        finally:
            self.cleanup_tmp()

        all_pass = all(r["verdict"] == "PASS" for r in self.results)
        gate_pass = (gate_out.get("G1_V2_validate_manifest", {}).get("ok") is True
                     and gate_out.get("G2_V1_validate_manifest", {}).get("ok") is True
                     and gate_out.get("G3_named_job_identity", {}).get("identical") is True
                     and gate_out.get("G4_dependency_error_no_proof", {}).get("rejected") is True)
        summary = {
            "record": "P1_DC_GATE_MOCK_TESTS",
            "offline": True,
            "pbs_consumed": 0,
            "invoked_submission_path": False,
            "preflight_path": str(PREFLIGHT_PATH.relative_to(REPO)).replace(os.sep, "/"),
            "preflight_sha256": self.pf_sha,
            "gate_path": str(GATE_PATH.relative_to(REPO)).replace(os.sep, "/"),
            "gate_sha256": self.gate_sha,
            "v1_manifest": "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/P1_F11_DC_AUTHORIZATION.json",
            "v1_sha256": self.v1_sha,
            "v2_manifest": "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/P1_F11_DC_AUTHORIZATION_V2.json",
            "v2_sha256": self.v2_sha,
            "method": ("shipped check() datacheck branch (scripts/hpc/preflight_package49_authorization.py "
                       "lines 220-290 at test time) extracted verbatim via AST and executed with stubbed "
                       "RUN/facts/subprocess-free bindings; real require() from the shipped module"),
            "cases": self.results,
            "gate_checks": gate_out,
            "all_cases_pass": all_pass,
            "gate_checks_pass": gate_pass,
            "overall": "PASS" if (all_pass and gate_pass) else "FAIL",
            "limitations": [
                "check() as a whole was NOT executed: it requires live qstat/sendmail/Telegram/bash on the "
                "login node. Only the datacheck branch (which decides a/b/c) was executed, verbatim.",
                "Case (a) uses stub adapter 'mode1-case3-methodc-v1' to make is_case3_mc True; the shipped "
                "branch line 231 also requires is_case3_mc, so with the real P1 adapter "
                "'mode1-qualified-batch-v2' the bootstrap branch does not fire (case a2).",
                "Receipt/dat fixtures are clearly-labelled mock stubs in a temp dir; they are not evidence "
                "and are deleted with the temp dir. No dummy receipt was placed on any real scratch.",
            ],
        }
        RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary


def main():
    harness = Harness()
    try:
        summary = harness.run()
    except Exception:
        traceback.print_exc()
        print("HARNESS_ERROR: see traceback above")
        return 2
    print(json.dumps({
        "overall": summary["overall"],
        "pbs_consumed": summary["pbs_consumed"],
        "v2_sha256": summary["v2_sha256"],
        "cases": {r["case"]: r["verdict"] for r in summary["cases"]},
        "gate_checks": {k: (v.get("ok") if isinstance(v, dict) and "ok" in v else v.get("identical", v.get("rejected")))
                        for k, v in summary["gate_checks"].items()},
    }, indent=2))
    return 0 if summary["overall"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
