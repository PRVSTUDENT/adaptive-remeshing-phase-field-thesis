# M3–M4 Execution Plan (PREPARATION ONLY — do not execute)

Model: muse-ember-1.1 (free), id meta/muse-ember-1.1:free.
Gates: R_combined ≤ 1e-10 pre-remesh AND post-reequilibration, per cycle.

Per-cycle inputs/budgets (proposed, pending review):
- Advance+solve: assemblies ≤2000 cumulative/cycle, wall ≤1800 s, serial.
- F1852 evaluation on accepted forward state only.
- Remesh: mesh-quality bounds from registered policy; record counts.
- Transfer u/d/H: mapping identity + hash record; force/energy continuity.
- Re-equilibrate at unchanged displacement: dual gate + audit.
- Stop conditions: any gate/audit/hash failure → rollback + review.
Review points: after M2 (checkpoint), after M3 (first remesh cycle),
after M4 (3 consecutive cycles). Cost table filled from first 3 cycles
(walltime per phase, assemblies, CPUs actually used) before any estimate.

# PDAS-Failure Contingency (ordered, one at a time under review)
Diagnosis order: (1) active-set behaviour/cycling, (2) linear accuracy &
conditioning, (3) u–d coupling (Kdu/Kud), (4) globalization/line search.
Alternatives: sparse-direct reduced solve on identical states (comparison);
block-preconditioned/Schur Newton; staggered/alternate-minimization with
acceleration + line search (H15 equations preserved); continuation only if
limit point established. Independent enough for concurrent HPC qualification:
sparse-direct comparison and staggered variant (distinct code paths);
Schur variant depends on (1) outcome. Energy minimization must not replace
the H15 history problem. Evidence each must produce: synthetic equivalence,
one bounded forward attempt, full trace + audit.

# HPC Concurrency Plan (proposed allocations — NOT verified scaling)
- Sequential remesh chain: strictly sequential (physical dependency).
- Concurrent independent: mesh-sensitivity variants, distinct solver
  alternatives, A1/A2-style offline diagnostics (prefer local if trivial).
- Abaqus UEL: serial-only (NOT SMP/MPI safe) until parallel safety proven.
- Python assembly: multicore only after scalability qualification (B1).
- Proposed CPUs labelled PROPOSED (1 serial reference; 8/16/32/64 pilots
  only with demonstrated speedup/efficiency + reproducibility records).
