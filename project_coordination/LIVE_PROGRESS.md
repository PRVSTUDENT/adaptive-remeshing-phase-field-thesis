# Live progress — Method C (last updated 2026-12-11 ~19:1x UTC+01:00)

- **Current state:** one physical Stage A/B diagnostic EXECUTED (owner-authorized Option B route);
  result JACOBIAN_VERIFICATION_INCONCLUSIVE (not a PASS). Stage C NOT authorized.
- **Current process / ownership:** claude (sole coordinator + writer); Aider = read-only auditor
  (Stage C math); ChatGPT = independent reviewer.
- **Physical result (18.07 s, 50 assembly calls, 0 Newton iterations):**
  - Stage A predecessor reproduction PASS (28 iterations, donor mechanical equilibrated).
  - F02 CONFIRMED on the physical model: Kdu nnz = 201200 with immutable H15 floor vs 0 with trial
    history; residual equivalence exact (0.0).
  - Directional finite-difference verification INCONCLUSIVE (all directions one-sided / branch-unstable;
    smooth central errors 1e-12..1e-6, one-sided errors ~18%-100%). Consistent with the known
    branch-crossing artifact, not an analytical defect.
- **Authorization provenance:** OWNER_AUTHORIZED_WITH_INDEPENDENT_SCIENTIFIC_REVIEW (Option B) —
  owner authorization + archived independent APPROVE (HND-...-FINAL-RELEASE-20261211-001) + exact
  immutable-package hashes. NOT cryptographically authenticated. Dispatcher unchanged.
- **Evidence published:** results/validation/stageab_20261211_013/ (full numerical audit +
  terminal_evidence). 8 immutable inputs authenticated before/after; inputs unchanged.
- **Next action:** publish the physical result for immediate independent scientific review; then a
  corrected Stage B derivative-verification criterion (branch-preserving directions + exact
  piecewise-projection directional derivative) as a separate reviewed operation. Do NOT execute
  Stage C (no Stage A/B PASS).
- **Actual numerical results:** first physical Jacobian evidence obtained (inconclusive on the
  branch-crossing FD gate); cumulative PBS preserved 138/142; increment-16 coupled equilibrium /
  forward propagation NOT_ESTABLISHED.
