# Operation 022 — Owner Reconciliation (STOP record)

**Operation:** METHOD-C-CASE3-021-OWNER-CORRECTION-20261211-022
**Authorization:** Explicit project-owner authorization 2026-12-11 (M01–M04 only; no op023; physical execution NOT authorized)
**Review:** HND-METHODC-CASE3-022-CORRECTION-RELEASE-20261211-001 — **REJECT / STOP**
**Disposition:** SUBSTANTIAL_CORRECTION_ACCEPTED_PHYSICAL_RELEASE_WITHHELD
Master goal **OPEN**. No operation 023 created. No physical attempt consumed.

## Accepted by independent review (directly verified)

- **M01 RESOLVED** — `_complete` assignment now precedes every read (source inspection).
- **M02 RESOLVED** — membership-before-crossing; counterexample failures correctly empty.
- **M03 sparse flags PASS** — missing sparse-absence flag fails closed.
- Physical assembly unchanged (exact text equality vs `97f8c363f` re-confirmed).
- Operation definition resolves at HEAD; wrapper routing includes 022; declared
  manifest/authorization/wrapper identities consistent; Approve placeholder correctly unbound.
- Qualification accounting honest (3 invocations: 1 failed dev preserved, 1 dev pass 94, 1 final qualification 94 + wrapper 28 PASS).

## Remaining gaps (REJECT basis — narrow)

### M03 remainder — sample-specific input informativeness
Production evaluates informativeness **globally by column** (`any(... mandatory ...)`),
not per accepted sample supplying the zero evidence. A counterexample was derived
from source logic (not an observed physical failure): a mandatory col_lam direction
with a zero lambda component could in principle satisfy the global flag while the
specific accepted sample is uninformative.

### M04 remainder — mocked diagnostic entrypoint regression
The new regression checks source ordering and shared helpers, but does not execute
the actual diagnostic entrypoint with mocked physical dependencies. The general
28-check wrapper suite does not by itself demonstrate the exact-operation
manifest-bound entrypoint path.

## Minimal correction scope proposed (NOT implemented — awaiting owner decision)

1. Per-sample informativeness: derive `_col_ok` from the specific accepted row's
   direction/sample (no global `any()`), in both production and `complete_fd_acceptance`.
2. Focused mocked-entrypoint regression: execute the diagnostic finalization path
   (or the wrapper's manifest-bound entrypoint with a mocked bounded executor)
   on synthetic evidence; assert REJECT-response and mismatched-manifest rejection.
3. One final consolidated qualification; fresh release review; physical Stage A/B
   only after matching APPROVE + Approve-hash binding, presented to the owner first.

## Accounting at STOP

- Cumulative PBS: **138/142** (unchanged). Physical attempts consumed by ops 015–022: **0**.
- Op022 synthetic invocations: 3 (1 failed dev preserved, 1 dev pass, 1 final qualification pass).
- Approve placeholder remains **unbound**; this REJECT was never pinned as APPROVE.

## Decision required from project owner

Explicitly authorize (or decline) one further narrow correction batch addressing
only the M03-remainder and M04-remainder above. Until then: no implementation, no
synthetic runs, no physical Stage A/B, no Stage C, no Abaqus, no PBS.
