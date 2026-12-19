# 2026-12-19 — AUTODRV_V7_MONOTONIC_ROLLBACK_V1 (resumed interrupted session)

- Branch: `exp/autonomous-driver-v1`
- Master goal: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` **OPEN** (no GOAL_COMPLETE)
- New PBS submissions: 3 (1430582 C1 V7, 1430583 C4 V7, 1430584 C3 V5 MQ64); cumulative PBS 184 -> 187

## Prior uncommitted work validated
- `compute_rollback_donor_inc` disabled (returns None): rollback retry never steps the donor below accepted donor end u2.
- `prepare_cycle_attempt`: loads terminal donor end state; raises `ROLLBACK_U2_HOLD_BELOW_ACCEPTED_DONOR` if `u2_hold < accepted_donor_u2`; `u2_target = u2_hold + advance_mm` (driver halves advance per h); `rollback_monotonic_donor_end_hold=true`.
- `DRIVER_VERSION=1.2.0`; `emit_pbs_template`/Stage B builder `memory_gb` parameter; Case 3 V5 MQ64 profile (64GB, 36h, entryq->mediumq).
- Profiles added to trust root/preflight; guarded-upload allowlist extended for V7 C1/C4 and C3 V5 MQ64.

## Packages (frozen)
- `P0_case1_singlejob_v7_pathahead_entryq`: manifest `4AEAF993…`, PBS `96584FCE…`, bundle `11B35AFF…`, command `93822883…`.
- `P2_case4_singlejob_v7_pathahead_entryq`: manifest `31565300…`, PBS `CF9B24CE…`, bundle `44100F10…`, command `A40E90CE…`.
- `P3_case3_singlejob_v5_mediumq64_entryq`: manifest `2D5F3BE6…`, PBS `F198A1C4…`, bundle `F24C3C8C…`, command `813AD3DA…`.

## Tests
- `test_autonomous_driver_pathahead_upgrade.py` + `test_autonomous_driver_stageb_cases.py`: 15 passed (25.3 s).
- `test_autonomous_driver_abaqus_offline.py` + `test_autonomous_driver_v1.py`: 23 passed (8.95 s).
- `test_autonomous_driver_case3_pinhole.py`: 4 passed (182.17 s).
- Total 42 passed.

## Staging/preflight/submission
- Uploaded package files to `/scratchtemp/pr21vyci/runs/mode1_autodrv_{c1_singlejob_v7,c4_singlejob_v7,c3_singlejob_v5_mediumq64}_pathahead_entryq` (C3 dir is `mode1_autodrv_c3_singlejob_v5_mediumq64_entryq`).
- `Invoke-Mode1Execution.ps1 -VerifyOnly` PASS for all three; proof files `STAGE_B_C1_V7_PREFLIGHT_PROOF_20261219.json`, `STAGE_B_C4_V7_PREFLIGHT_PROOF_20261219.json`, `STAGE_C_C3_V5_MQ64_PREFLIGHT_PROOF_20261219.json`.
- Submitted via `Invoke-Mode1Execution.ps1` (technical preflight PASS, once-only accounting):
  - `1430582.mmaster02` `PK_AUTODRV_C1_SINGLEJOB_EQ_V7` (R shortq, 16GB/12h)
  - `1430583.mmaster02` `PK_AUTODRV_C4_SINGLEJOB_EQ_V7` (R shortq, 16GB/12h)
  - `1430584.mmaster02` `PK_AUTODRV_C3_SINGLEJOB_EQ_V5_MQ64` (Q mediumq, 64GB/36h)
- Submit proofs saved `STAGE_B_C1_V7_SUBMIT_PREFLIGHT_PROOF_20261219.json`, `STAGE_B_C4_V7_SUBMIT_PREFLIGHT_PROOF_20261219.json`, `STAGE_C_C3_V5_MQ64_SUBMIT_PREFLIGHT_PROOF_20261219.json`.

## Next
- Monitor 1430582/1430583/1430584 to terminal, harvest per-cycle images, terminal bridge handoff with image manifest. Master OPEN.
