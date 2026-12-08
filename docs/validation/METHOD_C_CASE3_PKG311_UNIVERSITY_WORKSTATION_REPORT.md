# Package 311 — Portable University Workstation (`imfd024`) Stage N1 Package Report

- **Task ID**: `METHOD-C-CASE3-PKG311-WORKSTATION-PORTABLE-20261208`
- **Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`, waiting on bounded authorization & live university workstation execution)
- **Package Directory**: [311_method_c_case3_university_workstation_portable](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/311_method_c_case3_university_workstation_portable)
- **Portable ZIP Archive**: `C:\Users\pruth\Downloads\Method_C_Case3_Stage_N1_University_PC_P311.zip`
  - **SHA-256**: `99ED883C2A13A825BCDC3BC3635E8F6D5D7724EDC8C800775C58949109CE9096`
  - **Compressed Size**: `783,279` bytes (`0.75 MiB`)
  - **Uncompressed Content Size**: `6,607,035` bytes (`6.30 MiB`, `48` files with UNIX LF line endings and `0755` permissions on all `.sh` scripts)

## 1. Preserved Frozen Baselines & Zero Unauthorized Executions
- `0` local Windows Abaqus executions, `0` HPC PBS submissions (`cumulative_pbs_submissions = 113` preserved), `0` HPC SSH connections.
- Bitwise preserved:
  - Frozen Stage N commit `199a50dec8f4a599f8f7ae08b25d459796d3cc6d`
  - Package 304 UEL `f42_mixed_uel_v3_r2.for`: `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`
  - Serialized N1 deck `PK_C3_STAGE_N1_C0_CONSTR.inp` (`47,557` lines, LF): `359A50827C72BCB852CE682737BD61084560F800B5745C00D6C77C13126F673B` (`0` structural diffs vs Package 310 deck; `4,813` nodes, `4,542` Q4 + `129` T3 = `4,671` physical elements, `4,812` U5 nodes, `18,297` Gauss points, max SVARS coord error `0.0 mm <= 1e-12 mm`)
  - Execution limits (`5AD3B0F5...`) & Stage N criteria (`C5632CDC...`)
  - Frozen UELs (`CE8D5EDC...`, `D9C47D11...`), Package 303 (`D594E41B...`), shared GP engine (`6B421EB1...`), Cases 1/2/5, Packages 171 R12 & 296–310, and `MA_AdaptiveRemeshing_Report_2026/`.

## 2. Workstation Portability & `P310-PREFLIGHT-01..08` Closure
Package 311 adapts Package 310 safeguards for Debian Linux 13.8 workstation `imfd024` (`pr21vyci`, no `sudo`, `/app/bin/abq2025`, `/app/intel/oneapi/setvars.sh`, `ifort 2021.5.0`, `/usr/bin/python3` 3.13.5 + NumPy + Matplotlib, `$HOME/.local/bin/rclone` 1.76.0):
- **Single-command safety (`run_stage_n1.sh` & `ONE_COMMAND.txt`)**: Runs preflight automatically (`results/P311_WORKSTATION_PREFLIGHT.json`), checks `configuration/authorized_execution.json`, and stops cleanly with `0` Abaqus launches (`PREFLIGHT_ONLY_AWAITING_BOUNDED_AUTHORIZATION`) until Muse + user approval installs real non-fallback `n1_dc_reservation_id` and `n1_solve_reservation_id` bound to package hashes (`P310-PREFLIGHT-04`).
- **Ledger & Execution Record Parity (`P310-PREFLIGHT-01` & `02`)**: Requires `N1_DC` ledger entry in exact `COMPLETED` state, exact `attempt_id`/`reservation_id`/`attempt_dir` match, finite timestamps, `rc=0`, `timed_out_reason=None`, `solver_process_exited=True`, `descendants_verified_dead=True`, exact `stdout_sha256`, and reopens/rehashes all original datacheck artifacts before solve.
- **Datacheck vs Solve Watchdogs (`P310-PREFLIGHT-03` & `08`)**: Enforces `1800 s` finite wall limit on datacheck (`enforce_accepted_increment_watchdog=False`) and `7200 s` unique chronological `(step, inc)` `.sta` inactivity + `28800 s` wall cap on 1-CPU solve; escalates PGID `SIGTERM -> SIGKILL` and scans `/proc/*/stat` after BOTH normal exit and timeout kill.
- **Memory & Isolation (`P310-PREFLIGHT-05`)**: Checks `/proc/meminfo` (`MemAvailable >= 12.0 GiB`) and `/scratch/$USER` free space (`>= 30.0 GiB`) against Abaqus `memory="8 gb"` margin; never modifies or stops `/scratch/$USER/method_c_all_benchmarks_pc` or `$HOME/scripts/sync_method_c.sh`; excludes binary solver outputs from lightweight `rclone` monitoring sync to `gdrive:Master_thesis/Method_C_Case3_Stage_N`.
- **SciPy Independence Guarantee**: `scientific_audit.py` inspects SciPy availability honestly (`scipy_installed_in_python`) and applies a fail-closed guard on Package 301's top-level `scipy` import so full-geometry Stage N1 NumPy+Matplotlib auditing runs cleanly on Debian `/usr/bin/python3` without `sudo apt install`.
- **N1 -> N2 Boundary**: Stops strictly after Stage N1 raw collection (`P310-PREFLIGHT-07`), `/app/bin/abq2025 python` ODB extraction (`odb_extract_abq.py`), frozen `307`/`305` scientific audit, 3 specimen figures, `N1_INDEPENDENT_REVIEW_HANDOFF.json`, and `Method_C_Case3_Stage_N1_Review_Bundle.tar.gz`.

## 3. Verification Performed Locally
- **Package Build & Extracted ZIP Self-Check**: `py -3 -u scripts\validation\build_case3_stage_n1_workstation_package311.py` (Exit `0`, `48` files, 100% `SHA256SUMS.txt` & `N0-DECK-01` & semantic parity match).
- **Shell Syntax**: `C:\Program Files\Git\bin\bash.exe -n` passed (`8/8` `.sh` scripts).
- **Combined Case 3 Pytest**: `py -3 -m pytest (Get-Item tests\unit\test_case3*.py).FullName -s -q` -> **`112 passed in 127.61s (0:02:07)`** (`0` skipped; includes `8/8` tests in [test_case3_package311_workstation_portable.py](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_case3_package311_workstation_portable.py)).
- **Standalone Package Smoke Tests**: `py -3 -m unittest discover -s models\pandey_kumar_mode1\311_method_c_case3_university_workstation_portable\tests\offline_smoke_tests -v` -> **`7 passed in 1.029s`**.
- **Governance & Bridge PS1 Suites**: `test_agy_policy.ps1`, `test_bridge_research_contract.ps1` (`49/49` checks), `test_bridge_thesis_review.ps1` -> **ALL PASS (Exit `0`)**.

## 4. Pending Workstation Live Runtime Checks (On `imfd024`)
The following can only execute live on university workstation `imfd024` during Step 1 (`preflight.sh`) and authorized execution:
1. Live host identity (`imfd024` / `pr21vyci` / Debian 13.8), `/proc/meminfo` free RAM & `/scratch/pr21vyci` NVMe space.
2. Live `/app/intel/oneapi/setvars.sh` + `ifort 2021.5.0` banner, `/app/bin/abq2025 information=release`, and read-only `/app/bin/abq2025 licensing -r`.
3. Live `$HOME/.local/bin/rclone listremotes` verification for `gdrive:`.
4. Live `N0-LICENSE-01` `.msg` and stdout organization attribution corroboration during bounded N1 datacheck.
