# Method C Case 3 Package 312 — `1427076.mmaster02` Recovery, `1427138.mmaster02` N2_RES Replacement Datacheck PASS, Bridge Reconciliation, and Complete `REV312-N2RES-PREP-G01..G05` Audit

**Date**: 2026-12-09  
**Task ID**: `METHOD-C-CASE3-N2-RES-DC-RECOVERY-20261209`  
**Master Goal Status**: `OPEN` (`METHOD_C_NORMAL_BASELINE_RESOLUTION_V1`)  
**Cumulative PBS Submissions**: `126` (`124` through `1427007.mmaster02` -> `125` `1427076.mmaster02` FAILED -> `126` `1427138.mmaster02` COMPLETED Exit 0)  
**Frozen Core Physics Preserved**: UEL `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`), Receiver INP `PK_C3_N2_RES_INCR_U.inp` (`A3BB0688F2CC62CC15AF0645BEA8776F9F3E1C5D2FEB80CA94E4631FBD83A69F`), Completed Presolve Audit `n2_res_g01_to_g05_presolve_audit.json` (`684FB613B9C412EDAE41A3CB6A9645C64898BEF93D3CAC3C6CE837658CAA1EF9`), Donor `1427007.mmaster02` `(2, 800)` NPZ (`C7088C943E9270BD20E6F1BB162552AD39FC9E99F887E34625008906CF52C3D6`).

---

## 1. Preservation & Forensics of Failed Datacheck `1427076.mmaster02`

