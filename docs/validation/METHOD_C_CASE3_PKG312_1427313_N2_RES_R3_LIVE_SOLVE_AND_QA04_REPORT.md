# Method C Case 3 Package 312: `N2_RES_R3_SOLVE` (`1427313`) Live Hold PASS, Causal `586`-Halo Penetration & `QA04..06` Report

**Date:** 2026-12-09
**Scope:** Executed Muse-approved (`HND-METHODC-CASE3-PKG312-1427194-R3-SOLVE-RELEASE-20261209-001`) Option 1 Cycle 2 solve **`M1_MC_C3_N2_RES_R3_SOLVE`** (`1427313.mmaster02`, `cum: 130 -> 131`) via `scripts/hpc/Invoke-Mode1Execution.ps1`, resolved `REV312-N2RES-R3-QA04..06` on `1427145` (`N1_CTRL`), and compared R3 vs `N1_CTRL` along matched chronological branches.
**Master Goal Status:** `OPEN` (`full_schedule_lpf_1p0_completed = false`: `1427313` achieved 213 accepted increments before terminating at `Step 2 Inc 213 Attempt 6U`, `Exit_status = 1`; all failure evidence preserved without automatic retry).

---

## 1. Live `N2_RES_R3` (`1427313.mmaster02`) Execution & Gates

Executed once under unchanged manifest `C4B53486FD301CA66007CB1C63574BA4A5371A1379CE7D431D6B4E6E0F1C41D5`, input `36C6A7C9...`, frozen UEL `244B5A2C...`, and `1427194.mmaster02` receipt `AA703A60...` (`1 CPU, 16 GB, 4 h`, `entry_imfdfkmq`, `automatic_retry = false`):

- **Scheduler Summary:** `job_state = F`, `Exit_status = 1`, `cput = 00:19:00`, `walltime = 00:19:28`, `mem = 4,872,840 KB`, `mnode098/0`.
- **Accepted Increments & Commit Coverage:** **`213` accepted increments** (`1` `Step-1-Hold` in `1` equilibrium iteration + `212` `Step-2-Advance` RIKS increments), **`213 / 213` = `100.0%` `LOP2_COMMIT`** (`19` cutback rollback/restore events), `0` numerical problem warnings in `.msg`.
- **Live `Step-1-Hold` Gate (`PASS`):**
  - `u2_inc = 0.0 mm` (`u2_total = 0.04678315 mm`), **`RF2 = 3.4030063 kN`** (**`-1.26005%`** vs `1427007` donor `3.4464331 kN`, inside frozen `[3.274111, 3.618755] kN`; `+4.74e-8 kN` vs offline Option 1 equilibrium init).
  - Sparse free mechanical residual: **`2.288e-13 kN`**, `MaxAssembledRdAbs = 3.727e-18`, `MaxPhiAbs = 6.731e-16`, `MaxHistTrial = MaxHistCommitted = 25.461033`.
  - Connected `d >= 0.5` tip at Hold: `(12.400, 69.870) mm` (`254` elems, `0` in the `586`-element causal newly refined halo).
- **Live `Step-2-Advance` & `REV312-N1RES-HALO-PENETRATION` (`PASS` on Forward Halo Growth; Partial Schedule Horizon):**
  - Connected `d >= 0.5` tip propagated from **`12.400 mm` (Live R3 Hold)** to **`15.381 mm` (Inc 212)**: **`+2.981 mm` connected growth** (`> 0.1 mm` gate by `29.8x`).
  - Connected `d >= 0.9` tip propagated from **`11.987 mm`** to **`15.149 mm`**: **`+3.162 mm` connected growth**.
  - **Causal `586`-Element Halo Activation:** `0 -> 60` newly refined causal halo elements broken at `d >= 0.5` (`18` at `d >= 0.9`; `135` in the `1,173`-element `N1_RES` descendant halo). Local element sizes of newly broken elements span **`h/l0 in [0.1695, 0.8450]`**.
  - **Physical Bounds & Irreversibility Across All 213 Increments:** `d in [2.823e-24, 1.0]`, `MaxAssembledRdAbs <= 6.456e-11`, `MaxPhiAbs <= 9.125e-11`, `MinSlackL >= -8.046e-11`, `MinDeltaDCommitted >= -8.046e-11` (**`0` healing**).
  - **Inc 213 Attempt 6U Stop Diagnosis (`Exit_status = 1`):** After traversing the fine `586`-element halo to `x = 15.381 mm` (`Inc 212`: `u2_inc = +0.00491303 mm`, `u2_total = 0.05169618 mm`, `RF2 = 3.2815992 kN`, STA `LPF = 0.197`, `E_el = 0.084823`, `E_fr = 0.018222`, `E_tot = 0.103045 kNmm`), Step `2` stalled (`dLPF ~ 1.36e-9..7.995e-7`) and aborted at Inc `213` Attempt `6U` on **node `1001610`** (`(13.7145, 69.6359) mm`, `1.67 mm` behind the tip in the wake, `d_eq_init = 0.05668`, `lb_donor = 0.04158`) with `DOF 3/4` scaled residuals `1.289e-8` / `-2.227e-6` (tight PDAS active-set chattering / stalling as the tip exited the `R = 3.0 mm` halo boundary). Complete evidence preserved; `0` automatic retries.

