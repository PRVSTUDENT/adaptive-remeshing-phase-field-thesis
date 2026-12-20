# Autonomous Driver C1 V19R1 Terminal — 20 December 2026

- Job: `1430737.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V19R1`, `shortq`, F/Exit 0)
- Walltime `00:55:41`, cput `00:52:51`, memory `10,035,824 kb` (`10.04 GB`), eligible_time `00:14:25`, exec `mnode017/3`
- Driver `v2.1.0`; config `case1_v11.json` (same cycle params: `u2_advance=0.000075`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop, 12-decimal u2)
- V19 change: H element-max floor removed (donor local interpolation cap); nodal d max-preserving kept with `d_lb := max(d_lb, d)` floor; healing early-stop kept.
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **10**; peak RF2 `0.84927277 kN`; final accepted cycle-10 `0.6273599 kN` (`73.8702%` peak); severance not reached.
- Cycle trajectory (RF2 / % peak / hold jump / E_FR jump):
  1. 0.82039092 / 99.60% / -1.4804% / +60.34%
  2. 0.82281625 / 99.90% / -0.8273% / +32.75%
  3. 0.82758615 / 100.0% / -0.5377% / +26.87%
  4. 0.83261679 / 100.0% / -0.4928% / +21.98%
  5. 0.83743245 / 100.0% / -0.5080% / +25.68%
  6. 0.84199447 / 100.0% / -0.5267% / +20.32%
  7. 0.84601402 / 100.0% / -0.5768% / +18.15%
  8. 0.84927277 / 100.0% / -0.6332% / +15.88%
  9. 0.78590195 / 92.54% / -0.7566% / +16.05% (max_d 1.0)
  10. 0.6273599 / 73.87% / -3.0082% / +19.80% (max_d 1.0)
  11. h0 rejected: RF2 end `0.47389828 kN` (`55.80%` peak), hold jump `-7.3744%`, E_FR `+26.4172%`, `max_d 1.0`, 14334 elems, 0 healing; early-stop after h0.
- All accepted cycles had `0` healing (`0` accepted total), max accepted elements `10748`; no holes expected. Cycle 11 rejection is hold-only (`RF2_HOLD_JUMP_-7.3744PCT`), no healing, after 90 increments/766 iterations.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v19r1/` (49 harvested files)
  - 11 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C1_V19R1_composite_cycles01_08_10_11h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430737.mmaster02.txt`
- Cost highlights: coarse donor `342.94 s` (`328.73 s` solve); cycles 1–8 `128.56–198.87 s` each; cycle 9 `362.30 s`; cycle 10 `615.25 s`; cycle 11 h0 `746.27 s` (`689.85 s` solve).
- No duplicate submission: `1430737` submitted once 20 Dec 19:55 UTC by V19R1 package; exited 21:07:11 UTC.

## Concurrent state

- C4 V20 `1430749.mmaster02` submitted once (v2.2.0 plain donor d interpolation + d_lb floor + H interpolation cap); queued on shortq.
- C3 V8 MQ64 `1430711.mmaster02` still queued (`mediumq`, 64GB/36h).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
