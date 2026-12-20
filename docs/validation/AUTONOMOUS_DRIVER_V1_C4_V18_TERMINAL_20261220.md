# Autonomous Driver C4 V18 Terminal — 20 December 2026

- Job: `1430705.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V18`, `shortq`, F/Exit 0)
- Walltime `00:30:54`, cput `00:27:46`, memory `5,273,632 kb` (`5.27 GB`), eligible_time `02:54:53` (queued behind memory pressure)
- Driver `v2.0.0`; config `case4_v10.json` (`u2_advance=0.0001`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop, 12-decimal u2)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **0**; peak RF2 `0.74828066 kN` (coarse donor); severance not reached.
- Cycle 1 h0 (`4764` elems: `4070` Q4 + `694` T3, `4660` nodes) solved Exit0 in `186.32 s` solve (`218.76 s` total), path-ahead guard passed, `0` healing, `7/7` holes untouched; rejected `RF2_HOLD_JUMP_-6.3724PCT_OUTSIDE_PM5PCT`.
  - `rf2_transfer_inc1_jump_pct = -5.0046%`; `rf2_hold_end_jump_pct = -6.3724%`; `e_el_hold_end_jump_pct = -6.3656%`; **`e_fr_hold_end_jump_pct = +114.4428%`**
  - `max_d`: before `0.300068`, after hold `0.389303`, end `0.411205`; `rf2_end_kN = 0.71152482` (`95.088%` peak)
  - `prepare_meta`: `transfer_max_preserving=true`, `d_lb_floor.enabled=true` (`raised_nodes=0`, interpolation already floored lb to d), `damage_pin.enabled=false`.
- Regression vs C4 V17 cycle 1 (`hold -2.6395%`, accepted): the V18 `max-preserving H` implementation floors receiver GP H at the **host donor element max** (`transfer_gap_tg06_posm_candidate`), inflating H/fracture energy (`+114.4%`) and driving the Step-1 hold RF2 breach. Early-stop fired after h0.
- Cost (`cycle_cost_breakdown.csv`): coarse donor `1630.24 s` (`1570.03 s` solve, 2010 incs, 4070 iters, 2 cutbacks); cycle 1 h0 `218.76 s` (`186.32 s` solve, 90 incs, 337 iters, 0 cutbacks).

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v18/` (19 harvested files)
  - 1 per-cycle mesh+damage PNG `figures/cycle_mesh_damage/cycle_01_cycle01_att01_h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `attempts/cycle01_att01_h0/prepare_meta.json`, `qstat_xf_1430705.mmaster02.txt`
- No duplicate submission: C4 V18 submitted once 20 Dec 16:00 UTC; `1430705` started 17:20:54 UTC and exited 17:51:43 UTC.

## Concurrent state

- C1 V18 `1430710.mmaster02` running (`v2.0.0` same driver): **8 accepted cycles** by 17:58 UTC, no healing rejection.
- C3 V8 MQ64 `1430711.mmaster02` still queued (`mediumq`, 64GB insufficient memory).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
