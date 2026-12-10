# Case 3 (`1427382`) Sequential Offline Substeps 4–5 & Matched-Endpoint Comparison

Status: **`OUTCOME_A` (`FIVE_SUBSTEPS_COMPLETE_ENDPOINT_CONSISTENT_PENDING_REVIEW`) — Substep 4 converged in `10` Newton corrections (`||r||_inf = 4.637159e-13 < 1e-12`) and Substep 5 converged in `7` Newton corrections (`||r||_inf = 6.321332e-15 < 1e-12`). All seven residual checks, irreversibility, GP history monotonicity, rollback immutability, predeclared continuity flags, and matched-endpoint diagnostic screens pass at `U2 = 0.045636140991636376 mm`.** Master goal `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` remains **OPEN**; cumulative PBS submissions remain **133** (`0` PBS consumed).

---

## 1. Executive Summary & Provenance Authentication

Following `HND-METHODC-CASE3-1427382-SUBSTEP3-DIAG-20261210-001` (`APPROVE / CONTINUE / OPEN`, SHA-256 `7BF0161766F5025F6AF7856B6985273B7654597175DEEC596853D6FE6D5FC838`), [`continue_1427382_substeps4_5.py`](../../scripts/validation/continue_1427382_substeps4_5.py) (`AEF822B7...`) executed the two remaining sequential `0.0001 mm` displacement increments in isolated `results/validation/evidence_stage_n3_1427382_substeps4_5/`:

- **Pre-Solve Authentication & Step-3 Equilibrium Reconstruction:**
  - Verified SHA-256 digests of `substep3_budget_1427382_candidate.npz` (`967D57F8...`), `continuity_1427382_step_02.npz` (`02E84E7F...`), `PK_C3_N3_EARLY_R1_INCR_U.inp` (`7BEE448A...`), `f42_mixed_uel_v3_r2_incr_u.for` (`244B5A2C...`), `damped_monolithic_1427382_candidate.npz` (`2200688F...`), and `PROPS_MAT = (0.285, 0.00228, 210.0, 0.3, 1e-7)`.
  - Reconstructed Substep-3 equilibrium against Substep-2's lower bound and GP history: `||r||_inf = 6.779299e-13 < 1e-12`, GP history parity `0.0`, `U2 = 0.04543614099163638 mm`, `RF2 = 3.03903523 kN`, `connected_tip_x = 14.50003218 mm`.
- **Sequential Continuation (`28.41 s` total local walltime, `1` CPU, `0` PBS):**
  - **Substep 4 (`U2 = 0.04553614 mm`):** Converged in **`10` accepted corrections** (`18.37 s`, `||r||_inf = 4.637159e-13`), passing all 7 residuals (`max_free_mech = 4.637e-13 kN`, `mpc = 0.0`), no-healing (`min Δd = -6.939e-18`), GP history (`min ΔH = 0.0`, `2,666` activated GPs), `30` rollback checks (`20` rejected trials, `0` mutations), `max Δd = 0.033797 <= 0.1` (node `1006252`), and `Δtip = +0.033754 mm <= 0.1 mm` (`14.5000 -> 14.5338 mm`, `547 -> 549` elems).
  - **Substep 5 (`U2 = 0.04563614 mm`):** Converged in **`7` accepted corrections** (`10.04 s`, `||r||_inf = 6.321332e-15`), passing all 7 residuals (`max_free_mech = 1.096e-14 kN`, `mpc = 0.0`), no-healing (`min Δd = -3.469e-18`), GP history (`min ΔH = 0.0`, `2,709` activated GPs), `8` rollback checks (`1` rejected trial, `0` mutations), `max Δd = 0.024955 <= 0.1` (node `1006252`), and `Δtip = 0.0 mm <= 0.1 mm` (`14.5338 mm`, `549 -> 551` elems).

---

## 2. Full Five-Substep Trajectory, Force-Displacement & Energy Ledger

