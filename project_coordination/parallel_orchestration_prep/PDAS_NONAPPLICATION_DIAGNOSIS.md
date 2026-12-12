# _r10f PDAS Non-Application Diagnosis (offline, read-only)

Model: muse-ember-1.1 (free), id meta/muse-ember-1.1:free.
Source: archived _r10f diagnostic JSON trace (100 forward iterations) +
helper code path. Zero new solves.

## Classification (DIRECTLY_VERIFIED from trace diagnostics)
- Iter 0: PDAS_INCONSISTENT (active 5283, corrections 20 exhausted, consistent=False)
- Iters 1–99: PDAS_INFEASIBLE (consistent=True, feasible_trial=False;
  active counts 745 → 1084)
- Applied: 0/100. Safeguard sources: PRIMARY 33, CAUCHY_FALLBACK 67.

## Mechanism (DIRECTLY_VERIFIED code path)
trust_region_step computes PDAS candidate, then applies it ONLY if
finite AND exact-switch-consistent AND feasible trial damage; otherwise
keeps the TRF primary (p unchanged) and records applied=False. The
downstream Cauchy safeguard then operates on the TRF primary as in
RELEASE9 — hence bit-identical forward signature (433 assemblies,
67 Cauchy, same last blocks). Synthetic qualification fixtures cannot
detect this because their PDAS candidates are feasible by construction.

## Root-cause statement
PDAS reduced directions on the physical state are branch-consistent
(after correction loop) but trial-infeasible in 99/100 iterations:
prescribed/inactive damage increments drive d+dd outside [lower,upper].
Why infeasible (masking vs scaling vs predictor state) = MISSING —
requires instrumented offline replay on archived states, not a blind
physical retry. Feasibility handling (projection/clipping of dd with
re-solve, or trust-region bound enforcement inside PDAS) is the
candidate correction — SUBJECT TO REVIEW, not implemented here.

## Ranked alternatives (prepared only, none executed)
1. PDAS feasibility correction: bound-constrained reduced solve
   (clip dd to feasible box + resolve active multipliers); synthetic
   repro required first. Independence: code-path distinct; HPC-concurrent
   qualification eligible after local PASS.
2. Sparse-direct reduced-system comparison on identical archived states.
3. Block-preconditioned/Schur coupled Newton.
4. Staggered alternate-minimization + acceleration (H15 preserved).
5. Continuation/path-following only if limit point established.
Each: distinct hypothesis + dedicated synthetic qualification + one
bounded attempt under fresh Decision A; CPU proposals unverified.
