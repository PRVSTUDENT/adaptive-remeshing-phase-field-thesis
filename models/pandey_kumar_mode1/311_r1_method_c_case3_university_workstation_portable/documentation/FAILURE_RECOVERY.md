# Failure Diagnostics and Recovery Policy (`automatic_retry = false`)

1. **Preflight Fails (`WORKSTATION_PREFLIGHT_FAILED`)**:
   - Inspect `results/P311_WORKSTATION_PREFLIGHT.json`.
   - Zero ledger entries or scratch attempt directories are mutated.
2. **Awaiting Bounded Authorization (`PREFLIGHT_PASS_AWAITING_BOUNDED_AUTHORIZATION`)**:
   - Normal pre-execution outcome before Muse + user signoff. Zero Abaqus jobs launched.
3. **Datacheck or Solve Fails / Watchdog Terminates (`FAILED_*` or `TERMINATED_BY_WATCHDOG`)**:
   - `automatic_retry = false`: NEVER clear `workstation_state/stage_n1_once_only_ledger.json` or re-use reservation IDs blindly.
   - All authentic raw files inside `/scratch/$USER/method_c_case3_stage_n/attempts/<attempt_id>/`, `_exec_record.json`, `.sta`, `.dat`, `.msg`, stdout logs, and `results/N1_DIAGNOSTIC_REPORT.md` are preserved intact and synced to Google Drive.
   - Package the preserved evidence for independent Muse failure diagnosis before issuing any new bounded reservation.
4. **Raw Damage Out of Exact `[0.0, 1.0]` (`N1-RAW-BOUNDS-01`)**:
   - `postprocess.sh` still extracts all data, builds figures and `N1_INDEPENDENT_REVIEW_HANDOFF.json`, sets `n2_authorized_exact_raw = false`, and holds N2 for independent review.