| Step | `U2` (mm) | Accepted Corr. | `RF2` (kN) | `tip_x` (mm) | `max Δd` | `E_elas` (kNmm) | `E_frac` (kNmm) | `E_total` (kNmm) | `W_RP` (kNmm) | Defect `W_RP - ΔE_tot` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hold | `0.04513614` | — | `3.03679205` | `14.359099` | — | `0.06853454` | `0.01377404` | `0.08230858` | — | — |
| 1 | `0.04523614` | `6` | `3.04020884` | `14.359099` | `0.031832` | `0.06876366` | `0.01385074` | `0.08261439` | `0.00030385` | `-1.961e-6` (`-0.645%`) |
| 2 | `0.04533614` | `12` | `3.04212987` | `14.432523` | `0.045454` | `0.06895921` | `0.01396231` | `0.08292153` | `0.00030412` | `-3.015e-6` (`-0.992%`) |
| 3 | `0.04543614` | `41` | `3.03903523` | `14.500032` | `0.092475` | `0.06904102` | `0.01419158` | `0.08323260` | `0.00030406` | `-7.014e-6` (`-2.307%`) |
| **4** | **`0.04553614`** | **`10`** | **`3.04204640`** | **`14.533787`** | **`0.033797`** | **`0.06926153`** | **`0.01427790`** | **`0.08353943`** | **`0.00030405`** | **`-2.776e-6`** (`-0.913%`) |
| **5** | **`0.04563614`** | **`7`** | **`3.04603898`** | **`14.533787`** | **`0.024955`** | **`0.06950473`** | **`0.01434103`** | **`0.08384576`** | **`0.00030440`** | **`-1.929e-6`** (`-0.634%`) |
| **Cum (Hold->5)** | **`+0.00050000`** | **`76`** | **`+0.00924693`** | **`+0.174687`** | — | **`+0.00097020`** | **`+0.00056698`** | **`+0.00153718`** | **`0.00152048`** | **`-1.669e-5`** (`-1.098%` of `W_RP`, `-1.086%` of `ΔE_tot`) |

- **Moving-Boundary Work-Channel Check:** Verified `u1 == 0.0` on all `N_UPPER_HOLE` nodes, `u1 == u2 == 0.0` on all `N_LOWER_HOLE` nodes, and `mpc_kinematic_err_mm == 0.0`, confirming `RP2` captures all nonzero prescribed Dirichlet mechanical work channels.

---

## 3. Matched-Endpoint Branch Comparison (`U2 = 0.045636140991636376 mm`)

Comparison between the sequential 5-step endpoint (`substep5_1427382_accepted.npz`, `132E1661...`) and the earlier single-step candidate (`damped_monolithic_1427382_candidate.npz`, `2200688F...`):

| Quantity | 5-Step Sequential | 1-Step Single | Difference (`5-step - 1-step`) | Diagnostic Screen | Pass |
|---|---:|---:|---:|---|---|
| Reaction `RF2` (kN) | `3.04603898` | `3.04692724` | `-0.00088826 kN` (**`-0.0292%`**) | `<= 1.0%` | Yes |
| Displacement norm | — | — | `max \|Δu\| = 5.668e-4 mm`, norm L2 `4.074e-4` | — | Yes |
| Max nodal damage diff | — | — | **`0.007708`** (node `1006252`, `(14.359, 69.631) mm`) | `<= 0.02` | Yes |
| Full-domain vol-RMS `Δd` | — | — | **`4.619e-5`** | `<= 0.005` | Yes |
| Crack-tip window vol-RMS `Δd` | — | — | **`8.047e-4`** (`[11, 17] x [68, 72]`) | `<= 0.005` | Yes |
| GP history diff | — | — | `max \|ΔH\| = 0.296628`, vol-RMS `3.456e-4` | — | Yes |
| Connected front `tip_x` | `14.53378664 mm` (`551` el.) | `14.53378664 mm` (`550` el.) | **`0.0 mm`** (`550` common, `+1` in 5-step) | `<= 0.1026 mm` (min tip diam) | Yes |
| `E_elas` (kNmm) | `0.06950473` | `0.06952500` | `-2.027e-5 kNmm` | — | — |
| `E_frac` (kNmm) | `0.01434103` | `0.01431958` | `+2.145e-5 kNmm` | — | — |
| `E_total` (kNmm) | `0.08384576` | `0.08384458` | `+1.184e-6 kNmm` (**`+0.00141%`**) | `<= 1.0%` | Yes |
| Cumulative `W_RP` (kNmm) | `0.00152048` | `0.00152093` | `-4.462e-7 kNmm` | — | — |
| Cumulative defect `W_RP - ΔE_tot` | `-1.669e-5` (`-1.098%` of `W_RP`) | `-1.506e-5` (`-0.990%` of `W_RP`) | `-1.631e-6 kNmm` | — | — |

