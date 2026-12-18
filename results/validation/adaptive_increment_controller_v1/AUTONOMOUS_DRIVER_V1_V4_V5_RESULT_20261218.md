# Autonomous driver Case 2 V4/V5 severance result (2026-12-18)

## V4 (job `1430223.mmaster02`) — preserved incomplete attempt

- Package `P1_case2_singlejob_v4_entryq` (manifest `48DA2906…`, PBS `41EF1BE1…`, bundle `2F86F7DB…`), config `case2_v4.json` (`max_cycles=40`, `u2_advance_mm=0.0003`, gates/physics unchanged).
- PBS `F`, `Exit_status=0`, `shortq`, 1 CPU/16GB, wall `01:22:54`, cput `01:20:07`, mem `7,181,868 kb`.
- **16 accepted cycles, 4 rejected attempts (cycle 17), `STOPPED_PHYSICAL_SNAP_EVENT`**; final `u2=0.010268 mm`, `RF2=0.051434 kN` = **8.0319% peak** (threshold 0.032019 kN, not reached). Max |hold RF2 jump| among accepted `4.8989%` (cycle 16) ≤5%; 0 d/h healing; hole 1/1 untouched.
- **Root cause diagnosed**: `select_cavity_eids` derived the corridor y-band from `tip_y` of the single maximum-d node. At cycle 17 that node jumped to the far-side rim `(0.75,0.65)`, shifting `y_lo` from `0.45` to `0.4783` and reducing the cavity from 59 to 42 base elements; receiver mesh changed `3310 -> 3206` elements (`2776 Q4 + 534 T3 -> 2792 Q4 + 414 T3`). All four halved attempts (`advance 0.0003 -> 0.0000375 mm`) failed Step-1 Hold Newton convergence at constant `u2=0.010268` (22 iterations x 10 cutbacks, Abaqus nonzero exit; residual `-4.083e5` at node 3078 DOF 3).
- **Fix (V5)**: corridor y-band uses the damaged-node band ± `half_height` (`min(ys)-half_h`, `max(ys)+half_h`), independent of which node holds `dmax`. Generalizable, no benchmark-specific corridor seeding, no gate/physics/UEL/tolerance change. Regression test `test_autonomous_driver_case2_v5.py::test_02_corridor_y_band_independent_of_dmax_node_jump` verifies identical corridor/eids when dmax node jumps.

## V5 (job `1430233.mmaster02`) — **COMPLETED_SEVERANCE**

- Package `P1_case2_singlejob_v5_entryq` (manifest `D389E2FB…`, PBS `3AD6C6F8…`, bundle `8A770581…`, command `A1B6F02D…`), config `case2_v5.json` (`max_cycles=40`, `u2_advance_mm=0.0003`, gates/physics unchanged).
- PBS `F`, **`Exit_status=0`**, `shortq`, 1 CPU/16GB, wall **`01:30:04`**, cput `01:26:21`, mem `9,094,448 kb`, `run_count=1`.
- **23 accepted cycles, 0 rejected, 0 interrupted**; `status=COMPLETED_SEVERANCE`, `termination_reason=RF2_TERMINAL_LE_SEVERANCE_FRACTION_OF_PEAK`.
- Peak `RF2=0.640374 kN` (cycle 2); final `RF2=0.031333 kN` = **4.893% of peak** ≤ 5% threshold (`0.032018691 kN`); `u2=0.012368 mm`; `elems=3310` (`2776 Q4 + 534 T3`), `3184` nodes, 0 hanging ties, 1/1 hole untouched; `max_d=1.0`, 84 nodes `d>=0.5`; tip `(0.5887894034, 0.5709224343)` at hole rim (`-7.334e-09 mm`); `d_healing=0`, `h_healing=0`; max |hold RF2 jump| `4.8989%` (cycle 16) ≤5%; all cycles Exit 0/SOLVED.
- **Cost**: driver wall `5397.67 s` (`89.96 min`), solver wall incl rejected `4860.20 s` (`81.0 min`, accepted cycles `4388.33 s`, coarse donor `471.87 s`); one PBS allocation total wall `01:30:04` (`90.07 min`).
- Evidence: `results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v5/` (run_summary, checkpoint, config_snapshot, cost_accounting, driver.log.jsonl, full_history.json/.csv, manifest, qstat_xf, PBS log, donor metadata). Structured result: `AUTONOMOUS_DRIVER_V1_C2_V4_V5_RESULT_20261218.json`.

## Stage B (submitted in parallel after V5 PASS)

- **Case 1**: package `P0_case1_singlejob_v1_entryq`, job `PK_AUTODRV_C1_SINGLEJOB_EQ_V1`, PBS **`1430241.mmaster02`**, config `case1_v1.json` (`max_cycles=30`, `u2_advance_mm=0.0003`, projected end `0.015934 mm` > recorded `0.009734 mm`), preflight PASS.
- **Case 4**: package `P2_case4_singlejob_v1_entryq`, job `PK_AUTODRV_C4_SINGLEJOB_EQ_V1`, PBS **`1430242.mmaster02`**, config `case4_v1.json` (`max_cycles=30`, `u2_advance_mm=0.0004`, projected end `0.017650 mm` > recorded `0.012500 mm`), preflight PASS.
- Both 1 CPU/16GB/12h `entryq -> shortq`, once-only submissions, unchanged gates/UEL/physics; multi-profile trust-root/preflight/SSH registration; tests **32 passed**.
