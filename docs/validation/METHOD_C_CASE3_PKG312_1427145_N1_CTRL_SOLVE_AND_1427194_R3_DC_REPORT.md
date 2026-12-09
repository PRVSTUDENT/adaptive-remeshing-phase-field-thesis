# Method C Case 3 Package 312: `N1_CTRL_SOLVE` (`1427145`) PASS & `N2_RES_R3_DC` (`1427194`) PASS

**Date:** 2026-12-09
**Scope:** Sequential execution of Muse-approved (`HND-METHODC-CASE3-PKG312-1427141-N1CTRL-SOLVE-AND-R3-DC-20261209-001`) jobs **`M1_MC_C3_N1_CTRL_SOLVE`** (`1427145.mmaster02`, `cum = 129`) and **`M1_MC_C3_N2_RES_R3_DC`** (`1427194.mmaster02`, `cum = 130`), warning & QA reconciliations (`REV312-N2RES-R3-QA01`, `QA03`), and receipt-bound release request for **`M1_MC_C3_N2_RES_R3_SOLVE`**.
**Master Goal Status:** `OPEN` (`M1_MC_C3_N2_RES_R3_SOLVE` not submitted; held pending separate receipt-bound review).

---

## 1. `M1_MC_C3_N1_CTRL_SOLVE` (`1427145.mmaster02`) Execution & Scientific Findings (`PASS`)

Executed once via `scripts/hpc/Invoke-Mode1Execution.ps1` on manifest `A09B1465078EAA693DF8470CA26C33577826551A9A3E8063850B8BF757FF5531` (`1 CPU, 16 GB, 4 h`, `entry_imfdfkmq`, bound to `1427141.mmaster02` receipt `CE4B4830...`, `cum: 128 -> 129`):

- **Scheduler Status:** `job_state = F`, `Exit_status = 0`, `cput = 00:18:28`, `walltime = 00:18:55`, `mem = 4,577,220 KB`, `mnode098/0`.
- **Convergence & Commit Integrity:** `234` accepted increments total (`1` `Step-1-Hold` in `1` equilibrium iteration; `233` `Step-2-Advance` RIKS increments up to `LPF = 1.02`, `3` cutback rollback/restore pairs, `234 / 234` = **`100.0%` `LOP2_COMMIT`** coverage, `0` errors).
- **Step-1-Hold Continuity:** `u2_inc = 0.0 mm` (`u2_total = 0.04678315 mm`), **`RF2 = 3.4464331 kN`** (`diff = +2.27e-9 %` vs `1427007` donor `3.4464331 kN`), `E_el = 0.08061750 kNmm`, `E_fr = 0.00683914 kNmm`, `E_tot = 0.08745664 kNmm`, sparse free mechanical residual `2.237e-10 kN`.
- **Step-2-Advance RIKS Trajectory & Fracture Growth (`1427145` Same-Mesh Control):**
  - RIKS traverses snap-back to a minimum load `RF2 = 3.0882021 kN` at `Step 2 Inc 140` (`u2_total = 0.04532965 mm`) before climbing through a second inflection to **`Step 2 Inc 233`** (`u2_inc = +0.02561990 mm`, `u2_total = 0.07240305 mm`, **`RF2 = 3.8682086 kN`**).
  - Energies grow to `E_el = 0.14003506 kNmm`, `E_fr = 0.03822811 kNmm` (`5.59x` donor `E_fr`), `E_tot = 0.17826316 kNmm`.
  - ODB `SDV1` (`STATEV(1)`) `d >= 0.5` Gauss points nearly double (`797 -> 1,536`), and notch-connected element `SDV1 d_max >= 0.5` tip advances from **`(11.995, 69.683) mm`** (`230` elems at Hold) to **`(18.852, 69.191) mm`** (`471` elems at Inc `233`, **`+6.857 mm`** straight along the coarse unrefined path toward the hole).
  - Across all `234` increments in `uel_u5_state_audit.csv`: `MaxAssembledRdAbs <= 2.175e-11`, `MaxPhiAbs <= 8.366e-11`, `MinSlackL >= -8.366e-11`, `0 <= d <= 1`, `MinDeltaDCommitted >= -8.366e-11` (zero healing), `0.0` element-wise `d_mean` / `d_max` regression relative to Hold across all audited ODB key frames.
- **Control Interpretation:** Using the exact same frozen UEL, donor (`1427007`), and Step-1/Step-2 loading schedule, the same-mesh `N1_CTRL` control converges cleanly in Step-1-Hold (1 iteration) and propagates smoothly through `233` RIKS increments, confirming that the `1427139` `Step-1-Hold` Inc `1` failure is specifically associated with non-matching `N2_RES` remeshing disequilibrium at Hold rather than a general UEL/continuation failure.

---

## 2. `M1_MC_C3_N2_RES_R3_DC` (`1427194.mmaster02`) Execution & Receipt (`PASS`)

Executed sequentially after `1427145.mmaster02` terminated and unchanged R3 hashes were verified (`manifest = C4B53486...`, `INP = 36C6A7C9...`, `UEL = 244B5A2C...`, `DC PBS = CBCEDA60...`, `eq NPZ = 04F23191...`), via `scripts/hpc/Invoke-Mode1Execution.ps1` (`1 CPU, 16 GB, 1 h`, `entry_imfdfkmq`, `cum: 129 -> 130`):

