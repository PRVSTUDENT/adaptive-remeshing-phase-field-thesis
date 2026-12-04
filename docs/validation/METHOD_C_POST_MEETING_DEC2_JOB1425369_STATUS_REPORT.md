# Job 1425369.mmaster02 (`PK_C3_SENS_W15`) Status Report — Post-Panasas Filesystem Restoration Check

**Checked At:** `2026-12-04 13:36 CET`  
**Goal / Task:** `METHOD_C_POST_MEETING_DEC2_V1` / `METHOD-C-POST-MEETING-DEC2-V1`  
**Dispatch Reference:** `HND-METHOD-C-POST-MEETING-DEC2-003`  
**Machine-Readable Snapshot:** `results/validation/post_meeting_dec2/job1425369_status_20261204.json`  
**Frozen UEL:** `models/pandey_kumar_mode1/f42_mixed_uel.for` (`SHA-256: CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`, bitwise unchanged)

---

## 1. Executive Status Verdict

- **Job `1425369.mmaster02` (`PK_C3_SENS_W15`) Status:** **`RUNNING (R)`** on `mnode001/1` (`longq`, 1 CPU, 8 GB, `96:00:00` walltime limit).
- **Survived `$SCRATCH` Restoration:** **YES.** On `mlogin01`, `$SCRATCH` now resolves to `/scratch/pr21vyci` (confirmed via `echo SCRATCH=$SCRATCH`). However, Job `1425369.mmaster02` executes from its explicit run directory `/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15/`, which remains mounted and writable. The job is actively computing at **`99%` CPU** and writing live solver output (`.dat`, `.msg`, `.sta`, `.odb`, `uel_energy_balance.csv` updated at `2026-12-04 13:36 CET`).
- **Elapsed Time:** **`44:30:22`** walltime elapsed (started `2026-12-02 17:03:50 CET`, `51:29:38` remaining of `96:00:00` limit); CPU time **`44:06:05`**.
- **Latest Completed Cycle:** **Cycle 12** (`PK_METHOD_C_CASE3_CYCLE12_state.json`, completed `2026-12-04 01:35 CET`, terminal `u2 = 0.123867 mm`, `RF2 = 1.314578 kN`). Total completed state files: 13 (`COARSE_JOB1` + Cycles 1–12).
- **Currently Active Cycle:** **Cycle 13** (`PK_METHOD_C_CASE3_CYCLE13`, started `2026-12-04 01:38 CET`; `24,592` physical elements / `73,776` layered elements / `73,762` model variables). Actively advancing through Step 2 (`Inc 3843` in `.sta` -> `Inc 3846` -> `Inc 3857` in `.dat` during inspection; `u2 = 0.123968 mm`, `RF2 = 1.314321 kN`, LPF `6.7905E-03`).
- **Actions Taken Per Goal Rules:**
  - **Task 1 (`TASK-1-CHECK-JOB-1425369-STATUS`):** **COMPLETE.** Job `1425369` was left **completely untouched** (not killed, not resubmitted, no files modified in `/scratchtemp`).
  - **Task 2 (`TASK-2-HANDLE-JOB-OUTCOME`):** **SKIPPED** (job is `RUNNING`). Zero new PBS submissions; cumulative PBS count remains **109**.
  - **Task 3 (`TASK-3-COMPLETE-SENSITIVITY-COMPARISON`):** **WAITING / PENDING** completion of `1425369.mmaster02` (no comparison fabricated).
  - **Queue Cleanup Verification:** `qstat -u pr21vyci` shows **only** `1425369.mmaster02`. Superseded Job `1425353.mmaster02` is already cancelled and absent from the queue (per commit `868341447`). PBS `1424916` was not touched.

---

## 2. Raw Scheduler & Filesystem Evidence (`2026-12-04 13:36 CET`)

### 2.1 `$SCRATCH` and `qstat -u pr21vyci`

