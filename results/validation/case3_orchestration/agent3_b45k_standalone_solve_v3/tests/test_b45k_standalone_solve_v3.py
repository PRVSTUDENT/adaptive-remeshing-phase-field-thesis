#!/usr/bin/env python3
"""Agent 3 REAL PowerShell offline qualification for the B45K standalone SOLVE
external-predecessor contract (ORCH45 B45K_STANDALONE_SOLVE_PIN_AND_DEPLOYMENT_
CLOSURE_V3, Q45-01..13).

Zero PBS, zero SSH, zero solver. Executes the ACTUAL production control flow in
byte-copy sandboxes under the session scratchpad:

  Invoke-Mode1Execution.ps1  (REAL; $repo redirected to the sandbox)
  Invoke-Mode1Engine.ps1     (REAL)
  Submit-Mode1Batch.ps1      (v3 DEPLOYABLE copy; $repo redirected)
  mode1_execution_gate.py    (v3 DEPLOYABLE copy; ROOT -> sandbox)
  preflight_package49_authorization.py (v3 DEPLOYABLE copy; uploaded through
                              the mock guarded-SSH boundary and run verbatim
                              inside the WSL2 chroot)
  case3_standalone_solve_binding.py (v3 DEPLOYABLE PBS-side verifier, invoked
                              by the STAGED PBS body verbatim at compute sim)
  .agents/qsub-safety-gate.ps1 (REAL byte copy)

External boundaries mocked (and ONLY these):
  .agents/scripts/Invoke-GuardedSsh.ps1 -> mock_guarded_ssh.ps1 + remote_fs.py
    in a WSL2 chroot; qstat/module/ifort/sendmail/curl/abaqus are PATH shims;
    qsub is a counting shim returning 9999991.mmaster02.
The positive chain uses the ACTUAL final B45K V3 manifest published by Agent 4
(models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json)
and the ACTUAL final B45K PBS, with only the scientific-review JSON supplied as
an explicitly labelled synthetic qualification fixture (the genuine review
record is a documented pre-submission blocker). Production ledgers are NEVER
used as roots: each sandbox has isolated copies initialised from the
reconciled accepted B45K DATACHECK named-job entry and its PBS receipt only.
Production files and ledgers are hashed before/after the run.

Usage: python test_b45k_standalone_solve_v3.py [group[,group...]] [--only LABEL]
Groups: static, positive, presub, late, regression, all (default all).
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
QDIR = REPO / "results/validation/case3_orchestration/agent3_b45k_standalone_solve_v3"
V1QDIR = REPO / "results/validation/case3_orchestration/agent3_standalone_solve_v1"
FIX = QDIR / "fixtures"
DEPL = QDIR / "deployable"
MOCK = QDIR / "mock"
SCRATCH = pathlib.Path(os.environ.get("COMMANDCODE_SCRATCHPAD", os.environ.get("TEMP", ".")))
RAW = QDIR / "evidence/qualification_raw_cases.json"

JOB_DIR_REL = "models/pandey_kumar_mode1/327_c3_b45k_riks_prep"
MODELS_DIR = REPO / JOB_DIR_REL
RUN_DIR_REMOTE = "/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
MOCK_RUN_REL = "mockfs/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1"
MANIFEST_NAME = "C3_B45K_RIKS_SOLVE_STANDALONE_V3_AUTHORIZATION.json"
ACTUAL_V3_NAME = "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V3.json"
ACTUAL_V3_REPO_PATH = MODELS_DIR / ACTUAL_V3_NAME
V2_ARCHIVED_PBS = MODELS_DIR / "submit_C3_B45K_RIKS_SOLVE_V2.pbs"
BINDING_NAME = "M1_MC_C3_SOLVE_BINDING.json"
REVIEW_DEPLOYED_NAME = "C3_STANDALONE_SOLVE_REVIEW.json"
RECEIPT_NAME = "B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json"
OUTCOME_NAME = "DC_OUTCOME.json"
VERIFICATION_NAME = "DC_ATTEMPT_LOCAL_VERIFICATION.json"
SUBMISSION_RECEIPT_NAME = "DC_SUBMISSION_RECEIPT.json"
VERIFIER_NAME = "case3_standalone_solve_binding.py"
PBS_NAME = "submit_C3_B45K_RIKS_SOLVE.pbs"
DECISION_REVIEW_RELS = [
    "project_coordination/bridge_thesis_review/HND-C22R-B45KOUT-20261215-001.validated-response.json",
    "project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json",
]
PRED_IDENT = "CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::DATACHECK"
SOLVE_IDENT = "CASE3_FIXED_MESH_RIKS_REFERENCE::C3_B45K_RIKS::SOLVE"
ALLOWANCE_ID = "B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"
CONTROLLER_RES = "RES-M1C3-N2-7FC4768112A3-C3_B45K_RIKS_DC"
COMPUTE_RES = "RES-C3B45K-RIKS-DC-B3E249"
PRED_PBS = "1428728.mmaster02"
EXECUTED_MANIFEST = "7fc4768112a3e2b900df96770d475225d26b5888422024848523aaf3b022b016"
PRED_JOB_ID = "C3_B45K_RIKS_DC"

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
printf '  1           1  1   1   0   0   0.10000E+01  0.10000E+01\\n' > C3_B45K_RIKS_SOLVE.sta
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
    result = {f: (sha(REPO / f) if (REPO / f).exists() else None) for f in files}
    for p in sorted((V1QDIR / "deployable").glob("*")):
        if p.is_file():
            rel = str(p.relative_to(REPO)).replace("\\", "/")
            result[rel] = sha(p)
    return result


def solver_count(sb):
    attempts = sb / MOCK_RUN_REL / "attempts"
    if not attempts.exists():
        return 0
    return sum(1 for _ in attempts.rglob("SENTINEL_MARKER"))


# ---------------------------------------------------------------- sandbox
def _rebind_review(sb, manifest_path):
    manifest = loadj(manifest_path)
    key = hashlib.sha256(pathlib.Path(manifest_path).read_bytes()).hexdigest()
    rel = manifest.get("dependency_review_path")
    assert rel, "manifest missing dependency_review_path"
    review_path = sb / rel
    review_path.parent.mkdir(parents=True, exist_ok=True)
    review = {
        "qualification_fixture": "SYNTHETIC_CONTROLLER_QUALIFICATION_FIXTURE_NOT_PRODUCTION_SCIENTIFIC_EVIDENCE",
        "scientific_review": "PASS",
        "batch_manifest_sha256": key,
        "terminal_exit_status": 0,
        "reviewed_by": "AGENT3_OFFLINE_QUALIFICATION_FIXTURE",
        "evidence_report": "results/validation/case3_orchestration/agent4_b45k/B45K_V2_MANIFEST_BINDING_RECORD.json",
        "authorization_correlation_id": "HND-C22R-B45KOUT-20261215-001",
        "predecessor_pbs_job_id": PRED_PBS,
        "predecessor_reservation_id": COMPUTE_RES,
        "datacheck_receipt_sha256": sha(FIX / RECEIPT_NAME),
        "external_predecessor_executed_manifest": "7FC47681",
        "metrics": {"datacheck_error_count": 0},
        "state_checks": {"deck_uel_identity_preserved": True},
        "evidence_hashes": {
            "inp": "B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9",
            "uel": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
            "dat": "F45E42BB8B8C2CF6F5942E135C1DDF3F42080ED072E3B898C590DE7DAA286B3B",
            "receipt": sha(FIX / RECEIPT_NAME),
        },
        "local_evidence_paths": {
            "receipt": JOB_DIR_REL + "/" + RECEIPT_NAME,
        },
    }
    dumpj(review_path, review)
    return review_path


def build_sandbox(base, label, manifest_source="fixture", manifest_mutator=None, prep_hook=None,
                  ledger_mutator=None, submissions_mutator=None, review_mutator=None,
                  decision_mutator=None, staged_mutator=None, seed_pred=True):
    sb = base / ("sandbox_" + label)
    for d in ["scripts/hpc", ".agents/scripts", "project_coordination/bridge_thesis_review",
              "project_coordination/standalone_solve_fixtures", JOB_DIR_REL,
              "state", "shims", "mockfs/scratchtemp", "mockfs/scratch9"]:
        (sb / d).mkdir(parents=True, exist_ok=True)
    (sb / MOCK_RUN_REL).mkdir(parents=True, exist_ok=True)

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

    shutil.copyfile(MOCK / "mock_guarded_ssh.ps1", sb / ".agents/scripts/Invoke-GuardedSsh.ps1")
    shutil.copyfile(MOCK / "remote_dispatch.sh.tmpl", sb / ".agents/scripts/remote_dispatch.sh.tmpl")
    shutil.copyfile(MOCK / "remote_fs.py", sb / "remote_fs.py")
    shutil.copyfile(MOCK / "sim_dispatch.sh.tmpl", sb / "sim_dispatch.sh.tmpl")
    shutil.copyfile(MOCK / "sim_compute_inner.sh", sb / "sim_compute_inner.sh")
    shutil.copyfile(REPO / ".agents/qsub-safety-gate.ps1", sb / ".agents/qsub-safety-gate.ps1")

    jobdir = sb / JOB_DIR_REL
    if manifest_source == "actual_v3":
        manifest_name = ACTUAL_V3_NAME
        names = ["PK_C3_B45K_RIKS.inp", "f42_mixed_uel.for", "n2_execution_guard.py",
                 "job_notifications.sh", VERIFIER_NAME, RECEIPT_NAME, OUTCOME_NAME,
                 VERIFICATION_NAME, SUBMISSION_RECEIPT_NAME, PBS_NAME, ACTUAL_V3_NAME]
        for name in names:
            shutil.copyfile(MODELS_DIR / name, jobdir / name)
    elif manifest_source == "b45k_dc":
        manifest_name = "C3_B45K_RIKS_DC_AUTHORIZATION.json"
        names = ["PK_C3_B45K_RIKS.inp", "f42_mixed_uel.for", "n2_execution_guard.py",
                 "job_notifications.sh", "submit_C3_B45K_RIKS_DC_FINAL.pbs", manifest_name]
        for name in names:
            shutil.copyfile(MODELS_DIR / name, jobdir / name)
    elif manifest_source == "generic_v2":
        manifest_name = "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V2.json"
        for name in ["PK_C3_B45K_RIKS.inp", "f42_mixed_uel.for", "n2_execution_guard.py",
                     "job_notifications.sh", manifest_name]:
            shutil.copyfile(MODELS_DIR / name, jobdir / name)
        shutil.copyfile(V2_ARCHIVED_PBS, jobdir / PBS_NAME)
    else:
        manifest_name = MANIFEST_NAME
        for f in FIX.iterdir():
            if f.is_file():
                shutil.copyfile(f, jobdir / f.name)
    manifest_path = jobdir / manifest_name
    if manifest_mutator:
        manifest_mutator(sb, manifest_path)
    if prep_hook:
        prep_hook(sb, jobdir, manifest_path)
    manifest = loadj(manifest_path)
    if manifest.get("dependency_review_path"):
        _rebind_review(sb, manifest_path)
    if review_mutator and manifest.get("dependency_review_path"):
        review_mutator(sb, manifest)
    (sb / DECISION_REVIEW_RELS[0]).parent.mkdir(parents=True, exist_ok=True)
    for rel in DECISION_REVIEW_RELS:
        shutil.copyfile(REPO / rel, sb / rel)
    if decision_mutator:
        decision_mutator(sb)

    # Isolated ledgers seeded ONLY with the canonical reconciled B45K DATACHECK
    # named-job entry and its canonical PBS receipt (no production root use).
    seed_named = {}
    seed_subs = {}
    if seed_pred:
        prod_ledger = loadj(REPO / "project_coordination/MODE1_EXECUTION_LEDGER.json")
        pred_entry = prod_ledger.get("named_jobs", {}).get(PRED_IDENT)
        assert pred_entry, "production reconciled B45K DATACHECK named-job entry missing"
        prod_subs = loadj(REPO / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
        pred_receipt = prod_subs.get(EXECUTED_MANIFEST, {}).get(PRED_JOB_ID)
        assert pred_receipt, "production B45K DATACHECK submission receipt missing"
        seed_named = {PRED_IDENT: pred_entry}
        seed_subs = {EXECUTED_MANIFEST: {PRED_JOB_ID: pred_receipt}}
    dumpj(sb / "project_coordination/MODE1_EXECUTION_LEDGER.json", {
        "version": 1, "batches": {}, "named_jobs": seed_named,
        "named_jobs_backfilled": True, "allowances": {}})
    dumpj(sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", seed_subs)
    (sb / "project_coordination/HPC_JOB_LEDGER.csv").write_text(
        "pbs_job_id,job,run_dir,queue,submitted_at,state,classification,input_sha256\n", encoding="utf-8")

    if ledger_mutator:
        ledger_mutator(sb)
    if submissions_mutator:
        submissions_mutator(sb, manifest_path)
    (sb / "state/state.json").write_text(
        json.dumps({"qsub": 0, "uploads": 0, "cmds": [], "order": [], "log": [], "last_hash": "GENESIS"}),
        encoding="utf-8")
    (sb / "state/shim_log.txt").write_text("", encoding="utf-8")
    for nm, body in SHIMS.items():
        (sb / "shims" / nm).write_bytes(body.replace("\r\n", "\n").encode("utf-8"))
    return sb, jobdir, manifest_path


def prestage(sb, jobdir, manifest_path):
    """Executor staging duty: stage manifest files{} bytes + manifest into mock RUN root."""
    manifest = loadj(manifest_path)
    dest = sb / MOCK_RUN_REL
    for name in manifest["files"]:
        shutil.copyfile(jobdir / name, dest / name)
    shutil.copyfile(manifest_path, dest / pathlib.Path(manifest_path).name)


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
    solve_receipts = sum(len(v or {}) for k, v in subs.items()
                         if isinstance(subs, dict) and k != EXECUTED_MANIFEST) if isinstance(subs, dict) else 0
    return {
        "reserve": len(reserves), "reserves": reserves,
        "receipts": sum(len(v or {}) for v in subs.values()) if isinstance(subs, dict) else 0,
        "solve_receipts": solve_receipts,
        "named_jobs": named,
        "solve_named_consumed": named.get(SOLVE_IDENT, 0),
        "allowances": allowances,
        "allowance_consumed": allowances.get(ALLOWANCE_ID, 0),
    }


def command_order(sb):
    st = read_state(sb)
    cmds = st.get("cmds") or []
    idx_review = next((i for i, c in enumerate(cmds) if REVIEW_DEPLOYED_NAME in c), None)
    idx_binding = next((i for i, c in enumerate(cmds) if BINDING_NAME in c), None)
    idx_qsub = next((i for i, c in enumerate(cmds) if c.strip().startswith("qsub ")), None)
    return {"cmds_total": len(cmds), "review_deploy_index": idx_review,
            "binding_deploy_index": idx_binding, "qsub_index": idx_qsub,
            "binding_before_qsub": (idx_binding is not None and idx_qsub is not None and idx_binding < idx_qsub),
            "review_before_qsub": (idx_review is not None and idx_qsub is not None and idx_review < idx_qsub),
            "qsub_upload_order": (st.get("order") or [])}


def make_staged_mutator(name, mutate_bytes):
    def mut(sb):
        p = sb / MOCK_RUN_REL / name
        p.write_bytes(mutate_bytes(p.read_bytes()))
    return mut


def make_manifest_mutator(mutate):
    def mut(sb, manifest_path):
        man = loadj(manifest_path)
        mutate(man)
        dumpj(manifest_path, man)
    return mut


def _set(man, key, value):
    man[key] = value


def _set_job(man, key, value):
    man["jobs"][0][key] = value


def stack_mut_consumed_allowance(sb):
    p = sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"
    d = loadj(p)
    d.setdefault("allowances", {})[ALLOWANCE_ID] = {
        "count": 1, "job": "C3_B45K_RIKS_SOLVE", "reservation_id": "RES-M1C3-N2-PRIOR-PRIOR",
        "manifest_sha256": "0" * 64, "consumed_at": "2026-12-15T00:00:00+00:00"}
    dumpj(p, d)


def stack_mut_prior_submission(sb, manifest_path):
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    man = loadj(manifest_path)
    job = man["jobs"][0]
    p = sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json"
    d = loadj(p)
    d.setdefault(manifest_sha, {})[job["id"]] = {
        "pbs_job_id": "1428799.mmaster02", "reservation_id": "RES-M1C3-N2-PRIOR",
        "submitted_at": "2026-12-15T00:00:00+00:00", "command_sha256": job["command_sha256"]}
    dumpj(p, d)


def ledger_mut_missing_pred(sb):
    p = sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"
    d = loadj(p)
    d.get("named_jobs", {}).pop(PRED_IDENT, None)
    dumpj(p, d)


def submissions_mut_missing_pred_receipt(sb, manifest_path):
    p = sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json"
    d = loadj(p)
    d.get(EXECUTED_MANIFEST, {}).pop(PRED_JOB_ID, None)
    dumpj(p, d)


def _tamper_decision_rel(rel):
    def mut(sb):
        p = sb / rel
        p.write_bytes(p.read_bytes() + b"\n")
    return mut


def mut_review_metric(sb, manifest):
    p = sb / manifest["dependency_review_path"]
    d = loadj(p)
    d["metrics"]["datacheck_error_count"] = 3
    dumpj(p, d)


def mut_review_fail(sb, manifest):
    p = sb / manifest["dependency_review_path"]
    d = loadj(p)
    d["scientific_review"] = "FAIL"
    dumpj(p, d)


def prep_pbs_without_verifier(sb, jobdir, manifest_path):
    """Replace the staged PBS with the archived V2 production PBS (no verifier)
    and update manifest files{} hash so only the PBS launch contract fails."""
    pbs_path = jobdir / PBS_NAME
    shutil.copyfile(V2_ARCHIVED_PBS, pbs_path)
    new_sha = hashlib.sha256(pbs_path.read_bytes()).hexdigest()
    man = loadj(manifest_path)
    man["files"][PBS_NAME] = new_sha
    dumpj(manifest_path, man)


def prep_verifier_missing_from_files(sb, jobdir, manifest_path):
    man = loadj(manifest_path)
    man["files"].pop(VERIFIER_NAME, None)
    dumpj(manifest_path, man)


def sim_compute(sb, manifest_name, compute_fault=None):
    """Run the staged PBS body verbatim in the WSL chroot against the mock FS."""
    run = sb / MOCK_RUN_REL
    fault = compute_fault or {}
    if fault.get("delete_binding"):
        (run / BINDING_NAME).unlink(missing_ok=True)
    if "binding_field" in fault:
        field, value = fault["binding_field"]
        p = run / BINDING_NAME
        b = loadj(p)
        if value is _DELETE:
            b.pop(field, None)
        else:
            b[field] = value
        dumpj(p, b)
    if "replace_binding" in fault:
        dumpj(run / BINDING_NAME, fault["replace_binding"])
    if "rewrite_file" in fault:
        name, payload = fault["rewrite_file"]
        (run / name).write_bytes(payload)
    if "tamper_file" in fault:
        name, repl = fault["tamper_file"]
        p = run / name
        p.write_bytes(p.read_bytes().replace(repl[0].encode(), repl[1].encode()))
    if "append_file" in fault:
        name, suffix = fault["append_file"]
        p = run / name
        p.write_bytes(p.read_bytes() + suffix.encode())
    if fault.get("delete_file"):
        (run / fault["delete_file"]).unlink(missing_ok=True)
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
    pbs_body_rc = None
    for ln in out.splitlines():
        if ln.startswith("SENTINEL_COUNT="):
            try:
                sentinel = int(ln.split("=", 1)[1].strip())
            except ValueError:
                sentinel = 0
        if ln.startswith("PBS_BODY_RC="):
            try:
                pbs_body_rc = int(ln.split("=", 1)[1].strip())
            except ValueError:
                pbs_body_rc = None
    return {"sentinel": sentinel, "solver_files": solver_count(sb), "rc": rc,
            "pbs_body_rc": pbs_body_rc,
            "verifier_verified": "VERIFIER_VERIFIED" in out,
            "verifier_rejected": "C3_STANDALONE_SOLVE_BINDING_REJECTED" in out,
            "blocked_tag": "LAUNCH_BLOCKED_BINDING" if "LAUNCH_BLOCKED_BINDING" in out else
                           ("LAUNCH_BLOCKED_STAGE" if "LAUNCH_BLOCKED_STAGE" in out else None),
            "stdout_tail": out[-2500:]}


_DELETE = object()


def run_case(base, label, manifest_source="fixture", manifest_mutator=None, prep_hook=None,
             staged_mutator=None, ledger_mutator=None, submissions_mutator=None,
             review_mutator=None, decision_mutator=None, compute_fault=None,
             second_invoke=False, skip_invoke=False, seed_pred=True, skip_sim=False):
    sb, jobdir, manifest_path = build_sandbox(
        base, label, manifest_source=manifest_source, manifest_mutator=manifest_mutator,
        prep_hook=prep_hook, ledger_mutator=ledger_mutator, submissions_mutator=submissions_mutator,
        review_mutator=review_mutator, decision_mutator=decision_mutator, seed_pred=seed_pred)
    prestage(sb, jobdir, manifest_path)
    if staged_mutator:
        staged_mutator(sb)
    if skip_invoke:
        return {"label": label, "skipped": True}
    rc, elapsed, out = invoke_ps(sb, manifest_path)
    st = read_state(sb)
    led = ledger_summary(sb)
    counts = {
        "rc": rc, "elapsed_s": elapsed,
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "ssh_upload": st.get("uploads", 0),
        "ssh_cmd": len(st.get("cmds") or []),
        "qsub_mock": st.get("qsub", 0),
        "solver_sentinel": 0,
        "reserve": led["reserve"],
        "receipts": led["receipts"],
        "solve_receipts": led["solve_receipts"],
        "solve_named_consumed": led["solve_named_consumed"],
        "allowance_consumed": led["allowance_consumed"],
        "reserve_audits": led["reserves"],
        "ledger_sha256": sha(sb / "project_coordination/MODE1_EXECUTION_LEDGER.json"),
        "submissions_sha256": sha(sb / "project_coordination/MODE1_BATCH_SUBMISSIONS.json"),
    }
    order = command_order(sb)
    sim = None
    if counts["qsub_mock"] >= 1 and not skip_sim:
        sim = sim_compute(sb, manifest_path.name, compute_fault)
        counts["solver_sentinel"] = sim["sentinel"]
    second = None
    if second_invoke:
        rc2, el2, out2 = invoke_ps(sb, manifest_path)
        st2 = read_state(sb)
        led2 = ledger_summary(sb)
        second = {"rc": rc2, "elapsed_s": el2, "qsub_mock_total": st2.get("qsub", 0),
                  "reserve_total": led2["reserve"], "receipts_total": led2["receipts"],
                  "solve_receipts_total": led2["solve_receipts"],
                  "solve_named_consumed": led2["solve_named_consumed"],
                  "allowance_consumed": led2["allowance_consumed"],
                  "stdout_tail": out2[-1500:]}
        counts["qsub_mock_after_second_invoke"] = second["qsub_mock_total"]
    return {
        "label": label, "manifest_source": manifest_source,
        "counts": counts, "order": order, "sim": sim, "second_invoke": second,
        "stdout_tail": out[-3500:],
        "ledger_named_jobs": led["named_jobs"], "ledger_allowances": led["allowances"],
        "sandbox": str(sb),
    }


def _binding_tamper(field, value):
    return {"binding_field": (field, value)}


CASES = {
    # ---------------- positive B45K chain ----------------
    "P1_actual_v3_happy_path": dict(manifest_source="actual_v3"),
    "P2_actual_v3_second_invoke_no_duplicate": dict(manifest_source="actual_v3", second_invoke=True),
    "P3_fixture_manifest_hash_dynamics": dict(manifest_source="fixture"),
    "P4_variant_manifest_hash_dynamics": dict(
        manifest_source="fixture",
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "qualification_variant", "HASH_DYNAMICS_VARIANT_2"))),
    # ---------------- Q45-06 predecessor identity negatives (0 submissions) ----------------
    "N01_wrong_predecessor_pbs_job_id": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_pbs_job_id", "1428729.mmaster02"))),
    "N02_wrong_compute_reservation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_reservation", "RES-C3B45K-RIKS-DC-999999"))),
    "N03_wrong_controller_reservation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_controller_reservation", "RES-M1C3-N2-000000000000-C3_B45K_RIKS_DC"))),
    "N04_wrong_receipt_hash": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_receipt_sha256", "A" * 64))),
    "N05_wrong_outcome_hash": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_outcome_sha256", "B" * 64))),
    "N06_wrong_verification_hash": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_attempt_verification_sha256", "C" * 64))),
    "N07_wrong_submission_receipt_hash": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_submission_receipt_sha256", "D" * 64))),
    "N08_wrong_executed_manifest": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_executed_manifest", "DEADBEEF"))),
    "N09_staged_closure_tampered": dict(
        staged_mutator=make_staged_mutator(RECEIPT_NAME, lambda b: b + b" ")),
    "N10_staged_outcome_tampered": dict(
        staged_mutator=make_staged_mutator(OUTCOME_NAME, lambda b: b + b" ")),
    "N11_staged_verifier_tampered": dict(
        staged_mutator=make_staged_mutator(VERIFIER_NAME, lambda b: b + b"\n# TAMPER\n")),
    # ---------------- Q45-07 authorization / allowance / operation identity (0 submissions) ----------------
    "N12_decision_primary_review_tampered": dict(
        decision_mutator=_tamper_decision_rel(DECISION_REVIEW_RELS[0])),
    "N13_decision_continuation_review_tampered": dict(
        decision_mutator=_tamper_decision_rel(DECISION_REVIEW_RELS[1])),
    "N14_wrong_authorization_correlation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: (_set(m, "authorization_correlation_id", "HND-C22R-OTHER-20261215-001"), _set(m, "review_correlation_id", "HND-C22R-OTHER-20261215-001")))),
    "N15_wrong_authorization_review_sha": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "authorization_review_sha256", "E" * 64))),
    "N16_wrong_continuation_correlation": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "continuation_review_correlation_id", "HND-C22R-OTHER-20261215-001"))),
    "N17_wrong_continuation_review_sha": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "continuation_authorization_review_sha256", "F" * 64))),
    "N18_consumed_allowance": dict(ledger_mutator=stack_mut_consumed_allowance),
    "N19_ambiguous_prior_submission_receipt": dict(submissions_mutator=stack_mut_prior_submission),
    "N20_mismatched_operation_identity": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "operation_id", "B45K_OTHER_OPERATION_V9"))),
    "N21_mismatched_job_id": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set_job(m, "id", "C3_B45K_RIKS_SOLVE_OTHER"))),
    "N22_mismatched_campaign_id": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "campaign_id", "OTHER_CAMPAIGN"))),
    "N23_cross_operation_remote_run_dir": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "remote_run_dir", "/scratchtemp/pr21vyci/runs/mode1_325_prosp/c07_standalone_solve"))),
    "N24_manifest_activation_marker_without_contract": dict(
        manifest_mutator=make_manifest_mutator(lambda m: m.pop("standalone_solve_contract"))),
    "N25_pbs_without_verifier_invocation": dict(prep_hook=prep_pbs_without_verifier),
    "N26_verifier_missing_from_manifest_files": dict(prep_hook=prep_verifier_missing_from_files),
    "N27_predecessor_ledger_entry_missing": dict(ledger_mutator=ledger_mut_missing_pred),
    "N28_predecessor_submission_receipt_missing": dict(submissions_mutator=submissions_mut_missing_pred_receipt),
    "N29_scientific_review_metric_fail": dict(review_mutator=mut_review_metric),
    "N30_scientific_review_fail": dict(review_mutator=mut_review_fail),
    "N31_resource_cpus_mismatch": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set_job(m, "cpus", 2))),
    "N32_resource_memory_mismatch": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set_job(m, "memory_gb", 20))),
    "N33_resource_walltime_mismatch": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set_job(m, "walltime_hours", 9))),
    "N34_retry_true": dict(
        manifest_mutator=make_manifest_mutator(lambda m: (_set(m, "automatic_retry", True), _set_job(m, "retry", True)))),
    # ---------------- Q45-11 failed prelaunch: no automatic retry ----------------
    "N35_prelaunch_fail_second_invoke_no_retry": dict(
        manifest_mutator=make_manifest_mutator(lambda m: _set(m, "external_predecessor_receipt_sha256", "A" * 64)),
        second_invoke=True),
    # ---------------- Q45-08/09/10 post-submission launch failures (1 qsub, 0 solver) ----------------
    "L01_missing_binding": dict(compute_fault={"delete_binding": True}),
    "L02_binding_tamper_solve_reservation_id": dict(compute_fault=_binding_tamper("solve_reservation_id", "RES-TAMPERED")),
    "L03_binding_tamper_manifest_sha256": dict(compute_fault=_binding_tamper("manifest_sha256", "0" * 64)),
    "L04_binding_tamper_job_id": dict(compute_fault=_binding_tamper("job_id", "WRONG_JOB")),
    "L05_binding_tamper_inp_sha256": dict(compute_fault=_binding_tamper("inp_sha256", "0" * 64)),
    "L06_binding_tamper_uel_sha256": dict(compute_fault=_binding_tamper("uel_sha256", "0" * 64)),
    "L07_binding_tamper_external_predecessor_pbs_job_id": dict(compute_fault=_binding_tamper("external_predecessor_pbs_job_id", "0.mmaster02")),
    "L08_binding_tamper_external_predecessor_reservation": dict(compute_fault=_binding_tamper("external_predecessor_reservation", "RES-TAMPERED")),
    "L09_binding_tamper_controller_reservation": dict(compute_fault=_binding_tamper("external_predecessor_controller_reservation", "RES-TAMPERED-CTRL")),
    "L10_binding_tamper_external_predecessor_receipt_sha256": dict(compute_fault=_binding_tamper("external_predecessor_receipt_sha256", "0" * 64)),
    "L11_binding_tamper_external_predecessor_outcome_sha256": dict(compute_fault=_binding_tamper("external_predecessor_outcome_sha256", "0" * 64)),
    "L12_binding_tamper_expected_scientific_review_sha256": dict(compute_fault=_binding_tamper("expected_scientific_review_sha256", "0" * 64)),
    "L13_binding_tamper_authorization_correlation_id": dict(compute_fault=_binding_tamper("authorization_correlation_id", "HND-C22R-OTHER-20261215-001")),
    "L14_binding_tamper_allowance_id": dict(compute_fault=_binding_tamper("allowance_id", "OTHER-ALLOWANCE")),
    "L15_binding_tamper_standalone_contract": dict(compute_fault=_binding_tamper("standalone_contract", "CASE3_OTHER_CONTRACT")),
    "L16_binding_missing_field_job_id": dict(compute_fault=_binding_tamper("job_id", _DELETE)),
    "L17_attempt_inp_tamper": dict(compute_fault={"append_file": ("PK_C3_B45K_RIKS.inp", "\n!ATTEMPT-TAMPER\n")}),
    "L18_attempt_uel_tamper": dict(compute_fault={"append_file": ("f42_mixed_uel.for", "\n!ATTEMPT-UEL-TAMPER\n")}),
    "L19_attempt_verifier_tamper": dict(compute_fault={"append_file": (VERIFIER_NAME, "\n# ATTEMPT-VERIFIER-TAMPER\n")}),
    "L20_raw_closure_tamper_at_launch": dict(compute_fault={"append_file": (RECEIPT_NAME, " ")}),
    "L21_outcome_tamper_at_launch": dict(compute_fault={"append_file": (OUTCOME_NAME, " ")}),
    "L22_verification_tamper_at_launch": dict(compute_fault={"append_file": (VERIFICATION_NAME, " ")}),
    "L23_submission_receipt_tamper_at_launch": dict(compute_fault={"append_file": (SUBMISSION_RECEIPT_NAME, " ")}),
    "L24_review_tamper_at_launch": dict(compute_fault={"append_file": (REVIEW_DEPLOYED_NAME, " ")}),
    "L25_review_missing_at_launch": dict(compute_fault={"delete_file": REVIEW_DEPLOYED_NAME}),
    "L26_manifest_tamper_at_launch": dict(compute_fault={"append_file": (MANIFEST_NAME, " ")}),
    "L27_foreign_binding_overwrite_independent_operation": dict(
        compute_fault={"replace_binding": {
            "standalone_contract": "CASE3_STANDALONE_SOLVE_EXTERNAL_PREDECESSOR_V1",
            "job_id": "C3_PROSP_C07_SOLVE", "solve_reservation_id": "RES-M1C3-N2-73F1A1B3072C-C3_PROSP_C07_SOLVE",
            "manifest_sha256": "73F1A1B3072CEE2D3C06CBB43C16594015D2DDD1AEA29EEF8FCCA9AE5C223578",
            "inp_sha256": "0" * 64, "uel_sha256": "0" * 64,
            "external_predecessor_pbs_job_id": "1428732.mmaster02",
            "external_predecessor_reservation": "RES-C3PROSP-C07-DC-325",
            "external_predecessor_executed_manifest": "C0AAB3F7",
            "external_predecessor_receipt_sha256": "3E5B6BF8D2C50909592920A3DEA697C28CBB2D96922CE1F9E729D7FF8AC59724",
            "expected_scientific_review_sha256": "0" * 64,
            "authorization_correlation_id": "HND-C22R-C07B45K-20261215-001",
            "allowance_id": "C07_FORWARD_SOLVE_CONDITIONAL_HND-C22R-C07B45K-20261215-001"}}),
    "L28_foreign_review_overwrite_independent_operation": dict(
        compute_fault={"rewrite_file": (REVIEW_DEPLOYED_NAME, b'{"scientific_review":"PASS","batch_manifest_sha256":"OTHER"}\n')}),
    "L29_foreign_manifest_overwrite_independent_operation": dict(
        compute_fault={"rewrite_file": (MANIFEST_NAME, ACTUAL_V3_REPO_PATH.read_bytes())}),
    "L30_failed_launch_second_invoke_no_retry": dict(
        compute_fault={"delete_binding": True}, second_invoke=True),
    # ---------------- regression sandbox cases ----------------
    "R01_bootstrap_datacheck_route_unchanged": dict(
        manifest_source="b45k_dc", seed_pred=False, skip_sim=True),
    "R02_generic_v2_solve_not_activated_fails_generic_preflight": dict(
        manifest_source="generic_v2", seed_pred=False, skip_sim=True),
}

GROUP_CASES = {
    "positive": ["P1_actual_v3_happy_path", "P2_actual_v3_second_invoke_no_duplicate",
                 "P3_fixture_manifest_hash_dynamics", "P4_variant_manifest_hash_dynamics"],
    "presub": [k for k in CASES if k.startswith("N")],
    "late": [k for k in CASES if k.startswith("L")],
    "regression": [k for k in CASES if k.startswith("R")],
}
GROUP_CASES["all"] = list(CASES)


# ---------------------------------------------------------------- static checks
def _load_module(path, name, root_override=None):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if root_override is not None:
        mod.ROOT = root_override
    return mod


def _gate_probe(mod, path, root):
    try:
        batch, key, files = mod.validate_manifest(path, root)
        return {"valid": True, "key": key, "files": sorted(files),
                "pin": list(mod.case3_standalone_solve_pin(batch))[0] if hasattr(mod, "case3_standalone_solve_pin") else None}
    except Exception as exc:  # noqa: BLE001
        return {"valid": False, "error": str(exc)}


def run_static_checks(base):
    out = {}
    gate = _load_module(DEPL / "mode1_execution_gate.py", "depl_gate_v3")
    pre = _load_module(DEPL / "preflight_package49_authorization.py", "depl_preflight_v3")
    bind = _load_module(DEPL / "case3_standalone_solve_binding.py", "depl_binding_v3")
    prod_gate = _load_module(REPO / "scripts/hpc/mode1_execution_gate.py", "prod_gate")
    v1_gate = _load_module(V1QDIR / "deployable/mode1_execution_gate.py", "v1_gate")

    # ---------------- Q45-03 pin registry / fail-closed ---------------- #
    gp = gate.CASE3_STANDALONE_SOLVE_PINS
    pp = pre.CASE3_STANDALONE_SOLVE_PINS
    bp = bind.STANDALONE_PINS
    pin_mismatch = []
    for key in ("C07", "B45K"):
        if gp.get(key) != pp.get(key):
            pin_mismatch.append(("gate_preflight", key))
        for k, v in bp.get(key, {}).items():
            if gp.get(key, {}).get(k) != v:
                pin_mismatch.append(("binding", key, k))
        extra = sorted(set(gp.get(key, {})) - set(bp.get(key, {})))
        if extra != ["verifier_sha256"]:
            pin_mismatch.append(("binding_key_set", key, extra))
    verifier_actual = sha(DEPL / VERIFIER_NAME)
    ps_text = (DEPL / "Submit-Mode1Batch.ps1").read_text(encoding="utf-8")
    b45k = gp["B45K"]
    ps_tokens = [
        b45k["authorization_correlation_id"], b45k["authorization_review_sha256"],
        b45k["continuation_authorization_correlation_id"],
        b45k["continuation_authorization_review_sha256"],
        b45k["external_predecessor_pbs_job_id"], b45k["external_predecessor_reservation"],
        b45k["external_predecessor_controller_reservation"],
        b45k["external_predecessor_executed_manifest_sha256"],
        b45k["external_predecessor_compliance_classification"],
        b45k["predecessor_receipt_file"], b45k["predecessor_receipt_sha256"],
        b45k["predecessor_outcome_file"], b45k["predecessor_outcome_sha256"],
        b45k["predecessor_attempt_verification_file"], b45k["predecessor_attempt_verification_sha256"],
        b45k["predecessor_submission_receipt_file"], b45k["predecessor_submission_receipt_sha256"],
        b45k["input_sha256"], b45k["uel_sha256"], b45k["allowance_id"],
        b45k["job_notifications_sha256"], b45k["n2_execution_guard_sha256"],
        b45k["job_id"], b45k["operation_id"], b45k["campaign_id"], b45k["remote_run_dir"],
        b45k["pbs_file"], verifier_actual,
    ]
    ps_missing = [t for t in ps_tokens if t not in ps_text]
    c07_core = {k: v1_gate.CASE3_STANDALONE_SOLVE_PINS["C07"][k]
                for k in v1_gate.CASE3_STANDALONE_SOLVE_PINS["C07"]}
    c07_core_changed = {k: (v, gp["C07"].get(k)) for k, v in c07_core.items() if gp["C07"].get(k) != v}
    out["pin_registry_q45_03"] = {
        "ok": (not pin_mismatch and not ps_missing and not c07_core_changed
               and verifier_actual == gp["B45K"]["verifier_sha256"]
               and verifier_actual == gp["C07"]["verifier_sha256"]
               and verifier_actual == bind.__dict__.get("VERIFIER_SHA256", verifier_actual)
               and set(gp) == {"C07", "B45K"}),
        "pin_keys_gate": sorted(gp), "pin_keys_preflight": sorted(pp), "pin_keys_binding": sorted(bp),
        "pin_mismatch": pin_mismatch, "ps_missing_tokens": ps_missing,
        "c07_core_changed": c07_core_changed,
        "verifier_actual_sha256": verifier_actual,
        "verifier_pin_sha256": gp["B45K"]["verifier_sha256"],
        "no_manifest_digest_pinned": all(
            not (isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdefABCDEF" for c in v)
                 and v.lower() in (sha(ACTUAL_V3_REPO_PATH).lower(),
                                   loadj(FIX / "FIXTURE_IDENTITIES.json")["manifest_sha256"]))
            for k, v in gp["B45K"].items()),
    }

    # ---------------- Q45-01 canonical predecessor resolution ---------------- #
    raw_closure = loadj(FIX / RECEIPT_NAME)
    outcome = loadj(FIX / OUTCOME_NAME)
    verification = loadj(FIX / VERIFICATION_NAME)
    submission = loadj(FIX / SUBMISSION_RECEIPT_NAME)
    closure_shas = raw_closure["sha256"]
    q4501 = {
        "closure_sha_matches_pin": sha(FIX / RECEIPT_NAME) == b45k["predecessor_receipt_sha256"],
        "outcome_sha_matches_pin": sha(FIX / OUTCOME_NAME) == b45k["predecessor_outcome_sha256"],
        "verification_sha_matches_pin": sha(FIX / VERIFICATION_NAME) == b45k["predecessor_attempt_verification_sha256"],
        "submission_receipt_sha_matches_pin": sha(FIX / SUBMISSION_RECEIPT_NAME) == b45k["predecessor_submission_receipt_sha256"],
        "closure_job_id": raw_closure["job_id"] == b45k["external_predecessor_pbs_job_id"],
        "closure_verdict": raw_closure["verdict"] == "CLOSED",
        "closure_attempt_dir": raw_closure["attempt_dir"].rstrip("/") == b45k["external_predecessor_attempt_dir"].rstrip("/"),
        "closure_inp": closure_shas["PK_C3_B45K_RIKS.inp"].upper() == b45k["input_sha256"],
        "closure_uel": closure_shas["f42_mixed_uel.for"].upper() == b45k["uel_sha256"],
        "closure_dat": closure_shas["C3_B45K_RIKS_DC.dat"].upper() == b45k["predecessor_dat_sha256"],
        "closure_msg": closure_shas["C3_B45K_RIKS_DC.msg"].upper() == b45k["predecessor_msg_sha256"],
        "closure_stdout": closure_shas["C3_B45K_RIKS_DC_stdout.log"].upper() == b45k["predecessor_stdout_sha256"],
        "closure_exec_record": closure_shas["C3_B45K_RIKS_DC_exec_record.json"].upper() == b45k["predecessor_exec_record_sha256"],
        "closure_energy": closure_shas["uel_energy_balance.csv"].upper() == b45k["predecessor_energy_sha256"],
        "outcome_pass": outcome.get("verdict") == "PASS" and outcome.get("exit_status") == 0 and outcome.get("job_state") == "F",
        "outcome_compute_reservation": ("reservation_id " + COMPUTE_RES) in str(outcome.get("evidence", {}).get("exec_record", "")),
        "verification_match": verification.get("match") is True and verification.get("datacheck_completed") is True and verification.get("datacheck_repeated") is False,
        "submission_pbs_sha": submission.get("pbs_sha256", "").upper() == b45k["predecessor_executed_pbs_sha256"],
        "canonical_repo_hashes_match_fixture_copies": all([
            sha(REPO / "results/validation/case3_orchestration/agent4_b45k/B45K_DC_1428728_ATTEMPT_LOCAL_RAW_HASHES.json") == b45k["predecessor_receipt_sha256"],
            sha(REPO / "results/validation/case3_reference_qualification/b45k_prep/DC_OUTCOME.json") == b45k["predecessor_outcome_sha256"],
            sha(REPO / "results/validation/case3_reference_qualification/b45k_prep/DC_ATTEMPT_LOCAL_VERIFICATION.json") == b45k["predecessor_attempt_verification_sha256"],
            sha(REPO / "results/validation/case3_reference_qualification/b45k_prep/DC_SUBMISSION_RECEIPT.json") == b45k["predecessor_submission_receipt_sha256"],
        ]),
    }
    q4501["ok"] = all(v for k, v in q4501.items() if k not in ("ok",))
    out["q45_01_canonical_predecessor"] = q4501

    # ---------------- Q45-02 Decision A + allowance identity ---------------- #
    actual_v3_batch = loadj(ACTUAL_V3_REPO_PATH)
    try:
        gate.verify_decision_a_record(actual_v3_batch, b45k, REPO)
        decision_ok = True
        decision_err = None
    except Exception as exc:  # noqa: BLE001
        decision_ok = False
        decision_err = str(exc)
    ledger = loadj(REPO / "project_coordination/MODE1_EXECUTION_LEDGER.json")
    subs = loadj(REPO / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
    solve_receipts = [1 for key, v in subs.items() for jid in (v or {})
                      if jid == "C3_B45K_RIKS_SOLVE"]
    allowance_derivation = ("<KEY>_FORWARD_SOLVE_CONDITIONAL_<correlation of the Decision A record that "
                            "granted the one-shot allowance>; B45K grant = HND-C22R-B45KOUT-20261215-001")
    expected_allowance = "B45K_FORWARD_SOLVE_CONDITIONAL_HND-C22R-B45KOUT-20261215-001"
    out["q45_02_decision_a_and_allowance"] = {
        "ok": (decision_ok and b45k["allowance_id"] == expected_allowance
               and actual_v3_batch.get("allowance_id") == expected_allowance
               and actual_v3_batch.get("allowance_max_submissions") == 1
               and not (ledger.get("allowances", {}) or {}).get(expected_allowance)
               and not (ledger.get("named_jobs", {}) or {}).get(SOLVE_IDENT)
               and not solve_receipts),
        "decision_a_verified": decision_ok, "decision_a_error": decision_err,
        "canonical_allowance_id": expected_allowance,
        "derivation_rule": allowance_derivation,
        "allowance_maximum": 1, "reported_consumed": 0,
        "production_ledger_allowance_absent_and_unconsumed": not (ledger.get("allowances", {}) or {}).get(expected_allowance),
        "production_solve_named_absent": not (ledger.get("named_jobs", {}) or {}).get(SOLVE_IDENT),
        "production_solve_receipts_zero": not solve_receipts,
        "actual_v3_manifest_authorization_correlation_id": actual_v3_batch.get("authorization_correlation_id"),
        "actual_v3_manifest_allowance_id": actual_v3_batch.get("allowance_id"),
    }

    # ---------------- Q45-04 actual V3 manifest through corrected gate ---------------- #
    actual_v3_sha = sha(ACTUAL_V3_REPO_PATH)
    v3_gate_result = _gate_probe(gate, ACTUAL_V3_REPO_PATH, REPO)
    out["q45_04_actual_v3_manifest_gate"] = {
        "ok": (v3_gate_result.get("valid") is True
               and v3_gate_result.get("pin") == "B45K"
               and v3_gate_result.get("key") == actual_v3_sha.lower()),
        "actual_v3_manifest_path": str(ACTUAL_V3_REPO_PATH.relative_to(REPO)).replace("\\", "/"),
        "actual_v3_manifest_sha256": actual_v3_sha,
        "v3_gate_result": v3_gate_result,
        "v3_decision_a_verified": decision_ok,
    }

    # ---------------- Q45-12 regression: parity on real non-opted-in manifests ---------------- #
    root = base / "static_root"
    root.mkdir(parents=True, exist_ok=True)

    def copy_tree_files(src_dir, dest_dir, files=None):
        dest_dir.mkdir(parents=True, exist_ok=True)
        for name in (files if files is not None else [p.name for p in pathlib.Path(src_dir).iterdir() if p.is_file()]):
            shutil.copyfile(pathlib.Path(src_dir) / name, dest_dir / name)

    # V2 manifest reconstructed with its archived PBS under the expected name.
    v2_root = base / "static_v2_root"
    v2_jobdir = v2_root / JOB_DIR_REL
    v2_jobdir.mkdir(parents=True, exist_ok=True)
    for name in ["PK_C3_B45K_RIKS.inp", "f42_mixed_uel.for", "job_notifications.sh",
                 "n2_execution_guard.py", "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V2.json"]:
        shutil.copyfile(MODELS_DIR / name, v2_jobdir / name)
    shutil.copyfile(V2_ARCHIVED_PBS, v2_jobdir / PBS_NAME)
    # A genuine generic v2 SOLVE manifest carries no standalone opt-in marker.
    v2_generic = loadj(v2_jobdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V2.json")
    for k in list(v2_generic):
        if k.startswith("external_predecessor_") or k.startswith("standalone_"):
            v2_generic.pop(k, None)
    dumpj(v2_jobdir / "V2_GENERIC_NO_OPTIN.json", v2_generic)
    v2_bad = json.loads(json.dumps(v2_generic))
    v2_bad["jobs"][0]["cpus"] = 8
    dumpj(v2_jobdir / "V2_GENERIC_CPUS8.json", v2_bad)

    parity_cases = {
        "generic_v2_no_optin": (v2_jobdir / "V2_GENERIC_NO_OPTIN.json", v2_root),
        "generic_serial_only_cpus8": (v2_jobdir / "V2_GENERIC_CPUS8.json", v2_root),
        "b45k_dc_bootstrap": (MODELS_DIR / "C3_B45K_RIKS_DC_AUTHORIZATION.json", REPO),
        "specialized_case3_n0": (REPO / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n0_resolved_donor/M1_MC_C3_N0_RES_AUTHORIZATION.json", REPO),
        "specialized_case3_n2": (REPO / "models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/M1_MC_C3_STAGE_N2_AUTHORIZATION.json", REPO),
    }
    parity = {}
    for tag, (path, r) in parity_cases.items():
        pr = _gate_probe(prod_gate, path, r)
        vr = _gate_probe(gate, path, r)
        batch = loadj(path)
        pin_probe = None
        try:
            pin_probe = gate.case3_standalone_solve_pin(batch)[0]
        except Exception as exc:  # noqa: BLE001
            pin_probe = "RAISED:" + str(exc)
        pre_pin = None
        try:
            pre_pin = pre.standalone_solve_pin(batch)
        except Exception:
            pre_pin = "RAISED"
        same = (pr.get("valid") == vr.get("valid") and pr.get("key") == vr.get("key")
                and (pr.get("error") == vr.get("error")))
        parity[tag] = {
            "same_outcome": same,
            "production": pr, "v3": vr,
            "v3_pin_activated": pin_probe,
            "preflight_pin_activated": pre_pin,
            "not_activated": pin_probe is None and pre_pin is None,
        }
    # C07 registered contract still validates with the v3 verifier hash.
    c07_root = base / "static_c07_root"
    c07_jobdir = c07_root / JOB_DIR_REL
    c07_jobdir.mkdir(parents=True, exist_ok=True)
    for name in ["PK_METHOD_C_CASE3_CYCLE7.inp", "f42_mixed_uel.for", "n2_execution_guard.py",
                 "job_notifications.sh", "C3_PROSP_C07_DC_RECEIPT.json", "submit_C3_PROSP_C07_SOLVE.pbs"]:
        shutil.copyfile(V1QDIR / "fixtures" / name, c07_jobdir / name)
    shutil.copyfile(DEPL / VERIFIER_NAME, c07_jobdir / VERIFIER_NAME)
    c07_manifest = loadj(V1QDIR / "fixtures" / "C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json")
    c07_manifest["files"]["case3_standalone_solve_binding.py"] = verifier_actual.lower()
    c07_manifest_path = c07_jobdir / "C3_PROSP_C07_STANDALONE_SOLVE_AUTHORIZATION.json"
    dumpj(c07_manifest_path, c07_manifest)
    c07_review = loadj(V1QDIR / "fixtures" / "C3_PROSP_C07_SOLVE_SCIENTIFIC_REVIEW.json")
    c07_review["batch_manifest_sha256"] = hashlib.sha256(c07_manifest_path.read_bytes()).hexdigest()
    c07_review_path = c07_root / c07_manifest["dependency_review_path"]
    c07_review_path.parent.mkdir(parents=True, exist_ok=True)
    dumpj(c07_review_path, c07_review)
    (c07_root / "project_coordination/bridge_thesis_review").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(REPO / "project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json",
                    c07_root / "project_coordination/bridge_thesis_review/HND-C22R-C07B45K-20261215-001.validated-response.json")
    ev_dir = c07_root / "models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep"
    ev_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(V1QDIR / "fixtures/C3_PROSP_C07_DC_RECEIPT.json", ev_dir / "C3_PROSP_C07_DC_RECEIPT.json")
    c07_v3 = _gate_probe(gate, c07_manifest_path, c07_root)
    # Historical B45K V2 carries external_predecessor_required without the
    # standalone contract marker: the corrected controller must fail closed
    # (partial opt-in can never fall back to the generic depends_on=[] route).
    actual_v2_probe = _gate_probe(gate, v2_jobdir / "C3_B45K_RIKS_SOLVE_AUTHORIZATION_V2.json", v2_root)
    out["q45_12_regression_existing_routes"] = {
        "ok": (all(v["same_outcome"] and v["not_activated"] for v in parity.values())
               and c07_v3.get("valid") is True and c07_v3.get("pin") == "C07"
               and parity["generic_serial_only_cpus8"]["v3"].get("valid") is False
               and "Abaqus UEL SOLVE must remain single-rank serial" in str(
                   parity["generic_serial_only_cpus8"]["v3"].get("error"))
               and actual_v2_probe.get("valid") is False
               and "Unknown standalone SOLVE contract" in str(actual_v2_probe.get("error"))),
        "parity": parity,
        "c07_registered_contract_still_valid": c07_v3,
        "historical_v2_partial_marker_fails_closed": actual_v2_probe,
        "note": "Only the two explicitly registered standalone contracts (C07, B45K) activate the predicate; all other adapters/routes keep production behavior. A partial opt-in marker fails closed.",
    }

    # ---------------- Q45-03b opt-in wrong-field fail-closed sweep ---------------- #
    base_manifest = loadj(FIX / MANIFEST_NAME)
    sweep_fields = [
        ("external_predecessor_pbs_job_id", "1428729.mmaster02"),
        ("external_predecessor_reservation", "RES-X"),
        ("external_predecessor_controller_reservation", "RES-M1C3-N2-X"),
        ("external_predecessor_executed_manifest", "0" * 64),
        ("external_predecessor_compliance_classification", "OTHER"),
        ("external_predecessor_receipt_file", "OTHER.json"),
        ("external_predecessor_receipt_sha256", "0" * 64),
        ("external_predecessor_outcome_file", "OTHER.json"),
        ("external_predecessor_outcome_sha256", "0" * 64),
        ("external_predecessor_attempt_verification_file", "OTHER.json"),
        ("external_predecessor_attempt_verification_sha256", "0" * 64),
        ("external_predecessor_submission_receipt_file", "OTHER.json"),
        ("external_predecessor_submission_receipt_sha256", "0" * 64),
        ("authorization_correlation_id", "HND-OTHER"),
        ("authorization_review_sha256", "0" * 64),
        ("continuation_review_correlation_id", "HND-OTHER"),
        ("continuation_authorization_review_sha256", "0" * 64),
        ("allowance_id", "OTHER-ALLOWANCE"),
        ("input_sha256", "0" * 64),
        ("uel_sha256", "0" * 64),
        ("operation_id", "OTHER"),
        ("campaign_id", "OTHER"),
        ("remote_run_dir", "/scratchtemp/pr21vyci/runs/other"),
        ("standalone_solve_contract_key", "B45K_UNKNOWN"),
        ("standalone_solve_contract", "CASE3_UNKNOWN_V9"),
    ]
    sweep_fail = {}
    for field, value in sweep_fields:
        man = json.loads(json.dumps(base_manifest))
        man[field] = value
        try:
            gate.case3_standalone_solve_pin(man)
            sweep_fail[field] = "ACTIVATED"
        except Exception as exc:  # noqa: BLE001
            sweep_fail[field] = "REJECTED: " + str(exc)
    for tag, mut in (
            ("job_id", lambda m: _set_job(m, "id", "OTHER")),
            ("cpus", lambda m: _set_job(m, "cpus", 2)),
            ("memory_gb", lambda m: _set_job(m, "memory_gb", 32)),
            ("walltime_hours", lambda m: _set_job(m, "walltime_hours", 9)),
            ("retry", lambda m: _set_job(m, "retry", True)),
            ("execution", lambda m: _set_job(m, "execution", "shared-memory SMP")),
            ("pbs", lambda m: _set_job(m, "pbs", "submit_OTHER.pbs")),
            ("depends_on", lambda m: _set_job(m, "depends_on", ["X"])),
            ("missing_contract_key", lambda m: m.pop("standalone_solve_contract_key")),
            ("files_verifier_wrong", lambda m: m["files"].__setitem__(VERIFIER_NAME, "0" * 64)),
    ):
        man = json.loads(json.dumps(base_manifest))
        mut(man)
        try:
            gate.case3_standalone_solve_pin(man)
            sweep_fail[tag] = "ACTIVATED"
        except Exception as exc:  # noqa: BLE001
            sweep_fail[tag] = "REJECTED: " + str(exc)
    out["q45_03b_opt_in_wrong_fields_fail_closed"] = {
        "ok": all(str(v).startswith("REJECTED") for v in sweep_fail.values()),
        "results": sweep_fail,
    }

    # Generic v2 manifest (opt-in fields stripped from fixture) never activates.
    gen = json.loads(json.dumps(base_manifest))
    for k in ["standalone_solve_contract", "standalone_solve_contract_key",
              "external_predecessor_required", "external_predecessor_pbs_job_id",
              "external_predecessor_reservation", "external_predecessor_controller_reservation",
              "external_predecessor_executed_manifest", "external_predecessor_compliance_classification",
              "external_predecessor_receipt_file", "external_predecessor_receipt_sha256",
              "external_predecessor_outcome_file", "external_predecessor_outcome_sha256",
              "external_predecessor_attempt_verification_file", "external_predecessor_attempt_verification_sha256",
              "external_predecessor_submission_receipt_file", "external_predecessor_submission_receipt_sha256",
              "input_sha256", "uel_sha256", "authorization_correlation_id", "authorization_review_sha256",
              "continuation_review_correlation_id", "continuation_authorization_review_sha256",
              "allowance_id", "allowance_max_submissions", "dependency_review_path",
              "dependency_thresholds", "required_state_checks", "review_correlation_id",
              "qualification_fixture"]:
        gen.pop(k, None)
    gen_pin_gate = gate.case3_standalone_solve_pin(gen)[0]
    gen_pin_pre = pre.standalone_solve_pin(gen)
    out["generic_v2_not_activated"] = {
        "ok": gen_pin_gate is None and gen_pin_pre is None,
        "gate_pin": gen_pin_gate, "preflight_pin": gen_pin_pre,
    }

    # ---------------- Q45-13 deployment artifact integrity ---------------- #
    dep_file = DEPL / "DEPLOYABLE_FILES.json"
    deploy_ok = False
    deploy_detail = {}
    if dep_file.is_file():
        dep = loadj(dep_file)
        expected_baseline = {
            "scripts/hpc/mode1_execution_gate.py": "C7387DFFCBE3924DCCCAD3DB760AA2E181D28B39349EB2299FA45E4FB3637825",
            "scripts/hpc/preflight_package49_authorization.py": "ADC8F2B22D72C881B357A3389397D6E3FB5A2415EB455E4490CA949C6FAB0EB3",
            "scripts/hpc/Submit-Mode1Batch.ps1": "90BDB2492F577B5F07658717AEB80879916DD4097AE7EC42A2D339691C8B9144",
        }
        mismatches = []
        for entry in dep["managed_files"]:
            target = entry["target_path"]
            if entry["deployable_sha256"] != sha(DEPL / pathlib.Path(entry["deployable_path"]).name):
                mismatches.append(("deployable", target))
            if target in expected_baseline:
                if entry["production_sha256"] != expected_baseline[target]:
                    mismatches.append(("baseline_record", target))
                if sha(REPO / target) != expected_baseline[target]:
                    mismatches.append(("production_current", target))
            else:
                if entry.get("production_sha256") is not None or (REPO / target).exists():
                    mismatches.append(("new_file_absent", target))
        diff_ok = (DEPL / "DEPLOYMENT.diff").is_file() and sha(DEPL / "DEPLOYMENT.diff") == dep.get("diff_sha256")
        deploy_ok = not mismatches and diff_ok and bool(dep.get("rollback")) and bool(dep.get("deployment_receipt_format"))
        deploy_detail = {"mismatches": mismatches, "diff_ok": diff_ok,
                         "rollback_present": bool(dep.get("rollback")),
                         "receipt_format_present": bool(dep.get("deployment_receipt_format"))}
    out["q45_13_deployment_package"] = {"ok": deploy_ok, "detail": deploy_detail}

    out["all_ok"] = all([
        out["pin_registry_q45_03"]["ok"],
        out["q45_01_canonical_predecessor"]["ok"],
        out["q45_02_decision_a_and_allowance"]["ok"],
        out["q45_04_actual_v3_manifest_gate"]["ok"],
        out["q45_12_regression_existing_routes"]["ok"],
        out["q45_03b_opt_in_wrong_fields_fail_closed"]["ok"],
        out["generic_v2_not_activated"]["ok"],
        out["q45_13_deployment_package"]["ok"],
    ])
    return out


def main():
    args = list(sys.argv[1:])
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
        labels.extend(GROUP_CASES.get(g, [g] if g in CASES else []))
    labels = [l for l in dict.fromkeys(labels) if l in CASES]
    if only:
        labels = [l for l in labels if l == only]

    RAW.parent.mkdir(parents=True, exist_ok=True)
    store = loadj(RAW) if RAW.exists() else {}
    store.setdefault("cases", {})
    store.setdefault("runs", [])
    store["started_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    h_before = production_hashes()
    store.setdefault("production_before", h_before)
    base = SCRATCH / ("a3b45k_" + time.strftime("%H%M%S"))
    base.mkdir(parents=True, exist_ok=True)
    store["sandbox_base"] = str(base)

    if want_static:
        t0 = time.time()
        static = run_static_checks(base)
        store["static_checks"] = static
        store["runs"].append({"kind": "static", "seconds": round(time.time() - t0, 1)})
        print("STATIC:", json.dumps({k: static[k].get("ok") for k in static if isinstance(static[k], dict)}))
        sys.stdout.flush()

    for label in labels:
        t0 = time.time()
        spec = dict(CASES[label])
        spec.pop("reg_generic", None)
        try:
            res = run_case(base, label, **spec)
        except Exception as exc:  # noqa: BLE001
            res = {"label": label, "harness_error": str(exc), "traceback": traceback.format_exc()}
        res["case_seconds"] = round(time.time() - t0, 1)
        store["cases"][label] = res
        c = res.get("counts") or {}
        print("CASE %-54s rc=%s qsub=%s solver=%s reserve=%s allow=%s named=%s (%.1fs)" % (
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
