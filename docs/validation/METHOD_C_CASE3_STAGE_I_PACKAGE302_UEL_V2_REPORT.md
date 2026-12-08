# Method C Case 3 — Stage I Isolated Package 302 (`f42_mixed_uel_v2.for`) Constrained Phase-Field Implementation & Bounded Verification Report

**Task ID:** `METHOD-C-CASE3-DEFECT-RESOLUTION-LOCAL-VALIDATION-20261207`  
**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**Authorization Reference:** `HND-METHODC-CASE3-STAGEH-LOCAL-20261208-001` (`APPROVE_BOUNDED_OPTION_B1_IMPLEMENTATION`)  
**Package Path:** `models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/`  
**Execution Platform:** Local Windows PC (`Abaqus 2024 RELr426 190762`, `ifx 2026.0.0 Build 20260331`, `1` CPU serial sequential)  
**HPC Governance:** `0` new PBS submissions, `0` SSH connections, `cumulative_pbs_submissions = 113` preserved.

---

## 1. Stage I Classification & Execution Budget Summary

| Stage / Item | Description | Classification | Key Measured Result | Budget Used |
|---|---|---|---|---|
| **I0** | Package 302 isolation, prospective criteria freeze, H1-KKT-TOL-01 fix | **PASS** | `PROSPECTIVE_ACCEPTANCE_CRITERIA.json` frozen before any solver run | 0 DC / 0 solve |
| **I1** | Offline mathematical, KKT, mapping, FD tangent & direct compiled `ifx` test | **PASS** | `12/12` pytest (18 scenarios, `0.82s`); Fortran `fd_err=4.313e-10`, `rollbacks=1`, `H_low=0.02373` vs legacy `2.3726` | 0 DC / 0 solve |
| **I2** | Unconstrained disabled-mode (`NPROPS=6`) baseline parity vs frozen `CE8D5EDC...` | **PASS** | Verbatim identical `.inp` (`SHA-256` match); `0.0` max diff in `U3`, `U12`, `RF2`, `RF3`, `H_gp`, `E_el`, `E_fr` | 1 DC / 1 solve |
| **I3** | Constrained STATIC 9-node reference probe (`0.01 -> 0.045 -> 0.065 mm`) | **PARTIAL_FAIL_STEP2** | Step 1 (`2.591e-10`) & Step 3 (`8.211e-09`, equal bound Node 9 `1==1`) **PASS** (`<1e-7`); Step 2 (`0.045`) stopped in **1 linear iter** (`stat=3.201e-02`) before `DISP` updated `H` | 2 DC (1 pre fail + 1 clean) / 1 solve |
| **I4** | Continuous multi-increment RIKS (`45` increments) | **PARTIAL** | All 45 increments pass `||r_d+lam||<=9.385e-09`, `|Phi|=0.0`, `[lb,1]` admissible; `LPF` stalled at `0.00489 -> 0.00502` (`0` transitions, `0` softening) due to initial `d` jump in arc length & `I_0=4` bounce cutbacks | 1 DC / 1 solve |
| **I5** | Cutback & state-commit rollback probe (`PK_C3_STAGE_I5_CUTBACK_ROLLBACK`) | **PARTIAL_ROLLBACK_PASS** | Incomplete at `Step 1 INC=20` (`time=0.331`); verified `5` real cutback increments (`ATT=2..4`), `9` rollback pairs discarding up to `16x` trial `H` overshoot, exact restore of `COMMITTED` | 1 DC / 1 solve |
| **I6** | Conditional Case 3 checkpoint | **NOT_EXECUTED** | Prerequisites `I3`/`I4` did not pass end-to-end; preserved unused allocation (`4/5` solves used; `5/5` DCs used) | 0 DC / 0 solve |
| **I7** | Offline energy attribution (`ENERGY-ATTRIBUTION-01..03`) | **PASS (OPEN GATE)** | `0.011970 kN*mm` gap decomposed (`quad_w=-5.16e-5`, sub-interval `d_bar/W` nonlinearity `+0.012022`); `0.071406` typo fixed to `0.109091`; exact `POS_M` derived; energy gate preserved `OPEN` | 0 DC / 0 solve |

Total Stage I local solver accounting: **`5 / 5` datachecks used** (including `I3` Attempt-1 `pre.exe` 6-error abort before `standard.exe`), **`4 / 5` solver launches used (`1` unused solve preserved cleanly)**, **`0` HPC submissions**, **`0` SSH connections**.

---

## 2. Stage H KKT Clarification & Protected Source Integrity

