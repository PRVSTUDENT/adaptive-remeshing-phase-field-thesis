# FORENSICS 1428866.mmaster02 - C3_B45K_RIKS_SOLVE killed by the STA watchdog

- Job: **1428866.mmaster02**, `Job_Name=C3_B45K_RIKS_SOLVE`, queue `normal_imfdfkmq`, `exec_host=mnode098/0`
- Started Wed Dec 16 02:44:00 2026 (CET), obittime 04:44:18, `Exit_status=247`, `cput=01:54:08`, `walltime=02:00:11`, `cpupercent=97`
- Verdict up front: **the solver was progressing, not stalled.** It was killed by the watchdog at launch + 7200 s because the watchdog was pointed at a `.sta` path that never existed. The recorded reason `UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_7200.000s` is a **misattribution**: 534 unique accepted increments were present in the real STA at the moment of the kill.
- Mode: READ-ONLY. No PBS submission, no retry, no qdel/qmove, no remote modification, no UEL change. Job 1424916 was not touched. Every artifact listed below is PRESERVED.

---

## Intended

1. `submit_C3_B45K_RIKS_SOLVE.pbs` should launch Abaqus exactly once under the N2 execution guard with a 7200 s **unique-accepted-increment** inactivity watchdog and a 28500 s wall cap, so that a solver that keeps accepting increments is allowed to run while a genuinely stalled one is killed.
2. The watchdog should kill the job only if the STA shows **no new accepted (step, inc) key for 7200 s**.
3. On termination it should write an honest exec record (reason, return code, descendant status) for triage.
4. The intent is a *safety* net. A path error must not be able to look like a numerical stall.

## Implemented

Source: `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/n2_execution_guard.py` (671 lines, sha256 `E862C18E...BDE21`, byte-identical to the deployed copy).

### `parse_unique_accepted_sta_increments(sta_path)` (lines 56-76)

```python
if not sta_path or not os.path.isfile(sta_path):
    return []
```

- A **missing STA silently returns `[]`**. No warning, no log line, no exception, no flag, no distinction between "file absent", "path wrong", "file empty" and "no accepted increments yet".
- A directory or unreadable path also returns `[]` (isfile false).
- Rows are only counted when `len(toks) >= 6`, `toks[0]` and `toks[1]` are digits, and `toks[2]` (after stripping a trailing `U`) is a pure digit. So `1U/2U/3U` attempts are correctly skipped, duplicates are de-duplicated, and the returned order is file order.
- There is **no `try/except`** around `open()`: a file that exists but cannot be opened raises out of the watchdog loop (a different, unhandled failure mode).

### `monitor_hpc_command_with_unique_increment_watchdog(...)` (lines 124-215)

- `last_accepted_epoch = launch_epoch` (line 141) - the inactivity clock starts at launch, not at the first observed increment.
- Loop (lines 171-184): every `poll_interval_s` (2 s) it calls the parser; only `len(uniq) > last_unique_count` refreshes `last_accepted_epoch`. With the wrong path, `uniq` is always `[]`, `last_unique_count` stays 0, so the timer **can only expire** - the job is guaranteed to die at `launch + inactivity_limit` (+ one poll + kill time).
- The reason string is chosen purely from which `if` fired; there is **no state that says "the monitored STA was never resolvable"**. So a missing path produces exactly the same reason as a true numerical stall.
- Nothing about `sta_path` is logged: the stdout log records only launch UTC and the wrapped command. The exec record (lines 196-211) has no `sta_path`, no `resolved_sta_path`, no `sta_missing` field, and re-parses the same bad path for `unique_accepted_increments_observed` - so the record says `0` even when hundreds of increments exist.
- Wall guard: `total_wall_limit_s` (28500 s from the PBS) was never reached.
- `--no-sta-watchdog` would have disabled the check (`enforce_accepted_increment_watchdog=False`), but the PBS did not pass it.

### Deployed invocation (`submit_C3_B45K_RIKS_SOLVE.pbs` lines 85-93, deployed sha256 `706F0FD0...8D250`, identical to local)

```
--work-dir "${STAGE_DIR}"                          # .../c3b45k_riks_solve_1428866.mmaster02/stage
--sta-path "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE.sta" # .../c3b45k_riks_solve_1428866.mmaster02/C3_B45K_RIKS_SOLVE.sta
```

