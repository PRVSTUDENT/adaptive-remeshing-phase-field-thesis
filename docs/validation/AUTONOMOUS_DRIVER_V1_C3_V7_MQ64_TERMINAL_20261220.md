# Autonomous Driver C3 V7 MQ64 Terminal — 20 December 2026

- Job: `1430653.mmaster02` (`PK_AUTODRV_C3_SINGLEJOB_EQ_V7_MQ64`, `mediumq`, F/Exit 0)
- Walltime `02:19:06`, cput `02:14:35`, memory `27,152,824 kb` (`27.15 GB` of `64 GB`)
- Driver `v1.9.0`; config `case3_v4.json` (`u2_advance=0.0125`, 80 Step-2 incs, `step2_settle_frac=0.40`, max level 4 / iter 5, early stop)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`
- Accepted cycles: **3**; peak RF2 `4.3803378 kN`; final accepted cycle-3 `3.7328687 kN` (`85.2187%` peak); `0` healing accepted, `3/3` holes untouched.
- Cycles accepted: c1 `4.147635 kN` (`100%`), hold `+0.0421%`; c2 `4.3803378 kN` (`100%`), hold `-1.0582%`; c3 `3.7328687 kN` (`85.22%`), hold `-3.6428%`; max accepted elements `8751`.
- Cycle 4 `h0..h3` solved on 14662-el mesh, hold jump `-8.9380%` (invariant under halving), all rejected `RF2_HOLD_JUMP_-8.9380PCT_OUTSIDE_PM5PCT`; healing counts 1/1/2/3 (`min_dd = -5.96e-8`, numerical roundoff), final RF2 ~`2.75–2.76 kN` (`62.7–63.0%` peak). Early-stop did not fire because healing counts varied, so 4 attempts ran.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v7_mq64/` (37 harvested files)
  - 7 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C3_V7_composite_cycles01_02_03_04h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430653.mmaster02.txt`
- No duplicate submission: C3 V7 MQ64 submitted once 20 Dec 12:28 UTC; 1430653 exited 13:47:58 UTC.

## Next

- C4 V18 `1430705.mmaster02` running with v2.0.0 max-preserving d/H transfer + d_lb floor + healing early stop.
- C3 V8 MQ64 on same v2.0.0 driver directed after handoff; Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