- **Finding `H1-KKT-TOL-01` (Preserved Explicitly):** Stage H1 Increment 2 (`run_case3_stage_h1_closed_loop_pdas.py`) converged with `stationarity_residual_inf = free_set_residual_inf = 9.932978e-05`, which exceeded the minimum active multiplier (`min lam_U = 2.666e-05`) and was accepted only under relaxed `1e-4` diagnostic tolerance (`1e-7` strict comparison = **FAIL**). Stage H1 Increment 2 is never claimed as exact `1e-7` KKT convergence.
- **Protected Artifacts (`0` edits verified via SHA-256):**
  - Frozen UEL `models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for`: `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
  - Capacity UEL `models/pandey_kumar_mode1/f42_mixed_uel.for`: `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`
  - Shared GP engine `scripts/state_transfer/isoparametric_gp_transfer.py`: `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
  - Package 301 `case3_defect_resolution_r4.py`: `F37F57A5D7D3BE0AE3B237B1A6F4537D9245EAA6206DE77B2DA8D61B6E8E025D`
  - Package 302 new constrained variant `models/pandey_kumar_mode1/302_method_c_case3_uel_v2_r1/f42_mixed_uel_v2.for` (distinct filename; exact frozen `SHA-256` across all Stage I runs `I2..I5`).

---

## 3. Mathematical Formulation of Isolated Package 302 (`U5` + `f42_mixed_uel_v2.for`)

### 3.1 Single Signed-Multiplier Box Complementarity (`V2-KKT-SIGN-01`, `V2-AL-CONVERGENCE-01`, `V2-EQUAL-BOUND-01`)
Each physical phase-field node `n` carries one 1-node constraint element (`JTYPE = 5`, active DOFs `3` = phase damage `d`, `4` = generalized Lagrange multiplier `lambda = lambda_U - lambda_L`, `NDOFEL = 2`). Letting `r_d = K_d(H) d - f_d(H)` be the assembled physical phase residual from `JTYPE = 1, 3` and `c = PROPS(9) > 0` (`c = 1.0` default):

```text
R_1^(U5)(d, lam) = +lam                         (global DOF-3 stationarity: r_d + lam = 0, so RHS_1^(U5) = -lam)
R_2^(U5)(d, lam) = Phi(d, lam) = c * (Proj_[lb, ub](d + lam / c) - d)
```

With Abaqus Newton convention `AMATRX * dU = RHS`, `RHS = -R`, `AMATRX = +dR/dU`, exact branch evaluation (`z = d + lam / c`) is:
1. **Equal Bounds (`|ub - lb| <= 1e-14`, `BRANCH = 3`):**  
   `Phi = c*(lb - d)`, `AMATRX = [[0, +1], [-c, 0]]`. Coupled `2x2` nodal block `[[k_d, +1], [-c, 0]]` has `det = +c > 0` and positive real eigenvalue parts everywhere — strictly nonsingular for positive, zero, or negative `r_d` without artificial multiplier non-uniqueness (`V2-EQUAL-BOUND-01`).
2. **Active Lower (`z < lb`, `BRANCH = 1`):**  
   `Phi = c*(lb - d)`, `d = lb`, `lam < 0` (`lam_L = -lam > 0, lam_U = 0`), `AMATRX = [[0, +1], [-c, 0]]`.
3. **Active Upper (`z > ub`, `BRANCH = 2`):**  
   `Phi = c*(ub - d)`, `d = ub`, `lam > 0` (`lam_U = +lam > 0, lam_L = 0`), `AMATRX = [[0, +1], [-c, 0]]`.
4. **Free Interior (`lb <= z <= ub`, `BRANCH = 0`):**  
   `Phi = +lam`, `lam = 0`, `AMATRX = [[0, +1], [0, +1]]`.

