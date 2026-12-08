# Method C Case 3 — Package 309 Hardened HPC Pipeline Integration & Corrected Scientific Audits

**Date:** 2026-12-08  
**Master Goal:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)  
**Execution Status:** `WAITING_FOR_AUTHORIZED_ABAQUS_ACCESS` (`0` local Abaqus runs, `0` HPC PBS submissions, `0` HPC SSH connections; cumulative PBS count `113` preserved)  
**Offline Research Status:** `CONTINUE`  
**Preserved Frozen Stage N Baseline:** Commit `199a50dec8f4a599f8f7ae08b25d459796d3cc6d` (`307_method_c_case3_stage_n_full_scale/`, `run_case3_stage_n1_c0_constr.py`, `run_case3_stage_n2_c1_constr.py`, `test_case3_package307_stage_n_offline.py` — bitwise untouched), Package 308 (`308_method_c_case3_stage_n_hpc_ready/` — bitwise untouched), Package 304 UEL `DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E`, and `MA_AdaptiveRemeshing_Report_2026/` (bitwise untouched).

---

## 1. Closure of All Package 308 HPC Blocking Findings (`P308-HPC-*`) in Isolated Package 309

All fixes are implemented purely in the isolated Package 309 directory [`models/pandey_kumar_mode1/309_method_c_case3_stage_n_hpc_hardened/`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/309_method_c_case3_stage_n_hpc_hardened/stage_n_hpc_pipeline.py) built by [`scripts/validation/build_case3_stage_n_hpc_package309.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/build_case3_stage_n_hpc_package309.py), with manifest `PACKAGE_MANIFEST.json` SHA-256 `91E64703370056D73945B909CB77766AC19B62ABB84929D56F1D68176BD5E65D` and authorization manifest SHA-256 `835C7776768213A0A9D3F32A3F59E9BFA308DC6EEEFB4EACCEBBC610D7D45918`:

1. **`P308-HPC-FRESHNESS-01` & `P308-HPC-ISOLATION-01`**: Removed `rm -f` reuse completely. `prepare_immutable_attempt_dir` requires an unused per-attempt directory, rejects pre-existing `.lck`/`.dat`/`.msg`/`.sta`/`.fil`/`.odb`/`.csv` files, and enforces once-only step reservations (`N1_DC`, `N1_SOLVE`, `N2_DC`, `N2_SOLVE`) in `hpc_stage_n_once_only_ledger.json` (`automatic_retry=False`). `collect_and_promote_fresh_solver_csvs` enforces `mtime >= launch_epoch` and exact equality between extracted CSV accepted increment counts and `.sta` accepted increment counts.
2. **`P308-HPC-DATACHECK-01`, `DATACHECK-02`, `PROVENANCE-01`, `LICENSE-01`**: `verify_hpc_datacheck_strict_v2` replaces abbreviated synthetic tests with strict Abaqus 2023 DAT+MSG verification calibrated against authentic cluster `.dat`/`.msg` files (`ANALYSIS DATACHECK COMPLETE`, zero `***ERROR`, zero positive error counts, exact `Abaqus JOB <dc_job> COMPLETED`, corroborating TU Bergakademie Freiberg institutional license attribution with fail-closed rejection of `Team-SolidSQUAD` and unverified localhost `9999` FlexNet tokens). `verify_datacheck_receipt_for_solve` binds each solve to the exact datacheck receipt JSON (`manifest_sha256`, `inp_sha256`, `uel_sha256`, `solver_process_exited=True`).
3. **`P308-HPC-WATCHDOG-01`**: `monitor_hpc_command_with_accepted_increment_watchdog` tracks accepted integer attempt increments only in `.sta` (ignoring `U` cutbacks), kills the full process tree on `2h` accepted-increment stall or `8h` wall limit, and fails closed if any watchdog termination occurs.
4. **`P308-HPC-DONOR-01` & `TRANSFER-01`**: `verify_n1_donor_acceptance_complete_v2` enforces `N1_AUDIT_SUMMARY.json` terminal donor hash, `.npz` exact shape `(4813,)/(4812,)/(18297,)` & finiteness, `exact_raw_0_1` (`0 <= d <= 1`), `max_d >= 0.5`, `H >= 0`, `terminal_u2_mm == 0.0575` (`tol=1e-4`), and zero exhausted `max_inc`. `verify_n2_transfer_manifest_strict` enforces causal F1852 (`uses_future_frames=False`, `historical_K2_donor_allowed=False`), genuine `mesh_changed=True` (`min_detj > 0`), `receiver_lb_exact_0_1`, common-point irreversibility, and N2 deck SHA-256 identity.
5. **`P308-HPC-INTEGRATION-01`**: `execute_n1_to_n2_control_flow` provides one cohesive cross-platform Python entrypoint wiring `PACKAGE_PROVENANCE -> N1_DATACHECK_RECEIPT -> FRESH_CSV_PROMOTION -> N1_DONOR_GATE -> N2_TRANSFER_MANIFEST -> N2_DATACHECK_RECEIPT`.
6. **`P308-HPC-NOTIFY-01`**: Explicit runtime field `telegram_notification_contract = "UNRESOLVED"` is preserved across all manifests and reports until compute-node outbound connectivity is verified live on HPC.

---

## 2. Corrected Investigation A (`CASE3-ENERGY-01` — `OPEN`, 34 J2 `.dat` Snapshots)

Re-auditing **all 34 authentic nodal snapshots** (`U1`, `U2`, `U3=d`, `UR1=lam`, `RF1`, `RF2`) from [`PK_C3_STAGE_J2_PRE_EQ_RIKS_dat.txt`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_j_package303/j2_pre_eq_riks/PK_C3_STAGE_J2_PRE_EQ_RIKS_dat.txt) on the **9-node, 6-element (`2 Q4 + 4 T3`) verification patch** against [`PK_C3_STAGE_J2_PRE_EQ_RIKS_uel_energy_balance.csv`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/evidence_stage_j_package303/j2_pre_eq_riks/PK_C3_STAGE_J2_PRE_EQ_RIKS_uel_energy_balance.csv) (source script [`case3_pkg309_corrected_science_audits.py`](file:///D:/Master%20thesis/Adaptive%20remeshing/scripts/validation/case3_pkg309_corrected_science_audits.py), outputs in [`case3_pkg309_corrected_science_audits.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_pkg309_corrected_science_audits.json)):

