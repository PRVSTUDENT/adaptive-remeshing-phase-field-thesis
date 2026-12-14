# Cycle 22 Crack-Completion Assessment — Case 3 Method C (job 1425070)

Date: 14 December 2026. Evidence basis: read-only extraction from the original
production ODBs on the HPC login node (no new simulations; source ODBs untouched).
All damage quantities below are **authentic element-mean SDV1** (`d_AVG`, the
quantity that drives degradation `g=(1-d)^2+k` in the frozen UEL), plotted on the
original element connectivity, undeformed. Authentic nodal DOF3 was never exported
to the historical ODBs (`U` has dimension 2) — see Limitations.

## Direct answers

1. **Has complete crack propagation occurred before Cycle 22?**
   **No — not at strict damage thresholds, and not in the load-bearing sense.**
   At the end of Cycle 21 the crack is *functionally almost severed*:
   - the notch-connected crack demonstrably reaches the central hole
     (connected at every threshold 0.5/0.9/0.95/0.99);
   - an eastern damage component touching the hole's east side extends
     through the 18.5 mm ligament (hole east edge x=46.5 mm → right edge x=65 mm)
     and reaches the right boundary at threshold 0.5 (max centroid x=64.96 mm),
     but at 0.9/0.95/0.99 it stops at x=64.58/64.29/63.88 mm respectively
     (independent ODB audit; consistent with the earlier NPZ analysis).
     A thin, moderately damaged bridge of order 0.1–1.1 mm remains at the
     right edge depending on threshold.
   - The residual reaction is still substantial for a severed plate:
     RF2 = 0.457378 kN at u2 = 0.271793 mm (10.6% of the 4.332 kN peak),
     so a load-bearing (if weak) ligament remains before Cycle 22.

2. **Has complete crack propagation occurred after Cycle 22?**
   **Yes, in the model's own damage field — the eastern connection completes
   during the historical Cycle-22 hold increment 1.** At C22 hold inc1 the
   eastern component reaches the right boundary at *every* threshold including
   0.99 (independent audit: eastern max centroid x=64.90 mm at 0.99;
   NPZ analysis: 583/417/219 elements at 0.9/0.95/0.99). The reaction falls to
   0.036443 kN at essentially unchanged displacement (Δu2 = +7.45e-06 mm),
   i.e. the remaining ligament loses its load-carrying capacity during that
   hold. In Cycles 23–60 the reaction settles at ~0.0017–0.0020 kN (residual
   stiffness + numerical floor) and the damage field is effectively frozen
   (max |Δd| vs C22 terminal = 0.12 in a single element, mean 2.3e-04; the
   crack does not advance further in any meaningful sense). Note the C22
   Step-2-Advance then relaxes RF2 further to 0.001665 kN at u2=0.271879 mm.

3. **Does the same-mesh restart introduce additional artificial damage?**
   **In the historical hold, the damage *increase* is localised, not diffuse —
   but the restart is not a clean continuation.**
   - C21 → C22H (hold inc1) on the identical 26,611-element mesh:
     568 elements increase by Δd > 0.05 (218 by > 0.5); the largest increases
     (Δd ≈ +0.97…+0.99, d from ≈0.02 to ≈1.00) sit in the last ~0.4 mm at the
     right edge (x ≈ 64.6–64.9 mm, y ≈ 50.2–53.4 mm) — exactly the residual
     bridge. Ligament-band mean Δd = +0.0299, 6.7% of band elements > 0.05.
     (Independent ODB audit; the earlier NPZ comparison, which missed the
     last edge elements, gave max Δd = +0.345 — the audit supersedes it.)
   - However, ~19,500 elements (73%) show tiny *decreases* (healing beyond 1e-7,
     min Δd = −0.045 in the independent audit; NPZ comparison: −0.061).
     A clean continuation must show Δd ≥ −1e-7 everywhere. The widespread
     micro-healing proves the restart state is not identical to the donor
     state (reconstructed initialisation, cf. SOLUTION-only cards).
   - By contrast, the later S01/P20 *reconstructions* (jobs 1428434/1428436)
     show genuinely diffuse destruction (mean Δd_AVG = +0.50, Δg mean −0.54).
     The historical hold does **not** show that signature.

4. **Can physical fracture and numerical restart failure be distinguished
   from the available evidence?**
   **Only partially — and the honest conclusion is "both, with the balance of
   field evidence favouring physical ligament completion during the hold."**
   - For physical completion: the pre-C22 ligament was already at 0.99-damage
     within ~1.1 mm of the right edge; the C22 damage jump is confined to that
     bridge; the force drop (−92%) is what severance of the last load path
     must produce; the notch-side crack is essentially unchanged, arguing
     against a global state wipe.
   - For restart contribution: SOLUTION-only initialisation (no nodal u/d ICs),
     proven UEL first-increment history-pinning hazard, tri SVARS(7) conflict,
     and the observed micro-healing all mean the hold did not start from a
     bit-faithful donor state. A state error of either sign can tip a
     near-critical ligament. S01 proves the *reconstruction protocol* can
     destroy the state diffusely; it does not prove the historical hold did.
   - What cannot be separated with archived fields: the exact split between
     (i) spontaneous failure of a metastable ligament at fixed load,
     (ii) relaxation triggered by small restart inconsistencies, and
     (iii) any residual transfer error accumulated over Cycles 1–21.
     Authentic nodal DOF3, committed Gauss-point history, and donor energies
     were never archived (MISSING), so no retroactive decomposition is possible.

