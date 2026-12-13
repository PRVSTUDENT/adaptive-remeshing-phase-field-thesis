# Session 2026-12-13 command-code — Cross-Benchmark Convergence Investigation (kickoff)

- Plan: `~/.commandcode/plans/cross-benchmark-convergence-investigation.md` (approved). HEAD `6018897b0`. PAD loop parked; ChatGPT REJECT/WAIT defect register (PAD-B7/STATE/DECISION) preserved uncorrected per zero-budget instruction. OP053/B7 frozen/blocked. Master OPEN 138 recorded. **0 PBS.**

## Case 1 lineage verified (F1758)
Deck `C188E955…61A07AF` (56,043 lines): UEL props 0.0075/0.0027/210/0.3/1e-7 (13960), frozen UEL `CE8D5EDC…ACDD6` in dir, N_BOTTOM 51 / N_TOP 51 / N_PIN {11} / N_RP {999999}, 51 `*EQUATION` rigid-top ties, Step-1 dt .02→U2 .005, Step-2 dt .0001/min1e-8→.010, S+SDV @FREQ1 both steps. Donor frame rule: Step-2 ~50% pre-severance (exact frame frozen post-solve). No NSET wrap loss in this deck (counts verified by wrapped-card parser).

## Adapter (constants only)
`scripts/crossbench/crossbench_adapter.py`: generic CPE parser, `CASE_PROPS`, single-DOF `BC_MAP` vs Case-3 contrast, RP-excluded condensation (top-U2 prescribed), GP shapes (nq,4)/(nt,), threshold triple (strict</experimental</production separate, NaN fail-closed). Kernel untouched.

## Manifests + authorization pack
- `320_crossbench_case1/CASE1_DONOR_MANIFEST.json` (new bounded solve; fallback F1769 recovery only)
- `321_crossbench_case2/CASE2_DONOR_MANIFEST.json` (F1735 inc201 transfer; GP-wise H required; full deck hash TO_RECOMPUTE)
- `322_crossbench_case4/CASE4_DONOR_MANIFEST.json` (coarse F1726 first; adapted deferred; UEL lineage warning)
- `operation_definitions/crossbench_convergence_v1.json` (exact allowances, naming clause, expiry/prohibitions, B7-precondition). Status: AWAITING owner signature + Decision-A review. **No PBS authorized yet.**

## Tests
`tests/unit/test_crossbench_adapter.py` 10/10 (real F1758 parse, props match Case1-not-Case3/4, RP condensation, thresholds, determinism, manifests). Regression: master-loop suites still green (see closeout run).

## Next (owner)
Sign allowance pack (confirm PBS cap treatment B0758A7F vs 138/142 recording) → B7 O1/O2 closure → PAD Decision-A dispatch (exactly one) → Case 1 donor solve. Case 2 transfer can proceed offline in parallel under 0-PBS line once signed.
