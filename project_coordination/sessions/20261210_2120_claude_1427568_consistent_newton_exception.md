# Session report — consistent coupled Newton diagnostic: failure investigation and fix

- Session (continued): `2026-12-10_claude_1427568_coupled_block`
- Task: `METHOD-C-CASE3-1427568-CONSISTENT-COUPLED-NEWTON-20261210`
- Goal: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (OPEN)
- Date: 2026-12-10
- Classification: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1`

## Outcome

The single authorized diagnostic attempt terminated with `EXCEPTION` during Stage B
(Jacobian verification). The attempt is consumed; a corrected re-run requires
independent-review authorization. No physical candidate was exported.

## Exact exception

```
KeyError('kdu_not_suppressed_at_H15_floor')
```

at `scripts/validation/diagnose_1427568_consistent_coupled_newton.py:380`.

## Root cause

The flag `kdu_not_suppressed_at_H15_floor` is written into the nested dict
`kv['kdu_suppression_demo']` (lines 376–379) but read as a **top-level** key of
`kv` at line 380:

```python
kv['kdu_suppression_demo'] = {
    'kdu_nnz_H15_floor': int(Jf[nf:nf+npd, 0:nf].nnz),
    'kdu_nnz_trial_history_floor': int(Jtrial[nf:nf+npd, 0:nf].nnz),
    'kdu_not_suppressed_at_H15_floor': bool(Jf[nf:nf+npd, 0:nf].nnz > 0)}
if not kv['kdu_not_suppressed_at_H15_floor']:   # <-- KeyError: key is one level deeper
    raise RuntimeError('FAIL_COUPLED_JACOBIAN_VERIFICATION: ...')
```

This is a **deterministic implementation defect** (one-level key-path typo), not a
numerical or scientific failure.

## What completed before the exception (all captured in the evidence JSON)

- **Stage A input authentication** — 4/4 immutable SHA-256 matched: production deck,
  frozen UEL, increment-15 donor, matching review archive. Immutable inputs unchanged;
  `committed_history_immutable_final: true`.
- **Stage A predecessor reproduction** — `PHASE_PASS_PENDING_REASSEMBLY`, **28
  iterations (= expected 28)**, final original projection inf `9.82705347832396e-13`,
  final stationarity inf `8.250627930167007e-18`, `phase_pass: true`.
- **Stage B F02 suppression demo** — computed and archived before the crash:
  `kdu_nnz_H15_floor = 201200`, `kdu_nnz_trial_history_floor = 0`. This **empirically
  confirms reviewer finding F02**: Kdu is fully suppressed under the already-maximized
  trial-history floor but active under the immutable H15 floor.

## Resource accounting

- 7 residual/Jacobian assembly calls
- 2 preflight linear solves (billed to the phase-preflight budget)
- 0 coupled Newton iterations, 0 coupled linear solves, 0 backtracking trials
- ~6.5 s elapsed, ~8.2 s CPU

## Fix applied (one line, un-run)

```python
if not kv['kdu_suppression_demo']['kdu_not_suppressed_at_H15_floor']:
```

Verified this is the only such nesting defect in the script; all other `kv[...]`
reads/writes in Stages B/C are at the correct level.

## F01–F10 audit

The implementation substantively satisfies all ten reviewer findings' required
dispositions; the sole defect preventing progression was the line-380 typo:

| Finding | Disposition in script | Status |
|---|---|---|
| F01 no mechanical-only repeat | consistent coupled Newton (no mech-only loop) | satisfied |
| F02 consistent Kdu (immutable H15 floor) | `assemble_c(..., kdu)` passes `hq0/ht0`; suppression demo + residual-equivalence check present | satisfied (crash only in reading the demo flag) |
| F03 non-monotonic claim | predecessor report corrected separately; script makes no monotonicity claim | satisfied |
| F04 signed damage/history | `signed_damage_change_vs_donor`, `signed_history_change_vs_H15`, per-trial signed moves | satisfied |
| F05 contractivity = hypothesis | Newton before any load-path change | satisfied |
| F06 tolerance separation | `THR=1e-12` kept distinct from 1e-6/1e-7 production tolerances | satisfied |
| F07 hard predecessor gate | explicit `raise RuntimeError` on identity/residual/reassembled gate failures | satisfied |
| F08 no zero-substitution | `None`/`NOT_ESTABLISHED`/`COUPLED_RESIDUAL_PASS_AUDIT_INCOMPLETE` paths | satisfied |
| F09 spatial contours | Stage E spatial damage + signed-increment contours | satisfied |
| F10 unscaled residual gate | acceptance on original unscaled `max|F|` per block | satisfied |

## Status / next gate

- Attempt consumed: **yes**. Re-run requires a matching independent review.
- Frozen UEL / deck / donor / load target / tolerances: unchanged.
- PBS: cumulative 138 preserved, additional 0. No HPC submission.
- Script and failed evidence were previously untracked (Claude's unpublished work);
  preserved by commit.

## Evidence

- Failed output (immutable): `results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve/increment16_1427568_consistent_coupled_newton.json`
- Diagnostic script (fixed, un-run): `scripts/validation/diagnose_1427568_consistent_coupled_newton.py`
