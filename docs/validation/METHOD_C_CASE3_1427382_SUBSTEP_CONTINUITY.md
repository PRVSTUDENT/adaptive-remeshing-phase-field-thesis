# Case 3: bounded offline substep continuity investigation

Status: **third substep did not converge within the prescribed budget; path continuity and endpoint usability remain unresolved.** Master goal OPEN. No PBS jobs were submitted.

The user relayed an inner review JSON matching handoff `HND-METHODC-CASE3-1427382-DAMPED-20261210-001`, declaring APPROVE and specifying this bounded investigation. The original bridge transaction did not return an outer receipt: this manual relay is ID-matched but transport provenance remains unverified. It is not a validated bridge response and cannot authorize HPC work. The user directly requested the specified offline operation. The original pending transaction and its request are preserved.

Starting from the authenticated Step-1 Hold increment 1 committed nodal and Gauss-point state and its verified offline-equivalent displacement, the serial coupled solver used the same residual and Jacobian, at most 40 iterations per target and a finite strict-decrease backtracking search with alpha 1 through 1/256. Each converged step uses the preceding converged damage and history as its lower bound and history input. No single-step candidate or failed staggered trial was used as the starting state.

| Step | U2 (mm) | Result | Iterations | RF2 (kN) | Maximum damage increase | Connected-front advance (mm) |
|---|---:|---|---:|---:|---:|---:|
| 1 | 0.045236140991636376 | Converged; audit passed | 7 | 3.0402088373 | 0.03183245 | 0 |
| 2 | 0.045336140991636376 | Converged; audit passed | 13 | 3.0421298670 | 0.04545368 | 0.073423875 |
| 3 | 0.045436140991636376 | Iteration limit | 40 | not assessed | not assessed | not assessed |

The seven-residual checks passed at steps 1 and 2, and their minimum nodal damage changes were -1.73e-18 and -5.90e-16, respectively. Neither converged step crossed the predeclared >0.1 damage or >0.1 mm front flags. The trace at iteration 40 of step 3 has residual 1.1653163e-5; its accepted trial residual is 3.0056514e-9, still above the 1e-12 convergence criterion. It was not reclassified or used as a checkpoint. Steps 4 and 5 were not attempted. The endpoint comparison is unavailable because the target endpoint was not reached. This does not establish a discontinuity or prove a continuous or stable path.

The step 1 and 2 trapezoidal RP-work minus internal-energy changes are -1.96095e-6 and -3.01541e-6 kN mm. This estimate assumes RP work captures all external work channels; that remains unverified and no new acceptance limit is inferred. History is updated with the original GP maximum law; its readback uses the same implementation, not an independent constitutive model. The step states and complete trace are numerical evidence only, not production restart checkpoints.

Evidence: `results/validation/evidence_stage_n3_1427382_n3_early_r1_solve/continuity_1427382_five_substeps.json`, `continuity_1427382_step_01.npz`, `continuity_1427382_step_02.npz`, `scripts/validation/continuity_1427382_five_substeps.py`, and `results/figures/method_c_case3_n3_res/fig_1427382_continuity_comparison.png` with separate state images. Further independent scientific review is required before altering solver strategy or using an endpoint as a continuation checkpoint. Frozen UEL and production deck were untouched; cumulative PBS count remains 133.
