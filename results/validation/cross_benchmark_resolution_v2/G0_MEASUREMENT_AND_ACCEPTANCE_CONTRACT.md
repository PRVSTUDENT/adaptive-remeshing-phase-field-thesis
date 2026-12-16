# Gate G0 R1 Measurement & Acceptance Contract (V3)

- **Target Operation**: `G0_EXP5_R1_HANGING_PATCH_Q1` (`PK_EXP5R1_PATCH_EQ_Q1.inp`, `6C47B65A...`)
- **Reconciles**: `G0-R1-AUDIT-01`, `G0-R1-AUDIT-02`, and `G0-R1-AUDIT-04` from `HND-C22R-G0EXP5R1-20261216-003` without relaxing any physical acceptance tolerance.

## 1. Stiffness References (Both Preserved Explicitly)
- **Historical Gauss-point-interpolated reference (`g0_patch_reference.json`, preserved unchanged)**: `0.24281210812125065 kN` (`±1%` band `[0.24038399, 0.24524023] kN`). Native `1429277` (`0.23779602 kN`) **FAILED** this historical band at `-2.066%` solely because `g0_patch_reference.py` integrated `g(d_gp)` at Gauss points instead of matching the UEL's element-centroid degradation operator.
- **UEL-consistent element-centroid reference (`g0_patch_uel_consistent_reference.json`)**: `0.23779601543562595 kN` (`±1%` band `[0.23541806, 0.24017398] kN`, tolerance unchanged at `±1%`, NEVER substituted with `±5%`). Matches `f42_mixed_uel` `JTYPE=2` (inherited unchanged from frozen `CE8D5EDC`).
- **Uncracked `d=0` counter-reference**: `0.4857441361603714 kN` (`+104.27%` above UEL-consistent degraded stiffness; discriminates Defect E).

## 2. Separated Native Output Channels
1. **`.dat` `*NODE PRINT, NSET=N_PHYS / U1, U2, U3`**: Authoritative native channel for nodal phase field `U3` (and 8-digit `U1, U2`) across all physical nodes.
2. **`.odb` `*NODE OUTPUT, NSET=N_PHYS / U`**: In 2D Abaqus (`COORDINATES=2`), stores 2D mechanical `(U1, U2)` in `float32` only (does NOT contain `U3`).
3. **`.odb` `UMAT` `SDV1`**: Element-mean damage `D_AVG = 0.25 * sum(U3_a)` replicated identically on all 4 dummy `CPE4` Gauss points (inherited from `CE8D5EDC` line 1511), NOT bilinear Gauss-point damage.
4. **Reconstructed bilinear GP phase field**: `d(xi_g, eta_g) = N(xi_g, eta_g) · U3_elem`, computed independently from nodal `U3` and kept strictly distinct from element-average `SDV1`.
5. **`.msg` double-precision commit telemetry & `cb_committed_state_v3.bin`**: `.msg` records double-precision `d_lb_viol` and `d_ub_viol` at EVERY accepted increment; `cb_committed_state_v3.bin` records exact 64-bit `DN_C`, `D_LB_N`, `D_UB_N`, `ACT_L`, `ACT_U`, `SV_H_COMMITTED`, and element energies at Step-1 commit.

## 3. MPC Precision Scope, Separate Residuals, and Genuine Incremental Energy Accounting
- **Hanging-node MPCs (`<= 1e-12`)**: Directly verified at `1e-12` ONLY where 64-bit values exist (`Step-1 U3` in `cb_committed_state_v3.bin`). For 8-digit `.dat` (`1PE14.7`) and `float32` `.odb` outputs, rigorous propagated print-rounding intervals `B_round` are evaluated as supporting consistency evidence while direct `1e-12` certification of those rounded outputs is explicitly classified as **`UNVERIFIED`**.
- **Separate residuals**: Lagged staggered mechanical residual (`<= 1e-7 kN` shared native; `1e-10 kN` Case 3 offline note preserved separately), post-commit coupled mechanical residual `||T_u^T K(d_1) u_1||_inf` reported explicitly alongside it, and constrained phase-field KKT stationarity (`<= 1e-6 kN*mm`).
- **Energy accounting (`<= 1e-7 kN*mm`)**: Fixed-stiffness elastic identity `|E_el - 0.5 RF2 u2|` is renamed and NEVER reported as work-energy balance. True incremental trapezoidal external work `dW_ext_trap(k) = 0.5*(RF2_{k-1}+RF2_k)*(u2_k - u2_{k-1})` is compared against `dE_el(k) + dE_frac(k)` with explicit accounting of staggered-commit elastic release `dE_el_commit_drop`; any increment exceeding `1e-7 kN*mm` is classified honestly without relaxing thresholds.
- **Unverified scope preserved**: `restart_parity = UNVERIFIED`; `repeated_multilevel_refinement = NOT_QUALIFIED`.
