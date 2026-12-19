# AUTONOMOUS_DRIVER_V1 — corrected V6 terminal results (19 Dec 2026)

- Branch: `exp/autonomous-driver-v1`
- Task: `AUTODRV_V5_COSINE_AMPLITUDE_DEFECT_V1` (resumed from `HND-AUTODRV-V5-COSINE-STEP2-DEFECT-20261219-001` APPROVE/CONTINUE)
- Corrected V6 packages built from the fixed cosine Step-2 amplitude driver plus the new monotonic-u2 gate (`_step2_u2_diagnostics`).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN**

## Terminal jobs

| Case | Job | Packaging | Scheduler | Wall / CPU / Mem | Driver status | Accepted cycles |
|---|---|---|---|---|---|---|
| Case 1 V6 | `1430404.mmaster02` `PK_AUTODRV_C1_SINGLEJOB_EQ_V6` | `P0_case1_singlejob_v6_pathahead_entryq` shortq | F / Exit 0 | `01:08:04` / `01:05:33` / `7,922,100 kb` | `STOPPED_PHYSICAL_SNAP_EVENT` (cycle 6, 4 attempts) | 5 |
| Case 4 V6 | `1430405.mmaster02` `PK_AUTODRV_C4_SINGLEJOB_EQ_V6` | `P2_case4_singlejob_v6_pathahead_entryq` shortq | F / Exit 0 | `01:04:39` / `01:01:06` / `9,271,024 kb` | `STOPPED_PHYSICAL_SNAP_EVENT` (cycle 3, 4 attempts) | 2 |
| Case 3 V4 MQ36 | `1430406.mmaster02` `PK_AUTODRV_C3_SINGLEJOB_EQ_V4_MQ36` | `P3_case3_singlejob_v4_mediumq36_entryq` mediumq 36 h | F / **Exit 137 (OOM)** | `00:26:15` / `00:24:04` / `16,777,216 kb` (limit) | no `run_summary.json` | 0 |

