# V2 Stage-2 SOLVE Execution Report — 2026-12-17

Following `HND-006` (`APPROVE / CONTINUE`), `controller_v2_remediation_stage2_candidate` (`1E1F1F7D...`) was deployed with verified hashes (`V2_STAGE2_LIVE_DEPLOYMENT_RECEIPT.json` `ED04B33C...`) and all four V2 Stage-2 SOLVEs ran once each on `shortq` (`entryq` routing). Cluster `qstat -u pr21vyci` is now `0`.

1. **G0 Restart Parity V2 (`1429464.mmaster02`, `PK_EXP5R1_PATCH_RESTART_V2_EQ`) — PASS (`Exit_status=0`)**:
   - Executed on `mnode008/4` (`00:00:21`, `cput=00:00:17`, `281988kb`).
   - `RESTORE_HEADER`: `stage=2, records=10, fail=0, t_step=1.0, t_total=1.0, E_elas=0.23779602e-3, E_frac=0.12966593e-1`.
   - Completed all 12 restart increments (`t_total=2.0`, `N_RP U2=0.0020500 mm`, `RF2=1.1513258e-2 kN`, `E_frac=0.12980770e-1 kN*mm` monotonic non-decreasing, zero errors). **G0 Restart parity established.**
2. **Case 1 Donor V5 (`1429465.mmaster02`, `PK_C1_C00_EXP5R1_DONOR_V5_EQ`) — Extended to `u2=0.0088500 mm` Hold Target (`Exit_status=1` at Inc 457)**:
   - Line-search and time-incrementation controls pushed convergence from V4's `Inc 400` (`u2=0.0083000 mm`) all the way to **`Step 1 Inc 456` (`step_time=0.9015`, `N_RP U2=0.0088500 mm`, `RF2=1.0759 kN`, `E_frac=3.629e-4 kN*mm`)**, publishing `cb_committed_state_v3.bin` (`409800` bytes, manifest `0D87E520...`). Diverged at `Inc 457` (`NODE 1261 DOF 3 residual 0.490`) after 11 cutbacks short of 50-inc hold + Step 2.
3. **Case 4 Seven-Hole V2 (`1429463.mmaster02`, `PK_C4_EXP5R1_SEVENHOLE_DONOR_V2_EQ`) — Extended to `Step 2 Inc 61` (`Exit_status=1` at Inc 62)**:
   - Monotonic `*STATIC` + line search pushed convergence from Riks `Step 2 Inc 1` to **`Step 2 Inc 61` (`step_time=0.2695`, `N_RP U2=0.0068865 mm`, `RF2=0.8437 kN`, `E_frac=2.806e-4 kN*mm`)** (`81` total increments, Step-1 snapshot `363480` bytes, manifest `8926B93F...`), before diverging at `Inc 62` (`NODE 277 DOF 3 residual 0.229`).
4. **Case 2 Donor V2 (`1429462.mmaster02`, `PK_C2_C00_EXP5R1_DONOR_V2_EQ`) — Extended to `Step 2 Inc 4` (`Exit_status=1` at Inc 5)**:
   - Converged `Step 1` (`u2=0.00500 mm`, snapshot `410504` bytes, manifest `9F3ACD6B...`) + `Step 2 Inc 1..4` (`U2=0.0050400 mm`, `RF2=0.5465 kN`), before diverging at `Inc 5` (`NODE 1228 DOF 3 residual 6.652e-2`).
