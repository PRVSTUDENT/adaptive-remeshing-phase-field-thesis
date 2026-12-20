# Autonomous Driver C1 V17 Terminal — 20 December 2026

- Job: `1430701.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V17`, `shortq`, F/Exit 0)
- Walltime `01:05:09`, cput `01:02:13`, memory `8,160,288 kb`
- Driver `v1.9.0`; config `case1_v9.json` (`u2_advance=0.000075`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`
- Accepted cycles: **9**; peak RF2 `0.88753271 kN`; final accepted cycle-9 `0.88753271 kN` (100% peak); severance not reached.
- Cycles 1–9 accepted with near-zero hold jumps (`-0.479%` to `0.0%`), `0` healing; RF2 rises monotonically 0.828→0.888 kN as advance halving keeps the crack near peak.
- Cycle 10 `h0..h3` solved on 4395-el mesh, RF2 ~0.770–0.773 kN (~86.8–87.0% peak), hold jump `-0.1002%`, all rejected `DAMAGE_HEALING_COUNT_2` (`min_dd = -2.98e-8`), with h1/h3 also `STEP2_U2_NON_MONOTONIC` (`~3.5–4.2e-7 mm` drop). Healing count 2 is numerical roundoff scale, identical across halvings.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v17/` (55 harvested files)
  - 13 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C1_V17_composite_cycles01_05_09_10h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430701.mmaster02.txt`
- No duplicate submission: C1 V17 submitted once 20 Dec 12:26 UTC; 1430701 exited 13:31:42 UTC.

## Next

- C4 V18 `1430705.mmaster02` submitted once (v2.0.0 max-preserving d/H transfer + d_lb floor + healing early stop); C1 V18 / C3 V8 on same v2.0.0 driver directed after handoff.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
