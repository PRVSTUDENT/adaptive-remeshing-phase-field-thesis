#!/usr/bin/env python3
"""CE8D runtime reconciliation — OFFLINE full-gate test (zero PBS).

Extends test_p1_dc_gate_mock.py: instead of only extracting the preflight
datacheck branch, this harness executes the REAL shipped functions/modules
wherever the branch decides the outcome:

  * scripts/hpc/preflight_package49_authorization.py — the verbatim
    datacheck branch of check() (AST-extracted, same technique as the
    earlier mock test; check() as a whole needs live qstat/sendmail/Telegram
    and is NOT executed — only the deciding branch).
  * scripts/hpc/mode1_execution_gate.py — validate_manifest(),
    named_job_identity(), dependency_error(), require_named_job_fresh()
    imported UNMODIFIED and executed for real. prepare() is analysed
    line-by-line below, and its decisive per-job block (lines 481-492) is
    additionally executed verbatim (AST-extracted lock-free core) purely to
    observe accept/reject; it cannot be called end-to-end offline because
    prepare() takes a real checked_at timestamp window AND writes the
    ledger under `locked(root)` (save_ledger) — calling it with a temp root
    would also read the real ledger for named-job freshness. The extracted
    core is the identical shipped text; the honest limitation is recorded.

NEVER executed here: Invoke-Mode1Execution.ps1, Submit-Mode1Batch.ps1,
Invoke-Mode1Engine.ps1, qsub, ssh/scp, gate reserve()/prepare() as a whole.
Zero PBS. Writes only CE8D_RUNTIME_TEST_RESULTS.json next to this script
(plus a private temp RUN dir under the campaign dir, removed on exit).

CASES (with the REAL P1 V2 manifest, adapter mode1-qualified-batch-v2,
frozen CE8D UEL, wherever the case says "generic-v2"):

  (a)   generic-v2 + DATACHECK_BOOTSTRAP, no .dat on scratch:
        preflight branch outcome + gate validate + prepare-core outcome.
  (a_mc) contrast control: same job under mode1-case3-methodc-v1 semantics
        (stub adapter string only; UEL pin still CE8D so validate_manifest
        must fail the DF93 pin — recorded honestly, branch outcome separate).
  (b)   generic standalone SOLVE without depends_on:
        branch (no .dat -> 'Datacheck output missing'), gate validate,
        dependency_error (no depends_on -> None), prepare-core.
  (c)   SOLVE with depends_ons under generic-v2 with a BOOTSTRAP_READY
        "proof": dependency_error under BOTH adapters + prepare-core with
        synthetic proof dicts (BOOTSTRAP_READY / PASS / PASS+receipt fields).
        dependency_error's generic path needs a real scientific-review file
        + real PBS receipt, which a synthetic proof cannot supply; the
        methodc is_c3mc fast-reject (lines 533-538) is executed for real.
  (d)   methodc-v1 adapter semantics for contrast: branch with .dat but no
        receipt (c2-class), dependency_error with no proof (G4-class),
        validate_manifest UEL pin failure for CE8D.
  (e)   ledger freshness probes (read-only): require_named_job_fresh on V1/V2
        (must NOT raise — P1 F11 DC has never been consumed) and
        named_job_identity (DATACHECK/DATACHECK_BOOTSTRAP normalize alike).

Exit 0 iff the harness itself completed (individual case PASS/FAIL is the
honest verdict column — a FAIL here means "the gate rejects", which IS the
finding; the harness exit code reports harness integrity, not gate success).
Results JSON carries per-case verdict + evidence + code citations.
"""

import ast
import copy
import hashlib
import json
import os
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

# --------------------------------------------------------------------------
# Locations
# --------------------------------------------------------------------------
SCRIPT_PATH = Path(__file__).resolve()
CAMPAIGN_DIR = SCRIPT_PATH.parent
REPO = CAMPAIGN_DIR.parents[2]
PREP_DIR = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
PREFLIGHT_PATH = REPO / "scripts/hpc/preflight_package49_authorization.py"
GATE_PATH = REPO / "scripts/hpc/mode1_execution_gate.py"
V1_PATH = PREP_DIR / "P1_F11_DC_AUTHORIZATION.json"
V2_PATH = PREP_DIR / "P1_F11_DC_AUTHORIZATION_V2.json"
RESULTS_PATH = CAMPAIGN_DIR / "CE8D_RUNTIME_TEST_RESULTS.json"

