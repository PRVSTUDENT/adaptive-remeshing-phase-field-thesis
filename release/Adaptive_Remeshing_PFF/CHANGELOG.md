# Changelog (`Adaptive_Remeshing_PFF`)

## `0.1.0-rc1` (2026-12-09 — Pre-Freeze Supervisor Review Scaffold)
- Initialized isolated portable release workspace (`SUPERVISOR_RELEASE_01..02`) free of personal paths, credentials, and controller infrastructure.
- Documented Case 1 primary benchmark (`1425061` vs `1425082`) and Case 3 supplementary benchmark (`imfd026` N1 donor + `INCR_U` Control A live qualification).
- Added portable `run_benchmark.py --check-env` / `--mode verify-offline` entrypoint, `requirements.txt`, `config/case1_mode1.json`, `config/case3_notch_holes.json`, and `KNOWN_LIMITATIONS.md`.
