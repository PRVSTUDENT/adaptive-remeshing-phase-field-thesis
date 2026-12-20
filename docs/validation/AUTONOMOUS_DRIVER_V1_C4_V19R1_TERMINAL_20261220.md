# Autonomous Driver C4 V19R1 Terminal — 20 December 2026

- Job: `1430736.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V19R1`, `shortq`, F/Exit 0)
- Walltime `00:26:40`, cput `00:24:09`, memory `5,590,984 kb` (`5.59 GB`), eligible_time `00:03:14`, exec `mnode007/2`
- Driver `v2.1.0`; config `case4_v11.json` (same cycle params as V18: `u2_advance=0.0001`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop, 12-decimal u2)
- V19 change: H host-element-max floor removed (H = donor local interpolation cap); nodal d max-preserving kept with `d_lb := max(d_lb, d)` floor; healing early-stop kept.
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **0**; peak RF2 `0.74828066 kN` (coarse donor); severance not reached.
- Cycle 1 h0 (`4764` elems: `4070` Q4 + `694` T3, `4660` nodes) solved Exit0 in `153.88 s` solve (`181.56 s` total), path-ahead guard passed (`6.024e-05 mm`), `0` healing (`min_dd -4.66e-10`), `7/7` holes untouched; rejected `RF2_HOLD_JUMP_-5.9071PCT_OUTSIDE_PM5PCT`.
  - `rf2_transfer_inc1_jump_pct = -5.0104%`; `rf2_hold_end_jump_pct = -5.9071%` (breach by `0.9071` pp); `e_el_hold_end_jump_pct = -5.9064%`; **`e_fr_hold_end_jump_pct = +104.4819%`**
  - `max_d`: before `0.300068`, after hold `0.383840`, end `0.405956`; `rf2_end_kN = 0.71512641` (`95.5693%` peak)
  - `prepare_meta`: `transfer_max_preserving=true`, `d_lb_floor.enabled=true` (`raised_nodes=0`), `damage_pin.enabled=false`; H policy `donor_local_interpolation_cap`.
- Comparison:
  - C4 V17 c1 (accepted): transfer inc1 `-1.5363%`, hold `-2.6395%`, `E_FR +18.6351%`, `max_d_after_hold 0.362438` (plain d transfer, no max-preserving).
  - C4 V18 c1 (rejected): transfer inc1 `-5.0046%`, hold `-6.3724%`, `E_FR +114.4428%`, `max_d_after_hold 0.389303` (element-max H floor + d max-preserving).
  - C4 V19R1 c1 (rejected): transfer inc1 `-5.0104%`, hold `-5.9071%`, `E_FR +104.4819%`, `max_d_after_hold 0.383840` (H floor removed; residual regression tracks nodal d max-preserving).
- Cost (`cycle_cost_breakdown.csv`): coarse donor `1414.36 s` (`1363.81 s` solve, 2010 incs, 4070 iters, 2 cutbacks); cycle 1 h0 `181.56 s` (`153.88 s` solve, 90 incs, 321 iters, 0 cutbacks).

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v19r1/` (19 harvested files)
  - 1 per-cycle mesh+damage PNG `figures/cycle_mesh_damage/cycle_01_cycle01_att01_h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `attempts/cycle01_att01_h0/prepare_meta.json`, `qstat_xf_1430736.mmaster02.txt`
- No duplicate submission: `1430736` submitted once 20 Dec 19:55 UTC by V19R1 package; exited 20:26:27 UTC.

## Concurrent state

- C1 V19R1 `1430737.mmaster02` running (`v2.1.0`): **9 accepted cycles** by 20:44 UTC (c9 `92.54%` peak), no healing rejection.
- C3 V8 MQ64 `1430711.mmaster02` still queued (`mediumq`, 64GB/36h).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
