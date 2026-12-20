# Autonomous Driver C1 V20 Terminal — 20 December 2026

- Job: `1430751.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V20`, `shortq`, F/Exit 0)
- Walltime `01:35:21`, cput `01:31:37`, memory `11,058,708 kb` (`11.06 GB`), eligible_time `00:04:19`, exec `mnode056/4`
- Driver `v2.2.0` (plain donor d interpolation + `d_lb := max(d_lb, d)` floor + H donor local interpolation cap + 12-decimal u2 + healing early-stop); config `case1_v12.json` (`u2_advance=0.000075`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **13**; peak RF2 `0.88753303 kN` (cycle 9); final accepted cycle-13 `0.32362511 kN` (`36.4634%` peak); **0 healing accepted** (`min_dd >= 0` in last cycles); severance <=5% peak not reached.
- Cycle trajectory (RF2 / % peak / hold jump / E_FR jump):
  1. 0.82816883 / 100.0% / -0.4790% / +13.2627%
  2. 0.83510852 / 100.0% / -0.2040% / +2.4158%
  3. 0.84351726 / 100.0% / -0.0083% / +0.1537%
  4. 0.85184679 / 100.0% / -0.0013% / +0.0300%
  5. 0.85995801 / 100.0% / 0.0% / 0.0%
  6. 0.86786875 / 100.0% / -0.0% / 0.0%
  7. 0.87550852 / 100.0% / -0.0% / +0.0009%
  8. 0.88268382 / 100.0% / -0.0004% / +0.0068%
  9. 0.88753303 / 100.0% / -0.0035% / +0.0673% (max_d 1.0)
  10. 0.77260543 / 87.0509% / -0.0992% / +2.0516%
  11. 0.63179585 / 71.1856% / -2.9223% / +10.4970%
  12. 0.46577206 / 52.4794% / -3.6798% / +6.6603%
  13. 0.32362511 / 36.4634% / -4.9350% / +4.0304%
  14. h0 rejected: RF2 end `0.090888552 kN` (`10.2406%` peak), hold jump `-8.0416%`, E_FR `+3.6614%`, max_d 1.0, 13638 elems, 0 healing; early-stop after h0.
- Cycle 14 h0 solved near severance (`10.24%` peak vs `<=5%` threshold) but rejected only for hold jump `-8.0416%` (`E_EL -8.4531%`, `E_FR +3.6614%`), not healing. All accepted cycles had 0 healing; max accepted elements `11059`; `/` no holes expected.

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v20/` (58 harvested files)
  - 14 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C1_V20_composite_cycles01_08_13_14h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430751.mmaster02.txt`
- Cost highlights: coarse donor `391.18 s` (`375.38 s` solve); cycle 10 `373.84 s`, cycle 11 `474.60 s`, cycle 12 `668.30 s`, cycle 13 `866.71 s`, cycle 14 h0 `995.70 s` (`922.15 s` solve); accepted elems grew 3778→11059.
- No duplicate submission: `1430751` submitted once 20 Dec 22:21 UTC; exited 23:08:20 UTC.

## Concurrent state

- C4 V20 `1430749.mmaster02` running (`v2.2.0` same driver): **8 accepted cycles** by 23:06 UTC (cycle 8 `0.26972225 kN` = `36.05%` peak, 0 healing, holes OK), cycle 9 running. Cycle 7 passed V17 healing wall (`35.66%` peak accepted, 0 healing).

- C3 V8 MQ64 `1430711.mmaster02` still queued (`mediumq`, 64GB/36h).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