```text
SCRATCH=/scratch/pr21vyci

mmaster02:
                                                            Req'd  Req'd   Elap
Job ID          Username Queue    Jobname    SessID NDS TSK Memory Time  S Time
--------------- -------- -------- ---------- ------ --- --- ------ ----- - -----
1425369.mmaste* pr21vyci longq    PK_C3_SEN* 237954   1   1    8gb 96:00 R 44:30
```

### 2.2 Selected `qstat -fx 1425369.mmaster02` Fields

```text
Job Id: 1425369.mmaster02
    Job_Name = PK_C3_SENS_W15
    resources_used.cpupercent = 99
    resources_used.cput = 44:06:05
    resources_used.mem = 8388608kb
    resources_used.ncpus = 1
    resources_used.vmem = 7740352kb
    resources_used.walltime = 44:30:22
    job_state = R
    queue = longq
    exec_host = mnode001/1
    stime = Wed Dec  2 17:03:50 2026
    mtime = Fri Dec  4 13:34:15 2026
    Output_Path = mlogin01.cluster:/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15/pbs_execution.log
    Error_Path = mlogin01.cluster:/home/pr21vyci/PK_C3_SENS_W15.e1425369
    Join_Path = oe
    Resource_List.walltime = 96:00:00
```

> **Note on `.o`/`.e` Log Files:** Because PBS Pro spools merged stdout/stderr locally on `mnode001` until job exit (`Join_Path = oe`), neither `pbs_execution.log` nor `/home/pr21vyci/PK_C3_SENS_W15.e1425369` is staged back yet while the job is running. Live progress is directly verified from the Abaqus `.sta`, `.dat`, `_state.json`, and `uel_energy_balance.csv` files in `/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15/`.

### 2.3 Scratch Footprint (`du -sh`)

- Total run directory size: **`7.9G`** (`/scratchtemp/pr21vyci/runs/post_meeting_dec2/case3_sensitivity_w15`).
- Active `PK_METHOD_C_CASE3_CYCLE13.odb`: `7,606,370,304` bytes (`~7.08 GiB`); retained prior `PK_METHOD_C_CASE3_CYCLE12.odb`: `455,114,544` bytes (`~434 MiB`). All ODBs from Cycles 0–11 were already purged automatically by the orchestrator.

### 2.4 Active Cycle 13 Tail Evidence (`.sta`, `.dat`, `uel_energy_balance.csv`)

```text
--- PK_METHOD_C_CASE3_CYCLE13.sta (tail) ---
   2  3839   1     0     4     4             0.00678    7.028e-07             R
   2  3840   1     0     4     4             0.00678    1.057e-06             R
   2  3841   1     0     4     4             0.00678    1.585e-06             R
   2  3842   1     0     4     4             0.00679    2.378e-06             R
   2  3843   1     0     4     4             0.00679    2.818e-06             R

--- PK_METHOD_C_CASE3_CYCLE13.dat (tail) ---
                                INCREMENT  3846 SUMMARY
     CURRENT LOAD PROPORTIONALITY FACTOR         6.7905E-03
     TOTAL ARC LENGTH    93.9    , INCREMENT OF ARC LENGTH   1.250E-02
    999999      1.2396791E-01  1.3143196E+00

--- uel_energy_balance.csv (tail, mtime Dec 4 13:36) ---
   2,  3845,  0.94904862E+02,  0.93904862E+02,  0.81466714E-01,  0.15149440E+00,  0.23296111E+00
   2,  3846,  0.94917362E+02,  0.93917362E+02,  0.81466723E-01,  0.15149440E+00,  0.23296112E+00
   2,  3847,  0.94936112E+02,  0.93936112E+02,  0.81466737E-01,  0.15149440E+00,  0.23296114E+00
```

---

## 3. Cycle-by-Cycle Progression Observed So Far (Cycles 0–13)

Extracted read-only from `PK_METHOD_C_CASE3_COARSE_JOB1.dat` and `PK_METHOD_C_CASE3_CYCLE1..13.dat`:

