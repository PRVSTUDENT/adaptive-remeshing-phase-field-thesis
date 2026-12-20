# Autonomous Driver C1 V18 Terminal — 20 December 2026

- Job: `1430710.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V18`, `shortq`, F/Exit 0)
- Walltime `00:58:01`, cput `00:54:57`, memory `8,364,572 kb` (`8.36 GB`), eligible_time `02:28:37`; submitted 15:52:13 CET, started 18:20:48 CET, exited 19:18:57 CET
- Driver `v2.0.0`; config `case1_v10.json` (`u2_advance=0.000075`, 80 Step-2 incs, `step2_settle_frac=0.40`, early stop, 12-decimal u2; max-preserving d/H transfer + `d_lb := max(d_lb, transferred d)` floor + invariant healing early-stop)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **9**; peak RF2 `0.83702933 kN` (cycle 6); final accepted cycle-9 `0.59599419 kN` (`71.2035%` peak); severance not reached (threshold `0.041851467 kN`).
- Cycles 1–9 accepted: hold jumps `-0.5839%` to `-4.182%` (cycle 9 `-4.182%`, inside ±5% hold gate), transfer inc1 `-0.4624%` to `-2.5217%`, `0` d/H healing, path-ahead guard passed, no hanging ties; elems 3778 → 9885; RF2 0.8188 → 0.8370 kN peak (c1–c6), then softening 0.8351 (c7) → 0.7480 (c8) → 0.5960 kN (c9).
- Cycle 10 h0 solved on 13193-el mesh: RF2 `0.46653417 kN` (`55.7369%` peak), hold jump `-6.0175%`, `e_fr` `+24.8176%`, transfer inc1 `-3.8416%`, `0` healing, 0 holes detected (case 1 has no hole), path-ahead guard passed; rejected `RF2_HOLD_JUMP_-6.0175PCT_OUTSIDE_PM5PCT`; early stop (`rejected_attempts=1`, no halving attempts).
- prepare_meta cycle 10: `transfer_max_preserving=true`; `d_lb_floor.enabled=true` (`raised_nodes=0`); `damage_pin.enabled=true` (`node_count=219`); donor `h<=l0/2` guard passed after 3 iteration levels.
- Cost (`cycle_cost_breakdown.csv`): coarse donor `412.15 s` total (`396.08 s` solve); cycles 1–9 `187.83–574.09 s` total; cycle 10 `617.19 s` (`564.91 s` solve).

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v18/` (47 files)
  - 10 per-cycle mesh+damage PNGs + 2x2 composite `figures/cycle_mesh_damage/C1_V18_composite_cycles01_05_09_10h0_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430710.mmaster02.txt`, `attempts/cycle10_att01_h0/prepare_meta.json`
- Harvest executed once by supervisor takeover (Agent 4) via `harvest_autodrv_run.py` (46 file hashes; 35 remote files; archive 1,611,455 bytes); no re-harvest, no duplicate submission.
- No duplicate submission: C1 V18 submitted once 20 Dec 14:52:14 UTC; `1430710` exited 18:18:57 UTC (19:18:57 CET).

## Concurrent state

- C4 V18 `1430705.mmaster02` terminal (`STOPPED_PHYSICAL_SNAP_EVENT`, 0 accepted, c1 h0 hold -6.3724%, E_FR +114.44%) — harvested `case4_real_v18`; separate terminal handoff.
- C3 V8 MQ64 `1430711.mmaster02` still queued (`mediumq`, 64GB insufficient memory at last check).
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
