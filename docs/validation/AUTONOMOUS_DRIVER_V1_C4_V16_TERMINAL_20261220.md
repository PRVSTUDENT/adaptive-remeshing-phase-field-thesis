# Autonomous Driver C4 V16 Terminal — 20 December 2026

- Job: `1430645.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V16`, `shortq`, F/Exit 0)
- Walltime `01:54:13`, cput `01:49:37`, memory `13,093,700 kb`
- Driver `v1.9.0`; config `case4_v8.json` (80 Step-2 increments, `step2_settle_frac=0.25`, `stop_on_invariant_hold_breach=true`)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **7**; peak RF2 `0.74828066 kN` (coarse donor), cycle-7 RF2 `0.2193272 kN` = `29.3108%` peak; final cycle-8 solved RF2 `0.075738847 kN` = `10.1217%` peak; severance threshold `0.037996197 kN` (`5%` peak) not reached.
- `0` damage healing, `0` hanging ties, `7/7` holes untouched, max accepted elements `14404`; cycle 8 refined mesh `16078` elements.
- Cycle history:
  1. u2 0.00585 / RF2 0.74562432 / -2.6395% hold
  2. 0.00605 / 0.51467186 / -1.0805%
  3. 0.00625 / 0.38057683 / -2.0691%
  4. 0.00645 / 0.26901234 / -1.3157%
  5. 0.00665 / 0.27407356 / -0.1938%
  6. 0.00685 / 0.27707168 / -0.0937%
  7. 0.00705 / 0.2193272 / -0.2472%
  8. 0.00725 / 0.075738847 (10.12% peak) / **-27.2790%** hold jump, `REJECTED_GATE_BREACH`; early-stop `stop_hold_breach_invariant_under_halving` stopped the run after h0 without repeated halvings.
- Settle plateau worked on cycles 5–7 (hold jumps `-0.19% / -0.09% / -0.25%`) and native `cycle_cost_breakdown.{json,csv}` is present. Cycle 8 is a new deterministic Step-1 Hold breach on a 16078-element refined mesh (same hold-only invariance class as C1 V15 cycle 9).

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v16/` (40 harvested files)
  - 8 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C4_V16_composite_cycles04_06_07_08_mesh_damage.png`
  - `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `cycle_cost_breakdown.{json,csv}`, `qstat_xf_1430645.mmaster02.txt`
- No duplicate submission: C4 V16 submitted once 20 Dec 08:50 UTC; 1430645 exited 10:45:03 UTC.

## Active follow-ups

- C1 V16 `1430649.mmaster02` (submitted 10:40 UTC after C1 V15 exit; driver v1.9.0, config `case1_v8.json`) running.
- C3 V6 MQ64 `1430648.mmaster02` running mediumq (2 accepted cycles, 90.72% peak, cycle 3 retry in progress; 3/3 holes OK, 0 healing).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
