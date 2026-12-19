# Autonomous Driver v1 Validation Report: Stage A Case 2 V5 PASS, Stage B V1 Failure Diagnostics, V2 Parallel Submissions, and Stage C Case 3 Qualification

**Date:** 2026-12-19  
**Branch / Worktree:** `exp/autonomous-driver-v1` (`D:\Master thesis\autonomous-driver-v1`)  
**Scope:** Single-job Method C external-driver adaptive remeshing (`autonomous_driver_v1.py` + `autonomous_driver_abaqus.py`) using the frozen `EXP_V5_R2` UEL (`SHA-256: 3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`, anchor `22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111`) with unchanged gates (`|RF2 hold jump| <= 5%`, `0` damage/history healing, `0` hanging ties, severance `RF2 <= 5%` of peak).  
**Master Goal Status:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN** pending Stage B V2 completion, Stage C Case 3 execution, and independent review.

---

## 1. Stage A — Case 2 Single-Hole V5 (`1430233.mmaster02`): PASS (`COMPLETED_SEVERANCE`)

### 1.1 PBS Accounting and Terminal Outcome
- **Job ID:** `1430233.mmaster02` (`PK_AUTODRV_C2_SINGLEJOB_EQ_V5`, `entryq -> shortq`, `mnode007/6`)
- **Resources Requested / Used:** `1 CPU, 16 GB, 12:00:00` | `Exit_status = 0`, `walltime = 01:30:04`, `cput = 01:26:21`, `mem = 9,094,448 kb` (`8.67 GiB`), `vmem = 5,087,496 kb`
- **Terminal Status:** `COMPLETED_SEVERANCE` (`RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK`)
- **Evidence Directory:** `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v5/`

### 1.2 Quantitative Verification Summary
| Metric | Observed Value | Gate / Requirement | Status |
|---|---|---|---|
| Accepted / Rejected cycles | `23 / 0` (`0` interrupted) | Monotonic accepted chain | PASS |
| Coarse donor cutoff | Step 1, Inc 184, `u2 = 0.005468 mm`, `max_d = 0.300135` | `max_d >= 0.30` causal trigger | PASS |
| Peak reaction force `RF2_peak` | `0.64037381 kN` (Cycle 2, `u2 = 0.006068 mm`) | Reference peak for severance | Recorded |
| Terminal reaction force `RF2_end` | `0.03133343 kN` (Cycle 23, `u2 = 0.012368 mm`) | `<= 0.032018691 kN` (`5.0%` peak) | **PASS (`4.893%` peak)** |
| Max `|RF2 hold jump|` across Cycles 1–23 | `-4.8989%` (Cycle 16; next largest `-4.255%` at Cycle 17, `-4.1903%` at Cycle 12) | `<= 5.0%` | PASS |
| Damage / history healing (`d`, `H`) | `0 / 0` across all 23 cycles (`min_dd >= -3.73e-9`, `min_dh = 0.0`) | `0` healing violations | PASS |
| Mesh conformity & element counts | `2,906 -> 3,048 -> 3,156 -> 3,310` elements (`2,776 Q4 + 534 T3`, `3,184` nodes), `0` hanging ties | Strict Q4+T3 conformity (`0` ties) | PASS |
| Hole preservation | `1 / 1` hole untouched (`DETECTED_ON_RECEIVER_MESH`) across all 23 cycles | Hole boundary preserved | PASS |
| Crack growth toward/around hole | `nodes(d >= 0.5)`: `0 -> 19 (C3) -> 48 (C5, hole rim reached) -> 84 (C16–C23)` | Forward propagation to severance | PASS |
| Cost breakdown | `4,860.2 s` (`81.0 min`) solver wall / `5,397.7 s` (`89.96 min`) total driver wall; `0.0 s` rejected | Single-job accounting | Recorded |

---

## 2. Stage B V1 Failure Diagnostics (`1430241` & `1430242`) — Preserved Evidence

Both Stage B V1 runs were harvested cleanly (lightweight artifacts only) and preserved without alteration before designing V2 fixes.

