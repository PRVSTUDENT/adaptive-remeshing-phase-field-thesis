# Session report — FACT34 staging closure V2 (zero-PBS correction)

- **Agent:** command-code · **Task:** `P1_F11_FINAL_RUNTIME_STAGING_CLOSURE_V2` (response to FACT34 REJECT, HND-C22R-FACT34-20261214-001 @ aaf8b413a)
- **Master:** OPEN · **New PBS:** 0 · **SSH/HPC contact:** none · **Production deployed:** none
- **Start HEAD:** `26c09296` (Agent 4 B45K); FACT34 reviewed commit `aaf8b413a`.
- **Preserved:** B0E0B33F + 79592F44 byte-identical (asserted), deck 13750172, UEL CE8D5EDC, DC 1428701, ±5% hold gate [0.434509, 0.480247], detector OBSERVATION_ONLY, protected job 1424916 untouched. Agent1/4 lanes untouched.

## Corrections (B01–B05 together, no physics change)
- **B01** Two-branch stage-verify (`P1_V2_STAGE_VERIFY.ps1.proposed`): Branch T template/non-PBS vs files{}; Branch S substituted derivation+staging. Template BD25E6CC → substituted 1F0C13CA.
- **B02** Derivation EXECUTED (guarded SSH + exit gate) on actual template bytes + V2 manifest sha C0FA67C6 + substituted hash; exactly-one-placeholder enforced (zero/multi abort).
- **B03** Prerequisites staged first (manifest/receipt/private DAT); preflight reads RUN/P1_F11_DC.dat (L230) → private copy proved; DC artifacts read-only rehash.
- **B04** V2 PBS verifies notifications (41A1D403) before source and guard (C2365186) before execute, inline python3.
- **B05** `Submit-Mode1Batch_V2.ps1.proposed` fused pre-qsub (stage-verify → binding → qsub); harness drives real gate `validate_manifest` + real guard CLI, mocked SSH/qsub/sentinel: genuine 1/1, 15 invalid chains 0/0, prior mandatory-omission reject retained (`P1_V2_INTEGRATED_TEST_RESULTS.json` 81C256A3…).

## Bugs found & fixed during correction (preserved in harness)
Template-hash alignment (V2 template hash), duplicate kwarg, MISSING-binding handling, and the mutual-pinning fixed-point trap (substituted hash must live in package evidence, never manifest bytes).

## Governance
Decision types separated: (A) deployment/solve permission — **not granted here, fresh review required**; (B) evidence acceptance — requested via new packet; (C) completion — **not claimed**. Next: guarded review publish (once, slot permitting) → on APPROVE deploy exact diffs → one P1_F11 solve. Master OPEN.
Evidence: `results/validation/case3_factorial_campaign/p1_final_runtime_v2/` + `final_runtime_v2/` (manifest C0FA67C6).
