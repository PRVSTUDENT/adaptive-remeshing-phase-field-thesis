"""Iteration-27 bridge packet: factorial campaign Decision B + Decision A request (top cell only)."""
import hashlib, json, os
ROOT = r"D:\Master thesis\Adaptive remeshing"
CAMP = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
hashes = {f: sha(os.path.join(CAMP, f)) for f in
          ["C3_FACTORIAL_DESIGN.json", "C3_FACTORIAL_RESULTS.csv", "C3_COMMITTED_HISTORY_PROVENANCE.json",
           "C3_TRANSFER_OPERATOR_COMPARISON.json", "C3_C22_CAUSAL_ISOLATION.json",
           "C3_FACTORIAL_EXECUTION_PROPOSAL.json", "C3_REFERENCE_B_RIKS_PROPOSAL.json",
           "C3_FACTORIAL_SUMMARY.md", "F0_EVIDENCE_INVENTORY.json"]}
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 27,
    "review_type": "DECISION_B_FACTORIAL_PACKAGE_PLUS_DECISION_A_TOPCELL",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "Offline factorial is unreplicated/descriptive; authentic committed history absent in 290 lineage; C22 mechanism shares unquantified; no qualified fixed reference beyond u=0.058158mm. Proposed HPC cells are unexecuted hypotheses.",
        "expected_numerical_result": "Decision B on zero-PBS factorial package (F0 identities incl LPF 1.00-criterion vs 1.001-current reconciliation; F1 contrasts: mesh factor drives healing/history-loss, B1 parent-max cuts peak H-loss but ~3x bulk overshoot; archived arm degenerate/reconstruction-only). Decision A requested for TOP-RANKED single bounded cell only (per proposal ranking: FREF_R1 parity-gated replay if feasible, else P1 F11 changed-mesh parent-max), 1CPU/16GB/<=2h, 1 PBS, 0 retries, detector observation-only. No execution beyond authorized cell.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": "3d8a2191913583286473887166cadcb21614b9ff",
    "evidence_summary": {
        "f0_identities": "C02 Step-2 inc483 att1 terminal 3.0287353@0.070009395; C03 inc444 terminal 2.6658430@0.0800110; C21 advance-terminal inc7 fv0.0435625 0.457378@0.27179256 (hold-terminal 0.963932@0.24520 distinct); C22 hold 0.036443@0.27180. LPF: 1.00=specified max/sta row, 1.001=printed current at terminal inc (.dat lines recorded); fv!=LPF. Fields: SDV1=element-mean D_AVG trial, SDV2=SDV16=trial H, d_nodes=GP-mean reconstruction clamped (NOT authentic DOF3).",
        "f1_contrasts": "Manufactured: A0B0 identity exact (u_max 1.6e-14, Hred 3.5e-12); EA drives nodal-d healing (-0.959, EB=EAB=0) and H-loss (+3.74); EB mitigates peak H-loss (-0.40) at overshoot cost (1.79->4.01, L2 ~3x). Archived arm element-mean-degenerate (B0==B1); gradient-restored sensitivity only, NOT committed validation.",
        "provenance": "Committed H: NO for C02/C03/C21/C22 donors; trial proxy only (C21 GP-level hq max 1373.48); authentic nodal d: NO. 304-family dump is only authentic export pattern (different family).",
        "c22_design": "FREF authentic restart BLOCKED (no checkpoint + CE8D zero restart support; LOP0 zeroes COMMON); routes R1 replay-parity / R2 diagnostic-UEL / R3 indirect. F00 consumed (historical+V1/V2/V3). Pre-registered +/-5% decision criteria, thresholds unchanged.",
        "proposals_ranked": "FREF_R1 > P1 F11 > P2 F01 > P3 F10 > P4 representation; B-RIKS separate file. All PROPOSED_NOT_AUTHORIZED, max 4 solves + FREF separate, 1CPU/16GB/<=2h each, entrypoint Invoke-Mode1Execution.ps1, once-only accounting. C02/C03/DET ruled NOT reusable for C22 (donor mismatch).",
        "accounting": "Campaign PBS spent this session: 0. C03 1428658 terminal Exit0 consumed once by prior session. HOLD_AT_V3 preserved.",
        "hashes": hashes,
    },
    "request": "Decision B: accept/qualify zero-PBS factorial package with gaps; Decision A: authorize ONLY the top-ranked bounded cell as scoped in C3_FACTORIAL_EXECUTION_PROPOSAL.json (state which cell), or defer with reasons. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text))
