# P0 Case 1 C00 Admissible Donor V2 — Offline Readiness Report (`P0-C1-EXP5R1-READINESS-R2`)

Generated UTC: `2026-12-16T14:13:46Z`  
Predecessor review: `HND-C22R-G0EXP5R1-20261216-004` (**G0 R1 ACCEPTED**; 4 narrow offline readiness items + 1-line classification cleanup).  
Live state: **0 new PBS submissions, 0 live controller deployments, 0 UEL edits, 0 G0 reruns**.

## 1. Closure of All Five Items from `HND-C22R-G0EXP5R1-20261216-004`

| Item | Status | Evidence Artifact | SHA-256 |
|---|---|---|---|
| `P0-R01` Production integration + real bug catch | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_R01_PRODUCTION_INTEGRATION_PROOF.json` | `1D630ECEA4E9FC0E2BCAC71378A030A941CB4B660EAFDB2E9E75D8BA98650EA0` |
| `P0-R02` Donor checkpoint acceptance contract | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_CASE1_DONOR_CHECKPOINT_ACCEPTANCE_CONTRACT.json` | `F2916F61381078084575BAEDB801177924E2AC6BFA7EB2F5D2071405ED119A31` |
| `P0-R03` Two-step V2 donor package & 64-bit snapshot alignment | **CLOSED** | `models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v2/P0_CASE1_C00_EXP5R1_V2_SUMMARY.json` | `7FA023E979E646B47A98C3FB102819D0BBD44DAA98A2211387A1DD27F8E5EBE0` |
| `P0-R04` Canonical topology, slit isolation & exhaustive hashes | **CLOSED** | `results/validation/cross_benchmark_resolution_v2/P0_R04_TOPOLOGY_AND_HASH_PROOF.json` | `F03E3C8DCF715F28B7D2578021D9269197972EEE3B9C2A54E760A91FBDD5F2A7` |
| `G0-R1-CLASSIFICATION-07` Step-1 post-commit coupled eq. | **CLOSED (`FAIL_AT_STEP1`)** | `results/validation/cross_benchmark_resolution_v2/SHARED_CORRECTION_STATUS.json` & `CROSS_BENCHMARK_ACCEPTANCE_MATRIX.json` | `A2014D30E368463F...` |

### Key Real Production Defect Caught by `P0-R01`
Running actual `Submit-Mode1Batch.ps1` end-to-end against the 2,988-node Case-1 `cb_obstacle_v1.txt` (`104,996` bytes -> `~136.7 KB (139,996 chars)` base64) triggered Windows `CreateProcess` `The filename or extension is too long` (32,767-char limit) on line 152 (`-RemoteCommand`). Fixed surgically in isolated V10R2 `Submit-Mode1Batch.ps1` (`3741E84DBE6F441D9E5096B5A4FDC28683E078263C6DAE65F4E0CE0DD7331DD8`) by routing contract files `> 8192` bytes through guarded `Invoke-GuardedSsh.ps1 -UploadFile` while keeping small contract files (`<= 8192` bytes, including G0/G0-R1) on the exact existing atomic `-RemoteCommand` path.

## 2. Isolated 4-File V10R2 Controller Candidate (NOT Deployed Live)

| Target | Live Before SHA-256 | V10R2 Candidate SHA-256 | Patch SHA-256 |
|---|---|---|---|
| `scripts/hpc/exp_v5_g0_patch_trust_root.py` | `77C04B8141DA175407C6477BC5FDDBDF3BDAC4DA199FF1E2B4C608BB48914C7C` | `09B993075A975CC493D071E0799993A2F5B704D2658C8765C6DE56002085D241` | `CE4C66BAF5105D70D4D124FFF1CF929D5A5D515C81910D5D68E79DEBCB04A77C` |
| `scripts/hpc/preflight_package49_authorization.py` | `D349E14C416F20AA02A60313E956597B02139193CB8E61751526D3E9B9654BF8` | `92A28635D31D45102CE14B80AFAB9B7BA6FDF5366E03DFEB4BF673AFE729AE50` | `6197BA650C127815E1ECF1EBA91FA40F464C16FC1044C6FC646500E189854B6C` |
| `scripts/hpc/Submit-Mode1Batch.ps1` | `8EB4B426ACFC60925F4F1309C059775040BE09EC4539B233AE7393CAE74B7D02` | `3741E84DBE6F441D9E5096B5A4FDC28683E078263C6DAE65F4E0CE0DD7331DD8` | `9D871225B10B696B09CCDDDEE7466F785527F0EE2F85D8E816D5754830B3F6A7` |
| `.agents/scripts/Invoke-GuardedSsh.ps1` | `B6BF3201874116CB2B97780437F128DA922C6E4F143D3E2B6863879DE6EB5256` | `25BD2FC8D009E6F5A55FCFCAA8F472B234872C45BF1B727C31AB505A5876A6A3` | `FA8724AF43E26192F953439360741F1846C5590D446FCCDE2FC4E70F06EAFC0C` |

Unchanged live files (verified byte-identical): `scripts/hpc/mode1_execution_gate.py` (`AE1CE79047AE...`), `scripts/hpc/Invoke-Mode1Execution.ps1` (`E82F5850CA6F...`).

## 3. Requested Bounded Conditional Two-Stage Release (`max_new_pbs = 2`, `automatic_retry = false`)

1. **V10R2 Deployment**: Verify all 4 live before-hashes + 2 unchanged hashes, deploy ONLY the 4 reviewed V10R2 files.
2. **Stage-1 DC (`PK_C1_C00_EXP5R1_DONOR_V2_DC`)**: Manifest `84CFF4E506A180F3943D0CD69A5712FD54A512E36C4EE46744393826576DBF02`, PBS `93F1CCA2E1BA859EC57996BF4CB6DEEB1220C822E89D406E384DC1A9A1C850D9`, unchanged `EXP_V5_R1` `40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120`, deck `B34C933B4EC2C2CE744BFD3EDF034D20BE92E73C0188C799695E5B129C40C7CF`, `1` CPU, `16 GB`, `1h`, serial, `max_submissions=1`.
3. **Stage-2 SOLVE (`PK_C1_C00_EXP5R1_DONOR_V2`, conditional)**: Manifest `AE19859E3067A3D6941D55A06B57EC1DB108D37F850C25B22923386152E2D2F9`, PBS `E889D6768761C9E11205942219321AFBC165B1B07E4732EAE35ABDA8AABB3E86`, `1` CPU, `16 GB`, `2h`, serial, `max_submissions=1`, strictly gated on authenticated Stage-1 `Exit_status=0` + zero `UR3`/`N_RP` warnings + obstacle authentication + V3 receipt + live Stage-2 `-VerifyOnly`.
4. **Stop Condition**: Audit all 6 donor checkpoint gates (`G_CKPT_01..06`) at Step-1 `u2 = 0.008850 mm` (and Step-2 fracture continuation) and submit independent review before any `FIX-13` C00->C01 transfer/hold execution.