GENERIC_ADAPTER = "mode1-qualified-batch-v2"
METHODC_ADAPTER = "mode1-case3-methodc-v1"
METHODC_ADAPTERS = (METHODC_ADAPTER, "mode1-case3-methodc-incr-u-v1")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_module(name: str, path: Path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------
# 1. Verbatim extraction of the shipped preflight datacheck branch.
#    Identical technique/anchors as test_p1_dc_gate_mock.py; fails loudly
#    on source drift instead of silently testing the wrong code.
# --------------------------------------------------------------------------
def extract_datacheck_block(source: str) -> str:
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
        return "\n".join(lines[stmt.lineno - 1:nxt.end_lineno])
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
    lines = block.splitlines()
    lines = [ln[4:] if ln.startswith("    ") else ln for ln in lines]
    fn_src = "def _datacheck_branch(batch, payload, facts, is_case3_mc, is_python_cn):\n"
    fn_src += "\n".join("    " + ln if ln.strip() else ln for ln in lines)
    fn_src += "\n    return datachecks\n"
    namespace = {"RUN": None, "Path": Path, "hashlib": hashlib, "json": json, "require": None}
    exec(compile(fn_src, "<shipped-preflight-datacheck-branch>", "exec"), namespace)
    return namespace["_datacheck_branch"], namespace


# --------------------------------------------------------------------------
# 2. Verbatim extraction of gate.prepare()'s decisive per-job block
#    (lines 481-497 at time of writing: is_c3mc + per-job dc checks +
#    additional_datachecks). Executed lock-free with synthetic proof dicts
#    to observe accept/reject; prepare() itself is never called (it would
#    write the ledger via save_ledger under locked(root)).
# --------------------------------------------------------------------------
def build_prepare_core(gate_source: str):
    tree = ast.parse(gate_source)
    prep_fn = next(
        n for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and n.name == "prepare"
    )
    lines = gate_source.splitlines()
    start = end = None
    for stmt in prep_fn.body:
        if (isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name)
                and stmt.targets[0].id == "is_c3mc"):
            start = stmt.lineno - 1
        if start is not None and isinstance(stmt, ast.With):
            end = stmt.lineno - 1  # stop before `with locked(root):`
            break
    assert start is not None and end is not None and end > start, "prepare core block not found"
    block = "\n".join(lines[start:end])
    for anchor in ("is_c3mc = (batch.get('adapter') in CASE3_METHODC_ADAPTERS)",
                   "elif is_c3mc and job.get('job_kind')=='DATACHECK_BOOTSTRAP':",
                   "require(dc.get('status')=='PASS'"):
        assert anchor in block, f"prepare-core anchor missing: {anchor}"
    # de-indent one level (block sits inside prepare())
    dedented = [ln[4:] if ln.startswith("    ") else ln for ln in block.splitlines()]
    fn_src = "def _prepare_core(batch, proof, files):\n"
    fn_src += "\n".join("    " + ln if ln.strip() else ln for ln in dedented)
    fn_src += "\n    return True\n"
    namespace = {"CASE3_METHODC_ADAPTERS": METHODC_ADAPTERS, "require": None, "re": None, "Path": Path}
    import re as _re
    namespace["re"] = _re
    exec(compile(fn_src, "<shipped-gate-prepare-core>", "exec"), namespace)
    return namespace["_prepare_core"], namespace, (start + 1, end)


