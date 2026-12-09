# Package 312 R3 Correction Report: PBS Job `1426843.mmaster02` Exit-88 Fix & `REV312-R2-S01..S03` Closure

**Date**: 2026-12-09
**Master Goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)
**Operation**: `method_c_phase2_transfer_reequilibration` (`METHOD_C`, `F1852_MEASURED_DRIVER` / `METHOD_C_DRIVER`)
**Predecessor Approval**: `HND-METHODC-CASE3-PKG312-R2-20261209-002` (`ADC7131D81123F789B6769100EF14B37DC5B2FC9463F4C2676BCC3754D9813BC`, `APPROVE` bounded N2 Datacheck only)
**Cumulative PBS Submissions Preserved**: `114` (`1` consumed by failed DC job `1426843.mmaster02`; `0` additional submissions before R3 review)

---

## 1. Preserved Execution Failure Diagnosis (`1426843.mmaster02`)

Executed authorized `M1_MC_C3_STAGE_N2_DC` through `scripts/hpc/Invoke-Mode1Execution.ps1` (`8124FAA4...`):
- **Submitted**: PBS Job `1426843.mmaster02` (`RES-M1C3-N2-8124FAA4C6D7-M1_MC_C3_STAGE_N2_DC`, `2026-12-09T10:58:06.5928550+00:00`, cumulative `113 -> 114`).
- **Scheduler Outcome**: `job_state = F`, `Exit_status = 88`, `exec_host = mnode098/0`, `resources_used.cput = 00:00:00`, `resources_used.walltime = 00:00:01`.
- **Root Cause**: PBS Pro starts batch scripts inside `jobdir = /home/pr21vyci/pbs.1426843.mmaster02.x8z`. Both Package 312 R2 PBS templates checked `if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi` **before** `cd "${RUN_DIR}"` (`submit_M1_MC_C3_STAGE_N2_DC.pbs:14`, `submit_M1_MC_C3_STAGE_N2_SOLVE.pbs:14`), causing immediate exit `88` before Abaqus or `notify_start` could execute.
- **Preserved Evidence**:
  - `results/validation/evidence_stage_n2_1426843_dc_fail/qstat_xf_1426843.txt` (`6D50AAAFA874BFB296BC3C1AD5F3C9B82A7474943626C53654902C2704D2BA76`)
  - `results/validation/evidence_stage_n2_1426843_dc_fail/M1_MC_C3_DC_BINDING.json` (`78D880FE0872AD5B5918EE18E5FC6930C9C02A76237BE07C7126A4370DCF3D2B`)
  - `project_coordination/HPC_JOB_LEDGER.csv` updated with terminal `F`, `Exit_status = 88`.

---

## 2. Package 312 R3 Technical Corrections

Preserving N1 donor (`0994689F...`), frozen Case 3 UEL (`DF936C9F...`), shared GP engine (`6B421EB1...`), conformal N2 mesh (`C4DA2F2E...`), N2 transferred state (`7E1AC46B...`), N2 receiver deck (`8E745D66...`), machine evidence (`68E672B7...`), and PNG figures (`759F4445...`, `610868AA...`) **bitwise unchanged**:

1. **DC & SOLVE PBS `Exit 88` Root-Cause Fix (`src/hpc_controller.py`)**:
   - Moved `mkdir -p "${RUN_DIR}/attempts"` and `cd "${RUN_DIR}"` **before** `if [[ "$(pwd -P)" =~ ^/home/ ]]; then exit 88; fi` in both `submit_M1_MC_C3_STAGE_N2_DC.pbs` (`F7F9438C...`) and `submit_M1_MC_C3_STAGE_N2_SOLVE.pbs` (`B8EDF8A6...`).
2. **`REV312-R2-S01` (Reopen & Rehash Scientific Review on Compute Node)**:
   - `Submit-Mode1Batch.ps1` (`E895DBE2...`) atomically uploads `N2_DC_SCIENTIFIC_REVIEW.json` to `$run/N2_DC_SCIENTIFIC_REVIEW.json` before SOLVE `qsub`.
   - `n2_execution_guard.py` (`E862C18E...`) `verify_solve_precondition --scientific-review-json` reopens `N2_DC_SCIENTIFIC_REVIEW.json`, verifies SHA-256 against `expected_scientific_review_sha256`, and validates `scientific_review == "PASS"`, `terminal_exit_status == 0`, `batch_manifest_sha256`, `predecessor_reservation_id`, `predecessor_pbs_job_id`, and `datacheck_receipt_sha256`.
3. **`REV312-R2-S02` (Mandatory Non-Empty PBS Job ID Correspondence)**:
   - Required valid non-empty `pbs_job_id` in `verify_hpc_datacheck_strict`, `verify_solve_precondition`, `preflight_package49_authorization.py` (`9498D1FC...`), and `mode1_execution_gate.py` (`3A5F14F7...`) unconditionally (no empty bypass).
   - Fixed bootstrap preflight summary label to emit `datacheck_verified = "BOOTSTRAP_DC_READY__SOLVE_PENDING"` before `.dat` completion.
4. **`REV312-R2-S03` (Atomic Binding + Env-Var Discrepancy Rejection)**:
   - Both PBS scripts read `RES_ID` / `SOLVE_RES_ID` / `DC_RES_ID` authoritatively from `M1_MC_C3_{DC,SOLVE}_BINDING.json` and fail immediately (`exit 72`) if `MC3_N2_{DC,SOLVE}_RESERVATION_ID` is set and disagrees.
   - `Invoke-Mode1Execution.ps1` (`0C929C65...`) deploys `preflight_package49_authorization.py` via `Invoke-GuardedSsh.ps1 -UploadFile` (fixing Windows PowerShell `-File` quote tokenization).