Abaqus writes `C3_B45K_RIKS_SOLVE.sta` into its cwd = `STAGE_DIR`. The monitored path is one directory above and **never existed**. Note the inconsistency inside the same command: `--work-dir` already contains `/stage`, `--sta-path` does not.

### `_kill_process_group_verified(proc)` (lines 79-121)

- POSIX: `os.setsid` at spawn (line 154) -> own process group. `os.killpg(pgid, SIGTERM)`, poll up to 2.0 s, then `os.killpg(pgid, SIGKILL)`, poll up to 5.0 s; returns `True` on early `ProcessLookupError`, `False` if the group is still alive after the 5 s.

## Observed

All values below were read from the cluster with the guarded SSH wrapper, read-only.

### A. The recorded reason is wrong (verified)

| Evidence | Value |
|---|---|
| exec record `timed_out_reason` | `UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_7200.000s` |
| exec record `unique_accepted_increments_observed` | `0` |
| **actual unique accepted (step, inc) in the real STA** | **534** (0 duplicates) |
| step 1 | inc 1 .. 62 |
| step 2 | inc 1 .. 472 |
| last accepted | **(2, 472)** |
| rejected attempts in STA | 33 rows (`31 x 1U`, `1 x 2U`, `1 x 3U`) |
| STA lines | 572 = 534 accepted + 33 rejected + 5 header lines |

The parser and the counting method agree with the STA row syntax: the count of accepted rows equals the count of unique keys, so the record's `0` can only come from the wrong path, not from parsing.

### B. Timeline (verified)

| Event | Value |
|---|---|
| launch_epoch 1797385445.137 | 2026-12-16 01:44:05Z = **02:44:05 CET** (matches stdout `# Launch UTC: 2026-12-16T01:44:05Z` and PBS start 02:44:00) |
| inactivity deadline = launch + 7200 | 03:44:05Z = **04:44:05 CET** |
| exit_epoch 1797392653.102 | 03:44:13Z = **04:44:13 CET** (`wall_s = 7207.96 s = 7200 + 7.96`) |
| STA mtime | 04:43:59.736 CET |
| DAT mtime | 04:43:59.656 CET |
| energy CSV mtime | 04:43:54.095 CET |
| ODB mtime | 04:44:04.341 CET |
| MSG mtime | 04:44:06.093 CET |
| obittime (coordinator) | 04:44:18 CET (5 s after the exit record; report propagation) |

**The STA was still being written ~5 s before the watchdog deadline and ~13 s before the exit record.** The kill is not a consequence of inactivity; the inactivity is a consequence of the watchdog never seeing the file.

### C. Solver state at termination (verified from DAT/MSG/STA/CSV)

- STA ends at `2 472 1 0 3 3 0.0145 3.811e-05 R` (accepted).
- DAT has 535 `SUMMARY` blocks = 1 `JOB TIME SUMMARY` + increment summaries 1..472; the last is `INCREMENT 472 SUMMARY`, `CURRENT LOAD PROPORTIONALITY FACTOR 1.4534E-02`, `TOTAL ARC LENGTH 0.802`, `INCREMENT OF ARC LENGTH 1.742E-07`.
- MSG, last increment header (line 53997 of 54062): **`INCREMENT 473 STARTS. ATTEMPT NUMBER 1`** - the solver had already begun the next increment when it was killed. MSG tail is the inc-473 iteration 2 linear solve, with `FORCE EQUILIBRIUM NOT ACHIEVED WITHIN TOLERANCE` from iteration 1.
- MSG has 0 `***ERROR`, 0 eigen/bifurcation lines, 2363 equilibrium iterations, 1262 `NOT ACHIEVED` messages, 12 cutback markers.
- DAT has 0 `***ERROR` and no negative-eigenvalue / limit-point / critical messages.
- `uel_energy_balance.csv` has 535 lines (header + 534 rows), last row `2, 472, ... E_elastic 5.2571711E-02, E_fracture 8.3450967E-02, E_total 1.3602268E-01` - the UEL wrote one row per accepted increment, exactly matching the STA. Independent confirmation of 534 accepted increments.

### D. Arc-length behaviour (observation, not a diagnosis)

