# Operation 023 — Evidence Recovery & Accounting Reconciliation (read-only)

**Review:** HND-METHODC-CASE3-023-RELEASE-20261211-001 — **INSUFFICIENT_EVIDENCE …
RECOVER_EXISTING_PHYSICAL_DIAGNOSTIC_EVIDENCE** (user-pasted, envelope-validated;
the duplicate guarded dispatch of the same request is reconciled separately —
one logical review, per the reviewer's duplicate disposition).
**Executor:** Command Code (Muse Ember 1.1 FREE). **New runs executed: 0.**
Master goal **OPEN**. No operation 024. Approve placeholder remains unbound.

## Discovery (per review N01, independently confirmed)

The M04 regression (`test_m04_real_diagnostic_entrypoint_with_mocks`) does **not**
mock the expensive numerical dependencies: it copies the eight real authenticated
inputs from `D:\Master thesis\methodc-local-97f8c363f\inputs_stageab_20261211_013`
into pytest's temp dir and executes the **real production diagnostic** with the
real `_assemble_monolithic`. The op023 accounting claim `physical_attempts=0` was
therefore incorrect. (My error in test design: I described it as "mocked".)

## Recovered evidence (preserved verbatim, hashes recomputed)

Preserved under `results/validation/evidence_stageab_20261211_023_recovery/`:

| Invocation | Pytest dir | Evidence JSON SHA-256 | Manifest SHA-256 | Status |
|---|---|---|---|---|
| 1 (dev) | pytest-336 | `70CD623FA5805213…B408B96` (1,284,710 B) | `B3DDDB0E…5C9F090` | JACOBIAN_VERIFICATION_INCONCLUSIVE |
| 3 (final) | pytest-338 | `41C4D9111BD7625F…FC91FC2` (1,284,712 B) | `ABA3B8EC…4889` | JACOBIAN_VERIFICATION_INCONCLUSIVE |

Both runs are numerically identical in every reported field (2-byte JSON size
difference only). Invocation 2 (pytest-337) staged inputs but its subprocess
launch failed (`WinError 6`, handle invalid) **before** producing output —
**zero** real executions from that invocation.

## Measured Stage A/B result (identical in both recovered runs)

- **Status:** `JACOBIAN_VERIFICATION_INCONCLUSIVE`; `stage_c_executed=False`.
- **Elapsed:** 33.03 s (inv1) / 29.58 s (inv3); assembly calls 78; preflight solves 2.
- **Stage A:** predecessor reproduction **PASS** (PHASE_PASS_PENDING_REASSEMBLY,
  28 iterations, identities match).
- **F02 confirmed:** Kdu nnz 201200 at H15 floor vs 0 at trial floor; residual
  equivalence inf = 0.0 (PASS).
- **Stage B coverage (nonzero):** `row_u:col_u` ✓, `row_u:col_d` ✓,
  `row_d:col_d` ✓, `row_lam:col_d` ✓ — **missing** `row_d:col_u` (Kdu),
  `row_d:col_lam` (multiplier identity), `row_lam:col_lam` (P_lambda).
- **Structural zeros:** `dP_du` ✓ (fd_zero_evidence, analytic 0.0 / fd 0.0 at
  h=1e-6); **`dRu_dlambda` ✗** (sparse_absent True but no fd_zero_evidence).
- **complete_fd_acceptance.pass = False**; `directional_fd_pass = False`;
  credited crossing failures `[]` (M02 fix verified on real data).
- Free-mech direction available; assembled Kdu product informative
  (max 2.92e-4 > 1e-9); both history and projection crossing controls present.
- History branches at x0: active_q 2291, active_t 326, switching 0/0.

**Interpretation (measured, not inferred):** the physical Jacobian is **not**
verified — three nonzero blocks and one structural zero lack accepted evidence
under the current direction set/h-ladder. No analytical-tangent error is
demonstrated; the missing Kdu coverage despite an informative assembled product
(2.9e-4) and the missing multiplier-identity coverage point at direction/step
acceptance on the real state, to be analyzed in the evidence review — **not**
by another speculative correction campaign.

## Reconciled execution accounting

- **Confirmed real physical-model diagnostic launches: 2** (invocations 1 and 3,
  identical bounded Stage A/B-only executions, 78 assemblies each, zero Stage C,
  zero Abaqus, zero PBS).
- Invocation 2: **0 launches** (subprocess handle failure before execution;
  inputs staged, no output produced).
- The op023 accounting record (`2026-12-11_operation_023_accounting.json`) is
  preserved **unchanged**; this record appends the correction transparently.
  Its `physical_attempts=0` claim is superseded by the count above.
- Cumulative PBS remains **138/142**. No reservation was consumed (the wrapper
  was never invoked for these runs; they ran as a direct python subprocess
  under pytest, outside the guarded execution path — a provenance defect in
  my test design, recorded here plainly).

## Next step proposed (owner decision required)

Submit the recovered evidence for independent scientific review of the measured
Stage A/B result (decision B in the owner's A/B/C taxonomy), distinguishing its
numerical validity from its execution-authorization provenance. No further
physical execution is proposed until that review and your explicit decision.
