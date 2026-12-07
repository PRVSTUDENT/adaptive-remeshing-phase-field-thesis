# Method C Case 3 Local Validation Report — Phases 1, 2 & 3 (`C48 -> C49`)

**Goal ID:** `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (`master_goal_status = OPEN`)  
**Execution Environment:** Local Windows 11 PC (`PRUTHVI`, 6 cores, 23.9 GB RAM), Abaqus 2024, Intel Fortran Compiler 2026.0 (`ifx`) + VS2022 BuildTools, `1` CPU serial (`0` PBS submissions, `0` HPC SSH connections, cumulative HPC count `113` preserved).  
**Isolated Package:** [298_method_c_case3_defect_resolution_r1/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/298_method_c_case3_defect_resolution_r1/PACKAGE_MANIFEST.json) and [297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/](file:///D:/Master%20thesis/Adaptive%20remeshing/models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/PACKAGE_MANIFEST.json).  
**Protected Artifacts Unchanged:** Frozen UELs `CE8D5EDC...` & `D9C47D11...`, shared engine `isoparametric_gp_transfer.py` (`6B421EB1...`), legacy `290` orchestrator (`9DDE7BB8...`), Package `171 R12` (`22B331F3...`), preserved Packages `296` & `297`, and Cases `1/2/5`.

---

## 1. Phase 1 — `C0 -> C1` Hold-Displacement Fix (`H1-A` vs `H1-B`)

- **Defect:** Legacy `case3_single_job_orchestrator.py` hardcoded `donor_u2 = self.coarse_u2_mm` (`0.0500` mm) and `donor_rf2 = donor_state["step1_rf2"]` (`3.928812` kN) even after Cycle 0 `Step-2` terminated at `u2 = 0.0561101101` mm (`RF2 = 4.241979` kN, `E_el = 0.119009` kN·mm, `E_frac = 0.005743` kN·mm, `E_tot = 0.124752` kN·mm), introducing `-10.89%` artificial unloading, and formatted `*BOUNDARY` at `%.4f`.
- **Implementation (`case3_defect_resolution_orchestrator.py` `BABB8178...`):** Extracts `terminal_u2`, `terminal_rf2`, `peak_rf2`, `step1_rf2`, and `donor_provenance` from the same authentic last converged donor frame (`Step-2`, increment `12`), verifies RP vs lower-hole reaction equilibrium (`residual = -2.235e-8` kN), preserves full float precision, and serializes `*BOUNDARY` with `%.10f`.
- **Single-Variable Abaqus 2024 Isolation (`48,115` lines, `4` line diffs = `2` header comments + `2` `N_RP, 2, 2` lines; `0` mesh/IC/material/UEL diffs):**

| Quantity | Cycle 0 Donor (`Step-2` Inc 12) | **H1-A** (Legacy Hold `0.0500`) | **H1-B** (Corrected Hold `0.0561101101`) |
| :--- | ---: | ---: | ---: |
| Datacheck (`1` CPU) | — | PASS (`rc=0`, `37.98s`) | PASS (`rc=0`, `37.69s`) |
| Solver Walltime / CPU (`1` CPU) | — | `346.0s` / `303.0s` (`203` incs, `rc=0`) | `64.0s` / `56.0s` (`12` incs, `rc=0`) |
| Prescribed Step-1-Hold `u2` [mm] | `0.0561101101` | `0.0500000007` | `0.0561101101` |
| Step-1-Hold `RF2` [kN] | `4.241979` | `3.762213` (**`-11.3100%`** FAIL) | `4.221963` (**`-0.4719%`** PASS) |
| Step-1-Hold `E_el` [kN·mm] | `0.119009` | `0.094055` (`-20.9679%`) | `0.118447` (`-0.4719%`) |
| Step-1-Hold `E_frac` [kN·mm] | `0.005743` | `0.005848` (`+1.8198%`) | `0.005848` (`+1.8198%`) |
| Step-1-Hold `E_tot` [kN·mm] | `0.124752` | `0.099903` (`-19.9188%`) | `0.124295` (`-0.3664%`) |
| Hold `d_elem_max` / `min(dd)` / healing `< -1e-4` | `0.989293` | `1.004831` / `-0.021938` / `2,047` | `1.004831` / `-0.021938` / `2,047` |
| Hold `tip_x` (`SDV1 >= 0.95`) [mm] | `10.5146` (`10.4592` mapped) | `10.5801` (`+0.1209` mm) | `10.5801` (`+0.1209` mm) |
| Step-2 (`*STATIC`) Terminal `u2` / `RF2` | `0.056110` / `4.241979` | `0.060000` / `3.617449` | `0.056131` / `4.124563` (cutback) |

- **Scientific Findings:** Correcting `donor_u2` eliminates the `-11.31%` force jump (`-> -0.4719%`) and `-19.92%` total-energy drop (`-> -0.3664%`) at `Step-1-Hold`. Under `*STATIC` (non-RIKS) `Step-2-Advance`, `H1-B` immediately hits brittle post-peak cutback at `0.056131` mm because Cycle 0 had already passed its `4.3318` kN peak (`0.056095` mm), whereas `H1-A` appeared to advance only because of `-10.89%` artificial unloading. Identical `Step-1-Hold` `d_elem_max = 1.004831` and `2,047` healing elements confirm Phase 4 (`U3` vs `SDV1`) and Phase 5 (`d >= d_old`) remain open and required.

---

## 2. Phase 2 — Terminal `RF2` Extraction, `.dat/.sta` Fallback & Stopping Logic

- **Implemented:** Chronological ODB + independently validated `.dat/.sta` fallback (`extract_rf_u_from_dat`, handling `*STATIC`, `*STATIC, RIKS` reversals, and skipping unconverged `1.000E-35` cutback summaries), field-availability fallback trigger (never `rf2 <= 0`), exact `0.0` and physical negative `RF2` handling, cumulative global `peak_rf2`, fail-closed rejection of missing/non-finite/inconsistent donor data, reused-mesh detection (`remesh_performed`), and `check_completion()` retaining the governed `RF2 < 0.05 * peak_rf2` threshold with boundary/ligament-severance verification.
- **Verification (`test_case3_phase1_phase2_defect_resolution.py` `7/7` PASS):** Verified all 11 stopping-logic cases and historical replays: corrected stopping logic terminates `local_windows_full_run` at **Cycle 53** (`tip_x = 65.0` mm, `RF2 = 0.001694` kN `< 0.216591` kN, avoiding redundant Cycles 54–56) and `1425070` at **Cycle 22** (`max_x = 65.0` mm, `RF2 = 0.001665` kN, avoiding redundant Cycles 23–60).

---

## 3. Phase 3 (`C48 -> C49`) — Local Abaqus Validation of Package 297 R2

- **Single-Variable Abaqus 2024 Isolation (`160,102` lines, `0` non-IC diffs, `2,656` IC diffs, `22,850` physical elements, `u2: 0.2894 -> 0.2994` mm, `*STATIC, RIKS`, `1` CPU serial):**

| Quantity | Donor `C48` | **C49 Legacy GP** (`69D79E2D...`) | **C49 Patched R2** (`4C3B098A...`) |
| :--- | ---: | ---: | ---: |
| Datacheck (`1` CPU) | — | PASS (`rc=0`, `39.58s`) | PASS (`rc=0`, `39.58s`) |
| Solver Walltime / CPU (`1` CPU) | — | `84.0s` / `71.0s` (`15` incs, `rc=0`) | `83.0s` / `71.0s` (`15` incs, `rc=0`) |
| Step-1-Hold `RF2` [kN] (vs `C48`) | `2.311824` | `2.297643` (`-0.6134%`) | `2.297206` (`-0.6323%`) |
| Step-1-Hold `E_el` [kN·mm] | `0.334520` | `0.332469` (`-0.6131%`) | `0.332406` (`-0.6320%`) |
| Step-1-Hold `E_frac` [kN·mm] | `0.261960` | `0.263682` (`+0.6574%`) | `0.263808` (`+0.7054%`) |
| Step-1-Hold `E_tot` [kN·mm] | `0.596480` | `0.596151` (`-0.0552%`) | `0.596214` (`-0.0447%`) |
| Hold Healing Elems (`< -1e-4` / `< -1e-3`) | — | `12,277` / `7,208` (`min -0.07278`) | `11,198` / `6,571` (`min -0.07339`) |
| Step-2 Terminal `u2` [mm] / `RF2` [kN] | `0.2894` / `2.311824` | `0.299988` / `1.619497` | `0.299988` / `1.619945` |

- **Next Pending Phases (Truthfully Preserved Open):** Upon independent acceptance of `C48 -> C49`, investigate `C49 -> C50` GP discrepancies (`67.03` / `62.19` / `40.07` MPa), then execute Phase 4 (nodal `U3` ODB export vs `SDV1` average), Phase 5 (`d >= d_old` PDAS irreversibility in Abaqus), Phase 6 (`C22` rupture), Phase 7 (post-severance stopping), and Phase 8–9 integrated simulation & full regressions.
