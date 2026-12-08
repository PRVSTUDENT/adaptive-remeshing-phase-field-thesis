# Method C Case 3 — Stage J Report: Package 303 Same-State Combined Constrained UEL (`f42_mixed_uel_v3.for`)

- **Authorization**: `HND-METHODC-CASE3-STAGEI-LOCAL-20261208-001` (`Stage J`, local Windows PC, `1` CPU serial, max `1` concurrent solver run, `0` HPC submissions, `0` SSH connections, `cumulative_pbs_submissions = 113` preserved).
- **Isolated Package**: `models/pandey_kumar_mode1/303_method_c_case3_uel_v3_r1/` (`f42_mixed_uel_v3.for` SHA-256 `D594E41B565FE189D196FF1B11BB6B58961A652EF43AB46B20133586C7B18018`).
- **Protected Sources Preserved Unchanged**:
  - Frozen UEL (`290_method_c_case3/f42_mixed_uel.for`): `CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6`
  - Capacity UEL (`f42_mixed_uel.for`): `D9C47D111111B97CDE433B655DEB588E44514C8396FE5B0791A0EC8260CD8114`
  - Shared GP Engine (`isoparametric_gp_transfer.py`): `6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1`
  - Historical Packages `171 R12`, `296..302`, and Cases `1/2/5`: unchanged.
- **Unit Convention (`V302-UNITS-01`)**: length/displacement `mm`, force `kN`, Young's modulus & stress `kN/mm^2` (`1 GPa = 1 kN/mm^2`), fracture toughness $G_c$ `kN/mm`, generalized phase residual/multiplier & energies per unit plane-strain thickness ($t = 1.0\text{ mm}$) `kN*mm` (`mJ`).

---

## 1. Execution & Budget Accounting (Exact Including Failed Preprocessing)

| Substage | Datachecks Used | Solves Used | Classification | Exact Abaqus CPU / Notes |
|---|---:|---:|---|---|
| **J0** Offline & Compiled Fortran | 0 | 0 | **PASS** | `ifx /O2 /fixed /check:bounds` FD max err `<= 8.58e-11`; negative `XIT` tests exit `42`; `6/6` Package 303 pytest pass |
| **J1** Constrained STATIC (`0.01 -> 0.045 -> 0.065 mm`) | 1 | 1 | **PASS** | DC CPU `0.40 s`, Solve CPU `0.20 s`; **all 3 steps pass** `<= 1.39e-9 kN*mm` (`I3` Step-2 stale-history defect resolved) |
| **J2** Pre-Equilibrated Continuous RIKS (`0.005 -> 0.0881 mm`) | 1 | 1 | **PASS** | DC CPU `0.30 s`, Solve CPU `0.80 s`; **33 continuous RIKS incs**, `0` cutbacks, `LPF: 0.141 -> 1.039`, `6` active-set transitions, softening `1.4576 -> 0.0017 kN` |
| **J3** Cutback & Rollback Probe | 1 (FAILED `pre.exe`) | 0 | **FAIL_DATACHECK_NO_RETRY** | DC CPU `0.30 s`; `pre.exe` fatal error `I_0=2 < 3` on `*CONTROLS, PARAMETERS=TIME INCREMENTATION`. Honored `J3_rollback_datachecks_max=1` & `automatic_retry=false` |
| **J4** Conditional C0 Donor Reproduction / C0->C1 | 0 | 0 | **NOT_EXECUTED** | Halted per `J4` prerequisite (`J0..J3` must pass) and `failure_rule`; archived C0 confirmed lacking authentic nodal `U3` (`SDV1`-reconstructed only) |
| **J5** Offline Energy & Doc Reconciliation | 0 | 0 | **PASS (Energy Gate OPEN)** | Dense `J2` 33-inc energy audit & variational mismatch derivation; Stage I2/I3 DC count reconciled (`3` I2+I3 DCs, `5/5` Stage I total) |
| **Stage J Total** | **3 / 4** | **2 / 4** | **PARTIAL_MAJOR_ADVANCE** | **1 DC and 2 solves preserved unspent**; `0` HPC submissions, `0` SSH connections |

---

## 2. Same-State Coupling Correction (`V302-COUPLING-01` .. `V302-AUDIT-02`)

Package 303 replaces the staggered layered `JTYPE=1..4` constrained mode with same-state combined elements **`JTYPE=11` (Q4, `12`-DOF `(u1, u2, d)`)** and **`JTYPE=13` (T3, `9`-DOF `(u1, u2, d)`)**, retaining the separate single-node **`JTYPE=5` (U5, `(d, lam)`)** complementarity element and preserving disabled baseline mode (`NPROPS=6`, `JTYPE=1..4`):

