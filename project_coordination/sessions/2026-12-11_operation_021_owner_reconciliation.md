# Operation 021 — Owner Reconciliation (STOP record)

**Operation:** METHOD-C-CASE3-SHARED-ACCEPTANCE-INTEGRATION-20261211-021
**Review:** HND-METHODC-CASE3-SHARED-ACCEPTANCE-021-RELEASE-20261211-001 — **REJECT / STOP**
**Executor:** Command Code (Muse Ember 1.1 FREE)
**Date:** 2026-12-11
**Disposition:** Preparation complete and preserved; physical release REJECTED.
Master goal **OPEN**. No operation 022 created. No physical attempt consumed.

## What ChatGPT accepted (directly verified)

- Physical `_assemble_monolithic` byte-identical to numerical base `97f8c363f`
  (8029 chars, exact text equality at every review since 015).
- Negative-side projection formula `-DP(x;-v)` correct (op 018 H01).
- Shared per-block quotient selection (`select_block_quotient`) used by both
  production and fixture (op 021 L03 substantially resolved).
- Block-specific sample acceptance via `block_classification` (L01 resolved).
- Smooth-block central coverage despite unrelated crossings (L02 coverage part).
- Mechanical compatibility-checked fallback (K04 accepted, do not reopen).
- Registered operation definition resolves at HEAD (K05/L05 identities).
- Unconditional baseline test; exact seven-block equality expression.
- Accounting honest throughout (op016 noncompliance, op017 incomplete
  qualification, failed dev invocations all preserved).

## Remaining defects (independently reproduced locally 2026-12-11 ~21:33+01:00)

### M01 — CRITICAL production runtime error (use-before-assignment)
`scripts/validation/diagnose_1427568_consistent_coupled_newton.py`:
- Line 810 reads `_complete.get('zeros_complete')`
- Line 830 first assigns `_complete = cdv.complete_fd_acceptance(...)`

A physical run reaching line 810 raises `NameError` before Stage B acceptance.
Locally verified: `_complete` occurs at lines 810, 814, 830, 834, 845, 846, 852
— read (810) strictly precedes the only assignment (830).

**Minimal fix:** move the `_agg_in` construction + `complete_fd_acceptance`
call before its first use (or move dependent reads below the assignment).
No placeholder initialization.

### M02 — CRITICAL false rejection (erroneous credited-crossing failure)
`aggregate_fd_coverage` records a `failures` entry for a crossing block
**before** checking `accepted_blocks` membership. Locally reproduced with the
review's explicit counterexample: coverage `{row_u:col_u: True}` (correct)
but `failures = [('u_dir', 0.0001, 'row_d')]` (must be `[]`).
`complete_fd_acceptance` then rejects via `not failures`.

**Minimal fix:** check accepted membership first; excluded crossings belong
only in `crossing_excluded`; only an actually-credited crossing is a failure.

### M03 — Structural-zero evidence integrity (shared function)
`complete_fd_acceptance` hardcodes `_col_ok = True` and defaults missing
`sparse_absent` to `True`. Production currently passes explicit flags, so the
submitted package is unaffected, but the shared contract is not fail-closed.

**Minimal fix:** pass measured input informativeness; missing sparse flag → False.

### M04 — Focused entrypoint regression gap
Declared identities/routing accepted, but no operation-021-specific mocked
public-entrypoint regression exists; the wrapper compares the archived
response hash without parsing its decision. The `Approve` placeholder must
remain unbound after this REJECT (never pin a REJECT as APPROVE).

## Minimal correction scope proposed (NOT implemented — awaiting owner decision)

1. Reorder diagnostic finalization (M01) — a few lines, no logic change.
2. Membership-before-crossing in `aggregate_fd_coverage` (M02) + assert
   `failures == []` on the counterexample.
3. Explicit informativeness/sparse evidence in `complete_fd_acceptance` (M03).
4. Focused mocked entrypoint regression, synthetic fixtures only (M04).
5. One final consolidated qualification; new release review; physical Stage A/B
   only after matching APPROVE + Approve-hash binding.

Estimated scope: the same one-batch pattern as operations 015–021, strictly
limited to M01–M04. No changes to the physical assembler, constitutive model,
frozen UEL, H15 donor, target load, or tolerances.

## Accounting at STOP

- Cumulative PBS: **138/142** (unchanged since before op015; 0 new).
- Physical attempts consumed by ops 015–021: **0** (every attempt identity
  — 015, 016, 017, 018, 019, 020, 021 — remains unconsumed and historical).
- Synthetic invocations: op021 used 3 of 5 (1 failed dev preserved, 1 dev pass,
  1 final qualification pass; wrapper regression 28 PASS).
- Duplicate PAD deliveries of the 020/021 reviews (identical request bytes)
  were treated as single logical reviews per the reviewer's disposition.

## Decision required from project owner

Authorize (or decline) **one narrowly bounded correction operation** addressing
M01–M04 only, after which a fresh release review would be requested. Until
then: no implementation, no synthetic runs, no physical Stage A/B, no Stage C,
no Abaqus, no PBS — per the reviewer's STOP instruction.
