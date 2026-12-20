# Autonomous Driver C1 V15 Terminal — 20 December 2026

- Job: `1430644.mmaster02` (`PK_AUTODRV_C1_SINGLEJOB_EQ_V15`, `shortq`, F/Exit 0)
- Walltime `01:50:54`, cput `01:47:57`, memory `10,161,416 kb`
- Driver `v1.8.0`; config `case1_v7.json` (sha256 `B8A742C808D9B2DEE4DE9AF87B8150A2901FFBA610736D697618E68368390975`)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `GATE_BREACH_AFTER_4_ATTEMPTS_MAX_HALVINGS_3_PRESERVE_FOR_REVIEW`
- Accepted cycles: **8** (furthest autonomous C1 so far); peak RF2 `0.89448193 kN`, final RF2 `0.49415926 kN` = `55.2453%` peak; severance threshold `0.044724097 kN` (`5%` peak) not reached.
- `0` damage healing, `0` hanging ties, max accepted elements `8540`, `max_d_end=1.0`.
- Cycle 9 attempts `h0..h3` all SOLVED then rejected with identical `RF2_HOLD_JUMP_-6.0942PCT_OUTSIDE_PM5PCT` (all 10852 elements / 9103 nodes, identical Step-1 Hold end RF2 ~0.3447 kN). Halving advance does not change the Step-1 Hold response; this is a deterministic Step-1 Hold-only breach, which motivated the V16 early-stop and settle-plateau fixes.
- Acceptance history (u2 target mm / RF2 endpoint kN / hold jump %):
  1. 0.006446 / 0.83658473 / -0.4790
  2. 0.006596 / 0.85173555 / -0.2142
  3. 0.006746 / 0.86792347 / -0.0104
  4. 0.006896 / 0.88307819 / -0.0072
  5. 0.007046 / 0.89448193 / -0.0212 (peak)
  6. 0.007196 / 0.78639299 / -0.3722
  7. 0.007346 / 0.65557132 / -3.2322
  8. 0.007496 / 0.49415926 / -4.1844

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case1_real_v15/`
  - 52 harvested files (`harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430644.mmaster02.txt`)
  - 12 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C1_V15_composite_cycles04_08_09h1_09h3_mesh_damage.png`
- No duplicate submission: C1 V15 was submitted once on 20 Dec 08:46 UTC; 1430644 exited 10:37:36 UTC.

## Follow-up

- C1 V16 (`P0_case1_singlejob_v16_pathahead_entryq`, config `case1_v8.json`, driver v1.9.0, 80 Step-2 increments with `step2_settle_frac=0.25`, `stop_on_invariant_hold_breach=true`) was staged/VerifyOnly PASS earlier and **submitted once as `1430649.mmaster02`** immediately after 1430644 terminal (preflight PASS, once-only accounting).
- C4 V16 `1430645` (7 accepted cycles, 29.31% peak, cycle 8 running) and C3 V6 MQ64 `1430648` (2 accepted cycles, 90.72% peak, cycle 3 running) remain active.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
