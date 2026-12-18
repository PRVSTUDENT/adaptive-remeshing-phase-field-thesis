# Autonomous Method C driver v1 — Stage A Case 2 single-job PBS validation report (2026-12-18)

**Status:** Stage A single-job PBS validation executed on branch `exp/autonomous-driver-v1` (model: DeepSeek V4.1 Flash latest, high effort). Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**; no GOAL_COMPLETE.

## 1. Execution and lineage

| Item | Value |
|---|---|
| Job | `1430209.mmaster02`, `PK_AUTODRV_C2_SINGLEJOB_EQ_V3` |
| Adapter | `mode1-autonomous-driver-v1` |
| Package | `models/pandey_kumar_mode1/336_autonomous_driver_v1/P1_case2_singlejob_v3_entryq` |
| Manifest / PBS / bundle / command SHA-256 | `10804fc5…`, `2940eff3…`, `d77c1b71…`, `6f548ab1…` |
| Resources | 1 CPU, 16 GB, 12 h walltime ceiling (`entryq` -> `shortq`) |
| Final PBS state | `job_state=F`, **`Exit_status=0`**, `run_count=1`, `queue=shortq`, host `mnode004/7*0` |
| Wall / CPU / memory | `01:03:48` / `01:01:32` / `6,086,932 kb` |
| Preflight | PASS (datachecks, notifications login-node, queue ACL, env); compute-node delivery remains `UNRESOLVED` |
| Driver outputs | `run_summary.json`, `checkpoint.json`, `config_snapshot.json`, `cost_accounting.json`, `driver.log.jsonl`, `full_history.json/.csv`, `manifest.json` |

Preserved earlier failed V1/V2 submissions: `1430205.mmaster02` (missing bundle closure module) and `1430208.mmaster02` (missing A6 obstacle builder asset). Both were fixed by bundle closure additions before V3.

## 2. Driver result

- **13 attempts total**: 1 coarse donor + 12 cycle attempts; **12 accepted, 0 rejected, 0 interrupted, 0 halvings**.
- **Status**: `STOPPED_MAX_CYCLES` (`ACCEPTED_CYCLES_REACHED_MAX_CYCLES`) at configured `max_cycles=12`.
- **u2 trajectory**: coarse donor cutoff `u2=0.005468 mm` (Inc 184, `max_d=0.300135`, RF2 `0.586954 kN`) then `+0.000300 mm` per cycle to `0.009068 mm`.
- **RF2**: peak `0.640374 kN` (cycle 2), final `0.431104 kN` = **67.32% of peak**; severance threshold `0.032019 kN` (5% peak) was **not reached** (`severance_achieved=false`).
- **Damage/crack**: `max_d` `0.3001 -> 0.4066 -> 0.4174 -> 1.0` from cycle 3 onward; nodes `d>=0.5`: `0, 0, 19, 40, 48, 48, 48, 48, 49, 51, 54, 60`.
- **Crack tip**: cycle 3 `(0.54967, 0.51521)` rim `0.06803 mm`; cycle 4 `(0.58532, 0.53797)` rim `0.02936 mm`; **cycle 5 reaches hole rim at `(0.5887894034, 0.5709224343)`, rim distance `-7.334e-09 mm`**, then pinned through cycle 12.
- **Mesh**: cycle 3 onward `3310` elements (`2776` Q4 + `534` T3), `3184` nodes, 0 hanging ties, conforming; hole 1/1 detected and untouched on every cycle (`holes_detected=1`, `holes_untouched=true`).
- **Gate**: all 12 accepted under ROLLBACK-ON-GATE-BREACH hold gate; max `|RF2 hold-end jump|` = **4.1903%** (cycle 12, inside ±5%); cycle 3 `-3.9731%`; all others ≤ 1.75%; `d_healing=0`, `h_healing=0`; all cycles Abaqus completed (`sta_completed_successfully=true`, `exit_status=0`, `solver_status=SOLVED`).
- **Checkpoint/resume**: checkpoint persisted after each attempt, terminal state `phase=terminal`, `resume_epoch=0`, `in_progress=null`; PBS invoked driver with `--resume`. No interruption occurred; resume logic is covered by the 23 offline tests.

## 3. Comparison against recorded Case 2 R125 NOLS metrics (`C2_R125_NOLS_CYCLE_METRICS.json`)