### 3.2 Node Mapping, RIKS Interface & History Consistency (`V2-NODE-IDENTITY-01`, `V2-RIKS-INTERFACE-01`, `V2-COMMIT-ROLLBACK-01`, `UEL-HISTORY-TRIAL-01`)
- **Nodal identity (`V2-NODE-IDENTITY-01`):** `build_u5_node_mapping` takes ONLY vertices of `JTYPE=1,3` elements (excluding mechanical `RP 999999` and UMAT-only entities), preserves sparse IDs and distinct coincident slit-flank node labels, assigns sequential compact slots `slot = JELEM - INT(PROPS(8))` in `1..N_CAPACITY`, and cross-checks nodal coordinates `(COORDS(1,1), COORDS(2,1))` against `*INITIAL CONDITIONS` `SVARS(5:6)` and rejects any `lb < 0`, `ub > 1`, `lb > ub`, or `NaN` inside Fortran (`CALL XIT`) and Python (`InfeasibleBoundsError`).
- **RIKS & non-equilibrium call safety (`V2-RIKS-INTERFACE-01`):** Declares `RHS(MLVARX, NRHS)` and explicitly zeroes all `1..NRHS` columns (`RHS(:, 2) = 0.D0` identically in RIKS); sets `IS_MUTABLE = .FALSE.` on `KINC == 0` and `LFLAGS(3) not in {1, 5}` so output/initial-stiffness calls never mutate trial arrays; sets `ENERGY(1..8) = 0.D0` identically for `JTYPE=5`.
- **History trial-iteration fix (`UEL-HISTORY-TRIAL-01`):** In enabled constrained mode (`CONSTR_MODE = 1`), `JTYPE=2,4` set `SV_H_TRIAL = MAX(SV_H_COMMITTED, POS_M)` instead of accumulating `MAX(SV_H_TRIAL, POS_M)` across Newton iterates, discarding transient iterate overshoots cleanly. In disabled 6-property mode (`CONSTR_MODE = 0`), original `f42_mixed_uel.for` equations are preserved identically.
- **Commit gate & restart boundary:** `UEXTERNALDB(LOP=2)` verifies finiteness and admissibility (`d >= lb - 1e-5`, `d <= 1 + 1e-5`, `|Phi| <= 1e-4`) before updating `SV_NODE_LB_COMMITTED`, aborting with `CALL XIT` on violation (`no silent clipping`). Cross-process Abaqus `*RESTART` is unsupported and explicitly prohibited (`abq_restart_supported = False`).

---

## 4. Verification Results (`I1`–`I7`)

### 4.1 Stage I1 (Offline Python + Compiled Fortran Verification)
- **`pytest tests/unit/test_case3_package302_uel_v2_offline.py -v`:** `12/12` passed (`0.82s`) covering all 18 scenarios. Scaling sweep on `pen_c` verified `c = 1e-3 < diag(K_d)` fails to stabilize (`30` iters, `max_phi=9e-4`), whereas `c in [0.01, 0.1, 0.5, 1.0, 10.0, 100.0]` all converge in `4–6` iterations with `max|d - d_301| <= 1e-12`, `max|Phi| <= 1e-12`, and `stationarity <= 1e-12`.
- **Direct compiled `ifx` unit test (`FORTRAN_UNIT_PASS`):** Verified `NRHS=2` zero col 2 (`<= 1e-15`), `LFLAGS(3)=4` immutability (`<= 1e-15`), `JTYPE=5` FD tangent (`fd_err = 4.313e-10`), `CONSTR_MODE=1` `H_low = 0.0237260` vs `CONSTR_MODE=0` `H_spike = 2.37260`, and `LOP=1` cutback rollback (`rollbacks = 1`, exact restoration to `0.45`).

### 4.2 Stage I2 (Unconstrained Baseline Parity)
- Verbatim copy of Stage H1 `PK_C3_STAGE_H1_INC1_TRIAL1.inp` (`SHA-256` identical) executed with `f42_mixed_uel_v2.for` (`NPROPS=6`, `1` CPU serial).
- Measured maximum differences vs frozen `CE8D5EDC...` reference across all increments/nodes: **`U3 = 0.0`, `RF3 = 0.0`, `U1/U2 = 0.0`, `RF2 = 0.0`, `H_gp = 0.0`, `E_el = 0.0`, `E_fr = 0.0`** (`parity_pass = True` at `1e-10` tolerance; no `uel_u5_state_audit.csv` created).

### 4.3 Stage I3 (Constrained STATIC 9-Node Probe) & Root-Cause Finding on Step 2
- **Step 1 (`HOLD_001`, `u2 = 0.010 mm`):** **PASS.** `AL = [1, 2, 4]`, `AU = [9]`, `||r_d + lam||_inf = 2.591e-10 kN`, `max|Phi| = 0.0`, `max_all18_mech_res = 1.403e-08 kN`, `max|d - d_PDAS301| = 8.867e-09`.
- **Step 3 (`ADV_0065`, `u2 = 0.065 mm`):** **PASS.** Dynamically released Nodes `1` & `4` (`AL = [2]`), activated upper bound Node `7` (`AU = [7]`), and held equal bound `lb=ub=1.0` cleanly on Node `9` (`EQ = [9]`), with `||r_d + lam||_inf = 8.211e-09 kN`, `max|Phi| = 0.0`, `max_all18_mech_res = 9.317e-09 kN`, `max|d - d_PDAS301| = 2.027e-08`.
- **Step 2 (`ADV_0045`, `u2 = 0.045 mm`):** **FAIL (`stat = 3.201e-02 kN` vs `H_2 = 0.2559`).** Inspection of `.msg` proved Abaqus declared `"THE FORCE EQUILIBRIUM RESPONSE WAS LINEAR IN THIS INCREMENT"` and exited in **1 iteration**: because `PHASE` (`1..N_PHYS`) evaluates before `DISP` (`N_PHYS+1..2*N_PHYS`), Step 2 Iteration 1 saw Step 1 equilibrium (`RHS_phase = 0`, `dd = 0`), then `DISP` updated `SV_H_TRIAL = 0.2559` *after* `PHASE` had already returned `RHS_phase = 0`. Constraint admissibility remained exact (`min_slack_l = -4.44e-15`, `min_slack_u = 0.0`, `max|Phi| = 4.44e-16`), but staggered single-iteration Step 2 used stale `H_1`.