- **Independent UEL Energy Parity (`E_el`, `E_fr`)**: Max absolute difference across all 34 increments is **`1.2259e-10` kN·mm** (`E_el`) and **`4.5496e-10` kN·mm** (`E_fr`).
- **Signed Cancellation vs. Accumulated Absolute Residual on 9-Node Patch**:
  - **Inc. 1 sharp jump:** `+0.3994 mJ` (`+4.28%` of Inc-1 `W_ext`, `+3.51%` of `R_mech`).
  - **Dense tail Incs 2–33:** `-0.5887 mJ` (`-33.22%` of tail `W_ext = 1.7722 mJ`, `-17.78%` of tail `R_mech = 3.3102 mJ`), max single-increment `|gap| = 0.0268 mJ`.
  - **Full Step 2 (Incs 1–33):** Signed net `-0.1893 mJ` (`-1.70%` of `W_ext`) masks an accumulated absolute incremental residual of **`0.9881 mJ`** (`8.89%` of `W_ext`).
- **Midpoint Field-Isolated Terms on Dense Tail Incs 2–33 (exact sum = `-0.5887 mJ`)**:
  - `M1` (element centroid $\bar{d}_e$ vs. 4-GP $d_g$ with total $\psi_0$): **`-0.3859 mJ`** (65.6% of tail gap);
  - `M2` (tensile trace split $\psi_+ - \psi_0$): **`~0.0000 mJ`** (pure Mode-I tension, $\mathrm{tr}\,\boldsymbol{\varepsilon} > 0$);
  - `M3a` (exact history irreversibility freeze $H_{\mathrm{end}} - \psi_{+,\mathrm{end}}$): **`-0.2089 mJ`** (35.5% of tail gap);
  - `M3b` (Backward-Euler endpoint lag $\psi_{+,\mathrm{end}} - \psi_{+,\mathrm{mid}}$): **`-0.1979 mJ`**;
  - `M4` (multiplier work $\bar{\boldsymbol{\lambda}}\cdot\Delta\mathbf{d}$): **`~0.0000 mJ`** in Incs 2–33 (`-0.1749 mJ` in Inc. 1);
  - `M5` (finite-increment quadratic/step remainder): **`+0.2040 mJ`** (nearly cancels `M3b`).
- **Full-Specimen Staggered Runs (22,850 elements)**: `C49_AUTH` (`+51.82 mJ`, `263.55%` of `W_ext`, `47.50%` of `R_mech`, max single inc `5.27 mJ`) and `C50_B` (`+27.39 mJ`, `197.50%` of `W_ext`, `48.68%` of `R_mech`, max single inc `2.75 mJ`) report **measured total work-energy residuals**; individual staggered lag vs. centroid/GP/history mechanisms were not separately isolated without trial history snapshots. See [`fig_case3_pkg309_energy_variational_decomposition_r2.png`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_pkg309_energy_variational_decomposition_r2.png).

---

## 3. Corrected Investigation B (Cycle-22 Forensic Classification & Avoided Continuation Cost)

