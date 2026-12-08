# Method C Case 3 — Stage K Report: Package 304 Lossless Array Rollback (`K1`), Authentic `C0` Nodal `U3` Reproduction (`K2`), and `K3/K4` Governance & Scale-Up

- **Authorization**: `HND-METHODC-CASE3-STAGEJ-LOCAL-20261208-001` (`Stage K`, local Windows PC, `1` CPU serial, max `1` concurrent solver run, `0` HPC submissions, `0` SSH connections, `cumulative_pbs_submissions = 113` preserved).
- **Isolated Package**: `models/pandey_kumar_mode1/304_method_c_case3_uel_v3_r2/` (`f42_mixed_uel_v3_r2.for` SHA-256 `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`).
- **Protected Sources Preserved Unchanged**:
  - Frozen UEL (`290_method_c_case3/f42_mixed_uel.for`): `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
  - Capacity UEL (`f42_mixed_uel.for`): `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`
  - Shared GP Engine (`isoparametric_gp_transfer.py`): `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
  - Package 303 (`f42_mixed_uel_v3.for`): `D594E41B565FE189D196FF1B11BB6B58961A652EF43AB46B20133586C7B18018`
  - Packages `171 R12`, `296..303`, and Cases `1/2/5`: unchanged.
- **Corrected Dimensional Unit Convention (`V303-UNITS-02`)**: length/displacement `mm`, force `kN`, modulus/stress `kN/mm^2` (`1 GPa = 1 kN/mm^2`), $G_c$ `kN/mm`, adopted plane-strain thickness $t = 1.0\text{ mm}$, total integrated energy at $t = 1.0\text{ mm}$ **`kN*mm` (`1 kN*mm = 1000 N * 0.001 m = 1.0 J = 1000 mJ`)**, energy per unit thickness `kN = J/mm`, generalized phase residual/multiplier at $t = 1.0\text{ mm}$ `kN*mm`.

---

## 1. Execution & Budget Accounting

| Substage | Datachecks Used | Solves Used | Classification | Exact Abaqus CPU / Notes |
|---|---:|---:|---|---|
| **K0** Package 304 Prep & Compiled/Offline Tests | 0 | 0 | **PASS** | `ifx /O2 /fixed /check:bounds` `PASS_R2_SUITE`, `NEG_FEAS_SEPARATE`/`NEG_MISS_TAIL`/`NEG_MISS_INTERIOR`/`NEG_INCOMP_SWEEP` exit `42`; lossless snapshot verify `0.0` err; live RAM `11.05/23.35 GB`, disk `D:` `52.61 GB` |
| **K1** Authentic Cutback & Lossless Array Rollback | 1 | 1 | **PASS** | DC CPU `0.10 s`, Solve CPU `0.50 s`; `14` accepted incs -> `u2 = 0.08000 mm`; `4` `.sta` rejected attempts, `5/5` lossless array-level rollback pairs `max_err = 0.0` (100% SHA-256 bit-exact match); `max_stat = 1.619e-9`, `eq18 = 3.583e-8` |
| **K2** Authentic `C0` Donor Reproduction (`CE8D5EDC...`) | 1 | 1 | **PASS_REPRODUCED / DONOR_RAW_INADMISSIBLE** | DC CPU `0.50 s`, Solve CPU `76.0 s` (wall `87.0 s`); exact parity to historical `C0` (`S2 I12`, `u2 = 0.05611011 mm` diff `-1.34e-10`, `RF2 = 4.2419791 kN` diff `-2.22e-8`); **100% authentic `U3` (`4,812/4,812` nodes) reveals raw `[-7.7819e-5, 1.005288]` (`19 < 0`, `3 > 1`)** |
| **K3** Conditional Case 3 `C0 -> C1` Constrained Remesh | 0 | 0 | **NOT_EXECUTED (HELD BY K2 BRANCH)** | Strictly honored `K2 critical_feasibility_branch`: no clipping, K3 not launched, **`1/3` DC and `1/3` solve preserved unspent** |
| **K4** Offline Energy, Units, `J2` Metadata & Scale-Up | 0 | 0 | **PASS (Energy Gate OPEN)** | `V303-SCALE-01` verified on actual `4,671`-elem C0 & `6,835`-elem C1 meshes; `J2-MECH-MAX-01` (`9.249e-8 kN`) & first-interval `J2` work (`84.05%`) audited; Stage L `C0_CONSTR` proposal prepared |
| **Stage K Total** | **2 / 3** | **2 / 3** | **COMPLETE_WITH_K3_GOVERNED_HOLD** | **1 DC and 1 solve preserved unspent**; `0` HPC submissions, `0` SSH connections |

