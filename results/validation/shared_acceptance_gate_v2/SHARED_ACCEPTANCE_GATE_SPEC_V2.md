# Shared Method C Acceptance Gate — Specification V2 (isolated)

**Status:** isolated specification + regression fixtures only; **not deployed** and
**no protected production code modified**. Historical results and production
Case 1/Case 2 orchestrators are preserved byte-identical.

**Authority:** cross-benchmark audit commit `19c373e96` and
`results/validation/cross_benchmark_audit_v1/CROSS_BENCHMARK_AUDIT_MATRIX.md`.

## Defect being corrected

The Case 1 and Case 2 production orchestrators use the global-maximum check

```python
non_healing_pass = terminal_d_max >= (donor_d_max - 1e-4)   # Case 1:972
healing_pass = (terminal_d_max >= donor_d_max - 1e-4)       # Case 2:956
```

This is conclusively inadequate for spatial damage irreversibility:
a nondecreasing global maximum can hide local wake healing, it uses a relaxed
`1e-4` slack instead of the registered `1e-7`, and it is not pointwise,
integration-point, or parent-extrema based. The cross-benchmark audit found
authentic GP violations (Case 1 bounds −0.0112/1.002208; Case 2 1805 GP
violations min −0.0010639 with d>1) under otherwise monotonic history.

## Fail-closed shared criteria (tolerance 1e-7)

1. **Damage bounds** — raw solved/committed field must satisfy
   `max(-d_min, d_max - 1) <= 1e-7` (no clipping); violation →
   `DAMAGE_BOUND_VIOLATION`.
2. **Pointwise irreversibility** — complete comparable-pair audit
   (`n_pairs > 0`, `coverage_fraction == 1.0`) with
   `min(d_receiver - d_donor) >= -1e-7`; violation →
   `LOCAL_HEALING_DETECTED`. Global maximum is diagnostic only and cannot
   rescue a local dip.
3. **Continuum cross-mesh certification** — `status == CERTIFIED`,
   `certified_area_fraction == 1.0`, zero unresolved/failed area and zero
   unresolved pairs, authenticated certifier hash; otherwise →
   `UNRESOLVED_CONTINUUM_CERTIFICATION`.
4. **Committed history provenance** — `classification == AUTHENTIC_COMMITTED`,
   `trial_proxy == false`, `native_restart_verified == true`, authenticated
   committed checkpoint and provenance hashes; otherwise →
   `UNAUTHENTICATED_COMMITTED_HISTORY`.
5. **Force continuity** — finite registered `±5 %` gate; violation →
   `FORCE_CONTINUITY_FAIL`.
6. **Energy** — registered continuity definition `±5 %` per component plus a
   `1e-7` thermodynamic balance residual; violation → `ENERGY_GATE_FAILURE`.
7. **Missing evidence** — any missing section, field, non-finite value or
   placeholder/malformed hash → `MISSING_EVIDENCE` / `REJECT`. Missing evidence
   can never produce PASS.

## Shared regression fixtures

`acceptance_gate_fixtures_v2.py` defines the fixture matrix; each case is tested
by `test_shared_acceptance_gate_v2.py` (`4 passed, 18 subtests passed`):

- valid control (`PASS`) and within-tolerance control (`PASS`);
- local healing hidden by increasing global maximum (`REJECT`,
  `LOCAL_HEALING_DETECTED`);
- lower/upper damage-bound violations (`DAMAGE_BOUND_VIOLATION`);
- unresolved continuum certification and unresolved pairs only
  (`UNRESOLVED_CONTINUUM_CERTIFICATION`);
- TRIAL_PROXY history, unverified native restart, missing committed hash
  (`UNAUTHENTICATED_COMMITTED_HISTORY`);
- energy component violation and balance-residual violation
  (`ENERGY_GATE_FAILURE`); missing energy section (`MISSING_EVIDENCE`);
- missing pointwise/global-max-only, non-finite force, force violation,
  placeholder hash and empty record (all `REJECT`, never PASS).

## Integration rule

One shared acceptance-gate specification applies to Cases 1, 2, 3 and 4 — no
per-case algorithms. Cases 1 and 2 remain macroscopic fracture-completion
demonstrations with strict spatial qualification unresolved; Case 4 must supply
multiple-front and multi-ligament evidence in this same schema.
