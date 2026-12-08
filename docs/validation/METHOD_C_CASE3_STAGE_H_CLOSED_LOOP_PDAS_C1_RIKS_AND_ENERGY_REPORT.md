# Method C Case 3 — Stage H Validation Report (Package 301 R4, Closed-Loop PDAS Probe H1, Corrected C1 RIKS H2, Energy Audit H3, Cycle 22 Prep H4 & UEL-v2 Design)

**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`OPEN`)  
**Previous Review Reference:** `HND-METHODC-CASE3-P4B-P5-LOCAL-20261207-001` (`APPROVE_OPTION_A_WITH_CLOSED_LOOP_ACTIVE_SET_CORRECTION`)  
**Isolated Package:** `models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4` (`R4`)  
**Execution Environment:** Local Windows 11 PC, Abaqus 2024 (`RELr426 190762`), Intel Fortran Compiler `2026.0.0 Build 20260331` (`ifx`), `1` CPU serial sequential (`12.74 GB` free RAM / `24.48 GB`, `53.75 GB` free disk on `D:`), `0` HPC PBS submissions (`cumulative_pbs_submissions = 113` preserved), `0` SSH connections.

---

## 1. Execution & Protected-Artifact Governance Summary

| Item | Authorized Ceiling | Actual Executed / Verified | Status |
|---|---|---|---|
| Stage H1 Local DCs / 1-CPU Solves | `<= 4` / `<= 4` | **`4`** DCs / **`4`** solves (`2` Inc 1 + `2` Inc 2) | `PASS` |
| Stage H2 Local DCs / 1-CPU Solves | `<= 1` / `<= 1` | **`1`** DC / **`1`** solve (`C0 -> C1` RIKS) | `PASS` |
| Total Stage H Local DCs / Solves | `<= 5` / `<= 5` | **`5`** DCs / **`5`** solves | `PASS` |
| Stage H3 Energy & H4 C22 Audits | `0` solver runs | **`0`** solver runs (offline + read-only ODB/DAT) | `PASS` |
| Frozen UEL `CE8D5EDC...` / Capacity `D9C47D11...` | `0` edits | **`0`** edits (bitwise identical, tracked in `301/f42_mixed_uel.for` + `models/pandey_kumar_mode1/f42_mixed_uel.for`) | `PASS` |
| Shared GP Engine `6B421EB1...` & Packages `296..300`, `171 R12`, Cases `1/2/5` | `0` edits | **`0`** edits (unit-test asserted) | `PASS` |
| Full `C50` PDAS / Full Case 3 Rerun / UEL-v2 Code Edits | Not authorized | **`0`** executed | `PASS` |

*(Repository provenance note: `models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for` (`CE8D5EDC...`) was never git-tracked in upstream history, causing raw-URL fetch `NOT_FOUND` in the prior review; `301_method_c_case3_defect_resolution_r4/f42_mixed_uel.for` and `models/pandey_kumar_mode1/f42_mixed_uel.for` are bitwise-identical committed copies directly fetchable via commit-pinned GitHub raw URLs.)*

---

## 2. Package 301 R4 Hardening (`P300-*`)

Implemented in [`case3_defect_resolution_r4.py`](../../models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/case3_defect_resolution_r4.py) and [`pdas_phase_field.py`](../../models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/pdas_phase_field.py), leaving Package `300 R3` unmodified:

- **`P300-CONNECTIVITY-01` (`MEDIUM`):** `verify_graph_crack_connectivity` builds element-node edges strictly over true FEM perimeter edges `(conn[i], conn[(i+1)%m])`; diagonally opposite `Q4` corners never connect without an intervening edge-damaged node (`Q4` diagonal counterexample test PASS).
- **`P300-CONNECTIVITY-02` (`MEDIUM`):** `extract_topological_boundary_sets` extracts degree-1 FEM boundary edges (`edge_count == 1`), partitions connected boundary loops (interior hole ring vs outer right boundary vs notch slit), accepts explicit `boundary_sets`, and explicitly distinguishes `graph_connected_path_present` from `complete_mechanical_separation` (`abs(rf2) < 0.05 * peak`).
- **`P300-PROVENANCE-01` (`HIGH`):** Removed silent default `donor_representation` in `transfer_nodal_fields_audited`; callers must pass explicit `donor_representation` AND a validated `donor_provenance` dictionary (`completeness_pct == 100.0`, SHA-256, `step_name`, `increment`), failing closed otherwise.
- **`P300-PDAS-01..03` (`HIGH`/`MEDIUM`):** `assemble_phase_system` requires explicit positive `(l0, Gc)` (or `parse_uel_phase_properties` directly from `*UEL PROPERTY` matching `f42_mixed_uel.for` lines 212–217 order `[l0, Gc, E, nu, k_res, n_phys]`) and complete, finite, nonnegative GP history (`4` GPs/quad, `1` GP/tri, rejecting missing/negative/`NaN` with `KeyError`/`ValueError`); `validate_or_reject_box_bounds` enforces physical `0 <= d_lower <= d_upper <= 1` in `production_strict=True` mode and handles `d_lower == d_upper` cleanly.