### 2.1 Case 1 Single-Edge-Notched Plate V1 (`1430241.mmaster02`): `STOPPED_PHYSICAL_SNAP_EVENT`
- **PBS Accounting:** `Exit_status = 0`, `walltime = 00:59:42`, `cput = 00:57:16`, `mem = 5,788,688 kb` (`5.52 GiB`)
- **Evidence Directory:** `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v1/`
- **Observed Outcome:**
  - Coarse donor (`2,906` el) reached `u2 = 0.006903 mm`, `max_d = 0.370947`, `RF2 = 0.891151 kN`.
  - Cycles 1–7 accepted cleanly (`0` healing, `0` hanging ties) to `u2 = 0.009003 mm`, peaking at `RF2_peak = 1.034827 kN` (Cycle 5) and softening to `RF2 = 0.711576 kN` (`68.76%` peak) at Cycle 7 (`RF2 hold jump = -3.158%`).
  - Cycle 8 breached the `+-5%` hold gate across all 4 attempts (`att01_h0` through `att04_h3`), each reporting an identical Step-1 Hold jump of **`-7.0470%`** (`Inc 1` jump `-0.4511%`, `E_el` jump `-7.2205%`), terminating as `STOPPED_PHYSICAL_SNAP_EVENT` (`1,235.8 s` rejected solver wall).
- **Root Causes Established from Evidence:**
  1. **Statically frozen coarse mesh (`3,264` el across Cycles 1–8):** `case1_v1.json` used `ratio_max_power = 1` with `front_x_mm = 1.0` from Cycle 1, so the mesh never refined further after Cycle 1. On the coarse mesh during unstable brittle softening (`u2 > 0.0087 mm`), 10 staggered Step-1 Hold increments drifted `-0.7%/inc` (`-7.047%` cumulative), whereas previously verified Case 1 C06–C08 refined meshes (`6,735–6,897` el) held within `-0.46%` to `-4.08%` and reached `1.16%` peak severance.
  2. **Incomplete rollback implementation in Driver v1:** On gate breach (`halving_level >= 1`), the original driver only halved Step-2 `advance_mm` while keeping the identical Cycle 7 donor end frame (`inc = 50`, `u2 = 0.009003 mm`), repeating the exact same `-7.047%` Step-1 Hold 4 times.

### 2.2 Case 4 Seven-Hole Plate V1 (`1430242.mmaster02`): `Exit_status = 137` (Cgroup OOM)
- **PBS Accounting:** `Exit_status = 137`, `walltime = 00:40:55`, `cput = 00:37:53`, `mem = 16,777,220 kb` (`16.00 GiB` cgroup limit), `vmem = 17,231,144 kb`
- **Evidence Directory:** `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v1/`
- **Observed Outcome & Root Cause:**
  - The coarse donor Abaqus solve completed cleanly (`2,010` increments, `317 MB` `.dat`, `2.0 GB` `.odb`).
  - During post-solve coarse cutoff extraction, the driver exported SDV1/SDV2 across all `2,010` ODB frames (`odb_extract.json.gz` = `369 MB` compressed). Loading that JSON into host `python3` (`json.loads`) exceeded the `16 GB` PBS cgroup memory cap and triggered Linux OOM kill (`Exit_status = 137`) before Cycle 1 could start.

---

## 3. Generalizable Driver V2 Fixes and Stage B V2 Parallel Submissions

No case-specific hacks, future crack corridors, or gate relaxations were introduced. Three generalizable driver improvements were implemented in `autonomous_driver_abaqus.py` and `autonomous_driver_v1.py`:

1. **Single-frame DAT-selected coarse ODB extraction (`select_coarse_cutoff_from_dat` + `LIMITED=True` + `preloaded=(dat_incs, odb)`):**
   - Scans the coarse `.dat` once to locate the causal cutoff `(step, inc)` (`max_d >= trigger`), deletes `dat_incs` before spawning `abaqus python`, extracts SDV1/SDV2 for ONLY the single cutoff frame (instead of all 2,010 frames), and passes `preloaded` data to `load_state_from_outputs` to avoid re-reading `317 MB` `.dat` files.
2. **True donor-frame rollback on gate breach (`compute_rollback_donor_inc`):**
   - Implements `PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217`: when `halving_level >= 1` on a prior cycle donor (`step == 2, inc > 1`), rolls back the donor cutoff to `max(1, round(orig_inc / 2**h))`, measures Step-1 Hold continuity against that earlier donor state, and sets `target_u2_mm = u2_hold_rb + advance_mm`.
3. **Slit-safe conforming Red-Green refinement (`build_red_green_receiver`):**
   - For zero-gap duplicated slits (`slit_y >= 0`, `slit_a0 > 0`, `slit_thickness == 0`), excludes elements touching duplicated slit nodes from splitting so opposite flanks cannot develop mismatched edge splits / T-junctions. Verified offline across 7+ cycles on Case 1 with `0` hanging ties and `0` T-junctions; automatically a no-op on non-slitted (Case 4) and open-notch (Case 3, `slit_thickness = 0.4 mm`) geometries.

