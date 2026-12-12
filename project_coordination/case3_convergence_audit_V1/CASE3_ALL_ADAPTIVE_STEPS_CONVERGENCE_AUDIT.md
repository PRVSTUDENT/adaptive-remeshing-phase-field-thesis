# Case 3 — All Adaptive Steps Convergence Audit V1

Task: `METHOD_C_CASE3_ALL_ADAPTIVE_STEPS_CONVERGENCE_AUDIT_V1` (owner-directed, read-only).
Executor: Command Code (Muse Ember 1.1). Date: 12 December 2026.
Scope honored: evidence collection and analysis only — zero new Abaqus jobs,
zero PBS, zero qualification invocations, zero solver/tolerance changes,
zero protected-file modifications during this audit.

## 0. Repository / execution reconciliation

- HEAD at audit start: `b461fa0cd` (branch `agy/gap-f1640-10-r1-implementation`),
  identical to `origin/agy/gap-f1640-10-r1-implementation`.
- **RELEASE9 status: NOT executed.** Decision A for RELEASE9 half-increment
  (U2=0.04630080946092959) is conditionally APPROVED (validated response in
  `project_coordination/bridge_thesis_review/`), but its mandatory prerequisites
  (publish full RELEASE8 evidence, change `EXP_FORWARD_TARGET`, fresh owner
  authorization, identity binding) were **not** completed; zero RELEASE9
  physical attempts have run. This audit does not authorize them.
- No live solver/pytest/Abaqus process and no pending bridge transaction were
  observed at audit start (bridge idle). The pre-existing `ACTIVE_SESSION.json`
  claim (watchdog session 41e0ab7a) was superseded for this audit only; its
  work is committed (`b461fa0cd`); nothing was interrupted.
