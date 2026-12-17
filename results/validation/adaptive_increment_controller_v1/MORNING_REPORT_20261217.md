# Morning Report — PBS Queue Investigation & Lane A/B Status (2026-12-17 06:15 CET)

- **Date / Time (CET)**: `2026-12-17 06:15–06:30 CET`
- **Agent / Model Used**: `gemini-antigravity` / `Gemini 4 Hydrogen (High)`
- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3` (starting commit `6a057f6747ccdce85eb215dc7adbc8174474e3ed`)
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`, `master_goal_complete = false`)
- **Evidence JSON**: `results/validation/adaptive_increment_controller_v1/QUEUE_INVESTIGATION_20261217_0615.json`

---

## 1. Queue Investigation Findings (`qmgr` / `qstat -Qf` / `pbsnodes -av` / `id pr21vyci`)

**User `pr21vyci` POSIX/ACL groups** (`id pr21vyci`):
`t2-dg-role_student`, `t2-dg-role-hpc_hw_kieferams`, `t2-dg-role-hpc_teaching`, `t2-dg-role-hpc_user`, `t2-dg-role_staff`, `t2-dl-rights-hpc_hw_kieferams`, `t2-dl-rights-hpc_gaussian`, `t2-dg-role-hpc_gaussian`, `t2-dl-rights-hpc_teaching`, `t2-dl-rights-hpc_user`.

| Queue | Type / Priority | `from_route_only` & Route Queue | `acl_groups` vs `pr21vyci` | Walltime / Mem Limits | `default_chunk.Qlist` Eligible Nodes | Step-2 Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`normal_imfdfkmq`** | Execution / `1000` | `True` (from `entry_imfdfkmq`) | `t1-dl-rights-hpc_administratoren, t2-dl-rights-hpc_hw_kieferams` -> **YES** | `walltime <= 336:00:00`, no queue mem cap | **`mnode097`–`mnode106` ONLY** (10 `extension2` fat nodes, 16 CPUs / 748 GB each): `mnode097`–`105` at `16/16` CPUs, `mnode106` `offline` (`0` free CPUs) | Saturated (`9` running, `7` queued, `4` held) |
| **`short_imfdfkmq`** (preferred) | Execution / `50` | `True` (from `entry_imfdfkmq`; `route_destinations = normal_imfdfkmq,short_imfdfkmq`) | `t1-dl-rights-hpc_administratoren, t2-dl-rights-hpc_hw_kieferams, t2-dl-rights-hpc_user` -> **YES** | `walltime <= 12:00:00`, no queue mem cap | **`mnode097`–`mnode106` ONLY** — exact same 10 fat nodes (`0` free CPUs on `mnode097`–`105`, `mnode106` `offline`) | **UNUSABLE**: restricted to the exact same saturated fat-node set, and `entry_imfdfkmq` routes `pr21vyci` to `normal_imfdfkmq` first |
| **`normal_imfdcpuq`** | Execution / `1000` | `True` (sole route source: `entry_imfdq`) | Execution queue has no ACL; **`entry_imfdq` enforces `acl_groups = t2-dl-rights-hpc_hw_schwarze`** -> **NO (`pr21vyci` lacks `t2-dl-rights-hpc_hw_schwarze`)** | No queue override (`server max 504:00:00`) | `mnode089`–`mnode096` (8 `main` general nodes, 40 CPUs / ~181 GB each; `mnode090`, `091`, `093`, `094` `free` at `0/40` CPUs) | **UNUSABLE**: `pr21vyci` cannot submit via `entry_imfdq` and cannot bypass `from_route_only = True` |

**Conclusion (Step 3 Triggered)**: Neither `short_imfdfkmq` nor `normal_imfdcpuq` satisfies the Step 2 criteria. Per task Step 3, **0 queue-variant packages were generated, 0 new PBS jobs were submitted, and 0 `qmove`/`qdel` calls were executed**.

---

## 2. New PBS IDs, Monitored Job Status & Duplication Status

- **New PBS IDs Submitted**: `NONE` (`0` new submissions; `0` retries).
- **Duplication Status of Original Queued Jobs**: `NO_DUPLICATES_CREATED` — the original 4 jobs remain untouched as the sole active submissions:
  - **`1429337.mmaster02`** (Lane A, `PK_C1_C00_EXP5R1_DONOR_V4`, 1 CPU / 16 GB / 2h): **`Q`** in `normal_imfdfkmq`, `eligible_time = 13:42:51`, `estimated.start_time = Mon Dec 28 14:34:22 2026`, `comment = Not Running: Placement set is too small: Insufficient amount of resource: Qlist (...)`.
  - **`1429358.mmaster02`** (Lane B, `PK_EXP5R1_PATCH_RESTART_V1_DC`, 1 CPU / 16 GB / 1h): **`Q`** in `normal_imfdfkmq`, `eligible_time = 09:45:41`, `estimated.start_time = Mon Dec 28 14:34:22 2026`.
  - **`1429359.mmaster02`** (Lane B, `PK_C2_C00_EXP5R1_DONOR_DC`, 1 CPU / 16 GB / 1h): **`Q`** in `normal_imfdfkmq`, `eligible_time = 09:45:19`, `estimated.start_time = Mon Dec 28 14:34:22 2026`.
  - **`1429361.mmaster02`** (Lane B, `PK_C4_EXP5R1_SEVENHOLE_DONOR_DC`, 1 CPU / 16 GB / 1h): **`Q`** in `normal_imfdfkmq`, `eligible_time = 09:44:59`, `estimated.start_time = Mon Dec 28 14:34:22 2026`.