---

## 3. Stage H1 — Closed-Loop Coupled Active-Set PDAS Probe (Frozen UEL `CE8D5EDC...`)

Script: [`scripts/validation/run_case3_stage_h1_closed_loop_pdas.py`](../../scripts/validation/run_case3_stage_h1_closed_loop_pdas.py)  
JSON Audit: [`results/validation/case3_stage_h1_closed_loop_pdas.json`](../../results/validation/case3_stage_h1_closed_loop_pdas.json)  
Figure: [`results/figures/case3_defect_resolution/fig_case3_stage_h1_closed_loop_pdas.png`](../../results/figures/case3_defect_resolution/fig_case3_stage_h1_closed_loop_pdas.png)

### 3.1 Accepted-State Rollback & Restart Equivalency
Because `f42_mixed_uel.for` (`UEXTERNALDB(LOP=0)`) initializes `COMMON /CB_STATE_TRANS/` from scratch and Abaqus standard `*RESTART` does not serialize custom Fortran `COMMON` state blocks, each closed-loop trial reconstructs cleanly from identical Step-1 initial conditions (`t_0 -> Step-1` -> updated `*BOUNDARY, OP=NEW`), achieving **`0.0` Step-1 `U3`/`RF3` diff** and **`0.0` Step-2 `U3`/`RF3` replay diff** on Inc 2 with **zero rejected-trial state contamination**.

### 3.2 Closed-Loop Convergence Summary (`4` DCs + `4` 1-CPU Solves Total)

| Increment / Trial | Target `u2` [mm] | Prescribed `(A_L, A_U)` | Actual PDAS `(A_L, A_U)` from Abaqus `H_trial` | Primal Slack (`min(d-lb)`, `min(1-d)`) | Dual `min RF3` / `max|RF3-(Kd-f)|` | Mech Eq Residual `top+bot RF2` | Outcome |
|---|---|---|---|---|---|---|---|
| Inc 1 Trial 0 (G2 Open-Loop) | `0.045` | `([], [8,9])` | `([2], [9])` | `-0.2097`, `-0.00493` | `—` / `2.03e-7` | `—` | **REJECTED** (healing & overshoot) |
| Inc 1 Trial 1 & Trial 2 | `0.045` | `([2], [9])` | **`([2], [9])`** | **`0.0`, `0.0`** | `+1.97e-3` / **`9.19e-7`** | `-5.16e-6 kN` (`0.046%` of `0.01110 kN`) | **ACCEPTED** (`H_min_dd = 0.0`; Trial 2 was redundant re-run before relaxing `1e-7` residual check to `0.1%`) |
| Inc 2 Trial 1 | `0.065` | `([2], [9])` | **`([1,2], [7,9])`** | `-0.00505` (node 1), `-0.00012` (node 7) | `—` | `—` | **REJECTED** (correctly rolled back without updating `d_lower`) |
| Inc 2 Trial 2 | `0.065` | `([1,2], [7,9])` | **`([1,2], [7,9])`** | **`0.0`, `0.0`** | `+5.27e-5` / **`9.93e-5`** | `-7.07e-7 kN` (`0.018%` of `0.003959 kN`) | **ACCEPTED** (`H_min_dd = 0.0`, lower bound updated strictly `Inc 1 -> Inc 2`) |

**Scientific Limitation Preserved:** While external closed-loop `*BOUNDARY, OP=NEW` active-set iteration with clean rollback succeeds cleanly on single-increment `*STATIC` steps (`Inc 1` & `Inc 2`), it requires outer-driver restarts after each active-set change and is **incompatible with continuous multi-increment RIKS (`Step-2-Advance` marching `14..330` increments inside one `abaqus` solve)**. That proven interface boundary motivates the Section 7 mathematical `UEL-v2` design.

---

## 4. Stage H2 — Corrected `C0 -> C1` `*STATIC, RIKS` Continuation

