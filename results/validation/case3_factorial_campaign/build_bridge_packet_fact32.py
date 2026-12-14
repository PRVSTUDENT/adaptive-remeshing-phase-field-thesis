"""Iteration-32 bridge packet: R2 deployment + P1 DC PASS outcome review + forward-solve request."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
CAMP = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
PREP = os.path.join(ROOT, "models", "pandey_kumar_mode1", "326_case3_factorial_p1", "prep_p1_f11")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
cand = [os.path.join(CAMP, "P1_DEPLOYMENT_AND_DC_RECEIPT.json"),
        os.path.join(PREP, "P1_F11_DC_AUTHORIZATION_V3.json"),
        os.path.join(PREP, "submit_P1_F11_DC.pbs"),
        os.path.join(PREP, "dc_evidence_1428701", "P1_F11_DC.dat"),
        os.path.join(PREP, "dc_evidence_1428701", "M1_MC_C3_DC_BINDING.json")]
hashes = {os.path.basename(p): sha(p) for p in cand if os.path.exists(p)}
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT32-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 32,
    "review_type": "DECISION_AB_P1_DC_OUTCOME_PLUS_SOLVE_REQUEST",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "P1 forward outcome unknown (datacheck only proves input processing); parent-max physical validity unresolved (local amplification documented); C22 mechanism shares unquantified; fixed reference still missing beyond u=0.058158mm.",
        "expected_numerical_result": "Decision B: accept R2-extended production deployment (exact reviewed patch, preflight bdbb3d0c->adc8f2b2, gate 959072ef->c7387dff, Submit-Batch 1a42a5ba->90bdb249) + binding fix (hardcoded RES-P1F11-DC-326 removed, engine binding consumed) + DC 1428701 PASS (0 errors, 19s, once-only ledgered). Decision A requested: exactly ONE P1_F11 forward solve (unchanged deck 13750172..., 1CPU/16GB/<=2h, 1 PBS, 0 retries, detector observation-only) with hold-gate/accepted-increment/healing deliverables. No other cell authorized.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "deployment": "Exact reviewed patch deployed byte-identically (diff vs production == R2_EXTENDED_DIFF.patch; Submit-Batch diff includes CRLF normalization, content = reviewed predicate only). Production backups hashed in receipt. Offline regression vs deployed modules 6/6 PASS; live VerifyOnly preflight on V3 PASS before submit.",
        "binding": "submit_P1_F11_DC.pbs fe1fb4a0->769b28ef: hardcoded reservation removed, consumes engine-deployed M1_MC_C3_DC_BINDING.json identity-asserted fail-closed. Reservation actually consumed: RES-M1C3-N2-5D83B37BE6C0-P1_F11_DC. V3 manifest 5d83b37b... (only PBS hash + activation changed; deck/UEL unchanged).",
        "dc_outcome": "PBS 1428701.mmaster02 via Invoke-Mode1Execution.ps1 only, Exit 0, wall 19s cput 13s mem 581MB mnode103. ANALYSIS DATACHECK COMPLETE, 0 errors (.dat/.msg clean, guard verify PASS, exec rc=0). Evidence dc_evidence_1428701/ (.dat/.msg/stdout/exec/binding/log). Accounting once-only in MODE1_EXECUTION_LEDGER.json + MODE1_BATCH_SUBMISSIONS.json + HPC_JOB_LEDGER.csv. PBS consumed this operation: exactly 1 (datacheck).",
        "hashes": hashes,
        "pinned_base": "https://raw.githubusercontent.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/" + commit + "/",
    },
    "request": "Decision B: accept deployment + P1 datacheck PASS evidence. Decision A: authorize exactly one P1_F11 forward solve as scoped (separate solve manifest/datacheck-binding required per entrypoint rules), or defer with reasons. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT32-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
