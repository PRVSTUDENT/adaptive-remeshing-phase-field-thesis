# Case 3 `N3_EARLY_R1_DC_EXT`: `1427563.mmaster02` Datacheck Failure Diagnosis and Distinct `R1` Remediation (`cum = 136`)

## 1. Preserved Failure Record (`1427563.mmaster02`)

- **Job ID / Name:** `1427563.mmaster02` / `M1_MC_C3_N3_EARLY_R1_DC_EXT_DC` (`DATACHECK_BOOTSTRAP`)
- **Reservation ID:** `RES-M1C3-N2-8FC27570F1C3-M1_MC_C3_N3_EARLY_R1_DC_EXT_DC`
- **Manifest SHA-256:** `8FC27570F1C3F7263F94687D746BE26B887FCCA11DE18E7A18392070DA333AFD` (preserved untouched)
- **Input Deck SHA-256:** `39B306D02CAC8D144AAAFC5D6AEF9FDC19CF1A418315276037C1DC834BCF705B` (`PK_C3_N3_EARLY_R1_INCR_U_DC_EXT.inp`, preserved untouched)
- **Frozen INCR_U UEL SHA-256:** `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696` (`f42_mixed_uel_v3_r2_incr_u.for`)
- **Scheduler Execution & Resources:** `job_state = F`, `Exit_status = 1`, `exec_host = mnode099/2`, `cput = 00:00:12`, `walltime = 00:00:18`, `mem = 344772kb`, `vmem = 186260kb`, `unique_accepted_increments_observed = 0`, `cumulative_pbs_submissions = 136`.
- **Archived Evidence:** `results/validation/evidence_stage_n3_1427563_dc_ext_dc_fail/`
  - `PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_DC_dat.txt`
  - `PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_DC_stdout.txt`
  - `PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_DC_exec_record.json`
  - `qstat_and_pbs_1427563.txt`
  - `dc_ext_1427563_failure_diagnosis.json`

## 2. Exact Root Cause

1. Compilation and FlexNet checkout succeeded (`ifort 2021.13.0`, `Abaqus 2023`, `license4.imfd.tu-freiberg.de`, linking `f42_mixed_uel_v3_r2_incr_u.for`).
2. During Analysis Input File Processor (`pre`), `Step-1-Hold` (line `177146`) already specified `*FILE FORMAT, ASCII`, and `Step-2-Advance` (lines `177157`–`177180`) omitted `*FILE FORMAT, ASCII` while retaining `*NODE FILE, FREQUENCY=1` + `U, RF`.
3. `stage_case3_n3_early_r1_dc_ext.py` erroneously included `*FILE FORMAT, ASCII` inside `Step-3-Continue` (line `177195`), causing Abaqus `pre` to terminate with `2` fatal errors:
   - `***ERROR: THE FORMAT OF THE FILE OUTPUT CANNOT BE CHANGED ONCE IT IS SET` (`LINE IMAGE: *FILE FORMAT, ASCII`)
   - `***ERROR: ZERO INCREMENT FILE OUTPUT CANNOT BE CHANGED ONCE IT IS SET FOR A GIVEN ANALYSIS` (`LINE IMAGE: *FILE FORMAT, ASCII`)
4. No other fatal errors occurred in `pre` (`38,784` elements, `11,793` nodes, `47,169` variables).

## 3. Distinct Technical Remediation (`N3_EARLY_R1_DC_EXT_R1`)

- **Generator:** `scripts/validation/stage_case3_n3_early_r1_dc_ext_r1.py`
- **Audit:** `results/validation/evidence_stage_n3_1427563_dc_ext_dc_fail/n3_early_r1_dc_ext_r1_preparation_audit.json`
- **Isolated R1 Staging Directory:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/r1/`
- **Remote Cluster Staging Directory:** `/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_dc_ext_r1/`
- **Exact Change vs `1427563`:** Removed only the single duplicate `*FILE FORMAT, ASCII` line inside `Step-3-Continue` (`lines_removed_vs_1427563_inp = 1`), leaving `*FILE FORMAT, ASCII` present once at `Step-1-Hold` line `177146` and preserving `*NODE FILE, FREQUENCY=1` (`U, RF`) in `Step-1-Hold`, `Step-2-Advance`, and `Step-3-Continue`.
- **Byte-Exact Prefix Parity & Whole-File Single-Deletion Proof:** `PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp` (`49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC`, `21,679,082` bytes) preserves the qualified `1427503` `PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp` (`46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504`) prefix byte-for-byte, frozen UEL `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`, monotonic `*STATIC` `Step-3-Continue` schedule (`RP2: 5.0e-4 -> 5.5e-3 mm`, physical `U2: 0.045636140991636376 -> 0.050636140991636376 mm`), `UNSYMM=YES`, and `*CONTROLS`. Exhaustive whole-file byte proof (`results/validation/evidence_stage_n3_1427563_dc_ext_dc_fail/r1_whole_file_single_deletion_proof.json`) confirms `21,679,102 - 20 = 21,679,082` bytes (`exact_single_substitution_match = true`, only `*FILE FORMAT, ASCII\n` removed).
- **R1 Manifest:** `M1_MC_C3_N3_EARLY_R1_DC_EXT_R1_AUTHORIZATION.json` (`531BA9957FF495E17A2EA4C17106D8497D588170D4E85E7924A90E3B8CCE9F46`), `mode1-case3-methodc-incr-u-v1`, `1` CPU, `16 GB`, DC `1 h` + SOLVE `8 h`, `7200 s` watchdog, `automatic_retry = false`, `historical_cumulative_pbs_submissions = 136`, `max_submissions = 2` (`136 -> 138` if both DC and SOLVE are admitted).
- **Cluster Preflight & Frozen Prospective Trigger Spec:** All `7/7` cluster files match local SHA-256 identically; `Invoke-Mode1Execution.ps1 -VerifyOnly` reports `TECHNICAL_PREFLIGHT_PASS` (`active jobs=0`); prospective Step-3 chronological `F1852` trigger spec remains frozen at `results/validation/evidence_stage_n3_1427503_dc_qual_solve/n3_early_r1_dc_ext_f1852_trigger_spec.json` (`D309DE4E59621F027AC7CB56DC20CAA5E12AC81BF2178B8A91645674BCD17A3E`).
- **Bridge Transaction `HND-METHODC-CASE3-N3EARLYR1-DC-EXT-R1-20261210-001`:** Reviewer JSON (`decision = APPROVE`, `authorization_scope = EXACT_MANIFEST_DATACHECK_ONLY`) failed closed during `Invoke-ChatGPTBridge.ps1 -Resume` with `BRIDGE_CAUSAL_PROVENANCE_REQUIRED` because `next_operation.causal_evidence_status = 'VERIFIED'` omitted nested `next_operation.causal_evidence`; preserved in `project_coordination/bridge_thesis_review/HND-METHODC-CASE3-N3EARLYR1-DC-EXT-R1-20261210-001.*`.
