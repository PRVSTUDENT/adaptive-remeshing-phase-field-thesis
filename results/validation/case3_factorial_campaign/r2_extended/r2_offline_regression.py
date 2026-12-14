# -*- coding: utf-8 -*-
"""R2 EXTENDED offline regression (zero PBS) — iter30 APPROVE P1_CE8D_BOOTSTRAP_R2_EXTENDED_IMPLEMENTATION_V1.

Exercises the EDITED COPIES in r2_extended/src/ (real modules, AST-extracted
deciding branches following ce8d_runtime_test.py patterns) plus a REAL
isolated-ledger gate.prepare()+reserve() round-trip under r2_extended/tests_tmp/.

NEVER executed: Invoke-Mode1Execution.ps1, Submit-Mode1Batch.ps1 (copied or
production), qsub, ssh/scp. Writes only under r2_extended/.
"""
import ast, copy, hashlib, importlib.util, json, shutil, sys, tempfile, traceback
from pathlib import Path
from datetime import datetime, timezone, timedelta

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
SRC = HERE / "src"
PREP = REPO / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"
V2_PATH = PREP / "P1_F11_DC_AUTHORIZATION_V2.json"
PF_PATH = SRC / "preflight_package49_authorization.py"
GATE_PATH = SRC / "mode1_execution_gate.py"
TMPROOT = HERE / "tests_tmp"
OUT = HERE / "R2_REGRESSION_RESULTS.json"
METHODC = ("mode1-case3-methodc-v1", "mode1-case3-methodc-incr-u-v1")

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

def extract_branch(source):
    tree = ast.parse(source)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "check")
    lines = source.splitlines()
    for i, stmt in enumerate(fn.body):
        if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "datachecks":
            nxt = fn.body[i+1]; assert isinstance(nxt, ast.For)
            return "\n".join(lines[stmt.lineno-1:nxt.end_lineno])
    raise AssertionError("datachecks block not found")

def build_branch(source, preflight_mod):
    block = extract_branch(source)
    for a in ("is_bootstrap_dc", "'status':'PENDING_PREDECESSOR_DATACHECK'", "'Datacheck output missing: '", "N2_DATACHECK_RECEIPT.json"):
        assert a in block, a
    lines = [ln[4:] if ln.startswith("    ") else ln for ln in block.splitlines()]
    fn_src = "def _branch(batch, payload, facts, is_case3_mc, is_python_cn):\n" + "\n".join("    "+ln if ln.strip() else ln for ln in lines) + "\n    return datachecks\n"
    ns = {"RUN": None, "Path": Path, "hashlib": hashlib, "json": json, "require": preflight_mod.require}
    exec(compile(fn_src, "<r2-copied-preflight-branch>", "exec"), ns)
    return ns["_branch"], ns

def build_prepare_core(source, gate_mod):
    tree = ast.parse(source)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "prepare")
    lines = source.splitlines(); start = end = None
    for stmt in fn.body:
        if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "is_c3mc":
            start = stmt.lineno - 1
        if start is not None and isinstance(stmt, ast.With):
            end = stmt.lineno - 1; break
    assert start is not None and end is not None
    block = "\n".join(lines[start:end])
    for a in ("is_bootstrap_dc", "elif is_bootstrap_dc:", "require(dc.get('status')=='PASS'"):
        assert a in block, a
    ded = [ln[4:] if ln.startswith("    ") else ln for ln in block.splitlines()]
    fn_src = "def _core(batch, proof, files):\n" + "\n".join("    "+ln if ln.strip() else ln for ln in ded) + "\n    return True\n"
    import re as _re
    ns = {"CASE3_METHODC_ADAPTERS": METHODC, "require": gate_mod.require, "re": _re, "Path": Path}
    exec(compile(fn_src, "<r2-copied-gate-prepare-core>", "exec"), ns)
    return ns["_core"], (start+1, end)