| inc | total arc length | increment of arc length |
|---|---|---|
| 100 | 0.183 | 2.000E-03 |
| 200 | 0.383 | 2.000E-03 |
| 300 | 0.583 | 2.000E-03 |
| 350 | 0.683 | 2.000E-03 |
| 400 | 0.775 | 1.688E-03 |
| 410 | 0.793 | 7.500E-04 |
| 420 | 0.800 | 5.339E-04 |
| 430 | 0.802 | 1.203E-04 |
| 440 | 0.802 | 2.709E-05 |
| 450 | 0.802 | 6.102E-06 |
| 460 | 0.802 | 1.375E-06 |
| 470 | 0.802 | 7.741E-08 |
| 472 | 0.802 | 1.742E-07 |

LPF kept rising while the increment shrank: 1.4140E-02 at inc 458 -> 1.4534E-02 at inc 472. The arc length saturated at 0.802 and the increments collapsed by ~4 orders of magnitude (2e-3 -> 1.7e-7), with 33 rejected attempts. This is the signature one also sees approaching a limit/critical point or a very ill-conditioned region - **reported as an observation only**. There are no Abaqus bifurcation/eigenvalue messages, the last increment was accepted, and increment 473 had started, so **no numerical failure is demonstrated**. Equally, this is not a hung process: `cpupercent 97`, `cput 01:54:08 / walltime 02:00:11 = 95%` CPU, and the STA/DAT/CSV were all advancing.

### E. Return code convention (verified)

