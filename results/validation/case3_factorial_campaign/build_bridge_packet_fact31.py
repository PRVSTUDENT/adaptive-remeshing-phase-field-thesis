"""Iteration-31 bridge packet: R2-extended isolated implementation results + deployment/DC request."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
R2 = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign", "r2_extended")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
files = ["R2_IMPLEMENTATION_RECORD.json", "R2_REGRESSION_RESULTS.json", "R2_EXTENDED_DIFF.patch",
         "R2_P1_PRECHECKS_RAW.json", "R2_MESH_GATE_AUDIT.json", "r2_offline_regression.py",
         "r2_p1_prechecks.py", "r2_mesh_gate_audit.py"]
hashes = {f: sha(os.path.join(R2, f)) for f in files}
hashes["src_preflight_edited"] = sha(os.path.join(R2, "src", "preflight_package49_authorization.py"))
hashes["src_gate_edited"] = sha(os.path.join(R2, "src", "mode1_execution_gate.py"))
hashes["src_submit_edited"] = sha(os.path.join(R2, "src", "Submit-Mode1Batch.ps1"))
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT31-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 31,
    "review_type": "DECISION_AB_R2EXTENDED_DEPLOYMENT_PLUS_ONE_DC",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "R2-extended patch proven only offline with mocked scheduler; live login-node preflight (qstat/sendmail/Telegram) untested; P1 PBS reservation-id hardcode mismatches engine-minted ID and needs prep revision; historical DC route discrepancy needs owner reconciliation. No forward solve authorized.",
        "expected_numerical_result": "Decision B: accept isolated R2-extended implementation (6/6 offline regression PASS incl BOOTSTRAP_READY flip both layers, UEL/deck-alter rejection, duplicate-reserve rejection, SOLVE-without-PASS rejection; P1 prechecks: hashes MATCH, mesh gates PASS vs existing repo gates, coverage 86866/86866 wake+ligament 100%, local amplification documented). Decision A requested: approve production deployment of the exact patch (preflight+gate predicates, dependency_error unchanged) AND corrected P1 PBS binding revision, then exactly ONE datacheck via entrypoint. Zero solves/retries.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "implementation": "Isolated copies only (production scripts/hpc untouched, diff vs HEAD empty at authoring): preflight job-scoped is_bootstrap_dc at :231 branch only (is_case3_mc NOT widened; :241/:245/receipts unchanged); gate prepare per-job is_bootstrap_dc at :487 only (dependency_error unchanged); Submit-Mode1Batch reservation-binding widened to same predicate (SOLVE binding stays methodc-only). Full unified diff R2_EXTENDED_DIFF.patch + before/after SHA256 in record.",
        "regression": "r2_offline_regression.py with REAL copied modules + isolated ledger: (a) P1 V2 BOOTSTRAP_READY both layers PASS; (b) UEL substitution rejected; (c) duplicate reserve rejected (ValueError already submitted/reserved; first reserve RES-M1C3-N2-6078235B205A-P1_F11_DC); (d) altered deck rejected; (e) standalone SOLVE no-depends/PASS rejected; (f) SOLVE with BOOTSTRAP_READY-only rejected both adapters. 6/6 PASS. EntryPoint/qsub/scheduler never invoked.",
        "prechecks": "PBS/deck/UEL/mesh hashes MATCH manifest; max aspect 5.42437 PASS vs existing repo gates (no numeric AR gate exists; Gate A area/angle/sub-tri all pass, 0 negative); coverage recomputed 86866/86866 (wake 1729/1729, ligament 14299/14299); local B1 amplification: global ratio 1.0 masks local median 1.04/p99 6.2/max 6577 (significant-history max 3989), B1-B0 max +621.8 RMS 6.81 - designed parent-max bias documented.",
        "blockers_remaining": "(1) Production deployment of patch needs this approval (separate commit, scripts/hpc). (2) P1 PBS hardcodes RES-P1F11-DC-326 vs engine-minted RES-M1C3-N2-6078235B205A-P1_F11_DC - PBS binding revision + fresh manifest hashes required before DC. (3) Live preflight whole-function (qstat/sendmail/Telegram) untested offline. (4) Historical C02-C05 DC gate-bypass needs owner reconciliation (no manufactured records).",
        "hashes": hashes,
        "pinned_base": "https://raw.githubusercontent.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/" + commit + "/results/validation/case3_factorial_campaign/r2_extended/",
    },
    "request": "Decision B: accept R2-extended isolated implementation + regression + prechecks. Decision A: approve (i) production deployment of exact patch and (ii) P1 PBS binding revision, then (iii) exactly ONE P1 datacheck via Invoke-Mode1Execution.ps1 under V2 manifest (1CPU/16GB/<=2h, 0 retries). Forward solve NOT authorized. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT31-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