- Accounting: PBS cumulative **138/142** unchanged; master goal
  `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN**.

## 1. Adaptive-step inventory (what actually exists)

There is exactly **one genuine remesh/transfer lineage** in the local
diagnostic lane, plus the fixed-mesh production lineage that produced its donor:

| Step | Lineage | Donor → target |
|---|---|---|
| S0 | Fixed-mesh Abaqus incremental production (jobs 1427495 DC → 1427503 SOLVE → 1427563/1427567 DC → 1427568 SOLVE) | Hold/Step2/Step3 increments; donor = Step3 inc15 @ U2=0.04625080946092959, inc16 failed |
| S1 | State transfer donor → adapted receiver mesh; Stage-A/B Jacobian lane (ops 013, 025, 027, 029, 030) | same donor state onto receiver mesh |
| S2 | Coupled-Newton diagnostic campaign on receiver mesh (ops 034, 037, 038, 040, 042, 047, 048, 049, 050, 051, 052, 053) | historical micro-target 0.04625080951092959 → forward 0.04635080946092959 |
| S2-R9 | RELEASE9 half-increment (conditionally approved, not run) | forward 0.04630080946092959 |
| S3+ | Next F1852 remesh → transfer → re-equilibrate → advance (cycles 2..n) | — (never attempted; no accepted forward checkpoint) |

Solver-development releases R1–R8 of op053 are **sub-attempts within S2**, not
new adaptive steps (same mesh, same targets; only direction-generation logic
changed). Historical Method-A mesh-generation exercises (packages 228–313)
produced meshes/demonstrations but no coupled forward-equilibrium checkpoint
chain and are inventoried as NO_EVIDENCE for Stages C/D in this audit's frame.

## 2. Stage-by-stage determination

### Stage A — Donor equilibrium: PASS (S0)
27 UEL-committed states; seven-residual reconstruction passes (largest free
mechanical residual 5.06e-11 kN); irreversibility min step change −3.12e-11
(above −1e-7); 18/18 rollback pairs pass; history recording law ≤3.55e-14.
Qualification: reconstruction uses the project's own constitutive
implementation (not independent constitutive validation).

### Stage B — State transfer: PARTIAL→PASS (S1/S2)
Donor fields transferred to the adapted receiver mesh with bounds preserved
(no healing beyond roundoff-scale signed changes in terminal audits:
damage min change 0.0, max +1.88e-12; history vs H15 min 0.0, max 1.49e-07
in RELEASE8 record). Stage-A/B Jacobian verification was inconclusive in
early attempts (013/025/027) and reached PASS_PENDING_REVIEW (030) after the
consistent-history (H15-floor) correction. No separate transfer-error budget
(force/energy jumps attributable solely to mapping) is recorded as a clean
stage-gate in the available artifacts → PARTIAL.

### Stage C — Fixed-load re-equilibration: PARTIAL (historical PASS, strict FAIL)
At the historical micro-target (donor + 5e-11 mm), experimental equilibrium
(1e-10 classification, physical audit PASS, 3× repeatability) was reproduced
in ops 048–053 (terminal status `HISTORICAL_TARGET_PHYSICAL_AUDIT_PASS`).
Strict 1e-12 was **not** met. This is fixed-load re-equilibration success at
experimental tolerance only — it must not be relabeled strict convergence.

### Stage D — Forward loading: FAIL (all sub-attempts)
Forward +1e-4 mm was never accepted:
- op034/037: FAIL_FEASIBLE_NEWTON_DIRECTION
- op042: FAIL_BACKTRACKING
- op047: FAIL_IDENTITY_MISMATCH (no numerics)
- op050: BACKTRACKING_EXHAUSTED
- op051: SHARED_OUTER_NATURAL_EXHAUSTION (100 accepted, combined 1.94e-6 → 1.39e-6 pre-correction)
- op052: 2 accepted corrections then selected-model ascent validation stop (1.31e-6)
- op053 RELEASE8: SHARED_OUTER_NATURAL_EXHAUSTION (100 accepted: 24 primary + 76 Cauchy;
  combined 1.94e-6 → 8.14e-7 pre-correction; last blocks mech 9.69e-8 /
  phase 8.13e-7 / projection 8.14e-7 — ~4 orders above the 1e-10 gate)
Fixed-mesh Abaqus forward (S0 inc16) also failed (minimum increment). No
accepted forward checkpoint, no authenticated crack propagation beyond the
donor front on the receiver mesh.

### Stage E — Next adaptive remeshing: NOT TESTED
No valid F1852 driver state exists downstream of an accepted forward result.
The S0 chronological F1852 evaluation found no C1/C2/C3 trigger at the donor
(corrected C2 max h_eq/l0 = 0.3925 < 0.50; C3 new marks 10 ≤ 25; original
769-ID halo MISSING). Method-A meshes exist historically, but no
F1852-driven remesh→transfer→re-equilibrate→advance cycle has completed.

## 3. Quantitative summary (genuine traces; see METRICS.json for full series)

| Operation | Terminal status | Assemblies | Elapsed s | Forward combined (pre-corr) | Fallback |
|---|---|---|---|---|---|
| op042 | FAIL_BACKTRACKING | 123 | 65.0 | — | 0 |
| op050 | HISTORICAL PASS / fwd BACKTRACKING_EXHAUSTED | 134 | 66.0 | — | 0 |
| op051 | HISTORICAL PASS / fwd SHARED_OUTER_NATURAL_EXHAUSTION | 433 | 215.5 | 1.94e-6 → 1.39e-6 | 0 |
| op052 | HISTORICAL PASS / fwd descent-validation stop | 140 | 73.6 | 1.94e-6 → 1.48e-6 (recorded) | 0 (scaling only) |
| op053 R8 | HISTORICAL PASS / fwd SHARED_OUTER_NATURAL_EXHAUSTION | 433 | 464.7 | 1.94e-6 → 8.14e-7 | 76/100 |

Figures: `figures/fig_combined_residual_vs_iteration.png`,
`fig_alpha_vs_iteration_op053.png`, `fig_cost_and_reduction.png`
(pre-correction series only; post-correction terminal residuals were not
recorded in the available artifacts and are marked MISSING, never interpolated).

## 4. Final scientific determination

- **Adaptive remeshing steps attempted:** 1 genuine lineage (S0→S1→S2);
  S3+ never attempted. (12+ diagnostic sub-attempts within S2.)
- **Valid fixed-load coupled equilibrium:** historical experimental state —
  PASS at 1e-10 classification with physical audit (ops 048–053); strict PASS: none.
- **Meaningful forward coupled equilibrium:** **0**.
- **Valid continuation checkpoints (accepted forward states):** **0**.
- **Local or systematic?** Systematic for forward loading on this lineage:
  every forward attempt fails (fixed-mesh Abaqus inc16 and all local-diagnostic
  variants), while fixed-load historical equilibrium succeeds. The earliest
  unresolved blocker is therefore **Stage D forward coupled convergence**,
  dominated by the phase-stationarity/projection plateau (~8e-7).
- **Strongest next operation:** the already conditionally-approved RELEASE9
  single half-increment (5e-5 mm) experiment — but only after its mandatory
  prerequisites (evidence publication, target scalar, fresh owner auth,
  bindings) are completed under owner control. See NEXT_OPERATION_PLAN.json.
  This audit authorizes none of it.
- **Remaining for Method C completion:** accepted forward equilibrium →
  validated continuation checkpoint → genuine crack propagation → F1852-driven
  remesh → transfer → fixed-load re-equilibration → repeat to registered endpoint.

Master goal remains **OPEN**.
