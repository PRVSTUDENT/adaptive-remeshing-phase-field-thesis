# Case 3 (`1427382`) Stage-1 Production Displacement-Control Preparation & Equivalence Qualification

Status: **`PREPARED_ZERO_PBS_EQUIVALENCE_PACKAGE_PENDING_REVIEW` (`PLAN_ONLY_NOT_EXECUTION_AUTHORIZATION`)** — Zero offline nonlinear solves executed, zero Abaqus executions run, zero datachecks run, and zero PBS jobs submitted (cumulative PBS submissions remain **133**). Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**.

---

## 1. Executive Summary & Preserved Provenance

Per `HND-METHODC-CASE3-1427382-SUBSTEPS4-5-20261210-001` (`APPROVE / CONTINUE / OPEN`, SHA-256 `57530F5CC6999388949FF27AD48A47B7306245C477ADD38C2665AB8C0DF0187B`), [`prepare_1427382_dc_qual_candidate.py`](../../scripts/validation/prepare_1427382_dc_qual_candidate.py) created **one** isolated nonproduction Abaqus validation deck candidate and completed static Requirements A–G and reporting-discrepancy reconciliation without modifying any production file, UEL source, or historical evidence:

- **Production Deck Preserved Untouched:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/PK_C3_N3_EARLY_R1_INCR_U.inp` (SHA-256 `7BEE448A1ED05F0EB39335A7AEE93FFD5A38E5963B71E98296E6561FFCC9CA47`, `177,180` lines).
- **Frozen `INCR_U` UEL Preserved Untouched:** `models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/f42_mixed_uel_v3_r2_incr_u.for` (SHA-256 `244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696`, `1,948` lines).
- **Isolated Nonproduction Qualification Deck Candidate:** [`PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp`](../../results/validation/evidence_stage_n3_1427382_dc_qual_prep/PK_C3_N3_EARLY_R1_INCR_U_DC_QUAL.inp) (SHA-256 `46C39C5F215718E598E6BDFE7D82A5117DC26BC4EF280FF433D350D9D5383504`, `177,180` lines).

---

## 2. Requirements A & B & D: Coordinate Mapping, 3-Line Semantic Diff, and Model Identity Parity

- **Incremental vs Total Coordinate Mapping (`Requirement A`):**
  In `INCR_U_MODE = 1` (`PROPS(8)=1.0` on `JTYPE=11/13`, `PROPS(14)=1.0` on `JTYPE=5`), the UEL adds total Abaqus DOFs to the fixed `*INITIAL CONDITIONS, TYPE=SOLUTION` Hold state:
  `U_total(X, t) = U_hold(X) + U_abaqus_incremental(X, t)`.
  - At `N_RP = 999999`, `U_hold,2 = 0.045136140991636375 mm`.
  - In `Step-1-Hold` (`NLGEOM=NO`, `UNSYMM=YES`, `N_RP, 2, 2, 0.0`), incremental `RP2 = 0.0 mm`, preserving physical Hold `U2 = 0.045136140991636375 mm` with zero double counting.
  - The production Riks `3.0e-2` card (`0.03 mm` incremental) corresponds to `U2_total = 0.07513614099163637 mm`. For this bounded equivalence test, `Step-2-Advance` ramps incremental `RP2` linearly from `0.0` to `+0.0005 mm` (`t_step2 in [0, 1]`):

  | Target State | `t_step2` | Abaqus `U2_incr` (mm) | Physical `U2_total` (mm) | Offline Reference `RF2` (kN) | Offline Reference `tip_x` (mm) | Offline `E_total` (kNmm) |
  |---|---:|---:|---:|---:|---:|---:|
  | Hold | `—` (`t1=1.0`) | `0.0000` | `0.045136140991636375` | `3.03679205` | `14.359099375` | `0.08230858190` |
  | Substep 1 | `0.2` | `0.0001` | `0.04523614099163638` | `3.04020884` | `14.359099375` | `0.08261439289` |
  | Substep 2 | `0.4` | `0.0002` | `0.045336140991636374` | `3.04212987` | `14.432523250` | `0.08292152524` |
  | Substep 3 | `0.6` | `0.0003` | `0.04543614099163638` | `3.03903523` | `14.500032175` | `0.08323259741` |
  | Substep 4 | `0.8` | `0.0004` | `0.04553614099163637` | `3.04204640` | `14.5337866375` | `0.08353942751` |
  | Substep 5 | `1.0` | `0.0005` | `0.045636140991636376` | `3.04603898` | `14.5337866375` | `0.08384576043` |

- **Strict 3-Line Diff & Full Prefix/Mesh Parity (`Requirements B & D`):**
  Lines `1..177156` (mesh `11,793` nodes, `9,638` quads, `3,858` tris, `11,792` U5 elements, materials, `*INITIAL CONDITIONS, TYPE=SOLUTION`, `24` `*EQUATION` ties, `Step-1-Hold`) are **byte-for-byte identical** (`SHA-256 = C70B581FCA61A533F272277C2362BD82E67C95C994EAB0711DA721508767BADD`). Only three lines in `Step-2-Advance` change:
  - Line `177158`: `*STATIC, RIKS` -> `*STATIC`
  - Line `177159`: `0.02, 1.0, 1.0E-08, 0.05, , 999999, 2, 3.000000000000000e-02` -> `0.2, 1.0, 1.0E-08, 0.2`
  - Line `177170`: `N_RP, 2, 2, 3.000000000000000e-02` -> `N_RP, 2, 2, 5.000000000000000e-04`

  All convergence controls (`*CONTROLS, PARAMETERS=TIME INCREMENTATION` `8, 12`, `FIELD=DISPLACEMENT` `1.0E-08, 1.0E-08`, `FIELD=ROTATION` `1.0E-08, ...`), permanent BCs (`N_LOWER_HOLE`, `N_UPPER_HOLE`, `N_RP`), `NLGEOM=NO`, `INC=450`, `UNSYMM=YES`, and `*NODE FILE`/`*OUTPUT`/`*NODE PRINT` output requests are preserved verbatim. Provenance JSON: [`dc_qual_provenance_and_diff.json`](../../results/validation/evidence_stage_n3_1427382_dc_qual_prep/dc_qual_provenance_and_diff.json).

---

## 3. Requirement C: Read-Only Audit of `f42_mixed_uel_v3_r2_incr_u.for`

Audited all `1,948` lines of untouched [`f42_mixed_uel_v3_r2_incr_u.for`](../../models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/f42_mixed_uel_v3_r2_incr_u.for) (`244B5A2C...`):
- **`LFLAGS`, `PARAMS`/`LPF`, `TIME`, `DTIME`:** `PARAMS` is completely unused; `LFLAGS(1)` is never read; only `LFLAGS(3) in {1,2,4,5}` (init) and `LFLAGS(3)==1` (mutable equilibrium sweep) are inspected. `TIME(1..2)` are written only to CSV diagnostics (`105`, `106`); `DTIME` is unused. Constitutive, history, and PDAS equations are rate- and procedure-independent.
- **`KSTEP`, `KINC`, `UEXTERNALDB(LOP)`:**
  - `LOP=1` detects cutback/retry whenever `KSTEP == LAST_KSTEP .AND. KINC == LAST_KINC .AND. KINC >= 1` and restores all trial arrays (`SV_PHASE_TRIAL`, `SV_NODE_D_TRIAL`, `SV_NODE_LAM_TRIAL`, `SV_H_TRIAL`) from `*_COMMITTED`.
  - `LOP=2` verifies full sweep completeness (`25,288` elements = `13,496 + 11,792`), `FEAS_TOL=1e-7`, `STAT_TOL=1e-6`, then commits damage/history/LB and emits lossless `ES24.16E3` snapshots (`SNAPSHOT_FLAG=1`, `PROPS(13)=1.0`).
- **Incremental Control Note (`8, 12`):** Because preserved `*CONTROLS` keeps `I_R = 12` while the offline monolithic Substep-3 step took `41` damped iterations at `du2 = 0.0001 mm`, Abaqus `*STATIC (0.2, 1.0, 1e-8, 0.2)` may trigger automatic cutbacks at `t_step2 ~ 0.6` and test `LOP=1` rollback recovery natively. **No UEL modification is required.** Full line-indexed audit: [`uel_and_energy_static_audit.json`](../../results/validation/evidence_stage_n3_1427382_dc_qual_prep/uel_and_energy_static_audit.json).

---

## 4. Requirement F & Reporting Discrepancies Reconciliation

### 4.1 Static Energy-Consistency Assessment (Python vs Fortran UEL)
- Direct term-by-term comparison shows **exact algebraic agreement** between [`f42_mixed_uel_v3_r2_incr_u.for`](../../models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_adaptive/f42_mixed_uel_v3_r2_incr_u.for) (lines `1440..1592`) and [`_assemble_monolithic`](../../scripts/validation/generate_1427139_forensics_and_figure.py) (`71..236`).
- However, this hybrid UEL does **not** derive from one shared discrete energy functional $\Pi(u, d)$:
  1. Mechanical stress `R_U` and elastic energy `PSI_E` use piecewise-constant element-mean damage `D_AVG`, whereas phase stationarity `R_D` and fracture energy `PSI_F` use pointwise continuous `D_PT` and `grad(D_PT)`.
  2. `PSI_E` degrades unsplit isotropic linear elastic strain energy, whereas `POS_M` splits positive trace $\langle\text{tr}(\varepsilon)\rangle_+^2$ plus full $\mu \|\varepsilon\|^2$.
  3. At GPs with `POS_M <= H_committed`, `HIST` is frozen (`K_DU = 0` while `K_UD != 0`, requiring `UNSYMM=YES`).
  4. Accordingly, over Hold -> Step 5 (`W_RP - ΔE_tot = -1.669e-5 kNmm`, `-1.098%`), contributors remain open across hybrid non-variationality, history freezing/path dependence, initial Hold-state energy definition (`0.08230858190058982 kNmm` from snapshot / `...84` in NPZ — `2e-17` rounding), and finite-increment work quadrature.

### 4.2 Reconciliation of the Four Review-Identified Discrepancies (Original Artifacts Preserved Untouched)
1. **Substep-4 Rollback Counters:** Ground-truth [`substeps4_5_1427382_continuation.json`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substeps4_5_1427382_continuation.json) records **`rollback_checks = 22`** and **`rejected_trial_count = 12`** (`10` accepted + `12` rejected = `22` line-search trials). Earlier prose in [`METHOD_C_CASE3_1427382_SUBSTEPS4_5_AND_ENDPOINT.md`](../../docs/validation/METHOD_C_CASE3_1427382_SUBSTEPS4_5_AND_ENDPOINT.md) L15 misstated `30` / `20`; original files remain untouched and are formally corrected here.
2. **Substep Walltime Breakdown:** Exact recorded JSON timers are `step4.elapsed_seconds = 17.218818 s`, `step5.elapsed_seconds = 9.5538435 s`, `total_elapsed_seconds = 28.4081194 s`, with `1.635458 s` non-solve pre/post overhead (authentication, NPZ writes, endpoint diff). Earlier prose mixed overhead into per-step numbers (`18.37 s / 10.04 s`).
3. **Energy Plot Units (`mJ`, NOT `uJ`):** Since $1\,\text{kN}\cdot\text{mm} = 10^3\,\text{N}\cdot 10^{-3}\,\text{m} = 1\,\text{J}$, $10^{-3}\,\text{kN}\cdot\text{mm} = \mathbf{1\,\text{mJ}}$ (millijoules), not $\mu\text{J}$. Original [`fig_1427382_substeps4_5_load_disp_and_energy.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy.png) is preserved untouched; corrected figure generated via [`plot_1427382_substeps4_5_r1.py`](../../scripts/validation/plot_1427382_substeps4_5_r1.py):
   [`fig_1427382_substeps4_5_load_disp_and_energy_r1.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy_r1.png).
4. **Energy Discrepancy Interpretation:** Formally corrected from attributing `~1%` predominantly to irreversible evolution vs quadrature error to explicitly holding hybrid non-variationality, constitutive history dependence, initial-state definitions, and load discretization as open contributing mechanisms.

---

## 5. Requirement G & Requirements E / Execution Plan (`PLAN_ONLY`)

- **Causal `F1852_MEASURED_DRIVER` Readiness (`Requirement G`):** Evaluated read-only in [`f1852_adaptive_readiness_audit.json`](../../results/validation/evidence_stage_n3_1427382_dc_qual_prep/f1852_adaptive_readiness_audit.json) without any future corridor seeding. Active core (`d >= 0.5`) grows by `+26` elements (`607 -> 633`). Under pure analytical sizing (`d >= 0.01`, `h > h_tgt`), **`4`** process-zone elements at `(x ≈ 15.48, y ≈ 69.18..69.95 mm)` (`8451, 8481, 8482, 8485`, `d = 0.102..0.109`, `h/l0 = 0.85..0.89`) cross the `d_proc=0.1` refinement threshold (and `14` elements under `3.0 mm` causal halo), showing the existing `N3_EARLY_R1` refined zone cleanly covers this `+0.0005 mm` qualification window while causal remeshing remains ready beyond this window. **`original_769_halo_membership` remains explicitly `MISSING`** and is never reconstructed retrospectively.
- **Prospective 1-Job Serial Abaqus Execution Plan (`PLAN_ONLY_NOT_EXECUTION_AUTHORIZATION`):** Detailed in [`dc_qual_execution_plan_only.json`](../../results/validation/evidence_stage_n3_1427382_dc_qual_prep/dc_qual_execution_plan_only.json): **`1` serial CPU**, `<=16 GB`, `<=4 h` on `entry_imfdfkmq`, mandatory `#PBS -m abe` / `job_notifications.sh` / `n2_execution_guard.py`, `automatic_retry = false`, `pbs_submissions_consumed = 0` now. Extracts full-precision `.fil` (`D22.15`), `.odb`, `.sta/.dat/.msg`, `uel_rollback_snapshots.csv`, `uel_u5_state_audit.csv`, `uel_commit_rollback_audit.csv`, and `uel_energy_balance.csv`, checking Hold, intermediate targets (plus cutback-handling rules if `I_R=12` sub-increments at `t~0.6`), and Substep-5 terminal parity against the 5 offline reference equilibria.