| Aspect | Recorded loop (C01–C08, 8 cycles) | Autonomous driver Stage A (12 cycles) |
|---|---|---|
| Accepted / rejected | 7 accepted, 1 rejected (C06 hold RF2 `-12.1389%`, 1 d-healing -> halve advance, C07 retry accepted) | **12 accepted, 0 rejected** |
| Max \|hold RF2 jump\| accepted | 1.8642% (C05C) | 4.1903% (cycle 12) |
| Reached hole rim | C06: tip `(0.5887894034, 0.5709224343)`, rim `-7.334e-09 mm` | **Cycle 5: exact same tip coordinate, rim `-7.334e-09 mm`** |
| Post-rim discretization | C07/C08: 3310 el (2776 Q4 + 534 T3), 3184 nodes, 0 ties | **Cycle 3 onward: exact same 3310/2776/534/3184, 0 ties** |
| Final state | C08: `u2=0.0120 mm`, RF2 `0.023199 kN` = **3.63% peak** (severance) | `u2=0.009068 mm`, RF2 `0.431104 kN` = **67.32% peak** (no severance) |
| Healing | C06 1 d-healing (rejected); others 0 | 0 d / 0 h every cycle |
| Termination | Reach severance in C08 (large 1000-increment step `0.0073 -> 0.0120 mm`) | Stopped by `max_cycles=12` at `0.009068 mm` |

**Interpretation.** Stage A validates the autonomous mechanics against the recorded known answer: real donor cutoff, damage-triggered conforming remesh/transfer, identical post-rim mesh and exact crack-tip arrest coordinate at the hole rim, clean hold gates, zero healing, and per-cycle checkpoint/history. **Severance was not reached in this job** because the driver's fixed `0.0003 mm/cycle` advance with `max_cycles=12` stops at `u2=0.009068 mm`, about `0.00293 mm` short of the recorded `0.0120 mm` final state (~22 cycles would be needed at the current increment). Recorded C08 reached collapse with a much larger `0.0047 mm` sweep (`1000` increments). No physical gate or UEL discrepancy was observed; the only remaining gap is the load-advance/max-cycles configuration.

## 4. Cost accounting vs recorded loop

| Cost item | Recorded C01–C08 | Driver Stage A V3 |
|---|---|---|
| Solver wall, accepted cycles | `2849.0 s` (47.48 min, 7 accepted) | `3017.108 s` (50.29 min, 12 accepted) |
| Solver wall, rejected | `436.0 s` (1 rejected C06) | `0.0 s` |
| Coarse donor solver wall | n/a (reused `1429595` donor) | `488.737 s` (8.15 min) |
| Total solver wall (incl. rejected) | `3285.0 s` (54.75 min) | `3505.845 s` (58.43 min) |
| Avg per accepted cycle solver wall | `407.0 s` (skewed by 26:36 C08) | `251.43 s` |
| Driver overhead (refine/transfer/measure/log) | n/a (orchestrated externally) | `316.573 s` (8.3% of driver wall) |
| Full driver wall / PBS wall | Multiple PBS jobs + DCs | **one PBS allocation `01:03:48`** (`driver wall 3822.42 s = 63.71 min`) |

The single-allocation 12-cycle run is comparable to the recorded 8-cycle sequence solve time (`63.71 min` driver wall entire run vs `54.75 min` recorded solve-only across 7 accepted + 1 rejected) and removes per-cycle DC/qsub overhead.

## 5. Tests and evidence

- Targeted suite re-run on the branch: `python -m pytest results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_v1.py results/validation/adaptive_increment_controller_v1/tests/test_autonomous_driver_abaqus_offline.py -q` -> **23 passed in 12.21 s** (`AUTONOMOUS_DRIVER_V1_STAGE_A_TEST_RUN_20261218.txt`).
- Harvested **100 files** locally byte-exact under `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v3/`: all 7 driver manifest files verified against `manifest.json` hashes, PBS log, `qstat -xf` record, donor metadata, and per-cycle `prepare_meta.json`, hold receipts, attempt auth/exec-mode, energy balance, `.sta`, stdout logs. **74 files are committed**; 26 `.sta`/`*_stdout.log` files are excluded by repository `.gitignore` (`*.sta`, `*.log`) and retained locally only; the critical PBS log `submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V3.log` was force-added for reviewer access.
- Aggregated audit JSON: `AUTONOMOUS_DRIVER_V1_STAGE_A_RESULTS_20261218.json` (contains full per-cycle table, comparison, cost, file hashes, test hash).
- Recorded metrics source: `results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json`.

## 6. Honest gaps / next bounded step

1. Stage A did **not** demonstrate autonomous severance; only the load-advance configuration limited it (`0.0003 mm/cycle`, `max_cycles=12`).
2. Proposed next bounded step (requires independent review before any additional PBS): build Case 2 driver V4 with a larger post-rim advance (or continue from the saved checkpoint with `max_cycles` raised / adaptive step, e.g. target `u2 ~0.0120 mm`) under unchanged gate rules, then run ONE Case 2 single PBS job to reach the recorded `RF2 <= 5% peak` severance. Stage B (Cases 1 & 4) only after Case 2 severance validation.
3. No live controller/UEL/framework edits were made in Stage A; frozen UEL `CE8D5EDC…` and EXP_V5_R2 `3DCE168B…` unchanged. Compute-node notification delivery remains `UNRESOLVED` (login-node verified).