- `proc.returncode == -9` is Python's convention for "terminated by signal 9" (`-SIGKILL`). The only SIGKILL in this run is line 111 of `_kill_process_group_verified`, which is reached only after `SIGTERM` and a 2 s grace.
- Corroboration: stdout log contains `*** ABAQUS/standard rank 0 terminated by signal 15` - SIGTERM was delivered and handled by Abaqus - followed by `*** ERROR CATEGORY: ELEMENT LOOP` (Abaqus's reaction to the termination, **not** a numerical error) and `# TERMINATED_BY_WATCHDOG: ... (descendants_dead=False)`.
- PBS `Exit_status 247 = 256 - 9` (PBS encodes a signalled job as 256 - signal). Confirmed arithmetically. The PBS accounting record itself can no longer be re-read: `qstat 1428866` now returns `Unknown Job Id 1428866.mmaster`, so the coordinator's PBS figures are accepted as given and were not re-derived.

### F. `descendants_verified_dead=false` (verified as consistent with the code)

`False` can only come from the final `return False` (line 121): after SIGKILL, at least one member of the process group still existed for the full 5 s verification window. The timing fits: TERM at ~04:44:05-06, 2 s wait, KILL at ~04:44:07, 5 s verify -> False at ~04:44:12, `proc.wait()` returns, `exit_epoch` 04:44:13. Abaqus had a 10.8 GB ODB and a 55 GB `.stt` to flush; I/O-blocked (`D` state) processes cannot disappear until their I/O completes, and `killpg(pgid, 0)` keeps succeeding while any member exists. This is an honest record of "not verified dead in 5 s", not proof that a process survived forever. A read-only `ps -u pr21vyci` at forensics time shows **no surviving abaqus/C3_B45K processes**, so they did eventually exit. The code does not record which PIDs were still alive, so that part cannot be reconstructed.

## Why it matters

- The job consumed an authorised single forward-solve allowance (1 submission, 0 retries) and 2 h of CPU without a numerical failure. The loss is an **orchestration defect**, not a solver defect.
- The exec record actively misleads triage: `unique_accepted_increments_observed: 0` plus an `INACTIVITY` reason makes a healthy Riks solve look like a dead one. Anyone reading only the record would conclude "stalled immediately", which the STA contradicts.
- The same guard is shared by other Mode-I/data-check jobs. Any job whose `--sta-path` does not exactly equal the solver cwd + job name is exposed to the same guaranteed kill at launch + inactivity limit.
- It also matters that the solver was near-critical: the arc-length increments were ~1.7e-7, so the remaining useful work was small per increment but the load factor was still increasing. Whether it would have converged to a useful endpoint is unknown.

## Investigated

- Full read of the deployed/local `n2_execution_guard.py` (671 lines) - parser, monitor, kill path, exec-record fields, CLI.
- Remote inventory of the attempt dir and stage dir; confirmed **no `.sta` exists at attempt level** (only `LAUNCH_IDENTITY.json`, `exec_record.json`, `stdout.log`, `stage/`).
- STA accounting with awk over the real file (534 accepted / 33 rejected / 0 duplicates / last (2,472)).
- DAT `INCREMENT n SUMMARY` extraction for LPF and arc length across the whole run (first 8 and last 15 summaries, plus samples 50..472).
- MSG: last increment header, tail, error/eigen/cutback markers.
- `uel_energy_balance.csv`: row count and last row, cross-checked against the STA.
- Launch/exit epochs converted to UTC and compared against file mtimes and obittime.
- `qstat 1428866` (now purged) and `ps -u pr21vyci` for surviving processes.
- Artifact hashes for the run dir, stage dir and local reference copies.
- Local reference: `results/validation/case3_orchestration/watchdog_sta_path_defect_v1/n2_watchdog_sta_resolution_corrected.py` (an isolated, **not deployed** proposal) and its regression tests - they describe exactly this defect and are consistent with what was measured here.

## What improved

- The failure is now attributed from authentic artifacts, not from the exec record: **534 unique accepted increments, last (2,472), STA written 5 s before the deadline**, versus a record that says 0.
- The exact defect is localised to one line of the PBS (`--sta-path "${ATTEMPT_DIR}/..."` instead of `"${STAGE_DIR}/..."`) plus the silent `return []` in the parser and the missing STA state in the exec record.
- A corrected, tested proposal already exists locally (`n2_watchdog_sta_resolution_corrected.py`, sha256 `8105AFEE...1736`, tests `833B19C5...2019`): bounded path resolution, a separate `WATCHDOG_STA_UNRESOLVED_AFTER_...` reason after a grace period, and `resolved_sta_path` / `sta_path_defect_detected` fields in the record. It is **not deployed** and was not deployed by this task.
- Everything needed for a re-analysis is preserved: ODB, STT, RES, MDL, DAT, MSG, STA, CSV.

## What remains unresolved

1. **Whether the solve would have converged.** The arc-length increment collapse to 1.7e-7 at constant arc length 0.802 may indicate a limit point or a badly conditioned path. Not decidable from DAT/MSG alone; the ODB holds the state at inc 472.
2. **PBS accounting record.** The job has been purged (`Unknown Job Id`), so `Exit_status 247`, `cput`, `walltime`, `cpupercent` cannot be re-read now; they are taken from the coordinator.
3. **Which descendant survived the 5 s window.** Not recorded by the guard; the PIDs were not captured. Not recoverable.
4. **When the `.sta` last grew relative to inc 473.** The STA mtime (04:43:59.7) is the last write; MSG shows inc 473 started. Per-increment timestamps do not exist, so "how long the final increments took" cannot be measured.
5. **ODB / STT integrity.** 10.8 GB ODB and 55 GB STT were not hashed (impractical for read-only forensics); they are preserved untouched, but their checksums are not recorded here.
6. **Whether other deployed jobs use the same wrong `--sta-path` pattern.** Out of scope for this read-only task (no whole-tree search); the defect class is shared because the guard is shared.

---

## Artifact register (all PRESERVED)

| Artifact | Path | sha256 | Status |
|---|---|---|---|
| exec record | `/scratchtemp/pr21vyci/runs/mode1_c3_b45k_riks_prep_v1/attempts/c3b45k_riks_solve_1428866.mmaster02/C3_B45K_RIKS_SOLVE_exec_record.json` | `3B84869AF1AE7B7C618CDD8B71FA70C4CC058AB2CB49B93AA2624DE6EB26BCAA` | PRESERVED |
| watchdog stdout | `.../c3b45k_riks_solve_1428866.mmaster02/C3_B45K_RIKS_SOLVE_stdout.log` | `B91B0871CC7C22EEC5C34A2453A1EC912A8C27BF87EF62484FA5748D331169A3` | PRESERVED |
| launch identity | `.../c3b45k_riks_solve_1428866.mmaster02/C3_B45K_RIKS_SOLVE_LAUNCH_IDENTITY.json` | `4261434E44BF1405D6AE2EFC137491767183D6722DDC2F7AFFBC048E745082F1` | PRESERVED |
| STA | `.../stage/C3_B45K_RIKS_SOLVE.sta` | `8F13ABB2E28E56FBB33E7893B0A22E2013F3CAB83E3E5CA9F178D04C32FE4F14` | PRESERVED |
| DAT | `.../stage/C3_B45K_RIKS_SOLVE.dat` | `424A8BF95ED475F1591D6A772906F9654813976D4903DCD0ACFDBD5BD004A594` | PRESERVED |
| MSG | `.../stage/C3_B45K_RIKS_SOLVE.msg` | `1F84DF64CA2181247A39286661153D4A01EE0C938B98BC2A16B64028C48AC90B` | PRESERVED |
| ODB (10,803,478,528 B) | `.../stage/C3_B45K_RIKS_SOLVE.odb` | not hashed (size) | PRESERVED |
| STT (55,118,488,784 B) | `.../stage/C3_B45K_RIKS_SOLVE.stt` | not hashed (size) | PRESERVED |
| RES | `.../stage/C3_B45K_RIKS_SOLVE.res` | not hashed | PRESERVED |
| MDL | `.../stage/C3_B45K_RIKS_SOLVE.mdl` | not hashed | PRESERVED |
| UEL energy CSV | `.../stage/uel_energy_balance.csv` | `FB408DF2765A1C106707CC718FE8F9C2F3F4E87D2261B7B1FA45E6A9350A73F4` | PRESERVED |
| lock file | `.../stage/C3_B45K_RIKS_SOLVE.lck` | `F1B439311B5C2CDD0ACFBB41B9627D49F388832086F489CD6D306AD86A6749E7` | PRESERVED |
| command file | `.../stage/C3_B45K_RIKS_SOLVE.com` | `C02B78C19B7299F1CEC01914BD7A509F357AB5A14062E1EA6E4C8ADF3D3547F4` | PRESERVED |
| deployed guard | `.../stage/n2_execution_guard.py` | `E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21` | PRESERVED |
| executed INP | `.../stage/PK_C3_B45K_RIKS.inp` | `B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9` | PRESERVED |
| executed UEL | `.../stage/f42_mixed_uel.for` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | PRESERVED |
| PBS stdout log | `/scratchtemp/.../mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE.log` | `7B6B799462103A043AAB5363C18B670EEA4B1921A4F6C99A94E3129AAFC06392` | PRESERVED |
| deployed PBS | `/scratchtemp/.../mode1_c3_b45k_riks_prep_v1/submit_C3_B45K_RIKS_SOLVE.pbs` | `706F0FD08C60B2C200C1F3544095B9738F74A050BDF24BF2F1595EAE7F48D250` | PRESERVED |
| local guard | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/n2_execution_guard.py` | `E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21` | PRESERVED |
| local PBS | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/submit_C3_B45K_RIKS_SOLVE.pbs` | `706F0FD08C60B2C200C1F3544095B9738F74A050BDF24BF2F1595EAE7F48D250` | PRESERVED |
| local INP | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/PK_C3_B45K_RIKS.inp` | `B3E2494AD4953AC9F0C2A9DFBDB09CD77BAB1CB80F123B0DAB74DE215EE632C9` | PRESERVED |
| local UEL | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/f42_mixed_uel.for` | `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6` | PRESERVED |
| solve binding | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/case3_standalone_solve_binding.py` | `D0F757A85F1666C2CD9EF0FE7CFF3EEDD5F5D722288440FEC2CF561B6A8C77D0` | PRESERVED |
| notifications | `models/pandey_kumar_mode1/327_c3_b45k_riks_prep/job_notifications.sh` | `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11` | PRESERVED |
| corrected proposal (not deployed) | `results/validation/case3_orchestration/watchdog_sta_path_defect_v1/n2_watchdog_sta_resolution_corrected.py` | `8105AFEE9CF86713A2F3FB70FF9C35EA8DEC81C2B1F5A7F02A2E9A30F6291736` | PRESERVED |
| proposal tests | `results/validation/case3_orchestration/watchdog_sta_path_defect_v1/test_watchdog_sta_resolution.py` | `833B19C5A8644C348BD7BB14ECBC6AE286D0DBB5D40684505BBD7D18600F2019` | PRESERVED |
| earlier monitor record | `results/validation/case3_orchestration/HPC_MONITOR_1428866_1429020_20261215.json` | `3146B9B4DC1E6C2AB2F8E947F25388CF29D5046BFAE7B9ECB467441AEB07658E` | PRESERVED |
| unrelated job | 1424916 | - | NOT TOUCHED |