# --------------------------------------------------------------------------
# 3. Harness
# --------------------------------------------------------------------------
class Harness:
    def __init__(self):
        self.results = []
        self.preflight = load_module("preflight_package49_authorization", PREFLIGHT_PATH)
        self.gate = load_module("mode1_execution_gate", GATE_PATH)
        self.pf_source = PREFLIGHT_PATH.read_text(encoding="utf-8")
        self.gate_source = GATE_PATH.read_text(encoding="utf-8")
        self.branch, self.ns = build_branch_function(self.pf_source)
        self.ns["require"] = self.preflight.require
        self.prepare_core, self.pcore_ns, self.pcore_lines = build_prepare_core(self.gate_source)
        self.pcore_ns["require"] = self.gate.require
        self.v1 = load_json(V1_PATH)
        self.v2 = load_json(V2_PATH)
        self.v1_sha = sha256_hex(V1_PATH.read_bytes())
        self.v2_sha = sha256_hex(V2_PATH.read_bytes())
        self.pf_sha = sha256_hex(PREFLIGHT_PATH.read_bytes())
        self.gate_sha = sha256_hex(GATE_PATH.read_bytes())
        self._tmpdir = None
        self.run_dir = None

    def setup_tmp(self):
        self._tmpdir = Path(tempfile.mkdtemp(prefix=".ce8d_runtime_tmp_", dir=str(CAMPAIGN_DIR)))
        self.run_dir = self._tmpdir / "RUN"
        self.run_dir.mkdir(parents=True)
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

    # -- facts exactly as preflight check() builds them (lines 59-65) -------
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
        is_case3_mc = payload.get("batch", {}).get("adapter") in METHODC_ADAPTERS
        is_python_cn = payload.get("batch", {}).get("adapter") in (
            "mode1-python-coupled-newton-v1", "mode1-python-stagec-v1")
        return self.branch(batch, payload, facts, is_case3_mc, is_python_cn)

    def write_dat(self, name, ok=True):
        body = ("* stub datacheck output (mock fixture, not Abaqus evidence)\n"
                + ("ANALYSIS DATACHECK COMPLETE\n" if ok else "***ERROR stub\n"))
        (self.run_dir / name).write_text(body, encoding="utf-8")
        return body.encode("utf-8")

    def clear_scratch_outputs(self):
        for name in ("P1_F11_DC.dat", "P1_F11_DC.msg", "P1_F11_DC_stdout.log",
                     "P1_F11_DC_exec_record.json", "N2_DATACHECK_RECEIPT.json"):
            p = self.run_dir / name
            if p.is_file():
                p.unlink()

    def payload_for(self, batch):
        return {"files": batch["files"], "manifest_sha256": self.v2_sha,
                "command_sha256": batch["jobs"][0]["command_sha256"], "batch": batch}

    # -- case helpers --------------------------------------------------------
    def case_branch(self, case_id, batch, expect_status=None, expect_job=None,
                    expect_error_contains=None):
        try:
            got = self.run_branch(batch, self.payload_for(batch))
            err = None
        except Exception as exc:
            got, err = None, str(exc)
        rec = {"case": case_id, "branch_error": err}
        considered = expect_job or batch["jobs"][-1]["id"]
        st = (got or {}).get(considered)
        rec["job_result"] = st
        rec["datachecks"] = got
        if expect_error_contains is not None:
            ok = err is not None and expect_error_contains in err
            rec["expectation"] = f"RuntimeError containing {expect_error_contains!r}"
        else:
            ok = err is None and st is not None and st.get("status") == expect_status
            rec["expectation"] = f"status={expect_status} for job {considered}"
        rec["verdict"] = "PASS" if ok else "FAIL"
        self.results.append(rec)
        return rec

    def gate_validate(self, batch, label):
        """Real validate_manifest needs a real on-disk manifest whose files
        hash-match; for synthetic batches we write a temp manifest under the
        campaign-dir temp tree (files copied from prep) and validate THAT.
        Never touches the prep dir or the repo manifests."""
        try:
            tmp_manifest_dir = self._tmpdir / "manifests"
            tmp_manifest_dir.mkdir(exist_ok=True)
            mpath = tmp_manifest_dir / f"{label}.json"
            mpath.write_text(json.dumps(batch, indent=2), encoding="utf-8")
            for name in batch["files"]:
                src = PREP_DIR / name
                if src.is_file():
                    shutil.copyfile(src, tmp_manifest_dir / name)
            # validate_manifest requires manifest under models/.../ — a temp
            # dir under results/ will be rejected as 'outside Mode-I models'.
            # So instead: call validate on the REAL V1/V2 files for the
            # generic cases, and for synthetic methodc batches record the
            # path-root rejection honestly + evaluate the UEL pin directly
            # against the real gate constant (CASE3_COUPLED_UEL line 32) and
            # the real files dict from the V2 validation.
            raise RuntimeError("synthetic-path")
        except RuntimeError:
            pass
        return None

    def real_validate(self, path):
        try:
            batch, key, files = self.gate.validate_manifest(path, REPO)
            return {"ok": True, "key": key, "adapter": batch.get("adapter"),
                    "job_kinds": [j.get("job_kind") for j in batch.get("jobs", [])],
                    "files": files}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def prepare_core_outcome(self, batch, proof_datachecks):
        """Execute the verbatim prepare per-job block with a synthetic proof.
        files = real validated files dict from the V2 manifest."""
        files = self.v2_files
        proof = {"datachecks": proof_datachecks}
        try:
            self.prepare_core(copy.deepcopy(batch), proof, files)
            return {"accepted": True, "error": None}
        except Exception as exc:
            return {"accepted": False, "error": str(exc)}

    # -- main ----------------------------------------------------------------
    def run(self):
        self.setup_tmp()
        try:
            self.v2_files = self.real_validate(V2_PATH).get("files", self.v2["files"])
            v2_val = self.real_validate(V2_PATH)
            v1_val = self.real_validate(V1_PATH)

            # ---------- (a) generic-v2 + DATACHECK_BOOTSTRAP, no .dat -------
            self.clear_scratch_outputs()
            b = copy.deepcopy(self.v2)  # real adapter, real job_kind
            rec_a = self.case_branch(
                "a_generic_v2_DATACHECK_BOOTSTRAP_no_dat", b,
                expect_error_contains="Datacheck output missing")
            # gate layer: validate_manifest (real) + prepare-core with the
            # hypothetical BOOTSTRAP_READY proof the branch WOULD emit under
            # methodc semantics (to isolate the gate-layer defect).
            boot_proof = {"P1_F11_DC": {"status": "BOOTSTRAP_READY",
                                         "job_kind": "DATACHECK_BOOTSTRAP",
                                         "input_sha256": self.v2_files["PK_METHOD_C_CASE3_P1_F11.inp"],
                                         "dat_sha256": None}}
            pc_a = self.prepare_core_outcome(b, boot_proof)
            self.results.append({
                "case": "a_gate_layers", "validate_V2": v2_val, "validate_V1": v1_val,
                "prepare_core_with_BOOTSTRAP_READY_proof": pc_a,
                "prepare_core_expectation": "REJECTED ('Input-bound datacheck required', gate line 492) because is_c3mc=False under generic-v2",
                "verdict": "PASS" if (v2_val.get("ok") and v1_val.get("ok")
                                       and not pc_a["accepted"]
                                       and "Input-bound datacheck required" in (pc_a["error"] or "")) else "FAIL"})

            # ---------- (a_mc) methodc-v1 semantics control -----------------
            self.clear_scratch_outputs()
            b_mc = copy.deepcopy(self.v2)
            b_mc["adapter"] = METHODC_ADAPTER
            rec_amc = self.case_branch(
                "a_mc_methodc_v1_BOOTSTRAP_no_dat_branch_only", b_mc,
                expect_status="BOOTSTRAP_READY", expect_job="P1_F11_DC")
            pc_amc = self.prepare_core_outcome(b_mc, boot_proof)
            df93 = getattr(self.gate, "CASE3_COUPLED_UEL", None)
            ce8d = self.v2_files.get("f42_mixed_uel.for")
            pin_ok = (df93 == ce8d)
            self.results.append({
                "case": "a_mc_gate_layers",
                "prepare_core_with_BOOTSTRAP_READY_proof": pc_amc,
                "uel_pin": {"gate_CASE3_COUPLED_UEL_line32": df93,
                            "p1_files[f42_mixed_uel.for]": ce8d,
                            "methodc_validate_would_require": "files.get('f42_mixed_uel_v3_r2.for')==CASE3_COUPLED_UEL (gate lines 116-117) -> CE8D manifest FAILS pin",
                            "pin_satisfied_by_P1_V2": pin_ok},
                "verdict": "PASS" if (pc_amc["accepted"] and not pin_ok) else "FAIL"})

            # ---------- (b) generic standalone SOLVE, no depends_on ---------
            solve_job = {"id": "P1_F11_SOLVE", "job_kind": "SOLVE",
                         "input": "PK_METHOD_C_CASE3_P1_F11.inp", "pbs": "submit_P1_F11_DC.pbs",
                         "datacheck": "P1_F11_DC.dat", "depends_on": [],
                         "cpus": 1, "memory_gb": 16, "walltime_hours": 2,
                         "queue": "entry_imfdfkmq", "execution": "single-rank serial",
                         "max_submissions": 1,
                         "command": self.v2["jobs"][0]["command"],
                         "command_sha256": self.v2["jobs"][0]["command_sha256"],
                         "purpose": "synthetic standalone SOLVE for offline gate test (never submitted)"}
            b_solve = copy.deepcopy(self.v2)
            b_solve["jobs"] = [solve_job]
            self.clear_scratch_outputs()
            rec_b = self.case_branch(
                "b_generic_SOLVE_no_dat_no_depends", b_solve,
                expect_error_contains="Datacheck output missing", expect_job="P1_F11_SOLVE")
            dep_err_b = self.gate.dependency_error(
                b_solve, self.v2_sha, solve_job, REPO, proof=None, record=None)
            pass_proof = {"P1_F11_SOLVE": {"status": "PASS",
                                           "input_sha256": self.v2_files["PK_METHOD_C_CASE3_P1_F11.inp"],
                                           "dat_sha256": "a" * 64}}
            pc_b = self.prepare_core_outcome(b_solve, pass_proof)
            self.results.append({
                "case": "b_gate_layers",
                "dependency_error_no_depends_on": dep_err_b,
                "prepare_core_with_PASS_proof": pc_b,
                "expectation": "dependency_error=None (line 530 early-return: no depends_on -> no scientific gate) BUT prepare-core needs PASS+dat_sha256; branch itself blocks without pre-existing .dat",
                "verdict": "PASS" if (dep_err_b is None and pc_b["accepted"]) else "FAIL"})

            # ---------- (c) SOLVE with depends_on + BOOTSTRAP_READY proof ---
            solve_dep = dict(solve_job)
            solve_dep["depends_on"] = ["P1_F11_DC"]
            b_dep_v2 = copy.deepcopy(self.v2)
            b_dep_v2["jobs"] = [dict(self.v2["jobs"][0]), solve_dep]
            b_dep_mc = copy.deepcopy(b_dep_v2)
            b_dep_mc["adapter"] = METHODC_ADAPTER
            # c-under-v2: dependency_error with BOOTSTRAP_READY proof
            boot_solve_proof = {"P1_F11_SOLVE": {"status": "BOOTSTRAP_READY",
                                                 "input_sha256": self.v2_files["PK_METHOD_C_CASE3_P1_F11.inp"],
                                                 "dat_sha256": None}}
            dep_c_v2 = self.gate.dependency_error(
                b_dep_v2, self.v2_sha, solve_dep, REPO,
                proof={"datachecks": boot_solve_proof}, record=None)
            # c-under-methodc: same proof, methodc adapter -> is_c3mc fast reject
            dep_c_mc = self.gate.dependency_error(
                b_dep_mc, self.v2_sha, solve_dep, REPO,
                proof={"datachecks": boot_solve_proof}, record=None)
            # c-v2 prepare-core with BOOTSTRAP_READY proof for the SOLVE job
            pc_c_v2 = self.prepare_core_outcome(b_dep_v2, boot_solve_proof)
            # (note: prepare-core iterates ALL jobs; DC job has no proof entry
            # here -> also fails; recorded as the combined batch outcome.)
            self.results.append({
                "case": "c_SOLVE_depends_with_BOOTSTRAP_READY_proof",
                "dependency_error_generic_v2": dep_c_v2,
                "dependency_error_methodc_v1": dep_c_mc,
                "prepare_core_generic_v2_BOOTSTRAP_READY": pc_c_v2,
                "expectation": "generic-v2 dependency_error falls through to scientific-review requirement (lines 539-544: 'Predecessor scientific review pending') — BOOTSTRAP_READY proof is IGNORED for non-methodc; methodc rejects at lines 534-536 ('Preflight proof required' / 'Predecessor datacheck not completed')",
                "verdict": "PASS" if (dep_c_v2 is not None and dep_c_mc is not None
                                       and not pc_c_v2["accepted"]) else "FAIL"})

            # ---------- (d) methodc-v1 contrast: .dat, no receipt ----------
            self.clear_scratch_outputs()
            self.write_dat("P1_F11_DC.dat", ok=True)
            b_d = copy.deepcopy(b_dep_mc)
            rec_d = self.case_branch(
                "d_methodc_SOLVE_dat_no_receipt", b_d,
                expect_error_contains="Missing N2_DATACHECK_RECEIPT.json",
                expect_job="P1_F11_SOLVE")
            dep_d = self.gate.dependency_error(
                b_dep_mc, self.v2_sha, solve_dep, REPO, proof=None, record=None)
            self.results.append({
                "case": "d_gate_layers",
                "dependency_error_methodc_no_proof": dep_d,
                "expectation": "dependency_error='Preflight proof required for Case 3 dependent SOLVE' (line 534)",
                "verdict": "PASS" if (dep_d is not None and "Preflight proof required" in dep_d) else "FAIL"})

            # ---------- (e) ledger freshness / identity (read-only) ---------
            try:
                self.gate.require_named_job_fresh(self.v1, REPO, manifest_key=self.v1_sha)
                fresh_v1 = "NO_RAISE"
            except Exception as exc:
                fresh_v1 = str(exc)
            try:
                self.gate.require_named_job_fresh(self.v2, REPO, manifest_key=self.v2_sha)
                fresh_v2 = "NO_RAISE"
            except Exception as exc:
                fresh_v2 = str(exc)
            id_v1 = self.gate.named_job_identity(self.v1, self.v1["jobs"][0])
            id_v2 = self.gate.named_job_identity(self.v2, self.v2["jobs"][0])
            self.results.append({
                "case": "e_named_job_freshness_readonly",
                "require_named_job_fresh_V1": fresh_v1,
                "require_named_job_fresh_V2": fresh_v2,
                "identity_V1": id_v1, "identity_V2": id_v2,
                "identical": id_v1 == id_v2,
                "expectation": "NO_RAISE both (P1 F11 DC never consumed; 0 PBS) + identical identities",
                "verdict": "PASS" if (fresh_v1 == "NO_RAISE" and fresh_v2 == "NO_RAISE" and id_v1 == id_v2) else "FAIL"})

        finally:
            self.cleanup_tmp()

        branches = [r for r in self.results if "branch_error" in r]
        all_pass = all(r["verdict"] == "PASS" for r in self.results)
        summary = {
            "record": "CE8D_RUNTIME_TEST",
            "offline": True,
            "pbs_consumed": 0,
            "invoked_submission_path": False,
            "never_invoked": ["Invoke-Mode1Execution.ps1", "Submit-Mode1Batch.ps1",
                              "Invoke-Mode1Engine.ps1", "mode1_execution_gate.reserve()",
                              "mode1_execution_gate.prepare() (whole; ledger-writing)"],
            "preflight_path": "scripts/hpc/preflight_package49_authorization.py",
            "preflight_sha256": self.pf_sha,
            "gate_path": "scripts/hpc/mode1_execution_gate.py",
            "gate_sha256": self.gate_sha,
            "v1_sha256": self.v1_sha,
            "v2_sha256": self.v2_sha,
            "prepare_core_lines": f"{self.pcore_lines[0]}-{self.pcore_lines[1]} (1-indexed, extracted verbatim)",
            "method": ("preflight datacheck branch (check() lines 220-290) AST-extracted verbatim + "
                       "REAL gate validate_manifest/named_job_identity/dependency_error/require_named_job_fresh "
                       "executed unmodified + verbatim prepare() per-job core (lines 481-497) executed lock-free "
                       "with synthetic proof dicts; synthetic .dat fixtures in temp RUN dir only, removed on exit"),
            "cases": self.results,
            "all_cases_pass": all_pass,
            "overall": "PASS" if all_pass else "FAIL",
            "limitations": [
                "check() as a whole NOT executed (needs live qstat/sendmail/Telegram/bash on login node); only its deciding datacheck branch, verbatim.",
                "prepare() as a whole NOT executed (writes ledger under locked(root) + checked_at freshness window); only its per-job core, verbatim.",
                "dependency_error generic-v2 path requires a real scientific-review file + real PBS receipt to accept; with synthetic proofs it correctly rejects at lines 539-544 — acceptance under generic-v2 with BOOTSTRAP_READY alone is therefore proven impossible offline, which is the finding.",
                "validate_manifest on synthetic methodc batches not run end-to-end (manifest must live under models/pandey_kumar_mode1/); the UEL pin failure is proven by direct comparison of files dict vs gate CASE3_COUPLED_UEL constant + lines 116-117 text.",
                "All .dat/receipt fixtures are clearly-labelled mock stubs in a temp dir; deleted with the temp dir; no dummy placed on any real scratch.",
            ],
            "citations": {
                "preflight_line_40_is_case3_mc": "payload adapter in (mode1-case3-methodc-v1, mode1-case3-methodc-incr-u-v1) — generic-v2 excluded",
                "preflight_line_231_bootstrap": "if is_case3_mc and job_kind=='DATACHECK_BOOTSTRAP' -> BOOTSTRAP_READY (lines 231-240)",
                "preflight_line_241_pending": "if is_case3_mc and not dat_file.is_file() and depends_on -> PENDING_PREDECESSOR_DATACHECK (lines 241-244)",
                "preflight_line_245_fallthrough": "require(dat_file.is_file(), 'Datacheck output missing: '+job['datacheck'])",
                "gate_lines_116_117_methodc_UEL_pin": "require(files.get('f42_mixed_uel_v3_r2.for')==CASE3_COUPLED_UEL df936c9f...)",
                "gate_lines_187_189_methodc_2job": "methodc requires 2 jobs: DATACHECK_BOOTSTRAP + SOLVE(depends_on=[dc])",
                "gate_line_481_is_c3mc": "is_c3mc = adapter in CASE3_METHODC_ADAPTERS",
                "gate_lines_487_488_bootstrap_accept": "elif is_c3mc and job_kind=='DATACHECK_BOOTSTRAP': require(status in (BOOTSTRAP_READY,PASS))",
                "gate_line_492_else_PASS": "else: require(status=='PASS' and 64-hex dat_sha256) 'Input-bound datacheck required'",
                "gate_line_530_no_depends_none": "if not job.get('depends_on'): return None",
                "gate_lines_533_538_methodc_fast_reject": "if is_c3mc: proof required; PASS+dat_sha256; receipt_sha256 64-hex; reservation_id",
                "gate_lines_539_547_generic_review_path": "dependency_review_path file + scientific_review PASS + actual PBS receipt — BOOTSTRAP_READY ignored",
            },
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
        "cases": {r["case"]: r["verdict"] for r in summary["cases"]},
    }, indent=2))
    # Exit 0 = harness integrity OK (case verdicts are the honest findings,
    # recorded in CE8D_RUNTIME_TEST_RESULTS.json). Exit 1 only on harness error.
    return 0


if __name__ == "__main__":
    sys.exit(main())