def main():
    results = []
    def rec(case, verdict, **kw):
        r = {"case": case, "verdict": verdict}; r.update(kw); results.append(r); return r
    preflight = load_mod("r2_preflight", PF_PATH)
    gate = load_mod("r2_gate", GATE_PATH)
    pf_src = PF_PATH.read_text(encoding="utf-8"); gate_src = GATE_PATH.read_text(encoding="utf-8")
    branch, ns = build_branch(pf_src, preflight)
    core, core_lines = build_prepare_core(gate_src, gate)
    v2 = json.loads(V2_PATH.read_text(encoding="utf-8")); v2_sha = sha(V2_PATH)
    # isolated RUN dir
    TMPROOT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="run_", dir=str(TMPROOT)))
    run = tmp / "RUN"; run.mkdir(parents=True)
    for name in v2["files"]:
        s = PREP / name
        if s.is_file(): shutil.copyfile(s, run / name)
        else: (run / name).write_bytes(b"stub\n")
    def facts(batch):
        f = {}
        for name, exp in batch["files"].items():
            p = run / name; assert p.is_file(), name
            a = sha(p); assert a == exp.lower(), f"hash mismatch {name} {a} != {exp}"; f[name] = a
        return f
    def run_branch(batch):
        ns["RUN"] = run
        payload = {"files": batch["files"], "manifest_sha256": v2_sha, "command_sha256": batch["jobs"][0]["command_sha256"], "batch": batch}
        is_c3 = payload.get("batch", {}).get("adapter") in METHODC
        is_py = payload.get("batch", {}).get("adapter") in ("mode1-python-coupled-newton-v1", "mode1-python-stagec-v1")
        return branch(batch, payload, facts(batch), is_c3, is_py)
    def clear_dat():
        for n in ("P1_F11_DC.dat", "N2_DATACHECK_RECEIPT.json"):
            p = run / n
            if p.is_file(): p.unlink()
    files_v2 = v2["files"]
    # (a) P1 V2 manifest becomes BOOTSTRAP_READY both layers
    try:
        clear_dat()
        dc = run_branch(copy.deepcopy(v2))
        st = dc.get("P1_F11_DC", {})
        boot = {"P1_F11_DC": {"status": "BOOTSTRAP_READY", "job_kind": "DATACHECK_BOOTSTRAP", "input_sha256": files_v2["PK_METHOD_C_CASE3_P1_F11.inp"], "dat_sha256": None}}
        try:
            core(copy.deepcopy(v2), {"datachecks": boot}, dict(files_v2)); core_ok, core_err = True, None
        except Exception as e: core_ok, core_err = False, str(e)
        # also full validate_manifest on REAL v2 file (copied gate)
        try:
            b, k, f = gate.validate_manifest(V2_PATH, REPO); val_ok = True
        except Exception as e: val_ok, k = False, str(e)
        ok = st.get("status") == "BOOTSTRAP_READY" and core_ok and val_ok
        rec("a_P1_V2_BOOTSTRAP_READY_both_layers", "PASS" if ok else "FAIL", preflight_branch=dc, prepare_core_accepted=core_ok, prepare_core_error=core_err, validate_manifest_ok=val_ok, validate_key=k,
            note="preflight copied branch + gate copied prepare-core + copied validate_manifest on real V2 manifest")
    except Exception as e:
        rec("a_P1_V2_BOOTSTRAP_READY_both_layers", "FAIL", error=f"{type(e).__name__}: {e}")
    # (b) unauthorized UEL substitution rejected (alter one file hash -> mismatch)
    try:
        b2 = copy.deepcopy(v2); b2["files"]["f42_mixed_uel.for"] = "0"*64
        try:
            run_branch(b2); e1 = "NO_ERROR"
        except Exception as e: e1 = str(e)
        try:
            gate.validate_manifest(V2_PATH, REPO)  # baseline ok
            # validate rejects by hash-checking files on disk vs manifest: simulate by temp manifest copy with bad hash
            tmpm = tmp / "bad_uel_manifest.json"; bad = copy.deepcopy(v2); bad["files"]["f42_mixed_uel.for"] = "0"*64
            # validate_manifest requires manifest under models/... -> real path check will fire first for tmp; record both layers honestly
            tmpm.write_text(json.dumps(bad, indent=2), encoding="utf-8")
            try: gate.validate_manifest(tmpm, REPO); e2 = "NO_ERROR"
            except Exception as e2x: e2 = str(e2x)
        except Exception as e: e2 = str(e)
        ok = ("mismatch" in e1.lower()) and (e2 != "NO_ERROR")
        rec("b_UEL_substitution_rejected", "PASS" if ok else "FAIL", preflight_facts_error=e1, validate_error=e2,
            note="altered f42_mixed_uel.for digest in copied manifest files dict -> staged-hash mismatch at preflight facts build; gate validate additionally rejected (path-root/hash).")
    except Exception as e:
        rec("b_UEL_substitution_rejected", "FAIL", error=f"{type(e).__name__}: {e}")
    # (d) altered deck input rejected (hash mismatch) — do before (c) to keep ledger clean ordering irrelevant
    try:
        b3 = copy.deepcopy(v2); b3["files"]["PK_METHOD_C_CASE3_P1_F11.inp"] = "f"*64
        try:
            run_branch(b3); e1 = "NO_ERROR"
        except Exception as e: e1 = str(e)
        ok = "mismatch" in e1.lower()
        rec("d_altered_deck_rejected", "PASS" if ok else "FAIL", preflight_facts_error=e1)
    except Exception as e:
        rec("d_altered_deck_rejected", "FAIL", error=f"{type(e).__name__}: {e}")
    # (e) standalone SOLVE without depends_on and without valid PASS+receipt rejected
    try:
        clear_dat()
        solve_job = {"id": "P1_F11_SOLVE", "job_kind": "SOLVE", "input": "PK_METHOD_C_CASE3_P1_F11.inp", "pbs": "submit_P1_F11_DC.pbs", "datacheck": "P1_F11_DC.dat", "depends_on": [], "cpus": 1, "memory_gb": 16, "walltime_hours": 2, "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1, "command": v2["jobs"][0]["command"], "command_sha256": v2["jobs"][0]["command_sha256"], "purpose": "synthetic standalone SOLVE offline (never submitted)"}
        bs = copy.deepcopy(v2); bs["jobs"] = [solve_job]
        try:
            run_branch(bs); e1 = "NO_ERROR"
        except Exception as e: e1 = str(e)
        dep = gate.dependency_error(bs, v2_sha, solve_job, REPO, proof=None, record=None)
        try:
            core(copy.deepcopy(bs), {"datachecks": {}}, dict(files_v2)); pc = "ACCEPTED"
        except Exception as e: pc = str(e)
        ok = ("Datacheck output missing" in e1) and (dep is None) and (pc != "ACCEPTED")
        rec("e_standalone_SOLVE_no_depends_no_PASS_receipt_rejected", "PASS" if ok else "FAIL", branch_error=e1, dependency_error=dep, prepare_core=pc,
            note="dependency_error=None is the known line-530 early-return (no depends_on); rejection comes from preflight fall-through (missing .dat) and prepare-core else-PASS rule. BOOTSTRAP_READY never accepted for SOLVE (see f).")
    except Exception as e:
        rec("e_standalone_SOLVE_no_depends_no_PASS_receipt_rejected", "FAIL", error=f"{type(e).__name__}: {e}")
    # (f) SOLVE with only BOOTSTRAP_READY proof rejected
    try:
        solve_dep = {"id": "P1_F11_SOLVE", "job_kind": "SOLVE", "input": "PK_METHOD_C_CASE3_P1_F11.inp", "pbs": "submit_P1_F11_DC.pbs", "datacheck": "P1_F11_DC.dat", "depends_on": ["P1_F11_DC"], "cpus": 1, "memory_gb": 16, "walltime_hours": 2, "queue": "entry_imfdfkmq", "execution": "single-rank serial", "max_submissions": 1, "command": v2["jobs"][0]["command"], "command_sha256": v2["jobs"][0]["command_sha256"], "purpose": "synthetic dependent SOLVE offline"}
        bd = copy.deepcopy(v2); bd["jobs"] = [copy.deepcopy(v2["jobs"][0]), solve_dep]
        boot_solve = {"P1_F11_SOLVE": {"status": "BOOTSTRAP_READY", "input_sha256": files_v2["PK_METHOD_C_CASE3_P1_F11.inp"], "dat_sha256": None},
                      "P1_F11_DC": {"status": "BOOTSTRAP_READY", "job_kind": "DATACHECK_BOOTSTRAP", "input_sha256": files_v2["PK_METHOD_C_CASE3_P1_F11.inp"], "dat_sha256": None}}
        dep_v2 = gate.dependency_error(bd, v2_sha, solve_dep, REPO, proof={"datachecks": boot_solve}, record=None)
        bdm = copy.deepcopy(bd); bdm["adapter"] = "mode1-case3-methodc-v1"
        dep_mc = gate.dependency_error(bdm, v2_sha, solve_dep, REPO, proof={"datachecks": boot_solve}, record=None)
        try:
            core(copy.deepcopy(bd), {"datachecks": boot_solve}, dict(files_v2)); pc = "ACCEPTED"
        except Exception as e: pc = str(e)
        ok = (dep_v2 is not None) and (dep_mc is not None) and (pc != "ACCEPTED")
        rec("f_SOLVE_only_BOOTSTRAP_READY_rejected", "PASS" if ok else "FAIL", dependency_error_generic_v2=dep_v2, dependency_error_methodc=dep_mc, prepare_core=pc)
    except Exception as e:
        rec("f_SOLVE_only_BOOTSTRAP_READY_rejected", "FAIL", error=f"{type(e).__name__}: {e}")
    # (c) duplicate named-job submission rejected (second reserve attempt) — REAL copied gate prepare+reserve on isolated ledger
    try:
        # isolated model root: manifest must live under models/pandey_kumar_mode1/ for validate_manifest path check.
        # Use a fresh dir under REPO models/.../326.../r2_extended/tests_tmp would violate write-scope; instead
        # point gate root=REPO but ledger under tmp via monkeypatched ledger_path? gate.ledger_path(root) = root/project_coordination/...
        # So create isolated root shim: copy gate module already loaded; create temp root with project_coordination/ and
        # a manifest symlink-equivalent: validate requires path.is_relative_to((root/'models/pandey_kumar_mode1').resolve()).
        # Build isolated_root under TMPROOT with models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11/ copies.
        iso = tmp / "iso_root"; (iso / "project_coordination").mkdir(parents=True)
        md = iso / "models/pandey_kumar_mode1/326_case3_factorial_p1/prep_p1_f11"; md.mkdir(parents=True)
        for name in v2["files"]:
            s = PREP / name
            if s.is_file(): shutil.copyfile(s, md / name)
        man = md / "P1_F11_DC_AUTHORIZATION_V2.json"
        shutil.copyfile(V2_PATH, man)
        # preflight proof bound to this manifest hash: use real copied branch output (BOOTSTRAP_READY) + required fields
        clear_dat(); dc = run_branch(copy.deepcopy(v2))
        proof = {"passed": True, "pbs_email_verified": True, "telegram_verified": True,
                 "candidate_manifest_sha256": sha(man), "file_hashes": dict(v2["files"]),
                 "batch_spec_sha256": hashlib.sha256(json.dumps(v2, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                 "checked_at": datetime.now(timezone.utc).isoformat(), "active_job_count": 0, "datachecks": dc}
        key = gate.prepare({"manifest_path": str(man), "preflight": proof}, root=iso)
        cmd = v2["jobs"][0]["command"]
        r1 = gate.reserve(cmd, root=iso)
        try:
            r2v = gate.reserve(cmd, root=iso); e2 = f"NO_ERROR second={r2v}"
        except Exception as e: e2 = f"{type(e).__name__}: {e}"
        ok = bool(r1) and ("NO_ERROR" not in e2) and ("already" in e2.lower() or "consumed" in e2.lower() or "duplicate" in e2.lower() or "once" in e2.lower())
        rec("c_duplicate_named_job_second_reserve_rejected", "PASS" if ok else "FAIL", manifest_key=key, first_reservation=r1, second_attempt=e2,
            note="REAL copied-gate prepare()+reserve() twice on isolated ledger under tests_tmp/; second attempt must fail once-only. No PBS, no qsub.")
    except Exception as e:
        rec("c_duplicate_named_job_second_reserve_rejected", "FAIL", error=f"{type(e).__name__}: {e}", traceback=traceback.format_exc()[-3000:])
    finally:
        # keep tests_tmp artefacts? keep iso ledger for audit but remove bulky RUN copies of inp? keep as-is (small).
        pass
    summary = {"record": "R2_EXTENDED_OFFLINE_REGRESSION", "pbs_consumed": 0, "invoked_submission_path": False,
               "never_invoked": ["Invoke-Mode1Execution.ps1", "Submit-Mode1Batch.ps1 (copied or production)", "qsub"],
               "copied_preflight_sha256": sha(PF_PATH), "copied_gate_sha256": sha(GATE_PATH),
               "v2_manifest_sha256": v2_sha, "prepare_core_lines_copied": f"{core_lines[0]}-{core_lines[1]}",
               "tmp_run": str(tmp), "cases": results,
               "all_pass": all(r["verdict"] == "PASS" for r in results),
               "overall": "PASS" if all(r["verdict"] == "PASS" for r in results) else "FAIL"}
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"overall": summary["overall"], "cases": {r["case"]: r["verdict"] for r in results}}, indent=2))
    return 0 if summary["overall"] == "PASS" else 1

if __name__ == "__main__":
    sys.exit(main())