1. **Same-state evaluation**: Within each Newton iterate (`LFLAGS(3)=1`, `KINC>=1`), each combined element evaluates trial displacement strain $\boldsymbol{\varepsilon}(\mathbf{u})$, centroid mechanical degradation $g(\bar{d}) = (1-\bar{d})^2 + k$, positive driving energy $\psi_+(\boldsymbol{\varepsilon})$, non-accumulating trial history $H_{\text{trial}} = \max(H_{\text{committed}}, \psi_+(\boldsymbol{\varepsilon}))$, and exact 4-block tangent $\begin{bmatrix} K_{uu} & K_{ud} \\ K_{du} & K_{dd} \end{bmatrix}$ simultaneously (with active-history branch $K_{du}$ active strictly when $\psi_+ > H_{\text{committed}}$).
2. **Order-independent commit gate (`V302-COMMIT-01..03`)**: `SWEEP_SEQ` with element-wise visit marks (`SV_EL_SWEEP_MARK`, `SV_U5_SWEEP_MARK`) resets `SWEEP_R_D` and `SWEEP_PHI` cleanly at every new Newton iteration regardless of mixed Q4/T3/U5 element numbering. At `UEXTERNALDB(LOP=2)`, commitment aborts via `XIT` if any slot is unvisited, non-finite, infeasible, or violates $|\text{SWEEP\_R\_D}| > \text{tol}$ or $|\text{SWEEP\_PHI}| > \text{tol}$ (no silent clipping).
3. **Hardening fixes**: Nested `NPROPS>=7` bounds check (`V302-PROPS-01`), `IS_FINITE_DP` rejecting `NaN` and $\pm\infty$ (`V302-FINITE-01`), strict `IS_INIT_CALL` vs `IS_MUTABLE` (`LFLAGS(3)=1` only; `V302-NONMUTATING-01`), frozen `lb_cur` on failed increments (`V302-AUDIT-01`), strict non-defaulting energy CSV checks (`V302-AUDIT-02`), and authoritative RIKS `.sta`/`.msg` LPF parsing (`V302-RIKS-LPF-01`).

---

## 3. Numerical Verification Results

### 3.1 J0 Compiled Fortran & Offline Verification (`PASS`)
Compiled with `ifx /O2 /fixed /check:bounds` linked directly against `f42_mixed_uel_v3.for`:
- Full coupled FD tangent max errors (`eps = 1e-6`, prospective abs tol `1e-8`):
  - `JTYPE=11` (Q4 `12x12`): active $\text{tr}(\varepsilon)>0$: **`3.382e-11`**; active $\text{tr}(\varepsilon)<0$: **`6.158e-11`**; inactive $H$: **`8.577e-11`**.
  - `JTYPE=13` (T3 `9x9`): active $H$: **`4.952e-11`**; inactive $H$: **`5.975e-11`**.
- Trial history spike discarded (`2.766 -> 0.02766`, exact $100\times$ drop), `LFLAGS(3)=5` non-mutating check passed, `LOP=1` rollback restored committed `H` (`<= 1e-15`), `NPROPS=6` disabled check passed.
- Fail-closed negative runtime tests: `NEG_NAN` -> `XIT` (exit `42`), `NEG_INF` -> `XIT` (exit `42`), `NEG_STALE_H` -> `UEXTERNALDB(LOP=2)` rejected stale assembled residual (`max_rd = 2.9924e-5 kN*mm > 1e-7`, exit `42`).

### 3.2 J1 Constrained STATIC Reference Probe (`PASS`)
Exact same 9-node Q4/T3 patch, material, initial $H$, `LB = [0.85, 0.72, 0.10, 0.85, 0.55, 0.10, 0.20, 0.20, 0.20]`, and `0.01 -> 0.045 -> 0.065 mm` schedule as Stage I3 (all metrics converge within measured tolerance):

| Step | Target `u2` [mm] | Eq. Iters | `||r_d + lam||_inf` [kN*mm] (`<=1e-7`) | `|Phi|_inf` (`<=1e-7`) | `||R_u - RF||_18` [kN] (`<=1e-7`) | Feasibility (`<=1e-9`) | `||d - d_PDAS301||` (`<=1e-7`) | `||lam - lam_PDAS301||` (`<=1e-7`) | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 (`HOLD_001`) | 0.010 | 5 | `3.395e-10` | `0.0` | `2.525e-09` | `0.0` | `4.665e-09` | `4.262e-11` | **PASS** |
| 2 (`ADV_0045`) | 0.045 | 7 | `1.390e-09` (was `3.201e-2` in I3!) | `0.0` | `1.200e-09` | `0.0` | `3.737e-09` | `3.803e-11` | **PASS** |
| 3 (`ADV_0065`) | 0.065 | 5 | `8.857e-10` | `0.0` | `3.942e-10` | `0.0` | `2.396e-09` | `2.364e-11` | **PASS** |

