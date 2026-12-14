# Session report — C3 factorial campaign F0–F4 + bridge iter-27 (master OPEN, 0 PBS)

- **Agent:** command-code (`muse-ember-1.1`) · **Start HEAD:** `3d8a21919` · **Campaign:** `C3_FACTORIAL_RESTART_HISTORY_RESOLUTION_V1`

## Coordination
Agent 1 lane (prospective_prep detector/C04, commit 3d8a21919) identified and untouched.
This session wrote only: `results/validation/case3_factorial_campaign/` (10 files), bridge
HND-C22R-FACT-20261214-001 records, CURRENT_STATE, this report. Branch shared
(`agy/gap-f1640-10-r1-implementation`); no concurrent writes to campaign dir observed.

## F0 — evidence identities (delivered F0_EVIDENCE_INVENTORY.json)
C02 Step-2 inc483 att1 terminal 3.0287353@0.070009395; C03 inc444 terminal 2.6658430@0.0800110;
C21 advance-terminal inc7 fv0.0435625 0.457378@0.27179256 (hold-terminal 0.963932@0.24520 distinct);
C22 hold 0.036443@0.27180. **LPF reconciled:** 1.00 = specified max (deck + .sta row), 1.001 = printed
current LPF at terminal increment (.dat:13946/:12855); frameValue/arc (18.24) is not LPF.
Fields: SDV1=element-mean D_AVG trial, SDV2=SDV16=trial H, d_nodes=GP-mean reconstruction (NOT nodal DOF3).
Committed H: NO for C02/C03/C21/C22; authentic nodal d: NO (matrix with hashes in provenance JSON).

## F1 — offline 2×2 factorial (delivered DESIGN/RESULTS/COMPARISON)
Manufactured arm: A0B0 identity exact (u_max 1.6e-14); mesh factor EA drives nodal-d healing
(−0.959) and H-loss (+3.74); history factor EB mitigates peak H-loss (4.14→3.34) at ~3× bulk
overshoot (no free lunch); fracture-energy proxy −27.7% on mesh change. Archived arm degenerate
(element-mean NPZs ⇒ B0≡B1); gradient-restored sensitivity reported separately, labelled
reconstruction-only. Contrasts descriptive/unreplicated. No clipping applied anywhere.

## F2–F4 — proposals (all PROPOSED_NOT_AUTHORIZED)
FREF authentic restart blocked (no checkpoint + CE8D zero restart support); routes R1/R2/R3.
Ranked: FREF_R1 > P1 F11 > P2 F01 > P3 F10 > P4 representation; B-RIKS separate proposal
(B deck DDDC337F verified, CE8D5EDC pinned, fresh Decision A required). C02/C03/DET ruled
NOT reusable for C22 (donor mismatch). F00 consumed — no rerun proposed.

## Bridge iteration 27 (HND-C22R-FACT-20261214-001)
DryRun PASS → published once via guarded PAD → validated response (outer OK, inner hashes match,
reviewed_commit 3d8a21919): **INSUFFICIENT_EVIDENCE / DIAGNOSE / OPEN**. Reviewer correctly found
material publication gap: reviewed commit contains Agent-1 detector/C04 files, not the 9 factorial
artifacts (HTTP 404 at pinned paths) ⇒ Decision A deferred, zero PBS authorized.
Next_operation: zero-PBS publication of artifacts in one traceable commit + FREF_R1 feasibility +
P1_F11 sole fallback + fresh handoff. This session executes that publication step next.
Validated response: `project_coordination/bridge_thesis_review/HND-C22R-FACT-20261214-001.validated-response.json` (SHA 94D07603...).

## Governance
0 new PBS/solves; HOLD_AT_V3, CE8D5EDC, Method A/F1852, thresholds preserved; master OPEN.
C03 1428658 terminal Exit0 (prior session harvest) untouched. No Agent-1 files modified.