### 4.4 Stage I4 (Continuous RIKS Probe — Partial) & Stage I5 (Cutback Rollback)
- **Stage I4 (`45` increments completed):** Every single RIKS increment (`1..45`) passed strict KKT & admissibility (`max||r_d + lam||_inf = 9.385e-09 kN <= 1e-7`, `max|Phi| = 0.0`, `min_slack >= 0.0`). However, starting RIKS directly from `U3 = 0` with `LB_0 = 0.40` caused the initial `Delta_U3` jump (`~0.40`) to dominate the RIKS arc length while tight `*CONTROLS` (`R_alpha^n = 1e-6`, `I_0 = 4`) caused repeated staggered-bounce cutbacks at Inc 2 (`dt -> 4.65e-9`), stalling `LPF` at `0.004889 -> 0.005025` (`0` active-set transitions, `0` softening). **Actionable Stage J fix:** pre-equilibrate `d = LB_0` in a `Step 1 STATIC Hold` before launching `Step 2 *STATIC, RIKS`, and relax staggered-bounce controls to `R_alpha^n = 5e-6` with `I_0 = 8, I_R = 12`.
- **Stage I5 (`20` increments in Step 1, incomplete at `INC=20`, `time=0.331`):** Triggered **`5` genuine solver cutback increments** (`ATT = 2..4` in `.sta`: Inc 1, 2, 4, 13, 20) and **`9` verified `LOP1_ROLLBACK_BEFORE_RESTORE -> LOP1_RESTORED_FROM_COMMITTED` pairs** in `uel_commit_rollback_audit.csv`, discarding up to `16x` rejected trial `H` excursions (`1.3307e-3 -> 8.3168e-5`) cleanly with zero committed contamination (`max|r_d + lam| = 2.396e-06 kN` in single-iteration post-cutback Inc 4).

### 4.5 Stage I7 (Offline Energy Decomposition — `0` Solver Runs)
- Corrected the `0.071406 -> 0.109091` `C49_AUTH` narrative mismatch (`audit_case3_h3_energy_and_h4_c22.py`).
- Decomposed the `C50_B` `0.01197004 kN*mm` difference (`0.05625179 - 0.04428175`): `-5.165e-05 kN*mm` from 4-frame vs 13-increment trapezoidal `W_ext` + `+0.01202168 kN*mm` from nonlinear `(1 - D_avg)*psi_0*d(D_avg)` variation between sparse `*OUTPUT, FIELD, FREQUENCY=5` frames.
- Derived the exact `POS_M = 0.5*lambda*<tr(eps)>_+^2 + mu*(eps_11^2 + eps_22^2 + 2*eps_12^2)` expression (`NOT` a Miehe spectral split) and centroid derivative `-(2/m)*(1 - d_bar_e)*sum w_gp psi_0`. Energy gate remains **`OPEN`**.

### 4.6 Stage I6 (Conditional Case 3 Checkpoint — Not Executed)
- Per `I6 -> failure_rule`, `I6` was **not launched** because `I3` Step 2 and `I4` RIKS progression did not complete end-to-end and `5/5` DCs were consumed (`1` unused solve preserved). Offline check verified `PK_METHOD_C_CASE3_COARSE_JOB1.odb` (`C0`) has admissible `SDV14 in [3.0e-8, 0.996944]` (`0 > 1`) and `d_nodal in [0.0, 0.989293]` (`0 > 1`), making `C0 -> C1` the cleanest admissible Case 3 checkpoint once Stage J qualifies continuous RIKS softening.

---

## 5. Figures & Evidence Paths

- `results/figures/case3_defect_resolution/fig_case3_stage_i3_i4_constrained_kkt_and_riks.png`
- `results/figures/case3_defect_resolution/fig_case3_stage_i5_rollback_and_i7_energy.png`
- `results/validation/case3_stage_i1_offline_verification.json`
- `results/validation/case3_stage_i2_i3_probes.json`
- `results/validation/case3_stage_i4_i5_probes.json`
- `results/validation/case3_stage_i7_energy_decomposition.json`
- `results/validation/evidence_stage_i_package302/` (`i2_baseline_parity`, `i3_constrained_static`, `i4_continuous_riks`, `i5_cutback_rollback`)
