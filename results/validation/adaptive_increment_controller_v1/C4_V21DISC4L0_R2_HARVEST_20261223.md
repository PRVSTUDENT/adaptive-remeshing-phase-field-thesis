# C4 V21DISC4L0 R2 harvest — job 1431218 (23 Dec 2026)

## Terminal state

- **PBS:** `1431218.mmaster02` (`PK_AUTODRV_C4_SINGLEJOB_EQ_V21DISC4L0_R2`), mediumq 64 GB / 36 h; state **F**, **Exit_status −20**, substate 93.
- **Assessment:** terminated externally/scheduler during **cycle 31**; no driver terminal event was written; checkpoint remains `status=RUNNING`, `phase=cycle_loop`, `accepted_cycles=30`, `current_cycle=31`, `in_progress=cycle31_att01_h0_r1`. Last complete accepted state is **cycle 30**.
- **NOT SEVERED.** Severance threshold = 5% peak = `0.036248383 kN`; last accepted RF2 = `0.044232233 kN` = **6.1013% peak**, i.e. **1.1013 percentage points / 0.00798385 kN above** the severance threshold.
- Remote `run_summary.json` pre-existed R2 (timestamp 00:54, accepted_cycles 5) and is preserved as `run_summary.preexisting_stale_20261223.json`; it is not used for R2 facts. `manifest.preexisting_stale_20261223.json` likewise preserved.

## Cycle / peak / snaps / healing

- **Last accepted:** cycle **30**, `cycle30_att01_h0_r1`, RF2 `0.044232233 kN`, **6.1013% peak**, hold-end jump `−1.2721%`, `E_el` jump `−1.329%`, `E_FR` jump `+0.1803%`, healing d/h `0/0`, snap_exception `false`, **22,750 elements** (7,693 Q4 + 15,057 T3; 15,985 nodes), u2 `0.00702007 mm`, advance `5e-5 mm`.
- **Peak:** `0.72496766 kN`; vs Normal `0.740600 kN` = **−2.111% PASS (5%)**; vs Method A `0.725083 kN` = **−0.016% PASS (5%)**.
- **Accepted cycles:** 30 (cycles 1–30; 29 `ACCEPTED` + 1 `ACCEPTED_DOCUMENTED_SNAP`).
- **Rejected attempts:** 2 gate breaches at cycle 6 (`cycle06_att01_h0`, `cycle06_att02_h1`, each RF2 hold jump −7.3010% outside ±5%), plus 1 interrupted (`cycle06_att03_h2`, interrupted-before-commit found at resume).
- **Snap exceptions:** 1 — `cycle06_att04_h1_r1`, accepted under documented snap exception, RF2 hold jump **−7.3010%**, at **69.2547% peak**, healing 0/0, disclosed. No other snap exception applied.
- **Healing:** 0/0 across all rows (no d or h healing events).
- **Elements:** history start `11,970` → final/max `22,750` (coarse donor 9,847).

## Cost (driver accounting, includes rejected cycles)

- Total solver wall time incl. rejected: **28,900.166 s** = **481.67 min**.
- Accepted solver wall: 20,336.86 s; documented-snap attempt solver wall: 680.626 s (driver bucket: `ACCEPTED_DOCUMENTED_SNAP`); rejected gate breaches: 1,615.145 s; interrupted: 0 s; coarse donor: 6,267.534 s. Driver total rejected bucket 2,295.771 s = gate breaches 1,615.145 + documented-snap 680.626.
- Total driver wall time: **31,729.737 s** = **528.83 min**.

## Separate images (C4 cycle 30)

- Mesh-only (commit `ed3ee37dc9658f99d6768637cc6a97cf630d9f5a`):  
  `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/ed3ee37dc9658f99d6768637cc6a97cf630d9f5a/results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_cycle30_mesh_only.png`
- Damage-only, no mesh edges (commit `ed3ee37dc9658f99d6768637cc6a97cf630d9f5a`):  
  `https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/ed3ee37dc9658f99d6768637cc6a97cf630d9f5a/results/validation/adaptive_increment_controller_v1/separate_frames_20261223/C4_cycle30_damage_only.png`

Evidence files (`full_history.json/csv`, `checkpoint.json`, `cost_accounting.json`, `cycle_cost_breakdown.*`, `driver.log.jsonl`, `config_snapshot.json`) are under `autonomous_driver_v1_evidence/case4_real_v21disc4l0_r2/`.