5. **Accounting Update**: `M1_MC_C3_STAGE_N2_AUTHORIZATION.json` (`30748E804273CA91317D80C18E57529AF0292A25A5D860BC5883A131D2647B03`) records `historical_cumulative_pbs_submissions = 114`.

---

## 3. Verification Results After Final R3 Edit

- `py -3 -u scripts/validation/run_case3_stage_n2_n3_pkg312.py --prepare-n2`: **Exit 0** (`cumulative_pbs_submissions_preserved = 114`).
- Targeted `pytest` (`test_case3_package312_n2_n3_hpc.py` 8/8 incl. `cd` before `pwd -P`, `exit 72` env mismatch, empty `pbs_job_id` reject, tampered staged `N2_DC_SCIENTIFIC_REVIEW.json` reject + Pkg `307`/F1716/Pkg `148`): **35 passed, 0 failed, 0 skipped**.
- `test_agy_policy.ps1`: **PASS**; `test_bridge_research_contract.ps1`: **ALL 49 CHECKS PASS**; `test_bridge_thesis_review.ps1`: **ALL THESIS BRIDGE TESTS PASS**.
- `Invoke-Mode1Execution.ps1 -DryRun` & `Submit-Mode1Batch.ps1 -DryRun`: **Exit 0**.
- Live read-only cluster verification `Invoke-Mode1Execution.ps1 -VerifyOnly` on manifest `30748E80...`: **`TECHNICAL_PREFLIGHT_PASS: datachecks=BOOTSTRAP_DC_READY__SOLVE_PENDING; active jobs=0; login notifications verified; compute delivery=UNRESOLVED`** (Exit 0).

---

## 4. Artifact Digests

| Repository Path | Bytes | SHA-256 |
|---|---:|---|
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/PACKAGE_MANIFEST.json` | 2,119 | `2F4FDD3F6D5AC0ECD690FCDFA25F7B6C51DA497E85313592EE691D062935CC94` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/src/hpc_controller.py` | 58,222 | `E1E1CEE27B2C6A77EB51E14212A7DE91B36FE17099D363EF4BCE100F10FEF05E` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/n2_execution_guard.py` | 30,305 | `E862C18E74D816D5723DEA2FD513F39A072C88DF6774E3A85BBA3B507E4BDE21` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/M1_MC_C3_STAGE_N2_AUTHORIZATION.json` | 3,820 | `30748E804273CA91317D80C18E57529AF0292A25A5D860BC5883A131D2647B03` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/submit_M1_MC_C3_STAGE_N2_DC.pbs` | 3,957 | `F7F9438C52ECF44D9D8D451EB7C5922E52DAD34F67018FF31C6F0D10CE7A7746` |
| `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_package/submit_M1_MC_C3_STAGE_N2_SOLVE.pbs` | 3,771 | `B8EDF8A63350DDD4F96452966AA8F6CAB9A0DD18E77674622E0ABFC66CE981A5` |
| `scripts/hpc/Submit-Mode1Batch.ps1` | 7,356 | `E895DBE2591C4772A25C04D8750DF7E3ED8C67B7BB63A017AC59F181F27892E8` |
| `scripts/hpc/Invoke-Mode1Execution.ps1` | 6,457 | `0C929C658D1A548331F15106C8E2CB776502E7FE6457554BD9DEB9D7DB58A9E9` |
| `scripts/hpc/mode1_execution_gate.py` | 24,733 | `3A5F14F738DC1D152AC8DEB4AC6F1118B58967DF2868F8E5AF919A62FA36C44D` |
| `scripts/hpc/preflight_package49_authorization.py` | 15,182 | `9498D1FC952BD91762F0F339743D6648E85AC2F60C6D3992F101752105A3D96C` |
| `scripts/validation/run_case3_stage_n2_n3_pkg312.py` | 13,237 | `0F3CBE879F799A018BB330098B49BA76DFC59046E695026A667EBA6ABC42E9DF` |
| `tests/unit/test_case3_package312_n2_n3_hpc.py` | 50,213 | `35E3977CFDB39D1CE48347B8EE2678235EC213A7ECFB6460B555ED6CFE6F9E6C` |
| `results/validation/case3_stage_n2_pkg312_readiness.json` | 1,872 | `FAB8C925C33459EBF6FD9F295312A9148B0984CF2EE946CB8610CE68D8C505DE` |

---

## 5. Request for Bounded R3 N2 Datacheck Execution

Requesting fresh bounded authorization (`max_new_submissions = 1` initially for `M1_MC_C3_STAGE_N2_DC`, `cumulative_pbs_submissions`: `114 -> 115`, `1` CPU, `16` GB, `1h`, `entry_imfdfkmq`, `maximum_simultaneous_jobs = 1`, `automatic_retry = false`) on distinct manifest `30748E804273CA91317D80C18E57529AF0292A25A5D860BC5883A131D2647B03` through `scripts/hpc/Invoke-Mode1Execution.ps1`, with `M1_MC_C3_STAGE_N2_SOLVE` remaining gated on independent review of the completed DC receipt (`REV312-R2-S01..S03` now pre-closed in R3).
