# Case 3 Convergence — Root-Cause Analysis (evidence-separated)

Question set §7 of the audit task, answered from archived artifacts only.
Labels: **VERIFIED** (directly in evidence) vs **HYPOTHESIS** (requires experiment).

1. **Transferred fields initially inconsistent with equilibrium?**
   PARTIALLY VERIFIED. Donor seven-residuals pass on the donor mesh; after
   transfer the historical micro-target needs coupled iterations to re-equilibrate
   (it does, at experimental tolerance). No clean mapping-only force/energy jump
   budget exists → magnitude attributable to transfer alone is MISSING.

2. **Mechanical converges while phase stationarity unresolved?**
   VERIFIED (forward). Mechanical predictor reaches ~6.7e-15 in 2 iterations,
   yet coupled iterations retain mech ~9.7e-8 with phase ~8.13e-7 /
   projection ~8.14e-7 (RELEASE8 last pre-correction blocks). Predictor
   equilibrium ≠ coupled equilibrium.

3. **Projection residual systematically dominates?**
   VERIFIED. In every forward trace with block data, projection_inf is the
   combined-inf argmax and stalls near 8.1e-7 (op053 last-20 behavior);
   combined reduction (~58%) tracks the projection plateau, not mechanics.

4. **Changing active sets cause stagnation?**
   HYPOTHESIS (consistent, unproven). Alpha alternation (~1.0 / 1e-4..1e-6)
   and 76% Cauchy fallback dependence are consistent with active-set churn,
   but no per-iteration active-set cardinality series is archived → MISSING.

5. **History activation produces nonsmooth coupling?**
   VERIFIED as a mechanism, PARTIAL as root cause. The Kdu suppression defect
   (trial-history floor hiding the active-branch derivative) demonstrably
   broke earlier tangents; the H15-floor correction restored historical
   convergence. Residual forward plateau persists after the fix, so history
   nonsmoothness alone does not explain Stage D.

6. **Jacobian conditioning deteriorates after remeshing?**
   HYPOTHESIS. Column scaling (op052) improved initial reduction (32.3% in
   2 steps vs op051 28.6% in 100) but no condition-number series across meshes
   is archived → MISSING.

7. **Repeated reliance on Cauchy fallback?**
   VERIFIED (op053): 76/100 forward directions are Cauchy fallback; without it
   (op052) the run stops at iteration 3 on selected-model ascent (+8.79e-12).
   The safeguard converts early termination into slow progress; it does not
   restore fast coupled convergence.

8. **Stall near a characteristic threshold?**
   VERIFIED descriptively: combined inf crawls 1.94e-6 → 8.14e-7 over 100
   accepted corrections with merit creeping ~1e-13/iter in the tail — a
   plateau ~4 orders above the 1e-10 experimental gate, not a tolerance-threshold artifact.

9. **Smaller increments help?**
   UNTESTED (the RELEASE9 question). Fixed-load success at +5e-11 mm does not
   extrapolate to +5e-5 mm. This is precisely the approved-but-unrun experiment.

10. **Same problem without remeshing?**
    VERIFIED YES. Fixed-mesh Abaqus production failed forward inc16
    (minimum-increment convergence failure, Exit 1) on the donor mesh itself.
    The forward-convergence difficulty is therefore **not introduced by
    transfer**; transfer/re-equilibration at fixed load works (experimental
    tolerance), forward loading does not — on either mesh.

11. **Correlation with density / crack evolution / damage gradients?**
    HYPOTHESIS / MISSING. Single lineage, single donor state: no variation
    across densities or front positions exists to correlate against.

## Synthesis

- **Earliest unresolved blocker:** Stage D forward coupled equilibrium
  (phase/projection plateau), present with and without remeshing.
- **Introduced by transfer?** No (Q10). Transfer is not the blocker.
- **Introduced by re-equilibration?** No — fixed-load historical equilibrium
  is achieved (experimental tolerance).
- **Systematic vs local:** systematic across all forward attempts on this
  lineage (7 distinct solver generations + fixed-mesh Abaqus), while
  fixed-load convergence is repeatable. One lineage only — generalization
  beyond this donor/mesh pair remains unproven.
