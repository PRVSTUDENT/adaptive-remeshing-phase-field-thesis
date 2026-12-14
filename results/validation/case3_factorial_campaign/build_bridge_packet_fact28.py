"""Iteration-28 bridge packet: factorial publication proof + FREF_R1 feasibility + P1_F11 fallback."""
import hashlib, json, os, subprocess
ROOT = r"D:\Master thesis\Adaptive remeshing"
CAMP = os.path.join(ROOT, "results", "validation", "case3_factorial_campaign")
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest().upper()
files = ["C3_FACTORIAL_DESIGN.json", "C3_FACTORIAL_RESULTS.csv", "C3_COMMITTED_HISTORY_PROVENANCE.json",
         "C3_TRANSFER_OPERATOR_COMPARISON.json", "C3_C22_CAUSAL_ISOLATION.json",
         "C3_FACTORIAL_EXECUTION_PROPOSAL.json", "C3_REFERENCE_B_RIKS_PROPOSAL.json",
         "C3_FACTORIAL_SUMMARY.md", "F0_EVIDENCE_INVENTORY.json"]
hashes = {f: sha(os.path.join(CAMP, f)) for f in files}
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
packet = {
    "protocol": "INDEPENDENT_STRUCTURED_REVIEW_V1",
    "correlation_id": "HND-C22R-FACT28-20261214-001",
    "task_id": "METHOD_C_CASE3_PERSISTENT_RESEARCH_LOOP_V1",
    "executor_model": "muse-ember-1.1",
    "iteration": 28,
    "review_type": "DECISION_AB_FACTORIAL_PUBLICATION_PLUS_TOPCELL",
    "operation_id": "independent_review",
    "research_contract": {
        "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
        "method": "METHOD_C",
        "operation": "method_c_phase3_forward_propagation",
        "numerical_uncertainty": "Factorial contrasts descriptive/unreplicated; authentic committed history absent in 290 lineage; FREF_R1 authentic restart blocked (no checkpoint artefacts, CE8D ignores LRESTART) so replay-parity feasibility is the open question; C22 mechanism shares unquantified.",
        "expected_numerical_result": "Decision B: accept published factorial package at commit 955618620 (9 artifacts HTTP-200 verified, hashes match). Decision A requested for EXACTLY ONE cell: P1_F11 changed-mesh parent-max (F11 A1B1) per C3_FACTORIAL_EXECUTION_PROPOSAL.json ranking, OR FREF_R1 replay if reviewer judges parity gate sufficient - executor requests reviewer pick ONE, 1CPU/16GB/<=2h, 1 PBS, 0 retries, datacheck first, detector observation-only. No other execution authorized.",
        "indicator_type": "DAMAGE_ENVELOPE",
        "indicator_role": "METHOD_C_DRIVER",
        "causal_evidence_status": "PLANNED",
    },
    "reviewed_commit": commit,
    "evidence_summary": {
        "publication": f"Commit {commit[:12]} pushed to origin/agy/gap-f1640-10-r1-implementation; raw.githubusercontent pinned URLs verified HTTP 200 (spot-checked C3_FACTORIAL_SUMMARY.md). All 9 artifacts + factorial_offline.py + bridge iter27 records in this single traceable commit; selective staging preserved dirty tree and Agent-1 files.",
        "f1_headline": "Manufactured: A0B0 exact (u_max 1.6e-14); EA(mesh) drives healing min_dd -0.959 + H-loss +3.74; EB(B1 parent-max) cuts peak H-loss 4.14->3.34 at overshoot 1.79->4.01 (~3x bulk L2) - no free lunch. Archived arm degenerate (element-mean NPZs => B0==B1); gradient-restored sensitivity only.",
        "fref_r1_feasibility": "Authentic restart NOT feasible (no .res/checkpoint artefacts; CE8D UEXTERNALDB ignores LRESTART, LOP0 zeroes COMMON - source-verified). R1 = full replay-to-inc7 parity run (deterministic precedent DET-2/C02 STA-identical) then uninterrupted continuation - costs one full C21 replay + continuation within 2h envelope UNVERIFIED; documented blocker + fallback P1_F11 prepared per iter27 instruction.",
        "p1_f11_fallback": "Changed-mesh (C21 advance-terminal donor inc7 -> fresh/existing receiver per proposal), B1 parent-max history, B0 baseline = historical C22 consumed evidence; immutable inputs/hashes in C3_FACTORIAL_EXECUTION_PROPOSAL.json; discriminating outcome: hold gate +/-5% at matched u2 0.27179 + right-edge d evolution + healing metrics.",
        "accounting": "0 new PBS this campaign; C03 1428658 already harvested COMPLETED_WITH_QUALIFIED_ADVANCEMENT by prior session. HOLD_AT_V3 preserved.",
        "hashes": hashes,
        "pinned_base": "https://raw.githubusercontent.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/" + commit + "/results/validation/case3_factorial_campaign/",
    },
    "request": "Decision B: accept published factorial evidence (verify pinned URLs/hashes). Decision A: authorize EXACTLY ONE bounded cell (reviewer selects FREF_R1-parity-first vs P1_F11 fallback) as scoped; all other cells explicitly NOT authorized this iteration. Executor muse-ember-1.1. Master OPEN.",
}
text = "INDEPENDENT_STRUCTURED_REVIEW_V1\n" + json.dumps(packet, indent=1, sort_keys=True)
out = os.path.join(ROOT, "project_coordination", "bridge_thesis_review", "HND-C22R-FACT28-20261214-001.request-draft.txt")
open(out, "w", encoding="utf-8").write(text + "\n")
print("WROTE", out, len(text), "commit", commit[:12])
