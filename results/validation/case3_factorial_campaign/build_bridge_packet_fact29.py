"""Iteration-29 bridge packet: CE8D DC bootstrap resolution + Decision A for one P1 datacheck."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
CAMP = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
PREP = os.path.join(ROOT, "models", "pandey_kumar_mode1", "326_case3_factorial_p1", "prep_p1_f11")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
cand = [(os.path.join(CAMP, f)) for f in ["P1_BOOTSTRAP_RESOLUTION.json", "P1_DC_GATE_MOCK_RESULTS.json", "test_p1_dc_gate_mock.py"]]
cand.append(os.path.join(PREP, "P1_F11_DC_AUTHORIZATION_V2.json"))
hashes = {os.path.basename(p): sha(p) for p in cand}
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT29-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 29,
    "review_type": "DECISION_AB_CE8D_BOOTSTRAP_RESOLUTION_PLUS_P1_DC",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "Bootstrap branch is adapter-gated (is_case3_mc only for methodc-v1/incr-u-v1 adapters); V2 manifest alone still fails under mode1-qualified-batch-v2 on committed code. Deployed login-node copy may differ from committed preflight - reconciliation required before any edit. No forward solve authorized.",
        "expected_numerical_result": "Decision B: accept root-cause analysis (job_kind DATACHECK vs DATACHECK_BOOTSTRAP + adapter gate at preflight_package49_authorization.py:40,231-245) and mocked tests a/b/c. Decision A requested: authorize (i) minimal isolated preflight predicate fix R2 (bootstrap-only) OR ruling that deployed copy already implements it, plus (ii) exactly one P1_F11 datacheck (1CPU/16GB/<=2h, 1 PBS, 0 retries) with V2 manifest 6078235b... once gate passes offline re-test a2 flips to BOOTSTRAP_READY. No solve, no dummy receipts, no direct qsub.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "root_cause": "preflight_package49_authorization.py:231 bootstrap branch requires is_case3_mc (line40: methodc-v1/incr-u-v1 only) AND job_kind==DATACHECK_BOOTSTRAP; else line245 demands pre-existing .dat. P1 V1 used job_kind=DATACHECK + adapter mode1-qualified-batch-v2 -> guaranteed fail. C02/C03/C05 DCs used DATACHECK_BOOTSTRAP+v2 and PASSED via deployed entrypoint - deployed-vs-committed divergence to reconcile.",
        "correction_v2": "P1_F11_DC_AUTHORIZATION_V2.json SHA 6078235b205aa20086e63ad59080c5c0078bc07b38a71c55b0343acb4207537d: single-field change job_kind DATACHECK->DATACHECK_BOOTSTRAP (+10 bytes recursive diff), files hashes identical (deck 13750172..., UEL CE8D5EDC...). V1 preserved untouched.",
        "mock_tests": "test_p1_dc_gate_mock.py executes verbatim shipped branch (AST-extracted) + real mode1_execution_gate: a V2 BOOTSTRAP_READY PASS (methodc semantics); a2 V2 under v2 adapter still FAILS (adapter gate) - premise incomplete finding; b V1 fails Datacheck-output-missing PASS; c SOLVE without valid receipt rejected PASS (PENDING / missing receipt / invalid receipt; valid receipt passes). G1-G4 gate checks PASS, named_job_identity unchanged (no once-only evasion).",
        "options": "R1 widen is_case3_mc to include v2 (broad: activates receipt/single-job gates for all v2). R2 narrow bootstrap-only predicate at line231 (RECOMMENDED minimal). R3 re-adapter to methodc-v1 NOT viable one-field (gate demands DF93/244B pin + 2-job batch). Reviewer to select R1/R2 or rule deployed-copy already correct with evidence.",
        "finding2": "Receipt enforcement lines251-278 also is_case3_mc-gated: v2 SOLVE with .dat but no receipt passes preflight (engine gate dependency_error still blocks) - layering to confirm before any future P1 solve authorization (none requested now).",
        "accounting": "0 PBS consumed this operation; P1 named job unconsumed; no dummy .dat/receipt; preflight/gate/Invoke files untouched (git clean).",
        "hashes": hashes,
    },
    "request": "Decision B: accept bootstrap root-cause + mock evidence. Decision A: select R1/R2/deployed-copy ruling AND authorize exactly one P1 datacheck under V2 manifest once offline re-test passes; forward solve explicitly NOT authorized. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT29-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
