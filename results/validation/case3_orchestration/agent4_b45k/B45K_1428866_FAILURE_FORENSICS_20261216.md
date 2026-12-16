# B45K Failure Forensics — PBS `1428866.mmaster02` (Agent 4)

- **Terminal PBS record (`qstat -xf`):** `job_state=F`, `Exit_status=247`, `exec_host=mnode098/0`, `walltime=02:00:11` (`7211s`), `cput=01:54:08` (`97%` CPU), `mem=16777216kb` (`16.0 GB`).
- **Recovered authentic solver progress (`1428866_C3_B45K_RIKS_SOLVE.sta` & `1428866_uel_energy_balance.csv`):**
  - Step 1 completed `10/10` increments (`t = 0.200`).
  - Step 2 RIKS advanced through **Increment `472`** (`572` `.sta` lines, Step/LPF time `0.0145`, `dLPF = 3.811e-05`), writing `535` rows to `uel_energy_balance.csv` (`elastic = 0.052571711`, `fracture = 0.083450967`, `total = 0.13602268`).
- **Confirmed Root Cause (`submit_C3_B45K_RIKS_SOLVE.pbs:88`):**
  - Abaqus launched with `--work-dir "${STAGE_DIR}"` and wrote `${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta`.
  - The PBS script passed `--sta-path "${ATTEMPT_DIR}/C3_B45K_RIKS_SOLVE.sta"` (missing `/stage/`), so `n2_execution_guard.py` observed `unique_accepted_increments_observed = 0` and sent `SIGKILL` (`returncode = -9`, `Exit_status = 247`) after `7207.96s` (`7200s` inactivity timeout).
- **Minimal Isolated Correction (V4):**
  - Preserved `1428866` attempt artifacts, `submit_C3_B45K_RIKS_SOLVE.pbs`, and `V3` manifest untouched.
  - Created `submit_C3_B45K_RIKS_SOLVE_V4.pbs` and `C3_B45K_RIKS_SOLVE_AUTHORIZATION_V4.json` fixing `--sta-path "${STAGE_DIR}/C3_B45K_RIKS_SOLVE.sta"` with `max_submissions = 1`, `automatic_retry = false`, `1 CPU`, `16 GB`, `8 h`, immutable `PK_C3_B45K_RIKS.inp` (`B3E2494A...`) and frozen `f42_mixed_uel.for` (`CE8D5EDC...`), pending ORCH61 one-job corrective release.
