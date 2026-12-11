# Method C — Physical Case 3 Stage A/B diagnostic result (2026-12-11)

- **Operation:** method_c_case3_local_stageab_20261211_001
- **Authorization provenance:** OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW (Option B)
  — explicit project-owner authorization + archived independent scientific APPROVE
  (HND-METHODC-CASE3-PHYSICAL-STAGEAB-FINAL-RELEASE-20261211-001) + exact immutable-package
  hash verification. NOT cryptographically authenticated review.
- **Numerical source commit:** 97f8c363f0bed43d945a3bc27007fbf1c42eaa3c
- **Release manifest SHA-256:** 3F158317752CD2A930E3165DD28457E2F82385BF54E803C3A1C1F0593B6B1820

## Terminal scientific status

**JACOBIAN_VERIFICATION_INCONCLUSIVE** (not a PASS). Stage C coupled Newton was NOT executed
(0 Newton iterations, 0 linear solves, 50 residual/Jacobian assembly calls, 18.07 s wall).

## What the physical diagnostic established

1. **Stage A — predecessor reproduction PASS.** The fixed-quadratic phase preflight reproduced the
   accepted 28-iteration result; the donor mechanical state was equilibrated.
2. **F02 fix CONFIRMED on the physical model.** The consistent coupled tangent built with the
   immutable increment-15 committed history H15 as the floor:
   - `kdu_nnz(H15 floor) = 201200` nonzeros (the displacement-derivative block Kdu is correctly
     assembled), versus `kdu_nnz(trial-history floor) = 0` (the predecessor suppression).
   - Residual equivalence H15-floor vs explicit trial history = `0.0` exactly (pass).
3. **Directional finite-difference verification INCONCLUSIVE.** `directional_fd_pass = false`,
   `coverage_complete = false`, `negative_controls_authenticated = []`, `directional_fd_inconclusive
   = true`. All evaluated directions are one-sided (branch-unstable).

## Interpretation: branch-crossing artifact, not an analytical defect

Every one of the 42 recorded direction-step evaluations is marked branch-unstable (one-sided);
no central-difference evaluation was recorded. Within these globally branch-unstable one-sided
tests, particular smooth residual block products agree closely with finite differences
(representative relative errors `1e-12 … 1e-6`, e.g. Kuu `1.7e-9`, Kud `2.1e-6`, Kdd `1.3e-9`,
multiplier identity `8.4e-14` at h=1e-5). These support the correctness of the indicated smooth
block products but do not authenticate the complete selected generalized Jacobian. The one-sided
(branch-unstable) directions that cross a piecewise projection or history branch show large
relative errors (`~18.6%` for the Kdu negative-control direction across h=1e-2..1e-8; `~100%` for
the projection P_d rows), consistent with a finite-step branch crossing — the one-sided finite
difference is not the analytic directional derivative of the nonsmooth projection law.

This reproduces the previously identified verification-design limitation and is consistent with the
earlier independent source inspection finding that the Kdu/P_d one-sided errors are a branch-crossing
artifact, not proof of analytic incorrectness. Note: the block previously labeled Kdd_plus_I is the
phase-stationarity derivative with respect to damage (Kdd); the multiplier identity is a separate
block.

## Evidence

- `results/validation/stageab_20261211_013/increment16_1427568_consistent_coupled_newton_r3.json`
  (full numerical audit: input authentication, preflight, jacobian_verification, directional_fd).
- `results/validation/stageab_20261211_013/increment16_1427568_consistent_coupled_newton_r3_manifest.json`
- `results/validation/stageab_20261211_013/terminal_evidence.json` (wrapper terminal record).

All 8 immutable inputs were authenticated before and after (all match, `inputs_unchanged = true`,
`immutable_inputs_unchanged_final = true`). Process exited 0, no timeout, no containment failure.
Cumulative PBS preserved 138/142; zero Stage C, zero Abaqus, zero PBS.

## Next step (requires separate review)

Stage A/B did NOT pass, so Stage C is NOT authorized. The next scientific action is a corrected
Stage B derivative-verification criterion: branch-preserving directions with direction-consistent
history derivatives, and the exact directional derivative of the piecewise projection law for P_d,
preserving the genuine branch-crossing negative controls. This is a distinct reviewed numerical
operation, not an automatic retry of this attempt.
