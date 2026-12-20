# Autonomous Driver C4 V17 Terminal — 20 December 2026

- Job: `1430652.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V17`, `shortq`, F/Exit 0)
- Walltime `02:21:35`, cput `02:15:41`, memory `15,921,304 kb`
- Driver `v1.9.0`; config `case4_v9.json` (`u2_advance=0.0001`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop, cost CSV)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`
- Accepted cycles: **6**; peak RF2 `0.74828066 kN`; c6 `0.26345229 kN` = `35.2077%` peak (severance `5%` peak not reached); `0` healing accepted, `0` hanging ties, `7/7` holes untouched, max accepted elements `13107`.
- Cycle trajectory (RF2 / % peak / hold jump):
  1. 0.73752143 / 98.56% / -2.6395%
  2. 0.50638019 / 67.67% / -0.9694%
  3. 0.37269361 / 49.81% / -0.6475%
  4. 0.37528515 / 50.15% / -0.5490%
  5. 0.37838638 / 50.57% / -0.1012%
  6. 0.26345229 / 35.21% / -0.0803%
- Cycle 7 `h0..h3` all solved on identical 13715-el mesh, RF2 hold jump `-0.0412%`, all rejected `DAMAGE_HEALING_COUNT_1`; final RF2 `0.2638655 kN` = `35.26%` peak. Healing breach is invariant under monotonic advance halving (h0–h3 all count 1), stopping after 4 attempts.
- Native per-cycle cost (`cycle_cost_breakdown.csv`): coarse 1928.31 s (solve 1859.63 s); cycles 1–6 total 426.72–813.03 s each; cycle 7 attempts 695.09 / 625.66 / 646.51 / 553.43 s.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v17/` (46 harvested files)
  - 10 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C4_V17_composite_cycles01_03_06_07h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430652.mmaster02.txt`
- No duplicate submission: C4 V17 submitted once 20 Dec 11:05 UTC; 1430652 exited 13:26:42 UTC.

## Active follow-ups

- C1 V17 `1430701.mmaster02` running: 9 accepted cycles; cycle 10 h3 running (h0–h2 rejected `DAMAGE_HEALING_COUNT_2`, one `STEP2_U2_NON_MONOTONIC`).
- C3 V7 MQ64 `1430653.mmaster02` running: 3 accepted cycles; cycle 4 h2 running (h0/h1 `-8.94%` hold jump + `DAMAGE_HEALING_COUNT_1`).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
