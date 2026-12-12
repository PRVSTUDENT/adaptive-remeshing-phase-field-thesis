# M2 Checkpoint-Validation Checklist (PREPARATION ONLY — not executed)

Model: muse-ember-1.1 (free), id meta/muse-ember-1.1:free.
States: CANDIDATE (solver converged in-memory) → VALIDATED_CHECKPOINT
(all items below pass) → PRODUCTION_RESTART_SUITABLE (separate Decision B/C).

1. Restart-from-checkpoint identity: reload state, recompute hashes of
   u/d/H arrays; require bit-identity with committed checkpoint hashes.
2. Identical-state repeat evaluations: 3× re-evaluation at same target;
   all R_combined ≤ 1e-10 (registered definitions), audit-time gate pass.
3. Donor/base hash verification: donor NPZ + base NPZ SHA-256 vs registry;
   9 immutable bindings re-verified (DIRECTLY_VERIFIED only if recomputed).
4. History readback: H15 floor preserved (committed H immutable), history
   monotonicity, no healing (min signed damage change ≥ tolerance), bounds.
5. Feasibility: phase bounds [0,1], trust/fixed constraints, MPC residuals.
6. Force/energy: RF2 + elastic/fracture/total energies recorded;
   external-work completeness labelled honestly (incomplete ≠ hidden).
7. Crack measures: tip/front geometry diff vs donor (propagation claim only
   on authenticated geometry change; else REPORTED_ONLY).
Distinguishing rule: experimental (1e-10) pass ≠ strict pass ≠ restart
suitability. Each promotion needs its own independent review.