5. **Is the proposed restart correction still scientifically necessary?**
   **Yes — but its purpose changes.** It is no longer needed to "explain" the
   −92% (the field evidence already explains it as ligament completion during
   the hold). It remains necessary to *demonstrate a reliable Method C
   workflow*: a transfer/restart that preserves u, d and committed H
   bit-faithfully, shows zero healing, and passes the constrained residuals —
   without which every future same-mesh restart (and every mesh change) carries
   the same unquantified contamination. R2 must therefore be framed as a
   *new-mechanism* investigation (nodal-field / external-history restoration),
   not a repetition of F100 (consumed and collapsed in V1 job 1428399 and
   V2 job 1428428; S01/P20 also collapsed at −98.93%).

## Evolution summary (independent ODB audit, terminal frames)

| Cycle | Elements | dmax (raw) | Crack reaches central hole? | Eastern front @0.99 |
|---|---|---|---|---|
| 0 | 4,671 | 0.4756 | no (initiation) | — |
| 2 | 8,359 | 1.0034 | no | — |
| 5 | 13,774 | 1.0032 | no | — |
| 8 | 22,640 | 1.0027 | no | — |
| 10 | 22,968 | 1.0039 | no | — |
| 12 | 23,311 | 1.0040 | **yes** | — |
| 15 | 22,177 | 1.0083 | yes | — |
| 18 | 22,863 | 1.0065 | yes | — |
| 19 | 24,930 | 1.0045 | yes | x≈54.0 mm |
| 20 | 25,723 | 1.0049 | yes | x≈58.2 mm |
| 21 | 26,611 | 1.0028 | yes | x≈61.8 mm (@0.99; 64.58 @0.9, reaches edge @0.5) |
| 22 | 26,611 | 1.0060 | yes | **reaches right edge at all thresholds** |
| 23–60 | 26,611 | 1.0028 | yes | frozen (severed) |

Raw damage extrema exceed 1 slightly (max ≈1.003–1.008, ~280–320 elements >1
per late cycle; no negative values) — reported unclipped, as stored.

## Force collapse verification (exact values)

| State | u2 [mm] | RF2 [kN] |
|---|---|---|
| C21 terminal (Step-2-Advance i=2) | 0.27179256081581116 | 0.4573776125907898 |
| C22 Step-1-Hold inc1 | 0.2718000113964081 | 0.036442842334508896 |
| Δu2 | +7.45e-06 | −92.03% |
| S01 diagnostic (job 1428436, different experiment) | 0.27179256 (exact donor) | 0.0049088086 (−98.93%) |

## F100 investigation history (corrected chronology)

- **V1 factorial** (8 solves, jobs 1428395–1428402): history-init factor A dominates.
  A=1 (donor H in SOLUTION slots): all collapse to ~0.0049 kN (F100 job 1428399:
  0.0049240473 kN, −98.92%). A=0 (zero H): load-bearing 0.736–0.740 kN (+61%, still FAIL).
- **V2 factorial** (8 solves, jobs 1428423–1428430): committed-H + exact u2 common to all;
  all collapse ~0.0049 kN (F100 job 1428428: 0.0049239125 kN, −98.92%).
  Amplitude/tri-layout effects exactly null; damage-source effect −1.5e-05 kN.
- **V3 matched pair** (jobs 1428433–1428436): S01 (1 inc) and P20 inc1 identical collapse
  0.0049088086 kN (−98.93%); P20 inc2 diverges under fixed increments. Diffuse damage
  destruction confirmed by full-field forensics (mean Δd_AVG +0.50).
- Suspected mechanisms (source-proven behaviours; quantitative share in the *historical*
  hold unproven): (i) COMMON first-increment history pinning (UEL CE8D lines 248–262:
  phase calls re-read SVARS(9–12)/(7–9) every call while KINC≤1, discarding the mech
  ratchet); (ii) tri SVARS(7) init-read/write conflict (H1 vs d_AVG);
  (iii) absence of nodal u/d initial conditions in all factorial decks
  (SOLUTION-only; the TYPE=DISPLACEMENT variant was rejected by Abaqus 2023).

## Limitations (explicit)

- No authentic nodal DOF3 in any historical ODB (`U` dim=2); all contours here are
  element-mean SDV1 (the degradation driver), which is the physically relevant field
  but is not the nodal phase field.
- Committed Gauss-point history is internal COMMON state — not observable in ODBs
  (SDV2/SDV16 expose a trial proxy only). Donor elastic/fracture energies for C21 were
  not retained (MISSING_NOT_RECOVERED); exact external-work integrals are unavailable.
- No frozen Method-A Case-3 reference curve was found locally for overlay at matched
  displacement (marked unavailable, not invented).
- Mesh identity C21↔C22 (identical nodes/connectivity) was established by full deck
  parse in the prior NPZ analysis and is consistent with the equal 26,611-element
  counts and identical audit connectivity here.
