# Case 3 Factorial Campaign — Summary (zero-PBS authoring)

**Status:** All five records in this directory are proposals/designs. **0 PBS submitted, 0 solves
run** by this authoring operation. Nothing below is executed; master goal status: **OPEN**.

Companion files: `C3_COMMITTED_HISTORY_PROVENANCE.json` · `C3_C22_CAUSAL_ISOLATION.json` ·
`C3_FACTORIAL_EXECUTION_PROPOSAL.json` · `C3_REFERENCE_B_RIKS_PROPOSAL.json` (this summary).
Inputs read first: `F0_EVIDENCE_INVENTORY.json`, `C3_FACTORIAL_DESIGN.json`,
`C3_TRANSFER_OPERATOR_COMPARISON.json`, `C3_FACTORIAL_RESULTS.csv` (this dir);
`results/validation/case3_sync_20261214/HISTORY_PROVENANCE_AND_HEALING_ISOLATION.json`;
`.../tables/C3_IRREVERSIBILITY_AUDIT.json`, `.../tables/C3_HPC_LOCAL_MATCHED_U.json`.

## 1. Design (offline 2×2, already executed zero-solve)

Factors: **A** mesh (A0 same-mesh identity / A1 changed-mesh) × **B** GP-history operator
(B0 existing convex-clamp / B1 conservative parent-max). Nodal u/d transfer held constant
across B by design (so EB for u/d is structurally 0 — any nonzero signals leakage).
Contrasts EA/EB/EAB are **descriptive effect sizes of one unreplicated cell each — no
inference, no p-values**. Two arms: manufactured analytic fields (exact truth) and archived
C21 fields (reconstruction-sensitivity only, see §3). Coverage 100% in every cell.

## 2. F1 contrasts — headline numbers (from `C3_FACTORIAL_RESULTS.csv`)

Manufactured arm (exact truth, l0=0.285 mm):

| metric | Y00 A0B0 | Y01 A0B1 | Y10 A1B0 | Y11 A1B1 | EA | EB | EAB |
|---|---|---|---|---|---|---|---|
| u_err_max | 1.6e-14 | 1.6e-14 | 0.01823 | 0.01823 | **+0.01823** | 0 | 0 |
| min_dd healing depth | −1e-12 | −1e-12 | **−0.9590** | −0.9590 | **−0.9590** | 0 | 0 |
| area-wtd healing | ~0 | ~0 | 0.00109 | 0.00109 | +0.00109 | 0 | 0 |
| H_max_reduction | ~0 | 0.0 | 4.1438 | 3.3356 | +3.7397 | −0.4041 | −0.4041 |
| H_overshoot_max | ~0 | 3.8414 | 1.7940 | 4.0140 | +0.9833 | +3.0307 | −0.8108 |
| H_err_l2 | ~0 | 0.1156 | 0.0675 | 0.1938 | +0.0729 | +0.1209 | +0.0053 |
| frac-energy-proxy Δ | ~0 | ~0 | −0.01845 (−27.7%) | −27.7% | −0.01845 | 0 | 0 |

Readout: **mesh factor A drives all nodal healing** (worst node −0.96 localized to a genuine
coarse-mesh resolution hole at x≈29–32 mm on C0; area-weighted healing only 0.0011). **B1
parent-max cuts history loss modestly on changed mesh (4.14→3.34) but does not eliminate it,
and buys it with overshoot (1.79→4.01) and worse H_err_l2 (0.068→0.194)** — on A0 its
deviation is pure designed bias (reduction 0, overshoot 3.84). No free lunch operator exists
in this pair.

Archived arm: B0/B1/variant coincide **exactly** (donor = element-mean-replicated piecewise-
constant field → all H metrics identically 0; degenerate by construction). Non-degenerate
gradient-restored sensitivity (A1): B0 H_max_reduction 18.35 / H_err_l2 0.656 vs B1 0.0 /
overshoot 294.97 / H_err_l2 3.918. Archived d_max = 1.00127 with 149 (A0) / 102 (A1) nodes
outside [0,1] — stored-field overshoot, unclipped by design.

## 3. F0 identities & LPF reconciliation

- **Prospective C02** (1428628, deck `d524f2bf…`, 8359 el): Step-2 terminal **inc483**,
  u2=0.070009395, RF2=3.0287353; **C03** (1428658, deck `f564f4a3…`, 10287 el): **inc444**,
  u2=0.080010965, RF2=2.665843. Historical HPC C2/C3 share the terminal points but are
  **distinct jobs/ODBs** — never interchange donor files/frame counts (hist. C2: 98 frames).
- **C21 donor** (1425070): Step-2-Advance **inc7 frame i=2, fv=0.0435625**, u2=0.27179256,
  RF2=0.457378. **C22 receiver** (same mesh bitwise): Hold RF2=0.036443 (**−92.03% FAIL**),
  Advance RF2=0.001665. Gate ±5% unchanged throughout.
- **LPF:** both readings correct, different quantities — **1.00** = deck-specified maximum /
  `.sta` TIME/LPF terminal row; **1.001 (printed)** = converged CURRENT LPF at the terminal
  increment (`.dat`/`.msg`: “exceeds maximum → step ends at this increment”). Receipts quoting
  “LPF=1.00” are `.sta`-reading shorthand. Exact value beyond 1.001 is **not available**.
  FrameValue/step-time (17.08 / 18.24 / 0.04356) is arc length — **never quote as LPF**
  (the C04 record’s “step_time_LPF 18.24” is a mislabel).