### 3.1 Stage B V2 Submissions (Currently Queued in `shortq`)
Both V2 packages passed `35/35` unit tests, `-VerifyOnly` preflight (`STAGE_B_C1_V2_PREFLIGHT_PROOF_20261219.json`, `STAGE_B_C4_V2_PREFLIGHT_PROOF_20261219.json`), and once-only guarded submission via `scripts/hpc/Invoke-Mode1Execution.ps1` (commit `4ceeb3523`):

| Case | Job ID | Job Name | Queue / State (07:02 CET) | Config Highlights | Bundle SHA-256 (prefix) |
|---|---|---|---|---|---|
| Case 1 V2 | `1430271.mmaster02` | `PK_AUTODRV_C1_SINGLEJOB_EQ_V2` | `shortq` / `Q` (`1 CPU, 16 GB, 12 h`) | Slit-safe `red_green_current`, `min_elem_area=2.5e-5`, `step2_num_increments=100`, `du2=0.0003 mm`, `max_cycles=30` | `940ca3dc` |
| Case 4 V2 | `1430272.mmaster02` | `PK_AUTODRV_C4_SINGLEJOB_EQ_V2` | `shortq` / `Q` (`1 CPU, 16 GB, 12 h`) | Single-frame coarse ODB extraction, `red_green_current`, 7 holes, `du2=0.0004 mm`, `max_cycles=30` | `d948a175` |

---

## 4. Stage C — Case 3 Pin-Hole BC Qualification (`P3_case3_singlejob_v1_entryq`): VerifyOnly PASS (Held Pending Stage B V2)

- **Driver & Geometry Support (commit `6889021b0`):**
  - Synced exact committed Case 3 geometry patches (`conforming_green_refiner.py`, `audit_p0_c1_donor_v4_six_gates.py`) and verified Exit-0 donor deck `PK_C3_C00_EXP5R2_DONOR_V1.inp` (`4,671` elements, `4,812` nodes, 3 circular holes at `(36.5,51,r=10)`, `(20,20,r=5)`, `(20,100,r=5)`, `0.4 mm` open notch at `y=70, x<=10`, `l0=0.285 mm`, `Gc=0.00228 kN/mm`).
  - Parameterized `autonomous_driver_abaqus.py` (`_parse_mesh_for_cfg`, `rp_coords_mm=[20.0, 100.0]`, `fix_bottom_u1_all=True` emitting `N_BOTTOM` `U1=U2=0`, `N_TOP` `U1=0` + DOF2 tied to `RP 999999`, `slit_thickness_mm=0.4`).
  - Guarded real-mode `case3` unblock in `autonomous_driver_v1.py`: allowed **only** when `bc_mode == "pin_hole_pull"` and `fix_bottom_u1_all is True`; legacy `case3.json` remains fail-closed blocked.
- **Verification Completed:**
  - `39/39` unit tests PASS (including full `4,671`-element end-to-end `prepare_cycle_attempt` with `3/3` holes untouched, `0` hanging ties, and exact pin-hole BCs) + `3/3` new harvester unit tests PASS (`42/42` total).
  - Package staged to `/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_singlejob_v1_entryq` and passed `Invoke-Mode1Execution.ps1 -VerifyOnly` (`STAGE_C_C3_V1_PREFLIGHT_PROOF_20261219.json`, manifest `906A0D55`, PBS `C3522559`, bundle `CF70A271`, command `A1561097`, `telegram_notification_contract = PASS_LOGIN_NODE`).
- **Submission Gate:** Held strictly until Stage B V2 (`1430271`, `1430272`) finishes and passes severance verification.

---

## 5. Next Operational Steps

1. Monitor `1430271.mmaster02` and `1430272.mmaster02` without busy-polling (scheduled checks).
2. On completion, harvest lightweight evidence with `harvest_autodrv_run.py` into `autonomous_driver_v1_evidence/case1_real_v2/` and `case4_real_v2/` and verify Exit 0, severance (`RF2 <= 5%` peak), `|RF2 hold jump| <= 5%`, `0` healing, `0` hanging ties, and `7/7` holes untouched (Case 4).
3. If both Stage B V2 runs pass, submit `P3_case3_singlejob_v1_entryq` once via `Invoke-Mode1Execution.ps1` using a distinct submission preflight proof filename.
4. Keep Master Goal **OPEN** until full multi-case evidence and independent structured review confirm the master success criteria.
