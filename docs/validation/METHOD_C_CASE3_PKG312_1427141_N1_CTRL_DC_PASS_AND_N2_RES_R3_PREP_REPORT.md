# Method C Case 3 Package 312: Job 1427141 (`M1_MC_C3_N1_CTRL_DC`) PASS & Option 1 `N2_RES_R3` Offline Preparation

**Date:** 2026-12-09
**Scope:** Authenticated `N1_CTRL` Datacheck `1427141.mmaster02` (`cum = 128`) and Option 1 `N2_RES_R3` offline preparation (`REV312-N2RES-R3-G01..G03`, `CASE3-ENERGY-01`).
**Master Goal Status:** `OPEN`

---

## 1. `M1_MC_C3_N1_CTRL_DC` (`1427141.mmaster02`) Execution & Receipt (`PASS`)

Executed Muse-approved (`HND-METHODC-CASE3-PKG312-1427139-N1CTRL-REVIEW-20261209-002`) bounded datacheck **`M1_MC_C3_N1_CTRL_DC`** (`1427141.mmaster02`, `cum: 127 -> 128`) via `scripts/hpc/Invoke-Mode1Execution.ps1` on unchanged manifest `A09B1465078EAA693DF8470CA26C33577826551A9A3E8063850B8BF757FF5531` (`1 CPU, 16 GB, 1 h`, `entry_imfdfkmq`):

- **Scheduler Status:** `job_state = F`, `Exit_status = 0`, `cput = 00:00:14`, `walltime = 00:00:18`, `mem = 440,664 KB`, `mnode098/0`.
- **Compiler & License:** `ifort 2021.13.0` + `abaqus/2023` compiled frozen `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C...`) cleanly; official TUBAF FlexNet server `license4.imfd.tu-freiberg.de` verified (`corroborating_attribution_pass = true`).
- **Model Size & Diagnostics:** `35,374` elements, `10,959` nodes, `43,833` total variables, `36 MB` min / `117 MB` min-I/O memory, **`0` errors**, `10` classified benign warnings (`1` RIKS NLGEOM, `6` UEL `*ELEMENT OUTPUT`, `2` inactive RP DOF 1, `0` distorted element warnings).
- **Receipt:** `results/validation/evidence_stage_n2_1427141_n1_ctrl_dc_pass/N2_DATACHECK_RECEIPT.json` (`CE4B483097F59F44B8F81CABF470CEEB6E551983BF37BAAF7634428B72C4E1C3`, `"passed": true`).
- All 8 artifacts archived under `results/validation/evidence_stage_n2_1427141_n1_ctrl_dc_pass/`:
  - `qstat_xf_1427141.txt` (`FFF5A66B...`)
  - `pbs_M1_MC_C3_N1_CTRL_DC_log.txt` (`160E4F9A...`)
  - `M1_MC_C3_DC_BINDING.json` (`ACD11EC1...`)
  - `N2_DATACHECK_RECEIPT.json` (`CE4B4830...`)
  - `PK_C3_N1_CTRL_INCR_U_DC_dat.txt` (`01EF9FEA...`)
  - `PK_C3_N1_CTRL_INCR_U_DC_msg.txt` (`C4261D3D...`)
  - `PK_C3_N1_CTRL_INCR_U_DC_stdout.txt` (`4FF3D767...`)
  - `PK_C3_N1_CTRL_INCR_U_DC_exec_record.json` (`D4FA30D6...`)

---

## 2. Option 1 `N2_RES_R3` Offline Preparation (`REV312-N2RES-R3-G01..G03`)

Prepared isolated replacement package under `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n2_res_r3_adaptive/` via `scripts/validation/prepare_case3_n2_res_r3_adaptive.py` while preserving `n2_res_adaptive/` (`A3BB0688...`, `E1E31B61...`), `1427139` evidence, `1427007` donor (`C7088C94...`), and UEL (`244B5A2C...`) untouched:

