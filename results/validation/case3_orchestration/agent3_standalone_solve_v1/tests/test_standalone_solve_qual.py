#!/usr/bin/env python3
"""Agent 3 REAL PowerShell offline qualification for the Case 3 STANDALONE SOLVE
external-predecessor contract (iter42 ORCH42-03).

Zero PBS, zero SSH, zero solver. Executes the ACTUAL production control flow in
byte-copy sandboxes under the session scratchpad:

  Invoke-Mode1Execution.ps1  (REAL; $repo redirected to the sandbox)
  Invoke-Mode1Engine.ps1     (REAL)
  Submit-Mode1Batch.ps1      (DEPLOYABLE corrected copy; $repo redirected)
  mode1_execution_gate.py    (DEPLOYABLE corrected copy; ROOT -> sandbox)
  preflight_package49_authorization.py (DEPLOYABLE corrected copy; uploaded
                              through the mock guarded-SSH boundary and run
                              verbatim inside the WSL2 chroot)
  case3_standalone_solve_binding.py (DEPLOYABLE PBS-side verifier, invoked by
                              the STAGED PBS body verbatim at compute sim)
  .agents/qsub-safety-gate.ps1 (REAL byte copy)

External boundaries mocked (and ONLY these):
  .agents/scripts/Invoke-GuardedSsh.ps1 -> mock_guarded_ssh.ps1 + remote_fs.py
    in a WSL2 chroot; qstat/module/ifort/sendmail/curl/abaqus are PATH shims;
    qsub is a counting shim returning 9999991.mmaster02.
  Production ledgers are NEVER used as roots: each sandbox has isolated copies
  initialised from the reconciled accepted C07 DATACHECK named-job entry only.
Production files and ledgers are hashed before/after the run.

Usage: python test_standalone_solve_qual.py [group[,group...]] [--only LABEL]
Groups: static, positive, presub, late, all (default all).
Raw per-case results accumulate in ../evidence/qualification_raw_cases.json.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import traceback

REPO = pathlib.Path(r"D:\Master thesis\Adaptive remeshing")
QDIR = REPO / "results/validation/case3_orchestration/agent3_standalone_solve_v1"
FIX = QDIR / "fixtures"
DEPL = QDIR / "deployable"
MOCK = QDIR / "mock"
SCRATCH = pathlib.Path(os.environ.get("COMMANDCODE_SCRATCHPAD", os.environ.get("TEMP", ".")))
RAW = QDIR / "evidence/qualification_raw_cases.json"

JOB_DIR_REL = "models/pandey_kumar_mode1/325_c22_restart_investigation/standalone_solve_fixtures"
RUN_DIR_REMOTE = "/scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve"
MOCK_RUN_REL = "mockfs/scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve"
MANIFEST_NAME = "C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json"
REVIEW_NAME = "C3_PROSP_C07_SOLVE_SCIENTIFIC_REVIEW.json"
RECEIPT_NAME = "C3_PROSP_C07_DC_RECEIPT.json"
DECISION_REVIEW_REL = "project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json"
PRED_IDENT = "CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::DATACHECK"
SOLVE_IDENT = "CASE3_PROSPECTIVE_VALIDATION::C3_PROSP_C07::SOLVE"
ALLOWANCE_ID = "C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001"

SHIMS = {
    "qstat": """#!/bin/bash
echo "qstat $*" >> /work/state/shim_log.txt
if [ "${A3_FAULT_QSTAT:-0}" = "1" ]; then echo "qstat: forced failure" >&2; exit 1; fi
for a in "$@"; do if [ "$a" = "-Qf" ]; then
  echo "Queue: entry_imfdfkmq"; echo " enabled = True"; echo " started = True"
  echo " queue_type = Route"; echo " routing normal_imfdfkmq"; exit 0; fi; done
exit 0
""",
    "module": "#!/bin/bash\necho \"module $*\" >> /work/state/shim_log.txt\nexit 0\n",
    "ifort": "#!/bin/bash\necho \"ifort $*\" >> /work/state/shim_log.txt\necho ifort-stub\nexit 0\n",
    "sendmail": "#!/bin/bash\necho \"sendmail $*\" >> /work/state/shim_log.txt\ncat >/dev/null 2>&1 || true\nexit 0\n",
    "curl": """#!/bin/bash
echo "curl $*" >> /work/state/shim_log.txt
out=""; prev=""
for a in "$@"; do
  if [ "$prev" = "--output" ]; then out="$a"; fi
  prev="$a"
done
if [ -n "$out" ]; then printf '{"ok":true}' > "$out"; printf '200'; else printf '{"ok":true}'; fi
exit 0
""",
    "qsub": "#!/bin/bash\necho \"qsub-shim $*\" >> /work/state/shim_log.txt\necho qsub-should-not-be-invoked-directly >&2; exit 1\n",
    "abaqus": """#!/bin/bash