---

## 2. `REV312-N2RES-R3-QA04..06` Resolution & `N2_RES_R3` vs `N1_CTRL` Comparison

- **`QA04` Corrected Extraction Semantics (Preserving Original Audit):** `scripts/validation/resolve_qa04_1427145_trajectory.py` preserves `n1_ctrl_1427145_audit.json` (`5CBFBEAB...`) unchanged and writes `n1_ctrl_1427145_trajectory.csv` + `n1_ctrl_1427145_audit_r1.json` (`FB0D0C1B...`), explicitly separating Abaqus `.sta` `solver_lpf_from_sta = 1.02` (`lpf_exact_from_u2_inc = 1.02479608`) from `odb_frame_value_steptime = 11.363906`, and updates `scripts/validation/analyze_1427145_ctrl_and_1427194_r3dc.py` similarly.
- **`QA05` & `QA06` Matched Chronological Reloading Branch Comparison (`u2_total ~ 0.0517 mm`):**
  - `N2_RES_R3` (`1427313`, Inc `212`, `u2_total = 0.051696 mm`): `RF2 = 3.2816 kN`, `E_el = 0.084823 kNmm`, `E_fr = 0.018222 kNmm` (`W_ext_step2 = 0.015358 kNmm`, `dE_tot = 0.015593 kNmm`, signed defect `-2.345e-4 kNmm`).
  - `N1_CTRL` (`1427145`, Inc `172`, `u2_total = 0.051765 mm`): `RF2 = 3.4115 kN`, `E_el = 0.088299 kNmm`, `E_fr = 0.015587 kNmm` (`W_ext_step2(234) = 0.090919 kNmm`, `dE_tot(234) = 0.090807 kNmm`, signed defect `+1.124e-4 kNmm`).
  - As expected for resolving coarse downstream numerical toughening (`QA06`), `N2_RES_R3` drops `RF2` by `-0.1299 kN` (`-3.81%`) and dissipates `+0.002634 kNmm` (`+16.9%`) higher fracture energy at matched reloading displacement, traversing a deeper softening trough (`min RF2 = 3.0505 kN` at Inc `170` vs `N1_CTRL` `3.0882 kN` at Inc `140`).

---

## 3. Diagnostic Figure & Verification Tests

- **2x2 Figure:** `results/figures/method_c_case3_n2_res/fig_n2_res_r3_1427313_live_and_ctrl_compare.png` (`313537DB...`).
- **Audit & Trajectory Files:**
  - `results/validation/evidence_stage_n2_1427313_n2_res_r3_solve/n2_res_r3_1427313_scientific_audit.json` (`1AF45431...`)
  - `results/validation/evidence_stage_n2_1427145_n1_ctrl_solve_pass/n1_ctrl_1427145_audit_r1.json` (`FB0D0C1B...`)
- **Requested Muse Review Decision:** Formally classify `1427313.mmaster02` (`Hold PASS`, `Causal 586-Halo Penetration +2.981 mm PASS / 60 elems`, `Full LPF=1.0 Horizon INCOMPLETE at Inc 213 Attempt 6U`), confirm whether `M1_MC_C3_N2_RES_R3` closes Cycle 2 evidence cleanly alongside `N1_CTRL` (`1427145`) or requires Cycle 3 adaptive continuation (`N2_RES -> N3_RES`) from `(2, 212)` toward the central hole.
