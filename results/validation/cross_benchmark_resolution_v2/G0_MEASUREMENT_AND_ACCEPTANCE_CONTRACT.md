# `G0 R1` (`PK_EXP5R1_PATCH_EQ_Q1`) Physical Measurement & Acceptance Contract (`V2`)

1. **Abaqus Phase-Field DOF-3 Output Mapping (Empirically Corrected via `1429252.mmaster02`)**:
   - The deck activates nodal DOF 3 (`*USER ELEMENT ... / 3`) for phase field `d` on physical nodes `N_PHYS` (`1..18`) while `N_RP (999999)` owns mechanical DOF `2` only (via top `*EQUATION` ties).
   - Native Abaqus 2023 datacheck `1429252.mmaster02` empirically proved that `*NODE PRINT ... UR3` triggers `***WARNING: OUTPUT REQUEST UR3 IS NOT VALID SINCE IT REQUESTS OUTPUT AT A DOF THAT IS NOT ACTIVE`, confirming that active `*USER ELEMENT` DOF `3` maps to **`U3`** (translational DOF 3), not rotational `UR3`.
   - `PK_EXP5R1_PATCH_EQ_Q1.inp` (`6C47B65A...`) uses `*NODE OUTPUT, NSET=N_PHYS / U` and `*NODE PRINT, FREQ=1, NSET=N_PHYS / U1, U2, U3` and omits the unused `N_RP, 1, 1, 0.0` BC while keeping mesh, `*EQUATION`, material, `*INITIAL CONDITIONS`, and loading 100% identical.
   - Stage-1 datacheck verifies input syntax (zero `UR3`/inactive-BC warnings) and `A6-EXP_V1` obstacle authentication; Stage-2 harvest MUST independently extract and verify all 18 `N_PHYS` nodal `U3` values and 40 GP `SDV1` values (comparing nodal `U3` and GP `SDV1` via bilinear Q4 shape-function interpolation `N(xi_g, eta_g) * U3_elem`, without presuming equality to arithmetic GP averages).

2. **Test Scope Distinction & First Accepted Increment**:
   - **Step-1 KINC=1 Prescribed-Damage Stiffness Check**: Selects the accepted Step-1 increment with `N_RP U2 == 0.0020 mm` (`|U2 - 0.002| <= 1e-9`) and checks `RF2` against `g0_patch_reference.json` (`0.24281211 kN`, `±1%` band `[0.24038399, 0.24524023] kN`), vs uncracked Defect-E `0.48574414 kN` (`+100.05%` higher).
   - **Step-2 RIKS Coupled Forward Continuation**: Tests coupled mechanical/phase evolution independently of Step-1 linear reference.
   - **Restart Classification**: `*RESTART, WRITE, FREQUENCY=1` provides restart files; actual restart parity remains `UNVERIFIED` until a dedicated uninterrupted-vs-restarted parity run executes.

3. **Independent Audits & Preserved Tolerances**:
   - **6 Hanging-Node `*EQUATION`s**: Verify `|phi_mid - 0.5*(phi_a + phi_b)| <= 1e-12` on nodes `12` (`4,5`) and `17` (`5,6`) across DOFs `1, 2, 3`.
   - **Bounds & Irreversibility**: Verify `-1e-7 <= d <= 1+1e-7`, `d - D_LB_N >= -1e-7`, and `min(d_k - d_{k-1}) >= -1e-7` over all accepted increments.
   - **Residuals**: Report mechanical (`1e-7 kN` shared native gate; distinct from `1e-10 kN` Case 3 offline solver reference), constrained phase stationarity (`<= 1e-6 kN*mm`), and energy balance (`<= 1e-7 kN*mm`) separately.