| Cycle | Status | Physical Elements | Layered Elements | Solver Wall (s) | `N_RP` Rows | Peak `RF2` (kN) | Final `u2` (mm) | Final `RF2` (kN) |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 (Coarse) | Completed (`Dec 2 17:05`) | 4,671 | 14,013 | 103 | 63 | **4.331822** | 0.056110 | 4.241979 |
| 1 | Completed (`Dec 2 17:15`) | 7,243 | 21,729 | 580 | 206 | 3.900647 | 0.060014 | 3.679528 |
| 2 | Completed (`Dec 2 17:33`) | 8,732 | 26,196 | 1,013 | 315 | 3.671619 | 0.070026 | 3.158706 |
| 3 | Completed (`Dec 2 18:00`) | 10,580 | 31,740 | 1,550 | 402 | 3.123399 | 0.080002 | 2.589051 |
| 4 | Completed (`Dec 2 18:46`) | 13,041 | 39,123 | 2,727 | 574 | 2.528430 | 0.090011 | 1.997443 |
| 5 | Completed (`Dec 2 19:33`) | 15,290 | 45,870 | 2,744 | 512 | 1.969729 | 0.100005 | 1.700145 |
| 6 | Completed (`Dec 2 20:21`) | 17,220 | 51,660 | 2,758 | 434 | 1.678596 | 0.110011 | 1.566531 |
| 7 | Completed (`Dec 2 20:31`) | 17,981 | 53,943 | 534 | 68 | 1.531932 | 0.123228 | 1.323347 |
| 8 | Completed (`Dec 2 20:55`) | 25,203 | 75,609 | 1,346 | 145 | 1.312990 | 0.123258 | 1.307752 |
| 9 | Completed — max inc 5,000 (`Dec 3 10:41`) | 24,514 | 73,542 | 49,376 | 5,001 | 1.312016 | 0.123359 | 1.310068 |
| 10 | Completed (`Dec 3 11:06`) | 24,286 | 72,858 | 1,409 | 174 | 1.312605 | 0.123431 | 1.312331 |
| 11 | Completed — max inc 5,000 (`Dec 4 00:55`) | 24,593 | 73,779 | 49,576 | 5,001 | 1.310228 | 0.123519 | 1.310228 |
| 12 | Completed — cutback recovery inc 214 (`Dec 4 01:35`) | 24,551 | 73,653 | 2,254 | 215 | 1.314578 | 0.123867 | 1.314578 |
| **13** | **RUNNING (`Dec 4 01:38` -> active)** | **24,592** | **73,776** | *in progress (~12 h)* | **3,857+** | *1.314321* | *0.123968+* | *1.314321* |

---

## 4. Operational Observation (Transparent Risk Disclosure)

- Cycles 0–7 traversed the first ligament (`u2 = 0.056 -> 0.1232 mm`, peak `RF2 = 4.331822 kN`, matching baseline `1425070` Cycle 0 peak) in ~3.3 hours.
- From Cycle 8 onward, after the far-side hole band was activated (`~24.5k` physical elements), Cycles 9 (`49,376 s`, 5,000 incs), 11 (`49,576 s`, 5,000 incs), and active Cycle 13 (`3,857+` incs, ~12 h so far) have spent ~40 hours advancing through small RIKS arc-length steps (`u2 = 0.1232 -> 0.1240 mm`) near the central-hole re-initiation plateau (`RF2 ~ 1.31 kN`).
- With **`51.5 h` remaining** in the `96:00:00` walltime allocation, Job `1425369.mmaster02` is **left completely untouched** per `TASK-1-CHECK-JOB-1425369-STATUS` and `out_of_scope` rules (`Do NOT kill or resubmit Job 1425369 while it is still RUNNING`). The sensitivity comparison (Task 3) waits until `1425369.mmaster02` reaches a terminal state.
