"""Iteration-30 bridge packet: CE8D runtime reconciliation verdict + L1/L2 fix spec + one-DC request."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
CAMP = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
files = ["CE8D_RUNTIME_RECONCILIATION.json", "CE8D_RUNTIME_TEST_RESULTS.json", "ce8d_runtime_test.py",
         "P1_BOOTSTRAP_RESOLUTION.json", "P1_DC_GATE_MOCK_RESULTS.json", "test_p1_dc_gate_mock.py"]
hashes = {f: sha(os.path.join(CAMP, f)) for f in files}
hashes["P1_F11_DC_AUTHORIZATION_V2.json"] = sha(os.path.join(ROOT, "models", "pandey_kumar_mode1", "326_case3_factorial_p1", "prep_p1_f11", "P1_F11_DC_AUTHORIZATION_V2.json"))
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT30-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 30,
    "review_type": "DECISION_AB_CE8D_RECONCILIATION_L1L2_FIX_PLUS_ONE_DC",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "No working CE8D bootstrap route exists under committed code (both layers adapter-gated); historical CE8D DCs bypassed the ledger gate entirely. Fix requires simultaneous preflight+engine predicate change; scope/risk must be reviewer-approved before any production gate edit.",
        "expected_numerical_result": "Decision B: accept reconciliation (C05 route proven gate-bypassed via ledger absence + uploaded-source audit + git blob identity; offline tests 10/10 both layers reject generic-v2 BOOTSTRAP_READY, SOLVE without PASS+receipt rejected). Decision A requested: approve narrow L1+L2 job-scoped bootstrap predicate (preflight:231 + gate:487 only, dependency_error unchanged, R1/R3 rejected) AND exactly one P1 datacheck (V2 manifest 6078235b, 1CPU/16GB/<=2h, 1 PBS, 0 retries) to run ONLY after offline re-test flips case-a to BOOTSTRAP_READY while b/c still reject. No forward solve.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "c05_route": "C02/C03/C04/C05 DC manifests (8f00a01a/72fea426/803d3680) + PBS 1428624/1428637/1428677/1428696: ZERO hits in MODE1_EXECUTION_LEDGER.json + MODE1_BATCH_SUBMISSIONS.json; 325-local reservations (RES-C3PROSP-*-325). SOLVE manifests gate-qualified PASS post-DC. Invoke uploads committed preflight verbatim (lines42,45-52), no adapter normalization; git blobs identical at submit times. Conclusion: DCs entered via guarded-ssh qsub outside gate (325 pattern); committed-code bootstrap for generic-v2 is impossible.",
        "both_layers": "L1 preflight :40 is_case3_mc (methodc-v1/incr-u-v1 only) gates :231 bootstrap branch, else :245 demands .dat. L2 gate prepare :481 is_c3mc gates :487 bootstrap acceptance, :492 rejects BOOTSTRAP_READY proof under v2. dependency_error unchanged in spec: BOOTSTRAP_READY never authorizes SOLVE (needs PASS+receipt).",
        "tests": "ce8d_runtime_test.py (real validate_manifest/dependency_error/named_job_identity + verbatim preflight branch + prepare core): 10/10 PASS expectations on committed code: (a) generic-v2 BOOTSTRAP rejected both layers; (b) standalone SOLVE no-depends_on rejected w/o PASS proof; (c) SOLVE+BOOTSTRAP_READY rejected both adapters; (d) methodc contrast receipt enforcement. Named-job identity identical V1/V2 (no once-only evasion).",
        "fix_spec": "R2-extended proposal-only: is_bootstrap_capable=(is_case3_mc or adapter=='mode1-qualified-batch-v2') used ONLY at preflight:231 (+depends_on==[] guard; lines241/251-278 unchanged) and gate is_bootstrap_dc per-job ONLY at :487-488; dependency_error untouched. Submit-Mode1Batch binding deploy methodc-only flagged (P1 PBS hardcodes reservation - confirm in same commit). R1 widen rejected (broad), R3 adapter swap rejected (UEL pin+2job). NO production edit made this iteration.",
        "hashes": hashes,
        "pinned_base": "https://raw.githubusercontent.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/" + commit + "/results/validation/case3_factorial_campaign/",
    },
    "request": "Decision B: accept reconciliation + fix spec. Decision A: approve L1+L2 narrow predicate fix AND exactly one P1 datacheck under V2 manifest after offline re-test passes (a flips, b/c still reject); forward solve NOT authorized. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT30-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