- **Protected Job Observation (Monitor-Only, Untouched)**:
  - **`1429182.mmaster02`** (`C3_B45K_RIKS_SOLVE_V4`): observed `job_state = F`, `Exit_status = 247`, `exec_host = mnode098/0`, `resources_used.walltime = 07:55:10`, `resources_used.mem = 16777216kb`, `obittime = Wed Dec 16 17:46:01 2026` (untouched).

---

## 3. DATACHECK, Donor Gate (`G_CKPT_01..06`) & Offline Stage-2 Readiness

- **DATACHECK & Donor Results**: `PENDING / NOT RUN` — all 4 jobs remained `Q` overnight; no `.dat`, `.sta`, `.msg`, `G0_EXP5_DATACHECK_RECEIPT.json`, or donor snapshots exist on cluster to harvest, and `G_CKPT_01..06` could not execute.
- **Stage-2 SOLVE Offline Preparation Status (Verified On Disk)**:
  All 4 Stage-2 SOLVE packages already exist offline on disk with 100% file SHA-256 parity (`files_ok = True`), currently targeting `entry_imfdfkmq` (note that `preflight_package49_authorization.py` live `V11_R1` currently registers only `P0 V4 SOLVE` and the 3 Stage-1 DATACHECKs; the 3 Lane B Stage-2 SOLVEs await Stage-1 DC pass, controller registration, and independent review):
  1. `P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json` (`3B5981F1...`, 2h, 1 CPU / 16 GB; already queued as `1429337.mmaster02`)
  2. `G0_exp5_r1_restart_parity_v1/solve/M1_PK_EXP5R1_PATCH_RESTART_V1_MANIFEST.json` (`76125EBF...`, 1h, 1 CPU / 16 GB; PBS `AAEC78C3...` binds all 7 `1429277` predecessor files)
  3. `P1_case2_c00_exp5_r1_donor/solve/M1_PK_C2_C00_EXP5R1_DONOR_MANIFEST.json` (`E72E500C...`, 4h, 1 CPU / 16 GB)
  4. `P2_case4_exp5_r1_seven_hole/solve/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_MANIFEST.json` (`97E01174...`, 4h, 1 CPU / 16 GB)

---

## 4. Informational Cluster Alternatives Observed (Not Whitelisted / Not Submitted)

Read-only `qstat -Qf` and `pbsnodes -aSj` show two non-`imfdfkmq` paths accessible to `pr21vyci` via `t2-dl-rights-hpc_user` (currently **NOT** whitelisted in `Invoke-Mode1Execution.ps1` / `Submit-Mode1Batch.ps1` / `mode1_execution_gate.py` / `preflight_package49_authorization.py` and outside this task's authorized queue pair):
1. **`entryq -> shortq`**: `entryq` permits `t2-dl-rights-hpc_user`; `shortq` allows `walltime <= 12:00:00`, `ncpus <= 2100` (`1,221` assigned, `1` queued, `14` running), and runs on general `main` nodes `mnode001`–`mnode096` + fat nodes (`mnode027`, `mnode044`, `mnode088`, `mnode090`, `mnode091`, `mnode093`, `mnode094` each `free` with `40/40` CPUs and `181 GB` RAM; `mfatnode005` `free` with `64/64` CPUs and `748 GB` RAM).
2. **`testq`** (direct execution, `from_route_only = False`): permits `t2-dl-rights-hpc_user`, `walltime <= 04:00:00`, `ncpus <= 540`, currently `0` queued / `0` running, and includes `mfatnode005` (`64/64` CPUs free) and `mfatnode002` (`37/40` CPUs free) in addition to `mnode097`–`106`.

---

## 5. Exact Next Owner Decision Needed

1. **Choose Queue Recovery Path**:
   - **Option A (Recommended for immediate execution)**: Authorize bounded queue-variant packages and controller queue-whitelist expansion (`entryq` -> `shortq`, 12h max walltime, covering 1h DCs, 2h Case-1 V4 donor, and 4h Case-2/Case-4 SOLVEs; or `testq` <= 4h) subject to independent bridge review, AND explicitly decide whether to keep or `qdel` the stalled `normal_imfdfkmq` jobs (`1429337`, `1429358`, `1429359`, `1429361`, estimated start `2026-12-28`).
   - **Option B**: Wait in `normal_imfdfkmq` for `mnode097`–`105` capacity to free (or request cluster admin `t2-dl-rights-hpc_hw_schwarze` / `normal_imfdcpuq` group access).
2. **Stage-2 SOLVE Decision**: Remains deferred until Stage-1 DATACHECKs complete and pass, and owner explicitly authorizes Stage-2 SOLVE review/submission.

All preserved baselines (Lane A code, `EXP_V5_R1` `40D3803C...`, `FIX-13`, frozen UEL `CE8D5EDC...`, tolerances, and protected/queued jobs) remain untouched. Master goal remains **`OPEN`**.
