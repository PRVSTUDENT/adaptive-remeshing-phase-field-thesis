# Gate `G0` Stage-1 Datacheck (`1429252.mmaster02`) Failure Forensics & `EXP_V5_R1` / `G0 R1` Corrective Revision

## 1. Terminal Execution Record (Preserved)
- **PBS Job ID**: `1429252.mmaster02` (`PK_EXP5_PATCH_EQ_Q1_DC`, `normal_imfdfkmq`, `mnode098/1`, 1 CPU, 16 GB, 1h walltime).
- **Terminal State**: `job_state = F`, **`Exit_status = 1`**, `walltime = 00:00:17`, `cput = 00:00:11`, `mem = 207680kb`.
- **Guarded Pipeline Behavior**: Live V7 deployment (`HND-C22R-G0EXP5-20261216-006`) executed cleanly end-to-end: `VerifyOnly` passed, once-only reservation `RES-M1G0-EXP5-PATCH-DC-0001` was consumed and permanently preserved, `n2_execution_guard.py` captured `PK_EXP5_PATCH_EQ_Q1_DC_exec_record.json` (`returncode=1`) and `G0_EXP5_DATACHECK_RECEIPT.json` (`passed=false`, `dc_rc=1`), and Stage-2 `PK_EXP5_PATCH_EQ_Q1` was **NOT** submitted.

## 2. Verified Root Cause #1 (Fatal): `ifort 2021.13` / Abaqus 2023 `libifcoremt.so.5` EOF ABI Mismatch
- **Observed Abort**: Abaqus 2023 compiled and linked `f42_mixed_uel_committed_obstacle_exp_v5.for` (`457CBAA0...`), ran `pre`, authenticated `cb_exec_mode_v3.txt` and `cb_attempt_auth_v1.txt`, then terminated in `libstandardU.so!iload_obstacle_.V` with signal 6:
  `forrtl: severe (24): end-of-file during read, unit 92, file .../cb_obstacle_v1.txt`.
- **Byte-Exact Disassembly Proof**: Compiling `EXP_V5` with the exact Abaqus 2023 `compile_fortran` flags + `-g` and disassembling (`objdump -d -r -l`) gives return-address delta `0x0001b9b6 - 0x00008bb7 = 0x12dff` matching `uel.o` address `0x143f6` (`diff = +0 bytes`) at **`f42_mixed_uel_committed_obstacle_exp_v5.for:4677`** (`READ(92,'(A)',IOSTAT=IOS) LINE`, the deliberate post-`ENDOFOBSTACLE` trailing-garbage EOF probe).
- **Runtime ABI Proof**: `ifort 2021.13.0` (`intel/2024.2.0`) emits an updated `for_read_seq_fmt` flags bitmask (`0x881208384ff00`) for `READ(..., IOSTAT=IOS)` without `END=`. While standalone Intel 2024 runtime returns cleanly (`RC=0`), Abaqus 2023 links against its bundled older `/cluster/application/abaqus/2023/linux_a64/code/bin/libifcoremt.so.5` (`2021-07-01`), which aborts with `forrtl: severe (24)` on EOF when `END=` is absent. Reproducing with `LD_PRELOAD=/cluster/application/abaqus/2023/linux_a64/code/bin/libifcoremt.so.5` reproduces `RC=24` identically.
- **Corrective Fix (`EXP_V5_R1`, `40D3803C...`, anchor `4668DEFB...`)**:
  1. `ILOAD_OBSTACLE` line 4677: `READ(92,'(A)',END=4679,ERR=950,IOSTAT=IOS) LINE` + `GO TO 950` / `4679 CONTINUE`, AND perform `ISHA256_FILE` (unit 96) + `IREAD_HEXFILE` (unit 97) **before** `OPEN(UNIT=92)` so `cb_obstacle_v1.txt` is never simultaneously connected to two units.
  2. `ICOPY_TEXT` line 2340 (same latent EOF bug): `READ(97,'(A)',END=20,ERR=25,IOSTAT=IOS) LINE` with fail-closed `IERR=3` on `ERR`.
  3. `IREAD_SNAPSHOT` line 3212 (same latent EOF bug): `READ(93,END=3217,ERR=3216,IOSTAT=IOS) MAGIC`.
  4. **Zero physics/constitutive/obstacle-math changes.** Verified on cluster login node under exact Abaqus 2023 `ifort` flags + `-check bounds` + `LD_PRELOAD=/cluster/application/abaqus/2023/linux_a64/code/bin/libifcoremt.so.5` (`G0_R1_ABQ_LIBIFCOREMT_ABI_PROOF.json`, `RC=0`, `RL_FAIL=0`, `A6-EXP_V1: obstacle authenticated`, `ICOPY_TEXT IERR=0`).

## 3. Verified Root Cause #2 (Non-Fatal Output Defect): Active Phase-Field DOF 3 is `U3`, Not `UR3`
- `PK_EXP5_PATCH_EQ_Q1_DC.dat` emitted `***WARNING: OUTPUT REQUEST UR3 IS NOT VALID SINCE IT REQUESTS OUTPUT AT A DOF THAT IS NOT ACTIVE` in both steps (`TOTAL NUMBER OF VARIABLES IN THE MODEL = 55 = 18*3 + 1`) and `***WARNING: DEGREE OF FREEDOM 1 IS NOT ACTIVE ON NODE 999999 - THIS BOUNDARY CONDITION IS IGNORED`.
- `PK_EXP5R1_PATCH_EQ_Q1.inp` (`6C47B65A...`) uses `*NODE OUTPUT, NSET=N_PHYS / U` and `*NODE PRINT, FREQ=1, NSET=N_PHYS / U1, U2, U3` and omits inactive `N_RP, 1, 1, 0.0`, keeping mesh, `*EQUATION`s, material, `*INITIAL CONDITIONS`, loading, and analytical `KINC=1` reference (`0.24281211 kN`) 100% unchanged.
