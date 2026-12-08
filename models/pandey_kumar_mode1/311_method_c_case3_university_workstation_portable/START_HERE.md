# Package 311 — Portable University Workstation Execution (`imfd024`)

## Target Environment
- Hostname: `imfd024` (Debian Linux 13.8, user `pr21vyci`, no `sudo`)
- Abaqus: `/app/bin/abq2025`
- Intel Fortran: `/app/intel/oneapi/setvars.sh` (`ifort 2021.5.0`)
- Python: `/usr/bin/python3` (`3.13.5`, `numpy`, `matplotlib`)
- Cloud backup: `$HOME/.local/bin/rclone` -> `gdrive:Master_thesis/Method_C_Case3_Stage_N`
- Default scratch workspace: `/scratch/$USER/method_c_case3_stage_n` (leaves `/scratch/$USER/method_c_all_benchmarks_pc` and `$HOME/scripts/sync_method_c.sh` untouched)

## Workflow Sequence
1. Extract `Method_C_Case3_Stage_N1_University_PC_P311.zip` into `"$HOME/Master_thesis/Method_C_Case3_Stage_N"`.
2. Run offline package smoke tests and workstation preflight (safe before authorization; launches ZERO Abaqus jobs):
   ```bash
   /usr/bin/python3 -m unittest discover -s "$HOME/Master_thesis/Method_C_Case3_Stage_N/tests/offline_smoke_tests" -v
   bash "$HOME/Master_thesis/Method_C_Case3_Stage_N/run_stage_n1.sh"
   ```
3. Inspect `results/P311_WORKSTATION_PREFLIGHT.json`. If authorized (`configuration/authorized_execution.json` approved by Muse + user with real `n1_dc_reservation_id` and `n1_solve_reservation_id`), re-run:
   ```bash
   bash "$HOME/Master_thesis/Method_C_Case3_Stage_N/run_stage_n1.sh" --detached
   ```
4. Monitor live progress:
   ```bash
   bash "$HOME/Master_thesis/Method_C_Case3_Stage_N/monitor_status.sh"
   ```
5. After Stage N1 finishes (datacheck -> 1-CPU solve -> collection -> ODB extraction -> frozen audit -> plots -> review archive -> final Drive sync), **stop cleanly for independent Muse N1 review before any N2 step**.
