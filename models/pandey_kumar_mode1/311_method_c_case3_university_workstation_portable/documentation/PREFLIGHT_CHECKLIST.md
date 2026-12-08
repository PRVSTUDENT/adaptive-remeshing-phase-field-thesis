# Preflight & P310 Closure Checklist

| Gate | Requirement | Enforced Where |
|---|---|---|
| `P310-PREFLIGHT-01` | Require existing `N1_DC` ledger entry in exact `COMPLETED` status bound to exact `reservation_id`, `attempt_dir`, `authorization_sha256` | `src/execution_provenance.py` (`verify_datacheck_receipt_for_solve`) |
| `P310-PREFLIGHT-02` | Require `exec_record.json` matching exact `attempt_id`, `reservation_id`, `attempt_dir`, finite `launch_epoch`/`exit_epoch`, `returncode=0`, `timed_out_reason=None`, `solver_process_exited=True`, `descendants_verified_dead=True`, exact `stdout_sha256` | `src/solver_watchdog.py` + `verify_datacheck_strict` |
| `P310-PREFLIGHT-03` | Finite `1800 s` wall cap ONLY for datacheck (`enforce_accepted_increment_watchdog=False`); `7200 s` unique `(step,inc)` + `28800 s` wall cap for solve | `src/execution_controller.py` + `configuration/execution_limits.json` |
| `P310-PREFLIGHT-04` | Fail-closed rejection when `authorized_execution.json` or non-fallback `n1_dc_reservation_id`/`n1_solve_reservation_id` is absent or SHA-mismatched | `verify_authorized_execution` |
| `P310-PREFLIGHT-05` | Check `/proc/meminfo` (`MemAvailable >= 12 GB`) vs Abaqus `memory=8 gb` allocation + `/scratch` free space (`>= 30 GB`) | `probe_workstation_environment` |
| `P310-PREFLIGHT-06` | Direct parser verification of semantic deck equivalence (4,813 nodes, 4,542 Q4 + 129 T3 = 4,671 phys, 4,812 U5, 18,297 GPs, `SVARS(4)`, `H=0`, `[0,1]`, STATIC `0.05` -> RIKS `0.0575`) | `verify_semantic_deck_equivalence` |
| `P310-PREFLIGHT-07` | Separate raw artifact availability (`ready_for_frozen_n1_audit`) from Abaqus Python ODB extraction & frozen scientific acceptance | `src/state_extraction.py` + `src/scientific_audit.py` |
| `P310-PREFLIGHT-08` | Unconditional POSIX PGID `SIGTERM -> SIGKILL` and `/proc/*/stat` probe on BOTH normal completion and watchdog timeout | `src/solver_watchdog.py` (`probe_posix_pgid_survivors`) |
| `N0-LICENSE-01` | Read-only preflight probe + mandatory live `.msg`/stdout attribution check rejecting `Team-SolidSQUAD` and unverified `localhost:9999` | `verify_license_attribution_corroboration` |