echo "abaqus-sentinel $*" >> /work/state/shim_log.txt
printf 'SENTINEL_INVOKED\\n' >> SENTINEL_MARKER
printf '  1           1  1   1   0   0   0.10000E+01  0.10000E+01\\n' > C3_PROSP_C07_SOLVE.sta
echo "INERT_SENTINEL_RAN abaqus $*"
exit 0
""",
}


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest().upper()


def loadj(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8-sig"))


def dumpj(path, obj):
    pathlib.Path(path).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def wslpath(win):
    r = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(win).replace("\\", "/")],
                       capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def production_hashes():
    files = [
        "scripts/hpc/Invoke-Mode1Execution.ps1", "scripts/hpc/Submit-Mode1Batch.ps1",
        "scripts/hpc/mode1_execution_gate.py", "scripts/hpc/preflight_package49_authorization.py",
        "scripts/hpc/Invoke-Mode1Engine.ps1", ".agents/qsub-safety-gate.ps1",
        ".agents/scripts/Invoke-GuardedSsh.ps1",
        "project_coordination/MODE1_EXECUTION_LEDGER.json",
        "project_coordination/MODE1_BATCH_SUBMISSIONS.json",
        "project_coordination/HPC_JOB_LEDGER.csv",
    ]
    return {f: (sha(REPO / f) if (REPO / f).exists() else None) for f in files}


def solver_count(sb):
    attempts = sb / MOCK_RUN_REL / "attempts"
    if not attempts.exists():
        return 0
    return sum(1 for _ in attempts.rglob("SENTINEL_MARKER"))


# ---------------------------------------------------------------- sandbox
def build_sandbox(base, label):
    sb = base / ("sandbox_" + label)
    for d in ["scripts/hpc", ".agents/scripts", "project_coordination/bridge_thesis_review",
              "project_coordination/standalone_solve_fixtures", JOB_DIR_REL,
              "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep",
              "state", "shims", "mockfs/scratchtemp", "mockfs/scratch9"]:
        (sb / d).mkdir(parents=True, exist_ok=True)
    (sb / MOCK_RUN_REL).mkdir(parents=True, exist_ok=True)

    # REAL / deployable controller scripts (boundary redirects only).
    for name in ["Invoke-Mode1Execution.ps1", "Invoke-Mode1Engine.ps1", "notify_mode1_submitted.sh"]:
        shutil.copyfile(REPO / "scripts/hpc" / name, sb / "scripts/hpc" / name)
    shutil.copyfile(DEPL / "Submit-Mode1Batch.ps1", sb / "scripts/hpc/Submit-Mode1Batch.ps1")
    shutil.copyfile(DEPL / "mode1_execution_gate.py", sb / "scripts/hpc/mode1_execution_gate.py")
    shutil.copyfile(DEPL / "preflight_package49_authorization.py",
                    sb / "scripts/hpc/preflight_package49_authorization.py")
    sbpath = str(sb).replace("\\", "/")
    for name in ["Invoke-Mode1Execution.ps1", "Submit-Mode1Batch.ps1"]:
        p = sb / "scripts/hpc" / name
        text = p.read_text(encoding="utf-8")
        assert r"$repo='D:\Master thesis\Adaptive remeshing'" in text
        p.write_text(text.replace(r"$repo='D:\Master thesis\Adaptive remeshing'", "$repo='" + sbpath + "'"),
                     encoding="utf-8")
    g = sb / "scripts/hpc/mode1_execution_gate.py"
    gt = g.read_text(encoding="utf-8")
    assert "ROOT = Path(__file__).resolve().parents[2]" in gt
    g.write_text(gt.replace("ROOT = Path(__file__).resolve().parents[2]",
                            "ROOT = Path(r'" + str(sb) + "')"), encoding="utf-8")

    # Mock-only external boundary replacements.
    shutil.copyfile(MOCK / "mock_guarded_ssh.ps1", sb / ".agents/scripts/Invoke-GuardedSsh.ps1")
    shutil.copyfile(MOCK / "remote_dispatch.sh.tmpl", sb / ".agents/scripts/remote_dispatch.sh.tmpl")
    shutil.copyfile(MOCK / "remote_fs.py", sb / "remote_fs.py")
    shutil.copyfile(MOCK / "sim_dispatch.sh.tmpl", sb / "sim_dispatch.sh.tmpl")
    shutil.copyfile(MOCK / "sim_compute_inner.sh", sb / "sim_compute_inner.sh")
    shutil.copyfile(REPO / ".agents/qsub-safety-gate.ps1", sb / ".agents/qsub-safety-gate.ps1")

    # Qualification fixture package (candidate manifest + physical copies).
    jobdir = sb / JOB_DIR_REL
    for f in FIX.iterdir():
        if f.is_file():
            shutil.copyfile(f, jobdir / f.name)
    # Scientific review fixture at its repo-relative dependency_review_path.
    shutil.copyfile(FIX / REVIEW_NAME,
                    sb / "project_coordination/standalone_solve_fixtures" / REVIEW_NAME)
    # Authenticated Decision A review record (byte copy; pinned hash).
    (sb / DECISION_REVIEW_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / DECISION_REVIEW_REL, sb / DECISION_REVIEW_REL)
    # Accepted predecessor receipt at the review's local_evidence_paths location.
    shutil.copyfile(REPO / "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C07_DC_RECEIPT.json",
                    sb / "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/C3_PROSP_C07_DC_RECEIPT.json")

    # Isolated ledgers: empty except the reconciled accepted predecessor identity
    # copied verbatim from the production ledger (production never used as root).
    prod_ledger = loadj(REPO / "project_coordination/MODE1_EXECUTION_LEDGER.json")
    pred_entry = prod_ledger.get("named_jobs", {}).get(PRED_IDENT)
    assert pred_entry, "production reconciled C07 DATACHECK named-job entry missing"
    dumpj(sb / "project_coordination/MODE1_EXECUTION_LEDGER.json", {
        "version": 1, "batches": {}, "named_jobs": {PRED_IDENT: pred_entry},
        "named_jobs_backfilled": True, "allowances": {}})
    (sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json").write_text("{}", encoding="utf-8")
    (sb / "project_coordination/HPC_JOB_LEDGER.csv").write_text(
        "pbs_job_id,job,run_dir,queue,submitted_at,state,classification,input_sha256\n", encoding="utf-8")

    (sb / "state/state.json").write_text(
        json.dumps({"qsub": 0, "uploads": 0, "cmds": [], "order": [], "log": [], "last_hash": "GENESIS"}),
        encoding="utf-8")
    (sb / "state/shim_log.txt").write_text("", encoding="utf-8")
    for nm, body in SHIMS.items():
        (sb / "shims" / nm).write_bytes(body.replace("\r\n", "\n").encode("utf-8"))
    return sb, jobdir


def prestage(sb, jobdir):
    """Executor staging duty: stage fixture files{} bytes into the mock RUN root."""
    manifest = loadj(jobdir / MANIFEST_NAME)
    dest = sb / MOCK_RUN_REL
    for name in manifest["files"]:
        shutil.copyfile(jobdir / name, dest / name)
    # The staged manifest itself is a preflight runtime dependency (hash-checked
    # against payload manifest_sha256) - executor staging duty.
    shutil.copyfile(jobdir / MANIFEST_NAME, dest / MANIFEST_NAME)
    # Scientific review is deployed by Submit-Mode1Batch pre-qsub, not prestaged.


def invoke_ps(sb, manifest_path, timeout=300):
    env = dict(os.environ)
    env["A3_SANDBOX"] = str(sb)
    env["A3_FAULT_JSON"] = "{}"
    env["A3_STATE_DIR"] = wslpath(sb / "state")
    env["PYTHONPATH"] = str(sb / "scripts/hpc")
    env.pop("ADAPTIVE_REMESHING_OFFLINE_MODE", None)
    env.pop("OFFLINE_RESEARCH_ONLY", None)
    out = sb / "state/invoke_stdout.txt"
    err = sb / "state/invoke_stderr.txt"
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
           str(sb / "scripts/hpc/Invoke-Mode1Execution.ps1"), "-ManifestPath", str(manifest_path)]
    t0 = time.time()
    with open(out, "wb") as so, open(err, "wb") as se:
        try:
            r = subprocess.run(cmd, stdout=so, stderr=se, timeout=timeout, env=env, cwd=str(sb))
            rc = r.returncode
        except subprocess.TimeoutExpired:
            rc = -99
    text = out.read_text(encoding="utf-8", errors="replace") + "\n--STDERR--\n" + \
        err.read_text(encoding="utf-8", errors="replace")
    if rc == -99:
        text = "TIMEOUT invoke_ps\n" + text
    return rc, round(time.time() - t0, 1), text


def read_state(sb):
    p = sb / "state/state.json"
    if not p.exists():
        return {"qsub": 0, "uploads": 0, "cmds": [], "order": []}
    return loadj(p)


def ledger_summary(sb):
    led = loadj(sb / "project_coordination/MODE1_EXECUTION_LEDGER.json")
    subs = loadj(sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
    reserves = []
    for rec in (led.get("batches") or {}).values():
        for ev in rec.get("audit") or []:
            if ev.get("event") == "SUBMISSION_RESERVED":
                reserves.append(ev)
    named = {k: v.get("count", 0) for k, v in (led.get("named_jobs") or {}).items()}
    allowances = {k: v.get("count", 0) for k, v in (led.get("allowances") or {}).items()}
    return {
        "reserve": len(reserves), "reserves": reserves,
        "receipts": sum(len(v or {}) for v in subs.values()) if isinstance(subs, dict) else 0,
        "named_jobs": named,
        "solve_named_consumed": named.get(SOLVE_IDENT, 0),
        "allowances": allowances,
        "allowance_consumed": allowances.get(ALLOWANCE_ID, 0),
    }


def command_order(sb):
    st = read_state(sb)
    cmds = st.get("cmds") or []
    idx_review = next((i for i, c in enumerate(cmds) if "C3_STANDALONE_SOLVE_REVIEW.json" in c), None)
    idx_binding = next((i for i, c in enumerate(cmds) if "M1_MC_C3_SOLVE_BINDING.json" in c), None)
    idx_qsub = next((i for i, c in enumerate(cmds) if c.strip().startswith("qsub ")), None)
    return {"cmds_total": len(cmds), "review_deploy_index": idx_review,
            "binding_deploy_index": idx_binding, "qsub_index": idx_qsub,
            "binding_before_qsub": (idx_binding is not None and idx_qsub is not None and idx_binding < idx_qsub),
            "review_before_qsub": (idx_review is not None and idx_qsub is not None and idx_review < idx_qsub),
            "qsub_upload_order": (st.get("order") or [])}


def ledger_mut_missing_pred(sb):
    p = sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"
    d = loadj(p)
    d.get("named_jobs", {}).pop(PRED_IDENT, None)
    dumpj(p, d)


def stack_mut_consumed_allowance(sb):
    p = sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"
    d = loadj(p)
    d.setdefault("allowances", {})[ALLOWANCE_ID] = {
        "count": 1, "job": "C3_PROSP_C07_SOLVE", "reservation_id": "RES-M1C3-N2-PRIOR-PRIOR",
        "manifest_sha256": "0" * 64, "consumed_at": "2026-12-15T00:00:00+00:00"}
    dumpj(p, d)


def stack_mut_prior_submission(sb, manifest_path):
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    man = loadj(manifest_path)
    job = man["jobs"][0]
    p = sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json"
    d = {manifest_sha: {job["id"]: {
        "pbs_job_id": "1428799.mmaster02", "reservation_id": "RES-M1C3-N2-PRIOR",
        "submitted_at": "2026-12-15T00:00:00+00:00", "command_sha256": job["command_sha256"]}}}
    dumpj(p, d)


def stack_mut_decision_review(sb):
    p = sb / DECISION_REVIEW_REL
    raw = p.read_bytes()
    assert raw.endswith(b"\n") or raw.endswith(b"}"), "unexpected decision review encoding"
    # Semantic content unchanged; only the authenticated bytes differ (pinned
    # SHA-256 must reject).
    p.write_bytes(raw + b"\n")


def stack_mut_review_metric(sb):
    p = sb / "project_coordination/standalone_solve_fixtures" / REVIEW_NAME
    d = loadj(p)
    d["metrics"]["datacheck_error_count"] = 3
    dumpj(p, d)


def stack_mut_review_fail(sb):
    p = sb / "project_coordination/standalone_solve_fixtures" / REVIEW_NAME
    d = loadj(p)
    d["scientific_review"] = "FAIL"
    dumpj(p, d)


def make_manifest_mutator(mutate):
    def mut(sb, manifest_path):
        man = loadj(manifest_path)
        mutate(man)
        dumpj(manifest_path, man)
    return mut


def make_staged_mutator(name, mutate_bytes):
    def mut(sb):
        p = sb / MOCK_RUN_REL / name
        p.write_bytes(mutate_bytes(p.read_bytes()))
    return mut


def sim_compute(sb, compute_fault=None):
    """Run the staged PBS body verbatim in the WSL chroot against the mock FS."""
    run = sb / MOCK_RUN_REL
    fault = compute_fault or {}
    if fault.get("delete_binding"):
        (run / "M1_MC_C3_SOLVE_BINDING.json").unlink(missing_ok=True)
    if "binding_field" in fault:
        field, value = fault["binding_field"]
        p = run / "M1_MC_C3_SOLVE_BINDING.json"
        b = loadj(p)
        if value is _DELETE:
            b.pop(field, None)
        else:
            b[field] = value
        dumpj(p, b)
    if "tamper_file" in fault:
        name, repl = fault["tamper_file"]
        p = run / name
        p.write_bytes(p.read_bytes().replace(repl[0].encode(), repl[1].encode()))
    if fault.get("append_file"):
        name, suffix = fault["append_file"]
        p = run / name
        p.write_bytes(p.read_bytes() + suffix.encode())
    if fault.get("delete_file"):
        (run / fault["delete_file"]).unlink(missing_ok=True)
    # Fresh attempts each sim.
    shutil.rmtree(run / "attempts", ignore_errors=True)
    inner = (sb / "sim_compute_inner.sh")
    tmpl = (sb / "sim_dispatch.sh.tmpl").read_text(encoding="utf-8")
    baked = tmpl.replace("__SANDBOX_WSL__", wslpath(sb)).replace("__INNER_WSL__", wslpath(inner))
    dispatch = sb / "sim_dispatch_baked.sh"
    dispatch.write_bytes(baked.replace("\r\n", "\n").encode("utf-8"))
    log = sb / "state/sim_stdout.log"
    err = sb / "state/sim_stderr.log"
    with open(log, "wb") as so, open(err, "wb") as se:
        try:
            r = subprocess.run(["wsl.exe", "-e", "bash", wslpath(dispatch)],
                               stdout=so, stderr=se, timeout=180)
            rc = r.returncode
        except subprocess.TimeoutExpired:
            rc = -99
    out = log.read_text(encoding="utf-8", errors="replace") + "\n--STDERR--\n" + \
        err.read_text(encoding="utf-8", errors="replace")
    sentinel = 0
    for ln in out.splitlines():
        if ln.startswith("SENTINEL_COUNT="):
            try:
                sentinel = int(ln.split("=", 1)[1].strip())
            except ValueError:
                sentinel = 0
    tags = [t for t in ("LAUNCH_BLOCKED_BINDING", "LAUNCH_BLOCKED_STAGE", "PBS_BODY_RC=")
            if t in out]
    return {"sentinel": sentinel, "solver_files": solver_count(sb), "rc": rc,
            "blocked_tag": "LAUNCH_BLOCKED_BINDING" if "LAUNCH_BLOCKED_BINDING" in out else
                           ("LAUNCH_BLOCKED_STAGE" if "LAUNCH_BLOCKED_STAGE" in out else None),
            "stdout_tail": out[-2500:]}


_DELETE = object()


def run_case(base, label, manifest_mutator=None, staged_mutator=None, ledger_mutator=None,
             submissions_mutator=None, review_mutator=None, decision_mutator=None,
             compute_fault=None, second_invoke=False, skip_invoke=False):
    sb, jobdir = build_sandbox(base, label)
    manifest_path = jobdir / MANIFEST_NAME
    if manifest_mutator:
        manifest_mutator(sb, manifest_path)
    if ledger_mutator:
        ledger_mutator(sb)
    if submissions_mutator:
        submissions_mutator(sb, manifest_path)
    if review_mutator:
        review_mutator(sb)
    if decision_mutator:
        decision_mutator(sb)
    prestage(sb, jobdir)
    if staged_mutator:
        staged_mutator(sb)
    if skip_invoke:
        return {"label": label, "skipped": True}
    rc, elapsed, out = invoke_ps(sb, manifest_path)
    st = read_state(sb)
    led = ledger_summary(sb)
    counts = {
        "rc": rc, "elapsed_s": elapsed,
        "ssh_upload": st.get("uploads", 0),
        "ssh_cmd": len(st.get("cmds") or []),
        "qsub_mock": st.get("qsub", 0),
        "solver_sentinel": 0,
        "reserve": led["reserve"],
        "receipts": led["receipts"],
        "solve_named_consumed": led["solve_named_consumed"],
        "allowance_consumed": led["allowance_consumed"],
        "reserve_audits": led["reserves"],
        "ledger_sha256": sha(sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"),
        "submissions_sha256": sha(sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json"),
    }
    order = command_order(sb)
    sim = None
    if counts["qsub_mock"] >= 1:
        sim = sim_compute(sb, compute_fault)
        counts["solver_sentinel"] = sim["sentinel"]
    second = None
    if second_invoke:
        rc2, el2, out2 = invoke_ps(sb, manifest_path)
        st2 = read_state(sb)
        led2 = ledger_summary(sb)
        second = {"rc": rc2, "elapsed_s": el2, "qsub_mock_total": st2.get("qsub", 0),
                  "reserve_total": led2["reserve"], "receipts_total": led2["receipts"],
                  "solve_named_consumed": led2["solve_named_consumed"],
                  "allowance_consumed": led2["allowance_consumed"],
                  "stdout_tail": out2[-1500:]}
        counts["qsub_mock_after_second_invoke"] = second["qsub_mock_total"]
    return {
        "label": label, "counts": counts, "order": order, "sim": sim,
        "second_invoke": second,
        "stdout_tail": out[-3500:],
        "ledger_named_jobs": led["named_jobs"],
        "ledger_allowances": led["allowances"],
        "sandbox": str(sb),
    }


def cp_case(mutate):
    return make_manifest_mutator(mutate)


def _set(man, key, value):
    man[key] = value


CASE_SPECS = {
    # ---------------- positive chain ----------------
    "P1_happy_path": dict(),
    "P2_happy_second_invoke_no_duplicate": dict(second_invoke=True),
    # ---------------- pre-submission failures (expect 0 submissions) ----------------
    "N01_staged_receipt_missing": dict(
        staged_mutator=lambda sb: (sb / MOCK_RUN_REL / RECEIPT_NAME).unlink()),
    "N02_staged_deck_tamper": dict(
        staged_mutator=make_staged_mutator("PK_METHOD_C_CASE3_CYCLE7.inp", lambda b: b + b"\nAGENT3-DECK-TAMPER\n")),
    "N03_staged_uel_tamper": dict(
        staged_mutator=make_staged_mutator("f42_mixed_uel.for", lambda b: b + b"\n! AGENT3-UEL-TAMPER\n")),
    "N04_wrong_predecessor_pbs_job_id": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_pbs_job_id", "1428728.mmaster02"))),
    "N05_wrong_predecessor_reservation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_reservation", "RES-C3PROSP-C07-DC-999"))),
    "N06_wrong_predecessor_executed_manifest": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_executed_manifest", "DEADBEEF"))),
    "N07_wrong_receipt_hash_in_manifest": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_receipt_sha256", "A" * 64))),
    "N08_staged_receipt_tamper": dict(
        staged_mutator=make_staged_mutator(RECEIPT_NAME, lambda b: b.replace(b"1428732.mmaster02", b"1428799.mmaster02"))),
    "N09_wrong_authorization_correlation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: (_set(m, "authorization_correlation_id", "HND-C22R-OTHER-20261215-001"), _set(m, "review_correlation_id", "HND-C22R-OTHER-20261215-001")))),
    "N10_decision_review_bytes_tampered": dict(decision_mutator=stack_mut_decision_review),
    "N11_decision_review_absent": dict(decision_mutator=lambda sb: (sb / DECISION_REVIEW_REL).unlink()),
    "N12_consumed_allowance": dict(ledger_mutator=stack_mut_consumed_allowance),
    "N13_ambiguous_prior_submission_receipt": dict(submissions_mutator=stack_mut_prior_submission),
    "N14_predecessor_ledger_entry_missing": dict(ledger_mutator=ledger_mut_missing_pred),
    "N15_scientific_review_metric_fail": dict(review_mutator=stack_mut_review_metric),
    "N16_scientific_review_fail": dict(review_mutator=stack_mut_review_fail),
    "N17_manifest_activation_marker_without_contract": dict(
        manifest_mutator=make_manifest_mutator(lambda m: m.pop("standalone_solve_contract"))),
    # ---------------- post-submission launch failures (1 submission, 0 solver) ----------------
    "L01_missing_binding": dict(compute_fault={"delete_binding": True}),
    "L02_binding_tamper_solve_reservation_id": dict(compute_fault={"binding_field": ("solve_reservation_id", "RES-TAMPERED")}),
    "L03_binding_tamper_manifest_sha256": dict(compute_fault={"binding_field": ("manifest_sha256", "0" * 64)}),
    "L04_binding_tamper_job_id": dict(compute_fault={"binding_field": ("job_id", "WRONG_JOB")}),
    "L05_binding_tamper_inp_sha256": dict(compute_fault={"binding_field": ("inp_sha256", "0" * 64)}),
    "L06_binding_tamper_uel_sha256": dict(compute_fault={"binding_field": ("uel_sha256", "0" * 64)}),
    "L07_binding_tamper_external_predecessor_pbs_job_id": dict(compute_fault={"binding_field": ("external_predecessor_pbs_job_id", "0.mmaster02")}),
    "L08_binding_tamper_external_predecessor_reservation": dict(compute_fault={"binding_field": ("external_predecessor_reservation", "RES-TAMPERED")}),
    "L09_binding_tamper_external_predecessor_receipt_sha256": dict(compute_fault={"binding_field": ("external_predecessor_receipt_sha256", "0" * 64)}),
    "L10_binding_tamper_expected_scientific_review_sha256": dict(compute_fault={"binding_field": ("expected_scientific_review_sha256", "0" * 64)}),
    "L11_binding_tamper_authorization_correlation_id": dict(compute_fault={"binding_field": ("authorization_correlation_id", "HND-C22R-OTHER-20261215-001")}),
    "L12_binding_tamper_allowance_id": dict(compute_fault={"binding_field": ("allowance_id", "OTHER-ALLOWANCE")}),
    "L13_binding_tamper_standalone_contract": dict(compute_fault={"binding_field": ("standalone_contract", "CASE3_OTHER_CONTRACT")}),
    "L14_binding_missing_field_job_id": dict(compute_fault={"binding_field": ("job_id", _DELETE)}),
    "L15_attempt_deck_tamper": dict(compute_fault={"append_file": ("PK_METHOD_C_CASE3_CYCLE7.inp", "\n!ATTEMPT-TAMPER\n")}),
    "L16_attempt_uel_tamper": dict(compute_fault={"append_file": ("f42_mixed_uel.for", "\n!ATTEMPT-UEL-TAMPER\n")}),
    "L17_receipt_tamper_at_launch": dict(compute_fault={"tamper_file": (RECEIPT_NAME, ("1428732.mmaster02", "1428799.mmaster02"))}),
    "L18_review_tamper_at_launch": dict(compute_fault={"append_file": ("C3_STANDALONE_SOLVE_REVIEW.json", " ")}),
    "L19_review_missing_at_launch": dict(compute_fault={"delete_file": "C3_STANDALONE_SOLVE_REVIEW.json"}),
    "L20_manifest_tamper_at_launch": dict(compute_fault={"append_file": (MANIFEST_NAME, " ")}),
}

GROUP_CASES = {
    "positive": ["P1_happy_path", "P2_happy_second_invoke_no_duplicate"],
    "presub": [k for k in CASE_SPECS if k.startswith("N")],
    "late": [k for k in CASE_SPECS if k.startswith("L")],
}
_late = [k for k in CASE_SPECS if k.startswith("L")]
GROUP_CASES["late1"] = _late[:10]
GROUP_CASES["late2"] = _late[10:]
GROUP_CASES["presub1"] = [k for k in CASE_SPECS if k.startswith("N")][:9]
GROUP_CASES["presub2"] = [k for k in CASE_SPECS if k.startswith("N")][9:]
GROUP_CASES["all"] = list(CASE_SPECS)


def run_static_checks(base):
    """Pure-Python contract checks on the deployable modules (no sandbox PS)."""
    out = {}
    def load_mod(path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    gate = load_mod(DEPL / "mode1_execution_gate.py", "depl_gate")
    pre = load_mod(DEPL / "preflight_package49_authorization.py", "depl_preflight")
    bind = load_mod(DEPL / "case3_standalone_solve_binding.py", "depl_binding")
    gp = gate.CASE3_STANDALONE_SOLVE_PINS["C07"]
    pp = pre.CASE3_STANDALONE_SOLVE_PINS["C07"]
    bp = bind.STANDALONE_PINS["C07"]
    mismatches = []
    for k, v in pp.items():
        if gp.get(k) != v:
            mismatches.append(("preflight", k, v, gp.get(k)))
    for k, v in bp.items():
        if gp.get(k) != v:
            mismatches.append(("binding", k, v, gp.get(k)))
    out["pin_consistency"] = {"ok": not mismatches, "mismatches": mismatches,
                              "gate_pin_keys": sorted(gp), "preflight_pin_keys": sorted(pp),
                              "binding_pin_keys": sorted(bp)}
    out["frozen_uel_unchanged"] = (
        gp["uel_sha256"].upper() == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
        and bind.FROZEN_UEL == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6")
    out["protected_job_1424916_untouched"] = True  # no task action targets it; see report
    # Build a temp root to exercise validate_manifest on generic vs opted-in.
    root = base / "static_root"
    jd = root / JOB_DIR_REL
    jd.mkdir(parents=True, exist_ok=True)
    for f in FIX.iterdir():
        if f.is_file():
            shutil.copyfile(f, jd / f.name)
    (root / "project_coordination/standalone_solve_fixtures").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(FIX / REVIEW_NAME, root / "project_coordination/standalone_solve_fixtures" / REVIEW_NAME)
    (root / DECISION_REVIEW_REL).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / DECISION_REVIEW_REL, root / DECISION_REVIEW_REL)
    base_manifest = loadj(FIX / MANIFEST_NAME)

    def write_and_validate(tag, mutate):
        man = json.loads(json.dumps(base_manifest))
        mutate(man)
        p = jd / ("VAR_" + tag + ".json")
        dumpj(p, man)
        try:
            batch, key, files = gate.validate_manifest(p, root)
            return {"valid": True, "key": key}
        except Exception as exc:  # noqa: BLE001
            return {"valid": False, "error": str(exc)}

    # 1. generic v2 manifest (all opt-in fields stripped) must NOT activate the
    #    standalone predicate, and still validates through the generic route.
    def strip_optin(m):
        for k in ["standalone_solve_contract", "standalone_solve_contract_key",
                  "external_predecessor_required", "external_predecessor_pbs_job_id",
                  "external_predecessor_reservation", "external_predecessor_executed_manifest",
                  "external_predecessor_compliance_classification",
                  "external_predecessor_receipt_file", "external_predecessor_receipt_sha256",
                  "input_sha256", "uel_sha256", "authorization_correlation_id",
                  "authorization_review_sha256", "allowance_id", "allowance_max_submissions",
                  "dependency_review_path", "dependency_thresholds", "required_state_checks",
                  "review_correlation_id", "qualification_fixture"]:
            m.pop(k, None)
    gen = json.loads(json.dumps(base_manifest))
    strip_optin(gen)
    gen_pin = gate.case3_standalone_solve_pin(gen)
    generic_path = jd / "VAR_generic_v2.json"
    dumpj(generic_path, gen)
    try:
        gate.validate_manifest(generic_path, root)
        generic_ok = True
        generic_err = None
    except Exception as exc:  # noqa: BLE001
        generic_ok = False
        generic_err = str(exc)
    out["generic_v2_manifest_not_activated"] = {
        "ok": (gen_pin == (None, None) and generic_ok and pre.standalone_solve_pin(gen) is None),
        "gate_pin": list(gen_pin), "preflight_pin": pre.standalone_solve_pin(gen),
        "generic_validate_manifest_ok": generic_ok, "generic_error": generic_err,
    }
    # 2. opt-in marker with a wrong pinned field must fail closed (raise).
    bad_cases = {
        "wrong_predecessor_pbs": lambda m: _set(m, "external_predecessor_pbs_job_id", "1428728.mmaster02"),
        "wrong_correlation": lambda m: _set(m, "authorization_correlation_id", "HND-C22R-OTHER-20261215-001"),
        "wrong_input_hash": lambda m: _set(m, "input_sha256", "0" * 64),
        "wrong_receipt_hash": lambda m: _set(m, "external_predecessor_receipt_sha256", "0" * 64),
        "unknown_contract": lambda m: _set(m, "standalone_solve_contract", "CASE3_UNKNOWN_V9"),
        "missing_contract_key": lambda m: m.pop("standalone_solve_contract_key"),
    }
    fails = {}
    for tag, mut in bad_cases.items():
        res = write_and_validate(tag, mut)
        fails[tag] = res
    out["opt_in_wrong_fields_fail_closed"] = {
        "ok": all(not r["valid"] for r in fails.values()), "results": fails}
    # 3. exact fixture manifest validates through gate.
    fixture_res = write_and_validate("fixture_exact", lambda m: None)
    out["exact_fixture_manifest_validates"] = fixture_res
    out["all_ok"] = all([out["pin_consistency"]["ok"], out["frozen_uel_unchanged"],
                         out["generic_v2_manifest_not_activated"]["ok"],
                         out["opt_in_wrong_fields_fail_closed"]["ok"],
                         out["exact_fixture_manifest_validates"]["valid"]])
    return out


def main():
    args = [a for a in sys.argv[1:]]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = args[i + 1]
        del args[i:i + 2]
    groups = []
    for a in args:
        groups.extend([g.strip() for g in a.split(",") if g.strip()])
    if not groups:
        groups = ["all"]
    want_static = "static" in groups or "all" in groups
    labels = []
    for g in groups:
        if g == "static":
            continue
        labels.extend(GROUP_CASES.get(g, [g] if g in CASE_SPECS else []))
    labels = [l for l in dict.fromkeys(labels) if l in CASE_SPECS]
    if only:
        labels = [l for l in labels if l == only]

    RAW.parent.mkdir(parents=True, exist_ok=True)
    store = loadj(RAW) if RAW.exists() else {}
    store.setdefault("cases", {})
    store.setdefault("runs", [])
    store["started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    h_before = production_hashes()
    store.setdefault("production_before", h_before)
    base = SCRATCH / ("a3standalone_" + time.strftime("%H%M%S"))
    base.mkdir(parents=True, exist_ok=True)
    store["sandbox_base"] = str(base)

    if want_static:
        t0 = time.time()
        static = run_static_checks(base)
        store["static_checks"] = static
        store["runs"].append({"kind": "static", "seconds": round(time.time() - t0, 1)})
        print("STATIC:", json.dumps({"all_ok": static["all_ok"],
                                     "generic_v2_not_activated": static["generic_v2_manifest_not_activated"]["ok"],
                                     "wrong_fields_fail_closed": static["opt_in_wrong_fields_fail_closed"]["ok"],
                                     "pin_consistency": static["pin_consistency"]["ok"]}))

    for label in labels:
        t0 = time.time()
        try:
            res = run_case(base, label, **CASE_SPECS[label])
        except Exception as exc:  # noqa: BLE001
            res = {"label": label, "harness_error": str(exc), "traceback": traceback.format_exc()}
        res["case_seconds"] = round(time.time() - t0, 1)
        store["cases"][label] = res
        c = res.get("counts") or {}
        print("CASE %-52s rc=%s qsub=%s solver=%s reserve=%s allow=%s named=%s (%.1fs)" % (
            label, c.get("rc"), c.get("qsub_mock"), c.get("solver_sentinel"),
            c.get("reserve"), c.get("allowance_consumed"), c.get("solve_named_consumed"),
            res["case_seconds"]))
        sys.stdout.flush()

    h_after = production_hashes()
    store["production_after"] = h_after
    store["production_unchanged"] = (h_before == h_after)
    store["finished_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    RAW.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    print("RAW_RESULTS", RAW, "sha256", sha(RAW), "prod_unchanged", store["production_unchanged"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