- **Equilibrium Checkpoint Export (`REV312-N2RES-R3-G02`):** `PK_C3_N2_RES_R3_damped_equilibrium_state.npz` (`04F23191...`) stores converged `u_eq`, `d_eq`, `lam_eq` (`it = 83`), `lb_mapped_donor`, and `h_mapped`.
- **Independent Donor-Derived `lb_mapped` (`REV312-N2RES-R3-G01`):** `PK_C3_N2_RES_R3_INCR_U.inp` (`36C6A7C9...`) encodes `d_base = d_eq` into U11/U13 `SVARS(31..34)` and U5 `SVARS(7)` (`max_u5_vs_u11_d_base_diff = 0.0`) while preserving donor-derived guarded `lb_mapped` independently in U5 `SVARS(1)` (`max(d_eq - lb) = 0.428248`, `7,376` nodes `> 1e-7`, `min(d_eq - lb) = -7.980e-17`).
- **History Semantics:** `H_mapped` (`41,334` GPs) is preserved without accumulating rejected Newton iterates; `6,809` GPs have `psi+(u_eq) > H_mapped` (`expected_first_accepted_hold_max_h_growth = 6.540665`) upon live Hold acceptance.
- **Reconstructed Serialized Deck Round-Trip & 7-Residual Verification:** Parsing `*INITIAL CONDITIONS, TYPE=SOLUTION` back from `PK_C3_N2_RES_R3_INCR_U.inp` yields `max_u_diff = 6.94e-18 mm`, `max_d_base_diff = 5.55e-17`, `max_lb_diff = 5.55e-17`, `max_lam_diff = 5.42e-20`, `max_h_mapped_diff = 5.33e-15`, and **all 7 simultaneous residuals pass** directly on the reconstructed deck:
  - `max_free_mech_residual_kN = 2.998e-14 kN`
  - `max_dirichlet_rf_residual_kN = 2.456e-15 kN`
  - `rp_coupling_residual_kN = 3.997e-15 kN`
  - `mpc_kinematic_err_mm = 0.0 mm`
  - `stationarity_inf_kNmm = 9.092e-17 kNmm`
  - `phi_inf_kNmm = 7.980e-17 kNmm`
  - `feasibility_violation = 7.980e-17`
  - `35,236`-point common-mesh no-healing vs `1427007`: `min = -4.619e-13`, `0` violations `< -1e-7`.
- **`CASE3-ENERGY-01` Offline Relaxation Accounting:**
  - `donor_1427007_inc800`: `RF2 = 3.446433 kN`, `E_el = 0.08061750 kNmm`, `E_fr = 0.00683914 kNmm`, `E_tot = 0.08745664 kNmm`
  - `mapped_pre_eq`: `RF2 = 3.446433 kN`, `E_el = 0.08061908 kNmm`, `E_fr = 0.00683959 kNmm`, `E_tot = 0.08745867 kNmm`
  - `offline_equilibrium_r3_init`: `RF2 = 3.403006 kN` (`-1.2601%`), `E_el = 0.07960168 kNmm`, `E_fr = 0.00784998 kNmm`, `E_tot = 0.08745166 kNmm` (`ΔE_el = -0.00101740`, `ΔE_fr = +0.00101038`, `ΔE_tot = -7.0101e-6 kNmm <= 0`), connected tip `+0.3383 mm` relaxation (`11.9790 -> 12.3173 mm`, `conn = 293`, `conn & 586 = 0`).
- **Diagnostic Figure:** `results/figures/method_c_case3_n2_res/fig_n2_res_r3_option1_init_and_independence.png` (`DCC3FFAB...`).
- **Registered R3 Manifest:** `M1_MC_C3_N2_RES_R3_AUTHORIZATION.json` (`C4B53486...`, `submission_authorized = false` pending independent review).

---

## 3. Requested Muse Approvals

1. **Expedited Receipt-Bound Solve Release:** Approve **`M1_MC_C3_N1_CTRL_SOLVE`** (`1 CPU, 16 GB, 4 h`, bound to `1427141.mmaster02` receipt `CE4B4830...`, `cum: 128 -> 129`).
2. **Option 1 `N2_RES_R3` Datacheck (and Conditional/Staged Campaign):** Approve **`M1_MC_C3_N2_RES_R3_DC`** (`1 CPU, 16 GB, 1 h`) under manifest `C4B53486...` (`cum: 129 -> 130` after `N1_CTRL_SOLVE`, or concurrent subject to Case 3 single-job scheduler constraint).