- UEL pin everywhere: **`CE8D5EDC…`** (290 copy ≡ prospective_prep copy, hash-verified).
  Inc1 re-pinning (L248–262, no once-only guard) + tri SVARS7 dual-meaning are the standing
  mechanism facts; SOLUTION-init decks carry 1× `TYPE=SOLUTION`, 0× `DISPLACEMENT`.

## 4. Provenance verdict (why the archived arm is sensitivity-only)

**No authentic committed-history export exists in the 290/CE8D lineage** for C02/C03/C21/C22:
`SV_H_COMMITTED` lives only in UEL COMMON and is never written out; every `h_gp` is SDV2
trial at the last frame relabelled at assembly (trial≡committed only by converged-frame
assumption). No authentic nodal DOF3 either (dim-2 U; `d_nodal` = GP-mean reconstruction).
Only authentic channel in repo: the **304/312** `LOP2_COMMIT` snapshot dump — different UEL
family, no C22 donor. Element-mean references: C21 `dmean` authentic-as-stored, parity_A
(element-mean) force err 6.5e-06% PASS vs parity_B (reconstructed nodal) **+127.95% FAIL**.
Future fix = isolated diagnostic-UEL dump variant (304 pattern), production CE8D untouched
— proposal only, in `C3_COMMITTED_HISTORY_PROVENANCE.json`.

## 5. Ranked proposals (all PROPOSED_NOT_AUTHORIZED; fresh Decision A each)

Execution detail: `C3_FACTORIAL_EXECUTION_PROPOSAL.json` (max 4 solves + FREF separate;
1 CPU, ≤16 GB, ≤2 h, `entry_imfdfkmq`, serial, datacheck-mandatory, via
`scripts/hpc/Invoke-Mode1Execution.ps1`). Causal design/criteria: `C3_C22_CAUSAL_ISOLATION.json`.

| rank | op | cell | one-line hypothesis |
|---|---|---|---|
| — (separate) | **FREF_R1** replay-continuation | uninterrupted control | Past-inc7 snap ⇒ physical; smooth advance ⇒ restart artifact. Authentic restart **blocked** (no restart artefacts; CE8D ignores LRESTART) — R1 replay+declared control change, parity-gated |
| 1 | **P1** changed-mesh parent-max | F11 A1B1 | B1 rescues hold gate at severance state on remesh |
| 2 | **P2** same-mesh parent-max | F01 A0B1 | Splits SOLUTION-value vs interpolation effects vs consumed F00 |
| 3 | **P3** changed-mesh existing | F10 A1B0 | Completes 2×2 at C22 (expected fail; interaction quantification) |
| 4 | **P4** same-mesh element-mean-d (only if P2 fails) | representation factor | GP-mean nodal-d reconstruction is the destroying factor |
| — (separate file) | **B-RIKS** 45,009-el reference | fixed-mesh control | RIKS-only change on deck `DDDC337F…` (UEL pinned CE8D as stated factor) tests 0.056 mm stall: control artefact vs fixed-mesh limit |

Eliminated as unnecessary: identity A0 solves (exact offline), archived-arm operator solves
(degenerate), reruns of historical C22 / V1–V3 (consumed — F00 reused as evidence), and any
C02/C03 reuse for C22 cells (strict donor/mesh/UEL/controls/state identity fails).

## 6. Evidence classifications

| claim class | examples |
|---|---|
| **DIRECTLY_VERIFIED** | F0 hashes/sta/dat/msg line identities; C21≡C22 mesh bitwise; SDV2≡SDV16 means; TERM_FIRST≡INIT_LAST; offline factorial metrics; CE8D absence of committed export/restart (source read, 907 lines); B-deck hash/cards + 72-row CSV tail |
| **REPORTED_ONLY** (cited, not re-derived here) | Remote-hash equalities for C21/C22 ODBs; C02/C03 prospective ODB sizes (385 MB remote); F1859 exit codes/walltimes (ledger+report); V1/V2/V3 outcomes (parallel-investigation records); 304 hpc_controller gate behaviour |
| **INFERRED** | trial≡committed at converged terminal frames (f32-assumption); “mesh hole caused worst-node healing” locality (host-inspected but single realisation); B-RIKS RIKS-traversal expectation; FREF_R1 replay determinism (DET precedent at C02 only) |
| **MISSING** | committed H export (all 290 donors); authentic nodal DOF3; GP-level SDV in NPZs; E906/EEDC/177A donor files locally; prospective ODBs locally; exact LPF >1.001 precision; C21 restart set; C22 standalone GP arrays (F0); F1859 raw sta/msg/dat |

## 7. Master statement

**Master goal: OPEN.** This campaign authoring consumed 0 PBS, built 0 decks, ran 0 solves.
Factorial offline results, provenance verdict, and ranked proposals above **request** fresh
Decision A envelopes (execution proposal + FREF_R1 separate + B-RIKS separate) — they do not
grant them, and no outcome language herein implies Decision B or C. Thresholds (±5% hold
gate) unchanged. Production UEL `CE8D5EDC…` untouched.
