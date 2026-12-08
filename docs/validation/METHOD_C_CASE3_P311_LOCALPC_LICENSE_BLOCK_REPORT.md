# Method C Case 3 Package 311 Local-PC (Windows) Variant — Fail-Closed Stop on `N0-LICENSE-01` / `P311-LICENSE-01`

**Date:** 2026-12-08  
**Task ID:** `METHOD-C-P311-LOCALPC-VARIANT-20261208`  
**Incoming Handoff:** `HND-METHODC-P311-LOCALPC-20261208-001`  
**Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)  
**Decision:** `STOP_BUILD_FAIL_CLOSED_ON_N0_LICENSE_01` (0 variant ZIP created, 0 Abaqus datachecks, 0 solves, 0 HPC PBS submissions)

---

## 1. Source Archive & Protected Artifact Verification

Before inspecting or building anything, the verified Package 311 R1 university-workstation archive was checked directly on disk:

- **Archive path:** `C:\Users\pruth\Downloads\Method_C_Case3_Stage_N1_University_PC_P311_R1.zip`
- **Compressed size:** `788,633` bytes (`48` files)
- **SHA-256 (verified):** `017F1FCB97520F0BDAB9705F60DA0B2A2E473770C510241FE640C66B6CC112CC` (exact match; archive left unmodified)
- **Protected artifacts verified untouched:**
  - Package 304 / 311 R1 UEL (`f42_mixed_uel_v3_r2.for`): `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`
  - Package 311 R1 N1 deck (`PK_C3_STAGE_N1_C0_CONSTR.inp`): `359A50827C72BCB852CE682737BD61084560F800B5745C00D6C77C13126F673B`
  - Package 311 R1 manifest (`PACKAGE_MANIFEST.json`): `5D35FD30EBC30808619BE06B4B816244E8F184F709E4DC8BF7224B5E3D5A86B6`
  - Capacity UEL (`models/pandey_kumar_mode1/f42_mixed_uel.for`): `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`
  - Shared GP transfer engine (`scripts/state_transfer/isoparametric_gp_transfer.py`): `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`

---

## 2. Local Windows Abaqus 2024 Discovery

Read-only discovery on host `PRUTHVI` (user `pruth`) confirmed:

- **`where.exe abaqus`:** `C:\SIMULIA\Commands\abaqus.bat` (which invokes `C:\SIMULIA\Commands\abq2024.bat` -> `C:\SIMULIA\EstProducts\2024\win_b64\code\bin\SMALauncher.exe`; also an unrelated 139,264-byte `C:\Users\pruth\AppData\Local\Programs\Python\Python313\Scripts\abaqus.exe` with blank version metadata).
- **Windows Registry:**
  - `HKLM\SOFTWARE\SIMULIA\Abaqus\2024\InstallDir` = `C:\SIMULIA\EstProducts\2024\win_b64`
  - `HKLM\SOFTWARE\FLEXlm License Manager\Service` = `SIMULIA FLEXnet License Manager`
- **Version (`C:\SIMULIA\Commands\abaqus.bat information=release`, rc = `0`):**
  - `Abaqus 2024`
  - `Sequence Information: C:\SIMULIA\EstProducts\2024\win_b64: 2023_09_21-14.55.25 RELr426 190762`
  - `Abaqus Site ID: ` (blank)
- **Environment variables (`Process` / `User` / `Machine`):** `LM_LICENSE_FILE`, `ABAQUSLM_LICENSE_FILE`, `DSLS_CONFIG`, `SIMULIA_LICENSING`, and `ABAQUS_BAT_PATH` are all unset.

---

## 3. Read-Only License Probe Output & Fail-Closed Evaluation

1. **`C:\SIMULIA\Commands\abaqus.bat licensing -r` (returncode = `0`, `184` lines):**
   - Reports `9999` licenses per Abaqus feature (`standard`, `cae`, `cae_nogui`, `cpus`, `explicit`, `foundation`, `parallel`, etc.) under `Vendor: ABAQUSLM`, `Version: 70.0`, `Expires: 31-dec-2055`, and `99990` licenses for `fe-safe`/`TOSCA` features (`2014.0`, `31-dec-2055`).
2. **Active Site License Configuration (`C:\SIMULIA\EstProducts\2024\win_b64\SMA\site\EstablishedProductsConfig.ini`):**
   - `LICENSE_SERVER_TYPE=flex`
   - `FLEX_LICENSE_CONFIG=29100@localhost`
   - `C:\ProgramData\DassaultSystemes\Licenses` does not exist.
3. **`C:\SIMULIA\License\2024\win_b64\code\bin\lmutil.exe lmstat -a -c 29100@localhost` (returncode = `0`):**
   - `License server status: 29100@localhost`
   - `License file(s) on localhost: C:\SIMULIA\License\2024\win_b64\code\bin\simulialm.lic:`
   - `localhost: license server UP v11.16.5`, `ABAQUSLM: UP v11.16.5`, `Total of 9999 licenses issued`
4. **License File Header (`C:\SIMULIA\License\2024\win_b64\code\bin\simulialm.lic`):**
   - `#         TEAM SOLIDSQUAD-SSQ` (`2020/11/25`)
   - `SERVER this_host ID=20170101 29100`
   - `NOTICE="Supplied by Team-SolidSQUAD"`
5. **Preserved Stage M1 `.msg` Attribution (`results/validation/evidence_stage_m_package306/m1_dc_coord_precision_fail_no_retry/PK_C3_STAGE_M1_C0_CONSTR_DC_msg.txt`):**
   - `For use by Supplied by Team-SolidSQUAD under license from Dassault Systemes or its subsidiary.`
   - No TU Bergakademie Freiberg / Dassault Systemes Academic attribution is present.

---

## 4. Action Taken (Fail-Closed Stop)

Per `HND-METHODC-P311-LOCALPC-20261208-001` Instruction (1), `GAP-P311-LOCALPC-01`, and `P311-LICENSE-01/02` / `N0-LICENSE-01`:

- **Stopped the local-PC variant build immediately.** No local-PC variant package directory or ZIP archive was generated, and no license gate was weakened or bypassed.
- **Zero solver launches:** `0` datachecks, `0` solves, `0` HPC/PBS submissions (`cumulative_pbs_submissions = 113` preserved).
- **Evidence recorded:** Verbatim probe outputs saved in `results/validation/case3_p311_localpc_license_probe_block.json` for direct handoff to Muse.
