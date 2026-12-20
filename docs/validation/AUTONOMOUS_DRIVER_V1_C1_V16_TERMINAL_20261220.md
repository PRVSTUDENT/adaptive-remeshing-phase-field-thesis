# Autonomous Driver C1 V16 Terminal — 20 December 2026

- Job: `1430649.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V16`, `shortq`, F/Exit 0)
- Walltime `01:26:19`, cput `01:23:39`, memory `8,581,872 kb`
- Driver `v1.9.0`; config `case1_v8.json` (80 Step-2 incs, `step2_settle_frac=0.25`, early stop, cost CSV)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **8**; peak RF2 `0.88275097 kN`, cycle-8 RF2 `0.4363813 kN` (`49.4342%` peak; severance threshold `5%` peak not reached); `0` healing, `0` hanging ties, max accepted elements `9112`.
- Accepted cycle trajectory: c5 `0.87743915` (99.40%), c6 `0.74422656` (84.31%), c7 `0.592673` (67.14%), c8 `0.4363813` (49.43%), max accepted hold jump `4.9136%`.
- Cycle 9 h0 solved to RF2 `0.22871734 kN` (`25.91%` peak) but rejected `RF2_HOLD_JUMP_-6.2962PCT`; early stop after h0 (no wasted h1–h3).
- Native `cycle_cost_breakdown.{json,csv}` captured.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v16/` (43 harvested files)
  - 10 per-cycle mesh+damage PNGs and composite `figures/cycle_mesh_damage/C1_V16_composite_cycles04_06_08_09h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430649.mmaster02.txt`
- No duplicate submission: C1 V16 submitted once 20 Dec 10:40 UTC; 1430649 exited 12:06:37 UTC.

## Active follow-ups

- C4 V17 `1430652.mmaster02` running: 2 accepted cycles (c2 `0.50638019 kN`, 67.67% peak), cycle 3 active.
- C3 V7 MQ64 `1430653.mmaster02` running: 1 accepted cycle (c1 `4.147635 kN`, 100%), cycle 2 active.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
