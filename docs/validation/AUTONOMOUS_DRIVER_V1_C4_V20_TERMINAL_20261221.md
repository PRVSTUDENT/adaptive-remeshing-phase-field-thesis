# Autonomous Driver C4 V20 Terminal — 21 December 2026

- Job: `1430749.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V20`, `shortq`, F/Exit 0)
- Walltime `02:53:53`, cput `02:47:22`, memory `16,777,216 kb` (`16.0 GB`), eligible_time `00:14:05`, exec `mnode007/2`
- Driver `v2.2.0` (plain donor d interpolation + `d_lb := max(d_lb, d)` floor + H donor local interpolation cap); config `case4_v12.json` (`u2_advance=0.0001`, 80 Step-2 incs, `step2_settle_frac=0.40`)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **13**; peak RF2 `0.74828066 kN`; final accepted cycle-13 `0.19368553 kN` = `25.8841%` peak; **0 d healing, 0 h healing**; 7/7 holes untouched; max accepted elements `15146`.
- Cycle 14 h0 (`16762` elems): solved Exit0, `d_healing_count=0`, `h_healing_count=0`, `min_dd=0.0`, 7/7 holes untouched, path-ahead guard passed, `max_d_end=1.0`; RF2 end `0.063018382 kN` = `8.4218%` peak (above `<=5%` severance threshold); rejected `RF2_HOLD_JUMP_-36.8851PCT_OUTSIDE_PM5PCT` (`E_EL -40.4182%`, `E_FR +8.9726%`). Early-stop after h0.
- Snap-exception evaluation (V20 config has snap_exception disabled; no exception applied): hold-end RF2 ≈ `0.1223 kN` = `16.3%` peak (<40%), end `8.42%` peak (<40%), `|E_FR jump| = 8.97%` (<10%), healing 0, falling RF — would satisfy V21 snap-exception guards, but end RF2 `8.42%` would still be above `5%` severance at c14.
- Cycle 13 accepted at `25.88%` peak; meanwhile C1 V21 reached `0.4052%` peak severance in one job (14 accepted cycles) with same v2.3.0 family.

## Cost (`cycle_cost_breakdown.csv`)

- Coarse donor: `1443.80 s` total (`1392.32 s` solve, 2010 incs, 4070 iters, 2 cutbacks)
- Cycles 11–13: `589.49 s`, `660.95 s`, `1079.23 s` (`519.03`, `591.62`, `1007.37 s` solve)
- Cycle 14 h0: `939.44 s` total (`857.12 s` solve, 90 incs, 784 iters)

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case4_real_v20/` (58 harvested files)
  - 14 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C4_V20_composite_cycles01_08_13_14h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.{csv,json}`, `qstat_xf_1430749.mmaster02.txt`
- No duplicate submission: `1430749` submitted once 20 Dec 22:20 UTC; exited 21 Dec 00:17:45 UTC.

## Follow-up

- C1 V21 severance handoff sent for Muse confirmation; upon confirmation, freeze v2.3.0 and rerun remaining cases (C4/C3) on same version family (C4 V21 config needs late_stage + snap_exception).
