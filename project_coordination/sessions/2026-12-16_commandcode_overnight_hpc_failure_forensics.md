# Session 2026-12-16 - Command Code - Overnight HPC failure forensics and ORCH61 preparation

- Agent: command-code (master coordinator)
- Master goal: METHOD_C_NORMAL_BASELINE_RESOLUTION_V1 - OPEN
- New PBS submissions: 0
- Branch: agy/gap-f1640-10-r1-implementation
- Source commit at start: 59244ce894832219525a97f45a410d02d3feb0a0
- Recovery checkpoint: project_coordination/async_multi_agent/OVERNIGHT_SHUTDOWN_CHECKPOINT_20261215.json

## Intended

Preserve and recover authentic failure evidence for the two overnight jobs without any cleanup,
resubmission, retry, deployment or remote modification; investigate the suspected B45K watchdog
path defect; classify the RC03 V4 Stage 1 failure against AC1-1..AC1-5 individually; and continue
ORCH61 review preparation in parallel.

## Implemented

- Read-only reconciliation: HEAD 59244ce89, ACTIVE_SESSION released, overnight checkpoint read.
- Read-only PBS history (`qstat -x -f`) for both jobs through the guarded SSH wrapper.
- Remote inventory and content reads: exec records, launch identities, stdout logs, STA head/tail,
  DAT tail, MSG, exception, and PBS logs. No files were moved, edited or deleted.
- Two parallel read-only forensics agents (Agent 4 B45K; Agent 3 Stage 1) with explicit
  no-submission / no-modification constraints.
- Static audit of every tracked `*.pbs` invoking `run-watchdog`, comparing the shell variable used
  for `--work-dir` against the one used for `--sta-path`.
- Isolated watchdog correction proposal plus an offline regression suite.

## Observed

- 1428866.mmaster02: Exit_status 247, walltime 02:00:11, cput 01:54:08, cpupercent 97.
  Exec record: returncode -9, wall_s 7207.96, `UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_7200.000s`,
  `unique_accepted_increments_observed: 0`, `descendants_verified_dead: false`.
  Actual STA: 534 unique accepted increments, last (2, 472); `uel_energy_balance.csv` has exactly
  534 rows; DAT ends at `INCREMENT 472 SUMMARY` (LPF 1.4534E-02, arc 0.802, d_arc 1.742E-07);
  MSG shows `INCREMENT 473 STARTS. ATTEMPT NUMBER 1`, 0 ERROR lines, 12 cutbacks.
  STA mtime was ~5 s before the watchdog deadline.
- 1429020.mmaster02: Exit_status 1, walltime 18 s. First authoritative fatal
  `forrtl: severe (29): file not found, unit 94, file .../cb_hold_receipt_v2.manifest`,
  signal 6, ELEMENT LOOP, raised inside `IRCPT_PRESENT` <- `UEXTERNALDB`.
  AC1-1 FAIL, AC1-2 PASS, AC1-3 NOT_REACHED, AC1-4 PASS, AC1-5 NOT_REACHED.

## Why it matters

- The B45K job produced no numerical verdict. Attributing Exit 247 to solver failure would have been
  wrong: the solver had accepted 534 increments and was still writing the STA seconds before the kill.
- The watchdog cannot currently distinguish "STA path wrong" from "solver stalled" - both produce the
  same reason string. That is a shared-engine defect affecting any nested-work-dir deployment.
- Stage 1 aborted in a native callback because the stage-2 receipt is contractually absent at stage 1
  but unit 94 is opened `STATUS='OLD'`. This is a fail-open defect, not a missing staged input.

## Investigated

- Deployed vs repository identity: `submit_C3_B45K_RIKS_SOLVE.pbs` 706F0FD0... on both sides;
  `n2_execution_guard.py` E862C18E... on both sides.
- Return-code arithmetic: -9 = -SIGKILL from `_kill_process_group_verified` (SIGTERM then SIGKILL);
  PBS 247 = 256 - 9. stdout shows `rank 0 terminated by signal 15`.
- `descendants_verified_dead=false` follows from the final 5 s `killpg(pgid, 0)` probe timing out while
  I/O-bound Abaqus processes still existed; no abaqus processes survive now.
- Unit 94: `OPEN(UNIT=94, FILE=GETOUTDIR()//'/cb_hold_receipt_v2.manifest', STATUS='OLD', IOSTAT=IOS)`
  in the RC03 V4 source; the file is a stage-2 publication token written after an accepted increment.

## What improved

- Both failures are authenticated and classified with preserved artifacts.
- The watchdog defect has a demonstrated, tested correction proposal:
  8 offline tests pass (nested work dirs, missing STA, duplicate increments, rejected increments,
  genuine inactivity, growing increments, exec-record fields).
- The shared-engine audit identifies the exact scripts carrying the same variable mismatch.

## What remains unresolved

- Whether the Riks solve would have converged near the observed arc-length collapse is unknown.
- The exact reason the Intel runtime aborted despite IOSTAT=IOS is not established.
- PBS accounting can no longer be re-read (historical records purged).
- Surviving-descendant identity at kill time is not recoverable.
- No corrective execution is authorized; both historical allowances are consumed.

## Verification

- pytest on the watchdog regression suite: 8 passed (Python 3.13.5, pytest 9.1.1), offline.
- No Abaqus run, no PBS submission, no remote modification in this session.