- **Scheduler Status:** `job_state = F`, `Exit_status = 0`, `cput = 00:00:14`, `walltime = 00:00:19`, `mem = 445,412 KB`, `mnode098/0`.
- **Compiler & Institutional License:** `ifort 2021.13.0` + `abaqus/2023`; TUBAF FlexNet server `license4.imfd.tu-freiberg.de` (`corroborating_attribution_pass = true`).
- **Model Statistics & 34-SVAR Layout:** `37,151` total elements (`12,873` U11/U13 + `12,873` `umatelem` + `11,405` U5), `11,406` nodes, `45,621` variables, `37 MB` min / `122 MB` min-I/O memory, **`0` errors**.
- **Receipt (`N2_DATACHECK_RECEIPT.json`):** `results/validation/evidence_stage_n2_1427194_n2_res_r3_dc_pass/N2_DATACHECK_RECEIPT.json` (`AA703A608D4CEDD45B002306BCEDB70A47B7E49D5B9183DE7F9D21716461C1B1`, `"passed": true`, `dc_rc = 0`, reservation `RES-M1C3-N2-C4B53486FD30-M1_MC_C3_N2_RES_R3_DC`).
  - `dat`: `5C4D3226D19A4C95D42F23A160F4774B73700076CB63BF31F8ED90A8CB56CDBD`
  - `msg`: `05FBA0280BF30576E90FF2289B1863AF38E899B373B758FC26CA018921628A05`
  - `stdout`: `51DCFE321CDB5665382F1A1AE8124049B01114B9CB10D8E39BC259F5DC066349`
  - `exec_record`: `03650AD44A02E701A5C8AD251987B11AD1A369644481E0C8EB219B09379D194C`
  - `pbs_log`: `716D77BB5914BFD708961C185C566C748BBA98836B65F72F248EB486E04C694E`
  - `qstat`: `872DE756A2E5DCB3527D3B61B281924310A6989A9FD06D08B3D4C2939182072C`
  - `binding`: `B30AB61BC8DE758FCF8A99DC070A038D1EB2F0370EE7F56F2337101EEEE17B59`

---

## 3. Warning, QA, and Accounting Reconciliations

1. **DAT 10-Warning Inventory Reconciled Across `1427141`, `1427145`, and `1427194`:**
   - All three `.dat` files report `WITH 10 WARNING MESSAGES ON THE DAT FILE` (`0` errors), decomposing identically as **`1 + 6 + 1 + 2 = 10`**:
     - `1` distorted isoparametric element warning (`2 elements are distorted`, `adjusted = NO`: elements `26009`/`26466` at `41.08°`/`44.75°` on the `N1_RES`/`N1_CTRL` mesh matching `PK_C3_STAGE_N1_C0_CONSTR.dat`, and elements `27336`/`27793` at `41.08°`/`44.75°` on the `N2_RES` mesh matching `1427138`);
     - `6` `*ELEMENT OUTPUT` unsupported on user elements warnings (`3` in Step 1 + `3` in Step 2);
     - `1` RIKS `NLGEOM` warning;
     - `2` inactive `DOF 1` on `NODE 999999` warnings.
   - `1427145.mmaster02` `.msg` additionally contains `0` errors, `0` numerical problem warnings, and `358` negative-eigenvalue warnings standard to RIKS snap-back traversal.
2. **`REV312-N2RES-R3-QA01` Resolved:**
   - Replaced the ineffective `or True` at line 151 of `scripts/validation/prepare_case3_n2_res_r3_adaptive.py` (without modifying the approved R3 deck or manifest) with `if g == 1: assert abs(sv[3 + g] - sv[15]) == 0.0`, verifying `SVARS(16)` (`SV_H_TRIAL(PHYSIDX, 1)` in `f42_mixed_uel_v3_r2_incr_u.for`) against GP1 (`max|sv15 - sv4| = 0.0`) while documenting that GP2..GP4 vary spatially across quad elements.
3. **`REV312-N2RES-R3-QA03` Accounting Reconciliation:**
   - Global cumulative PBS submissions cleanly advanced `128 -> 129` (`1427145.mmaster02`) and `129 -> 130` (`1427194.mmaster02`) via `Invoke-Mode1Execution.ps1` with zero duplicate reservations and `M1_MC_C3_N2_RES_R3_AUTHORIZATION.json` preserved untouched.
4. **Verification Artifacts & Tests:**
   - `results/validation/evidence_stage_n2_1427145_n1_ctrl_solve_pass/n1_ctrl_1427145_audit.json` (`5CBFBEAB...`) & `n1_ctrl_1427145_key_frames.npz` (`E4E2EE27...`).
   - `results/figures/method_c_case3_n2_res/fig_n1_ctrl_1427145_trajectory_and_r3_dc_ready.png` (`89023F3F...`).

---

## 4. Requested Decision

Approve bounded execution of **`M1_MC_C3_N2_RES_R3_SOLVE`** (`1 CPU, 16 GB, 4 h`, `entry_imfdfkmq`, `automatic_retry = false`, `cum: 130 -> 131`) under manifest `C4B53486...`, bound to authenticated `1427194.mmaster02` datacheck receipt `AA703A60...`, against the registered Step-1-Hold and Step-2-Advance RIKS scientific gates.