- **Preserved Validation Classification (`B-C22-01`)**: Cycle 22 in job `1425070` (`C21 -> C22`, `0.457378 -> 0.036443 kN`, `-92.0322%` hold drop, terminal `0.001665 kN`) is explicitly classified as `HISTORICAL_FAILED_FORCE_CONTINUITY_GATE_WITH_APPARENT_SEVERANCE_NOT_CERTIFIED_COMPLETION`.
- **Evidence Boundary (`B-C22-02`)**: Metrics JSONs and v2 ODB audits are `DIRECTLY_VERIFIED_FROM_COMMITTED_REPO_JSON`, whereas raw C21–C60 `.inp`/`.odb`/`.dat`/`.msg` files remain `PRESENT_REMOTE_ONLY` on cluster storage and UEL energy CSVs are `MISSING`.
- **Mechanism Scope (`B-C22-03`)**: Because historical mesh metadata reports `same_mesh=True` (26,611 elements) at `C21 -> C22`, an immediate new nonmatching receiver mesh is disfavored as the direct trigger; the narrow threshold-dependent remaining ligament (`0.6367 mm = 2.23 * l0` at `d >= 0.5`) is consistent with a near-severance instability hypothesis, while snap-through, snap-back, branch switching, same-mesh state reinitialization errors, and damage healing (`min_delta = -0.0749`) remain unisolated pending the 5-step remote inspection checklist in [`case3_pkg309_corrected_science_audits.json`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/validation/case3_pkg309_corrected_science_audits.json).
- **Retrospective Potential Avoided Continuation Cost (`B-C22-04`)**: The `38` (`1425070`), `31` (`1425369`), and `3` (local full run) additional cycles after apparent severance are explicitly labeled retrospective counterfactual estimates, **not** realized live savings. See [`fig_case3_pkg309_c22_potential_avoided_cost_r2.png`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_pkg309_c22_potential_avoided_cost_r2.png).

---

## 4. Corrected Investigation C (Leading-Order Stiffness Scaling & Primary Citation Audit)

- **Exact Scaling Theorem vs. Present Approximate Estimate (`C-SCALING-01`)**: Exact trajectory scaling `(u/alpha, alpha*F, d)` holds only when the full fourth-order constitutive tensor scales uniformly with **identical Poisson's ratio** and identical 2D reduction. Between Case 3 (`E = 210 GPa, nu = 0.30`, plane strain) and Ambati mortar (`lambda = 1.94, mu = 2.45 kN/mm^2 => E = 5.9827 GPa, nu = 0.2210`), `nu` and the plane-stress reduction differ, so `alpha = sqrt(K0_C3 / K0_Amb) = 5.9901` (plane strain) to `6.1078` (plane stress) is an **initial-structural-stiffness-based square-root scaling estimate**, not exact nonlinear equivalence.
- **Standalone 2D Linear-Elastic FEM Verification (`C-LITERATURE-04`)**: On the authentic `4,671`-element Case 3 mesh ([`PK_METHOD_C_CASE3_COARSE_JOB1.inp`](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_COARSE_JOB1.inp), SHA-256 `1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2`, `9,560` free DOFs, `66` fixed DOFs), assembled stiffness symmetry error is `||K_ff - K_ff^T||_inf = 1.1369e-13`, solver residual is `||K_ff u_f - rhs||_inf = 3.0420e-14`, and `K0 = 81.196033 kN/mm` matches Abaqus `K2 Inc-1` (`81.196041 kN/mm`) to `-9.83e-6%`.
- **Primary Source Verification (`C-LITERATURE-01..03`)**:
  - **Pandey & Kumar (2025)** *CMES* 144(3):3251–3286, Section 4.3 (directly inspected local [`Literature review/TSP_CMES_67858.pdf`](file:///D:/Master%20thesis/Adaptive%20remeshing/Literature%20review/TSP_CMES_67858.pdf), SHA-256 `EA493FFA0D676F22CEA3BAEC67C1A7C6519DAB4BBACBC16B7DF11AD038C1F389`): p. 3272 states `E = 210 GPa, nu = 0.3` ([62]), `l0 = 0.285 mm, Gc = 2.28e-3 kN/mm`, while **Fig. 17(a)** (p. 3274) plots first peak `~0.68–0.70 kN` near `u ~ 0.37 mm` and secondary nucleation peak `~0.27 kN` near `u ~ 1.35 mm`.
  - **Ambati, Gerasimov & De Lorenzis (2015)** *Comput. Mech.* 55(2):383–405: corrected benchmark section is **Section 4.6** ("Notched plate with hole", Figs. 26–29), not Sec. 5.4; the primary Ambati PDF is `UNINSPECTED_IN_PRIMARY_PDF_CITED_METADATA_ONLY`. See [`fig_case3_pkg309_literature_stiffness_scaling_r2.png`](file:///D:/Master%20thesis/Adaptive%20remeshing/results/figures/fig_case3_pkg309_literature_stiffness_scaling_r2.png) and [`thesis_draft_case3_method_c_section_r2.tex`](file:///D:/Master%20thesis/Adaptive%20remeshing/docs/validation/thesis_draft_case3_method_c_section_r2.tex).