---

## 2. Focused Source & Audit Fixes (`V303-*`, Preserving Package 303 Physics Identically)

1. **`V303-COMMIT-01`**: Internal `UEXTERNALDB(LOP=2)` gate is accurately classified as a phase-KKT & admissibility gate coupled with Abaqus mechanical convergence; full external mechanical equilibrium auditing (`||R_u - RF||_18`) is retained on every accepted increment.
2. **`V303-COMMIT-02`**: Dimensionless `COMMIT_FEAS_TOL` (`U5 PROPS(11)`, default `1e-9`) is fully decoupled from dimensional `COMMIT_STAT_TOL` (`PROPS(10)`). Verified via `NEG_FEAS_SEPARATE` (`S_TOL=1e-6`, `F_TOL=1e-9`, `d = lb - 5e-9` -> `XIT` exit `42`).
3. **`V303-COMMIT-03`**: Raw `SV_NODE_D_COMMITTED` is preserved unclipped while next-increment lower bound is bounded via `MIN(UB_VAL, MAX(LB_VAL, D_VAL))` with an explicit `LB <= UB` fail-closed assertion. Verified in compiled Fortran on `d = 1 + 5e-10`, `d = lb - 5e-10`, and `lb = ub = 1.0`.
4. **`V303-SWEEP-01`**: Deck-expected `N_PHYS` (`PROPS(6)`) and `N_U5_EXPECTED` (`PROPS(12)`) are checked against `N_EL_INIT_CNT`, `N_U5_INIT_CNT`, and `SWEEP_EL_CNT` at `LOP=2`. Verified via `NEG_MISS_TAIL`, `NEG_MISS_INTERIOR`, and `NEG_INCOMP_SWEEP` (all `XIT` exit `42`).
5. **`V303-ROLLBACK-AUDIT-01`**: `DUMP_V3_SNAPSHOT` (`PROPS(13)=1`) emits lossless `ES24.16E3` per-node (`d, lb, ub, lam`) and per-GP (`H, phase`) snapshots to `uel_rollback_snapshots.csv` on `LOP2_COMMIT`, `LOP1_BEFORE_RESTORE`, and `LOP1_AFTER_RESTORE`.
6. **`V303-SCALE-01`**: `validate_full_scale_v3_r2_topology` verified both actual full-geometry Case 3 meshes:
   - **C0 (`4,671` physical elems = `4,542` Q4 + `129` T3)**: `4,812` U5 nodes (`1` RP `999999` excluded), `min detJ = 1.195e-3 > 0`, `19,248` constrained DOFs (`+4,812`, `+33.3%`).
   - **C1 (`6,835` physical elems = `6,642` Q4 + `193` T3)**: `6,966` U5 nodes (`1` RP `999999` excluded), `min detJ = 7.452e-4 > 0`, `27,864` constrained DOFs (`+6,966`, `+33.3%`), static common-block footprint `36.60 MB`.

---

## 3. Numerical Results

### 3.1 K1 Authentic Cutback & Lossless Array Rollback (`PASS`)
- Job `PK_C3_STAGE_K1_CUTBACK_ROLLBACK` (separate directory preserving failed J3 untouched) completed Step 1 (`HOLD_PRE_0005`, `0.005 mm`) and Step 2 (`JUMP_CUTBACK_0080`, `3, 4, 4, 4, 4, 5, , 10`, `13` increments) to full target `u2 = 0.08000 mm` (`14` accepted increments total, CPU `0.50 s`).
- `.sta` recorded **`4` authentic unsuccessful cutback attempts** (`S2 I1 1U..4U`); `uel_rollback_snapshots.csv` captured **`5` lossless array-level rollback pairs** (step-entry `Att 2` plus `4` genuine cutback retries `Att 3..6` discarding trial `|Delta H|` spikes up to `~15 kN/mm^2` and `|Delta d|` up to `~10`).
- Across all `9` nodes (`d, lb, ub, lam`) and all `12` GPs (`H, phase`) in all `5/5` pairs: **`max_array_restoration_error = 0.000e+00 <= 1e-12`**, **`max_history_pollution_error = 0.000e+00 <= 1e-12`**, and **100% committed-vs-restored SHA-256 hash match**.
- Across all `14` accepted increments: `max ||r_d + lam||_inf = 1.619e-9 kN*mm <= 1e-7`, `max |Phi| = 0.0`, `max ||R_u - RF||_18 = 3.583e-8 kN <= 1e-7`, `feas = 0.0`.

