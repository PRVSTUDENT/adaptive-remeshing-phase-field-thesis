# Package 311 R1 — Portable University Workstation Execution (`imfd024`)

## Target Environment
- Hostname: `imfd024` (Debian Linux 13.8, user `pr21vyci`, no `sudo`)
- Abaqus: `/app/bin/abq2025`
- Intel Fortran: `/app/intel/oneapi/setvars.sh` (`ifort 2021.5.0`)
- Python: `/usr/bin/python3` (`3.13.5`, `numpy`, `matplotlib`)
- Permanent Raw Backup Archive: `$HOME/Master_thesis/Method_C_Case3_Stage_N_Archive`
- Authoritative Once-Only State & Lock: `$HOME/.local/state/method_c_case3_stage_n1`
- Remote Monitoring Target: `gdrive:Master_thesis/Method_C_Case3_Stage_N` (allowlist only, `600 s` interval)
- Isolated Scratch Runs: `/scratch/$USER/method_c_case3_stage_n` (leaves `/scratch/$USER/method_c_all_benchmarks_pc` and `$HOME/scripts/sync_method_c.sh` untouched)

## Single-Command Initiation & Authorization Safety
1. Run the single copy-paste command in `ONE_COMMAND.txt` on `imfd024`. It verifies the exact ZIP SHA-256, rejects unsafe paths, extracts cleanly into `$HOME/Master_thesis/Method_C_Case3_Stage_N_P311_R1`, runs standalone offline smoke tests, and invokes `run_stage_n1.sh`.
2. Without an approved `configuration/authorized_execution.json` + matching `configuration/approved_muse_review.json`, `run_stage_n1.sh` stops cleanly after preflight (`0` Abaqus runs).
3. Once authorized, run `bash "$HOME/Master_thesis/Method_C_Case3_Stage_N_P311_R1/run_stage_n1.sh" --detached`. Monitor via `bash "$HOME/Master_thesis/Method_C_Case3_Stage_N_P311_R1/monitor_status.sh"`.
4. Execution preserves all raw/partial files permanently to `$HOME/Master_thesis/Method_C_Case3_Stage_N_Archive/` and **stops strictly before N2** awaiting independent Muse N1 review.