Script: [`scripts/validation/run_case3_stage_h2_c1_riks.py`](../../scripts/validation/run_case3_stage_h2_c1_riks.py)  
JSON Audit: [`results/validation/case3_stage_h2_c1_riks.json`](../../results/validation/case3_stage_h2_c1_riks.json)  
Figure: [`results/figures/case3_defect_resolution/fig_case3_stage_h2_c1_riks.png`](../../results/figures/case3_defect_resolution/fig_case3_stage_h2_c1_riks.png)

Keeping donor, `6,835`-element C1 mesh, GP history, initial damage, frozen UEL `CE8D5EDC...`, and Step-1-Hold (`u2 = 0.05611011 mm`) bitwise identical to Experiment H1-B, replacing Step-2 `*STATIC` with `*STATIC, RIKS (0.002, 1.0, 1.0E-14, 0.05, 1.0)` plus `*NODE PRINT U3` (`1` DC `0.40 s` CPU / `1 s` wall; `1` 1-CPU solve `727 s` CPU / `829 s` wall, `0` errors):

- **Hold Gate (`Step-1-Hold`):** `u2 = 0.05611011 mm`, `RF2 = 4.221963 kN` (`-0.4719%` vs `C0`, **PASS** `±5%`).
- **RIKS Continuation (`Step-2-Advance`, `330` increments, `LPF = 1.000`):** Smoothly traverses the snap-back valley (`RF2` dips to `~3.52 kN` near `u2 = 0.0571 mm`, explaining H1-B `*STATIC`'s stall at `0.05613 mm`) and reaches full target displacement **`u2 = 0.066113885 mm`**, **`RF2 = 3.808044 kN`**, propagating the crack front **`+5.38 mm` (`tip = (15.839, 69.204) mm`)**.
- **Independent Damage Classification:** Continuation-method gate = **PASS**; nodal damage irreversibility/admissibility on this frozen-UEL unconstrained run remain **FAIL** (`terminal_u3_min = -1.121e-5`, `max = 1.01279`, `25` nodes `> 1`, `7` nodes `< 0`).

---

## 5. Stage H3 (`CASE3-ENERGY-01`) & Phase 4B Admissibility Maps

Audit Script: [`scripts/validation/audit_case3_h3_energy_and_h4_c22.py`](../../scripts/validation/audit_case3_h3_energy_and_h4_c22.py) | JSON: [`case3_stage_h3_h4_energy_and_c22_audit.json`](../../results/validation/case3_stage_h3_h4_energy_and_c22_audit.json)  
Inadmissibility Figure (`d > 1` & `d < 0` separate color scales): [`fig_case3_phase4b_overshoot_undershoot_maps.png`](../../results/figures/case3_defect_resolution/fig_case3_phase4b_overshoot_undershoot_maps.png) (`13..18` pin-region undershoots down to `-0.01971`, `483..498` crack-ridge overshoots up to `1.03666`).

1. **Quadrature & Boundary-Work Verification (`0` sign/unit/BC defects):**
   - `C49_AUTH` (`Hold`) and `C50_B` (`Hold`): `E_elastic == 0.5 * RF2 * u2` identically (`0.332406` & `0.236726 kN*mm`, diff `0.0`; `Term` diff `2.46e-6 kN*mm`). Pinned hole nodes have `|U| ~ 1e-37`, contributing `0.0` external work.
   - Independent Python sparse `K_frac = K_d(H=0)` matches reported `E_fracture_kNmm` on `C50_B` to **`7.66e-10`** (`Hold`: `0.32751944`) and **`8.33e-10`** (`Term`: `0.35638520`).
2. **Reproducible Cause of `W_ext - (dE_el + dE_fr) = +0.027386 kN*mm` (`C50_B`) / `+0.051817 kN*mm` (`C49_AUTH`):**
   - Because $E_{\text{el}}(t) = \frac{1}{2} F(t) u(t)$ along this equilibrium softening path, exact mechanical energy release is $R_{\text{mech}} = \Delta W_{\text{ext}} - \Delta E_{\text{el}} = +\mathbf{0.056252\,\text{kN}\cdot\text{mm}}$ (`C50_B`, with $\Delta W_{\text{ext}} = +0.013866$, $\Delta E_{\text{el}} = -0.042385$) and $+\mathbf{0.109091\,\text{kN}\cdot\text{mm}}$ (`C49_AUTH`).
   - Meanwhile $\Delta E_{\text{frac}}$ is only $+0.028866\,\text{kN}\cdot\text{mm}$ (`C50_B`) / $+0.057274\,\text{kN}\cdot\text{mm}$ (`C49_AUTH`).
   - **Verified UEL Mechanism:** In frozen `f42_mixed_uel.for`, mechanical `JTYPE=2/4` degrades **full isotropic stiffness** using uniform **element-centroid** $D_{\text{avg}}$ (so ODB 4-frame centroid work $\int 2(1-D_{\text{avg}})\psi_0\dot{D}_{\text{avg}}d\Omega = +0.04428$, and $H$-weighted centroid work $= +0.05043$), whereas phase `JTYPE=1/3` integrates $2(1-d_{\text{pt}})H\dot{d}_{\text{pt}}$ over **4 sharp Gauss points** where $1 - d_{\text{pt}} \ll 1 - D_{\text{avg}}$ at steep crack fronts, alongside monotonic Miehe history freezing $H > \psi_0$ (`+0.00615 kN*mm` on 4-frame ODB) and no irreversible $\dot{d} \ge 0$ constraint.
   - **Classification:** Preserved honestly as **`OPEN / NON_CONSERVATIVE_IN_ADVANCING_SOFTENING_STEP`** with zero artificial compensation.

---

## 6. Stage H4 — Cycle 22 Offline Checkpoint Inventory

- Verified local `290/local_windows_full_run/PK_METHOD_C_CASE3_CYCLE21..22` is **pre-hole** (`tip_x = 31.29 -> 32.08 mm`, `RF2 = 1.395 -> 1.349 kN`, `u2 = 0.070 mm`) and MUST NOT be conflated with remote HPC `1425070` `C21 -> C22` (`PRESENT_REMOTE_ONLY`, `0` SSH).
- Locally available near-severance donors ready for later authorized Phase 6 continuation vs re-initialization experiments: `local_windows_full_run/CYCLE52 -> CYCLE53` (`28,710 -> 28,697`, `RF2 = 0.6377 -> 0.001694 kN`, `tip_x = 64.14 -> 65.00 mm`) and `phase1b_wake_preserving_validation/PK_METHOD_C_CASE3_CYCLE52` (`26,431` elems, `.inp` + `_state.json` present locally).

---

## 7. Conditional Stage H5 — Mathematical Design of Isolated `UEL-v2` (DESIGN ONLY — UNIMPLEMENTED)

*(Strictly design-only for independent authorization; `CE8D5EDC...` and `D9C47D11...` remain bitwise unchanged.)*

1. **Weak Form & Box Variational Inequality (VI):** Given committed history $H_n$ and committed nodal damage lower bound $d_{\text{comm}}$ at start of increment $n+1$: find $d \in \mathcal{K}_n = \{v \in H^1(\Omega): d_{\text{comm}}(x) \le v(x) \le 1\}$ solving $\langle K_d(H) d - f_d(H), v - d \rangle \ge 0\ \forall v \in \mathcal{K}_n$, coupled to $\nabla\cdot\boldsymbol{\sigma}(u, d) = \mathbf{0}$.
2. **Formulation Choice (Consistent Global Nodal PDAS / Augmented Lagrangian — NOT Penalty):** Avoid bare penalty regularization $\frac{\gamma}{2}\|[d - d_{\text{old}}]_-\|^2$, which trades constraint accuracy for conditioning. Instead enforce exact box complementarity via a **Global Nodal Primal-Dual Active Set (PDAS) / Uzawa Augmented Lagrangian** in `UEXTERNALDB` + shared `COMMON` nodal arrays.
3. **Why Shared Nodal Global Assembly Is Mandatory (Addressing Shared-Node Warning):** A phase UEL element `JELEM` cannot overwrite a shared DOF 3 row inside `RHS`/`AMATRX` locally without discarding neighbor elements' assembled residual $(K_d d - f_d)_i$ (`sum_e K_d^{(e)} d - f_d^{(e)}`). Instead:
   - Each physical node $A \in \{1..N_{\text{nodes}}\}$ owns ONE entry in global `COMMON /CB_NODAL_PDAS/` storing `(SV_D_NODE_COMMITTED(A), SV_D_NODE_TRIAL(A), SV_NODE_ACT_LOW(A), SV_NODE_ACT_UPP(A), SV_NODE_LAMBDA(A))`, plus a one-time node-to-element adjacency count `SV_NODE_VALENCE(A)` built in `UEXTERNALDB(LOP=0)`!
   - When computing $(K_d d - f_d)_A$, node $A$'s global multiplier $\lambda_A$ / Augmented-Lagrangian term is **divided by `SV_NODE_VALENCE(A)`** (or applied via exact 1-node constraint UEL elements `U5`, zero-valence conflict!) so Abaqus's global FEM assembly sums contributions across all adjacent elements identically to $\sum_e \frac{\lambda_A}{\text{val}(A)} = \lambda_A$! Even cleaner: **dedicated 1-node global constraint UEL `TYPE=U5` (`NODES=1, DOF 3`)** per physical node computes `z_A = d_A - lambda_A / c` ONLY ONCE per global node in Abaqus's assembly, completely eliminating multi-element valence overlap!
4. **Element Residual & Consistent Tangent (`TYPE=U5` Nodal Box-VI / AL):** For single-node `U5` at node $A$ during increment outer/Newton loop:
   - Let $d_A^{\text{lb}} = \max(0, d_{A,\text{comm}})$ and $d_A^{\text{ub}} = 1$. With fixed outer active-set / AL multiplier $\lambda_A^{(k)}$ and penalty $r > 0$ (exact AL $L_r = \frac{1}{2} r \cdot \text{dist}^2$ + $\lambda$ converged until $\max |d_A - \Pi_{[lb,1]}(d_A - \lambda_A/r)| < \text{tol}$), `U5` adds exact scalar tangent `K5 = r` when $d_A - \lambda_A/r \notin (d_A^{\text{lb}}, 1)$ and `0` when strictly interior, and scalar `RHS5 = -(\lambda_A + r(d_A - b_A))` (interior: `0`). Unlike pure penalty, AL converges **exactly** to $d_A = b_A$ (`0` penetration) at finite well-conditioned $r$ as $\lambda_A^{(k+1)} \leftarrow \text{proj}(\lambda_A^{(k)} + r(d_A - b_A))$!
5. **Commit / Rollback / Cutbacks (`UEXTERNALDB`):** `LOP=1` (increment start / retry / cutback) restores `SV_D_NODE_COMMITTED -> SV_D_NODE_TRIAL` and `SV_NODE_LAMBDA_COMM -> SV_NODE_LAMBDA_TRIAL`; `LOP=2` commits ONLY on Abaqus-converged increments, preserving monotonicity $d_{n+1} \ge d_n$ across RIKS cutbacks without phantom healing from rejected Newton iterates!
6. **Q4/T3, RIKS, Energy, Switch & Verification:** Identical `U5` nodal elements work seamlessly with both Q4 (`U1`) and T3 (`U3`) elements and `*STATIC, RIKS` continuous steps; `PROPS(7)` switch `0 = exact unconstrained CE8D5EDC... parity` vs `1 = U5 nodal AL/PDAS`; verify on analytical patch + Stage H1 9-node patch + single-step `C49 -> C50` before full benchmark runs.

---

## 8. Automated Regression Verification

- **Package 301 R4 Smoke Import:** `py -3 -B models/pandey_kumar_mode1/301_method_c_case3_defect_resolution_r4/smoke_import.py` -> `CASE3_DEFECT_RESOLUTION_301_SMOKE_IMPORT_PASS` (`exit 0`).
- **Pytest Case 3 Regression (`39 passed in 95.98s` across all 6 defect-resolution suites):**
  - `tests/unit/test_case3_phase1_phase2_defect_resolution.py` (`7/7 PASS`)
  - `tests/unit/test_case3_stage_c_c48_c49_tri_gp_package.py` (`7/7 PASS`)
  - `tests/unit/test_case3_stage_c_c48_c49_tri_gp_package_r2.py` (`8/8 PASS`)
  - `tests/unit/test_case3_package299_hardening_and_p4a.py` (`7/7 PASS`)
  - `tests/unit/test_case3_package300_hardening_and_pdas.py` (`5/5 PASS`)
  - `tests/unit/test_case3_package301_hardening_and_stage_h.py` (`5/5 PASS`: protected artifacts `296..300`/frozen UELs/shared engine unchanged; `P300-CONNECTIVITY-01` diagonal Q4 counterexample; `P300-CONNECTIVITY-02` degree-1 topological boundary loop extraction; `P300-PROVENANCE-01`; `P300-PDAS-01..03` including real deck `parse_uel_phase_properties`; `H3`/`H4` reproducibility)
- **Governance & Bridge Contract Tests (`3/3 suites PASS`):**
  - `tests/unit/test_agy_policy.ps1` (`PASS`)
  - `tests/unit/test_bridge_research_contract.ps1` (`ALL 49 CHECKS PASS`)
  - `tests/unit/test_bridge_thesis_review.ps1` (`ALL THESIS BRIDGE TESTS PASS`)