### 3.2 K2 Authentic `C0` Donor Reproduction (`PASS_REPRODUCED` / `RAW_INADMISSIBLE`)
- Job `PK_C3_STAGE_K2_C0_AUTH_U3` ran the exact original `4,671`-element C0 deck (`+4` `*NODE PRINT U3` lines only, `0` removed lines) with frozen UEL `CE8D5EDC...` (`NPROPS=6`, Solve CPU `76.0 s`).
- Reproduced the exact historical trajectory through Step-2 Inc `12` (`62` accepted increments total):
  - Terminal `u2 = 0.05611011 mm` (vs historical `0.05611011013 mm`, diff `-1.34e-10 mm`),
  - Terminal `RF2 = 4.2419791 kN` (vs historical `4.24197912 kN`, diff `-2.22e-8 kN`),
  - Peak `RF2 = 4.3318216 kN` (vs historical `4.33182144 kN`, diff `+1.58e-7 kN`),
  - Terminal energies: $E_{\text{el}} = 0.119009\text{ kN*mm}$ (`J`), $E_{\text{fr}} = 0.00574323\text{ kN*mm}$ (`J`), $E_{\text{tot}} = 0.124752\text{ kN*mm}$ (`J`).
- **Critical Scientific Discovery (`100%` complete `4,812 / 4,812` nodes, `18,297 / 18,297` GPs)**:
  - Authentic unclipped raw nodal `U3` spans **`[-7.7819363e-5, 1.0052879]`** with **`19` undershoot nodes (`< 0`)** and **`3` overshoot nodes (`> 1`)** at the crack tip!
  - Historical `SDV1` element averaging (`[0.0, 0.9893]`) masked both violations with **`max |U3 - d_SDV1| = 0.097695`** (`RMS = 0.00440`).
  - Fail-closed strict bounds check rejected raw `C0` bounds cleanly (`InfeasibleBoundsError`). Per `K2 critical_feasibility_branch`, **K3 was NOT launched**, preserving `1` DC and `1` solve unspent.

### 3.3 K4 Corrections & Stage L Proposal (`Energy Gate OPEN`)
- **`J2-MECH-MAX-01` Corrected**: Actual maximum free mechanical residual across all `34` J2 increments is **`9.2492867e-8 kN`** (at Step 2 Inc 10, still `<= 1e-7 kN`), correcting the Stage J summary's `1.98e-9 kN` misstatement.
- **First-Interval `J2` External Work**: Step 2 Inc 1 (`u2: 0.0050 -> 0.016285 mm`) accounts for **`+0.009342 kN*mm` (`84.05%` of total `0.011114 kN*mm = 0.011114 J = 11.114 mJ`)** and contributes `+0.000399 kN*mm` to the work-energy gap, while the remaining `32` dense increments contribute `-0.000589 kN*mm` (net `-0.000189 kN*mm = -1.70%`). Endpoint derivative mismatch (`1.700e-3 kN*mm`) remains distinct from integrated path mismatch work. Energy gate remains **OPEN**.
- **Proposed Stage L (`max 2 local DCs + max 2 sequential 1-CPU solves`, `0` HPC, `automatic_retry=false`)**:
  - **`L1`**: Generate a separately identified **constrained Case 3 coarse donor (`C0_CONSTR`)** on the verified `4,671`-element C0 mesh from exact admissible `d_0 = 0, H_0 = 0` using Package 304 (`f42_mixed_uel_v3_r2.for`, `U11/U13 + U5`) with Step 1 `*STATIC` (`0.0500 mm`) -> Step 2 `*STATIC, RIKS` past peak to `u2 ~ 0.05611 mm`, guaranteeing raw `0 <= U3 <= 1` (`feas <= 1e-7`) without clipping.
  - **`L2` (Conditional on `L1` PASS & mapped `C1` raw admissibility)**: Execute the first clipping-free constrained Case 3 `C0_CONSTR -> C1_CONSTR` (`6,835` elements, `V303-SCALE-01` verified) remesh-transfer-hold-RIKS continuation cycle on Package 304.
