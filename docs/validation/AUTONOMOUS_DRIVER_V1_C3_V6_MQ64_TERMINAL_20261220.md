# Autonomous Driver C3 V6 MQ64 Terminal — 20 December 2026

- Job: `1430648.mmaster02` (`PK_AUTODRV_C3_SINGLEJOB_EQ_V6_MQ64`, `mediumq`, F/Exit 0)
- Walltime `01:26:28`, cput `01:23:18`, memory `22,409,728 kb` (`22.41 GB` of `64 GB` — OOM remains cleared)
- Driver `v1.9.0`; config `case3_v3.json` (allowed_max_level=4, max_refinement_iterations=5, settle 0.25, early stop, cost CSV)
- Status `STOPPED_PHYSICAL_SNAP_EVENT`; termination `STEP1_HOLD_GATE_BREACH_INVARIANT_UNDER_MONOTONIC_HALF_ADVANCE`
- Accepted cycles: **2**; coarse donor RF2 `3.3764779 kN`; accepted c1 `4.795315 kN` (peak, 100%), c2 `4.3504048 kN` (`90.722%` peak); `0` healing accepted, `3/3` holes untouched.
- Cycle 3:
  - `h0` (advance 0.025): refined mesh 13487 elems / 12502 nodes; hold jump `-12.1343%` + `DAMAGE_HEALING_COUNT_2`; final RF2 `2.7831129 kN` (58.05% peak), 0 healing.
  - `h1` (advance 0.0125): identical mesh and hold end state, hold jump `-12.1343%`, 0 healing, final RF2 `2.8075309 kN` (58.55% peak).
  - Early stop `stop_hold_breach_invariant_under_halving` at halving_level 1; halving advance does not change Step-1 Hold response.
- Native per-cycle cost (`cycle_cost_breakdown.csv`):
  - coarse donor 1033.94 s (solve 987.45 s)
  - c1 597.16 s (solve 313.69 s, prep 261.22 s, post 22.24 s)
  - c2 822.63 s (solve 528.95 s, prep 264.46 s, post 29.22 s)
  - c3 h0 1328.24 s (solve 989.97 s, prep 285.30 s, post 52.96 s)
  - c3 h1 1401.17 s (solve 1049.83 s, prep 303.19 s, post 48.14 s)

## Evidence

- `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v6_mq64/` (28 harvested files)
  - 4 per-cycle mesh+damage PNGs and 2x2 composite `figures/cycle_mesh_damage/C3_V6_composite_cycles01_02_03h0_03h1_mesh_damage.png`
  - `cycle_cost_breakdown.{json,csv}`, `harvest_audit.json`, `run_summary.json`, `full_history.csv`, `qstat_xf_1430648.mmaster02.txt`
- No duplicate submission: C3 V6 MQ64 submitted once 20 Dec 09:44 UTC; 1430648 exited 11:11:05 UTC.

## Active follow-ups

- C1 V16 `1430649.mmaster02` running: 5 accepted cycles (peak `0.88275097 kN`, c5 `99.3983%` peak), cycle 6 active.
- C4 V17 `1430652.mmaster02` running (R shortq; `u2_advance=0.0001`, `step2_settle_frac=0.40`, 80 incs), coarse donor active.
- Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.