- **PBS Job**: `1427076.mmaster02` (`M1_MC_C3_N2_RES_DC` under original manifest [`M1_MC_C3_N2_RES_AUTHORIZATION.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/M1_MC_C3_N2_RES_AUTHORIZATION.json), SHA-256 `E036EB8CDE289E586908446EF88AADAD3CDB2BCD2D98836386F30FC2567B0A82`).
- **Scheduler Outcome**: `job_state = F`, `Exit_status = 1`, `cput = 00:00:00`, `walltime = 00:00:04`, `mem = 68660kb`, `mnode098/0`.
- **Root Cause**: Pre-Abaqus execution infrastructure failure before Fortran compilation or Abaqus launch: `n2_execution_guard.py` executed `cd /scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive` and raised `FileNotFoundError: [Errno 2] No such file or directory: 'M1_MC_C3_N2_RES_AUTHORIZATION.json'` because the manifest JSON had not been staged to the remote run directory, whereas [`preflight_package49_authorization.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/hpc/preflight_package49_authorization.py) only checked `batch["files"]`.
- **Preserved Failure Evidence**:
  - [`qstat_xf_1427076.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427076_n2_res_dc_fail/qstat_xf_1427076.txt) (`95DC92601C2EC3BF2E305D12B1C7A777D70914ABC809129DF7A25E753A1DF0D9`)
  - [`pbs_M1_MC_C3_N2_RES_DC.log`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427076_n2_res_dc_fail/pbs_M1_MC_C3_N2_RES_DC.log) (`74A5B4069972C90403CE685E3A3BB8F3A5EDA52A1C8D8E1F8222E416F6CE40DF`)
  - [`M1_MC_C3_DC_BINDING.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427076_n2_res_dc_fail/M1_MC_C3_DC_BINDING.json) (`ADCA265EC5188A02A1F84130C7FBB592364B6EB892EDDF616BA6FCB7C69CD2B9`, reservation `RES-M1C3-N2-E036EB8CDE28-M1_MC_C3_N2_RES_DC`)
  - [`remote_staging_inventory_1427076.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427076_n2_res_dc_fail/remote_staging_inventory_1427076.txt) (`9E00C891E97F3155243384A3914E9A1171476EA4C6AFD47EC10A794669292357`)
  - Remote attempt directory `/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive/attempts/n2_dc_1427076.mmaster02/`, `HPC_JOB_LEDGER.csv` entry (`FAILED,1`), and cumulative count `125` preserved intact.

---

## 2. Remote Staging Repair & Fail-Closed Preflight Extension

1. **Original Remote Directory Repaired & Verified**: Staged `M1_MC_C3_N2_RES_AUTHORIZATION.json` (`E036EB8C...`) to `/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive/` and verified remote `sha256sum` equality across all required files:
   - `M1_MC_C3_N2_RES_AUTHORIZATION.json`: `E036EB8CDE289E586908446EF88AADAD3CDB2BCD2D98836386F30FC2567B0A82`
   - `PK_C3_N2_RES_INCR_U.inp`: `A3BB0688F2CC62CC15AF0645BEA8776F9F3E1C5D2FEB80CA94E4631FBD83A69F`
   - `f42_mixed_uel_v3_r2_incr_u.for`: `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`
   - `n2_execution_guard.py`: `E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21`
   - `job_notifications.sh`: `41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11`
   - `submit_M1_MC_C3_N2_RES_DC.pbs`: `2695CD63...` & `submit_M1_MC_C3_N2_RES_SOLVE.pbs`: `632AB6B0...`
   - `M1_MC_C3_DC_BINDING.json`: `ADCA265E...`
2. **Extended Read-Only Preflight (`0` Submissions Consumed on Failure)**:
   - Updated [`Invoke-Mode1Execution.ps1`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/hpc/Invoke-Mode1Execution.ps1) (`7C164132409389D4351A5C8FB7BB5676F238DDFD49E18FD2ABFD59484A26D472`) to pass `manifest_filename` to preflight.
   - Updated [`preflight_package49_authorization.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/hpc/preflight_package49_authorization.py) (`2979902788EE45C52B615DE384C3791C085BA22D00B55C1106028ED511271504`) to verify remote presence + SHA-256 of the authorization manifest JSON itself and scan PBS scripts for runtime dependencies (`open("...AUTHORIZATION.json")`, `${RUN_DIR}/<dep>`).
   - Verified negative control live before staging R2 manifest: `-VerifyOnly` failed closed with `Missing staged runtime dependency (manifest): M1_MC_C3_N2_RES_R2_AUTHORIZATION.json`.
   - Regression tests in [`test_case3_package312_n2_n3_hpc.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/tests/unit/test_case3_package312_n2_n3_hpc.py) (`E94ED2B1656AD7776B3EBE1A7B06CDBFB655EC60A0D25AA82DC97AD73BAC0241`): `py -3 -m pytest tests/unit/test_case3_package312_n2_n3_hpc.py -q` -> `15 passed in 12.82s`; `test_bridge_research_contract.ps1` -> `ALL 49 CHECKS PASS`; `test_bridge_thesis_review.ps1` -> `ALL THESIS BRIDGE TESTS PASS`.

---

## 3. Registered Replacement Datacheck `1427138.mmaster02` (`125 -> 126`) — COMPLETED Exit 0

- **Replacement Manifest**: [`M1_MC_C3_N2_RES_R2_AUTHORIZATION.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/M1_MC_C3_N2_RES_R2_AUTHORIZATION.json) (`B37877BCBFC3504788052B0E15A98AB7B68924A40C50D6D997CCE1D7C2E89D00`), targeting `/scratchtemp/pr21vyci/runs/mode1_312_case3_n2_res_adaptive_r2` with immutable physics (`PK_C3_N2_RES_INCR_U.inp` `A3BB0688...`, `f42_mixed_uel_v3_r2_incr_u.for` `244B5A2C...`) and newly registered PBS scripts ([`submit_M1_MC_C3_N2_RES_R2_DC.pbs`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/submit_M1_MC_C3_N2_RES_R2_DC.pbs) `9C3B7DE8F275DF4DE612CEB1C4A53FC06A95BD8AC9462B217E8E45B73AF4A3B1`, [`submit_M1_MC_C3_N2_RES_R2_SOLVE.pbs`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/submit_M1_MC_C3_N2_RES_R2_SOLVE.pbs) `294C17DD4C286C93F078185BB7EBDCC6954245249E20A811463E2AC05E6C64B7`).
- **Execution Accounting**: Submitted once via `Invoke-Mode1Execution.ps1` (`1 CPU`, `16 GB`, `1 h`, `entry_imfdfkmq` -> `normal_imfdfkmq`), reservation `RES-M1C3-N2-B37877BCBFC3-M1_MC_C3_N2_RES_R2_DC`, incrementing cumulative PBS submissions `125 -> 126`. `M1_MC_C3_N2_RES_R2_SOLVE` remained blocked on `SCIENTIFIC_DEPENDENCY`.
- **Scheduler & Solver Outcome**:
  - `qstat -xf`: `job_state = F`, `Exit_status = 0`, `cput = 00:00:14`, `walltime = 00:00:19`, `mem = 451264kb`, `vmem = 186256kb`, `mnode098/0` ([`qstat_xf_1427138.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427138_n2_res_dc_pass/qstat_xf_1427138.txt), `61A4863349ED343A806924A0707A3D0EB7EECA13595C85CBDAF3EB955620D609`).
  - Compiler & License: `Intel(R) Fortran Intel(R) 64 Compiler Classic Version 2021.13.0`, GNU ld `2.30-128.el8_10`; Abaqus/Standard 2023 (`BUILD ID: 2022_09_28-20.11.55 183150`) checked out 5 tokens from `license4.imfd.tu-freiberg.de` (`48/300` remaining), authorized until `30-Nov-2027`, site id `200000000053187` ([`PK_C3_N2_RES_INCR_U_DC_stdout.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427138_n2_res_dc_pass/PK_C3_N2_RES_INCR_U_DC_stdout.txt), `61085CAFD00A6A94BBBB44D8D1E5D5A580337185C327B23E8A136EEECB7E70D3`).
  - Problem Size & Memory Estimate ([`PK_C3_N2_RES_INCR_U_DC_dat.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427138_n2_res_dc_pass/PK_C3_N2_RES_INCR_U_DC_dat.txt), `ADA7AC1347F5A5AC53695B6DE7FBB777902A1C50F573397084D04F05C3FE2CB7`): `37,151` elements (`U11` + `U13` + `U5` + `CPE4` + `CPE3`), `11,406` nodes, `45,621` total variables; `2.19E+09` FLOPs/iter, `37 MB` minimum memory, `122 MB` to minimize I/O.
  - Banner: **`ANALYSIS DATACHECK COMPLETE / WITH 10 WARNING MESSAGES ON THE DAT FILE`** (**`0` errors**).
- **Complete Classification of All 10 `.dat` Warnings (0 Errors)**:
  1. `1` distorted-isoparametric-element warning: elements `27336` (`41.0756` deg) and `27793` (`44.7487` deg), `Adjusted nodes = NO`, non-blocking margin below Abaqus's 45-degree threshold.
  2. `6` `*ELEMENT OUTPUT` UEL notices (`3` in `Step-1-Hold`, `3` in `Step-2-Advance`): expected because `*ELEMENT OUTPUT, ELSET=umatelem` ignores UEL types while logging CPE3/CPE4 (`umatelem`).
  3. `1` `*STATIC, RIKS` `NLGEOM` warning: expected for small-strain phase-field `NLGEOM=NO` Case 3 formulation matching `N0_RES`/`N1_RES`.
  4. `2` inactive DOF-1 boundary condition warnings on reference node `999999` (`N_RP`) in `Step-1-Hold` and `Step-2-Advance`: expected because `DOF 1` is inactive on `N_RP`.
- **Authenticated Receipt**: [`N2_DATACHECK_RECEIPT.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_n2_1427138_n2_res_dc_pass/N2_DATACHECK_RECEIPT.json) (`878748948F46D423644FC225AD80506071611A456C0BB4B11991E9628A948651`): `"passed": true`, `"dc_rc": 0`, `"corroborating_attribution_pass": true`, `"reasons": []`.

---

## 4. Bridge Transaction Reconciliation (`HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001`)

- Reconciled via [`HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001.transaction.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/bridge_thesis_review/HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001.transaction.json) (`4224E5061F51FC58C113FAF1A864C30F972FEBD43E9B98EB5A125BFBBD6189A6`) preserving exact raw PAD response [`HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001.rejected-transport.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/project_coordination/bridge_thesis_review/HND-METHODC-CASE3-PKG312-N2RES-PREP-20261209-001.rejected-transport.json) (`E76EE51711A9F3CA261B76372CE9657A1D1593F1A0F1EBDA08E77A47F38AC234`) alongside `.validated-response.json` and `.unwrapped.json`.
- Confirmed `Read-BridgeValidatedReply` fails closed with `BRIDGE_CAUSAL_PROVENANCE_REQUIRED` because Muse set `next_operation.causal_evidence_status = "VERIFIED"` without the required nested `causal_evidence` object; manual JSON extraction is explicitly recorded as non-validated.
- Authoritative donor causal cutoff codified using chronological sequence index **`801`** (`Step 2`, `Increment 800`, `1427007.mmaster02`, NPZ `C7088C943E9270BD20E6F1BB162552AD39FC9E99F887E34625008906CF52C3D6`), not the nonmonotonic RIKS displacement `u2`.

---

## 5. Preserved Pre-Solve Audit (`REV312-N2RES-PREP-G01..G05`)

Preserved [`n2_res_g01_to_g05_presolve_audit.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_adaptive/n2_res_g01_to_g05_presolve_audit.json) (`684FB613B9C412EDAE41A3CB6A9645C64898BEF93D3CAC3C6CE837658CAA1EF9`) unchanged; direct verification on `(u_fin, d_fin)` confirmed `mpc_direct_upper_vs_u2_hold_mm = 0.0`, `mpc_direct_inp_equations_max_mm = 0.0`, `rf2_final_kN = 3.4443717149538315`, and `dd_max_final = 4.2584025445990825e-05`:

- **`G01` (Offline Staggered Picard Nonconvergence Disclosed & Bounded Diagnostic Live Hold Request)**:
  - Stopping criterion `max_stag = 300`, `tol_dd = 1e-10`: `outer_iters_executed = 300`, **`converged_flag_dd_lt_1e10 = false`**, `dd_max` decreased monotonically only to **`4.2584e-5`** (from `8.7386e-5`), because offline staggered Picard holds `H = h_recv` fixed while stepping `(u, d)` alternately.
  - Simultaneous residuals at final coupled `(u_fin, d_fin)`: `ru_free_max_kN = 4.0412e-14 kN`, `mpc_err_mm = 0.0 mm`, `rf2_kN = 3.4443717149538315 kN` (`-0.05981%` vs `3.446433 kN` donor).
  - Under **fixed `H = h_recv`**: `stat_inf = 5.5822e-8 kNmm`, `phi_inf = 7.5894e-18 kNmm`, `r_d_p_plus_lam = 2.7756e-17 kNmm`, `d_pdas_shift = 4.2539e-5`.
  - Under **updated `H_trial = max(h_recv, psi+(u_fin))`**: `max_h_growth = 0.253748`, `pdas_stat_inf = 2.7756e-17 kNmm`, `pdas_phi_inf = 7.5894e-18 kNmm`, `r_d_p_plus_lam_at_same_d_fin = 5.5822e-8 kNmm`, `d_pdas_shift = 4.2539e-5`.
  - **Scientific Justification for Bounded Diagnostic Live Run**: Abaqus live `Step-1-Hold` executes monolithic coupled Newton-Raphson updating `H_trial = max(H_comm, psi+(u))` continuously rather than fixed-`H` staggered Picard. Because the combined `M1_MC_C3_N2_RES_R2_SOLVE` executes `Step-1-Hold` and `Step-2-Advance` in one deck, we request bounded diagnostic approval under explicit fail-closed post-run acceptance: if `Step-1-Hold` fails any frozen residual/continuity/no-healing gate, the combined Advance is scientifically unacceptable regardless of RIKS behavior.
- **`G02` & `G05` (Parent-Child Geometric Containment & Separated Causal Halo Sets)**:
  - All `12,208` donor elements map cleanly to `12,873` receiver elements: `unchanged_coord_mismatches = 0`, `changed_child_vertices_outside_parent = 0`, `changed_child_gps_outside_parent = 0`, `max_parent_vs_children_area_diff_mm2 = 2.574e-13`, `total_donor_area_mm2 = 7332.0642763019005` vs `total_receiver_area_mm2 = 7332.0642763019` (`total_area_diff = 9.095e-13`), `all_12208_parents_partitioned_exactly = true`.
  - Separated element sets: `newly_refined_all_n2_elements = 802`; `causal_r3mm_halo_centroid_count = 6,895` (`h_max = 0.142061 mm <= l0/2 = 0.1425 mm`); `causal_r3mm_halo_any_vertex_count = 7,082` (`h_max = 0.286561 mm`); `causal_r3mm_halo_newly_refined_count = 586`; `n1_res_972_halo_descendants_in_n2_count = 1,173`; `newly_refined_from_n1_coarse_count = 470`; distinct diagnostic near-front count (`R <= 9 mm`) = `765`.
- **`G03` (Revised Resource Calibration from Authenticated `qstat`)**:
  - `1426939` (`N0_RES`, `10,643` elems, `420` incs): `22m23s` CPU (`22.383m`), `23m09s` wall (`23.15m`), `6.7306 GiB` (`7,057,548 KiB`), `0.1793 GiB` `vmem`.
  - `1427007` (`N1_RES`, `12,208` elems, `801` incs): `38m48s` CPU (`38.80m`), `40m11s` wall (`40.183m`), `13.568 GiB` (`14,227,084 KiB`, `2.432 GiB` headroom under `16 GiB`), `0.1795 GiB` `vmem`, `.msg MEMORY PEAK = 0` (`< 1.0 GiB` solver RSS; Linux page cache of ~`13.1 GB` serialized outputs dominates cgroup total).
  - `N2_RES` forecast (`12,873` elems, `451` nominal to `500` max increments): cgroup RAM **`8.06 - 8.93 GiB << 16.0 GiB`**, walltime **`23.9 - 30.1 min`** nominal (`45.0 min` conservative upper vs `240 min` / `4 h`), watchdog `7200 s`, `/scratchtemp` `8.7 TB` free.
- **`G04` (Chronology & Cycle 2 Advance Gate)**:
  - Cutoff index **`801`** (`Step 2 Increment 800`, `uses_future_frames = false`), historical Cycle 1 (`1427007`) `cycle1_advance_halo_gate_passed = false` preserved.
  - Prospective Cycle 2 (`M1_MC_C3_N2_RES_R2_SOLVE`) requires: `Step-1-Hold RF2` in `[3.2741114449258397, 3.618754754918034] kN`, all 7 frozen residuals, exact `[0, 1]` committed bounds, `<= 1e-7` common-point no-healing, `100%` commit/GP coverage, positive connected crack growth, intersection with newly refined `N2_RES` and/or `N1_RES` halo descendants, `core_h <= l0/2`, and remaining `buffer >= 1.0 mm`.