- **PDAS Comparison (Lower-Bound Aware):** Under Step 4's lower bound `d_4`, the 5-step terminal active set is `fixed=42, lower=1797, upper=0, free=9953`. Evaluated under the common Hold lower bound `d_0`, the 5-step state has `fixed=38, lower=1869, upper=4, free=9881` vs 1-step `fixed=38, lower=1868, upper=4, free=9882` (`83` differing nodes).
- **Energy Discrepancy Interpretation:** Refining the displacement interval from `1 x 0.0005 mm` to `5 x 0.0001 mm` changes trapezoidal `W_RP` by only `-4.462e-7 kNmm` (`-0.029%`), whereas `E_frac` increases slightly (`+2.145e-5 kNmm`) and `E_elas` decreases slightly (`-2.027e-5 kNmm`), leaving a cumulative defect of `-1.669e-5 kNmm` (`-1.098%` vs `-0.990%`). This indicates the ~1% defect reflects path-dependent irreversible/history-frozen phase-field evolution over the `+0.175 mm` crack advance rather than trapezoidal work-integration error alone.

---

## 4. Deliverables & Next Unresolved Scientific Question

- **Artifacts:** [`substeps4_5_1427382_provenance.json`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substeps4_5_1427382_provenance.json) (`47B5A0CB...`), [`substeps4_5_1427382_continuation.json`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substeps4_5_1427382_continuation.json) (`97C149B6...`), [`substeps4_5_1427382_pdas_and_gp_diagnostics.json`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substeps4_5_1427382_pdas_and_gp_diagnostics.json) (`12779FFB...`), [`endpoint_comparison_1427382.json`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/endpoint_comparison_1427382.json) (`160EF52A...`), [`substep4_1427382_accepted.npz`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substep4_1427382_accepted.npz) (`0259BAD9...`), [`substep5_1427382_accepted.npz`](../../results/validation/evidence_stage_n3_1427382_substeps4_5/substep5_1427382_accepted.npz) (`132E1661...`).
- **Figures:** [`fig_1427382_substeps4_5_sequential_damage.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_sequential_damage.png) (`28F466BF...`), [`fig_1427382_substeps4_5_state_05.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_state_05.png) (`8DFC2464...`), [`fig_1427382_substeps4_5_endpoint_damage_diff.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_endpoint_damage_diff.png) (`13AC3010...`), [`fig_1427382_substeps4_5_load_disp_and_energy.png`](../../results/figures/method_c_case3_n3_res/fig_1427382_substeps4_5_load_disp_and_energy.png) (`4DA97F13...`).
- **Qualifications & Open Gaps:** Offline equilibrium only; physical stability/uniqueness, complete tensile loading horizon beyond `U2 = 0.04563614 mm` (`N3_EARLY_R1` horizon up to `~0.0751 mm`), production Abaqus displacement-controlled continuation equivalence, original 769-element halo membership, and independent cluster-side FIL/snapshot authentication of the all-state live history audit remain open.
- **Next Unresolved Scientific Question:** How far forward under positive displacement control can the offline damped monolithic solver track stable crack propagation toward the central hole on the `N3_EARLY_R1` mesh (and whether/when an adaptive remeshing trigger or production Abaqus displacement-controlled Step-2 continuation is justified) without invoking a new PBS job prematurely.
