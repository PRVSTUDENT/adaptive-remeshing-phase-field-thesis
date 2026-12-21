# Autonomous Driver C1 V21 Severance Terminal — 21 December 2026

- Job: `1430814.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V21`, `shortq`, F/Exit 0)
- Walltime `01:36:46`, cput `01:33:16`, memory `13,131,640 kb` (`13.13 GB`), eligible_time `00:00:07`, exec `mnode027/5`
- Driver `v2.3.0`; config `case1_v13.json` (`u2_advance=0.000075`, 80 Step-2 incs, `step2_settle_frac=0.40`; late_stage below 50% peak: `u2_advance=0.0000375`, 100 incs, `step2_settle_frac=0.45`; opt-in documented snap_exception enabled; frozen UEL/gate thresholds otherwise unchanged)
- **Status `COMPLETED_SEVERANCE`; termination `RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK`**
- Accepted cycles: **14**; peak RF2 `0.88753303 kN`; cycle-14 terminal RF2 `0.0035962609 kN` = **`0.4052%` of peak** (severance threshold `<=5%` = `0.044376652 kN`); **0 d healing, 0 h healing** across all accepted cycles (`c14 min_dd -7.45e-9`, threshold `-1e-8`); max accepted elements `13638`.
- Cycle 14 (documented snap exception, disclosed):
  - `status=ACCEPTED_SNAP_EXCEPTION`; `snap_exception_applied=true`; original reason `RF2_HOLD_JUMP_-8.0416PCT_OUTSIDE_PM5PCT`
  - criteria: hold-end RF2 `0.29760063 kN` = `33.5312%` peak (<40%), end RF2 `0.0035962609 kN` = `0.4052%` peak (<40%), `|E_fr hold jump| = 3.6614%` (<=10%), d/h healing = 0/0, RF2 falling (hold < donor `0.32362511` and end < hold), hold-jump-only breach
  - `late_stage_active=true` (advance `0.0000375`, 110 increments, settle 0.45); `max_d_end 1.0`; `path_ahead_guard_passed=true`; 13638 elems.
- Trajectory after peak: c9 `100%` peak, c10 `87.05%`, c11 `71.19%`, c12 `52.48%`, c13 `36.46%`, c14 `0.4052%` (severed). All accepted cycles 0 healing; no holes expected.

## Cost (`cycle_cost_breakdown.csv`)

- Coarse donor: `372.07 s` total (`357.25 s` solve, 500 incs, 803 iters)
- Accepted cycles 11–13: `488.93 s`, `678.91 s`, `830.55 s` (`455.44`, `632.54`, `770.31 s` solve)
- Cycle 14 snap/severance: `1200.83 s` total (`1115.46 s` solve, 110 incs, 1121 iters, 0 cutbacks)

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v21/` (58 harvested files)
  - 14 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C1_V21_composite_cycles01_08_13_14h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.{csv,json}`, `driver.log.jsonl`, `qstat_xf_1430814.mmaster02.txt`
- No duplicate submission: `1430814` submitted once 21 Dec 00:20 UTC; exited 01:01:14 UTC.

## Freeze / follow-up

- Version candidate **v2.3.0** (driver `2.3.0`, config family `case1_v13.json` with late_stage + documented snap exception) achieved single-job severance in C1; awaits Muse independent confirmation before freeze/rerun on all cases.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN** pending Muse confirmation and remaining-case rerun.
