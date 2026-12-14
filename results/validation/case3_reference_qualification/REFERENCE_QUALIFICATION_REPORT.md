# Case 3 Fixed-Mesh Reference Qualification (Agent 4)

**Task:** `METHOD_C_CASE3_REFERENCE_QUALIFICATION_V1` · **Master:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (OPEN)
**Mode:** read-only investigation, 0 PBS submissions. Frozen UEL `CE8D5EDC…`, Method A/F1852, thresholds, HOLD_AT_V3 preserved.

## Verdict: PARTIALLY QUALIFIED reference — qualified only to u2 = 0.050 mm, global RF–u only

*Corrected per independent review `HND-C22R-REFQUAL-20261214-001` (APPROVE / Decision A GRANT prep-only / Decision B ACCEPT; hashes 7/7 verified; REF-CORR-01..10 applied below).*

No existing fixed-mesh Case 3 run is a qualified full-range reference. REF-A and REF-B agree tightly through initiation (global response only — **not** a qualified local damage-field, committed-history, fracture-energy or crack-path reference); every fixed run then stalls, so beyond the onset there is evidence but no qualified post-peak reference. F1861 never ran. A single bounded B-mesh RIKS preparation is approved (prep-only; fresh Decision A required for any datacheck/solve).

## Inventory (see FIXED_REFERENCE_INVENTORY.json)

| ID | Job | Mesh | Control | Exit | Peak RF2 | Terminal | Severed? |
|---|---|---|---|---|---|---|---|
| REF-A `F1859_REF_C3` | 1424422 | 12,110 | STATIC | 1 | 4.3333 @0.0563 | 4.1317 @0.0577 (4.65% drop) | No |
| REF-B `F1859_J2_C3` | 1424426 | 45,009 | STATIC | 1 | 4.3259 @0.0560 | 4.3114 @0.0560 (0.33% drop) | No |
| REF-C narrow-band | 1425269 | 26,431 | RIKS | NOT COMPLETED | — | 2.4447 @0.05816 | No (hole-arrest region) |
| REF-D broad | 1425098 | 146,747 | STATIC | 1 | 5.1348 (+18.5%) | 4.1289 @0.0700 | No |
| RIKS-V1 on C | 1428557 | 26,431 | RIKS (max-arc .002) | 1 | — | arc collapse inc162 | No |
| F1861 uniform | 1424466 | 85,798 intended | STATIC | 1 pre-solver | — | 0 increments | No — staging SHA gate |
| Method C (comparator) | 1425070 | 4,671→26,611 | 60-cycle adaptive | 0 | 4.3318 | 0.0017 @0.2719 | **Yes** |

F1861 (1424466) is excluded from all numerical rankings: PBS Exit 1 in 6 s at the staging subroutine-hash gate (`c593dcb5` expected vs `e5c98b6f` staged), 0 increments, no ODB/RF-u (F1861_RECOVERY_RECORD). It is not repeated here.

## Matched-displacement comparison (MATCHED_DISPLACEMENT_COMPARISON.csv)

Conventions: RF2 = nodal reaction at N_RP (output DOF2), u2 = prescribed displacement; linear interpolation between committed CSV frames only; Method C per-cycle envelope starts at u2=0.05611 so it has no pre-0.05 values (honest gap, not interpolated).

REF-A vs REF-B (independent meshes, 12k vs 45k) agree to **−0.03 %** at every matched u2 from 0.01 to 0.055 mm (e.g. @0.05: 3.89949 vs 3.89851 kN). Peaks: 4.3333 vs 4.3259 kN (−0.17 %). Method C peak 4.3318 kN is a separate scalar peak agreement — the matched table has MC_available=False throughout (no early Method C frames recovered), so no three-way matched-displacement validation is claimed. REF-A/B agreement qualifies **global RF–u consistency only**, not absolute accuracy, local damage, initiation detail or fracture energy.

REF-D (146,747 el) peak 5.1348 kN is **+18.5 %** above the consensus — an unresolved numerical discrepancy (material/geometry/UEL/topology audit still required before any mesh attribution, CORR-08). It also failed to sever. Finer ≠ truer; element count alone qualifies nothing. Costs are observed costs to differing terminal states (CORR-10); no full-fracture speedup is inferred from incomplete runs.

**Qualified range: 0 ≤ u2 ≤ 0.050 mm (global response).** REF-C extends single-run evidence to 0.058158 mm / 2.4447 kN; REF-D scalar evidence reaches 0.070048 mm / 4.1289 kN. **No qualified post-peak reference exists beyond the demonstrated common range** (unqualified evidence is preserved, not erased). Only Method C reaches severance (u2=0.2719). REF-A `max_damage` shows 42 zero-after-nonzero output transitions (e.g. 0.0742→0) — unresolved damage-output provenance (CORR-05); REF-A is **not** qualified as a local-field/irreversibility reference.

## Why fixed runs fail (REFERENCE_FAILURE_DIAGNOSIS.json — evidence vs hypotheses)

- **Verified:** the recorded displacement-controlled (STATIC) runs failed near/after peak by `dt_min` cutback exhaustion (REF-A 4.65% drop, REF-B 0.33% drop); inability to follow a snap-back/turning branch is the plausible explanation — negative RF–u slope alone does not demonstrate snap-back (CORR-09). RIKS runs die by arc-length collapse (Ref-C inc176; V1 inc162, `dArc~1e-4`, 0 negative eigenvalues).
- **Verified:** V1 changed three things at once (init-arc, max-arc, CONTROLS-15) — no isolated attribution possible. It died *earlier* than Ref-C.
- **Partial:** mesh resolution is sufficient for global peak/initiation response (12k–45k consensus) but eastern-ligament completion is unproven on any fixed mesh; local-field convergence is not established.
- **No evidence** of constitutive-implementation defect in fixed solves (same frozen UEL; pre-initiation parity).

## Smallest justified next experiment (REFERENCE_EXECUTION_PROPOSAL.json) — approved PREP-ONLY

Same-mesh STATIC-versus-RIKS continuation comparison on the existing 45,009-el B mesh (`PK_F1859_J2_C3.inp`, `DDDC337F…`): Step-1 unchanged; Step-2 changes procedure *and* minimum increment (1e-8 STATIC → 1e-14 RIKS, CORR-06) — explicitly **not** a single-parameter or max-arc-isolation experiment. Success = chronological accepted path (LPF need not be monotonic, CORR-07) beyond 0.058158 mm toward severance; a single failure cannot exonerate the mesh or eliminate all continuation methods. **Decision A GRANT covers offline preparation only (0 PBS/datachecks/solves)**; any datacheck/solve needs a separate authenticated Decision A. Method C gate count reconciled to the ODB re-audit: **21 PASS / 1 FAIL / 38 near-zero** (CORR-04; the 20/60 scalar-metrics tally is superseded).

## Figures

`fig_reference_comparison.{png,pdf}` (full RF-u, onset zoom with qualified bound, walltime/elements/peaks) and `fig_crack_path_ligaments.{png,pdf}` (schematic ligaments; no fixed severance path exists to plot — labelled as such). Generated by `build_reference_qualification.py` from committed CSV/JSON evidence only.

**Master goal remains OPEN.** Decision requested: approve preparation of the B-RIKS datacheck (Decision A, preparation only) — no solve authorized by this task.