### 3.3 J2 Pre-Equilibrated Continuous RIKS (`PASS`)
- **Step 1 (`HOLD_PRE_0005`)**: Equilibrated in `1` increment (`5` iters) at `u2 = 0.0050 mm`, `RF2 = 1.457608 kN`, `AL = 4, Free = 5`, `||r_d+lam|| = 3.23e-11 kN*mm`.
- **Step 2 (`RIKS_CONT_0085`, `*STATIC, RIKS`)**: **`33` continuous RIKS increments**, `0` cutbacks, `0.80 s` Abaqus CPU:
  - Authoritative LPF advanced continuously **`0.1411 -> 1.039`**; `u2` advanced **`0.0050 -> 0.0881 mm`** (resolving Stage I4's `LPF=0.005` stall).
  - Physical softening demonstrated: **`RF2: 1.4576 -> 0.00168 kN`** (`> 99.8%` load drop).
  - **`6` dynamic active-set transitions** (`AL: 4 -> 1`, `AU: 0 -> 1 -> 0`, `EQ (d=lb=1): 0 -> 3`, `Free: 5 -> 7 -> 6 -> 5`).
  - Across all `34` accepted increments: `max ||r_d + lam||_inf = 3.542e-9 kN*mm` (`<= 1e-7`), `max |Phi| = 0.0`, `max feasibility violation = 0.0`, `max free mechanical eq = 1.98e-9 kN`.

### 3.4 J3 Cutback & Rollback (`FAIL_DATACHECK_NO_RETRY`) & J4 (`NOT_EXECUTED`)
- `J3` failed `pre.exe` datacheck due to `I_0 = 2` (`<` Abaqus minimum `3`) on `*CONTROLS, PARAMETERS=TIME INCREMENTATION`. Per `automatic_retry=false` and `J3_rollback_datachecks_max=1`, execution halted cleanly without spending the `J3` solver allocation or `J4`. The script has been corrected to `3, 4, 4, 4, 4, 5, , 10` ready for next-stage authorization.
- Direct inspection of `D:\mc3_local\full_run\PK_METHOD_C_CASE3_COARSE_JOB1.odb/.inp` confirmed that no authentic nodal `U3` exists in the archived C0 run (`*NODE PRINT NSET=N_RP` only; ODB `U` has `('U1','U2')` only; checkpoint damage was SDV1-reconstructed). Under the conditional allocation rule, once `J3` rollback passes in the next stage, `C0` donor reproduction with unchanged reference physics and complete authentic nodal `U3` output is required before constrained `C0->C1`.

### 3.5 J5 Energy Consistency Audit (`OPEN`) & Reconciliations
- On the dense `33`-increment `J2` RIKS path with zero staggered lag (`stat <= 3.54e-9 kN*mm`):
  - Cumulative trapezoidal external work $W_{\text{ext}} = +0.011114\text{ kN*mm}$, $\Delta E_{\text{el}} = -0.003570\text{ kN*mm}$ ($R_{\text{mech}} = 0.014684\text{ kN*mm}$), $\Delta E_{\text{fr}} = +0.014873\text{ kN*mm}$.
  - Work-energy gap $W_{\text{ext}} - \Delta(E_{\text{el}} + E_{\text{fr}}) = -0.000189\text{ kN*mm}$ (**`-1.70%` of $W_{\text{ext}}$**).
  - Exact discrete variational derivative mismatch between centroid mechanical degradation $\partial\Psi_{\text{el}}/\partial d_a = -(2/m)(1-\bar{d})\sum_{gp} w_{gp}\psi_0$ and GP-wise phase driving $\sum_{gp} w_{gp} 2 H_{gp}(d-1)N_a$ is `1.700e-3 kN*mm` at terminal `J2`. This quantitatively isolates the residual gap to the preserved benchmark constitutive mismatch rather than staggered lag. The advancing energy gate remains **OPEN**.
- Stage I7 wording corrected (`unresolved_sparse_field_and_formulation_discrepancy_kNmm`), Stage H Inc 1 (`9.1934e-7 > 1e-7`) documented honestly, and Stage I2/I3 datacheck counts reconciled (`3` I2+I3 DCs including failed I3 Attempt 1; `5/5` total Stage I DCs, `4/5` solves).

---

## 4. Concise Defect-Resolution Matrix

| Defect / Gate | Status after Stage J |
|---|---|
| `V302-COUPLING-01` (stale-history coupled residual) | **RESOLVED_ON_PATCH** (`J1` all 3 steps `<=1.39e-9`, `J2` all 34 incs `<=3.54e-9`) |
| `V302-PROPS-01`, `FINITE-01`, `NONMUTATING-01`, `COMMIT-01..03`, `AUDIT-01..02`, `RIKS-LPF-01`, `UNITS-01` | **RESOLVED_AND_VERIFIED** (`J0` compiled `ifx /check:bounds` + pytest) |
| Continuous constrained RIKS softening & dynamic active sets (`J2`) | **PASS** (`33` incs, `LPF 0.141->1.039`, `6` transitions, `RF2 1.458->0.0017 kN`) |
| Cutback array-level rollback in Abaqus (`J3`) | **OPEN_DATACHECK_RETRY_REQUIRED** (`I_0=2->3` fixed in script; `0` solves spent) |
| Authentic admissible C0 donor (`J4` conditional) | **OPEN_DONOR_REPRODUCTION_REQUIRED** (archived C0 lacks authentic `U3`) |
| Constrained Case 3 `C0->C1` checkpoint | **NOT_EXECUTED** (awaits `J3` + authentic `C0` donor) |
| Advancing energy consistency | **OPEN** (`-1.70%` constitutive mismatch quantified on dense `J2`; separate variant deferred) |
| Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` | **OPEN** |
