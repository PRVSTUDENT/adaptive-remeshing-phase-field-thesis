# D4 - Shared Watchdog STA Binding Correction

- Operation: `METHOD_C_SHARED_WATCHDOG_STA_BINDING_CORRECTION_V1` (ORCH61 Decision D4)
- Authority: `project_coordination/async_multi_agent/ORCH61_VALIDATED_REVIEW_OUTCOME_20261216.json`
- Decision: **APPROVE**, priority `P0_IMMEDIATE_NATIVE_RECOVERY_PREPARATION`
- Limits: 1 shared-guard correction, 2 offline hours, **0 PBS**, deployment NOT authorized
- Registered limits preserved: 7200 s accepted-increment inactivity, 28500 s B45K internal wall

## Intended

A watchdog that binds to the authoritative status stream of the *current* attempt, so a wrong
`--sta-path` can never masquerade as solver inactivity, without changing either registered limit.

## Implemented

`n2_execution_guard_D4_CORRECTED.py` (1,400 lines), derived from the deployed guard
`E862C18E...`:

| ORCH61 finding | Corrective property in the candidate |
|---|---|
| D4-F01 | Authoritative path derived from the authenticated attempt working directory and job identity; candidates classified absent / unreadable / stale / foreign / outside-attempt / conflicting; ambiguous or mismatched candidates REJECTED, never silently preferred; binding locked once resolved |
| D4-F02 | No missing-file grace period and no new premature-termination criterion; the 7200 s limit applies while the stream has never resolved |
| D4-F03 | Missing, unreadable, replaced/truncated and genuinely inactive streams classified separately |
| D4-F04 | Keeps the production guard CLI (`run-watchdog`, `verify-datacheck`, `verify-solve-precondition`) and predecessor authentication |
| D4-F05 | Windows process-tree branch reports verified termination only when observed |
| D4-F06 | Zero solver exit without terminal STA evidence is not classified as a successful solve |

## Observed

- Adversarial resolution scenarios (executed): stale parent + fresh solver -> `RESOLVED` to `stage/`
  with the parent marked `CONFLICTING_CANDIDATE`; only stale parent -> `REJECTED`; conflicting
  in-workdir streams -> `REJECTED` (`AMBIGUOUS_STA_BINDING`); foreign configured stream ->
  `REJECTED` (`FOREIGN_JOB_IDENTITY`); delayed creation -> `ABSENT` then `RESOLVED`.
- Authentic B45K STA replay (`evidence/C3_B45K_RIKS_SOLVE_1428866.sta`, 44,815 B):
  **534 unique accepted increments, first (1,1), last (2,472)** - exactly the independent
  forensics result, against the failed job's recorded 0.
- `python -m pytest test_watchdog_d4_correction.py -q` -> **12 passed**.

## Why it matters

The failed job 1428866 was killed at 7200 s while its solver had accepted 534 increments. The
defect was a path binding, not solver behaviour, and the watchdog could not tell the two apart.

## Investigated - and one defect found in the candidate

The D4 work exceeded its authorized 2-hour bound and was stopped. Its candidate was then
evaluated independently, and a real defect was found and fixed:

- `parse_unique_accepted_sta_increments` indexed tuple rows as `row["key"]`, raising
  `TypeError: tuple indices must be integers or slices, not str` on any non-empty STA.
  Corrected to `row[0]` and covered by the regression suite.

Reporting this honestly: the candidate was **not** correct as delivered and required one fix.

## What improved

- A missing/foreign/stale/ambiguous status stream can no longer produce an inactivity claim.
- The authentic failure evidence now replays to the correct increment count.

## What remains unresolved

- **Not deployed.** The corrected guard is an offline candidate only.
- The B45K PBS argument correction (`${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta`) is proposed, not applied.
- Full production CLI regression against a live Abaqus run was not performed (no PBS authorized).
- The Riks arc-length collapse (1.742E-07) remains unexplained; a corrected rerun would be needed
  to distinguish near-limit-point behaviour from convergence failure (ORCH61-G05).
- Other scripts sharing the same variable mismatch are unaudited beyond the static list already
  recorded; historical scripts that no longer run are not corrected.