Evidence dirs:
- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v6/` (44 harvested files + `harvest_audit.json`, 10 per-cycle PNGs + 2x2 composite `figures/cycle_mesh_damage/C1_V6_composite_accepted_cycles01_03_04h1_05_mesh_damage.png`)
- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v6/` (32 harvested files + `harvest_audit.json`, 6 per-cycle PNGs + 2x2 composite `figures/cycle_mesh_damage/C4_V6_composite_cycles01_02_03h0_03h3_mesh_damage.png`)
- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v4_mq36/` (12 harvested files + `harvest_audit.json`, 0 per-cycle PNGs; OOM before any receiver snapshot)

## Case 1 V6 (`1430404`) — 5 accepted monotonic cycles, stopped at cycle 6

- Coarse donor: `cutoff_inc=226`, `u2=0.006296 mm`, `max_d=0.300894`, `RF2=0.82365103 kN`, `2906 el`.
- Accepted cycle trajectory (u2 target/end strictly nondecreasing across accepted cycles):
  - cycle 1 `h0`: 0.006596 mm, `RF2=0.85292143 kN`, max_d 0.49109, 3778 el, 0 healing, hold jump -0.479%.
  - cycle 2 `h0`: 0.006896 mm, `RF2=0.88293228 kN` (peak), max_d 0.56856, 4133 el, 9 nodes d>=0.5, 0 healing, hold jump -0.2286%.
  - cycle 3 `h0`: 0.007196 mm, `RF2=0.83418307 kN`, max_d 1.0, 4267 el, 159 nodes d>=0.5, 0 healing, hold jump -0.0225%.
  - cycle 4 `att02 h1` (after `att01 h0` NONZERO_EXIT): 0.007196 mm, `RF2=0.76278263 kN`, max_d 1.0, 4388 el, 203 nodes d>=0.5, 0 healing, hold jump -0.1763%. Donor step-back produced `u2_start=0.007046` (below cycle-3 end 0.007196) and `u2_end=0.007196`.
  - cycle 5 `h0`: 0.007496 mm, `RF2=0.59454584 kN` (67.3376% peak), max_d 1.0, 6239 el, 449 nodes d>=0.5, 0 healing, hold jump -3.2123%.
- Cycle 6 (all rejected, max halvings 3 -> STOPPED_PHYSICAL_SNAP_EVENT):
  - `att01 h0` target 0.007796: `NONZERO_EXIT` (solver failed).
  - `att02 h1` target 0.007646: `NONZERO_EXIT` (solver failed).
  - `att03 h2` solved Exit 0: `u2_end=0.007315`, 8017 el, RF2 55.8125% peak, **rejected** `U2_END_0.007315_BELOW_DONOR_0.007496` (rollback donor step-back placed hold at 0.007240, below donor 0.007496).
  - `att04 h3` solved Exit 0: `u2_end=0.007244` (start 0.007207), 7384 el, RF2 61.1722% peak, **rejected** `STEP2_U2_NON_MONOTONIC; STEP2_U2_DROP_4.607e-07MM; U2_END_0.007244_BELOW_DONOR_0.007496`.
- Final: `RF2=0.59454584 kN` (67.3376% peak); `peak_rf2_kN=0.88293228`; `max_elems=6239`; 0 healing; 0 hanging ties; 5 rejected attempts; `termination_reason=GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`.

## Case 4 V6 (`1430405`) — 2 accepted cycles, stopped at cycle 3

- Coarse donor: `cutoff_inc=733`, `u2=0.0056496543 mm`, `max_d=0.300068`, `RF2=0.74828066 kN`, `2566 el`.
- Accepted cycles:
  - cycle 1 `h0`: 0.00605 mm, `RF2=0.75992393 kN` (peak), max_d 0.538506, 4764 el, 11 nodes d>=0.5, `holes_untouched=true` (7/7), 0 healing, hold jump -2.6395%.
  - cycle 2 `h0`: 0.00645 mm, `RF2=0.45790712 kN` (60.257% peak), max_d 1.0, 7164 el, 629 nodes d>=0.5, `holes_untouched=true`, 0 healing, hold jump -2.6863%.
- Cycle 3 (all rejected):
  - `att01 h0` target 0.00685: `NONZERO_EXIT`.
  - `att02 h1` target 0.00665: `NONZERO_EXIT`.
  - `att03 h2` solved Exit 0: `u2_end=0.006209` (start 0.006109), 10020 el, holes untouched, **rejected** `RF2_HOLD_JUMP_-22.2034PCT_OUTSIDE_PM5PCT; U2_END_0.006209_BELOW_DONOR_0.00645`.
  - `att04 h3` solved Exit 0: `u2_end=0.006115` (start 0.006065), 9850 el, `d_healing_count=1`, holes untouched, **rejected** `RF2_HOLD_JUMP_-41.7951PCT_OUTSIDE_PM5PCT; DAMAGE_HEALING_COUNT_1; U2_END_0.006115_BELOW_DONOR_0.00645`.
- Final: `RF2=0.45790712 kN` (60.257% peak); `max_elems=7164`; `all_holes_untouched_accepted=true`; 0 healing accepted; 4 rejected attempts.

## Case 3 V4 MQ36 (`1430406`) — reproducible OOM during cycle 1 receiver preparation

- Coarse donor completed normally at `13:28:04Z`: `cutoff_inc=426`, `u2=0.042526627 mm`, `max_d=0.30019026`, `elems=4671`, `RF2=3.3764779 kN` (identical to V3 MQ36 `1430388`).
- Cycle 1 started (`target_u2=0.067526627 mm`, `advance=0.025`) at `13:28:04Z`; job was OOM-killed ~2 min later (`Exit_status=137`, `resources_used.mem=16777216kb`, cgroup oom-kill constraint CONSTRAINT_MEMCG, task `python3`). No `run_summary.json`, no per-cycle snapshot; 0 accepted cycles.
- Identical failure reproduced V3 MQ36 `1430388` (the 36 h walltime does not change the 16 GB memory limit; the crash occurs in the Python receiver preparation/refinement step before any Abaqus cycle deck runs).

## Findings / decision items for review

1. The cosine Step-2 amplitude fix is effective: all full-advance V6 cycles start Step 2 at the previous hold displacement and advance monotonically; 0 accepted-cycle healing; V6 Case 1 reaches 5 accepted cycles and observed tip advance to ~0.71 mm; Case 4 2 accepted cycles with 7/7 holes untouched.
2. The new monotonic-u2 gate rejects non-monotonic retry attempts as designed. However, the rollback `half_advance + donor step-back` path selects donor Step-2 increments `100/2^h` (inc 25 at h2, inc 12/10 at h3); those donor frames lie below the last accepted donor u2, so retries end below the accepted donor end and are rejected, terminating the run at `STOPPED_PHYSICAL_SNAP_EVENT`. Cycle 4 h1 accepted with equal endpoint (started below previous end at 0.007046). A reviewed fix to the rollback donor step-back (e.g. clamp `u2_hold` to the accepted donor end) would be needed before further monotonic cycles are possible.
3. `STEP2_U2_DROP_4.607e-07MM` is a sub-micron solver-extraction non-monotonicity (~0.006% of u2) flagged by the strict gate; tolerance/precision policy for this diagnostic should be reviewed.
4. Case 3 V4 MQ36 confirms a reproducible 16 GB OOM during receiver cycle-1 preparation after a successful 4671-element coarse donor; needs memory-limit increase (if reviewed) or receiver-memory optimization before any further Case 3 execution. No new PBS submitted this session; no duplicates.

## Tests

No code changed in this session. Prior monotonic-u2 gate and cosine fix tests remain as recorded: 32 targeted + 9 broader PASS (commit `54380cf1` / `074d78665`).
