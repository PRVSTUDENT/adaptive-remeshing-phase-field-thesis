"""Master-orchestration bridge packet: 4 tracks, Decision B per track + next-task requests."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
ORCH = os.path.join(ROOT, "results", "validation", "case3_orchestration")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper() if os.path.exists(p) else "NOT_AVAILABLE"
evidence = {
    "agent1_closure_v2": sha(os.path.join(ORCH, "agent1_c07", "C07_DEFECT_CLOSURE_RECORD_V2.json")),
    "agent1_sentinel": sha(os.path.join(ORCH, "agent1_c07", "SENTINEL_TEST_RESULTS.json")),
    "agent1_l01": sha(os.path.join(ORCH, "agent1_c07", "C07_L01_TRANSFER_NO_HEALING_AUDIT.json")),
    "agent1_l02": sha(os.path.join(ORCH, "agent1_c07", "C07_L02_MESH_QUALITY_AUDIT.json")),
    "agent1_l04": sha(os.path.join(ORCH, "agent1_c07", "C07_L04_DONOR_EXTRACT.json")),
    "agent1_readiness": sha(os.path.join(ORCH, "agent1_c07", "C07_DC_READINESS_CHECKLIST.json")),
    "agent2_comparability": sha(os.path.join(ORCH, "agent2_factorial", "F00_COMPARABILITY_AUDIT.json")),
    "agent2_definitions": sha(os.path.join(ORCH, "agent2_factorial", "FACTORIAL_DEFINITIONS.json")),
    "agent2_preparation": sha(os.path.join(ORCH, "agent2_factorial", "F01_F10_PREPARATION_RECORD.json")),
    "agent2_comparison_notes": sha(os.path.join(ORCH, "agent2_factorial", "COMPARISON_SCRIPT_NOTES.json")),
    "agent3_runtime_record": sha(os.path.join(ORCH, "agent3_runtime", "REAL_PS_RUNTIME_QUAL_RECORD.json")),
    "agent4_harvest_audit": sha(os.path.join(ORCH, "agent4_b45k", "HARVEST_SCRIPT_AUDIT.json")),
}
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-ORCH-20261215-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 40,
    "review_type": "MASTER_ORCHESTRATION_FOUR_TRACK_DECISION_B_PLUS_NEXT_TASKS",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "All four tracks remain unqualified: C07 controller acceptance + L02 energy gap; factorial EA/EB/EAB uncomputable (only F00 solved); runtime full submission path not exercisable offline; B45K harvest severance logic force-only and job still queued.",
        "expected_numerical_result": "Decision B on four offline packages (accept/reject each with gaps) and Decision A-style next bounded operation per track: Agent1 = C07 DC (1 PBS/1h) only after controller accepts R2 manifest 9F765CFD...; Agent2 = wait for F11 solve after runtime acceptance; Agent3 = deployment/transport defect correction; Agent4 = severance-logic correction proposal + keep 1428728 queued. No new PBS unless explicitly authorized per track.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "agent1_c07": "Decision A source recovered from bridge archive only. Initial package inverted B01 (hardcoded RES-C3PROSP-C07-DC-325). Corrected: B01/B02/B03 CLOSED (binding-consuming PBS verifying job/dc_job/inp/uel/manifest + engine reservation pattern; immutable R2 manifest 9F765CFD self B6B25ED2 bound to HND-C22R-C07CLOSE, flags false, supersedes 4BDD9518/C0AAB3F7 preserved; private staged attempt + prelaunch verify exit89). L01 CLOSED-with-caveat (no-healing NOT established: min dd -0.01758 C22, cross-cycle transfer -0.0972). L02 PARTIAL (mesh metrics: 16335 el, detJ min centre 8.92e-4, aspect 3.726, 0 negative; C06 energy continuity NOT AVAILABLE locally - needs ODB). L04 CLOSED-with-discrepancy (remote F89A7FA1 verified frame54 inc269 u2 0.11001 tip(32.2249,65.7640); printed LPF STA 0.001778/DAT 1.001 vs claimed 1.00). Sentinel: genuine 1 launch, 11 tampered 0. DC-ready NO: controller acceptance of 9F765CFD + remote staging + L02 gap. Authorized 1 DC unexecuted.",
        "agent2_factorial": "F00 COMPARABLE (2 qualifications: recip_d provenance NOT AVAILABLE offline -> F01 verbatim clone; tri ht/3 defect -> F01 writes ht declared). F01 deck 3692B9A5..., F10 deck 5BDD4AF7... prepared not staged. Single-variable proofs: F01 vs F00 only h-tokens (25993 quad + 611 tri cards); F10 vs F11 only h-tokens and F11 reassembly reproduces shipped deck 13750172 byte-for-byte. Contrasts NOT_COMPUTABLE_TODAY (only Y00).",
        "agent3_runtime": "Bounded record CD0C67F9...: V2 manifest C0FA67C6 VerifyOnly PASS qsub=0; PrepareOnly PASS isolated ledger; tampered binding rc45 solver=0; missing prerequisite exit1 qsub=0. NOT_EXERCISED: qsub-safety gate, --status/Submit loop, stage-verify txn, compute-node body. Blockers: stage-verify escaped-quote transport defect, .proposed naming, real PBS unqualifiable offline.",
        "agent4_b45k": "1428728.mmaster02 QUEUED (placement pending; preserved, never resubmitted). HARVEST_SCRIPT_AUDIT: extract_forward_solve.py:8 severed = term[4] < 0.05*peak_rf2 = FORCE-ONLY (topology/ligament only in comments lines 3-4/11, no SDV read anywhere); harvest_datacheck.py has no COMPLETED/FAIL verdict, writes DC_HARVEST_RAW.json, sha256 computed not compared; PBS gate enforces hashes fail-closed. CE8D frozen, E5C98B6F historical distinction preserved. Fixtures NOT AVAILABLE locally.",
        "hashes": evidence,
        "pinned_base": "https://raw.githubusercontent.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/" + commit + "/results/validation/case3_orchestration/",
    },
    "request": "Decision B for each track (accept/reject with gaps). Then issue next bounded task per track: (1) Agent1: controller-accept R2 manifest -> stage -> exactly one C07 DC via entrypoint (1 CPU/16GB/1h/0 retries/detector off) then fresh review; (2) Agent2: hold F01/F10 until F11 solve authorized after runtime acceptance; (3) Agent3: correct stage-verify transport defect + deployment naming offline; (4) Agent4: propose (not implement) severance-logic correction (topology+ligament+RF) and keep B45K queued until scheduler runs. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-ORCH-20261215-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
print("hashes NA:", [k for k, v in evidence.items() if v == "NOT_AVAILABLE"])
