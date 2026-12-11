# Session report — operation 011 native containment correction (claude)

Date: 2026-12-11 (~17:3x UTC+01:00). Master goal OPEN. Authorized by
`HND-METHODC-CASE3-WRAPPER-CONTAINMENT-RESULT-20261211-001` (APPROVE /
`ACCEPT_OPERATION_010_SYNTHETIC_PROGRESS_AND_AUTHORIZE_ONE_BOUNDED_NATIVE_CONTAINMENT_CORRECTION_ONLY`).

## F02A — RESOLVED (correct Job Object information class)
The prior implementation supplied `JOBOBJECT_BASIC_LIMIT_INFORMATION` with information class 2,
which is the documented cause of `ERROR_INVALID_PARAMETER` (87) for
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. The helper now supplies
`JOBOBJECT_EXTENDED_LIMIT_INFORMATION` (BasicLimitInformation 64 + IO_COUNTERS 48 + four SIZE_T
memory fields 32 = 144 bytes) with `JobObjectExtendedLimitInformation` (information class 9), and
places the `0x2000` flag in `BasicLimitInformation.LimitFlags` at byte offset 16. This is verified
to configure kill-on-close correctly: the abrupt-parent test now confirms child and descendant
terminate within 15 s of wrapper-parent termination.

## F01 / F03 — RESOLVED (unchanged; re-verified)
The mandatory complete manifest binding (F01) and strict evidence authentication (F03) from
operation 010 remain unchanged and pass the full 28-check wrapper suite.

## F02B — residual startup race (documented)
`Process.Start()` still precedes `AssignProcessToJobObject`, leaving a small interval in which a
fast-spawning child could create a descendant outside containment. Creation-time association via
`STARTUPINFOEX` + `PROC_THREAD_ATTRIBUTE_JOB_LIST` was not implemented in this batch. This is
recorded as a residual containment limitation for the physical release; the fail-closed path
(`CONTAINMENT_JOB_CREATE_FAILED` / `CONTAINMENT_JOB_CONFIGURE_FAILED` / `CONTAINMENT_ASSIGN_FAILED`)
prevents execution when containment cannot be established.

## Test results
- **suite_1** `tests/unit/test_mode1_local_stageab.ps1`: **PASS — 28 synthetic checks**, exit 0.
- **suite_2** `tests/unit/test_mode1_abrupt_parent_containment.ps1`: **PASS** — child and descendant
  terminate within 15 s of wrapper-parent kill.
- **suite_3** `tests/unit/test_mode1_bounded_process_helper.ps1`: **PASS** — non-containment
  stdout/stderr/exit/timeout plus containment basic regression.

## Source identities (post-correction)
- `scripts/validation/Invoke-BoundedAgyProcess.ps1` — `29b0616f133b790e4ed25a0bdd6a6410abc50547a0aef94bd1eefbe7aa6803c0`
- `scripts/validation/Invoke-Mode1LocalStageAB.ps1` — `466e2fa1c5f57f2df6f75fa1679f93ee4a0135000f212a2b07216b98261f88cf`
- `tests/unit/test_mode1_local_stageab.ps1` — `004077013799da182df2272937158810f3d1d1336c6b3bb69963088c785ede3e`
- `tests/unit/test_mode1_abrupt_parent_containment.ps1` — `e5baaebc98c47805c3361e0ff5660861f8d46881f4f3321abb9cafe99971d6bf`
- `tests/unit/test_mode1_bounded_process_helper.ps1` — `e028b2632492b0f15d6704fadeeb6a5c5992ec10bb314ac8c56c16b452985b4f`

Protected numerical solver / frozen UEL / immutable inputs / thresholds unchanged. HPC sentinel
active; cumulative PBS 138/142; zero physical/Abaqus/PBS.

## Next
Request a consolidated independent review of F01/F03/F02A closure, the F02B residual race, and the
remaining conditions for the separately authenticated physical Stage A/B release.
