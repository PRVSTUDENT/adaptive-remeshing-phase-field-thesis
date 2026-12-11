# Physical Stage A/B result review closeout — 2026-12-11

- **Review:** HND-METHODC-CASE3-STAGEAB-RESULT-20261211-001
- **Decision:** APPROVE / action DIAGNOSE / master goal OPEN
- **Approval scope:** ACCEPT_PHYSICAL_BOUNDED_NEGATIVE_RESULT_AND_APPROVE_TARGETED_DERIVATIVE_VERIFICATION_CORRECTION
- **Reviewed commit:** 20ddd98d6a1f80d16782d0d877677a4c2eafbd2a

## Accepted physical findings (independently recomputed)

- Stage A predecessor reproduction: PASS_ACCEPTED (28 phase iterations; projection 9.827e-13,
  stationarity 8.25e-18, both below the 1e-12 diagnostic threshold).
- History-floor correction (F02): CONFIRMED structural + residual effect on the physical model
  (Kdu 201200 stored entries, positive absolute-entry sum with immutable H15 floor vs 0 with trial
  floor; residual equivalence inf = 0.0).
- Stage B Jacobian verification: INCONCLUSIVE. All 42 direction-step records are branch-unstable
  (one-sided); no central-difference record; no compatible positive mechanical direction was
  constructed; nonzero block coverage incomplete.

## Review findings (corrective)

- N01 F02 physical history-floor correction: ACCEPTED.
- N02 report correction: describe small errors as "particular smooth residual block products within
  globally branch-unstable one-sided tests", not "authenticated central-difference directions".
- N03 partial smooth-block evidence: supportive, not fully qualified.
- N04 Kdu finite-step history branch crossing: leading explanation, not final proof.
- N05 projection_directional_derivative already exists in source; the gap is informative direction
  construction, not adding the exact formula.
- N06 existing two-h one-sided acceptance is supported; the actual failure is no positive
  perturbation with plus_matches_selected_branches=true.
- N07 Kdd_plus_I label correction (nonblocking).

## Next operation (authorized as bounded preparation, NOT physical execution)

**METHOD-C-CASE3-BRANCH-AWARE-PHYSICAL-JACOBIAN-20261211-015** — targeted Stage B verification
correction only: margin-aware direction construction, branch-specific verification, derivative-
evidence recording, negative controls. Permitted scope: Stage B verification portion of the
diagnostic + verification helpers + directly relevant synthetic tests + operation records.
Prohibited: physical residual/analytical Jacobian assembly changes, UEL changes, Stage C enablement,
threshold relaxation. Limits: 1 implementation batch, 1 synthetic suite (<=180 s), 0 physical
during preparation.

Critical: the operation-013/014 Option B owner authorization is operation-specific and does NOT
transfer to operation 015. A fresh applicable owner authorization (or a genuinely authenticated
dispatcher route) and a new unique attempt identity are required before the physical follow-up.
No signature fabrication, no reservation reuse.

The reviewer supplied a full mathematical specification (residual convention, history/projection
directional derivatives, direction-construction strategy, blockwise verification, negative
controls) for operation 015.

Cumulative PBS 138/142 preserved. Master goal OPEN.
