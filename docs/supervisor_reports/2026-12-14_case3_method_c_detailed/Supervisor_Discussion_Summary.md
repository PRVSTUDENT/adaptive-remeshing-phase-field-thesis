# Supervisor discussion summary — Case 3 Method C (14 Dec 2026)

One-page aid for the supervision meeting. Full evidence: `Case_3_Method_C_Supervisor_Report_Detailed.pdf`;
field-level detail: `Cycle_22_Crack_Completion_Assessment.md`.

## What Method C is

Incremental loop: solve -> mark/refine -> rebuild mesh -> transfer u + d + Gauss-point history ->
re-equilibrate at the same load -> check gates -> advance load -> repeat. The transfer is the hard
part: history-dependent state must be reconstructed exactly, or the receiver is a different material.

## The three open issues (one line each)

1. **Cycle 1 (first transfer):** headline -11.33% was a mixed-load bookkeeping error (0.0500 mm hold
   vs 0.05611 mm donor terminal). Matched-load truth: -4.26% (inside ±5%). Full 60-cycle re-audit
   from the original ODBs: **21 PASS, 1 FAIL (Cycle 22), 38 near-zero-force** (relative gate N/A).
   Corrected T2/F1852 transfers pass at -0.71% / -0.33% but at a different load/mesh — not an exact replay.
2. **Cycle 22 (same mesh, -92% force):** mesh verified identical. At end of C21 the crack already
   connects notch->hole and the eastern front is within ~0.1–1.1 mm of the right edge (RF2 still
   0.457 kN); during the C22 hold the last right-edge bridge fails (localised Δd up to +0.99, eastern
   connection completes at all thresholds 0.5–0.99) — physical-looking completion, but the restart
   was not clean (~73% of elements micro-healed) and UEL inc-1 pinning / SVARS(7) / missing nodal-init
   hazards are proven in the factorial reconstructions (F100×2, S01/P20, all -98.9% diffuse).
   Shares cannot be separated: no authentic nodal d, no committed history, no donor energies archived.
3. **Continuation (after successful transfer):** one increment accepted (0.05025 mm, all residuals pass);
   the next targets (0.050375 / 0.0505 mm) fail the constrained phase residual in staggered and
   coupled solvers alike. Crack advance so far (0.028 mm) is sub-element — not qualified propagation.

## What we can claim / cannot claim

- **Can:** adaptation machinery; corrected fixed-load transfers with full residual pass (offline PDAS);
  one accepted forward increment; honest failure localisation for Cycles 1/22/continuation;
  audited historical crack evolution (notch->hole by ~C12, eastern front C19–C21, completion at C22).
- **Cannot:** validated multi-cycle forward crack propagation after transfer; *proven* complete
  physical fracture at C21/C22 beyond restart doubt; exact energy closure (0.128% is a trapezoidal estimate).

## Decisions requested

1. Cycle 22: accept the "physical completion during hold + secondary restart contamination" reading,
   or present as unresolved? What evidence should be archived to decide in future runs?
2. Is the restart correction (R2, genuinely new mechanism — not an F100 repeat) still worth pursuing
   to demonstrate a reliable Method C workflow?
3. Exact Cycle-1 replay necessary, given the -4.26% correction and T2/F1852? (Matched-load bookkeeping
   correction in the thesis is needed regardless.)
4. Constrained solver strategy for the 0.050375 mm continuation failure?
5. Is the partial demonstration thesis-sufficient? Prioritise diagnosis or documentation/freeze?

## Integrity status

Campaign remains on **HOLD at V3**. Method A and production UEL frozen. This report used
read-only extraction only — 0 new simulations/HPC jobs. Original 4-page brief preserved.
